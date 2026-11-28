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
    var notifOpen by remember { mutableStateOf(false) }
    androidx.activity.compose.BackHandler(enabled = notifOpen) { notifOpen = false }
    val overlayOpen by rememberUpdatedState(drawerOpen || panelOpen || notifOpen)
    Box(
        Modifier
            .fillMaxSize()
            .background(V.Bg)
            .pointerInput(Unit) {
                var start = Offset.Zero
                var total = Offset.Zero
                detectDragGestures(
                    onDragStart = { start = it; total = Offset.Zero },
                    onDragEnd = {
                        if (!overlayOpen) when {
                            start.x > size.width - edgePx && total.x < -60f -> setPanel(true)
                            total.y > 140f && kotlin.math.abs(total.y) > kotlin.math.abs(total.x) -> { val s = tech.velthon.home.shade.ShadeService.instance; if (s != null) s.openShade() else notifOpen = true }
                            total.y < -160f && kotlin.math.abs(total.y) > kotlin.math.abs(total.x) -> setDrawer(true)
                        }
                    },
                ) { change, amount -> change.consume(); total += amount }
            },
    ) {
        HomeContent(apps, now, space) { space = it; manual = true }
        OrbitDial(apps, Modifier.align(Alignment.BottomCenter).navigationBarsPadding()) { setDrawer(true) }

        AnimatedVisibility(drawerOpen, enter = fadeIn() + slideInVertically { it / 3 }, exit = fadeOut() + slideOutVertically { it / 3 }) {
            FolderDrawer(apps) { setDrawer(false) }
        }
        AnimatedVisibility(notifOpen, enter = fadeIn() + slideInVertically { -it / 4 }, exit = fadeOut() + slideOutVertically { -it / 4 }) {
            NotificationCenter(now) { notifOpen = false }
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

    Column(Modifier.fillMaxSize()) {
        VStatusBar(now, Modifier.padding(top = 4.dp))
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
        Text(space.greeting, color = V.Cream, fontFamily = V.Sans, fontSize = 28.sp, modifier = Modifier.padding(start = 22.dp, top = 12.dp))
        Text(space.why, color = V.Muted, fontFamily = V.Sans, fontSize = 13.sp, modifier = Modifier.padding(start = 22.dp, top = 4.dp))

        Column(Modifier.padding(horizontal = 18.dp).padding(top = 12.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            SpaceCard("TODAY", "${now.time} · ${now.dateShort}", "${Space.forHour(now.hour).title} by the clock", Modifier.fillMaxWidth())
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                SpaceCard("NEXT ALARM", alarm ?: "None set", "Tap Clock to change", Modifier.weight(1f))
                SpaceCard("BATTERY", "${battery.percent}%", if (battery.charging) "Charging" else "On battery", Modifier.weight(1f))
            }
        }

        Text("FOR THIS SPACE", color = V.Dim, fontFamily = V.Sans, fontSize = 11.sp, letterSpacing = 1.4.sp, modifier = Modifier.padding(start = 22.dp, top = 14.dp, bottom = 8.dp))
        Row(Modifier.fillMaxWidth().padding(horizontal = 22.dp), horizontalArrangement = Arrangement.SpaceBetween) {
            spaceApps.forEach { a -> AppCell(a, 54.dp) { Apps.launch(ctx, a) } }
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
        AppIcon(app, size)
        Text(app.label, color = V.Muted, fontFamily = V.Sans, fontSize = 11.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, textAlign = TextAlign.Center, modifier = Modifier.padding(top = 6.dp))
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
        Tile(VIcon.Spaces, "Phone shade", "Xiaomi notifications") { onClose(); Phone.openNotifications(ctx) },
        Tile(VIcon.Play, "VELTHON intro", "Play again", act = onReplayIntro),
    )
    Column(
        Modifier.systemBarsPadding().padding(vertical = 24.dp).padding(end = 10.dp).width(310.dp)
            .background(V.Panel, RoundedCornerShape(30.dp))
            .border(1.dp, V.Gold.copy(alpha = .2f), RoundedCornerShape(30.dp))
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
                            .background(if (t.on) V.Gold else V.Surface)
                            .border(1.dp, if (t.on) V.Gold else V.CardEdge, RoundedCornerShape(20.dp))
                            .clickable { t.act() }.padding(12.dp),
                    ) {
                        VelthonIcon(t.icon, 22.dp, line = ink, accent = if (t.on) V.Ink else V.Gold)
                        Spacer(Modifier.height(10.dp))
                        Text(t.name, color = ink, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 13.sp)
                        Text(t.sub, color = if (t.on) V.Ink.copy(alpha = .7f) else V.Dim, fontFamily = V.Sans, fontSize = 11.sp, maxLines = 1)
                    }
                }
            }
        }
    }
}
