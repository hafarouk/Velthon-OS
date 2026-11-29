package tech.velthon.home.apps

import android.Manifest
import android.content.ContentUris
import android.content.ContentValues
import android.content.Context
import android.os.Bundle
import android.provider.CalendarContract
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import tech.velthon.home.clock.Pill
import tech.velthon.home.clock.Switch
import tech.velthon.home.clock.Wheel
import tech.velthon.home.common.NeedPerms
import tech.velthon.home.ui.V
import tech.velthon.home.ui.VIcon
import java.time.*
import java.time.format.DateTimeFormatter
import java.time.format.TextStyle as JTextStyle
import java.util.Locale

data class Event(val id: Long, val title: String, val start: Long, val end: Long, val allDay: Boolean, val color: Int, val where: String)

object Cal {
    suspend fun events(ctx: Context, from: LocalDate, to: LocalDate): List<Event> = withContext(Dispatchers.IO) {
        val z = ZoneId.systemDefault()
        val b = CalendarContract.Instances.CONTENT_URI.buildUpon()
        ContentUris.appendId(b, from.atStartOfDay(z).toInstant().toEpochMilli())
        ContentUris.appendId(b, to.plusDays(1).atStartOfDay(z).toInstant().toEpochMilli())
        val out = ArrayList<Event>()
        runCatching {
            ctx.contentResolver.query(b.build(), arrayOf(
                CalendarContract.Instances.EVENT_ID, CalendarContract.Instances.TITLE, CalendarContract.Instances.BEGIN, CalendarContract.Instances.END,
                CalendarContract.Instances.ALL_DAY, CalendarContract.Instances.DISPLAY_COLOR, CalendarContract.Instances.EVENT_LOCATION,
            ), null, null, "${CalendarContract.Instances.BEGIN} ASC")?.use { c ->
                while (c.moveToNext()) out += Event(c.getLong(0), c.getString(1) ?: "(No title)", c.getLong(2), c.getLong(3), c.getInt(4) == 1, c.getInt(5), c.getString(6) ?: "")
            }
        }
        out
    }

    private fun writableCalendar(ctx: Context): Long? = runCatching {
        ctx.contentResolver.query(CalendarContract.Calendars.CONTENT_URI, arrayOf(CalendarContract.Calendars._ID, CalendarContract.Calendars.CALENDAR_ACCESS_LEVEL, CalendarContract.Calendars.IS_PRIMARY),
            "${CalendarContract.Calendars.CALENDAR_ACCESS_LEVEL} >= ${CalendarContract.Calendars.CAL_ACCESS_CONTRIBUTOR}", null, "${CalendarContract.Calendars.IS_PRIMARY} DESC")?.use { if (it.moveToFirst()) it.getLong(0) else null }
    }.getOrNull() ?: localCalendar(ctx)

    /** Makes an on-phone "VELTHON" calendar if the phone has no account calendar. */
    private fun localCalendar(ctx: Context): Long? = runCatching {
        val uri = CalendarContract.Calendars.CONTENT_URI.buildUpon().appendQueryParameter(CalendarContract.CALLER_IS_SYNCADAPTER, "true")
            .appendQueryParameter(CalendarContract.Calendars.ACCOUNT_NAME, "VELTHON").appendQueryParameter(CalendarContract.Calendars.ACCOUNT_TYPE, CalendarContract.ACCOUNT_TYPE_LOCAL).build()
        val v = ContentValues().apply {
            put(CalendarContract.Calendars.ACCOUNT_NAME, "VELTHON"); put(CalendarContract.Calendars.ACCOUNT_TYPE, CalendarContract.ACCOUNT_TYPE_LOCAL)
            put(CalendarContract.Calendars.NAME, "VELTHON"); put(CalendarContract.Calendars.CALENDAR_DISPLAY_NAME, "VELTHON")
            put(CalendarContract.Calendars.CALENDAR_COLOR, 0xFFF8C400.toInt()); put(CalendarContract.Calendars.CALENDAR_ACCESS_LEVEL, CalendarContract.Calendars.CAL_ACCESS_OWNER)
            put(CalendarContract.Calendars.OWNER_ACCOUNT, "VELTHON"); put(CalendarContract.Calendars.VISIBLE, 1); put(CalendarContract.Calendars.SYNC_EVENTS, 1)
        }
        ctx.contentResolver.insert(uri, v)?.let { ContentUris.parseId(it) }
    }.getOrNull()

    fun add(ctx: Context, title: String, start: LocalDateTime, minutes: Int, allDay: Boolean, where: String, remind: Boolean): Boolean {
        val cal = writableCalendar(ctx) ?: return false
        val z = if (allDay) ZoneOffset.UTC else ZoneId.systemDefault()
        val s = (if (allDay) start.toLocalDate().atStartOfDay() else start).atZone(z).toInstant().toEpochMilli()
        val e = if (allDay) s + 86_400_000 else s + minutes * 60_000L
        val v = ContentValues().apply {
            put(CalendarContract.Events.CALENDAR_ID, cal); put(CalendarContract.Events.TITLE, title); put(CalendarContract.Events.DTSTART, s); put(CalendarContract.Events.DTEND, e)
            put(CalendarContract.Events.ALL_DAY, if (allDay) 1 else 0); put(CalendarContract.Events.EVENT_TIMEZONE, z.id); put(CalendarContract.Events.EVENT_LOCATION, where)
        }
        val id = runCatching { ctx.contentResolver.insert(CalendarContract.Events.CONTENT_URI, v)?.let { ContentUris.parseId(it) } }.getOrNull() ?: return false
        if (remind) runCatching {
            ctx.contentResolver.insert(CalendarContract.Reminders.CONTENT_URI, ContentValues().apply {
                put(CalendarContract.Reminders.EVENT_ID, id); put(CalendarContract.Reminders.MINUTES, 15); put(CalendarContract.Reminders.METHOD, CalendarContract.Reminders.METHOD_ALERT)
            })
        }
        return true
    }

    fun delete(ctx: Context, id: Long) = runCatching { ctx.contentResolver.delete(ContentUris.withAppendedId(CalendarContract.Events.CONTENT_URI, id), null, null) }
}

class CalendarActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge(); super.onCreate(savedInstanceState)
        setContent {
            NeedPerms(arrayOf(Manifest.permission.READ_CALENDAR, Manifest.permission.WRITE_CALENDAR), VIcon.Calendar, "Allow VELTHON Calendar to show and add your events.") { CalendarScreen() }
        }
    }
}

@Composable
private fun CalendarScreen() {
    val ctx = LocalContext.current
    val today = LocalDate.now()
    var month by remember { mutableStateOf(YearMonth.now()) }
    var picked by remember { mutableStateOf(today) }
    var ver by remember { mutableIntStateOf(0) }
    var adding by remember { mutableStateOf(false) }
    val first = month.atDay(1); val last = month.atEndOfMonth()
    val events by produceState(emptyList<Event>(), month, ver) { value = Cal.events(ctx, first.minusDays(7), last.plusDays(7)) }
    val z = ZoneId.systemDefault()
    fun dayOf(ms: Long) = Instant.ofEpochMilli(ms).atZone(z).toLocalDate()
    val byDay = remember(events) { events.groupBy { dayOf(it.start) } }

    if (adding) { AddEvent(picked, onDone = { adding = false; ver++ }); return }

    Column(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding()) {
        Row(Modifier.padding(start = 22.dp, end = 12.dp, top = 22.dp, bottom = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(month.month.getDisplayName(JTextStyle.FULL, Locale.getDefault()), color = V.Cream, fontFamily = V.Sans, fontSize = 30.sp)
                Text("${month.year}", color = V.Gold, fontFamily = V.Sans, fontSize = 14.sp)
            }
            Text("Today", color = V.Gold, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.clip(RoundedCornerShape(16.dp)).clickable { month = YearMonth.now(); picked = today }.padding(10.dp))
            Text("‹", color = V.Cream, fontSize = 28.sp, modifier = Modifier.clickable { month = month.minusMonths(1) }.padding(horizontal = 12.dp))
            Text("›", color = V.Cream, fontSize = 28.sp, modifier = Modifier.clickable { month = month.plusMonths(1) }.padding(horizontal = 12.dp))
        }
        var drag by remember { mutableFloatStateOf(0f) }
        Column(Modifier.padding(horizontal = 12.dp).pointerInput(Unit) {
            detectHorizontalDragGestures(onDragEnd = { if (drag > 120) month = month.minusMonths(1) else if (drag < -120) month = month.plusMonths(1); drag = 0f }) { _, d -> drag += d }
        }) {
            Row(Modifier.fillMaxWidth()) {
                listOf("M", "T", "W", "T", "F", "S", "S").forEach { Text(it, color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp, modifier = Modifier.weight(1f).padding(bottom = 6.dp), textAlign = androidx.compose.ui.text.style.TextAlign.Center) }
            }
            val lead = first.dayOfWeek.value - 1
            val cells = (0 until 42).map { first.minusDays(lead.toLong()).plusDays(it.toLong()) }
            cells.chunked(7).forEach { week ->
                if (week.any { it.month == month.month } ) Row(Modifier.fillMaxWidth()) {
                    week.forEach { d ->
                        val inMonth = d.month == month.month
                        val sel = d == picked; val isToday = d == today
                        Column(Modifier.weight(1f).height(48.dp).clip(RoundedCornerShape(14.dp)).background(if (sel) V.Gold else Color.Transparent).clickable { picked = d; if (!inMonth) month = YearMonth.from(d) },
                            horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                            Text("${d.dayOfMonth}", color = when { sel -> V.Ink; isToday -> V.Gold; inMonth -> V.Cream; else -> V.Dim }, fontFamily = V.Sans, fontSize = 16.sp)
                            val n = byDay[d]?.size ?: 0
                            Row(horizontalArrangement = Arrangement.spacedBy(2.dp), modifier = Modifier.height(6.dp).padding(top = 2.dp)) {
                                repeat(n.coerceAtMost(3)) { Box(Modifier.size(4.dp).clip(CircleShape).background(if (sel) V.Ink else V.Gold)) }
                            }
                        }
                    }
                }
            }
        }
        Box(Modifier.padding(top = 14.dp).fillMaxWidth().height(1.dp).background(V.CardEdge))
        Text(picked.format(DateTimeFormatter.ofPattern("EEEE, d MMMM")), color = V.Muted, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.padding(start = 22.dp, top = 14.dp, bottom = 6.dp))
        Box(Modifier.weight(1f)) {
            val list = byDay[picked].orEmpty()
            if (list.isEmpty()) Text("Nothing planned. Tap + to add an event.", color = V.Dim, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.padding(22.dp))
            LazyColumn(contentPadding = PaddingValues(start = 16.dp, end = 16.dp, bottom = 110.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                items(list, key = { "${it.id}-${it.start}" }) { e ->
                    var confirm by remember { mutableStateOf(false) }
                    Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(18.dp)).background(V.Card).clickable { confirm = !confirm }.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                        Box(Modifier.width(4.dp).height(40.dp).clip(RoundedCornerShape(2.dp)).background(if (e.color != 0) Color(e.color) else V.Gold))
                        Column(Modifier.padding(start = 12.dp).weight(1f)) {
                            Text(e.title, color = V.Cream, fontFamily = V.Sans, fontSize = 16.sp)
                            val t = DateTimeFormatter.ofPattern("h:mm a")
                            Text(if (e.allDay) "All day" else "${Instant.ofEpochMilli(e.start).atZone(z).format(t)} – ${Instant.ofEpochMilli(e.end).atZone(z).format(t)}" + if (e.where.isNotBlank()) " · ${e.where}" else "",
                                color = V.Muted, fontFamily = V.Sans, fontSize = 13.sp)
                        }
                        if (confirm) Text("Delete", color = Color(0xFFE5484D), fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.clickable { Cal.delete(ctx, e.id); ver++ }.padding(8.dp))
                    }
                }
            }
            tech.velthon.home.clock.Fab(Modifier.align(Alignment.BottomEnd)) { adding = true }
        }
    }
}

@Composable
private fun AddEvent(day: LocalDate, onDone: () -> Unit) {
    val ctx = LocalContext.current
    var title by remember { mutableStateOf("") }
    var where by remember { mutableStateOf("") }
    var allDay by remember { mutableStateOf(false) }
    var remind by remember { mutableStateOf(true) }
    var hour by remember { mutableIntStateOf((LocalTime.now().hour + 1) % 24) }
    var minute by remember { mutableIntStateOf(0) }
    var length by remember { mutableIntStateOf(60) }
    BackHandler { onDone() }
    Column(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding().imePadding().verticalScroll(rememberScrollState()).padding(18.dp)) {
        Text("New event", color = V.Cream, fontFamily = V.Sans, fontSize = 28.sp, modifier = Modifier.padding(top = 10.dp))
        Text(day.format(DateTimeFormatter.ofPattern("EEEE, d MMMM yyyy")), color = V.Gold, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.padding(bottom = 16.dp))
        Field(title, "Title") { title = it }
        Spacer(Modifier.height(10.dp)); Field(where, "Place (optional)") { where = it }
        Row(Modifier.fillMaxWidth().padding(vertical = 14.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("All day", color = V.Cream, fontFamily = V.Sans, fontSize = 16.sp, modifier = Modifier.weight(1f)); Switch(allDay) { allDay = it }
        }
        if (!allDay) {
            Row(Modifier.fillMaxWidth().height(200.dp), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
                Wheel(24, hour, { "%02d".format(it) }) { hour = it }
                Text(":", color = V.Gold, fontFamily = V.Sans, fontSize = 44.sp, modifier = Modifier.padding(horizontal = 6.dp))
                Wheel(12, minute / 5, { "%02d".format(it * 5) }) { minute = it * 5 }
            }
            Row(Modifier.padding(top = 10.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                listOf(15, 30, 60, 120).forEach { m -> Pill(if (m < 60) "$m min" else "${m / 60} h", Modifier, if (length == m) V.Gold else V.Card, if (length == m) V.Ink else V.Cream, small = true) { length = m } }
            }
        }
        Row(Modifier.fillMaxWidth().padding(vertical = 14.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("Remind me 15 min before", color = V.Cream, fontFamily = V.Sans, fontSize = 16.sp, modifier = Modifier.weight(1f)); Switch(remind) { remind = it }
        }
        Row(Modifier.fillMaxWidth().padding(top = 10.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
            Pill("Cancel", Modifier.weight(1f), V.Card, V.Cream) { onDone() }
            Pill("Save", Modifier.weight(1f), V.Gold, V.Ink) {
                if (title.isBlank()) return@Pill
                val ok = Cal.add(ctx, title.trim(), day.atTime(hour, minute), length, allDay, where.trim(), remind)
                android.widget.Toast.makeText(ctx, if (ok) "Event saved" else "Couldn’t find a calendar to save to", android.widget.Toast.LENGTH_SHORT).show()
                onDone()
            }
        }
    }
}

@Composable
fun Field(value: String, hint: String, onChange: (String) -> Unit) {
    Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(V.Card).border(1.dp, V.CardEdge, RoundedCornerShape(16.dp)).padding(16.dp)) {
        if (value.isEmpty()) Text(hint, color = V.Dim, fontFamily = V.Sans, fontSize = 16.sp)
        BasicTextField(value, onChange, singleLine = true, cursorBrush = SolidColor(V.Gold), textStyle = TextStyle(color = V.Cream, fontFamily = V.Sans, fontSize = 16.sp), modifier = Modifier.fillMaxWidth())
    }
}
