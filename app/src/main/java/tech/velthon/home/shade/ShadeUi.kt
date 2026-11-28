package tech.velthon.home.shade

import android.accessibilityservice.AccessibilityService
import android.content.Intent
import android.os.Build
import android.provider.Settings
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectVerticalDragGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import tech.velthon.home.Notifs
import tech.velthon.home.Phone
import tech.velthon.home.ui.NoteCard
import tech.velthon.home.ui.V
import tech.velthon.home.ui.VIcon
import tech.velthon.home.ui.VelthonIcon
import tech.velthon.home.ui.rememberNow
import java.text.SimpleDateFormat
import java.util.Locale

/** The VELTHON top bar drawn over every app. Pull down (or tap) to open the VELTHON shade. */
@Composable
fun ShadeBar(onPull: () -> Unit) {
    val ctx = LocalContext.current
    val now = rememberNow()
    val battery = remember(now.minute) { Phone.battery(ctx) }
    val count = Notifs.list.size
    var drag by remember { mutableFloatStateOf(0f) }
    Row(
        Modifier.fillMaxSize().background(V.Bg)
            .pointerInput(Unit) {
                detectVerticalDragGestures(onDragEnd = { if (drag > 12f) onPull(); drag = 0f }, onDragCancel = { drag = 0f }) { c, dy -> c.consume(); drag += dy }
            }
            .clickable(onClick = onPull)
            .padding(horizontal = 18.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(now.time, color = V.Cream, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 13.sp)
        if (count > 0) Box(Modifier.padding(start = 8.dp).background(V.Gold, RoundedCornerShape(50)).padding(horizontal = 6.dp)) {
            Text("$count", color = V.Ink, fontFamily = V.Sans, fontSize = 10.sp)
        }
        Spacer(Modifier.weight(1f))
        Box(Modifier.size(22.dp, 11.dp).border(1.dp, V.Muted, RoundedCornerShape(3.dp)).padding(2.dp)) {
            Box(Modifier.fillMaxHeight().fillMaxWidth(battery.percent / 100f).background(if (battery.percent <= 15) Color(0xFFE5484D) else V.Gold, RoundedCornerShape(1.dp)))
        }
        Text(" ${battery.percent}%", color = V.Muted, fontFamily = V.Sans, fontSize = 11.sp)
    }
}

private class QTile(val icon: VIcon, val name: String, val on: Boolean, val act: () -> Unit)

/** The VELTHON pull-down shade: quick toggles, brightness and notifications. */
@Composable
fun ShadePanel(svc: ShadeService, onClose: () -> Unit) {
    val ctx = LocalContext.current
    val now = rememberNow()
    val fmt = remember { SimpleDateFormat("h:mm", Locale.getDefault()) }
    var torch by remember { mutableStateOf(Phone.torchState()) }
    var dnd by remember { mutableStateOf(Shade.dnd(ctx)) }
    var rotate by remember { mutableStateOf(Shade.autoRotate(ctx)) }
    var bright by remember { mutableFloatStateOf(Shade.brightness(ctx)) }
    var pull by remember { mutableFloatStateOf(0f) }
    val battery = remember(now.minute) { Phone.battery(ctx) }

    fun panel(action: String) = svc.launch(Intent(action))
    val wifi = if (Build.VERSION.SDK_INT >= 29) Settings.Panel.ACTION_WIFI else Settings.ACTION_WIFI_SETTINGS
    val data = if (Build.VERSION.SDK_INT >= 29) Settings.Panel.ACTION_INTERNET_CONNECTIVITY else Settings.ACTION_WIRELESS_SETTINGS
    val tiles = listOf(
        QTile(VIcon.Wifi, "Wi-Fi", false) { panel(wifi) },
        QTile(VIcon.Browser, "Mobile data", false) { panel(data) },
        QTile(VIcon.Bluetooth, "Bluetooth", false) { panel(Settings.ACTION_BLUETOOTH_SETTINGS) },
        QTile(VIcon.Flashlight, "Flashlight", torch) { torch = Phone.toggleTorch(ctx) },
        QTile(VIcon.Quiet, "Quiet", dnd) {
            if (Shade.dndAllowed(ctx)) { dnd = !dnd; Shade.setDnd(ctx, dnd) } else panel(Settings.ACTION_NOTIFICATION_POLICY_ACCESS_SETTINGS)
        },
        QTile(VIcon.Display, "Auto-rotate", rotate) {
            if (Shade.canWrite(ctx)) { rotate = !rotate; Shade.setAutoRotate(ctx, rotate) } else { onClose(); Shade.askWrite(ctx) }
        },
        QTile(VIcon.Camera, "Screenshot", false) { if (Build.VERSION.SDK_INT >= 28) svc.action(AccessibilityService.GLOBAL_ACTION_TAKE_SCREENSHOT) },
        QTile(VIcon.Vault, "Lock", false) { if (Build.VERSION.SDK_INT >= 28) svc.action(AccessibilityService.GLOBAL_ACTION_LOCK_SCREEN) },
        QTile(VIcon.Location, "Location", false) { panel(Settings.ACTION_LOCATION_SOURCE_SETTINGS) },
        QTile(VIcon.Battery, "Battery", false) { panel(Intent.ACTION_POWER_USAGE_SUMMARY) },
        QTile(VIcon.Spaces, "Recent apps", false) { svc.action(AccessibilityService.GLOBAL_ACTION_RECENTS) },
        QTile(VIcon.Settings, "Settings", false) { svc.launch(Intent(ctx, tech.velthon.home.tools.SettingsActivity::class.java)) },
    )

    Column(Modifier.fillMaxSize().background(V.Bg.copy(alpha = .97f)).systemBarsPadding()) {
        // header: swipe up here to close
        Column(
            Modifier.fillMaxWidth().pointerInput(Unit) {
                detectVerticalDragGestures(onDragEnd = { if (pull < -60f) onClose(); pull = 0f }, onDragCancel = { pull = 0f }) { c, dy -> c.consume(); pull += dy }
            }.padding(horizontal = 22.dp, vertical = 14.dp),
        ) {
            Row(verticalAlignment = Alignment.Bottom) {
                Text(now.time, color = V.Cream, fontFamily = V.Sans, fontSize = 44.sp, modifier = Modifier.weight(1f))
                Text("${battery.percent}%" + if (battery.charging) " · charging" else "", color = V.Muted, fontFamily = V.Sans, fontSize = 13.sp)
            }
            Text(now.dateLong, color = V.Gold, fontFamily = V.Sans, fontSize = 12.sp, letterSpacing = 1.sp)
        }

        // quick toggles
        Column(Modifier.padding(horizontal = 14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            tiles.chunked(4).forEach { row ->
                Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    row.forEach { t ->
                        Column(Modifier.weight(1f).clickable { t.act() }, horizontalAlignment = Alignment.CenterHorizontally) {
                            Box(
                                Modifier.size(58.dp).clip(RoundedCornerShape(20.dp)).background(if (t.on) V.Gold else V.Surface)
                                    .border(1.dp, if (t.on) V.Gold else V.GoldEdge, RoundedCornerShape(20.dp)),
                                contentAlignment = Alignment.Center,
                            ) { VelthonIcon(t.icon, 24.dp, line = if (t.on) V.Ink else V.Cream, accent = if (t.on) V.Ink else V.Gold) }
                            Text(t.name, color = V.Muted, fontFamily = V.Sans, fontSize = 11.sp, maxLines = 1, textAlign = TextAlign.Center, modifier = Modifier.padding(top = 6.dp))
                        }
                    }
                }
            }
        }

        // brightness
        Row(Modifier.padding(horizontal = 18.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            VelthonIcon(VIcon.Display, 20.dp)
            Slider(
                value = bright,
                onValueChange = { bright = it; if (Shade.canWrite(ctx)) Shade.setBrightness(ctx, it) },
                onValueChangeFinished = { if (!Shade.canWrite(ctx)) { onClose(); Shade.askWrite(ctx) } },
                colors = SliderDefaults.colors(thumbColor = V.Gold, activeTrackColor = V.Gold, inactiveTrackColor = V.Surface2),
                modifier = Modifier.weight(1f).padding(start = 10.dp),
            )
        }

        // notifications
        Row(Modifier.padding(horizontal = 22.dp, vertical = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("NOTIFICATIONS", color = V.Dim, fontFamily = V.Sans, fontSize = 11.sp, letterSpacing = 1.4.sp, modifier = Modifier.weight(1f))
            if (Notifs.list.any { it.clearable }) Text("Clear all", color = V.Gold, fontFamily = V.Sans, fontSize = 13.sp, modifier = Modifier.clickable { Notifs.clearAll() }.padding(6.dp))
        }
        if (!Notifs.allowed(ctx)) {
            Text(
                "Tap to show your notifications here (turn on “VELTHON notifications”)",
                color = V.Cream, fontFamily = V.Sans, fontSize = 14.sp,
                modifier = Modifier.padding(horizontal = 16.dp).fillMaxWidth().background(V.Card, RoundedCornerShape(18.dp))
                    .border(1.dp, V.GoldEdge, RoundedCornerShape(18.dp)).clickable { onClose(); Notifs.askAccess(ctx) }.padding(14.dp),
            )
        } else if (Notifs.list.isEmpty()) {
            Text("You're all caught up", color = V.Dim, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.padding(horizontal = 22.dp, vertical = 10.dp))
        }
        LazyColumn(Modifier.weight(1f), contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(Notifs.list, key = { it.key }) { n -> NoteCard(n, fmt) { onClose(); Notifs.open(ctx, n) } }
        }
        Box(
            Modifier.align(Alignment.CenterHorizontally).pointerInput(Unit) {
                detectVerticalDragGestures(onDragEnd = { if (pull < -40f) onClose(); pull = 0f }) { c, dy -> c.consume(); pull += dy }
            }.clickable(onClick = onClose).padding(16.dp).size(60.dp, 5.dp).clip(RoundedCornerShape(3.dp)).background(V.Dim),
        )
    }
}

/** VELTHON volume slider on the right edge. */
@Composable
fun VolumePanel(svc: ShadeService) {
    val level by svc.volumeLevel
    val label by svc.volumeLabel
    var h by remember { mutableFloatStateOf(1f) }
    Column(
        Modifier.padding(end = 14.dp).width(58.dp).clip(RoundedCornerShape(29.dp)).background(V.Panel).border(1.dp, V.GoldEdge, RoundedCornerShape(29.dp))
            .padding(vertical = 14.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Box(
            Modifier.width(30.dp).height(200.dp).clip(RoundedCornerShape(15.dp)).background(V.Surface2)
                .onSizeChangedPx { h = it }
                .pointerInput(Unit) {
                    detectVerticalDragGestures { c, _ -> c.consume(); svc.setVolume((1f - c.position.y / h).coerceIn(0f, 1f)) }
                },
            contentAlignment = Alignment.BottomCenter,
        ) { Box(Modifier.fillMaxWidth().fillMaxHeight(level.coerceIn(0.02f, 1f)).background(V.Gold)) }
        Spacer(Modifier.height(10.dp))
        VelthonIcon(VIcon.Speaker, 20.dp)
        Text(label, color = V.Muted, fontFamily = V.Sans, fontSize = 10.sp, modifier = Modifier.padding(top = 4.dp))
    }
}

private fun Modifier.onSizeChangedPx(f: (Float) -> Unit) = this.then(
    Modifier.onGloballyPositioned { f(it.size.height.toFloat().coerceAtLeast(1f)) },
)
