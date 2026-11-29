package tech.velthon.home.common

import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.net.Uri
import android.provider.Settings
import android.util.LruCache
import android.util.Size
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import tech.velthon.home.ui.V
import tech.velthon.home.ui.VIcon
import tech.velthon.home.ui.VelthonIcon

/** Shows [content] only once [perms] are granted; otherwise a VELTHON card explaining why, with an Allow button. */
@Composable
fun NeedPerms(perms: Array<String>, icon: VIcon, why: String, content: @Composable () -> Unit) {
    val ctx = LocalContext.current
    var ok by remember { mutableStateOf(ctx.has(*perms)) }
    var asked by remember { mutableStateOf(false) }
    val launcher = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { ok = ctx.has(*perms); asked = true }
    LaunchedEffect(Unit) { if (!ok) launcher.launch(perms) }
    if (ok) { content(); return }
    Column(Modifier.fillMaxSize().background(V.Bg).padding(32.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
        VelthonIcon(icon, 56.dp, line = V.Gold, accent = V.Gold)
        Text(why, color = V.Cream, fontFamily = V.Sans, fontSize = 16.sp, textAlign = TextAlign.Center, modifier = Modifier.padding(top = 18.dp))
        Text(
            if (asked) "Open settings" else "Allow", color = V.Ink, fontFamily = V.Sans, fontWeight = FontWeight.Medium, fontSize = 16.sp,
            modifier = Modifier.padding(top = 22.dp).clip(RoundedCornerShape(24.dp)).background(V.Gold).clickable {
                if (asked) ctx.startActivity(Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:${ctx.packageName}")).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                else launcher.launch(perms)
            }.padding(horizontal = 30.dp, vertical = 14.dp),
        )
    }
    // re-check when coming back from settings
    val lifecycle = @Suppress("DEPRECATION") androidx.compose.ui.platform.LocalLifecycleOwner.current.lifecycle
    DisposableEffect(lifecycle) {
        val obs = androidx.lifecycle.LifecycleEventObserver { _, e -> if (e == androidx.lifecycle.Lifecycle.Event.ON_RESUME) ok = ctx.has(*perms) }
        lifecycle.addObserver(obs); onDispose { lifecycle.removeObserver(obs) }
    }
}

/** Small thumbnail cache shared by Gallery, Files and Music. */
object Thumbs {
    private val cache = object : LruCache<String, Bitmap>(48 * 1024 * 1024) { override fun sizeOf(key: String, value: Bitmap) = value.byteCount }
    suspend fun load(ctx: Context, uri: Uri, px: Int = 320): ImageBitmap? = withContext(Dispatchers.IO) {
        val key = "$uri@$px"
        cache.get(key)?.let { return@withContext it.asImageBitmap() }
        val b = runCatching {
            if (android.os.Build.VERSION.SDK_INT >= 29) ctx.contentResolver.loadThumbnail(uri, Size(px, px), null)
            else ctx.contentResolver.openInputStream(uri)?.use { android.graphics.BitmapFactory.decodeStream(it, null, android.graphics.BitmapFactory.Options().apply { inSampleSize = 8 }) }
        }.getOrNull() ?: return@withContext null
        cache.put(key, b); b.asImageBitmap()
    }
}

@Composable
fun rememberThumb(uri: Uri, px: Int = 320): ImageBitmap? {
    val ctx = LocalContext.current
    val img by produceState<ImageBitmap?>(null, uri) { value = Thumbs.load(ctx, uri, px) }
    return img
}
