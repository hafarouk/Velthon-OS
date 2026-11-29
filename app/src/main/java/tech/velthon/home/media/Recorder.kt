package tech.velthon.home.media

import android.Manifest
import android.app.*
import android.content.ContentUris
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.media.MediaPlayer
import android.media.MediaRecorder
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.IBinder
import android.os.ParcelFileDescriptor
import android.provider.MediaStore
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import tech.velthon.home.R
import tech.velthon.home.common.NeedPerms
import tech.velthon.home.ui.V
import tech.velthon.home.ui.VIcon
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

data class Memo(val uri: Uri, val name: String, val date: Long, val duration: Long)

/** Recording runs in a service so it keeps going with the screen off or in another app. */
object Rec {
    val on = mutableStateOf(false)
    val paused = mutableStateOf(false)
    val startedAt = mutableLongStateOf(0L)
    val level = mutableStateListOf<Float>()
    var recorder: MediaRecorder? = null
    var pfd: ParcelFileDescriptor? = null
    var uri: Uri? = null
    var pausedTotal = 0L
    var pausedAt = 0L

    fun elapsed(): Long = if (!on.value) 0 else (if (paused.value) pausedAt else System.currentTimeMillis()) - startedAt.longValue - pausedTotal

    suspend fun list(ctx: Context): List<Memo> = withContext(Dispatchers.IO) {
        val out = ArrayList<Memo>()
        runCatching {
            ctx.contentResolver.query(MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, arrayOf(MediaStore.Audio.Media._ID, MediaStore.Audio.Media.DISPLAY_NAME, MediaStore.Audio.Media.DATE_ADDED, MediaStore.Audio.Media.DURATION),
                "${MediaStore.Audio.Media.DISPLAY_NAME} LIKE 'VELTHON_Rec_%'", null, "${MediaStore.Audio.Media.DATE_ADDED} DESC")?.use { c ->
                while (c.moveToNext()) out += Memo(ContentUris.withAppendedId(MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, c.getLong(0)), c.getString(1).removePrefix("VELTHON_Rec_").removeSuffix(".m4a"), c.getLong(2) * 1000, c.getLong(3))
            }
        }
        out
    }
}

class RecorderService : Service() {
    override fun onBind(i: Intent?): IBinder? = null

    override fun onStartCommand(i: Intent?, flags: Int, id: Int): Int {
        when (i?.action) {
            "start" -> start()
            "pause" -> if (Build.VERSION.SDK_INT >= 24) { runCatching { Rec.recorder?.pause() }; Rec.paused.value = true; Rec.pausedAt = System.currentTimeMillis() }
            "resume" -> if (Build.VERSION.SDK_INT >= 24) { runCatching { Rec.recorder?.resume() }; Rec.pausedTotal += System.currentTimeMillis() - Rec.pausedAt; Rec.paused.value = false }
            "stop" -> { stop(); stopSelf() }
        }
        return START_NOT_STICKY
    }

    private fun start() {
        val nm = getSystemService(NotificationManager::class.java)
        if (nm.getNotificationChannel("velthon_rec") == null) nm.createNotificationChannel(NotificationChannel("velthon_rec", "Voice recorder", NotificationManager.IMPORTANCE_LOW))
        val open = PendingIntent.getActivity(this, 0, Intent(this, RecorderActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val stopPi = PendingIntent.getService(this, 1, Intent(this, RecorderService::class.java).setAction("stop"), PendingIntent.FLAG_IMMUTABLE)
        val n = Notification.Builder(this, "velthon_rec").setSmallIcon(R.mipmap.ic_launcher).setContentTitle("VELTHON is recording").setUsesChronometer(true).setWhen(System.currentTimeMillis())
            .setContentIntent(open).addAction(Notification.Action.Builder(null, "Stop", stopPi).build()).setOngoing(true).build()
        if (Build.VERSION.SDK_INT >= 30) startForeground(78, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE) else startForeground(78, n)

        val name = "VELTHON_Rec_" + SimpleDateFormat("yyyy-MM-dd HH.mm.ss", Locale.US).format(Date()) + ".m4a"
        val v = ContentValues().apply {
            put(MediaStore.Audio.Media.DISPLAY_NAME, name); put(MediaStore.Audio.Media.MIME_TYPE, "audio/mp4")
            if (Build.VERSION.SDK_INT >= 29) { put(MediaStore.Audio.Media.RELATIVE_PATH, "Music/VELTHON Recordings"); put(MediaStore.Audio.Media.IS_PENDING, 1) }
            put(MediaStore.Audio.Media.IS_MUSIC, 0)
        }
        val u = contentResolver.insert(MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, v) ?: return
        val fd = contentResolver.openFileDescriptor(u, "w") ?: return
        val r = (if (Build.VERSION.SDK_INT >= 31) MediaRecorder(this) else @Suppress("DEPRECATION") MediaRecorder()).apply {
            setAudioSource(MediaRecorder.AudioSource.MIC); setOutputFormat(MediaRecorder.OutputFormat.MPEG_4); setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
            setAudioEncodingBitRate(128_000); setAudioSamplingRate(44_100); setOutputFile(fd.fileDescriptor); prepare(); start()
        }
        Rec.recorder = r; Rec.pfd = fd; Rec.uri = u; Rec.pausedTotal = 0; Rec.paused.value = false
        Rec.startedAt.longValue = System.currentTimeMillis(); Rec.level.clear(); Rec.on.value = true
    }

    private fun stop() {
        runCatching { Rec.recorder?.stop() }; runCatching { Rec.recorder?.release() }; runCatching { Rec.pfd?.close() }
        Rec.uri?.let { u -> if (Build.VERSION.SDK_INT >= 29) runCatching { contentResolver.update(u, ContentValues().apply { put(MediaStore.Audio.Media.IS_PENDING, 0) }, null, null) } }
        Rec.recorder = null; Rec.pfd = null; Rec.on.value = false; Rec.paused.value = false
        stopForeground(STOP_FOREGROUND_REMOVE)
    }
}

class RecorderActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge(); super.onCreate(savedInstanceState)
        setContent { NeedPerms(arrayOf(Manifest.permission.RECORD_AUDIO), VIcon.Record, "Allow VELTHON Recorder to use the microphone.") { RecorderScreen() } }
    }
}

@Composable
private fun RecorderScreen() {
    val ctx = LocalContext.current
    var ver by remember { mutableIntStateOf(0) }
    val memos by produceState(emptyList<Memo>(), ver, Rec.on.value) { delay(400); value = Rec.list(ctx) }
    var playing by remember { mutableStateOf<Uri?>(null) }
    val player = remember { mutableStateOf<MediaPlayer?>(null) }
    DisposableEffect(Unit) { onDispose { player.value?.release() } }
    val now by produceState(0L) { while (true) { value = Rec.elapsed(); runCatching { Rec.recorder?.maxAmplitude }?.getOrNull()?.let { if (Rec.on.value && !Rec.paused.value) { Rec.level += (it / 32767f).coerceIn(0.02f, 1f); if (Rec.level.size > 90) Rec.level.removeAt(0) } }; delay(80) } }
    fun svc(a: String) = ctx.startForegroundService(Intent(ctx, RecorderService::class.java).setAction(a))

    Column(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding()) {
        Text("Recorder", color = V.Cream, fontFamily = V.Sans, fontSize = 30.sp, modifier = Modifier.padding(start = 22.dp, top = 22.dp, bottom = 10.dp))
        Column(Modifier.fillMaxWidth().padding(16.dp).clip(RoundedCornerShape(26.dp)).background(V.Card).border(1.dp, if (Rec.on.value) V.Gold else V.CardEdge, RoundedCornerShape(26.dp)).padding(20.dp),
            horizontalAlignment = Alignment.CenterHorizontally) {
            Text("%02d:%02d.%d".format(now / 60000, now / 1000 % 60, now / 100 % 10), color = V.Cream, fontFamily = V.Sans, fontSize = 48.sp)
            val gold = V.Gold; val dim = V.CardEdge
            Canvas(Modifier.fillMaxWidth().height(80.dp).padding(vertical = 10.dp)) {
                val w = size.width / 90f
                for (i in 0 until 90) {
                    val v = Rec.level.getOrNull(i - (90 - Rec.level.size)) ?: 0.02f
                    val h = (v * size.height).coerceAtLeast(3f)
                    drawLine(if (v > 0.02f) gold else dim, Offset(i * w + w / 2, size.height / 2 - h / 2), Offset(i * w + w / 2, size.height / 2 + h / 2), strokeWidth = w * .6f, cap = StrokeCap.Round)
                }
            }
            Row(horizontalArrangement = Arrangement.spacedBy(24.dp), verticalAlignment = Alignment.CenterVertically) {
                if (Rec.on.value && Build.VERSION.SDK_INT >= 24) Box(Modifier.size(56.dp).clip(CircleShape).background(V.Surface2).clickable { svc(if (Rec.paused.value) "resume" else "pause") }, contentAlignment = Alignment.Center) {
                    Text(if (Rec.paused.value) "▶" else "❚❚", color = V.Cream, fontSize = 18.sp)
                }
                Box(Modifier.size(84.dp).clip(CircleShape).border(3.dp, V.Cream, CircleShape).padding(7.dp).clip(if (Rec.on.value) RoundedCornerShape(12.dp) else CircleShape).background(Color(0xFFE5484D))
                    .clickable { if (Rec.on.value) svc("stop") else { player.value?.release(); playing = null; svc("start") } })
            }
            Text(if (Rec.on.value) (if (Rec.paused.value) "Paused" else "Recording — keeps going with the screen off") else "Tap to record", color = V.Muted, fontFamily = V.Sans, fontSize = 13.sp, modifier = Modifier.padding(top = 12.dp))
        }
        Text("RECORDINGS", color = V.Gold, fontFamily = V.Sans, fontSize = 11.sp, letterSpacing = 1.5.sp, modifier = Modifier.padding(start = 22.dp, top = 6.dp, bottom = 6.dp))
        if (memos.isEmpty()) Text("Your recordings appear here.", color = V.Dim, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.padding(horizontal = 22.dp))
        LazyColumn(contentPadding = PaddingValues(horizontal = 16.dp, vertical = 4.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            items(memos, key = { it.uri.toString() }) { m ->
                val on = playing == m.uri
                Row(Modifier.fillMaxWidth().clip(RoundedCornerShape(18.dp)).background(V.Card).border(1.dp, if (on) V.Gold else V.CardEdge, RoundedCornerShape(18.dp))
                    .clickable {
                        player.value?.release(); player.value = null
                        if (on) playing = null else {
                            player.value = runCatching { MediaPlayer().apply { setDataSource(ctx, m.uri); setOnCompletionListener { playing = null }; prepare(); start() } }.getOrNull()
                            playing = m.uri
                        }
                    }.padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(40.dp).clip(CircleShape).background(if (on) V.Gold else V.Surface2), contentAlignment = Alignment.Center) { Text(if (on) "❚❚" else "▶", color = if (on) V.Ink else V.Cream, fontSize = 14.sp) }
                    Column(Modifier.padding(start = 12.dp).weight(1f)) {
                        Text(m.name, color = V.Cream, fontFamily = V.Sans, fontSize = 15.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        Text("%d:%02d".format(m.duration / 60000, m.duration / 1000 % 60), color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp)
                    }
                    Text("Share", color = V.Gold, fontFamily = V.Sans, fontSize = 13.sp, modifier = Modifier.clickable {
                        ctx.startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("audio/mp4").putExtra(Intent.EXTRA_STREAM, m.uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), "Share"))
                    }.padding(8.dp))
                }
            }
        }
    }
}
