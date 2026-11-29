package tech.velthon.home.media

import android.Manifest
import android.app.*
import android.content.ContentUris
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.media.AudioAttributes
import android.media.MediaMetadata
import android.media.MediaPlayer
import android.media.session.MediaSession
import android.media.session.PlaybackState
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.IBinder
import android.provider.MediaStore
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import tech.velthon.home.R
import tech.velthon.home.common.NeedPerms
import tech.velthon.home.common.Tabs
import tech.velthon.home.common.rememberThumb
import tech.velthon.home.phone.Empty
import tech.velthon.home.ui.V
import tech.velthon.home.ui.VIcon
import tech.velthon.home.ui.VelthonIcon

data class Song(val id: Long, val uri: Uri, val title: String, val artist: String, val album: String, val albumId: Long, val duration: Long) {
    val art: Uri get() = ContentUris.withAppendedId(Uri.parse("content://media/external/audio/albumart"), albumId)
}

object Library {
    suspend fun songs(ctx: Context): List<Song> = withContext(Dispatchers.IO) {
        val out = ArrayList<Song>()
        runCatching {
            ctx.contentResolver.query(MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, arrayOf(
                MediaStore.Audio.Media._ID, MediaStore.Audio.Media.TITLE, MediaStore.Audio.Media.ARTIST, MediaStore.Audio.Media.ALBUM, MediaStore.Audio.Media.ALBUM_ID, MediaStore.Audio.Media.DURATION,
            ), "${MediaStore.Audio.Media.IS_MUSIC} != 0 AND ${MediaStore.Audio.Media.DURATION} > 20000", null, "${MediaStore.Audio.Media.TITLE} COLLATE NOCASE ASC")?.use { c ->
                while (c.moveToNext()) {
                    val id = c.getLong(0)
                    out += Song(id, ContentUris.withAppendedId(MediaStore.Audio.Media.EXTERNAL_CONTENT_URI, id), c.getString(1) ?: "Unknown", c.getString(2)?.takeIf { it != "<unknown>" } ?: "Unknown artist", c.getString(3) ?: "", c.getLong(4), c.getLong(5))
                }
            }
        }
        out
    }
}

/** The player lives in the app process; the service keeps it alive with lock-screen controls. */
object Player {
    val queue = mutableStateListOf<Song>()
    val index = mutableIntStateOf(-1)
    val playing = mutableStateOf(false)
    val shuffle = mutableStateOf(false)
    val repeat = mutableStateOf(false)
    private var mp: MediaPlayer? = null
    val current: Song? get() = queue.getOrNull(index.intValue)

    fun play(ctx: Context, list: List<Song>, at: Int) {
        queue.clear(); queue.addAll(list); index.intValue = at; start(ctx)
    }

    fun start(ctx: Context) {
        val s = current ?: return
        runCatching { mp?.release() }
        mp = MediaPlayer().apply {
            setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build())
            setDataSource(ctx.applicationContext, s.uri)
            setOnCompletionListener { if (repeat.value) { seekTo(0); start() } else next(ctx) }
            prepare(); start()
        }
        playing.value = true
        ctx.startForegroundService(Intent(ctx, MusicService::class.java))
    }

    fun toggle(ctx: Context) {
        val m = mp ?: return start(ctx)
        if (m.isPlaying) { m.pause(); playing.value = false } else { m.start(); playing.value = true }
        MusicService.refresh(ctx)
    }

    fun next(ctx: Context) {
        if (queue.isEmpty()) return
        index.intValue = if (shuffle.value) queue.indices.random() else (index.intValue + 1) % queue.size
        start(ctx)
    }

    fun prev(ctx: Context) {
        if (position() > 3000) { seek(0); return }
        if (queue.isEmpty()) return
        index.intValue = (index.intValue - 1 + queue.size) % queue.size; start(ctx)
    }

    fun stop(ctx: Context) { runCatching { mp?.release() }; mp = null; playing.value = false; ctx.stopService(Intent(ctx, MusicService::class.java)) }
    fun position(): Int = runCatching { mp?.currentPosition ?: 0 }.getOrDefault(0)
    fun duration(): Int = runCatching { mp?.duration ?: 0 }.getOrDefault(0)
    fun seek(ms: Int) { runCatching { mp?.seekTo(ms) } }
}

class MusicService : Service() {
    private var session: MediaSession? = null

    override fun onBind(i: Intent?): IBinder? = null

    override fun onStartCommand(i: Intent?, flags: Int, id: Int): Int {
        when (i?.action) {
            "toggle" -> Player.toggle(this); "next" -> Player.next(this); "prev" -> Player.prev(this)
            "close" -> { Player.stop(this); stopSelf(); return START_NOT_STICKY }
        }
        post()
        return START_NOT_STICKY
    }

    private fun act(a: String) = PendingIntent.getService(this, a.hashCode(), Intent(this, MusicService::class.java).setAction(a), PendingIntent.FLAG_IMMUTABLE)

    private fun post() {
        val s = Player.current ?: run { stopSelf(); return }
        val nm = getSystemService(NotificationManager::class.java)
        if (nm.getNotificationChannel("velthon_music") == null) nm.createNotificationChannel(NotificationChannel("velthon_music", "Music", NotificationManager.IMPORTANCE_LOW))
        val ses = session ?: MediaSession(this, "VELTHON Music").also { session = it }
        ses.setCallback(object : MediaSession.Callback() {
            override fun onPlay() = Player.toggle(this@MusicService)
            override fun onPause() = Player.toggle(this@MusicService)
            override fun onSkipToNext() = Player.next(this@MusicService)
            override fun onSkipToPrevious() = Player.prev(this@MusicService)
            override fun onSeekTo(pos: Long) = Player.seek(pos.toInt())
        })
        ses.setMetadata(MediaMetadata.Builder().putString(MediaMetadata.METADATA_KEY_TITLE, s.title).putString(MediaMetadata.METADATA_KEY_ARTIST, s.artist).putLong(MediaMetadata.METADATA_KEY_DURATION, s.duration).build())
        ses.setPlaybackState(PlaybackState.Builder().setActions(PlaybackState.ACTION_PLAY_PAUSE or PlaybackState.ACTION_SKIP_TO_NEXT or PlaybackState.ACTION_SKIP_TO_PREVIOUS or PlaybackState.ACTION_SEEK_TO)
            .setState(if (Player.playing.value) PlaybackState.STATE_PLAYING else PlaybackState.STATE_PAUSED, Player.position().toLong(), 1f).build())
        ses.isActive = true
        val open = PendingIntent.getActivity(this, 0, Intent(this, MusicActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val n = Notification.Builder(this, "velthon_music").setSmallIcon(R.mipmap.ic_launcher).setContentTitle(s.title).setContentText(s.artist).setContentIntent(open)
            .addAction(Notification.Action.Builder(null, "Previous", act("prev")).build())
            .addAction(Notification.Action.Builder(null, if (Player.playing.value) "Pause" else "Play", act("toggle")).build())
            .addAction(Notification.Action.Builder(null, "Next", act("next")).build())
            .addAction(Notification.Action.Builder(null, "Close", act("close")).build())
            .setStyle(Notification.MediaStyle().setMediaSession(ses.sessionToken).setShowActionsInCompactView(0, 1, 2)).setOngoing(Player.playing.value).build()
        if (Build.VERSION.SDK_INT >= 29) startForeground(77, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK) else startForeground(77, n)
        if (!Player.playing.value) stopForeground(STOP_FOREGROUND_DETACH)
    }

    override fun onDestroy() { session?.release(); super.onDestroy() }

    companion object {
        fun refresh(ctx: Context) { if (Player.current != null) ctx.startForegroundService(Intent(ctx, MusicService::class.java)) }
    }
}

class MusicActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge(); super.onCreate(savedInstanceState)
        val perm = if (Build.VERSION.SDK_INT >= 33) Manifest.permission.READ_MEDIA_AUDIO else Manifest.permission.READ_EXTERNAL_STORAGE
        setContent { NeedPerms(arrayOf(perm), VIcon.Music, "Allow VELTHON Music to play the songs on your phone.") { MusicScreen() } }
    }
}

@Composable
private fun MusicScreen() {
    val ctx = LocalContext.current
    val songs by produceState(emptyList<Song>()) { value = Library.songs(ctx) }
    var tab by remember { mutableIntStateOf(0) }
    var full by remember { mutableStateOf(false) }
    var group by remember { mutableStateOf<Pair<String, List<Song>>?>(null) }
    if (full && Player.current != null) { NowPlaying { full = false }; return }
    BackHandler(group != null) { group = null }
    Column(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding()) {
        Text(group?.first ?: "Music", color = V.Cream, fontFamily = V.Sans, fontSize = 30.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(start = 22.dp, top = 22.dp, bottom = 10.dp))
        if (group == null) Tabs(listOf("Songs", "Albums", "Artists"), tab) { tab = it }
        Box(Modifier.weight(1f).padding(top = 8.dp)) {
            val g = group
            when {
                songs.isEmpty() -> Empty("No music found on this phone.\nSongs you download or copy appear here.")
                g != null -> SongList(g.second)
                tab == 0 -> SongList(songs)
                else -> {
                    val groups = remember(songs, tab) { (if (tab == 1) songs.groupBy { it.album } else songs.groupBy { it.artist }).toList().sortedBy { it.first.lowercase() } }
                    LazyColumn(contentPadding = PaddingValues(bottom = 90.dp)) {
                        itemsIndexed(groups) { _, (name, list) ->
                            Row(Modifier.fillMaxWidth().clickable { group = name to list }.padding(horizontal = 18.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                                Art(list.first(), 52.dp)
                                Column(Modifier.padding(start = 14.dp)) {
                                    Text(name.ifBlank { "Unknown" }, color = V.Cream, fontFamily = V.Sans, fontSize = 16.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                                    Text("${list.size} songs", color = V.Dim, fontFamily = V.Sans, fontSize = 13.sp)
                                }
                            }
                        }
                    }
                }
            }
        }
        MiniPlayer { full = true }
    }
}

@Composable
private fun SongList(list: List<Song>) {
    val ctx = LocalContext.current
    val cur = Player.current
    LazyColumn(contentPadding = PaddingValues(bottom = 20.dp)) {
        item {
            Row(Modifier.padding(horizontal = 18.dp, vertical = 6.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                tech.velthon.home.clock.Pill("▶  Play all", Modifier, V.Gold, V.Ink, small = true) { Player.shuffle.value = false; Player.play(ctx, list, 0) }
                tech.velthon.home.clock.Pill("⤮  Shuffle", Modifier, V.Card, V.Cream, small = true) { Player.shuffle.value = true; Player.play(ctx, list, list.indices.random()) }
            }
        }
        itemsIndexed(list, key = { _, s -> s.id }) { i, s ->
            Row(Modifier.fillMaxWidth().clickable { Player.play(ctx, list, i) }.padding(horizontal = 18.dp, vertical = 9.dp), verticalAlignment = Alignment.CenterVertically) {
                Art(s, 48.dp)
                Column(Modifier.padding(start = 14.dp).weight(1f)) {
                    Text(s.title, color = if (cur?.id == s.id) V.Gold else V.Cream, fontFamily = V.Sans, fontSize = 15.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    Text(s.artist, color = V.Dim, fontFamily = V.Sans, fontSize = 13.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                Text(t(s.duration.toInt()), color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp)
            }
        }
    }
}

@Composable
private fun Art(s: Song, size: androidx.compose.ui.unit.Dp) {
    val img = rememberThumb(s.art, 300)
    Box(Modifier.size(size).clip(RoundedCornerShape(size / 5)).background(V.Card).border(1.dp, V.CardEdge, RoundedCornerShape(size / 5)), contentAlignment = Alignment.Center) {
        if (img != null) Image(img, null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize()) else VelthonIcon(VIcon.Music, size / 2, line = V.Gold, accent = V.Gold)
    }
}

@Composable
private fun MiniPlayer(onOpen: () -> Unit) {
    val ctx = LocalContext.current
    val s = Player.current ?: return
    val pos by produceState(0) { while (true) { value = Player.position(); delay(500) } }
    Column(Modifier.fillMaxWidth().background(V.Surface2)) {
        Box(Modifier.fillMaxWidth(if (Player.duration() > 0) pos.toFloat() / Player.duration() else 0f).height(2.dp).background(V.Gold))
        Row(Modifier.fillMaxWidth().clickable(onClick = onOpen).padding(horizontal = 14.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
            Art(s, 44.dp)
            Column(Modifier.padding(start = 12.dp).weight(1f)) {
                Text(s.title, color = V.Cream, fontFamily = V.Sans, fontSize = 15.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text(s.artist, color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp, maxLines = 1)
            }
            Text(if (Player.playing.value) "❚❚" else "▶", color = V.Gold, fontSize = 20.sp, modifier = Modifier.clickable { Player.toggle(ctx) }.padding(12.dp))
            Text("⏭", color = V.Cream, fontSize = 20.sp, modifier = Modifier.clickable { Player.next(ctx) }.padding(12.dp))
        }
    }
}

@Composable
private fun NowPlaying(onClose: () -> Unit) {
    val ctx = LocalContext.current
    val s = Player.current ?: return
    BackHandler { onClose() }
    var pos by remember { mutableFloatStateOf(0f) }
    var dragging by remember { mutableStateOf(false) }
    LaunchedEffect(s.id) { while (true) { if (!dragging) pos = Player.position().toFloat(); delay(300) } }
    val dur = Player.duration().coerceAtLeast(1).toFloat()
    val img = rememberThumb(s.art, 900)
    Box(Modifier.fillMaxSize().background(V.Bg)) {
        if (img != null) Image(img, null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize(), alpha = .25f)
        Box(Modifier.fillMaxSize().background(Brush.verticalGradient(listOf(Color.Transparent, V.Bg))))
        Column(Modifier.fillMaxSize().systemBarsPadding().padding(24.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Row(Modifier.fillMaxWidth()) { Text("⌄", color = V.Cream, fontSize = 28.sp, modifier = Modifier.clickable(onClick = onClose).padding(8.dp)) }
            Spacer(Modifier.weight(.6f))
            Art(s, 280.dp)
            Spacer(Modifier.weight(.4f))
            Text(s.title, color = V.Cream, fontFamily = V.Sans, fontSize = 22.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(s.artist, color = V.Gold, fontFamily = V.Sans, fontSize = 15.sp, modifier = Modifier.padding(top = 4.dp))
            Slider(pos.coerceIn(0f, dur), { dragging = true; pos = it }, valueRange = 0f..dur, onValueChangeFinished = { Player.seek(pos.toInt()); dragging = false },
                colors = SliderDefaults.colors(thumbColor = V.Gold, activeTrackColor = V.Gold, inactiveTrackColor = V.CardEdge), modifier = Modifier.padding(top = 20.dp))
            Row(Modifier.fillMaxWidth()) {
                Text(t(pos.toInt()), color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp, modifier = Modifier.weight(1f))
                Text(t(dur.toInt()), color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp)
            }
            Row(Modifier.fillMaxWidth().padding(vertical = 18.dp), horizontalArrangement = Arrangement.SpaceEvenly, verticalAlignment = Alignment.CenterVertically) {
                Text("⤮", color = if (Player.shuffle.value) V.Gold else V.Dim, fontSize = 24.sp, modifier = Modifier.clickable { Player.shuffle.value = !Player.shuffle.value }.padding(10.dp))
                Text("⏮", color = V.Cream, fontSize = 30.sp, modifier = Modifier.clickable { Player.prev(ctx) }.padding(10.dp))
                Box(Modifier.size(78.dp).clip(CircleShape).background(V.Gold).clickable { Player.toggle(ctx) }, contentAlignment = Alignment.Center) {
                    Text(if (Player.playing.value) "❚❚" else "▶", color = V.Ink, fontSize = 28.sp)
                }
                Text("⏭", color = V.Cream, fontSize = 30.sp, modifier = Modifier.clickable { Player.next(ctx) }.padding(10.dp))
                Text("↻", color = if (Player.repeat.value) V.Gold else V.Dim, fontSize = 24.sp, modifier = Modifier.clickable { Player.repeat.value = !Player.repeat.value }.padding(10.dp))
            }
        }
    }
}

private fun t(ms: Int): String { val s = ms / 1000; return "%d:%02d".format(s / 60, s % 60) }
