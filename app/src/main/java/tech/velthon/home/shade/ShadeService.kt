package tech.velthon.home.shade

import android.accessibilityservice.AccessibilityService
import android.annotation.SuppressLint
import android.app.NotificationManager
import android.content.Context
import android.content.Intent
import android.graphics.PixelFormat
import android.media.AudioManager
import android.os.Build
import android.provider.Settings
import android.view.Gravity
import android.view.KeyEvent
import android.view.View
import android.view.WindowManager
import android.view.accessibility.AccessibilityEvent
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.platform.ComposeView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.LifecycleRegistry
import androidx.lifecycle.ViewModelStore
import androidx.lifecycle.ViewModelStoreOwner
import androidx.lifecycle.setViewTreeLifecycleOwner
import androidx.lifecycle.setViewTreeViewModelStoreOwner
import androidx.savedstate.SavedStateRegistry
import androidx.savedstate.SavedStateRegistryController
import androidx.savedstate.SavedStateRegistryOwner
import androidx.savedstate.setViewTreeSavedStateRegistryOwner
import android.os.Handler
import android.os.Looper

/** Lets Compose run inside a window that is not an activity. */
class OverlayOwner : LifecycleOwner, SavedStateRegistryOwner, ViewModelStoreOwner {
    private val reg = LifecycleRegistry(this)
    private val ss = SavedStateRegistryController.create(this)
    override val viewModelStore = ViewModelStore()
    override val lifecycle: Lifecycle get() = reg
    override val savedStateRegistry: SavedStateRegistry get() = ss.savedStateRegistry

    fun start() { ss.performRestore(null); reg.currentState = Lifecycle.State.RESUMED }
    fun stop() { reg.currentState = Lifecycle.State.DESTROYED; viewModelStore.clear() }
    fun attach(v: View) {
        v.setViewTreeLifecycleOwner(this)
        v.setViewTreeSavedStateRegistryOwner(this)
        v.setViewTreeViewModelStoreOwner(this)
    }
}

/**
 * VELTHON's system surfaces on a locked phone: its own top bar over every app,
 * its own pull-down shade, and its own volume panel.
 */
class ShadeService : AccessibilityService() {
    private lateinit var wm: WindowManager
    private val owner = OverlayOwner()
    private var bar: ComposeView? = null
    private var shade: ComposeView? = null
    private var volume: ComposeView? = null
    private val main = Handler(Looper.getMainLooper())
    private val hideVolume = Runnable { removeVolume() }

    val volumeLevel = mutableStateOf(0f)
    val volumeLabel = mutableStateOf("Media")

    override fun onServiceConnected() {
        instance = this
        wm = getSystemService(WindowManager::class.java)
        owner.start()
        if (Shade.barEnabled(this)) addBar()
        if (Shade.gesturesEnabled(this)) addGestures()
        if (tech.velthon.home.system.Edge.enabled(this)) addEdge()
        // locked apps lock again when the screen turns off
        runCatching { registerReceiver(screenOff, android.content.IntentFilter(Intent.ACTION_SCREEN_OFF)) }
    }

    private val screenOff = object : android.content.BroadcastReceiver() {
        override fun onReceive(c: Context, i: Intent) { tech.velthon.home.system.AppLock.relockAll(); closeEdge() }
    }

    // ---- edge panel: a small gold handle on the right edge; swipe it (or tap) for apps and tools
    private var edgeHandle: View? = null
    private var edgePanel: ComposeView? = null

    fun addEdge() {
        if (edgeHandle != null) return
        val d = resources.displayMetrics.density
        val v = View(this).apply {
            background = android.graphics.drawable.GradientDrawable().apply { cornerRadius = 6 * d; setColor(0x99F8C400.toInt()) }
            var sx = 0f
            setOnTouchListener { _, e ->
                when (e.actionMasked) {
                    android.view.MotionEvent.ACTION_DOWN -> sx = e.rawX
                    android.view.MotionEvent.ACTION_UP -> if (sx - e.rawX > 20 * d || kotlin.math.abs(sx - e.rawX) < 8 * d) openEdge()
                }
                true
            }
        }
        val p = params((7 * d).toInt(), (90 * d).toInt(), false, Gravity.END or Gravity.TOP).apply { y = (resources.displayMetrics.heightPixels * 0.28f).toInt() }
        runCatching { wm.addView(v, p); edgeHandle = v }
    }

    fun removeEdge() { closeEdge(); edgeHandle?.let { runCatching { wm.removeView(it) } }; edgeHandle = null }

    fun openEdge() {
        if (edgePanel != null) return
        val all = runCatching { tech.velthon.home.Apps.load(this) }.getOrDefault(emptyList())
        val favs = listOf("phone", "messages", "camera", "gallery", "browser", "settings").mapNotNull { r ->
            all.firstOrNull { it.component.packageName == packageName && it.label.lowercase().startsWith(r.take(5)) }
        }.ifEmpty { all.take(6) }
        val v = compose {
            tech.velthon.home.system.EdgePanel(favs, onTool = { t ->
                closeEdge()
                when (t) {
                    "torch" -> tech.velthon.home.Phone.toggleTorch(this)
                    "shot" -> if (Build.VERSION.SDK_INT >= 28) main.postDelayed({ performGlobalAction(GLOBAL_ACTION_TAKE_SCREENSHOT) }, 350)
                    "calc" -> launch(Intent(this, tech.velthon.home.tools.CalculatorActivity::class.java))
                    "rec" -> launch(Intent(this, tech.velthon.home.media.RecorderActivity::class.java))
                    "lock" -> if (Build.VERSION.SDK_INT >= 28) performGlobalAction(GLOBAL_ACTION_LOCK_SCREEN)
                }
            }, onApp = { a -> closeEdge(); tech.velthon.home.Apps.launch(this, a) }, onClose = { closeEdge() })
        }
        runCatching { wm.addView(v, params(WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.MATCH_PARENT, false)); edgePanel = v }
    }

    fun closeEdge() { edgePanel?.let { runCatching { wm.removeView(it) } }; edgePanel = null }

    // ---- VELTHON gestures: edge swipe = Back, bottom swipe up = Home, long swipe up = Recent apps
    private val strips = mutableListOf<View>()

    fun addGestures() {
        if (strips.isNotEmpty()) return
        val d = resources.displayMetrics.density
        val edge = (14 * d).toInt()
        val bottom = (18 * d).toInt()
        val top = statusHeight() + (40 * d).toInt()
        fun strip(w: Int, h: Int, g: Int, y: Int, onGesture: (dx: Float, dy: Float) -> Unit): View {
            val v = View(this)
            var sx = 0f; var sy = 0f
            v.setOnTouchListener { _, e ->
                when (e.actionMasked) {
                    android.view.MotionEvent.ACTION_DOWN -> { sx = e.rawX; sy = e.rawY }
                    android.view.MotionEvent.ACTION_UP -> onGesture(e.rawX - sx, e.rawY - sy)
                }
                true
            }
            val p = params(w, h, false, g).apply { this.y = y }
            runCatching { wm.addView(v, p); strips += v }
            return v
        }
        val back: (Float, Float) -> Unit = { dx, dy -> if (kotlin.math.abs(dx) > 50 * d && kotlin.math.abs(dx) > kotlin.math.abs(dy)) performGlobalAction(GLOBAL_ACTION_BACK) }
        strip(edge, WindowManager.LayoutParams.MATCH_PARENT, Gravity.START or Gravity.TOP, top, back)
        strip(edge, WindowManager.LayoutParams.MATCH_PARENT, Gravity.END or Gravity.TOP, top, back)
        strip(WindowManager.LayoutParams.MATCH_PARENT, bottom, Gravity.BOTTOM or Gravity.START, 0) { _, dy ->
            when {
                dy < -260 * d -> if (tech.velthon.home.system.Usage.allowed(this)) launch(Intent(this, tech.velthon.home.system.RecentsActivity::class.java)) else performGlobalAction(GLOBAL_ACTION_RECENTS)
                dy < -40 * d -> performGlobalAction(GLOBAL_ACTION_HOME)
            }
        }
    }

    fun removeGestures() { strips.forEach { runCatching { wm.removeView(it) } }; strips.clear() }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        if (event?.eventType == AccessibilityEvent.TYPE_WINDOW_STATE_CHANGED) {
            val pkg = event.packageName?.toString() ?: return
            tech.velthon.home.system.AppLock.onForeground(this, pkg)
        }
    }
    override fun onInterrupt() {}

    override fun onDestroy() {
        closeShade(); removeBar(); removeVolume(); removeGestures(); removeEdge()
        runCatching { unregisterReceiver(screenOff) }
        owner.stop()
        if (instance === this) instance = null
        super.onDestroy()
    }

    private fun statusHeight(): Int {
        val id = resources.getIdentifier("status_bar_height", "dimen", "android")
        return if (id > 0) resources.getDimensionPixelSize(id) else (28 * resources.displayMetrics.density).toInt()
    }

    private fun params(w: Int, h: Int, focusable: Boolean, gravity: Int = Gravity.TOP or Gravity.START) =
        WindowManager.LayoutParams(
            w, h,
            WindowManager.LayoutParams.TYPE_ACCESSIBILITY_OVERLAY,
            (if (focusable) 0 else WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE) or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN or WindowManager.LayoutParams.FLAG_LAYOUT_NO_LIMITS,
            PixelFormat.TRANSLUCENT,
        ).apply {
            this.gravity = gravity
            if (Build.VERSION.SDK_INT >= 28) layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES
        }

    private fun compose(content: @androidx.compose.runtime.Composable () -> Unit): ComposeView =
        ComposeView(this).also { owner.attach(it); it.setContent(content) }

    // ---- top bar over every app
    fun addBar() {
        if (bar != null) return
        val v = compose { ShadeBar(onPull = { openShade() }) }
        runCatching { wm.addView(v, params(WindowManager.LayoutParams.MATCH_PARENT, statusHeight(), false)); bar = v }
    }

    fun removeBar() { bar?.let { runCatching { wm.removeView(it) } }; bar = null }

    // ---- pull-down shade
    fun openShade() {
        if (shade != null) return
        val v = compose { ShadePanel(this, onClose = { closeShade() }) }
        v.isFocusableInTouchMode = true
        v.setOnKeyListener { _, code, e -> if (code == KeyEvent.KEYCODE_BACK && e.action == KeyEvent.ACTION_UP) { closeShade(); true } else false }
        runCatching { wm.addView(v, params(WindowManager.LayoutParams.MATCH_PARENT, WindowManager.LayoutParams.MATCH_PARENT, true)); shade = v; v.requestFocus() }
    }

    fun closeShade() { shade?.let { runCatching { wm.removeView(it) } }; shade = null }

    /** Opens a phone screen from the shade and closes the shade. */
    fun launch(i: Intent) {
        closeShade()
        runCatching { startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
    }

    fun action(a: Int) { closeShade(); main.postDelayed({ performGlobalAction(a) }, 250) }

    // ---- volume panel
    @SuppressLint("WrongConstant")
    override fun onKeyEvent(event: KeyEvent): Boolean {
        val code = event.keyCode
        if (code == KeyEvent.KEYCODE_BACK && shade != null) { if (event.action == KeyEvent.ACTION_UP) closeShade(); return true }
        if (!Shade.volumeEnabled(this)) return false
        if (code != KeyEvent.KEYCODE_VOLUME_UP && code != KeyEvent.KEYCODE_VOLUME_DOWN) return false
        val am = getSystemService(AudioManager::class.java)
        // During calls and ringing, let the phone handle volume itself.
        if (am.mode == AudioManager.MODE_IN_CALL || am.mode == AudioManager.MODE_IN_COMMUNICATION || am.mode == AudioManager.MODE_RINGTONE) return false
        if (event.action != KeyEvent.ACTION_DOWN) return true
        val stream = if (am.isMusicActive) AudioManager.STREAM_MUSIC else AudioManager.STREAM_RING
        val dir = if (code == KeyEvent.KEYCODE_VOLUME_UP) AudioManager.ADJUST_RAISE else AudioManager.ADJUST_LOWER
        runCatching { am.adjustStreamVolume(stream, dir, 0) }
        val max = am.getStreamMaxVolume(stream).coerceAtLeast(1)
        volumeLevel.value = am.getStreamVolume(stream).toFloat() / max
        volumeLabel.value = if (stream == AudioManager.STREAM_MUSIC) "Media" else "Ring"
        showVolume()
        return true
    }

    fun setVolume(f: Float) {
        val am = getSystemService(AudioManager::class.java)
        val stream = if (volumeLabel.value == "Media") AudioManager.STREAM_MUSIC else AudioManager.STREAM_RING
        val max = am.getStreamMaxVolume(stream)
        runCatching { am.setStreamVolume(stream, (f * max).toInt(), 0) }
        volumeLevel.value = f
        main.removeCallbacks(hideVolume); main.postDelayed(hideVolume, 2500)
    }

    private fun showVolume() {
        if (volume == null) {
            val v = compose { VolumePanel(this) }
            val p = params(WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.WRAP_CONTENT, false, Gravity.END or Gravity.CENTER_VERTICAL)
            runCatching { wm.addView(v, p); volume = v }
        }
        main.removeCallbacks(hideVolume); main.postDelayed(hideVolume, 2500)
    }

    private fun removeVolume() { volume?.let { runCatching { wm.removeView(it) } }; volume = null }

    companion object {
        var instance: ShadeService? = null
    }
}

/** Settings and quick actions behind the VELTHON shade. */
object Shade {
    private fun p(c: Context) = c.getSharedPreferences("velthon", Context.MODE_PRIVATE)
    fun barEnabled(c: Context) = p(c).getBoolean("shadeBar", true)
    fun setBar(c: Context, on: Boolean) {
        p(c).edit().putBoolean("shadeBar", on).apply()
        ShadeService.instance?.let { if (on) it.addBar() else it.removeBar() }
    }
    fun gesturesEnabled(c: Context) = p(c).getBoolean("gestures", true)
    fun setGestures(c: Context, on: Boolean) {
        p(c).edit().putBoolean("gestures", on).apply()
        ShadeService.instance?.let { if (on) it.addGestures() else it.removeGestures() }
    }
    fun volumeEnabled(c: Context) = p(c).getBoolean("shadeVolume", true)
    fun setVolume(c: Context, on: Boolean) = p(c).edit().putBoolean("shadeVolume", on).apply()

    fun running() = ShadeService.instance != null

    fun openAccessibility(c: Context) = runCatching {
        c.startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }

    // brightness and rotation need "Modify system settings"
    fun canWrite(c: Context) = Settings.System.canWrite(c)
    fun askWrite(c: Context) = runCatching {
        c.startActivity(Intent(Settings.ACTION_MANAGE_WRITE_SETTINGS, android.net.Uri.parse("package:" + c.packageName)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }
    fun brightness(c: Context): Float =
        runCatching { Settings.System.getInt(c.contentResolver, Settings.System.SCREEN_BRIGHTNESS) / 255f }.getOrDefault(.5f)
    fun setBrightness(c: Context, f: Float) {
        if (!canWrite(c)) return
        runCatching {
            Settings.System.putInt(c.contentResolver, Settings.System.SCREEN_BRIGHTNESS_MODE, Settings.System.SCREEN_BRIGHTNESS_MODE_MANUAL)
            Settings.System.putInt(c.contentResolver, Settings.System.SCREEN_BRIGHTNESS, (f * 255).toInt().coerceIn(2, 255))
        }
    }
    fun autoRotate(c: Context) = runCatching { Settings.System.getInt(c.contentResolver, Settings.System.ACCELEROMETER_ROTATION) == 1 }.getOrDefault(false)
    fun setAutoRotate(c: Context, on: Boolean) { if (canWrite(c)) runCatching { Settings.System.putInt(c.contentResolver, Settings.System.ACCELEROMETER_ROTATION, if (on) 1 else 0) } }

    // do not disturb needs "Do Not Disturb access"
    fun dndAllowed(c: Context) = c.getSystemService(NotificationManager::class.java).isNotificationPolicyAccessGranted
    fun dnd(c: Context) = c.getSystemService(NotificationManager::class.java).currentInterruptionFilter > NotificationManager.INTERRUPTION_FILTER_ALL
    fun setDnd(c: Context, on: Boolean) {
        val nm = c.getSystemService(NotificationManager::class.java)
        if (nm.isNotificationPolicyAccessGranted) nm.setInterruptionFilter(if (on) NotificationManager.INTERRUPTION_FILTER_PRIORITY else NotificationManager.INTERRUPTION_FILTER_ALL)
    }
}
