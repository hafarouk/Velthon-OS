package tech.velthon.home.sms

import android.Manifest
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.database.ContentObserver
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Telephony
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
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
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import tech.velthon.home.common.Initial
import tech.velthon.home.common.People
import tech.velthon.home.common.PermissionGate
import tech.velthon.home.common.Roles
import tech.velthon.home.phone.Dial
import tech.velthon.home.ui.V
import tech.velthon.home.ui.VIcon
import tech.velthon.home.ui.VelthonIcon
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Date
import java.util.Locale

class MessagesActivity : ComponentActivity() {
    private val version = mutableLongStateOf(0L)
    private val openAddress = mutableStateOf<String?>(null)
    private val draft = mutableStateOf("")
    private val observer = object : ContentObserver(Handler(Looper.getMainLooper())) {
        override fun onChange(selfChange: Boolean) { version.longValue++ }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        handle(intent)
        contentResolver.registerContentObserver(Telephony.Sms.CONTENT_URI, true, observer)
        val perms = buildList {
            add(Manifest.permission.READ_SMS); add(Manifest.permission.SEND_SMS); add(Manifest.permission.RECEIVE_SMS)
            add(Manifest.permission.READ_CONTACTS)
            if (Build.VERSION.SDK_INT >= 33) add(Manifest.permission.POST_NOTIFICATIONS)
        }.toTypedArray()
        setContent {
            PermissionGate(perms, !Roles.isSms(this), "messages", { Roles.smsRequest(this) }) {
                val v by version
                val addr by openAddress
                if (addr == null) Inbox(v, onOpen = { openAddress.value = it }, onNew = { openAddress.value = "" })
                else Conversation(addr!!, v, draft.value, onDraft = { draft.value = it }, onBack = { openAddress.value = null; draft.value = "" }, onAddress = { openAddress.value = it })
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handle(intent)
    }

    private fun handle(i: Intent?) {
        i ?: return
        i.getStringExtra("address")?.let { openAddress.value = it }
        val data = i.data
        if (data != null && data.scheme in setOf("sms", "smsto", "mms", "mmsto")) {
            openAddress.value = data.schemeSpecificPart.substringBefore('?').replace(",", ";")
        }
        (i.getStringExtra("sms_body") ?: i.getStringExtra(Intent.EXTRA_TEXT))?.let { draft.value = it }
    }

    override fun onDestroy() {
        contentResolver.unregisterContentObserver(observer)
        super.onDestroy()
    }
}

private val timeFmt = SimpleDateFormat("h:mm", Locale.getDefault())
private val dayFmt = SimpleDateFormat("EEE", Locale.getDefault())
private val dateFmt = SimpleDateFormat("d MMM", Locale.getDefault())

private fun whenText(ms: Long): String {
    val now = Calendar.getInstance()
    val c = Calendar.getInstance().apply { timeInMillis = ms }
    val days = (now.timeInMillis - ms) / 86_400_000L
    return when {
        now.get(Calendar.DAY_OF_YEAR) == c.get(Calendar.DAY_OF_YEAR) && now.get(Calendar.YEAR) == c.get(Calendar.YEAR) -> timeFmt.format(Date(ms))
        days < 2 -> "Yesterday"
        days < 7 -> dayFmt.format(Date(ms))
        else -> dateFmt.format(Date(ms))
    }
}

@Composable
private fun Inbox(v: Long, onOpen: (String) -> Unit, onNew: () -> Unit) {
    val ctx = LocalContext.current
    val threads = remember(v) { Sms.threads(ctx) }
    var filter by remember { mutableIntStateOf(0) }
    val filters = listOf("All", "Personal", "Codes", "Promos")
    val shown = remember(threads, filter) {
        if (filter == 0) threads else threads.filter { Sms.kind(it) == Kind.entries[filter - 1] }
    }
    val latestCode = remember(threads) {
        threads.firstOrNull { System.currentTimeMillis() - it.last.date < 15 * 60_000 && Sms.codeIn(it.last.body) != null }
    }

    Box(Modifier.fillMaxSize().background(V.Bg)) {
        LazyColumn(Modifier.fillMaxSize().systemBarsPadding(), contentPadding = PaddingValues(bottom = 110.dp)) {
            item { Text("Messages", color = V.Cream, fontFamily = V.Sans, fontSize = 30.sp, modifier = Modifier.padding(start = 22.dp, top = 22.dp)) }
            item {
                Row(Modifier.padding(start = 18.dp, top = 18.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    filters.forEachIndexed { i, f -> Chip(f, i == filter) { filter = i } }
                }
            }
            if (latestCode != null) item {
                val code = Sms.codeIn(latestCode.last.body) ?: ""
                Row(
                    Modifier.padding(horizontal = 18.dp).padding(top = 16.dp).fillMaxWidth()
                        .background(V.Card, RoundedCornerShape(20.dp)).border(1.dp, V.Gold.copy(alpha = .25f), RoundedCornerShape(20.dp)).padding(16.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(Modifier.weight(1f)) {
                        Text("VERIFICATION CODE", color = V.Gold, fontFamily = V.Sans, fontSize = 11.sp, letterSpacing = 1.4.sp)
                        Text(code, color = V.Cream, fontFamily = V.Sans, fontSize = 24.sp, letterSpacing = 4.sp, modifier = Modifier.padding(top = 6.dp))
                        Text("From ${latestCode.name ?: latestCode.address}", color = V.Muted, fontFamily = V.Sans, fontSize = 12.sp, modifier = Modifier.padding(top = 2.dp))
                    }
                    Text(
                        "Copy", color = V.Gold, fontFamily = V.Sans, fontSize = 13.sp,
                        modifier = Modifier.border(1.dp, V.Gold.copy(alpha = .5f), RoundedCornerShape(14.dp)).clickable {
                            ctx.getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("code", code.replace(" ", "")))
                        }.padding(horizontal = 14.dp, vertical = 10.dp),
                    )
                }
            }
            item { Spacer(Modifier.height(10.dp)) }
            if (shown.isEmpty()) item {
                Text("No messages here yet", color = V.Dim, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.padding(30.dp))
            }
            items(shown, key = { it.id }) { t ->
                val title = t.name ?: t.address
                Row(
                    Modifier.fillMaxWidth().clickable { onOpen(t.address) }.padding(horizontal = 22.dp, vertical = 12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Initial(People.initial(title), 46.dp, 18)
                    Column(Modifier.weight(1f).padding(start = 14.dp)) {
                        Row {
                            Text(title, color = V.Cream, fontFamily = V.Sans, fontWeight = if (t.unread > 0) FontWeight.Medium else FontWeight.Normal, fontSize = 16.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                            Text(whenText(t.last.date), color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp)
                        }
                        Text((if (t.last.mine) "You: " else "") + t.last.body, color = if (t.unread > 0) V.Cream else V.Muted, fontFamily = V.Sans, fontSize = 13.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(top = 3.dp))
                    }
                    Box(Modifier.padding(start = 10.dp).size(9.dp).background(if (t.unread > 0) V.Gold else Color.Transparent, CircleShape))
                }
            }
        }
        Row(
            Modifier.align(Alignment.BottomEnd).navigationBarsPadding().padding(22.dp).height(56.dp).clip(RoundedCornerShape(28.dp))
                .background(V.Gold).clickable(onClick = onNew).padding(horizontal = 22.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            VelthonIcon(VIcon.Edit, 20.dp, line = V.Ink, accent = V.Ink)
            Text("  New", color = V.Ink, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 15.sp)
        }
    }
}

@Composable
private fun Chip(text: String, on: Boolean, onClick: () -> Unit) {
    Text(
        text, color = if (on) V.Ink else V.Cream, fontFamily = V.Sans, fontSize = 13.sp,
        modifier = Modifier.clip(RoundedCornerShape(50)).background(if (on) V.Cream else Color.Transparent)
            .border(1.dp, if (on) V.Cream else V.Cream.copy(alpha = .14f), RoundedCornerShape(50))
            .clickable(onClick = onClick).padding(horizontal = 14.dp, vertical = 8.dp),
    )
}

@Composable
private fun Conversation(address: String, v: Long, draft: String, onDraft: (String) -> Unit, onBack: () -> Unit, onAddress: (String) -> Unit) {
    val ctx = LocalContext.current
    BackHandler(onBack = onBack)
    val isNew = address.isBlank()
    var to by remember { mutableStateOf("") }
    val thread = remember(address) { if (isNew) -1L else Sms.threadFor(ctx, address) }
    val msgs = remember(v, thread) { if (thread < 0) emptyList() else Sms.messages(ctx, thread) }
    val name = remember(address) { People.nameFor(ctx, address) }
    LaunchedEffect(thread, v) { if (thread >= 0) Sms.markRead(ctx, thread) }
    val list = rememberLazyListState()
    LaunchedEffect(msgs.size) { if (msgs.isNotEmpty()) list.scrollToItem(msgs.size - 1) }

    Column(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding().imePadding()) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 12.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(40.dp).clip(CircleShape).clickable(onClick = onBack), contentAlignment = Alignment.Center) { VelthonIcon(VIcon.Back, 22.dp) }
            if (isNew) {
                Box(Modifier.weight(1f).padding(start = 8.dp)) {
                    if (to.isEmpty()) Text("To: number", color = V.Dim, fontFamily = V.Sans, fontSize = 16.sp)
                    BasicTextField(to, { to = it }, singleLine = true, cursorBrush = SolidColor(V.Gold), textStyle = TextStyle(color = V.Cream, fontFamily = V.Sans, fontSize = 16.sp), modifier = Modifier.fillMaxWidth())
                }
            } else {
                Initial(People.initial(name ?: address), 40.dp, 16)
                Column(Modifier.weight(1f).padding(start = 12.dp)) {
                    Text(name ?: address, color = V.Cream, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 17.sp, maxLines = 1)
                    if (name != null) Text(address, color = V.Muted, fontFamily = V.Sans, fontSize = 12.sp)
                }
                Box(
                    Modifier.size(42.dp).clip(CircleShape).border(1.dp, V.Gold.copy(alpha = .35f), CircleShape).clickable { Dial.call(ctx, address) },
                    contentAlignment = Alignment.Center,
                ) { VelthonIcon(VIcon.Phone, 20.dp) }
            }
        }
        Box(Modifier.fillMaxWidth().height(1.dp).background(V.CardEdge))
        LazyColumn(Modifier.weight(1f).fillMaxWidth(), state = list, contentPadding = PaddingValues(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(msgs, key = { it.id }) { m ->
                Box(Modifier.fillMaxWidth(), contentAlignment = if (m.mine) Alignment.CenterEnd else Alignment.CenterStart) {
                    Column(horizontalAlignment = if (m.mine) Alignment.End else Alignment.Start) {
                        Text(
                            m.body, color = if (m.mine) V.Ink else V.Cream, fontFamily = V.Sans, fontSize = 15.sp, lineHeight = 20.sp,
                            modifier = Modifier.widthIn(max = 280.dp)
                                .background(if (m.mine) V.Cream else V.Bubble, if (m.mine) RoundedCornerShape(20.dp, 20.dp, 6.dp, 20.dp) else RoundedCornerShape(20.dp, 20.dp, 20.dp, 6.dp))
                                .padding(horizontal = 14.dp, vertical = 11.dp),
                        )
                        Text(whenText(m.date), color = V.Dim, fontFamily = V.Sans, fontSize = 11.sp, modifier = Modifier.padding(top = 3.dp, start = 6.dp, end = 6.dp))
                    }
                }
            }
        }
        Row(Modifier.padding(horizontal = 16.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            listOf("On my way", "Thanks!", "Call you later").forEach { q -> Chip(q, false) { onDraft(q) } }
        }
        Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
            Box(
                Modifier.weight(1f).background(V.Surface, RoundedCornerShape(24.dp)).border(1.dp, V.CardEdge, RoundedCornerShape(24.dp))
                    .padding(horizontal = 16.dp, vertical = 13.dp),
            ) {
                if (draft.isEmpty()) Text("Text message", color = V.Dim, fontFamily = V.Sans, fontSize = 15.sp)
                BasicTextField(draft, onDraft, cursorBrush = SolidColor(V.Gold), textStyle = TextStyle(color = V.Cream, fontFamily = V.Sans, fontSize = 15.sp), maxLines = 5, modifier = Modifier.fillMaxWidth())
            }
            Spacer(Modifier.width(10.dp))
            Box(
                Modifier.size(50.dp).clip(CircleShape).background(V.Gold).clickable {
                    val dest = if (isNew) to.trim() else address
                    if (Sms.send(ctx, dest, draft.trim())) {
                        onDraft("")
                        if (isNew) onAddress(dest)
                    }
                },
                contentAlignment = Alignment.Center,
            ) { VelthonIcon(VIcon.Send, 22.dp, line = V.Ink, accent = V.Ink) }
        }
    }
}
