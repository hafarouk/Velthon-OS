package tech.velthon.home.clock

import android.app.AlarmManager
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.media.AudioAttributes
import android.media.MediaPlayer
import android.media.RingtoneManager
import android.os.Build
import android.os.Bundle
import android.os.VibrationEffect
import android.os.Vibrator
import android.view.WindowManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.gestures.snapping.rememberSnapFlingBehavior
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.animation.core.animateFloat
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.app.NotificationCompat
import kotlinx.coroutines.delay
import org.json.JSONArray
import org.json.JSONObject
import tech.velthon.home.R
import tech.velthon.home.common.Tabs
import tech.velthon.home.phone.Empty
import tech.velthon.home.ui.V
import tech.velthon.home.ui.VIcon
import tech.velthon.home.ui.VelthonIcon
import java.time.LocalDateTime
import java.time.ZoneId
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.util.Calendar
import kotlin.math.cos
import kotlin.math.roundToInt
import kotlin.math.sin

// ---------------------------------------------------------------- Alarm store

/** days: 1 = Monday … 7 = Sunday. Empty means "once". */
data class Alarm(val id: Int, val hour: Int, val minute: Int, val days: Set<Int>, val label: String, val on: Boolean, val vibrate: Boolean = true)

object Alarms {
    const val TIMER_ID = 999_001
    private fun prefs(ctx: Context) = ctx.getSharedPreferences("vclock", Context.MODE_PRIVATE)

    fun all(ctx: Context): List<Alarm> {
        val a = JSONArray(prefs(ctx).getString("alarms", "[]"))
        return (0 until a.length()).map { i ->
            val o = a.getJSONObject(i)
            val d = o.optJSONArray("days") ?: JSONArray()
            Alarm(o.getInt("id"), o.getInt("h"), o.getInt("m"), (0 until d.length()).map { d.getInt(it) }.toSet(), o.optString("label"), o.optBoolean("on", true), o.optBoolean("vib", true))
        }.sortedBy { it.hour * 60 + it.minute }
    }

    private fun save(ctx: Context, list: List<Alarm>) {
        val a = JSONArray()
        list.forEach { x -> a.put(JSONObject().put("id", x.id).put("h", x.hour).put("m", x.minute).put("days", JSONArray(x.days.toList())).put("label", x.label).put("on", x.on).put("vib", x.vibrate)) }
        prefs(ctx).edit().putString("alarms", a.toString()).apply()
    }

    fun put(ctx: Context, x: Alarm) { save(ctx, all(ctx).filter { it.id != x.id } + x); schedule(ctx, x) }
    fun delete(ctx: Context, id: Int) { cancel(ctx, id); save(ctx, all(ctx).filter { it.id != id }) }
    fun get(ctx: Context, id: Int) = all(ctx).firstOrNull { it.id == id }
    fun newId(ctx: Context) = (all(ctx).maxOfOrNull { it.id } ?: 0) + 1

    fun next(x: Alarm, from: Long = System.currentTimeMillis()): Long {
        val c = Calendar.getInstance().apply { timeInMillis = from; set(Calendar.HOUR_OF_DAY, x.hour); set(Calendar.MINUTE, x.minute); set(Calendar.SECOND, 0); set(Calendar.MILLISECOND, 0) }
        repeat(8) {
            if (c.timeInMillis > from) {
                val dow = ((c.get(Calendar.DAY_OF_WEEK) + 5) % 7) + 1  // Mon=1 … Sun=7
                if (x.days.isEmpty() || dow in x.days) return c.timeInMillis
            }
            c.add(Calendar.DAY_OF_YEAR, 1)
        }
        return c.timeInMillis
    }

    private fun pi(ctx: Context, id: Int) = PendingIntent.getBroadcast(
        ctx, id, Intent(ctx, AlarmReceiver::class.java).putExtra("id", id),
        PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
    )

    private fun show(ctx: Context) = PendingIntent.getActivity(ctx, 0, Intent(ctx, ClockActivity::class.java), PendingIntent.FLAG_IMMUTABLE)

    fun at(ctx: Context, id: Int, time: Long) {
        val am = ctx.getSystemService(AlarmManager::class.java)
        runCatching { am.setAlarmClock(AlarmManager.AlarmClockInfo(time, show(ctx)), pi(ctx, id)) }
            .onFailure { am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, time, pi(ctx, id)) }
    }

    fun schedule(ctx: Context, x: Alarm) { if (x.on) at(ctx, x.id, next(x)) else cancel(ctx, x.id) }
    fun cancel(ctx: Context, id: Int) = ctx.getSystemService(AlarmManager::class.java).cancel(pi(ctx, id))
    fun rescheduleAll(ctx: Context) {
        all(ctx).forEach { schedule(ctx, it) }
        Timer.end(ctx).takeIf { it > System.currentTimeMillis() }?.let { at(ctx, TIMER_ID, it) }
    }

    fun inWords(t: Long): String {
        val mins = ((t - System.currentTimeMillis()) / 60000).toInt() + 1
        val d = mins / 1440; val h = (mins % 1440) / 60; val m = mins % 60
        return "Rings in " + listOfNotNull(if (d > 0) "${d}d" else null, if (h > 0) "${h}h" else null, "${m}m").joinToString(" ")
    }
}

object Timer {
    private fun p(ctx: Context) = ctx.getSharedPreferences("vclock", Context.MODE_PRIVATE)
    fun end(ctx: Context) = p(ctx).getLong("timerEnd", 0L)
    fun paused(ctx: Context) = p(ctx).getLong("timerLeft", 0L)
    fun start(ctx: Context, ms: Long) {
        val e = System.currentTimeMillis() + ms
        p(ctx).edit().putLong("timerEnd", e).putLong("timerLeft", 0L).apply()
        Alarms.at(ctx, Alarms.TIMER_ID, e)
    }
    fun pause(ctx: Context) {
        val left = (end(ctx) - System.currentTimeMillis()).coerceAtLeast(0)
        p(ctx).edit().putLong("timerEnd", 0L).putLong("timerLeft", left).apply(); Alarms.cancel(ctx, Alarms.TIMER_ID)
    }
    fun reset(ctx: Context) { p(ctx).edit().putLong("timerEnd", 0L).putLong("timerLeft", 0L).apply(); Alarms.cancel(ctx, Alarms.TIMER_ID) }
}

// ---------------------------------------------------------------- Ringing

class AlarmReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, i: Intent) {
        val id = i.getIntExtra("id", 0)
        val label: String
        if (id == Alarms.TIMER_ID) { label = "Time’s up"; Timer.reset(ctx) }
        else if (id >= 500_000) label = ctx.getSharedPreferences("vclock", Context.MODE_PRIVATE).getString("snooze_$id", null) ?: "Alarm"
        else {
            val a = Alarms.get(ctx, id) ?: return
            label = a.label.ifBlank { "Alarm" }
            if (a.days.isEmpty()) Alarms.put(ctx, a.copy(on = false)) else Alarms.schedule(ctx, a)
        }
        ring(ctx, id, label)
    }

    companion object {
        const val CHANNEL = "velthon_alarm"
        fun ring(ctx: Context, id: Int, label: String) {
            val nm = ctx.getSystemService(NotificationManager::class.java)
            if (Build.VERSION.SDK_INT >= 26 && nm.getNotificationChannel(CHANNEL) == null) {
                nm.createNotificationChannel(NotificationChannel(CHANNEL, "Alarms and timers", NotificationManager.IMPORTANCE_HIGH).apply { setSound(null, null); setBypassDnd(true) })
            }
            val open = Intent(ctx, RingActivity::class.java).putExtra("id", id).putExtra("label", label).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_NO_USER_ACTION)
            val full = PendingIntent.getActivity(ctx, id, open, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
            val n = NotificationCompat.Builder(ctx, CHANNEL).setSmallIcon(R.mipmap.ic_launcher).setContentTitle(label)
                .setContentText(java.text.SimpleDateFormat("h:mm a", java.util.Locale.getDefault()).format(java.util.Date()))
                .setCategory(NotificationCompat.CATEGORY_ALARM).setPriority(NotificationCompat.PRIORITY_MAX)
                .setFullScreenIntent(full, true).setContentIntent(full).setOngoing(true).build()
            runCatching { nm.notify(id, n) }
            runCatching { ctx.startActivity(open) }
        }
    }
}

class RingActivity : ComponentActivity() {
    private var player: MediaPlayer? = null
    private var vib: Vibrator? = null
    private var id = 0

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (Build.VERSION.SDK_INT >= 27) { setShowWhenLocked(true); setTurnScreenOn(true) }
        @Suppress("DEPRECATION") window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON or WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED or WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON)
        id = intent.getIntExtra("id", 0)
        val label = intent.getStringExtra("label") ?: "Alarm"
        startSound(Alarms.get(this, id)?.vibrate ?: true)
        setContent { RingScreen(label, canSnooze = id != Alarms.TIMER_ID, onSnooze = { snooze() }, onStop = { stop() }) }
    }

    private fun startSound(vibrate: Boolean) {
        val uri = Sounds.alarmUri(this)
        player = runCatching {
            MediaPlayer().apply {
                setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build())
                setDataSource(this@RingActivity, uri); isLooping = true; prepare(); start()
            }
        }.getOrNull()
        if (vibrate) {
            vib = getSystemService(Vibrator::class.java)
            if (Build.VERSION.SDK_INT >= 26) vib?.vibrate(VibrationEffect.createWaveform(longArrayOf(0, 600, 400), 0))
        }
    }

    private fun quiet() {
        runCatching { player?.stop(); player?.release() }; player = null; vib?.cancel()
        getSystemService(NotificationManager::class.java).cancel(id)
    }
    private fun stop() { quiet(); finish() }
    private fun snooze() {
        quiet()
        Alarms.at(this, 500_000 + id, System.currentTimeMillis() + 10 * 60_000L)
        getSharedPreferences("vclock", MODE_PRIVATE).edit().putString("snooze_${500_000 + id}", intent.getStringExtra("label")).apply()
        finish()
    }
    override fun onDestroy() { quiet(); super.onDestroy() }
}

/** VELTHON's own alarm sound, falling back to the phone's alarm tone. */
object Sounds {
    fun alarmUri(ctx: Context): android.net.Uri {
        val own = runCatching { android.net.Uri.parse("android.resource://${ctx.packageName}/raw/velthon_alarm") }.getOrNull()
        val hasOwn = ctx.resources.getIdentifier("velthon_alarm", "raw", ctx.packageName) != 0
        return if (hasOwn && own != null) own else RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM) ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE)
    }
}

@Composable
private fun RingScreen(label: String, canSnooze: Boolean, onSnooze: () -> Unit, onStop: () -> Unit) {
    val now by produceState(System.currentTimeMillis()) { while (true) { value = System.currentTimeMillis(); delay(1000) } }
    val pulse by rememberInfiniteTransitionFloat()
    val clockFont = remember { FontFamily(androidx.compose.ui.text.font.Font(R.font.clock_sofia)) }
    var drag by remember { mutableFloatStateOf(0f) }
    Column(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding().padding(28.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        Spacer(Modifier.height(60.dp))
        Text(label.uppercase(), color = V.Gold, fontFamily = V.Sans, fontSize = 14.sp, letterSpacing = 3.sp)
        Text(java.text.SimpleDateFormat("h:mm", java.util.Locale.getDefault()).format(java.util.Date(now)), color = V.Cream, fontFamily = clockFont, fontSize = 120.sp)
        Spacer(Modifier.weight(1f))
        Box(Modifier.size((120 + 40 * pulse).dp).clip(CircleShape).background(V.Gold.copy(alpha = .15f)), contentAlignment = Alignment.Center) {
            Box(Modifier.size(96.dp).clip(CircleShape).background(V.Gold), contentAlignment = Alignment.Center) { VelthonIcon(VIcon.Clock, 42.dp, line = V.Ink, accent = V.Ink) }
        }
        Spacer(Modifier.weight(1f))
        // slide to stop
        Box(
            Modifier.fillMaxWidth().height(72.dp).clip(RoundedCornerShape(36.dp)).background(V.Surface2).border(1.dp, V.GoldEdge, RoundedCornerShape(36.dp))
                .pointerInput(Unit) { detectHorizontalDragGestures(onDragEnd = { if (drag > size.width * 0.55f) onStop() else drag = 0f }) { c, d -> c.consume(); drag = (drag + d).coerceIn(0f, size.width.toFloat()) } },
            contentAlignment = Alignment.CenterStart,
        ) {
            Text("Slide to stop  ›››", color = V.Muted, fontFamily = V.Sans, fontSize = 16.sp, modifier = Modifier.align(Alignment.Center))
            Box(Modifier.offset { IntOffset(drag.roundToInt(), 0) }.padding(6.dp).size(60.dp).clip(CircleShape).background(V.Gold).clickable(onClick = onStop), contentAlignment = Alignment.Center) {
                Text("✕", color = V.Ink, fontSize = 22.sp, fontWeight = FontWeight.Bold)
            }
        }
        if (canSnooze) Text("Snooze 10 min", color = V.Gold, fontFamily = V.Sans, fontSize = 17.sp, modifier = Modifier.padding(top = 18.dp).clip(RoundedCornerShape(20.dp)).clickable(onClick = onSnooze).padding(horizontal = 24.dp, vertical = 12.dp))
        Spacer(Modifier.height(20.dp))
    }
}

@Composable
private fun rememberInfiniteTransitionFloat(): State<Float> =
    androidx.compose.animation.core.rememberInfiniteTransition(label = "p").animateFloat(
        0f, 1f, androidx.compose.animation.core.infiniteRepeatable(androidx.compose.animation.core.tween(900), androidx.compose.animation.core.RepeatMode.Reverse), label = "p",
    )

// ---------------------------------------------------------------- App

class ClockActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge(); super.onCreate(savedInstanceState)
        val start = when (intent?.action) {
            android.provider.AlarmClock.ACTION_SET_TIMER -> 2
            else -> 0
        }
        setContent { ClockApp(start) }
    }
}

@Composable
fun ClockApp(start: Int = 0) {
    var tab by rememberSaveable { mutableIntStateOf(start) }
    Column(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding()) {
        Text("Clock", color = V.Cream, fontFamily = V.Sans, fontSize = 30.sp, modifier = Modifier.padding(start = 22.dp, top = 22.dp, bottom = 10.dp))
        Tabs(listOf("Alarms", "World", "Timer", "Stopwatch"), tab) { tab = it }
        Box(Modifier.weight(1f).padding(top = 10.dp)) {
            when (tab) { 0 -> AlarmsTab(); 1 -> WorldTab(); 2 -> TimerTab(); else -> StopwatchTab() }
        }
    }
}

private val DAY = listOf("M", "T", "W", "T", "F", "S", "S")

@Composable
private fun AlarmsTab() {
    val ctx = LocalContext.current
    var ver by remember { mutableIntStateOf(0) }
    val list = remember(ver) { Alarms.all(ctx) }
    var editing by remember { mutableStateOf<Alarm?>(null) }
    val e = editing
    if (e != null) { AlarmEditor(e, onDone = { editing = null; ver++ }); return }
    Box(Modifier.fillMaxSize()) {
        if (list.isEmpty()) Empty("No alarms yet.\nTap + to add one.")
        LazyColumn(contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 110.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            items(list, key = { it.id }) { a ->
                Row(
                    Modifier.fillMaxWidth().clip(RoundedCornerShape(22.dp)).background(V.Card).border(1.dp, if (a.on) V.GoldEdge else V.CardEdge, RoundedCornerShape(22.dp))
                        .clickable { editing = a }.padding(18.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(Modifier.weight(1f)) {
                        Text(fmt(a.hour, a.minute), color = if (a.on) V.Cream else V.Dim, fontFamily = V.Sans, fontSize = 38.sp)
                        Text(
                            listOf(a.label, if (a.days.isEmpty()) "Once" else if (a.days.size == 7) "Every day" else if (a.days == setOf(1, 2, 3, 4, 5)) "Weekdays" else a.days.sorted().joinToString(" ") { listOf("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")[it - 1] })
                                .filter { it.isNotBlank() }.joinToString(" · "),
                            color = V.Muted, fontFamily = V.Sans, fontSize = 13.sp,
                        )
                        if (a.on) Text(Alarms.inWords(Alarms.next(a)), color = V.Gold, fontFamily = V.Sans, fontSize = 12.sp, modifier = Modifier.padding(top = 2.dp))
                    }
                    Switch(a.on) { Alarms.put(ctx, a.copy(on = it)); ver++ }
                }
            }
        }
        Fab(Modifier.align(Alignment.BottomEnd)) {
            val c = Calendar.getInstance()
            editing = Alarm(Alarms.newId(ctx), c.get(Calendar.HOUR_OF_DAY), (c.get(Calendar.MINUTE) / 5 * 5 + 5) % 60, emptySet(), "", true)
        }
    }
}

@Composable
private fun AlarmEditor(a: Alarm, onDone: () -> Unit) {
    val ctx = LocalContext.current
    var hour by remember { mutableIntStateOf(a.hour) }
    var minute by remember { mutableIntStateOf(a.minute) }
    var days by remember { mutableStateOf(a.days) }
    var label by remember { mutableStateOf(a.label) }
    var vibrate by remember { mutableStateOf(a.vibrate) }
    BackHandler { onDone() }
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(18.dp)) {
        Row(Modifier.fillMaxWidth().height(220.dp), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
            Wheel(24, hour, { "%02d".format(it) }) { hour = it }
            Text(":", color = V.Gold, fontFamily = V.Sans, fontSize = 54.sp, modifier = Modifier.padding(horizontal = 6.dp))
            Wheel(60, minute, { "%02d".format(it) }) { minute = it }
        }
        Text(Alarms.inWords(Alarms.next(a.copy(hour = hour, minute = minute, days = days))), color = V.Gold, fontFamily = V.Sans, fontSize = 13.sp, modifier = Modifier.align(Alignment.CenterHorizontally))
        Row(Modifier.fillMaxWidth().padding(vertical = 18.dp), horizontalArrangement = Arrangement.SpaceBetween) {
            DAY.forEachIndexed { i, d ->
                val on = (i + 1) in days
                Box(
                    Modifier.size(42.dp).clip(CircleShape).background(if (on) V.Gold else V.Card).border(1.dp, V.CardEdge, CircleShape)
                        .clickable { days = if (on) days - (i + 1) else days + (i + 1) },
                    contentAlignment = Alignment.Center,
                ) { Text(d, color = if (on) V.Ink else V.Cream, fontFamily = V.Sans, fontSize = 15.sp) }
            }
        }
        Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(V.Card).padding(16.dp)) {
            if (label.isEmpty()) Text("Label (e.g. Work)", color = V.Dim, fontFamily = V.Sans, fontSize = 16.sp)
            BasicTextField(label, { label = it }, singleLine = true, cursorBrush = SolidColor(V.Gold), textStyle = TextStyle(color = V.Cream, fontFamily = V.Sans, fontSize = 16.sp), modifier = Modifier.fillMaxWidth())
        }
        Row(Modifier.fillMaxWidth().padding(vertical = 14.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("Vibrate", color = V.Cream, fontFamily = V.Sans, fontSize = 16.sp, modifier = Modifier.weight(1f))
            Switch(vibrate) { vibrate = it }
        }
        Row(Modifier.fillMaxWidth().padding(top = 10.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            if (Alarms.get(ctx, a.id) != null) Pill("Delete", Modifier.weight(1f), Color(0xFFE5484D).copy(alpha = .15f), Color(0xFFE5484D)) { Alarms.delete(ctx, a.id); onDone() }
            Pill("Cancel", Modifier.weight(1f), V.Card, V.Cream) { onDone() }
            Pill("Save", Modifier.weight(1f), V.Gold, V.Ink) {
                Alarms.put(ctx, a.copy(hour = hour, minute = minute, days = days, label = label.trim(), on = true, vibrate = vibrate))
                android.widget.Toast.makeText(ctx, Alarms.inWords(Alarms.next(a.copy(hour = hour, minute = minute, days = days))), android.widget.Toast.LENGTH_SHORT).show()
                onDone()
            }
        }
    }
}

/** A scrolling number wheel that settles on a value. */
@Composable
fun Wheel(count: Int, value: Int, text: (Int) -> String, onChange: (Int) -> Unit) {
    val itemH = 64.dp
    val loops = 200
    val state = rememberLazyListState(initialFirstVisibleItemIndex = count * (loops / 2) + value - 1)
    val fling = rememberSnapFlingBehavior(state)
    val center by remember { derivedStateOf { (state.firstVisibleItemIndex + if (state.firstVisibleItemScrollOffset > 0) 1 else 0) + 1 } }
    LaunchedEffect(state.isScrollInProgress) { if (!state.isScrollInProgress) onChange((state.firstVisibleItemIndex + 1) % count) }
    Box(Modifier.width(100.dp).height(itemH * 3), contentAlignment = Alignment.Center) {
        Box(Modifier.fillMaxWidth().height(itemH).clip(RoundedCornerShape(18.dp)).background(V.Card).border(1.dp, V.GoldEdge, RoundedCornerShape(18.dp)))
        LazyColumn(state = state, flingBehavior = fling, modifier = Modifier.fillMaxSize()) {
            items(count * loops) { i ->
                val on = i == center
                Box(Modifier.fillMaxWidth().height(itemH), contentAlignment = Alignment.Center) {
                    Text(text(i % count), color = if (on) V.Cream else V.Dim, fontFamily = V.Sans, fontSize = if (on) 46.sp else 30.sp)
                }
            }
        }
    }
}

// ---------------------------------------------------------------- World

private val CITIES = listOf(
    "America/Toronto" to "Toronto", "America/Vancouver" to "Vancouver", "America/New_York" to "New York", "America/Los_Angeles" to "Los Angeles",
    "America/Mexico_City" to "Mexico City", "America/Sao_Paulo" to "São Paulo", "Europe/London" to "London", "Europe/Paris" to "Paris",
    "Europe/Berlin" to "Berlin", "Europe/Rome" to "Rome", "Europe/Madrid" to "Madrid", "Europe/Istanbul" to "Istanbul", "Europe/Moscow" to "Moscow",
    "Africa/Cairo" to "Cairo", "Africa/Lagos" to "Lagos", "Africa/Johannesburg" to "Johannesburg", "Asia/Riyadh" to "Riyadh", "Asia/Dubai" to "Dubai",
    "Asia/Kuwait" to "Kuwait", "Asia/Qatar" to "Doha", "Asia/Amman" to "Amman", "Asia/Beirut" to "Beirut", "Asia/Karachi" to "Karachi",
    "Asia/Kolkata" to "Mumbai", "Asia/Dhaka" to "Dhaka", "Asia/Bangkok" to "Bangkok", "Asia/Singapore" to "Singapore", "Asia/Manila" to "Manila",
    "Asia/Shanghai" to "Shanghai", "Asia/Hong_Kong" to "Hong Kong", "Asia/Seoul" to "Seoul", "Asia/Tokyo" to "Tokyo", "Australia/Sydney" to "Sydney",
    "Pacific/Auckland" to "Auckland", "Pacific/Honolulu" to "Honolulu",
)

@Composable
private fun WorldTab() {
    val ctx = LocalContext.current
    val prefs = remember { ctx.getSharedPreferences("vclock", Context.MODE_PRIVATE) }
    var zones by remember { mutableStateOf(prefs.getString("zones", "Europe/London,Africa/Cairo,Asia/Dubai,Asia/Tokyo")!!.split(",").filter { it.isNotBlank() }) }
    var adding by remember { mutableStateOf(false) }
    val now by produceState(System.currentTimeMillis()) { while (true) { value = System.currentTimeMillis(); delay(1000) } }
    fun save(z: List<String>) { zones = z; prefs.edit().putString("zones", z.joinToString(",")).apply() }
    if (adding) {
        var q by remember { mutableStateOf("") }
        BackHandler { adding = false }
        Column(Modifier.fillMaxSize().padding(horizontal = 16.dp)) {
            Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(V.Card).padding(16.dp)) {
                if (q.isEmpty()) Text("Search a city", color = V.Dim, fontFamily = V.Sans, fontSize = 16.sp)
                BasicTextField(q, { q = it }, singleLine = true, cursorBrush = SolidColor(V.Gold), textStyle = TextStyle(color = V.Cream, fontFamily = V.Sans, fontSize = 16.sp), modifier = Modifier.fillMaxWidth())
            }
            LazyColumn(Modifier.padding(top = 8.dp)) {
                items(CITIES.filter { it.second.contains(q, true) && it.first !in zones }) { (z, name) ->
                    Text(name, color = V.Cream, fontFamily = V.Sans, fontSize = 17.sp, modifier = Modifier.fillMaxWidth().clickable { save(zones + z); adding = false }.padding(vertical = 14.dp, horizontal = 6.dp))
                }
            }
        }
        return
    }
    val local = ZonedDateTime.now()
    Box(Modifier.fillMaxSize()) {
        LazyColumn(contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 110.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            item {
                Column(Modifier.fillMaxWidth().padding(vertical = 10.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    AnalogClock(now, Modifier.size(200.dp))
                    Text(local.format(DateTimeFormatter.ofPattern("EEEE, d MMMM")), color = V.Muted, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.padding(top = 10.dp))
                }
            }
            items(zones, key = { it }) { z ->
                val t = ZonedDateTime.now(ZoneId.of(z))
                val diffH = (t.offset.totalSeconds - local.offset.totalSeconds) / 3600.0
                val day = when { t.toLocalDate().isAfter(local.toLocalDate()) -> "Tomorrow"; t.toLocalDate().isBefore(local.toLocalDate()) -> "Yesterday"; else -> "Today" }
                Row(
                    Modifier.fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(V.Card).border(1.dp, V.CardEdge, RoundedCornerShape(20.dp)).padding(18.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(Modifier.weight(1f)) {
                        Text(CITIES.firstOrNull { it.first == z }?.second ?: z.substringAfter('/').replace('_', ' '), color = V.Cream, fontFamily = V.Sans, fontSize = 18.sp)
                        Text("$day, ${if (diffH >= 0) "+" else ""}${if (diffH % 1.0 == 0.0) diffH.toInt().toString() else diffH.toString()} h", color = V.Muted, fontFamily = V.Sans, fontSize = 13.sp)
                    }
                    Text(t.format(DateTimeFormatter.ofPattern("h:mm a")), color = V.Cream, fontFamily = V.Sans, fontSize = 26.sp)
                    Text("  ✕", color = V.Dim, fontSize = 16.sp, modifier = Modifier.clickable { save(zones - z) }.padding(6.dp))
                }
            }
        }
        Fab(Modifier.align(Alignment.BottomEnd)) { adding = true }
    }
}

@Composable
fun AnalogClock(now: Long, modifier: Modifier) {
    val c = Calendar.getInstance().apply { timeInMillis = now }
    val h = c.get(Calendar.HOUR) + c.get(Calendar.MINUTE) / 60f
    val m = c.get(Calendar.MINUTE) + c.get(Calendar.SECOND) / 60f
    val s = c.get(Calendar.SECOND).toFloat()
    val gold = V.Gold; val cream = V.Cream; val edge = V.CardEdge
    Canvas(modifier) {
        val r = size.minDimension / 2; val ctr = center
        drawCircle(edge, r, ctr, style = Stroke(2f))
        for (i in 0 until 12) {
            val a = Math.toRadians(i * 30.0 - 90).toFloat()
            drawLine(if (i % 3 == 0) gold else edge, Offset(ctr.x + cos(a) * r * .86f, ctr.y + sin(a) * r * .86f), Offset(ctr.x + cos(a) * r * .95f, ctr.y + sin(a) * r * .95f), strokeWidth = if (i % 3 == 0) 5f else 3f, cap = StrokeCap.Round)
        }
        fun hand(v: Float, max: Float, len: Float, w: Float, col: Color) {
            val a = Math.toRadians(v / max * 360.0 - 90).toFloat()
            drawLine(col, ctr, Offset(ctr.x + cos(a) * r * len, ctr.y + sin(a) * r * len), strokeWidth = w, cap = StrokeCap.Round)
        }
        hand(h, 12f, .5f, 10f, cream); hand(m, 60f, .75f, 6f, cream); hand(s, 60f, .85f, 2.5f, gold)
        drawCircle(gold, 7f, ctr)
    }
}

// ---------------------------------------------------------------- Timer

@Composable
private fun TimerTab() {
    val ctx = LocalContext.current
    var end by remember { mutableLongStateOf(Timer.end(ctx)) }
    var paused by remember { mutableLongStateOf(Timer.paused(ctx)) }
    var total by remember { mutableLongStateOf(ctx.getSharedPreferences("vclock", Context.MODE_PRIVATE).getLong("timerTotal", 0L)) }
    var h by remember { mutableIntStateOf(0) }
    var m by remember { mutableIntStateOf(5) }
    var s by remember { mutableIntStateOf(0) }
    val now by produceState(System.currentTimeMillis()) { while (true) { value = System.currentTimeMillis(); delay(200) } }
    val running = end > now
    val left = if (running) end - now else paused
    fun begin(ms: Long) {
        if (ms <= 0) return
        total = ms; ctx.getSharedPreferences("vclock", Context.MODE_PRIVATE).edit().putLong("timerTotal", ms).apply()
        Timer.start(ctx, ms); end = Timer.end(ctx); paused = 0
    }
    Column(Modifier.fillMaxSize().padding(18.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        if (running || paused > 0) {
            val frac = if (total > 0) left.toFloat() / total else 0f
            val gold = V.Gold; val edge = V.CardEdge
            Box(Modifier.size(270.dp), contentAlignment = Alignment.Center) {
                Canvas(Modifier.fillMaxSize()) {
                    drawArc(edge, 0f, 360f, false, style = Stroke(14f))
                    drawArc(gold, -90f, 360f * frac, false, style = Stroke(14f, cap = StrokeCap.Round))
                }
                Text(dur(left), color = V.Cream, fontFamily = V.Sans, fontSize = 52.sp)
            }
            Row(Modifier.padding(top = 30.dp), horizontalArrangement = Arrangement.spacedBy(14.dp)) {
                Pill("Reset", Modifier.width(140.dp), V.Card, V.Cream) { Timer.reset(ctx); end = 0; paused = 0 }
                if (running) Pill("Pause", Modifier.width(140.dp), V.Gold, V.Ink) { Timer.pause(ctx); end = 0; paused = Timer.paused(ctx) }
                else Pill("Resume", Modifier.width(140.dp), V.Gold, V.Ink) { Timer.start(ctx, paused); end = Timer.end(ctx); paused = 0 }
            }
            Pill("+1 min", Modifier.padding(top = 12.dp).width(140.dp), V.Card, V.Gold) {
                if (running) { total += 60_000; Timer.start(ctx, end - System.currentTimeMillis() + 60_000); end = Timer.end(ctx) } else { paused += 60_000; total += 60_000 }
            }
        } else {
            Row(Modifier.fillMaxWidth().height(220.dp), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
                Wheel(24, h, { "${it}h" }) { h = it }
                Spacer(Modifier.width(8.dp)); Wheel(60, m, { "${it}m" }) { m = it }
                Spacer(Modifier.width(8.dp)); Wheel(60, s, { "${it}s" }) { s = it }
            }
            Row(Modifier.padding(top = 16.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                listOf(1, 3, 5, 10, 15, 30).forEach { p -> Pill("$p min", Modifier, V.Card, V.Cream, small = true) { begin(p * 60_000L) } }
            }
            Pill("Start", Modifier.padding(top = 26.dp).width(200.dp), V.Gold, V.Ink) { begin(((h * 60 + m) * 60 + s) * 1000L) }
        }
    }
}

// ---------------------------------------------------------------- Stopwatch

@Composable
private fun StopwatchTab() {
    val prefs = LocalContext.current.getSharedPreferences("vclock", Context.MODE_PRIVATE)
    var startAt by remember { mutableLongStateOf(prefs.getLong("swStart", 0L)) }
    var acc by remember { mutableLongStateOf(prefs.getLong("swAcc", 0L)) }
    var laps by remember { mutableStateOf(prefs.getString("swLaps", "")!!.split(",").filter { it.isNotBlank() }.map { it.toLong() }) }
    val now by produceState(System.currentTimeMillis()) { while (true) { value = System.currentTimeMillis(); delay(31) } }
    val running = startAt > 0
    val elapsed = acc + if (running) now - startAt else 0
    fun persist() { prefs.edit().putLong("swStart", startAt).putLong("swAcc", acc).putString("swLaps", laps.joinToString(",")).apply() }
    Column(Modifier.fillMaxSize().padding(18.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        Text(sw(elapsed), color = V.Cream, fontFamily = V.Sans, fontSize = 58.sp, modifier = Modifier.padding(top = 40.dp, bottom = 30.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(14.dp)) {
            if (running) Pill("Lap", Modifier.width(140.dp), V.Card, V.Cream) { laps = listOf(elapsed) + laps; persist() }
            else Pill("Reset", Modifier.width(140.dp), V.Card, V.Cream) { acc = 0; laps = emptyList(); persist() }
            if (running) Pill("Stop", Modifier.width(140.dp), Color(0xFFE5484D), Color.White) { acc += System.currentTimeMillis() - startAt; startAt = 0; persist() }
            else Pill("Start", Modifier.width(140.dp), V.Gold, V.Ink) { startAt = System.currentTimeMillis(); persist() }
        }
        LazyColumn(Modifier.padding(top = 22.dp).fillMaxWidth()) {
            itemsIndexed(laps) { i, t ->
                val prev = laps.getOrNull(i + 1) ?: 0L
                Row(Modifier.fillMaxWidth().padding(vertical = 10.dp, horizontal = 8.dp)) {
                    Text("Lap ${laps.size - i}", color = V.Muted, fontFamily = V.Sans, fontSize = 15.sp, modifier = Modifier.weight(1f))
                    Text("+" + sw(t - prev), color = V.Gold, fontFamily = V.Sans, fontSize = 15.sp, modifier = Modifier.padding(end = 16.dp))
                    Text(sw(t), color = V.Cream, fontFamily = V.Sans, fontSize = 15.sp)
                }
            }
        }
    }
}

// ---------------------------------------------------------------- Bits

private fun fmt(h: Int, m: Int) = LocalDateTime.of(2000, 1, 1, h, m).format(DateTimeFormatter.ofPattern("h:mm a"))
private fun dur(ms: Long): String { val t = (ms + 999) / 1000; return if (t >= 3600) "%d:%02d:%02d".format(t / 3600, t % 3600 / 60, t % 60) else "%02d:%02d".format(t / 60, t % 60) }
private fun sw(ms: Long) = "%02d:%02d.%02d".format(ms / 60000, ms / 1000 % 60, ms / 10 % 100)

@Composable
fun Switch(on: Boolean, onChange: (Boolean) -> Unit) {
    val x by androidx.compose.animation.core.animateDpAsState(if (on) 22.dp else 2.dp, label = "sw")
    Box(Modifier.size(width = 50.dp, height = 30.dp).clip(RoundedCornerShape(15.dp)).background(if (on) V.Gold else V.Surface2).clickable { onChange(!on) }) {
        Box(Modifier.offset(x = x, y = 2.dp).size(26.dp).clip(CircleShape).background(if (on) V.Ink else V.Muted))
    }
}

@Composable
fun Pill(text: String, modifier: Modifier, bg: Color, fg: Color, small: Boolean = false, onClick: () -> Unit) {
    Box(modifier.clip(RoundedCornerShape(26.dp)).background(bg).clickable(onClick = onClick).padding(horizontal = if (small) 12.dp else 20.dp, vertical = if (small) 10.dp else 16.dp), contentAlignment = Alignment.Center) {
        Text(text, color = fg, fontFamily = V.Sans, fontSize = if (small) 13.sp else 16.sp, fontWeight = FontWeight.Medium)
    }
}

@Composable
fun Fab(modifier: Modifier, onClick: () -> Unit) {
    Box(modifier.padding(24.dp).size(64.dp).clip(CircleShape).background(V.Gold).clickable(onClick = onClick), contentAlignment = Alignment.Center) {
        Text("+", color = V.Ink, fontSize = 32.sp)
    }
}
