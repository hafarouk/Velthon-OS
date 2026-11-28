package tech.velthon.home.phone

import android.Manifest
import android.content.Context
import android.content.Intent
import android.media.MediaPlayer
import android.net.Uri
import android.os.Bundle
import android.provider.CallLog
import android.provider.ContactsContract
import android.telecom.TelecomManager
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import tech.velthon.home.common.Initial
import tech.velthon.home.common.People
import tech.velthon.home.common.PermissionGate
import tech.velthon.home.common.Roles
import tech.velthon.home.common.Tabs
import tech.velthon.home.common.has
import tech.velthon.home.ui.V
import tech.velthon.home.ui.VIcon
import tech.velthon.home.ui.VelthonIcon
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

open class PhoneActivity : ComponentActivity() {
    open val startTab = 0

    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        val pre = intent?.data?.takeIf { it.scheme == "tel" }?.schemeSpecificPart ?: ""
        val perms = arrayOf(
            Manifest.permission.CALL_PHONE, Manifest.permission.READ_CALL_LOG, Manifest.permission.READ_CONTACTS,
            Manifest.permission.READ_PHONE_STATE, Manifest.permission.RECORD_AUDIO,
        )
        setContent {
            PermissionGate(perms, !Roles.isDialer(this), "phone", { Roles.dialerRequest(this) }) {
                PhoneApp(if (pre.isNotEmpty()) 0 else startTab, pre)
            }
        }
    }
}

class ContactsActivity : PhoneActivity() { override val startTab = 2 }

object Dial {
    fun call(ctx: Context, number: String) {
        if (number.isBlank()) return
        val uri = Uri.fromParts("tel", number, null)
        if (ctx.has(Manifest.permission.CALL_PHONE)) {
            runCatching { ctx.getSystemService(TelecomManager::class.java).placeCall(uri, Bundle()); return }
        }
        runCatching { ctx.startActivity(Intent(Intent.ACTION_DIAL, uri).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)) }
    }

    fun autoRecord(ctx: Context) = ctx.getSharedPreferences("velthon", Context.MODE_PRIVATE).getBoolean("autoRecord", false)
    fun setAutoRecord(ctx: Context, on: Boolean) =
        ctx.getSharedPreferences("velthon", Context.MODE_PRIVATE).edit().putBoolean("autoRecord", on).apply()
}

data class LogEntry(val number: String, val name: String?, val type: Int, val date: Long, val duration: Long)
data class Person(val name: String, val number: String, val starred: Boolean)

private fun loadLog(ctx: Context): List<LogEntry> {
    if (!ctx.has(Manifest.permission.READ_CALL_LOG)) return emptyList()
    return runCatching {
        ctx.contentResolver.query(
            CallLog.Calls.CONTENT_URI,
            arrayOf(CallLog.Calls.NUMBER, CallLog.Calls.CACHED_NAME, CallLog.Calls.TYPE, CallLog.Calls.DATE, CallLog.Calls.DURATION),
            null, null, CallLog.Calls.DATE + " DESC",
        )?.use { c ->
            val out = ArrayList<LogEntry>()
            while (c.moveToNext() && out.size < 200) out += LogEntry(c.getString(0) ?: "", c.getString(1), c.getInt(2), c.getLong(3), c.getLong(4))
            out
        } ?: emptyList()
    }.getOrDefault(emptyList())
}

fun loadPeople(ctx: Context): List<Person> {
    if (!ctx.has(Manifest.permission.READ_CONTACTS)) return emptyList()
    return runCatching {
        ctx.contentResolver.query(
            ContactsContract.CommonDataKinds.Phone.CONTENT_URI,
            arrayOf(ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME, ContactsContract.CommonDataKinds.Phone.NUMBER, ContactsContract.CommonDataKinds.Phone.STARRED),
            null, null, ContactsContract.CommonDataKinds.Phone.DISPLAY_NAME + " COLLATE NOCASE ASC",
        )?.use { c ->
            val out = ArrayList<Person>()
            while (c.moveToNext()) out += Person(c.getString(0) ?: "", c.getString(1) ?: "", c.getInt(2) == 1)
            out.distinctBy { it.name + it.number.filter(Char::isDigit) }
        } ?: emptyList()
    }.getOrDefault(emptyList())
}

@Composable
private fun PhoneApp(startTab: Int, prefill: String) {
    var tab by remember { mutableIntStateOf(startTab) }
    Column(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding()) {
        Spacer(Modifier.height(12.dp))
        Tabs(listOf("Keypad", "Recents", "Contacts", "Recordings"), tab) { tab = it }
        Box(Modifier.weight(1f)) {
            when (tab) {
                0 -> Keypad(prefill)
                1 -> Recents()
                2 -> ContactsList()
                else -> Recordings()
            }
        }
    }
}

@Composable
private fun Keypad(prefill: String) {
    val ctx = LocalContext.current
    var number by remember { mutableStateOf(prefill) }
    var auto by remember { mutableStateOf(Dial.autoRecord(ctx)) }
    val people = remember { loadPeople(ctx) }
    val match = remember(number) {
        val d = number.filter(Char::isDigit)
        if (d.length < 3) null else people.firstOrNull { it.number.filter(Char::isDigit).endsWith(d) || it.number.filter(Char::isDigit).contains(d) }
    }
    val keys = listOf("1" to " ", "2" to "ABC", "3" to "DEF", "4" to "GHI", "5" to "JKL", "6" to "MNO", "7" to "PQRS", "8" to "TUV", "9" to "WXYZ", "*" to " ", "0" to "+", "#" to " ")
    BoxWithConstraints(Modifier.fillMaxSize()) {
        // Fit the whole keypad on any screen: number, 4 rows of keys and the call row.
        val keyGap = 12.dp
        val callRow = 112.dp
        val top = 92.dp
        val key = ((maxHeight - top - callRow - keyGap * 4) / 4).coerceIn(52.dp, 76.dp)
        Column(Modifier.fillMaxSize(), horizontalAlignment = Alignment.CenterHorizontally) {
            Spacer(Modifier.height(18.dp))
            Text(number.ifEmpty { " " }, color = V.Cream, fontFamily = V.Sans, fontSize = 36.sp, letterSpacing = 2.sp, maxLines = 1)
            Text(match?.name ?: " ", color = V.Muted, fontFamily = V.Sans, fontSize = 13.sp, modifier = Modifier.padding(top = 6.dp))
            Spacer(Modifier.weight(1f))
            keys.chunked(3).forEach { row ->
                Row(horizontalArrangement = Arrangement.spacedBy(key * 0.42f), modifier = Modifier.padding(bottom = keyGap)) {
                    row.forEach { (k, l) ->
                        Column(
                            Modifier.size(key).clip(CircleShape).background(V.Surface).border(1.dp, V.CardEdge, CircleShape)
                                .clickable { number += k },
                            horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center,
                        ) {
                            Text(k, color = V.Cream, fontFamily = V.Sans, fontSize = (key.value * 0.36f).sp)
                            if (l.isNotBlank()) Text(l, color = V.Dim, fontFamily = V.Sans, fontSize = 10.sp, letterSpacing = 2.sp)
                        }
                    }
                }
            }
            Row(Modifier.height(callRow).padding(bottom = 8.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(30.dp)) {
                Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.width(76.dp).clickable { auto = !auto; Dial.setAutoRecord(ctx, auto) }) {
                    Box(
                        Modifier.size(46.dp).clip(CircleShape).background(if (auto) V.Gold else V.Bg).border(1.dp, V.GoldEdge, CircleShape),
                        contentAlignment = Alignment.Center,
                    ) { VelthonIcon(VIcon.Record, 20.dp, line = if (auto) V.Ink else V.Cream, accent = if (auto) V.Ink else V.Gold) }
                    Text(if (auto) "Auto-record on" else "Auto-record", color = if (auto) V.Gold else V.Muted, fontFamily = V.Sans, fontSize = 11.sp, maxLines = 1, modifier = Modifier.padding(top = 6.dp))
                }
                RoundAction("Call", V.Gold, dark = true, size = 70.dp) { Dial.call(ctx, number) }
                Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.width(76.dp).clickable { number = number.dropLast(1) }) {
                    Box(Modifier.size(46.dp), contentAlignment = Alignment.Center) { VelthonIcon(VIcon.Delete, 22.dp) }
                    Text("Delete", color = V.Muted, fontFamily = V.Sans, fontSize = 11.sp, modifier = Modifier.padding(top = 6.dp))
                }
            }
        }
    }
}

@Composable
private fun Row2(title: String, sub: String, letter: String, onClick: () -> Unit, trailing: @Composable () -> Unit = {}) {
    Row(Modifier.fillMaxWidth().clickable(onClick = onClick).padding(horizontal = 22.dp, vertical = 11.dp), verticalAlignment = Alignment.CenterVertically) {
        Initial(letter)
        Column(Modifier.weight(1f).padding(start = 14.dp)) {
            Text(title, color = V.Cream, fontFamily = V.Sans, fontSize = 16.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(sub, color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp, modifier = Modifier.padding(top = 2.dp))
        }
        trailing()
    }
}

@Composable
private fun Recents() {
    val ctx = LocalContext.current
    val log = remember { loadLog(ctx) }
    val fmt = remember { SimpleDateFormat("EEE h:mm a", Locale.getDefault()) }
    if (log.isEmpty()) Empty("No calls yet")
    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(vertical = 8.dp)) {
        items(log) { e ->
            val kind = when (e.type) {
                CallLog.Calls.MISSED_TYPE -> "Missed"
                CallLog.Calls.OUTGOING_TYPE -> "Outgoing"
                CallLog.Calls.REJECTED_TYPE -> "Declined"
                else -> "Incoming"
            }
            val who = e.name?.takeIf { it.isNotBlank() } ?: e.number
            Row2(who, "$kind · ${fmt.format(Date(e.date))}", People.initial(who), { Dial.call(ctx, e.number) }) {
                VelthonIcon(VIcon.Phone, 20.dp, accent = if (e.type == CallLog.Calls.MISSED_TYPE) androidx.compose.ui.graphics.Color(0xFFE5484D) else V.Gold)
            }
        }
    }
}

@Composable
private fun ContactsList() {
    val ctx = LocalContext.current
    val all = remember { loadPeople(ctx) }
    var q by remember { mutableStateOf("") }
    val shown = remember(q, all) { if (q.isBlank()) all else all.filter { it.name.contains(q, true) || it.number.contains(q) } }
    Column {
        Row(
            Modifier.padding(16.dp).fillMaxWidth().background(V.Card, RoundedCornerShape(16.dp)).padding(horizontal = 14.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            VelthonIcon(VIcon.Search, 20.dp)
            Spacer(Modifier.width(10.dp))
            Box(Modifier.weight(1f)) {
                if (q.isEmpty()) Text("Search contacts", color = V.Dim, fontFamily = V.Sans, fontSize = 15.sp)
                BasicTextField(q, { q = it }, singleLine = true, cursorBrush = SolidColor(V.Gold), textStyle = TextStyle(color = V.Cream, fontFamily = V.Sans, fontSize = 15.sp), modifier = Modifier.fillMaxWidth())
            }
            Text("New", color = V.Gold, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.padding(start = 10.dp).clickable {
                runCatching { ctx.startActivity(Intent(Intent.ACTION_INSERT, ContactsContract.Contacts.CONTENT_URI)) }
            })
        }
        val fav = shown.filter { it.starred }
        if (all.isEmpty()) Empty("No contacts yet")
        LazyColumn(Modifier.fillMaxSize()) {
            if (fav.isNotEmpty() && q.isBlank()) {
                item { Text("FAVOURITES", color = V.Dim, fontFamily = V.Sans, fontSize = 11.sp, letterSpacing = 1.4.sp, modifier = Modifier.padding(start = 22.dp, top = 4.dp, bottom = 4.dp)) }
                items(fav) { p -> Row2(p.name, p.number, People.initial(p.name), { Dial.call(ctx, p.number) }) { MsgButton(p.number) } }
                item { Text("ALL · ${all.size}", color = V.Dim, fontFamily = V.Sans, fontSize = 11.sp, letterSpacing = 1.4.sp, modifier = Modifier.padding(start = 22.dp, top = 14.dp, bottom = 4.dp)) }
            }
            items(shown) { p -> Row2(p.name, p.number, People.initial(p.name), { Dial.call(ctx, p.number) }) { MsgButton(p.number) } }
        }
    }
}

@Composable
private fun MsgButton(number: String) {
    val ctx = LocalContext.current
    Box(
        Modifier.size(40.dp).clip(CircleShape).border(1.dp, V.Gold.copy(alpha = .25f), CircleShape).clickable {
            runCatching { ctx.startActivity(Intent(Intent.ACTION_SENDTO, Uri.parse("smsto:$number"))) }
        },
        contentAlignment = Alignment.Center,
    ) { VelthonIcon(VIcon.Messages, 18.dp) }
}

@Composable
private fun Recordings() {
    val ctx = LocalContext.current
    val files = remember { CallRecorder.dir(ctx).listFiles()?.filter { it.extension == "m4a" }?.sortedByDescending { it.lastModified() } ?: emptyList() }
    var playing by remember { mutableStateOf<File?>(null) }
    val player = remember { mutableStateOf<MediaPlayer?>(null) }
    DisposableEffect(Unit) { onDispose { player.value?.release() } }
    val fmt = remember { SimpleDateFormat("EEE d MMM · h:mm a", Locale.getDefault()) }
    if (files.isEmpty()) Empty("No recordings yet.\nTap Record during a call, or turn on Auto-record.")
    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(vertical = 8.dp)) {
        items(files) { f ->
            val title = f.nameWithoutExtension.removePrefix("Call_").substringBeforeLast("_").substringBeforeLast("_").replace('_', ' ')
            Row2(title, fmt.format(Date(f.lastModified())), People.initial(title), {
                player.value?.release(); player.value = null
                if (playing == f) playing = null else {
                    playing = f
                    player.value = MediaPlayer().apply { setDataSource(f.absolutePath); prepare(); start(); setOnCompletionListener { playing = null } }
                }
            }) { VelthonIcon(if (playing == f) VIcon.Hold else VIcon.Play, 20.dp) }
        }
    }
}

@Composable
fun Empty(text: String) {
    Box(Modifier.fillMaxSize().padding(40.dp), contentAlignment = Alignment.Center) {
        Text(text, color = V.Dim, fontFamily = V.Sans, fontSize = 14.sp, textAlign = TextAlign.Center)
    }
}
