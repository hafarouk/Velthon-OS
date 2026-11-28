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
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {}
    override fun onInterrupt() {}

    override fun onDestroy() {
        removeShade(); removeBar(); removeVolume()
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
