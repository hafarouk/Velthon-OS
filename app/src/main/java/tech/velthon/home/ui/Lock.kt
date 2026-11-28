package tech.velthon.home.ui

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.tween
import androidx.compose.animation.core.RepeatMode
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.gestures.detectVerticalDragGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import tech.velthon.home.Phone

@Composable
fun LockScreen(space: Space, onOpen: () -> Unit) {
    val now = rememberNow()
    var drag by remember { mutableFloatStateOf(0f) }
    val lift by animateFloatAsState(drag, label = "lift")
    val pulse by rememberInfiniteTransition(label = "hint")
        .animateFloat(1f, .35f, infiniteRepeatable(tween(1200), RepeatMode.Reverse), label = "p")
    val ctx = androidx.compose.ui.platform.LocalContext.current
    val battery = remember(now.minute) { Phone.battery(ctx) }
    val alarm = remember(now.minute) { Phone.nextAlarm(ctx) }

    Box(
        Modifier
            .fillMaxSize()
            .background(Brush.radialGradient(listOf(V.Gold.copy(alpha = .16f), V.Bg), radius = 1400f, center = androidx.compose.ui.geometry.Offset(540f, 2600f)))
            .pointerInput(Unit) {
                detectVerticalDragGestures(
                    onDragEnd = { if (drag < -220f) onOpen() else drag = 0f },
                    onDragCancel = { drag = 0f },
                ) { _, dy -> drag = (drag + dy).coerceAtMost(0f) }
            }
            .graphicsLayer { translationY = lift * .5f; alpha = 1f + (lift / 900f).coerceAtLeast(-.6f) }
            .systemBarsPadding(),
    ) {
        Column(Modifier.fillMaxWidth().padding(top = 70.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Text(now.dateLong.uppercase(), color = V.Gold, fontFamily = V.Sans, fontSize = 13.sp, letterSpacing = 3.sp)
            Text(now.time, color = V.Cream, fontFamily = V.Sans, fontSize = 108.sp, letterSpacing = (-4).sp, modifier = Modifier.padding(top = 4.dp))
            Row(
                Modifier.padding(top = 16.dp).border(1.dp, V.Gold.copy(alpha = .35f), RoundedCornerShape(50)).padding(horizontal = 14.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                VelthonIcon(VIcon.Spaces, 14.dp)
                Text("  ${space.title} Space", color = V.Cream, fontFamily = V.Sans, fontSize = 13.sp)
            }
        }
        Column(
            Modifier.align(Alignment.TopCenter).padding(top = 300.dp).padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                InfoCard("BATTERY", "${battery.percent}%" + if (battery.charging) " · charging" else "", Modifier.weight(1f))
                InfoCard("NEXT ALARM", alarm ?: "None set", Modifier.weight(1f))
            }
            val notes = tech.velthon.home.Notifs.list
            val fmt = remember { java.text.SimpleDateFormat("h:mm", java.util.Locale.getDefault()) }
            notes.take(4).forEach { n -> NoteCard(n, fmt, compact = true) { onOpen() } }
            if (notes.size > 4) Text("+${notes.size - 4} more", color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp, modifier = Modifier.padding(start = 8.dp))
        }
        Column(
            Modifier.align(Alignment.BottomCenter).padding(bottom = 40.dp).alpha(pulse),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Box(Modifier.size(48.dp, 2.dp).background(V.Gold, RoundedCornerShape(2.dp)))
            Text("Swipe up to unlock", color = V.Muted, fontFamily = V.Sans, fontSize = 12.sp, textAlign = TextAlign.Center, modifier = Modifier.padding(top = 8.dp))
        }
    }
}

@Composable
fun InfoCard(label: String, value: String, modifier: Modifier = Modifier) {
    Column(
        modifier.background(V.Card, RoundedCornerShape(18.dp)).padding(horizontal = 14.dp, vertical = 12.dp),
    ) {
        Text(label, color = V.Muted, fontFamily = V.Sans, fontSize = 11.sp, letterSpacing = 1.sp)
        Text(value, color = V.Cream, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 17.sp, modifier = Modifier.padding(top = 4.dp))
    }
}
