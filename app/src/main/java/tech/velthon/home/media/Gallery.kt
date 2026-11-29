package tech.velthon.home.media

import android.Manifest
import android.app.Activity
import android.content.ContentUris
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.MediaStore
import android.widget.VideoView
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.IntentSenderRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import tech.velthon.home.common.NeedPerms
import tech.velthon.home.common.Tabs
import tech.velthon.home.common.rememberThumb
import tech.velthon.home.phone.Empty
import tech.velthon.home.ui.V
import tech.velthon.home.ui.VIcon
import tech.velthon.home.ui.VelthonIcon
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

data class Media(val uri: Uri, val video: Boolean, val date: Long, val album: String, val name: String, val duration: Long, val w: Int, val h: Int, val size: Long)

object MediaStoreRepo {
    fun mediaPerms(): Array<String> =
        if (Build.VERSION.SDK_INT >= 33) arrayOf(Manifest.permission.READ_MEDIA_IMAGES, Manifest.permission.READ_MEDIA_VIDEO)
        else arrayOf(Manifest.permission.READ_EXTERNAL_STORAGE)

    suspend fun load(ctx: Context): List<Media> = withContext(Dispatchers.IO) {
        val out = ArrayList<Media>()
        fun q(base: Uri, video: Boolean) {
            val cols = mutableListOf(MediaStore.MediaColumns._ID, MediaStore.MediaColumns.DATE_ADDED, MediaStore.MediaColumns.DISPLAY_NAME, MediaStore.MediaColumns.WIDTH, MediaStore.MediaColumns.HEIGHT, MediaStore.MediaColumns.SIZE, "bucket_display_name")
            if (video) cols += MediaStore.Video.VideoColumns.DURATION
            runCatching {
                ctx.contentResolver.query(base, cols.toTypedArray(), null, null, "${MediaStore.MediaColumns.DATE_ADDED} DESC")?.use { c ->
                    while (c.moveToNext()) {
                        val id = c.getLong(0)
                        out += Media(
                            ContentUris.withAppendedId(base, id), video, c.getLong(1) * 1000, c.getString(6) ?: "Other", c.getString(2) ?: "",
                            if (video) c.getLong(7) else 0, c.getInt(3), c.getInt(4), c.getLong(5),
                        )
                    }
                }
            }
        }
        q(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, false)
        q(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, true)
        out.sortedByDescending { it.date }
    }
}

class GalleryActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge(); super.onCreate(savedInstanceState)
        val view = intent?.data?.takeIf { intent.action == Intent.ACTION_VIEW }
        setContent { Gallery(view, intent?.type?.startsWith("video") == true) }
    }
}

@Composable
fun Gallery(opened: Uri?, openedVideo: Boolean) {
    val ctx = LocalContext.current
    if (opened != null) {
        // opened from another app: show just that item
        Viewer(listOf(Media(opened, openedVideo, 0, "", "", 0, 0, 0, 0)), 0, onClose = { (ctx as Activity).finish() }, onChanged = {})
        return
    }
    NeedPerms(MediaStoreRepo.mediaPerms(), VIcon.Gallery, "Allow VELTHON Gallery to see your photos and videos.") {
        var ver by remember { mutableIntStateOf(0) }
        val all by produceState(emptyList<Media>(), ver) { value = MediaStoreRepo.load(ctx) }
        var tab by remember { mutableIntStateOf(0) }
        var album by remember { mutableStateOf<String?>(null) }
        var viewing by remember { mutableStateOf<Pair<List<Media>, Int>?>(null) }
        val v = viewing
        if (v != null) { Viewer(v.first, v.second, onClose = { viewing = null }, onChanged = { ver++; viewing = null }); return@NeedPerms }

        Column(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding()) {
            Row(Modifier.padding(start = 22.dp, top = 22.dp, bottom = 10.dp, end = 16.dp), verticalAlignment = Alignment.CenterVertically) {
                if (album != null) Box(Modifier.size(40.dp).clip(CircleShape).clickable { album = null }, contentAlignment = Alignment.Center) { VelthonIcon(VIcon.Back) }
                Text(album ?: "Gallery", color = V.Cream, fontFamily = V.Sans, fontSize = 30.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                Text("${all.size}", color = V.Dim, fontFamily = V.Sans, fontSize = 13.sp)
            }
            if (album == null) Tabs(listOf("Photos", "Albums", "Videos"), tab) { tab = it }
            Spacer(Modifier.height(8.dp))
            val list = when {
                album != null -> all.filter { it.album == album }
                tab == 2 -> all.filter { it.video }
                else -> all
            }
            if (album == null && tab == 1) Albums(all) { album = it }
            else if (list.isEmpty()) Empty("Nothing here yet.\nPhotos you take appear here.")
            else Grid(list) { viewing = list to it }
        }
        BackHandler(album != null) { album = null }
    }
}

@Composable
private fun Grid(list: List<Media>, onOpen: (Int) -> Unit) {
    val fmt = remember { SimpleDateFormat("EEEE, d MMMM yyyy", Locale.getDefault()) }
    // group by day, like a timeline
    val groups = remember(list) { list.withIndex().groupBy { fmt.format(Date(it.value.date)) } }
    LazyVerticalGrid(GridCells.Fixed(4), Modifier.fillMaxSize(), contentPadding = PaddingValues(2.dp)) {
        groups.forEach { (day, items) ->
            item(span = { GridItemSpan(maxLineSpan) }, key = "h$day") {
                Text(day, color = V.Muted, fontFamily = V.Sans, fontSize = 13.sp, modifier = Modifier.padding(start = 14.dp, top = 16.dp, bottom = 8.dp))
            }
            items(items, key = { it.value.uri.toString() }) { (i, m) -> Tile(m, Modifier.aspectRatio(1f).padding(1.5.dp)) { onOpen(i) } }
        }
    }
}

@Composable
private fun Tile(m: Media, modifier: Modifier, onClick: () -> Unit) {
    val img = rememberThumb(m.uri)
    Box(modifier.clip(RoundedCornerShape(6.dp)).background(V.Card).clickable(onClick = onClick)) {
        if (img != null) Image(img, null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
        if (m.video) Text(dur(m.duration), color = Color.White, fontFamily = V.Sans, fontSize = 11.sp, modifier = Modifier.align(Alignment.BottomEnd).padding(5.dp).background(Color.Black.copy(alpha = .5f), RoundedCornerShape(6.dp)).padding(horizontal = 5.dp, vertical = 2.dp))
    }
}

@Composable
private fun Albums(all: List<Media>, onOpen: (String) -> Unit) {
    val albums = remember(all) { all.groupBy { it.album }.toList().sortedByDescending { it.second.size } }
    LazyVerticalGrid(GridCells.Fixed(2), Modifier.fillMaxSize(), contentPadding = PaddingValues(14.dp), horizontalArrangement = Arrangement.spacedBy(12.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        items(albums, key = { it.first }) { (name, items) ->
            Column(Modifier.clickable { onOpen(name) }) {
                Tile(items.first(), Modifier.fillMaxWidth().aspectRatio(1f)) { onOpen(name) }
                Text(name, color = V.Cream, fontFamily = V.Sans, fontSize = 15.sp, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(top = 8.dp))
                Text("${items.size}", color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp)
            }
        }
    }
}

@Composable
private fun Viewer(list: List<Media>, start: Int, onClose: () -> Unit, onChanged: () -> Unit) {
    val ctx = LocalContext.current
    val pager = rememberPagerState(initialPage = start) { list.size }
    var chrome by remember { mutableStateOf(true) }
    var info by remember { mutableStateOf(false) }
    val delete = rememberLauncherForActivityResult(ActivityResultContracts.StartIntentSenderForResult()) { if (it.resultCode == Activity.RESULT_OK) onChanged() }
    BackHandler { onClose() }
    Box(Modifier.fillMaxSize().background(Color.Black)) {
        HorizontalPager(pager, Modifier.fillMaxSize(), key = { list[it].uri.toString() }) { p ->
            val m = list[p]
            if (m.video) VideoPage(m.uri, p == pager.currentPage) { chrome = !chrome } else ZoomImage(m.uri) { chrome = !chrome }
        }
        val cur = list[pager.currentPage]
        AnimatedVisibility(chrome, enter = fadeIn(), exit = fadeOut(), modifier = Modifier.align(Alignment.TopCenter)) {
            Row(
                Modifier.fillMaxWidth().background(Brush.verticalGradient(listOf(Color.Black.copy(alpha = .7f), Color.Transparent))).statusBarsPadding().padding(10.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Box(Modifier.size(44.dp).clip(CircleShape).clickable { onClose() }, contentAlignment = Alignment.Center) { VelthonIcon(VIcon.Back, line = Color.White) }
                Column(Modifier.weight(1f)) {
                    if (cur.date > 0) Text(SimpleDateFormat("d MMM yyyy · h:mm a", Locale.getDefault()).format(Date(cur.date)), color = Color.White, fontFamily = V.Sans, fontSize = 14.sp)
                    if (list.size > 1) Text("${pager.currentPage + 1} of ${list.size}", color = Color.White.copy(alpha = .6f), fontFamily = V.Sans, fontSize = 12.sp)
                }
            }
        }
        AnimatedVisibility(chrome, enter = fadeIn(), exit = fadeOut(), modifier = Modifier.align(Alignment.BottomCenter)) {
            Column(Modifier.fillMaxWidth().background(Brush.verticalGradient(listOf(Color.Transparent, Color.Black.copy(alpha = .8f)))).navigationBarsPadding().padding(14.dp)) {
                if (info && cur.name.isNotBlank()) Text(
                    "${cur.name}\n${cur.w} × ${cur.h} · ${"%.1f".format(cur.size / 1_048_576.0)} MB · ${cur.album}",
                    color = Color.White.copy(alpha = .85f), fontFamily = V.Sans, fontSize = 13.sp, modifier = Modifier.padding(bottom = 12.dp),
                )
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
                    Action(VIcon.Send, "Share") {
                        ctx.startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType(if (cur.video) "video/*" else "image/*").putExtra(Intent.EXTRA_STREAM, cur.uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), "Share"))
                    }
                    Action(VIcon.Edit, "Edit") {
                        runCatching { ctx.startActivity(Intent(Intent.ACTION_EDIT).setDataAndType(cur.uri, if (cur.video) "video/*" else "image/*").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION)) }
                    }
                    if (!cur.video) Action(VIcon.Display, "Wallpaper") {
                        runCatching { ctx.startActivity(Intent(Intent.ACTION_ATTACH_DATA).setDataAndType(cur.uri, "image/*").putExtra("mimeType", "image/*").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)) }
                    }
                    Action(VIcon.Search, "Info") { info = !info }
                    if (cur.date > 0) Action(VIcon.Delete, "Delete") {
                        if (Build.VERSION.SDK_INT >= 30) delete.launch(IntentSenderRequest.Builder(MediaStore.createDeleteRequest(ctx.contentResolver, listOf(cur.uri)).intentSender).build())
                        else if (runCatching { ctx.contentResolver.delete(cur.uri, null, null) }.getOrDefault(0) > 0) onChanged()
                    }
                }
            }
        }
    }
}

@Composable
private fun Action(icon: VIcon, label: String, onClick: () -> Unit) {
    Column(Modifier.clip(RoundedCornerShape(14.dp)).clickable(onClick = onClick).padding(horizontal = 10.dp, vertical = 6.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        VelthonIcon(icon, 24.dp, line = Color.White, accent = V.Gold)
        Text(label, color = Color.White, fontFamily = V.Sans, fontSize = 11.sp, modifier = Modifier.padding(top = 4.dp))
    }
}

/** Pinch to zoom, drag to pan, double-tap to zoom in or out. */
@Composable
private fun ZoomImage(uri: Uri, onTap: () -> Unit) {
    val img = rememberThumb(uri, 2048)
    var scale by remember { mutableFloatStateOf(1f) }
    var off by remember { mutableStateOf(androidx.compose.ui.geometry.Offset.Zero) }
    Box(
        Modifier.fillMaxSize()
            .pointerInput(Unit) { detectTapGestures(onTap = { onTap() }, onDoubleTap = { if (scale > 1f) { scale = 1f; off = androidx.compose.ui.geometry.Offset.Zero } else scale = 2.5f }) }
            .pointerInput(Unit) {
                detectTransformGestures(panZoomLock = false) { _, pan, zoom, _ ->
                    scale = (scale * zoom).coerceIn(1f, 6f)
                    off = if (scale > 1f) off + pan else androidx.compose.ui.geometry.Offset.Zero
                }
            },
        contentAlignment = Alignment.Center,
    ) {
        if (img != null) Image(img, null, contentScale = ContentScale.Fit, modifier = Modifier.fillMaxSize().graphicsLayer { scaleX = scale; scaleY = scale; translationX = off.x; translationY = off.y })
    }
}

@Composable
private fun VideoPage(uri: Uri, active: Boolean, onTap: () -> Unit) {
    var view by remember { mutableStateOf<VideoView?>(null) }
    LaunchedEffect(active) { view?.let { if (active) it.start() else it.pause() } }
    Box(Modifier.fillMaxSize().pointerInput(Unit) { detectTapGestures(onTap = { onTap(); view?.let { if (it.isPlaying) it.pause() else it.start() } }) }, contentAlignment = Alignment.Center) {
        AndroidView({ c -> VideoView(c).apply { setVideoURI(uri); setOnPreparedListener { mp -> mp.isLooping = true; if (active) start() }; view = this } }, Modifier.fillMaxWidth())
    }
    DisposableEffect(Unit) { onDispose { view?.stopPlayback() } }
}

private fun dur(ms: Long): String { val s = ms / 1000; return "%d:%02d".format(s / 60, s % 60) }
