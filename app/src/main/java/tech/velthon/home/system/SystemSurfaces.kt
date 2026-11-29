package tech.velthon.home.system

import android.app.ActivityManager
import android.app.AppOpsManager
import android.app.usage.UsageStatsManager
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.hardware.biometrics.BiometricPrompt
import android.media.RingtoneManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.CancellationSignal
import android.os.Process
import android.provider.MediaStore
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectVerticalDragGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import tech.velthon.home.AppEntry
import tech.velthon.home.Apps
import tech.velthon.home.clock.Switch
import tech.velthon.home.ui.AppIcon
import tech.velthon.home.ui.V
import tech.velthon.home.ui.VIcon
import tech.velthon.home.ui.VelthonIcon
import java.security.MessageDigest

// ================================================================ Recent apps

object Usage {
    fun allowed(ctx: Context): Boolean {
        val ops = ctx.getSystemService(AppOpsManager::class.java)
        @Suppress("DEPRECATION")
        val m = if (Build.VERSION.SDK_INT >= 29) ops.unsafeCheckOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), ctx.packageName)
        else ops.checkOpNoThrow(AppOpsManager.OPSTR_GET_USAGE_STATS, Process.myUid(), ctx.packageName)
        return m == AppOpsManager.MODE_ALLOWED
    }
    fun ask(ctx: Context) = Apps.start(ctx, Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS))

    /** Apps used in the last 3 days, newest first. */
    suspend fun recent(ctx: Context, all: List<AppEntry>): List<Pair<AppEntry, Long>> = withContext(Dispatchers.IO) {
        val um = ctx.getSystemService(UsageStatsManager::class.java)
        val now = System.currentTimeMillis()
        val stats = runCatching { um.queryUsageStats(UsageStatsManager.INTERVAL_DAILY, now - 3 * 86_400_000L, now) }.getOrNull().orEmpty()
        val skip = setOf(ctx.packageName)
        stats.filter { it.lastTimeUsed > 0 && it.packageName !in skip && it.totalTimeInForeground > 0 }
            .sortedByDescending { it.lastTimeUsed }
            .mapNotNull { s -> all.firstOrNull { it.component.packageName == s.packageName && !it.clone }?.let { it to s.lastTimeUsed } }
            .distinctBy { it.first.component.packageName }.take(20)
    }

    /** Minutes in each app today. */
    suspend fun today(ctx: Context, all: List<AppEntry>): List<Pair<AppEntry, Long>> = withContext(Dispatchers.IO) {
        val um = ctx.getSystemService(UsageStatsManager::class.java)
        val c = java.util.Calendar.getInstance().apply { set(java.util.Calendar.HOUR_OF_DAY, 0); set(java.util.Calendar.MINUTE, 0) }
        val m = runCatching { um.queryAndAggregateUsageStats(c.timeInMillis, System.currentTimeMillis()) }.getOrNull().orEmpty()
        m.values.filter { it.totalTimeInForeground > 60_000 && it.packageName != ctx.packageName }
            .mapNotNull { s -> all.firstOrNull { it.component.packageName == s.packageName && !it.clone }?.let { it to s.totalTimeInForeground } }
            .sortedByDescending { it.second }.take(12)
    }
}

class RecentsActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge(); super.onCreate(savedInstanceState)
        overridePendingTransition(android.R.anim.fade_in, android.R.anim.fade_out)
        setContent { Recents(onClose = { finish() }) }
    }
}

@Composable
private fun Recents(onClose: () -> Unit) {
    val ctx = LocalContext.current
    val all by produceState(emptyList<AppEntry>()) { value = withContext(Dispatchers.IO) { Apps.load(ctx) } }
    var ok by remember { mutableStateOf(Usage.allowed(ctx)) }
    var hidden by remember { mutableStateOf(setOf<String>()) }
    val list by produceState(emptyList<Pair<AppEntry, Long>>(), all, ok) { value = if (ok && all.isNotEmpty()) Usage.recent(ctx, all) else emptyList() }
    val used by produceState(emptyList<Pair<AppEntry, Long>>(), all, ok) { value = if (ok && all.isNotEmpty()) Usage.today(ctx, all) else emptyList() }
    val am = remember { ctx.getSystemService(ActivityManager::class.java) }
    BackHandler { onClose() }
    Box(Modifier.fillMaxSize().background(Color.Black.copy(alpha = .92f)).clickable(onClick = onClose)) {
        Column(Modifier.fillMaxSize().systemBarsPadding()) {
            Row(Modifier.fillMaxWidth().padding(22.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("Recent", color = V.Cream, fontFamily = V.Sans, fontSize = 30.sp, modifier = Modifier.weight(1f))
                val mem = remember { ActivityManager.MemoryInfo().also { am.getMemoryInfo(it) } }
                Text("${mem.availMem / 1_048_576} MB free", color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp)
            }
            if (!ok) {
                Column(Modifier.padding(16.dp).fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(V.Card).clickable { Usage.ask(ctx); ok = Usage.allowed(ctx) }.padding(18.dp)) {
                    Text("Allow usage access", color = V.Cream, fontFamily = V.Sans, fontSize = 16.sp)
                    Text("So VELTHON can show your recent apps and screen time. Tap, find VELTHON, switch it on.", color = V.Muted, fontFamily = V.Sans, fontSize = 13.sp, modifier = Modifier.padding(top = 4.dp))
                }
                return@Column
            }
            val shown = list.filter { it.first.component.packageName !in hidden }
            if (shown.isEmpty()) Text("No recent apps", color = V.Dim, fontFamily = V.Sans, fontSize = 15.sp, modifier = Modifier.padding(22.dp))
            LazyRow(Modifier.weight(1f), contentPadding = PaddingValues(horizontal = 22.dp), horizontalArrangement = Arrangement.spacedBy(16.dp), verticalAlignment = Alignment.CenterVertically) {
                items(shown, key = { it.first.component.packageName }) { (app, at) ->
                    var dy by remember { mutableFloatStateOf(0f) }
                    Column(
                        Modifier.width(220.dp).fillMaxHeight(.8f).graphicsLayer { translationY = dy; alpha = 1f - (-dy / 900f).coerceIn(0f, .9f) }
                            .clip(RoundedCornerShape(30.dp)).background(V.Card).border(1.dp, V.GoldEdge, RoundedCornerShape(30.dp))
                            .pointerInput(app) {
                                detectVerticalDragGestures(onDragEnd = {
                                    if (dy < -250) { hidden = hidden + app.component.packageName; runCatching { am.killBackgroundProcesses(app.component.packageName) } }
                                    dy = 0f
                                }) { c, d -> c.consume(); dy = (dy + d).coerceAtMost(0f) }
                            }
                            .clickable { Apps.launch(ctx, app); onClose() }.padding(22.dp),
                        horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center,
                    ) {
                        AppIcon(app, 96.dp)
                        Text(app.label, color = V.Cream, fontFamily = V.Sans, fontSize = 20.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(top = 18.dp))
                        Text(ago(at), color = V.Gold, fontFamily = V.Sans, fontSize = 13.sp, modifier = Modifier.padding(top = 4.dp))
                        Spacer(Modifier.height(30.dp))
                        Text("Swipe up to close", color = V.Dim, fontFamily = V.Sans, fontSize = 11.sp)
                    }
                }
            }
            if (used.isNotEmpty()) {
                val total = used.sumOf { it.second }
                Text("SCREEN TIME TODAY · ${total / 3_600_000}h ${total / 60_000 % 60}m", color = V.Gold, fontFamily = V.Sans, fontSize = 11.sp, letterSpacing = 1.4.sp, modifier = Modifier.padding(start = 22.dp, bottom = 8.dp))
                LazyRow(contentPadding = PaddingValues(horizontal = 22.dp), horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                    items(used, key = { "u" + it.first.component.packageName }) { (app, ms) ->
                        Column(horizontalAlignment = Alignment.CenterHorizontally) {
                            AppIcon(app, 46.dp)
                            Text("${ms / 60_000}m", color = V.Muted, fontFamily = V.Sans, fontSize = 11.sp, modifier = Modifier.padding(top = 4.dp))
                        }
                    }
                }
            }
            Row(Modifier.fillMaxWidth().padding(22.dp), horizontalArrangement = Arrangement.Center) {
                Text("Clear all", color = V.Ink, fontFamily = V.Sans, fontSize = 15.sp, modifier = Modifier.clip(RoundedCornerShape(22.dp)).background(V.Gold).clickable {
                    list.forEach { runCatching { am.killBackgroundProcesses(it.first.component.packageName) } }
                    hidden = list.map { it.first.component.packageName }.toSet()
                    android.widget.Toast.makeText(ctx, "Background apps closed", android.widget.Toast.LENGTH_SHORT).show()
                }.padding(horizontal = 26.dp, vertical = 12.dp))
            }
        }
    }
}

private fun ago(t: Long): String {
    val m = (System.currentTimeMillis() - t) / 60_000
    return when { m < 1 -> "Just now"; m < 60 -> "$m min ago"; m < 1440 -> "${m / 60} h ago"; else -> "${m / 1440} d ago" }
}

// ================================================================ App lock

object AppLock {
    private fun p(ctx: Context) = ctx.getSharedPreferences("vlock", Context.MODE_PRIVATE)
    fun locked(ctx: Context): Set<String> = p(ctx).getStringSet("apps", emptySet()) ?: emptySet()
    fun setLocked(ctx: Context, pkg: String, on: Boolean) = p(ctx).edit().putStringSet("apps", if (on) locked(ctx) + pkg else locked(ctx) - pkg).apply()
    fun hasPin(ctx: Context) = p(ctx).contains("pin")
    fun setPin(ctx: Context, pin: String) = p(ctx).edit().putString("pin", hash(pin)).apply()
    fun check(ctx: Context, pin: String) = p(ctx).getString("pin", null) == hash(pin)
    private fun hash(s: String) = MessageDigest.getInstance("SHA-256").digest(("velthon:" + s).toByteArray()).joinToString("") { "%02x".format(it) }

    /** Apps unlocked stay open until the screen turns off or 5 minutes pass. */
    private val unlockedAt = HashMap<String, Long>()
    fun unlocked(pkg: String) = (unlockedAt[pkg] ?: 0) > System.currentTimeMillis() - 5 * 60_000
    fun markUnlocked(pkg: String) { unlockedAt[pkg] = System.currentTimeMillis() }
    fun relockAll() = unlockedAt.clear()

    /** Called by the VELTHON shade service when another app comes to the front. */
    fun onForeground(ctx: Context, pkg: String) {
        if (pkg == ctx.packageName || pkg !in locked(ctx) || unlocked(pkg) || !hasPin(ctx)) return
        runCatching { ctx.startActivity(Intent(ctx, LockAppActivity::class.java).putExtra("pkg", pkg).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_NO_ANIMATION)) }
    }
}

class LockAppActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge(); super.onCreate(savedInstanceState)
        val pkg = intent.getStringExtra("pkg") ?: return finish()
        val label = runCatching { packageManager.getApplicationLabel(packageManager.getApplicationInfo(pkg, 0)).toString() }.getOrDefault("This app")
        setContent {
            PinPad(title = "Unlock $label", subtitle = "Enter your VELTHON PIN", onBiometric = { bio(pkg) }, onBack = { goHome() }) { pin ->
                if (AppLock.check(this, pin)) { AppLock.markUnlocked(pkg); finish(); true } else false
            }
        }
        if (Build.VERSION.SDK_INT >= 29) bio(pkg)
    }

    private fun bio(pkg: String) {
        if (Build.VERSION.SDK_INT < 28) return
        runCatching {
            BiometricPrompt.Builder(this).setTitle("Unlock").setSubtitle("Use your fingerprint").setNegativeButton("Use PIN", mainExecutor) { _, _ -> }.build()
                .authenticate(CancellationSignal(), mainExecutor, object : BiometricPrompt.AuthenticationCallback() {
                    override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult?) { AppLock.markUnlocked(pkg); finish() }
                })
        }
    }

    private fun goHome() { startActivity(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); finish() }
    @Deprecated("Deprecated in Java") override fun onBackPressed() { goHome() }
}

@Composable
fun PinPad(title: String, subtitle: String, onBiometric: (() -> Unit)? = null, onBack: () -> Unit, onPin: (String) -> Boolean) {
    var pin by remember { mutableStateOf("") }
    var wrong by remember { mutableStateOf(false) }
    BackHandler { onBack() }
    Column(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding().padding(24.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        Spacer(Modifier.height(50.dp))
        VelthonIcon(VIcon.Vault, 48.dp, line = V.Gold, accent = V.Gold)
        Text(title, color = V.Cream, fontFamily = V.Sans, fontSize = 22.sp, modifier = Modifier.padding(top = 16.dp))
        Text(if (wrong) "Wrong PIN, try again" else subtitle, color = if (wrong) Color(0xFFE5484D) else V.Muted, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.padding(top = 6.dp))
        Row(Modifier.padding(vertical = 26.dp), horizontalArrangement = Arrangement.spacedBy(16.dp)) {
            repeat(4) { i -> Box(Modifier.size(16.dp).clip(CircleShape).background(if (i < pin.length) V.Gold else V.CardEdge)) }
        }
        Spacer(Modifier.weight(1f))
        val keys = listOf("1", "2", "3", "4", "5", "6", "7", "8", "9", if (onBiometric != null) "☝" else "", "0", "⌫")
        keys.chunked(3).forEach { row ->
            Row(Modifier.padding(vertical = 8.dp), horizontalArrangement = Arrangement.spacedBy(26.dp)) {
                row.forEach { k ->
                    Box(Modifier.size(76.dp).clip(CircleShape).background(if (k.isBlank()) Color.Transparent else V.Card).clickable(enabled = k.isNotBlank()) {
                        when (k) {
                            "⌫" -> pin = pin.dropLast(1)
                            "☝" -> onBiometric?.invoke()
                            else -> if (pin.length < 4) {
                                pin += k; wrong = false
                                if (pin.length == 4) { if (!onPin(pin)) { wrong = true }; pin = "" }
                            }
                        }
                    }, contentAlignment = Alignment.Center) { Text(k, color = V.Cream, fontFamily = V.Sans, fontSize = 28.sp) }
                }
            }
        }
        Spacer(Modifier.height(30.dp))
    }
}

class AppLockActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge(); super.onCreate(savedInstanceState)
        setContent { AppLockSettings(onClose = { finish() }) }
    }
}

@Composable
private fun AppLockSettings(onClose: () -> Unit) {
    val ctx = LocalContext.current
    var setting by remember { mutableStateOf(!AppLock.hasPin(ctx)) }
    var first by remember { mutableStateOf<String?>(null) }
    var unlocked by remember { mutableStateOf(!AppLock.hasPin(ctx)) }
    var ver by remember { mutableIntStateOf(0) }
    if (!unlocked) { PinPad("App lock", "Enter your PIN", onBack = onClose) { if (AppLock.check(ctx, it)) { unlocked = true; true } else false }; return }
    if (setting) {
        PinPad(if (first == null) "Choose a 4-digit PIN" else "Enter it again", "This PIN unlocks your locked apps", onBack = { if (AppLock.hasPin(ctx)) setting = false else onClose() }) { p ->
            val f = first
            when {
                f == null -> { first = p; true }
                f == p -> { AppLock.setPin(ctx, p); setting = false; first = null; true }
                else -> { first = null; false }
            }
        }
        return
    }
    val apps by produceState(emptyList<AppEntry>()) { value = withContext(Dispatchers.IO) { Apps.load(ctx).filter { !it.clone && it.component.packageName != ctx.packageName }.distinctBy { it.component.packageName } } }
    val locked = remember(ver) { AppLock.locked(ctx) }
    Column(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding()) {
        Text("App lock", color = V.Cream, fontFamily = V.Sans, fontSize = 30.sp, modifier = Modifier.padding(start = 22.dp, top = 22.dp))
        Text("Locked apps ask for your PIN or fingerprint. Needs “VELTHON shade” switched on.", color = V.Muted, fontFamily = V.Sans, fontSize = 13.sp, modifier = Modifier.padding(horizontal = 22.dp, vertical = 8.dp))
        Text("Change PIN", color = V.Gold, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.padding(start = 22.dp, bottom = 8.dp).clickable { setting = true })
        LazyColumn(contentPadding = PaddingValues(bottom = 30.dp)) {
            items(apps.sortedBy { it.label.lowercase() }, key = { it.component.packageName }) { a ->
                val on = a.component.packageName in locked
                Row(Modifier.fillMaxWidth().clickable { AppLock.setLocked(ctx, a.component.packageName, !on); ver++ }.padding(horizontal = 20.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                    AppIcon(a, 44.dp)
                    Text(a.label, color = V.Cream, fontFamily = V.Sans, fontSize = 16.sp, modifier = Modifier.padding(start = 14.dp).weight(1f))
                    Switch(on) { AppLock.setLocked(ctx, a.component.packageName, it); ver++ }
                }
            }
        }
    }
}

// ================================================================ Edge panel

@Composable
fun EdgePanel(apps: List<AppEntry>, onTool: (String) -> Unit, onApp: (AppEntry) -> Unit, onClose: () -> Unit) {
    Box(Modifier.fillMaxSize().background(Color.Black.copy(alpha = .35f)).clickable(onClick = onClose)) {
        Column(
            Modifier.align(Alignment.CenterEnd).padding(end = 10.dp).width(96.dp).clip(RoundedCornerShape(30.dp)).background(V.Bg.copy(alpha = .94f))
                .border(1.dp, V.GoldEdge, RoundedCornerShape(30.dp)).clickable(enabled = false) {}.padding(vertical = 16.dp),
            horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("VELTHON", color = V.Gold, fontFamily = V.Sans, fontSize = 9.sp, letterSpacing = 2.sp)
            apps.take(6).forEach { a -> Box(Modifier.clickable { onApp(a) }) { AppIcon(a, 54.dp) } }
            Box(Modifier.width(40.dp).height(1.dp).background(V.CardEdge))
            listOf(VIcon.Flashlight to "torch", VIcon.Display to "shot", VIcon.Calc to "calc", VIcon.Record to "rec", VIcon.Vault to "lock").forEach { (i, t) ->
                Box(Modifier.size(48.dp).clip(CircleShape).background(V.Card).clickable { onTool(t) }, contentAlignment = Alignment.Center) { VelthonIcon(i, 22.dp, line = V.Cream, accent = V.Gold) }
            }
        }
    }
}

object Edge {
    private fun p(ctx: Context) = ctx.getSharedPreferences("velthon", Context.MODE_PRIVATE)
    fun enabled(ctx: Context) = p(ctx).getBoolean("edge", true)
    fun setEnabled(ctx: Context, on: Boolean) = p(ctx).edit().putBoolean("edge", on).apply()
}

// ================================================================ VELTHON sounds

object VSounds {
    /** Copies VELTHON's own tones into the phone's sound library and makes them the default ringtone, notification and alarm. */
    fun install(ctx: Context): Boolean {
        if (!Settings.System.canWrite(ctx)) { Apps.start(ctx, Intent(Settings.ACTION_MANAGE_WRITE_SETTINGS, Uri.parse("package:${ctx.packageName}"))); return false }
        val jobs = listOf(
            Triple("velthon_ring", RingtoneManager.TYPE_RINGTONE, "Ringtones"),
            Triple("velthon_notify", RingtoneManager.TYPE_NOTIFICATION, "Notifications"),
            Triple("velthon_alarm", RingtoneManager.TYPE_ALARM, "Alarms"),
        )
        var ok = true
        jobs.forEach { (raw, type, dir) ->
            val res = ctx.resources.getIdentifier(raw, "raw", ctx.packageName)
            if (res == 0) { ok = false; return@forEach }
            val name = when (type) { RingtoneManager.TYPE_RINGTONE -> "VELTHON Ring"; RingtoneManager.TYPE_NOTIFICATION -> "VELTHON Notify"; else -> "VELTHON Alarm" }
            val uri = runCatching {
                // reuse if already copied
                ctx.contentResolver.query(MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, arrayOf(MediaStore.Audio.Media._ID), "${MediaStore.Audio.Media.TITLE}=?", arrayOf(name), null)?.use {
                    if (it.moveToFirst()) android.content.ContentUris.withAppendedId(MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, it.getLong(0)) else null
                } ?: run {
                    val v = ContentValues().apply {
                        put(MediaStore.Audio.Media.DISPLAY_NAME, "$name.wav"); put(MediaStore.Audio.Media.TITLE, name); put(MediaStore.Audio.Media.MIME_TYPE, "audio/wav")
                        if (Build.VERSION.SDK_INT >= 29) put(MediaStore.Audio.Media.RELATIVE_PATH, dir)
                        put(MediaStore.Audio.Media.IS_RINGTONE, type == RingtoneManager.TYPE_RINGTONE); put(MediaStore.Audio.Media.IS_NOTIFICATION, type == RingtoneManager.TYPE_NOTIFICATION)
                        put(MediaStore.Audio.Media.IS_ALARM, type == RingtoneManager.TYPE_ALARM); put(MediaStore.Audio.Media.IS_MUSIC, false)
                    }
                    val u = ctx.contentResolver.insert(MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, v)!!
                    ctx.contentResolver.openOutputStream(u)!!.use { out -> ctx.resources.openRawResource(res).use { it.copyTo(out) } }
                    u
                }
            }.getOrNull()
            if (uri == null || runCatching { RingtoneManager.setActualDefaultRingtoneUri(ctx, type, uri) }.isFailure) ok = false
        }
        return ok
    }
}
