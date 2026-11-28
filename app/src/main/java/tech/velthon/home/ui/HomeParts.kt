package tech.velthon.home.ui

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.exponentialDecay
import androidx.compose.animation.core.tween
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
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
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.scale
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.util.VelocityTracker
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.launch
import tech.velthon.home.AppEntry
import tech.velthon.home.Apps
import tech.velthon.home.Clones
import tech.velthon.home.Folder
import tech.velthon.home.Folders
import tech.velthon.home.Notifs
import tech.velthon.home.Phone
import tech.velthon.home.VNote
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.roundToInt
import kotlin.math.sin

// ---------------------------------------------------------------- VELTHON status bar

private fun network(ctx: Context): String = runCatching {
    val cm = ctx.getSystemService(ConnectivityManager::class.java)
    val c = cm.getNetworkCapabilities(cm.activeNetwork) ?: return "No signal"
    when {
        c.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) -> "Wi-Fi"
        c.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) -> "LTE"
        else -> "Online"
    }
}.getOrDefault("")

@Composable
fun VStatusBar(now: Now, modifier: Modifier = Modifier) {
    val ctx = LocalContext.current
    val battery = remember(now.minute) { Phone.battery(ctx) }
    val net = remember(now.minute) { network(ctx) }
    val count = Notifs.list.size
    Row(modifier.fillMaxWidth().padding(horizontal = 22.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(now.time, color = V.Cream, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 14.sp)
        if (count > 0) {
            Box(Modifier.padding(start = 10.dp).background(V.Gold, RoundedCornerShape(50)).padding(horizontal = 7.dp, vertical = 1.dp)) {
                Text("$count", color = V.Ink, fontFamily = V.Sans, fontSize = 11.sp)
            }
        }
        Spacer(Modifier.weight(1f))
        Text(net, color = V.Muted, fontFamily = V.Sans, fontSize = 12.sp)
        Spacer(Modifier.width(10.dp))
        Box(Modifier.size(24.dp, 12.dp).border(1.dp, V.Muted, RoundedCornerShape(3.dp)).padding(2.dp)) {
            Box(Modifier.fillMaxHeight().fillMaxWidth(battery.percent / 100f).background(if (battery.percent <= 15) Color(0xFFE5484D) else V.Gold, RoundedCornerShape(1.dp)))
        }
        Text(" ${battery.percent}%", color = V.Muted, fontFamily = V.Sans, fontSize = 12.sp)
    }
}

// ---------------------------------------------------------------- Orbit around the V

/** The main apps circle slowly around the gold V. Spin them with a finger; tap to open; tap the V for all apps. */
@Composable
fun OrbitDial(apps: List<AppEntry>, modifier: Modifier, onAllApps: () -> Unit) {
    val ctx = LocalContext.current
    val items = remember(apps) {
        val base = listOf(
            VIcon.Phone to "phone", VIcon.Messages to "messages", VIcon.Camera to "camera", VIcon.Browser to "browser",
            VIcon.Store to "store", VIcon.Gallery to "gallery", VIcon.Contacts to "contacts", VIcon.Settings to "settings",
            VIcon.Clock to "clock", VIcon.Calc to "calculator",
        )
        base
    }
    val angle = remember { Animatable(0f) }
    val scope = rememberCoroutineScope()
    var dragging by remember { mutableStateOf(false) }
    // gentle continuous orbit: one turn every 90 s while untouched
    LaunchedEffect(dragging) {
        if (!dragging) while (true) {
            angle.animateTo(angle.value + 360f, tween(90_000, easing = LinearEasing))
        }
    }
    val density = LocalDensity.current
    BoxWithConstraints(modifier.fillMaxWidth().height(330.dp)) {
        val w = with(density) { maxWidth.toPx() }
        val h = with(density) { maxHeight.toPx() }
        val cx = w / 2f
        val cy = h - with(density) { 118.dp.toPx() }
        val r = with(density) { 126.dp.toPx() }
        val tile = 62.dp
        val half = with(density) { (tile / 2).toPx() }

        // orbit ring
        Box(
            Modifier.offset { IntOffset((cx - r).roundToInt(), (cy - r).roundToInt()) }
                .size(with(density) { (r * 2).toDp() })
                .border(1.dp, V.GoldEdge, CircleShape)
                .background(Brush.radialGradient(listOf(V.Gold.copy(alpha = .07f), Color.Transparent)), CircleShape),
        )
        // spin gesture over the whole dial
        Box(
            Modifier.fillMaxSize().pointerInput(Unit) {
                val tracker = VelocityTracker()
                detectDragGestures(
                    onDragStart = { dragging = true; tracker.resetTracking(); scope.launch { angle.stop() } },
                    onDragEnd = {
                        val v = tracker.calculateVelocity().x
                        scope.launch {
                            angle.animateDecay(v / r * (180f / PI.toFloat()) * 0.6f, exponentialDecay(1.6f))
                            dragging = false
                        }
                    },
                    onDragCancel = { dragging = false },
                ) { change, amount ->
                    change.consume()
                    tracker.addPosition(change.uptimeMillis, change.position)
                    val dir = if (change.position.y < cy) 1f else -1f
                    scope.launch { angle.snapTo(angle.value + dir * amount.x / r * (180f / PI.toFloat())) }
                }
            },
        )
        val n = items.size
        items.forEachIndexed { i, (icon, role) ->
            val deg = angle.value + i * 360f / n - 90f
            val a = deg * PI.toFloat() / 180f
            val x = cx + r * cos(a)
            val y = cy + r * sin(a)
            val below = ((y - cy) / r).coerceIn(-1f, 1f)            // 1 = bottom of the circle
            val vis = (1f - (below + 0.15f).coerceAtLeast(0f) * 1.3f).coerceIn(0f, 1f)
            if (vis > 0.02f) {
                Box(
                    Modifier.offset { IntOffset((x - half).roundToInt(), (y - half).roundToInt()) }
                        .size(tile).alpha(vis).scale(0.86f + 0.14f * vis)
                        .clip(RoundedCornerShape(20.dp)).background(V.Tile).border(1.dp, V.GoldEdge, RoundedCornerShape(20.dp))
                        .clickable { openRole(ctx, role, apps) },
                    contentAlignment = Alignment.Center,
                ) { VelthonIcon(icon, 28.dp) }
            }
        }
        // the V
        Box(
            Modifier.offset { IntOffset((cx - with(density) { 40.dp.toPx() }).roundToInt(), (cy - with(density) { 40.dp.toPx() }).roundToInt()) }
                .size(80.dp).clip(CircleShape).background(V.Gold).clickable(onClick = onAllApps),
            contentAlignment = Alignment.Center,
        ) {
            Canvas(Modifier.size(34.dp)) {
                val k = size.width / 24f
                val p = androidx.compose.ui.graphics.Path().apply { moveTo(4 * k, 5 * k); lineTo(12 * k, 19 * k); lineTo(20 * k, 5 * k) }
                drawPath(p, V.Ink, style = Stroke(2.4f * k, cap = StrokeCap.Round, join = StrokeJoin.Round))
            }
        }
    }
}

private fun openRole(ctx: Context, role: String, apps: List<AppEntry>) {
    val ours = mapOf(
        "contacts" to tech.velthon.home.phone.ContactsActivity::class.java,
        "settings" to tech.velthon.home.tools.SettingsActivity::class.java,
        "calculator" to tech.velthon.home.tools.CalculatorActivity::class.java,
    )
    ours[role]?.let { Apps.start(ctx, android.content.Intent(ctx, it)); return }
    if (role == "clock") { Apps.find(apps, "clock")?.let { Apps.launch(ctx, it) } ?: Apps.start(ctx, android.content.Intent(android.provider.AlarmClock.ACTION_SHOW_ALARMS)); return }
    Apps.openRole(ctx, role, apps)
}

// ---------------------------------------------------------------- Notification centre

@Composable
fun NotificationCenter(now: Now, onClose: () -> Unit) {
    val ctx = LocalContext.current
    val allowed = remember { Notifs.allowed(ctx) }
    val list = Notifs.list
    val fmt = remember { SimpleDateFormat("h:mm", Locale.getDefault()) }
    Column(
        Modifier.fillMaxSize().background(V.Bg.copy(alpha = .97f)).clickable(remember { androidx.compose.foundation.interaction.MutableInteractionSource() }, null) {}
            .navigationBarsPadding(),
    ) {
        VStatusBar(now)
        Row(Modifier.fillMaxWidth().padding(horizontal = 22.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(now.dateLong, color = V.Gold, fontFamily = V.Sans, fontSize = 12.sp, letterSpacing = 1.sp)
                Text("Notifications", color = V.Cream, fontFamily = V.Sans, fontSize = 28.sp)
            }
            if (list.any { it.clearable }) Text(
                "Clear all", color = V.Gold, fontFamily = V.Sans, fontSize = 14.sp,
                modifier = Modifier.clip(RoundedCornerShape(14.dp)).border(1.dp, V.GoldEdge, RoundedCornerShape(14.dp)).clickable { Notifs.clearAll() }.padding(horizontal = 14.dp, vertical = 8.dp),
            )
        }
        if (!allowed) {
            Column(
                Modifier.padding(18.dp).fillMaxWidth().background(V.Card, RoundedCornerShape(20.dp)).border(1.dp, V.GoldEdge, RoundedCornerShape(20.dp))
                    .clickable { Notifs.askAccess(ctx) }.padding(16.dp),
            ) {
                Text("Show your notifications here", color = V.Cream, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 16.sp)
                Text("Tap, then turn on “VELTHON notifications”.", color = V.Muted, fontFamily = V.Sans, fontSize = 13.sp, modifier = Modifier.padding(top = 4.dp))
            }
        } else if (list.isEmpty()) {
            Text("You're all caught up", color = V.Dim, fontFamily = V.Sans, fontSize = 15.sp, modifier = Modifier.padding(26.dp))
        }
        LazyColumn(Modifier.weight(1f), contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(list, key = { it.key }) { n -> NoteCard(n, fmt) { Notifs.open(ctx, n); onClose() } }
        }
        Box(
            Modifier.align(Alignment.CenterHorizontally).padding(14.dp).size(56.dp, 5.dp).clip(RoundedCornerShape(3.dp)).background(V.Dim)
                .clickable(onClick = onClose),
        )
    }
}

@Composable
fun NoteCard(n: VNote, fmt: SimpleDateFormat, compact: Boolean = false, onOpen: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().background(V.Card, RoundedCornerShape(20.dp)).border(1.dp, V.CardEdge, RoundedCornerShape(20.dp))
            .clickable(onClick = onOpen).padding(14.dp),
        verticalAlignment = Alignment.Top,
    ) {
        Box(Modifier.size(34.dp).clip(RoundedCornerShape(11.dp)).background(V.Tile).border(1.dp, V.GoldEdge, RoundedCornerShape(11.dp)), contentAlignment = Alignment.Center) {
            Text(n.app.take(1).uppercase(), color = V.Gold, fontFamily = V.Sans, fontSize = 15.sp)
        }
        Column(Modifier.weight(1f).padding(start = 12.dp)) {
            Row {
                Text(n.app, color = V.Dim, fontFamily = V.Sans, fontSize = 11.sp, modifier = Modifier.weight(1f), maxLines = 1)
                Text(fmt.format(Date(n.time)), color = V.Dim, fontFamily = V.Sans, fontSize = 11.sp)
            }
            if (n.title.isNotBlank()) Text(n.title, color = V.Cream, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 15.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(top = 2.dp))
            if (n.text.isNotBlank()) Text(n.text, color = V.Muted, fontFamily = V.Sans, fontSize = 13.sp, maxLines = if (compact) 1 else 3, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(top = 2.dp))
        }
        if (n.clearable && !compact) Text("×", color = V.Dim, fontSize = 20.sp, modifier = Modifier.padding(start = 8.dp).clickable { Notifs.dismiss(n) })
    }
}

// ---------------------------------------------------------------- All apps with automatic folders

@OptIn(ExperimentalFoundationApi::class)
@Composable
fun FolderDrawer(apps: List<AppEntry>, onClose: () -> Unit) {
    val ctx = LocalContext.current
    var q by remember { mutableStateOf("") }
    var mode by remember { mutableIntStateOf(0) }        // 0 folders, 1 A–Z
    var open by remember { mutableStateOf<Folder?>(null) }
    var menuFor by remember { mutableStateOf<AppEntry?>(null) }
    val groups = remember(apps) { Folders.group(ctx, apps) }
    val shown = remember(apps, q) { if (q.isBlank()) apps else apps.filter { it.label.contains(q.trim(), true) } }

    Column(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding()) {
        Row(
            Modifier.padding(start = 18.dp, end = 18.dp, top = 14.dp).fillMaxWidth().background(V.Card, RoundedCornerShape(16.dp)).padding(horizontal = 14.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            VelthonIcon(VIcon.Search, 20.dp)
            Spacer(Modifier.width(10.dp))
            Box(Modifier.weight(1f)) {
                if (q.isEmpty()) Text("Search ${apps.size} apps", color = V.Dim, fontFamily = V.Sans, fontSize = 15.sp)
                BasicTextField(q, { q = it }, singleLine = true, cursorBrush = SolidColor(V.Gold), textStyle = TextStyle(color = V.Cream, fontFamily = V.Sans, fontSize = 15.sp), modifier = Modifier.fillMaxWidth())
            }
            Text("Close", color = V.Gold, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.clickable(onClick = onClose).padding(start = 12.dp))
        }
        if (q.isBlank()) Row(Modifier.padding(horizontal = 18.dp, vertical = 12.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            listOf("Folders", "A – Z").forEachIndexed { i, t ->
                val on = mode == i
                Text(t, color = if (on) V.Ink else V.Cream, fontFamily = V.Sans, fontSize = 13.sp,
                    modifier = Modifier.clip(RoundedCornerShape(50)).background(if (on) V.Cream else Color.Transparent)
                        .border(1.dp, if (on) V.Cream else V.CardEdge, RoundedCornerShape(50)).clickable { mode = i; open = null }
                        .padding(horizontal = 14.dp, vertical = 8.dp))
            }
        }
        val cell: @Composable (AppEntry) -> Unit = { a ->
            Column(
                Modifier.fillMaxWidth().combinedClickable(onLongClick = { menuFor = a }) { Apps.launch(ctx, a); onClose() },
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Box {
                    AppIcon(a, 56.dp)
                    if (a.clone) Box(Modifier.align(Alignment.BottomEnd).size(18.dp).clip(CircleShape).background(V.Gold), contentAlignment = Alignment.Center) {
                        Text("2", color = V.Ink, fontFamily = V.Sans, fontSize = 10.sp)
                    }
                }
                Text(a.label, color = V.Muted, fontFamily = V.Sans, fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, textAlign = TextAlign.Center, modifier = Modifier.padding(top = 6.dp))
            }
        }
        val folder = open
        if (q.isNotBlank() || mode == 1 || folder != null) {
            val list = if (folder != null && q.isBlank()) groups.firstOrNull { it.first == folder }?.second.orEmpty() else shown
            if (folder != null && q.isBlank()) Row(Modifier.padding(horizontal = 18.dp), verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.size(36.dp).clip(CircleShape).clickable { open = null }, contentAlignment = Alignment.Center) { VelthonIcon(VIcon.Back, 20.dp) }
                Text(folder.title, color = V.Cream, fontFamily = V.Sans, fontSize = 22.sp, modifier = Modifier.padding(start = 6.dp))
            }
            LazyVerticalGrid(GridCells.Fixed(4), Modifier.fillMaxSize(), contentPadding = PaddingValues(14.dp), verticalArrangement = Arrangement.spacedBy(18.dp)) {
                items(list, key = { it.component.flattenToString() + it.clone }) { cell(it) }
            }
        } else {
            LazyVerticalGrid(GridCells.Fixed(2), Modifier.fillMaxSize(), contentPadding = PaddingValues(14.dp), horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                items(groups, key = { it.first.name }) { (f, list) ->
                    Column(
                        Modifier.background(V.Card, RoundedCornerShape(22.dp)).border(1.dp, V.CardEdge, RoundedCornerShape(22.dp))
                            .clickable { open = f }.padding(14.dp),
                    ) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            VelthonIcon(f.icon, 18.dp)
                            Text("  ${f.title}", color = V.Cream, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 14.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                            Text("${list.size}", color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp)
                        }
                        Spacer(Modifier.height(12.dp))
                        list.take(4).chunked(2).forEach { row ->
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.padding(bottom = 8.dp)) {
                                row.forEach { a ->
                                    AppIcon(a, 48.dp, Modifier.combinedClickable(onLongClick = { menuFor = a }) { Apps.launch(ctx, a); onClose() })
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    val m = menuFor
    if (m != null) {
        Box(Modifier.fillMaxSize().background(Color(0x99000000)).clickable { menuFor = null }, contentAlignment = Alignment.BottomCenter) {
            Column(
                Modifier.fillMaxWidth().navigationBarsPadding().padding(14.dp).background(V.Panel, RoundedCornerShape(26.dp)).border(1.dp, V.GoldEdge, RoundedCornerShape(26.dp)).padding(18.dp),
            ) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    AppIcon(m, 48.dp)
                    Text("  ${m.label}", color = V.Cream, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 17.sp)
                }
                Spacer(Modifier.height(10.dp))
                val actions = buildList {
                    add("Open" to { Apps.launch(ctx, m); menuFor = null; onClose() })
                    if (!m.clone && m.component.packageName != ctx.packageName) add("Clone this app" to { Clones.clone(ctx, m.component.packageName); menuFor = null })
                    if (m.clone) add("Remove clone" to { Clones.remove(ctx, m.component.packageName); menuFor = null })
                    add("App info" to { Apps.appInfo(ctx, m); menuFor = null })
                }
                actions.forEach { (t, act) ->
                    Text(t, color = V.Cream, fontFamily = V.Sans, fontSize = 16.sp, modifier = Modifier.fillMaxWidth().clickable { act() }.padding(vertical = 13.dp))
                }
            }
        }
    }
}
