package tech.velthon.home.tools

import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import org.json.JSONArray
import org.json.JSONObject
import tech.velthon.home.common.Roles
import tech.velthon.home.phone.Dial
import tech.velthon.home.ui.V
import tech.velthon.home.ui.VIcon
import tech.velthon.home.ui.VelthonIcon
import java.math.BigDecimal
import java.math.MathContext
import java.math.RoundingMode
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

// ---------------------------------------------------------------- Calculator

class CalculatorActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge(); super.onCreate(savedInstanceState)
        setContent { Calculator() }
    }
}

/** Small, exact calculator engine: + − × ÷ % and brackets, using BigDecimal. */
object Calc {
    private val mc = MathContext(16, RoundingMode.HALF_UP)

    fun eval(expr: String): BigDecimal? = runCatching {
        val p = Parser(expr.replace('×', '*').replace('÷', '/').replace('−', '-'))
        val v = p.sum(); if (p.i != p.s.length) null else v
    }.getOrNull()

    private class Parser(val s: String) {
        var i = 0
        fun sum(): BigDecimal {
            var v = prod()
            while (i < s.length && (s[i] == '+' || s[i] == '-')) { val op = s[i++]; val r = prod(); v = if (op == '+') v.add(r, mc) else v.subtract(r, mc) }
            return v
        }
        fun prod(): BigDecimal {
            var v = unary()
            while (i < s.length && (s[i] == '*' || s[i] == '/')) { val op = s[i++]; val r = unary(); v = if (op == '*') v.multiply(r, mc) else v.divide(r, mc) }
            return v
        }
        fun unary(): BigDecimal = if (i < s.length && s[i] == '-') { i++; unary().negate() } else postfix()
        fun postfix(): BigDecimal {
            var v = atom()
            while (i < s.length && s[i] == '%') { i++; v = v.divide(BigDecimal(100), mc) }
            return v
        }
        fun atom(): BigDecimal {
            if (i < s.length && s[i] == '(') { i++; val v = sum(); if (i < s.length && s[i] == ')') i++; return v }
            val st = i
            while (i < s.length && (s[i].isDigit() || s[i] == '.')) i++
            return BigDecimal(s.substring(st, i))
        }
    }

    fun show(v: BigDecimal): String {
        val t = v.stripTrailingZeros()
        val plain = if (t.scale() <= 0) t.toBigInteger().toString() else t.toPlainString()
        val neg = plain.startsWith("-")
        val body = plain.removePrefix("-")
        val int = body.substringBefore('.')
        val frac = body.substringAfter('.', "")
        val grouped = int.reversed().chunked(3).joinToString(",").reversed()
        return (if (neg) "−" else "") + grouped + if (frac.isNotEmpty()) ".$frac" else ""
    }
}

@Composable
private fun Calculator() {
    var expr by remember { mutableStateOf("") }
    val preview = remember(expr) { Calc.eval(expr)?.let { Calc.show(it) } ?: "" }
    val keys = listOf("AC", "( )", "%", "÷", "7", "8", "9", "×", "4", "5", "6", "−", "1", "2", "3", "+", "0", ".", "⌫", "=")
    fun press(k: String) {
        expr = when (k) {
            "AC" -> ""
            "⌫" -> expr.dropLast(1)
            "=" -> Calc.eval(expr)?.stripTrailingZeros()?.toPlainString() ?: expr
            "( )" -> if (expr.count { it == '(' } > expr.count { it == ')' } && expr.lastOrNull()?.let { it.isDigit() || it == ')' } == true) "$expr)" else "$expr("
            else -> expr + k
        }
    }
    Column(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding().padding(16.dp)) {
        Spacer(Modifier.weight(1f))
        Text(expr.ifEmpty { "0" }, color = if (preview.isNotEmpty() && preview != expr) V.Dim else V.Cream, fontFamily = V.Sans, fontSize = 26.sp, textAlign = TextAlign.End, modifier = Modifier.fillMaxWidth())
        Text(if (preview.isNotEmpty()) preview else " ", color = V.Cream, fontFamily = V.Sans, fontSize = 60.sp, textAlign = TextAlign.End, maxLines = 1, modifier = Modifier.fillMaxWidth().padding(top = 8.dp, bottom = 24.dp))
        keys.chunked(4).forEach { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.padding(bottom = 10.dp)) {
                row.forEach { k ->
                    val op = k in listOf("÷", "×", "−", "+")
                    val fn = k in listOf("AC", "( )", "%")
                    val eq = k == "="
                    Box(
                        Modifier.weight(1f).height(72.dp).clip(RoundedCornerShape(24.dp))
                            .background(when { eq -> V.Gold; fn -> V.Surface2; else -> V.Surface })
                            .border(1.dp, if (op) V.Gold.copy(alpha = .35f) else Color.Transparent, RoundedCornerShape(24.dp))
                            .clickable { press(k) },
                        contentAlignment = Alignment.Center,
                    ) { Text(k, color = when { eq -> V.Ink; op -> V.Gold; else -> V.Cream }, fontFamily = V.Sans, fontSize = 26.sp) }
                }
            }
        }
    }
}

// ---------------------------------------------------------------- Notes

class NotesActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge(); super.onCreate(savedInstanceState)
        setContent { Notes() }
    }
}

data class Note(val id: Long, val title: String, val body: String, val pinned: Boolean, val edited: Long)

object NoteStore {
    private fun prefs(ctx: Context) = ctx.getSharedPreferences("velthon_notes", Context.MODE_PRIVATE)
    fun all(ctx: Context): List<Note> {
        val a = runCatching { JSONArray(prefs(ctx).getString("notes", "[]")) }.getOrDefault(JSONArray())
        return (0 until a.length()).map { a.getJSONObject(it) }.map {
            Note(it.getLong("id"), it.optString("title"), it.optString("body"), it.optBoolean("pinned"), it.optLong("edited"))
        }.sortedWith(compareByDescending<Note> { it.pinned }.thenByDescending { it.edited })
    }
    private fun save(ctx: Context, list: List<Note>) {
        val a = JSONArray()
        list.forEach { a.put(JSONObject().put("id", it.id).put("title", it.title).put("body", it.body).put("pinned", it.pinned).put("edited", it.edited)) }
        prefs(ctx).edit().putString("notes", a.toString()).apply()
    }
    fun put(ctx: Context, n: Note) = save(ctx, all(ctx).filter { it.id != n.id } + n)
    fun delete(ctx: Context, id: Long) = save(ctx, all(ctx).filter { it.id != id })
}

@Composable
private fun Notes() {
    val ctx = LocalContext.current
    var version by remember { mutableIntStateOf(0) }
    val notes = remember(version) { NoteStore.all(ctx) }
    var editing by remember { mutableStateOf<Note?>(null) }
    val fmt = remember { SimpleDateFormat("EEE d MMM", Locale.getDefault()) }

    val e = editing
    if (e != null) {
        var title by remember(e.id) { mutableStateOf(e.title) }
        var body by remember(e.id) { mutableStateOf(e.body) }
        var pinned by remember(e.id) { mutableStateOf(e.pinned) }
        fun close() {
            if (title.isNotBlank() || body.isNotBlank()) NoteStore.put(ctx, e.copy(title = title, body = body, pinned = pinned, edited = System.currentTimeMillis()))
            editing = null; version++
        }
        BackHandler { close() }
        Column(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding().imePadding().padding(18.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(40.dp).clip(CircleShape).clickable { close() }, contentAlignment = Alignment.Center) { VelthonIcon(VIcon.Back) }
                Spacer(Modifier.weight(1f))
                Text(if (pinned) "Pinned" else "Pin", color = if (pinned) V.Gold else V.Muted, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.clickable { pinned = !pinned }.padding(10.dp))
                Text("Delete", color = Color(0xFFE5484D), fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.clickable { NoteStore.delete(ctx, e.id); editing = null; version++ }.padding(10.dp))
            }
            Box(Modifier.padding(top = 10.dp)) {
                if (title.isEmpty()) Text("Title", color = V.Dim, fontFamily = V.Sans, fontSize = 26.sp)
                BasicTextField(title, { title = it }, cursorBrush = SolidColor(V.Gold), textStyle = TextStyle(color = V.Cream, fontFamily = V.Sans, fontSize = 26.sp), modifier = Modifier.fillMaxWidth())
            }
            Box(Modifier.padding(top = 14.dp).weight(1f)) {
                if (body.isEmpty()) Text("Write something…", color = V.Dim, fontFamily = V.Sans, fontSize = 16.sp)
                BasicTextField(body, { body = it }, cursorBrush = SolidColor(V.Gold), textStyle = TextStyle(color = V.Cream, fontFamily = V.Sans, fontSize = 16.sp, lineHeight = 24.sp), modifier = Modifier.fillMaxSize())
            }
        }
        return
    }

    Box(Modifier.fillMaxSize().background(V.Bg)) {
        Column(Modifier.fillMaxSize().systemBarsPadding()) {
            Text("Notes", color = V.Cream, fontFamily = V.Sans, fontSize = 30.sp, modifier = Modifier.padding(start = 22.dp, top = 22.dp, bottom = 14.dp))
            if (notes.isEmpty()) Text("No notes yet. Tap + to write one.", color = V.Dim, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.padding(22.dp))
            LazyVerticalGrid(GridCells.Fixed(2), Modifier.fillMaxSize(), contentPadding = PaddingValues(18.dp), horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                items(notes, key = { it.id }) { n ->
                    Column(
                        Modifier.background(V.Card, RoundedCornerShape(20.dp))
                            .border(1.dp, if (n.pinned) V.Gold.copy(alpha = .35f) else V.CardEdge, RoundedCornerShape(20.dp))
                            .clickable { editing = n }.padding(14.dp),
                    ) {
                        if (n.title.isNotBlank()) Text(n.title, color = V.Cream, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 15.sp, maxLines = 2, overflow = TextOverflow.Ellipsis)
                        if (n.body.isNotBlank()) Text(n.body, color = V.Muted, fontFamily = V.Sans, fontSize = 13.sp, lineHeight = 18.sp, maxLines = 6, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(top = 6.dp))
                        Text((if (n.pinned) "Pinned · " else "") + fmt.format(Date(n.edited)), color = V.Dim, fontFamily = V.Sans, fontSize = 11.sp, modifier = Modifier.padding(top = 8.dp))
                    }
                }
            }
        }
        Box(
            Modifier.align(Alignment.BottomEnd).navigationBarsPadding().padding(22.dp).size(56.dp).clip(CircleShape).background(V.Gold)
                .clickable { editing = Note(System.currentTimeMillis(), "", "", false, System.currentTimeMillis()) },
            contentAlignment = Alignment.Center,
        ) { VelthonIcon(VIcon.Add, 24.dp, line = V.Ink, accent = V.Ink) }
    }
}

// ---------------------------------------------------------------- Settings

class SettingsActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge(); super.onCreate(savedInstanceState)
    }
    // Refresh every time we come back from a phone settings screen, so each step shows its new status.
    override fun onResume() {
        super.onResume()
        setContent { VSettings() }
    }
}

@Composable
private fun VSettings() {
    val ctx = LocalContext.current
    var auto by remember { mutableStateOf(Dial.autoRecord(ctx)) }
    fun open(i: Intent) = runCatching { ctx.startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
    val isPhone = remember { Roles.isDialer(ctx) }
    var lockOn by remember { mutableStateOf(tech.velthon.home.LockGuard.enabled(ctx)) }
    val lockShow = remember { tech.velthon.home.LockGuard.canShow(ctx) }
    val notifOk = remember { tech.velthon.home.Notifs.allowed(ctx) }
    var bar by remember { mutableStateOf(tech.velthon.home.shade.Shade.barEnabled(ctx)) }
    var edge by remember { mutableStateOf(tech.velthon.home.system.Edge.enabled(ctx)) }
    var gest by remember { mutableStateOf(tech.velthon.home.shade.Shade.gesturesEnabled(ctx)) }
    var vol by remember { mutableStateOf(tech.velthon.home.shade.Shade.volumeEnabled(ctx)) }
    val isSms = remember { Roles.isSms(ctx) }

    class Item(val icon: VIcon, val title: String, val sub: String, val act: () -> Unit)
    val sections = listOf(
        "VELTHON" to listOf(
            Item(VIcon.Keypad, "VELTHON keyboard", if (tech.velthon.home.ime.Keys.chosen(ctx)) "On · English and العربية" else "Tap to turn on") {
                if (tech.velthon.home.ime.Keys.enabled(ctx)) tech.velthon.home.ime.Keys.pick(ctx) else tech.velthon.home.ime.Keys.openEnable(ctx)
            },
            Item(VIcon.Vault, "App lock", if (tech.velthon.home.system.AppLock.hasPin(ctx)) "${tech.velthon.home.system.AppLock.locked(ctx).size} apps locked · PIN or fingerprint" else "Lock apps with a PIN or fingerprint") {
                open(Intent(ctx, tech.velthon.home.system.AppLockActivity::class.java))
            },
            Item(VIcon.Spaces, "Recent apps & screen time", if (tech.velthon.home.system.Usage.allowed(ctx)) "On · long swipe up from the bottom" else "Tap to allow usage access") {
                if (tech.velthon.home.system.Usage.allowed(ctx)) open(Intent(ctx, tech.velthon.home.system.RecentsActivity::class.java)) else tech.velthon.home.system.Usage.ask(ctx)
            },
            Item(VIcon.Spaces, "Edge panel", if (edge) "On · swipe the gold tab on the right edge" else "Off") {
                edge = !edge; tech.velthon.home.system.Edge.setEnabled(ctx, edge)
                tech.velthon.home.shade.ShadeService.instance?.let { if (edge) it.addEdge() else it.removeEdge() }
            },
            Item(VIcon.Speaker, "VELTHON sounds", "Use VELTHON ringtone, notification and alarm sounds") {
                if (tech.velthon.home.system.VSounds.install(ctx)) android.widget.Toast.makeText(ctx, "VELTHON sounds are on", android.widget.Toast.LENGTH_SHORT).show()
            },
            Item(VIcon.Spaces, "Set up VELTHON", "${tech.velthon.home.Setup.remaining(ctx)} steps left · checklist") { open(Intent(ctx, tech.velthon.home.SetupActivity::class.java)) },
            Item(VIcon.Display, "Lock screen", if (!lockShow) "Tap to allow VELTHON to show its lock screen" else if (lockOn) "VELTHON lock screen is on" else "Off — tap to turn on") {
                if (!lockShow) tech.velthon.home.LockGuard.askShow(ctx) else { lockOn = !lockOn; tech.velthon.home.LockGuard.setEnabled(ctx, lockOn) }
            },
            Item(VIcon.Copy, "Step 1 · Allow restricted settings", "App info → ⋮ (top right) → Allow restricted settings. Needed once for the two items below.") {
                open(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, android.net.Uri.parse("package:" + ctx.packageName)))
            },
            Item(VIcon.Spaces, "VELTHON shade & top bar", if (tech.velthon.home.shade.Shade.running()) "On — pull down from the top anywhere" else "Tap → Downloaded apps → VELTHON shade → On") {
                tech.velthon.home.shade.Shade.openAccessibility(ctx)
            },
            Item(VIcon.Display, "Top bar in all apps", if (bar) "On" else "Off") { bar = !bar; tech.velthon.home.shade.Shade.setBar(ctx, bar) },
            Item(VIcon.Back, "VELTHON gestures", if (gest) "On · edges = Back, swipe up = Home, long swipe up = Recents" else "Off") { gest = !gest; tech.velthon.home.shade.Shade.setGestures(ctx, gest) },
            Item(VIcon.Speaker, "VELTHON volume slider", if (vol) "On" else "Off") { vol = !vol; tech.velthon.home.shade.Shade.setVolume(ctx, vol) },
            Item(VIcon.Display, "Brightness & rotation control", if (tech.velthon.home.shade.Shade.canWrite(ctx)) "Allowed" else "Tap to allow") { tech.velthon.home.shade.Shade.askWrite(ctx) },
            Item(VIcon.Messages, "Notifications", if (notifOk) "Shown in VELTHON" else "Tap to show them in VELTHON") { tech.velthon.home.Notifs.askAccess(ctx) },
            Item(VIcon.Copy, "Clone apps", if (tech.velthon.home.Clones.ready(ctx)) "Second space ready · long-press any app → Clone" else "Set up a second space for app copies") {
                if (!tech.velthon.home.Clones.ready(ctx)) tech.velthon.home.Clones.setup(ctx)
                else open(Intent(ctx, tech.velthon.home.MainActivity::class.java))
            },
            Item(VIcon.Battery, "Keep VELTHON running", "Xiaomi: Autostart on, Battery → No restrictions, Show on lock screen") {
                open(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, android.net.Uri.parse("package:" + ctx.packageName)))
            },
            Item(VIcon.Spaces, "Default apps", "Home, Phone ${if (isPhone) "✓" else "—"}, Messages ${if (isSms) "✓" else "—"}") { open(Intent(Settings.ACTION_MANAGE_DEFAULT_APPS_SETTINGS)) },
            Item(VIcon.Record, "Call recording", if (auto) "Auto-record is on" else "Record when you tap Record") { auto = !auto; Dial.setAutoRecord(ctx, auto) },
            Item(VIcon.Play, "Boot intro", "Plays after every restart") {
                ctx.getSharedPreferences("velthon", Context.MODE_PRIVATE).edit().remove("introBoot").apply()
                open(Intent(ctx, tech.velthon.home.MainActivity::class.java))
            },
        ),
        "PHONE" to listOf(
            Item(VIcon.Wifi, "Network", "Wi-Fi, mobile data, hotspot") { open(Intent(Settings.ACTION_WIRELESS_SETTINGS)) },
            Item(VIcon.Bluetooth, "Bluetooth", "Devices") { open(Intent(Settings.ACTION_BLUETOOTH_SETTINGS)) },
            Item(VIcon.Display, "Display", "Brightness, 120 Hz, dark") { open(Intent(Settings.ACTION_DISPLAY_SETTINGS)) },
            Item(VIcon.Speaker, "Sound", "Ringtones, volume") { open(Intent(Settings.ACTION_SOUND_SETTINGS)) },
            Item(VIcon.Battery, "Battery", "Usage, saver") { open(Intent(Intent.ACTION_POWER_USAGE_SUMMARY)) },
            Item(VIcon.Location, "Privacy & location", "Permissions") { open(Intent(Settings.ACTION_PRIVACY_SETTINGS)) },
            Item(VIcon.Settings, "All phone settings", "Everything else") { open(Intent(Settings.ACTION_SETTINGS)) },
        ),
    )
    LazyColumn(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding(), contentPadding = PaddingValues(bottom = 30.dp)) {
        item { Text("Settings", color = V.Cream, fontFamily = V.Sans, fontSize = 30.sp, modifier = Modifier.padding(start = 22.dp, top = 22.dp)) }
        item { Text("THEME", color = V.Dim, fontFamily = V.Sans, fontSize = 11.sp, letterSpacing = 1.4.sp, modifier = Modifier.padding(start = 22.dp, top = 22.dp, bottom = 8.dp)) }
        item {
            Row(Modifier.padding(horizontal = 18.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                tech.velthon.home.ui.Themes.all.forEach { t ->
                    val on = V.theme.id == t.id
                    Column(
                        Modifier.weight(1f).clip(RoundedCornerShape(18.dp)).background(t.bg)
                            .border(if (on) 2.dp else 1.dp, if (on) t.accent else V.CardEdge, RoundedCornerShape(18.dp))
                            .clickable { tech.velthon.home.ui.Themes.set(ctx, t) }.padding(10.dp),
                    ) {
                        Box(Modifier.fillMaxWidth().height(34.dp).clip(RoundedCornerShape(10.dp)).background(t.surface), contentAlignment = Alignment.CenterStart) {
                            Box(Modifier.padding(start = 8.dp).size(14.dp).clip(CircleShape).background(t.accent))
                        }
                        Text(t.name, color = t.text, fontFamily = V.Sans, fontSize = 11.sp, maxLines = 2, modifier = Modifier.padding(top = 8.dp))
                    }
                }
            }
        }
        sections.forEach { (label, items) ->
            item { Text(label, color = V.Dim, fontFamily = V.Sans, fontSize = 11.sp, letterSpacing = 1.4.sp, modifier = Modifier.padding(start = 22.dp, top = 22.dp, bottom = 8.dp)) }
            item {
                Column(Modifier.padding(horizontal = 18.dp).fillMaxWidth().background(V.Card, RoundedCornerShape(20.dp)).border(1.dp, V.CardEdge, RoundedCornerShape(20.dp))) {
                    items.forEachIndexed { i, it ->
                        if (i > 0) Box(Modifier.fillMaxWidth().height(1.dp).background(V.Cream.copy(alpha = .06f)))
                        Row(Modifier.fillMaxWidth().clickable { it.act() }.padding(horizontal = 16.dp, vertical = 13.dp), verticalAlignment = Alignment.CenterVertically) {
                            Box(Modifier.size(38.dp).clip(RoundedCornerShape(12.dp)).background(V.Tile).border(1.dp, V.Gold.copy(alpha = .2f), RoundedCornerShape(12.dp)), contentAlignment = Alignment.Center) { VelthonIcon(it.icon, 20.dp) }
                            Column(Modifier.weight(1f).padding(start = 14.dp)) {
                                Text(it.title, color = V.Cream, fontFamily = V.Sans, fontSize = 15.sp)
                                Text(it.sub, color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp, modifier = Modifier.padding(top = 2.dp))
                            }
                            Text("›", color = V.Dim, fontSize = 18.sp)
                        }
                    }
                }
            }
        }
        item {
            Text("VELTHON Home 0.1 · ${Build.MANUFACTURER} ${Build.MODEL}\n© 2026 VELTHON Design & Development", color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp, textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth().padding(top = 26.dp))
        }
    }
}
