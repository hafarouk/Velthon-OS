package tech.velthon.home.ui

import android.content.Intent
import android.os.Build
import android.provider.Settings
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.animation.slideOutVertically
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import tech.velthon.home.AppEntry
import tech.velthon.home.Apps
import tech.velthon.home.Phone
import kotlin.math.cos
import kotlin.math.roundToInt
import kotlin.math.sin

@Composable
fun HomeRoot(
    apps: List<AppEntry>,
    drawerOpen: Boolean,
    panelOpen: Boolean,
    setDrawer: (Boolean) -> Unit,
    setPanel: (Boolean) -> Unit,
    onReplayIntro: () -> Unit,
) {
    val ctx = LocalContext.current
    val now = rememberNow()
    var space by remember { mutableStateOf(Space.forHour(now.hour)) }
    var manual by remember { mutableStateOf(false) }
    LaunchedEffect(now.hour) { if (!manual) space = Space.forHour(now.hour) }

    val edgePx = with(LocalDensity.current) { 28.dp.toPx() }
    val overlayOpen by rememberUpdatedState(drawerOpen || panelOpen)
    Box(
        Modifier
            .fillMaxSize()
            .background(Color.Black)
            .pointerInput(Unit) {
                var start = Offset.Zero
                var total = Offset.Zero
                detectDragGestures(
                    onDragStart = { start = it; total = Offset.Zero },
                    onDragEnd = {
                        if (!overlayOpen) when {
                            start.x > size.width - edgePx && total.x < -60f -> setPanel(true)
                            total.y > 140f && kotlin.math.abs(total.y) > kotlin.math.abs(total.x) -> Phone.openNotifications(ctx)
                            total.y < -160f && kotlin.math.abs(total.y) > kotlin.math.abs(total.x) -> setDrawer(true)
                        }
                    },
                ) { change, amount -> change.consume(); total += amount }
            },
    ) {
        HomeContent(apps, now, space) { space = it; manual = true }
        ThumbArc(apps, Modifier.align(Alignment.BottomCenter)) { setDrawer(true) }

        AnimatedVisibility(drawerOpen, enter = fadeIn() + slideInVertically { it / 3 }, exit = fadeOut() + slideOutVertically { it / 3 }) {
            Drawer(apps) { setDrawer(false) }
        }
        AnimatedVisibility(panelOpen, enter = fadeIn(), exit = fadeOut()) {
            Box(Modifier.fillMaxSize().background(Color(0x8C000000)).clickable(MutableInteractionSource(), null) { setPanel(false) })
        }
        AnimatedVisibility(
            panelOpen,
            enter = slideInHorizontally { it },
            exit = slideOutHorizontally { it },
            modifier = Modifier.align(Alignment.CenterEnd),
        ) {
            ControlPanel(now, onClose = { setPanel(false) }, onReplayIntro = { setPanel(false); onReplayIntro() })
        }
    }
}

@Composable
private fun HomeContent(apps: List<AppEntry>, now: Now, space: Space, onSpace: (Space) -> Unit) {
    val ctx = LocalContext.current
    val battery = remember(now.minute) { Phone.battery(ctx) }
    val alarm = remember(now.minute) { Phone.nextAlarm(ctx) }
    val spaceApps = remember(apps, space) { Apps.forSpace(apps, space.wanted) }

    Column(Modifier.fillMaxSize().systemBarsPadding().padding(top = 8.dp)) {
        Row(Modifier.padding(horizontal = 22.dp), horizontalArrangement = Arrangement.spacedBy(22.dp)) {
            Space.entries.forEach { s ->
                val on = s == space
                Text(
                    s.title,
                    color = if (on) V.Cream else V.Dim,
                    fontFamily = V.Sans, fontSize = 14.sp,
                    modifier = Modifier
                        .clickable { onSpace(s) }
                        .drawBehind { if (on) drawRect(V.Gold, topLeft = Offset(0f, size.height - 4f), size = androidx.compose.ui.geometry.Size(size.width, 4f)) }
                        .padding(vertical = 10.dp),
                )
            }
        }
        Text(space.greeting, color = V.Cream, fontFamily = V.Sans, fontSize = 30.sp, modifier = Modifier.padding(start = 22.dp, top = 22.dp))
        Text(space.why, color = V.Muted, fontFamily = V.Sans, fontSize = 13.sp, modifier = Modifier.padding(start = 22.dp, top = 4.dp))

        Column(Modifier.padding(horizontal = 18.dp).padding(top = 18.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            SpaceCard("TODAY", "${now.time} · ${now.dateShort}", "${Space.forHour(now.hour).title} by the clock", Modifier.fillMaxWidth())
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                SpaceCard("NEXT ALARM", alarm ?: "None set", "Tap Clock to change", Modifier.weight(1f))
                SpaceCard("BATTERY", "${battery.percent}%", if (battery.charging) "Charging" else "On battery", Modifier.weight(1f))
            }
        }

        Text("FOR THIS SPACE", color = V.Dim, fontFamily = V.Sans, fontSize = 11.sp, letterSpacing = 1.4.sp, modifier = Modifier.padding(start = 22.dp, top = 22.dp, bottom = 10.dp))
        Row(Modifier.fillMaxWidth().padding(horizontal = 26.dp), horizontalArrangement = Arrangement.SpaceBetween) {
            spaceApps.forEach { a -> AppCell(a, 52.dp) { Apps.launch(ctx, a) } }
        }
    }
}

@Composable
private fun SpaceCard(label: String, title: String, sub: String, modifier: Modifier) {
    Column(
        modifier
            .background(V.Card, RoundedCornerShape(20.dp))
            .border(1.dp, V.CardEdge, RoundedCornerShape(20.dp))
            .padding(horizontal = 16.dp, vertical = 14.dp),
    ) {
        Text(label, color = V.Gold, fontFamily = V.Sans, fontSize = 11.sp, letterSpacing = 1.4.sp)
        Text(title, color = V.Cream, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 18.sp, modifier = Modifier.padding(top = 8.dp), maxLines = 1, overflow = TextOverflow.Ellipsis)
        Text(sub, color = V.Muted, fontFamily = V.Sans, fontSize = 12.sp, modifier = Modifier.padding(top = 4.dp))
    }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun AppCell(app: AppEntry, size: androidx.compose.ui.unit.Dp, onLongPress: (() -> Unit)? = null, onClick: () -> Unit) {
    Column(
        Modifier.width(72.dp).combinedClickable(onLongClick = onLongPress, onClick = onClick),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Image(app.icon, app.label, Modifier.size(size).clip(RoundedCornerShape(16.dp)))
        Text(app.label, color = V.Muted, fontFamily = V.Sans, fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, textAlign = TextAlign.Center, modifier = Modifier.padding(top = 6.dp))
    }
}

/** Main apps on a thumb-reachable arc, gold V in the middle opens all apps. */
@Composable
private fun ThumbArc(apps: List<AppEntry>, modifier: Modifier, onAllApps: () -> Unit) {
    val ctx = LocalContext.current
    val items = listOf(
        VIcon.Phone to "phone", VIcon.Messages to "messages", VIcon.Camera to "camera",
        VIcon.Browser to "browser", VIcon.Store to "store", VIcon.Gallery to "gallery",
    )
    val angles = listOf(202f, 226f, 250f, 290f, 314f, 338f)
    Box(modifier.fillMaxWidth().height(200.dp).navigationBarsPadding()) {
        Box(
            Modifier.align(Alignment.BottomCenter).offset(y = 160.dp).size(320.dp)
                .border(1.dp, V.GoldEdge, CircleShape)
                .background(Brush.radialGradient(listOf(Color(0x10F8C400), Color.Transparent)), CircleShape),
        )
        val density = LocalDensity.current
        BoxWithConstraints(Modifier.fillMaxSize()) {
            val cx = with(density) { maxWidth.toPx() } / 2f
            val cy = with(density) { maxHeight.toPx() } + with(density) { 0.dp.toPx() }
            val r = with(density) { 160.dp.toPx() }
            val half = with(density) { 26.dp.toPx() }
            items.forEachIndexed { i, (icon, role) ->
                val a = Math.toRadians(angles[i].toDouble())
                val x = cx + r * cos(a).toFloat() - half
                val y = cy + r * sin(a).toFloat() - half
                Box(
                    Modifier.offset { IntOffset(x.roundToInt(), y.roundToInt()) }
                        .size(52.dp).clip(RoundedCornerShape(17.dp))
                        .background(V.Tile).border(1.dp, V.GoldEdge, RoundedCornerShape(17.dp))
                        .clickable { Apps.openRole(ctx, role, apps) },
                    contentAlignment = Alignment.Center,
                ) { VelthonIcon(icon) }
            }
        }
        Box(
            Modifier.align(Alignment.BottomCenter).padding(bottom = 22.dp).size(64.dp)
                .background(V.Gold, CircleShape).clip(CircleShape).clickable(onClick = onAllApps),
            contentAlignment = Alignment.Center,
        ) {
            Canvas(Modifier.size(28.dp)) {
                val k = size.width / 24f
                val p = androidx.compose.ui.graphics.Path().apply { moveTo(4 * k, 5 * k); lineTo(12 * k, 19 * k); lineTo(20 * k, 5 * k) }
                drawPath(p, V.Ink, style = Stroke(2.4f * k, cap = StrokeCap.Round, join = StrokeJoin.Round))
            }
        }
    }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun Drawer(apps: List<AppEntry>, onClose: () -> Unit) {
    val ctx = LocalContext.current
    var q by remember { mutableStateOf("") }
    val shown = remember(apps, q) { if (q.isBlank()) apps else apps.filter { it.label.contains(q.trim(), true) } }
    Column(Modifier.fillMaxSize().background(Color(0xF7050505)).systemBarsPadding()) {
        Row(
            Modifier.padding(18.dp).fillMaxWidth().background(V.Card, RoundedCornerShape(16.dp)).padding(horizontal = 14.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            VelthonIcon(VIcon.Search, 20.dp)
            Spacer(Modifier.width(10.dp))
            Box(Modifier.weight(1f)) {
                if (q.isEmpty()) Text("Search apps", color = V.Dim, fontFamily = V.Sans, fontSize = 15.sp)
                BasicTextField(q, { q = it }, singleLine = true, cursorBrush = SolidColor(V.Gold),
                    textStyle = TextStyle(color = V.Cream, fontFamily = V.Sans, fontSize = 15.sp), modifier = Modifier.fillMaxWidth())
            }
            Text("Close", color = V.Gold, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.clickable(onClick = onClose).padding(start = 12.dp))
        }
        LazyVerticalGrid(GridCells.Fixed(4), Modifier.fillMaxSize(), contentPadding = PaddingValues(12.dp), verticalArrangement = Arrangement.spacedBy(18.dp)) {
            items(shown, key = { it.component.flattenToString() }) { a ->
                Box(contentAlignment = Alignment.Center) {
                    AppCell(a, 54.dp, onLongPress = { Apps.appInfo(ctx, a) }) { Apps.launch(ctx, a); onClose() }
                }
            }
        }
    }
}

@Composable
private fun ControlPanel(now: Now, onClose: () -> Unit, onReplayIntro: () -> Unit) {
    val ctx = LocalContext.current
    var torch by remember { mutableStateOf(Phone.torchState()) }
    val battery = remember(now.minute) { Phone.battery(ctx) }
    fun open(action: String) { Apps.start(ctx, Intent(action)); onClose() }
    val wifi = if (Build.VERSION.SDK_INT >= 29) Settings.Panel.ACTION_WIFI else Settings.ACTION_WIFI_SETTINGS

    class Tile(val icon: VIcon, val name: String, val sub: String, val on: Boolean = false, val act: () -> Unit)
    val tiles = listOf(
        Tile(VIcon.Wifi, "Wi-Fi", "Networks") { open(wifi) },
        Tile(VIcon.Bluetooth, "Bluetooth", "Devices") { open(Settings.ACTION_BLUETOOTH_SETTINGS) },
        Tile(VIcon.Flashlight, "Flashlight", if (torch) "On" else "Off", torch) { torch = Phone.toggleTorch(ctx) },
        Tile(VIcon.Quiet, "Quiet", "Do not disturb") { open("android.settings.ZEN_MODE_SETTINGS") },
        Tile(VIcon.Battery, "Battery", "${battery.percent}%") { open(Intent.ACTION_POWER_USAGE_SUMMARY) },
        Tile(VIcon.Display, "Display", "Brightness, 120 Hz") { open(Settings.ACTION_DISPLAY_SETTINGS) },
        Tile(VIcon.Location, "Location", "On / off") { open(Settings.ACTION_LOCATION_SOURCE_SETTINGS) },
        Tile(VIcon.Settings, "Settings", "All settings") { open(Settings.ACTION_SETTINGS) },
        Tile(VIcon.Spaces, "Notifications", "Open shade") { onClose(); Phone.openNotifications(ctx) },
        Tile(VIcon.Play, "VELTHON intro", "Play again", act = onReplayIntro),
    )
    Column(
        Modifier.systemBarsPadding().padding(vertical = 24.dp).padding(end = 10.dp).width(310.dp)
            .background(Color(0xFF0F0F0E), RoundedCornerShape(30.dp))
            .border(1.dp, Color(0x33F8C400), RoundedCornerShape(30.dp))
            .padding(16.dp),
    ) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.Bottom) {
            Text("Control", color = V.Cream, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 22.sp, modifier = Modifier.weight(1f))
            Text("${now.dateShort} · ${battery.percent}%", color = V.Muted, fontFamily = V.Sans, fontSize = 12.sp)
        }
        Spacer(Modifier.height(14.dp))
        tiles.chunked(2).forEach { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.padding(bottom = 8.dp)) {
                row.forEach { t ->
                    val ink = if (t.on) V.Ink else V.Cream
                    Column(
                        Modifier.weight(1f).heightIn(min = 86.dp).clip(RoundedCornerShape(20.dp))
                            .background(if (t.on) V.Gold else Color(0xFF171715))
                            .border(1.dp, if (t.on) V.Gold else V.CardEdge, RoundedCornerShape(20.dp))
                            .clickable { t.act() }.padding(12.dp),
                    ) {
                        VelthonIcon(t.icon, 22.dp, line = ink, accent = if (t.on) V.Ink else V.Gold)
                        Spacer(Modifier.height(10.dp))
                        Text(t.name, color = ink, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 13.sp)
                        Text(t.sub, color = if (t.on) Color(0xFF3A3220) else V.Dim, fontFamily = V.Sans, fontSize = 11.sp, maxLines = 1)
                    }
                }
            }
        }
    }
}
