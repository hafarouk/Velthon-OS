package tech.velthon.home.phone

import android.os.Bundle
import android.os.SystemClock
import android.telecom.Call
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay
import tech.velthon.home.common.People
import tech.velthon.home.common.Initial
import tech.velthon.home.ui.V
import tech.velthon.home.ui.VIcon
import tech.velthon.home.ui.VelthonIcon

class InCallActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        if (android.os.Build.VERSION.SDK_INT >= 27) {
            setShowWhenLocked(true)
            setTurnScreenOn(true)
        }
        setContent {
            val v by Calls.version
            val call = remember(v) { Calls.current }
            LaunchedEffect(call) { if (call == null) { delay(900); finish() } }
            if (call != null) CallScreen(call, v)
            else Box(Modifier.fillMaxSize().background(Color.Black), contentAlignment = Alignment.Center) {
                Text("Call ended", color = V.Muted, fontFamily = V.Sans, fontSize = 16.sp)
            }
        }
    }
}

private fun fmt(ms: Long): String { val s = ms / 1000; return "%02d:%02d".format(s / 60, s % 60) }

@Composable
private fun CallScreen(call: Call, v: Long) {
    val ctx = LocalContext.current
    val state = Calls.stateOf(call)
    val number = Calls.number(call)
    val name = remember(number) { People.nameFor(ctx, number) }
    var now by remember { mutableLongStateOf(SystemClock.elapsedRealtime()) }
    LaunchedEffect(Unit) { while (true) { delay(500); now = SystemClock.elapsedRealtime() } }
    val connectAt = call.details.connectTimeMillis
    val elapsed = if (state == Call.STATE_ACTIVE && connectAt > 0) run { now; System.currentTimeMillis() - connectAt } else -1L
    val rec by Calls.recording
    val muted by Calls.muted
    val speaker by Calls.speaker
    var keypad by remember { mutableStateOf(false) }
    val blink by rememberInfiniteTransition(label = "rec").animateFloat(1f, .3f, infiniteRepeatable(tween(700), RepeatMode.Reverse), label = "b")

    val status = when (state) {
        Call.STATE_RINGING -> "Incoming call"
        Call.STATE_DIALING, Call.STATE_CONNECTING -> "Calling…"
        Call.STATE_HOLDING -> "On hold"
        Call.STATE_ACTIVE -> if (elapsed >= 0) fmt(elapsed) else "Connected"
        Call.STATE_DISCONNECTING, Call.STATE_DISCONNECTED -> "Ending…"
        else -> ""
    }

    Box(
        Modifier.fillMaxSize()
            .background(Brush.radialGradient(listOf(Color(0xFF221B05), Color.Black), radius = 1500f, center = androidx.compose.ui.geometry.Offset(540f, 0f)))
            .systemBarsPadding(),
    ) {
        Column(Modifier.fillMaxWidth().padding(top = 40.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            if (rec != null) {
                Row(
                    Modifier.background(Color(0x1FF8C400), RoundedCornerShape(50)).border(1.dp, Color(0x73F8C400), RoundedCornerShape(50))
                        .padding(horizontal = 14.dp, vertical = 7.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Box(Modifier.size(8.dp).alpha(blink).background(V.Gold, CircleShape))
                    Text("  RECORDING · ${fmt(now - rec!!.startedAt)}", color = V.Gold, fontFamily = V.Sans, fontSize = 12.sp, letterSpacing = 1.5.sp)
                }
            } else Spacer(Modifier.height(32.dp))
            Spacer(Modifier.height(36.dp))
            Initial(People.initial(name ?: "#"), 96.dp, 36)
            Text(name ?: number, color = V.Cream, fontFamily = V.Sans, fontSize = 30.sp, modifier = Modifier.padding(top = 18.dp))
            Text(if (name != null) "$number · $status" else status, color = V.Muted, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.padding(top = 6.dp))
            if (rec != null && rec?.twoWay == false)
                Text("Recording on speaker", color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp, modifier = Modifier.padding(top = 6.dp))
        }

        if (state == Call.STATE_RINGING) {
            Row(
                Modifier.align(Alignment.BottomCenter).padding(bottom = 70.dp).fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceEvenly,
            ) {
                RoundAction("Decline", Color(0xFFE5484D)) { Calls.end(call) }
                RoundAction("Answer", V.Gold, dark = true) { Calls.answer(call) }
            }
        } else {
            Column(Modifier.align(Alignment.BottomCenter).padding(bottom = 40.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                if (keypad) DtmfPad(call) else Column(verticalArrangement = Arrangement.spacedBy(22.dp)) {
                    Row(horizontalArrangement = Arrangement.spacedBy(34.dp)) {
                        Control(VIcon.Mute, "Mute", muted) { Calls.toggleMute() }
                        Control(VIcon.Keypad, "Keypad", false) { keypad = true }
                        Control(VIcon.Speaker, "Speaker", speaker) { Calls.setSpeaker(!speaker) }
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(34.dp)) {
                        Control(VIcon.Record, "Record", rec != null) { if (rec != null) CallRecorder.stop() else CallRecorder.start(ctx, call) }
                        Control(VIcon.Hold, "Hold", state == Call.STATE_HOLDING) { Calls.toggleHold(call) }
                        Control(VIcon.Add, "Add call", false) {
                            ctx.startActivity(android.content.Intent(ctx, PhoneActivity::class.java).addFlags(android.content.Intent.FLAG_ACTIVITY_NEW_TASK))
                        }
                    }
                }
                if (keypad) Text("Hide keypad", color = V.Gold, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.clickable { keypad = false }.padding(12.dp))
                Text(
                    "The other person hears a short tone when recording starts",
                    color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp, textAlign = TextAlign.Center,
                    modifier = Modifier.padding(top = 26.dp, start = 30.dp, end = 30.dp),
                )
                Spacer(Modifier.height(18.dp))
                RoundAction("End", Color(0xFFE5484D)) { Calls.end(call) }
            }
        }
    }
}

@Composable
private fun Control(icon: VIcon, label: String, on: Boolean, onClick: () -> Unit) {
    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.clickable(onClick = onClick)) {
        Box(
            Modifier.size(64.dp).clip(CircleShape).background(if (on) V.Gold else Color(0xFF141413))
                .border(1.dp, if (on) V.Gold else V.CardEdge, CircleShape),
            contentAlignment = Alignment.Center,
        ) { VelthonIcon(icon, 24.dp, line = if (on) V.Ink else V.Cream, accent = if (on) V.Ink else V.Gold) }
        Text(label, color = if (on) V.Gold else V.Muted, fontFamily = V.Sans, fontSize = 12.sp, modifier = Modifier.padding(top = 8.dp))
    }
}

@Composable
fun RoundAction(label: String, color: Color, dark: Boolean = false, size: Dp = 76.dp, onClick: () -> Unit) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Box(Modifier.size(size).clip(CircleShape).background(color).clickable(onClick = onClick), contentAlignment = Alignment.Center) {
            VelthonIcon(VIcon.Phone, 30.dp, line = if (dark) V.Ink else Color.White, accent = if (dark) V.Ink else Color.White)
        }
        Text(label, color = V.Muted, fontFamily = V.Sans, fontSize = 12.sp, modifier = Modifier.padding(top = 8.dp))
    }
}

@Composable
private fun DtmfPad(call: Call) {
    val keys = listOf("1", "2", "3", "4", "5", "6", "7", "8", "9", "*", "0", "#")
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        keys.chunked(3).forEach { row ->
            Row(horizontalArrangement = Arrangement.spacedBy(26.dp)) {
                row.forEach { k ->
                    Box(
                        Modifier.size(66.dp).clip(CircleShape).background(Color(0xFF121211))
                            .clickable { call.playDtmfTone(k[0]); call.stopDtmfTone() },
                        contentAlignment = Alignment.Center,
                    ) { Text(k, color = V.Cream, fontFamily = V.Sans, fontSize = 26.sp) }
                }
            }
        }
    }
}
