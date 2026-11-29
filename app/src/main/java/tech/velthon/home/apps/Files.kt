package tech.velthon.home.apps

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.os.StatFs
import android.provider.Settings
import android.webkit.MimeTypeMap
import androidx.activity.ComponentActivity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.FileProvider
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import tech.velthon.home.common.rememberThumb
import tech.velthon.home.ui.V
import tech.velthon.home.ui.VIcon
import tech.velthon.home.ui.VelthonIcon
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

class FilesActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge(); super.onCreate(savedInstanceState)
        setContent { FilesScreen() }
    }
}

object FilesKit {
    val root: File = Environment.getExternalStorageDirectory()
    fun allAccess() = Build.VERSION.SDK_INT < 30 || Environment.isExternalStorageManager()
    fun askAll(ctx: Context) = runCatching {
        ctx.startActivity(Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION, Uri.parse("package:${ctx.packageName}")))
    }.onFailure { ctx.startActivity(Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION)) }

    fun mime(f: File) = MimeTypeMap.getSingleton().getMimeTypeFromExtension(f.extension.lowercase()) ?: "*/*"
    fun uri(ctx: Context, f: File): Uri = FileProvider.getUriForFile(ctx, "${ctx.packageName}.files", f)
    fun open(ctx: Context, f: File) = runCatching {
        ctx.startActivity(Intent(Intent.ACTION_VIEW).setDataAndType(uri(ctx, f), mime(f)).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION))
    }.onFailure { android.widget.Toast.makeText(ctx, "No app can open this file", android.widget.Toast.LENGTH_SHORT).show() }
    fun share(ctx: Context, f: File) = ctx.startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType(mime(f)).putExtra(Intent.EXTRA_STREAM, uri(ctx, f)).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), "Share"))

    fun size(b: Long): String = when {
        b >= 1L shl 30 -> "%.1f GB".format(b / (1L shl 30).toDouble()); b >= 1L shl 20 -> "%.1f MB".format(b / (1L shl 20).toDouble())
        b >= 1024 -> "%d KB".format(b / 1024); else -> "$b B"
    }

    fun kind(f: File): String = when (f.extension.lowercase()) {
        "jpg", "jpeg", "png", "webp", "heic", "gif" -> "image"; "mp4", "mkv", "mov", "3gp", "webm" -> "video"
        "mp3", "m4a", "aac", "wav", "ogg", "flac", "opus" -> "audio"; "apk" -> "apk"
        "pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt", "csv", "rtf", "odt" -> "doc"; "zip", "rar", "7z", "tar", "gz" -> "zip"
        else -> "other"
    }

    suspend fun find(kind: String, limit: Int = 400): List<File> = withContext(Dispatchers.IO) {
        val out = ArrayList<File>()
        fun walk(d: File, depth: Int) {
            if (depth > 7 || out.size >= limit) return
            d.listFiles()?.forEach { f ->
                if (f.name.startsWith(".") || f.name == "Android") return@forEach
                if (f.isDirectory) walk(f, depth + 1) else if (kind(f) == kind) out += f
            }
        }
        walk(root, 0); out.sortedByDescending { it.lastModified() }
    }
}

private val CATS = listOf(Triple("Downloads", VIcon.Files, "dl"), Triple("Images", VIcon.Gallery, "image"), Triple("Videos", VIcon.Play, "video"), Triple("Audio", VIcon.Music, "audio"),
    Triple("Documents", VIcon.Notes, "doc"), Triple("Apps (APK)", VIcon.Store, "apk"), Triple("Archives", VIcon.Vault, "zip"))

@Composable
private fun FilesScreen() {
    val ctx = LocalContext.current
    var granted by remember { mutableStateOf(FilesKit.allAccess()) }
    val lifecycle = @Suppress("DEPRECATION") androidx.compose.ui.platform.LocalLifecycleOwner.current.lifecycle
    DisposableEffect(lifecycle) {
        val o = androidx.lifecycle.LifecycleEventObserver { _, e -> if (e == androidx.lifecycle.Lifecycle.Event.ON_RESUME) granted = FilesKit.allAccess() }
        lifecycle.addObserver(o); onDispose { lifecycle.removeObserver(o) }
    }
    var dir by remember { mutableStateOf<File?>(null) }
    var cat by remember { mutableStateOf<Pair<String, String>?>(null) }
    var ver by remember { mutableIntStateOf(0) }

    BackHandler(dir != null || cat != null) {
        val d = dir
        when { d != null && d != FilesKit.root -> dir = d.parentFile; d != null -> dir = null; else -> cat = null }
    }

    Column(Modifier.fillMaxSize().background(V.Bg).systemBarsPadding()) {
        val d = dir; val c = cat
        Text(when { d != null -> if (d == FilesKit.root) "Phone storage" else d.name; c != null -> c.first; else -> "Files" }, color = V.Cream, fontFamily = V.Sans, fontSize = 30.sp,
            maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(start = 22.dp, top = 22.dp, bottom = 4.dp))
        if (d != null) Text(d.absolutePath.removePrefix(FilesKit.root.absolutePath).ifBlank { "/" }, color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp, maxLines = 1, modifier = Modifier.padding(start = 22.dp, bottom = 8.dp))
        if (!granted) {
            Column(Modifier.padding(16.dp).fillMaxWidth().clip(RoundedCornerShape(20.dp)).background(V.Gold.copy(alpha = .1f)).border(1.dp, V.GoldEdge, RoundedCornerShape(20.dp)).clickable { FilesKit.askAll(ctx) }.padding(16.dp)) {
                Text("Allow access to all files", color = V.Cream, fontFamily = V.Sans, fontSize = 16.sp)
                Text("So VELTHON Files can show and manage everything on your phone. Tap, then switch it on.", color = V.Muted, fontFamily = V.Sans, fontSize = 13.sp, modifier = Modifier.padding(top = 4.dp))
            }
            return@Column
        }
        when {
            d != null -> Folder(d, ver, onOpen = { if (it.isDirectory) dir = it else FilesKit.open(ctx, it) }, onChanged = { ver++ })
            c != null -> {
                val list by produceState(emptyList<File>(), c, ver) {
                    value = if (c.second == "dl") Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS).listFiles()?.filter { it.isFile }?.sortedByDescending { it.lastModified() } ?: emptyList()
                    else FilesKit.find(c.second)
                }
                FileList(list, onOpen = { FilesKit.open(ctx, it) }, onChanged = { ver++ })
            }
            else -> Home(onCat = { cat = it }, onBrowse = { dir = FilesKit.root })
        }
    }
}

@Composable
private fun Home(onCat: (Pair<String, String>) -> Unit, onBrowse: () -> Unit) {
    val st = remember { StatFs(FilesKit.root.path) }
    val total = st.totalBytes; val free = st.availableBytes; val used = total - free
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp)) {
        Column(Modifier.fillMaxWidth().clip(RoundedCornerShape(22.dp)).background(V.Card).border(1.dp, V.CardEdge, RoundedCornerShape(22.dp)).clickable(onClick = onBrowse).padding(18.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("Phone storage", color = V.Cream, fontFamily = V.Sans, fontSize = 17.sp, modifier = Modifier.weight(1f))
                Text("Browse ›", color = V.Gold, fontFamily = V.Sans, fontSize = 14.sp)
            }
            Box(Modifier.padding(vertical = 12.dp).fillMaxWidth().height(10.dp).clip(RoundedCornerShape(5.dp)).background(V.Surface2)) {
                Box(Modifier.fillMaxHeight().fillMaxWidth(used.toFloat() / total).clip(RoundedCornerShape(5.dp)).background(V.Gold))
            }
            Text("${FilesKit.size(used)} used of ${FilesKit.size(total)} · ${FilesKit.size(free)} free", color = V.Muted, fontFamily = V.Sans, fontSize = 13.sp)
        }
        Text("CATEGORIES", color = V.Gold, fontFamily = V.Sans, fontSize = 11.sp, letterSpacing = 1.5.sp, modifier = Modifier.padding(top = 20.dp, bottom = 10.dp, start = 4.dp))
        CATS.chunked(2).forEach { row ->
            Row(Modifier.fillMaxWidth().padding(bottom = 10.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                row.forEach { (name, icon, k) ->
                    Row(Modifier.weight(1f).clip(RoundedCornerShape(18.dp)).background(V.Card).clickable { onCat(name to k) }.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                        VelthonIcon(icon, 24.dp, line = V.Gold, accent = V.Gold)
                        Text(name, color = V.Cream, fontFamily = V.Sans, fontSize = 15.sp, modifier = Modifier.padding(start = 12.dp))
                    }
                }
                if (row.size == 1) Spacer(Modifier.weight(1f))
            }
        }
    }
}

@Composable
private fun Folder(d: File, ver: Int, onOpen: (File) -> Unit, onChanged: () -> Unit) {
    val list by produceState(emptyList<File>(), d, ver) {
        value = withContext(Dispatchers.IO) { d.listFiles()?.filter { !it.name.startsWith(".") }?.sortedWith(compareBy({ !it.isDirectory }, { it.name.lowercase() })) ?: emptyList() }
    }
    FileList(list, onOpen, onChanged)
}

@Composable
private fun FileList(list: List<File>, onOpen: (File) -> Unit, onChanged: () -> Unit) {
    val ctx = LocalContext.current
    val fmt = remember { SimpleDateFormat("d MMM yyyy", Locale.getDefault()) }
    var menu by remember { mutableStateOf<File?>(null) }
    if (list.isEmpty()) { Text("Empty", color = V.Dim, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.padding(22.dp)); return }
    LazyColumn(contentPadding = PaddingValues(bottom = 30.dp)) {
        items(list, key = { it.absolutePath }) { f ->
            Column {
                Row(Modifier.fillMaxWidth().combinedClick(onClick = { onOpen(f) }, onLong = { menu = if (menu == f) null else f }).padding(horizontal = 18.dp, vertical = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(44.dp).clip(RoundedCornerShape(12.dp)).background(V.Card), contentAlignment = Alignment.Center) {
                        val k = if (f.isDirectory) "dir" else FilesKit.kind(f)
                        if (k == "image" || k == "video") { val t = rememberThumb(FilesKit.uri(ctx, f), 120); if (t != null) Image(t, null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize()) else Glyph(k) } else Glyph(k)
                    }
                    Column(Modifier.padding(start = 14.dp).weight(1f)) {
                        Text(f.name, color = V.Cream, fontFamily = V.Sans, fontSize = 15.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        Text(if (f.isDirectory) "${f.list()?.size ?: 0} items" else "${FilesKit.size(f.length())} · ${fmt.format(Date(f.lastModified()))}", color = V.Dim, fontFamily = V.Sans, fontSize = 12.sp)
                    }
                    if (!f.isDirectory) Text("⋮", color = V.Muted, fontSize = 18.sp, modifier = Modifier.clickable { menu = if (menu == f) null else f }.padding(8.dp))
                }
                if (menu == f) Row(Modifier.fillMaxWidth().padding(start = 76.dp, bottom = 8.dp), horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                    if (!f.isDirectory) Text("Share", color = V.Gold, fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.clickable { FilesKit.share(ctx, f); menu = null })
                    Text("Delete", color = Color(0xFFE5484D), fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.clickable {
                        val ok = if (f.isDirectory) f.deleteRecursively() else f.delete()
                        android.widget.Toast.makeText(ctx, if (ok) "Deleted" else "Couldn’t delete", android.widget.Toast.LENGTH_SHORT).show(); menu = null; onChanged()
                    })
                }
            }
        }
    }
}

@Composable
private fun Glyph(kind: String) {
    val icon = when (kind) { "dir" -> VIcon.Files; "image" -> VIcon.Gallery; "video" -> VIcon.Play; "audio" -> VIcon.Music; "apk" -> VIcon.Store; "doc" -> VIcon.Notes; "zip" -> VIcon.Vault; else -> VIcon.Files }
    VelthonIcon(icon, 22.dp, line = if (kind == "dir") V.Gold else V.Cream, accent = V.Gold)
}

@OptIn(ExperimentalFoundationApi::class)
private fun Modifier.combinedClick(onClick: () -> Unit, onLong: () -> Unit) = this.combinedClickable(onClick = onClick, onLongClick = onLong)
