package tech.velthon.home.media

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.content.ContentValues
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.MediaStore
import android.view.HapticFeedbackConstants
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.camera.core.*
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.video.*
import androidx.camera.view.PreviewView
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import kotlinx.coroutines.delay
import tech.velthon.home.common.NeedPerms
import tech.velthon.home.common.rememberThumb
import tech.velthon.home.ui.V
import tech.velthon.home.ui.VIcon
import tech.velthon.home.ui.VelthonIcon
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** VELTHON Camera: photo and video, flash, front/back, pinch zoom, tap to focus, timer and grid. */
class CameraActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge(); super.onCreate(savedInstanceState)
        val capture = intent?.action == MediaStore.ACTION_IMAGE_CAPTURE
        @Suppress("DEPRECATION") val out: Uri? = if (capture) intent.getParcelableExtra(MediaStore.EXTRA_OUTPUT) else null
        val videoFirst = intent?.action == MediaStore.ACTION_VIDEO_CAPTURE || intent?.action == MediaStore.INTENT_ACTION_VIDEO_CAMERA
        setContent {
            NeedPerms(arrayOf(Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO), VIcon.Camera, "Allow VELTHON Camera to use the camera and microphone.") {
                CameraScreen(videoFirst, captureFor = if (capture) (out ?: Uri.EMPTY) else null) { result ->
                    setResult(Activity.RESULT_OK, Intent().setData(result)); finish()
                }
            }
        }
    }
}

@SuppressLint("MissingPermission")
@Composable
private fun CameraScreen(videoFirst: Boolean, captureFor: Uri?, onCaptured: (Uri) -> Unit) {
    val ctx = LocalContext.current
    val owner = androidx.compose.ui.platform.LocalLifecycleOwner.current
    val view = LocalView.current
    val prefs = remember { ctx.getSharedPreferences("vcam", 0) }
    var video by remember { mutableStateOf(videoFirst) }
    var front by remember { mutableStateOf(false) }
    var flash by remember { mutableIntStateOf(prefs.getInt("flash", ImageCapture.FLASH_MODE_AUTO)) }
    var grid by remember { mutableStateOf(prefs.getBoolean("grid", false)) }
    var timer by remember { mutableIntStateOf(0) }
    var countdown by remember { mutableIntStateOf(0) }
    var zoom by remember { mutableFloatStateOf(1f) }
    var recording by remember { mutableStateOf<Recording?>(null) }
    var recStart by remember { mutableLongStateOf(0L) }
    var last by remember { mutableStateOf<Uri?>(null) }
    var flashScreen by remember { mutableStateOf(false) }

    val preview = remember { PreviewView(ctx).apply { scaleType = PreviewView.ScaleType.FILL_CENTER } }
    var camera by remember { mutableStateOf<Camera?>(null) }
    val imageCapture = remember(flash) { ImageCapture.Builder().setCaptureMode(ImageCapture.CAPTURE_MODE_MINIMIZE_LATENCY).setFlashMode(flash).build() }
    val recorder = remember { Recorder.Builder().setQualitySelector(QualitySelector.from(Quality.HIGHEST, FallbackStrategy.lowerQualityOrHigherThan(Quality.SD))).build() }
    val videoCapture = remember { VideoCapture.withOutput(recorder) }

    LaunchedEffect(front, video, imageCapture) {
        val provider = kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO) { ProcessCameraProvider.getInstance(ctx).get() }
        val p = Preview.Builder().build().also { it.setSurfaceProvider(preview.surfaceProvider) }
        val selector = if (front) CameraSelector.DEFAULT_FRONT_CAMERA else CameraSelector.DEFAULT_BACK_CAMERA
        runCatching {
            provider.unbindAll()
            camera = if (video) provider.bindToLifecycle(owner, selector, p, videoCapture) else provider.bindToLifecycle(owner, selector, p, imageCapture)
            camera?.cameraControl?.setZoomRatio(zoom)
        }
    }
    // newest item for the thumbnail
    LaunchedEffect(Unit) { last = MediaStoreRepo.load(ctx).firstOrNull()?.uri }

    fun name() = "VELTHON_" + SimpleDateFormat("yyyyMMdd_HHmmss", Locale.US).format(Date())

    fun takePhoto() {
        view.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY)
        flashScreen = true
        val opts = if (captureFor != null && captureFor != Uri.EMPTY) ImageCapture.OutputFileOptions.Builder(ctx.contentResolver.openOutputStream(captureFor)!!).build()
        else ImageCapture.OutputFileOptions.Builder(
            ctx.contentResolver, MediaStore.Images.Media.EXTERNAL_CONTENT_URI,
            ContentValues().apply { put(MediaStore.MediaColumns.DISPLAY_NAME, name()); put(MediaStore.MediaColumns.MIME_TYPE, "image/jpeg"); put(MediaStore.MediaColumns.RELATIVE_PATH, "DCIM/VELTHON") },
        ).build()
        imageCapture.takePicture(opts, ContextCompat.getMainExecutor(ctx), object : ImageCapture.OnImageSavedCallback {
            override fun onImageSaved(r: ImageCapture.OutputFileResults) {
                val u = r.savedUri ?: captureFor
                if (captureFor != null && u != null) onCaptured(u) else last = u
            }
            override fun onError(e: ImageCaptureException) { android.widget.Toast.makeText(ctx, "Couldn’t save the photo", android.widget.Toast.LENGTH_SHORT).show() }
        })
    }

    fun toggleRecord() {
        view.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY)
        val r = recording
        if (r != null) { r.stop(); recording = null; return }
        val out = MediaStoreOutputOptions.Builder(ctx.contentResolver, MediaStore.Video.Media.EXTERNAL_CONTENT_URI)
            .setContentValues(ContentValues().apply { put(MediaStore.MediaColumns.DISPLAY_NAME, name()); put(MediaStore.MediaColumns.MIME_TYPE, "video/mp4"); put(MediaStore.MediaColumns.RELATIVE_PATH, "DCIM/VELTHON") })
            .build()
        recStart = System.currentTimeMillis()
        recording = videoCapture.output.prepareRecording(ctx, out).withAudioEnabled().start(ContextCompat.getMainExecutor(ctx)) { e ->
            if (e is VideoRecordEvent.Finalize && !e.hasError()) last = e.outputResults.outputUri
        }
    }

    LaunchedEffect(countdown) {
        if (countdown > 0) { delay(1000); countdown--; if (countdown == 0) takePhoto() }
    }
    LaunchedEffect(flashScreen) { if (flashScreen) { delay(120); flashScreen = false } }
    val now by produceState(0L, recording) { while (recording != null) { value = System.currentTimeMillis(); delay(500) } }

    Box(Modifier.fillMaxSize().background(Color.Black)) {
        AndroidView({ preview }, Modifier.fillMaxSize()
            .pointerInput(Unit) {
                detectTapGestures(onTap = { o ->
                    val pt = preview.meteringPointFactory.createPoint(o.x, o.y)
                    camera?.cameraControl?.startFocusAndMetering(FocusMeteringAction.Builder(pt).build())
                }, onDoubleTap = { front = !front })
            }
            .pointerInput(Unit) {
                detectTransformGestures { _, _, z, _ ->
                    val max = camera?.cameraInfo?.zoomState?.value?.maxZoomRatio ?: 8f
                    zoom = (zoom * z).coerceIn(1f, max); camera?.cameraControl?.setZoomRatio(zoom)
                }
            })
        if (grid) Canvas(Modifier.fillMaxSize()) {
            val c = Color.White.copy(alpha = .35f)
            for (i in 1..2) {
                drawLine(c, androidx.compose.ui.geometry.Offset(size.width * i / 3, 0f), androidx.compose.ui.geometry.Offset(size.width * i / 3, size.height), 1.5f)
                drawLine(c, androidx.compose.ui.geometry.Offset(0f, size.height * i / 3), androidx.compose.ui.geometry.Offset(size.width, size.height * i / 3), 1.5f)
            }
        }
        if (flashScreen) Box(Modifier.fillMaxSize().background(Color.Black.copy(alpha = .6f)))
        if (countdown > 0) Text("$countdown", color = V.Gold, fontFamily = V.Sans, fontSize = 120.sp, modifier = Modifier.align(Alignment.Center))

        // top controls
        Row(Modifier.fillMaxWidth().statusBarsPadding().padding(14.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
            if (recording != null) {
                Text("● " + "%d:%02d".format((now - recStart) / 60000, (now - recStart) / 1000 % 60), color = Color(0xFFE5484D), fontFamily = V.Sans, fontSize = 16.sp,
                    modifier = Modifier.background(Color.Black.copy(alpha = .5f), RoundedCornerShape(14.dp)).padding(horizontal = 12.dp, vertical = 6.dp))
            } else {
                Chip(when (flash) { ImageCapture.FLASH_MODE_ON -> "⚡ On"; ImageCapture.FLASH_MODE_OFF -> "⚡ Off"; else -> "⚡ Auto" }) {
                    flash = when (flash) { ImageCapture.FLASH_MODE_AUTO -> ImageCapture.FLASH_MODE_ON; ImageCapture.FLASH_MODE_ON -> ImageCapture.FLASH_MODE_OFF; else -> ImageCapture.FLASH_MODE_AUTO }
                    prefs.edit().putInt("flash", flash).apply()
                    if (video) camera?.cameraControl?.enableTorch(flash == ImageCapture.FLASH_MODE_ON)
                }
                if (!video) Chip(if (timer == 0) "⏱ Off" else "⏱ ${timer}s") { timer = when (timer) { 0 -> 3; 3 -> 10; else -> 0 } }
                Chip(if (grid) "▦ Grid" else "▢ Grid") { grid = !grid; prefs.edit().putBoolean("grid", grid).apply() }
            }
        }

        // bottom controls
        Column(Modifier.align(Alignment.BottomCenter).fillMaxWidth().background(Color.Black.copy(alpha = .35f)).navigationBarsPadding().padding(bottom = 18.dp, top = 12.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                listOf(1f, 2f, 5f).forEach { z ->
                    val on = kotlin.math.abs(zoom - z) < .2f
                    Text(if (z == 1f) "1×" else "${z.toInt()}×", color = if (on) V.Ink else Color.White, fontFamily = V.Sans, fontSize = 13.sp,
                        modifier = Modifier.clip(CircleShape).background(if (on) V.Gold else Color.Black.copy(alpha = .4f)).clickable {
                            val max = camera?.cameraInfo?.zoomState?.value?.maxZoomRatio ?: 1f
                            zoom = z.coerceAtMost(max); camera?.cameraControl?.setZoomRatio(zoom)
                        }.padding(horizontal = 12.dp, vertical = 7.dp))
                }
            }
            if (captureFor == null) Row(Modifier.padding(vertical = 14.dp), horizontalArrangement = Arrangement.spacedBy(24.dp)) {
                listOf(false to "PHOTO", true to "VIDEO").forEach { (v, label) ->
                    Text(label, color = if (video == v) V.Gold else Color.White.copy(alpha = .7f), fontFamily = V.Sans, fontSize = 14.sp, letterSpacing = 1.5.sp,
                        modifier = Modifier.clickable(enabled = recording == null) { video = v }.padding(6.dp))
                }
            } else Spacer(Modifier.height(20.dp))
            Row(Modifier.fillMaxWidth().padding(horizontal = 30.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                // last shot → Gallery
                Box(Modifier.size(54.dp).clip(RoundedCornerShape(14.dp)).background(V.Card).border(1.5.dp, Color.White.copy(alpha = .6f), RoundedCornerShape(14.dp))
                    .clickable { last?.let { u -> ctx.startActivity(Intent(ctx, GalleryActivity::class.java)) } }) {
                    last?.let { u -> rememberThumb(u, 160)?.let { Image(it, null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize()) } }
                }
                // shutter
                Box(Modifier.size(84.dp).clip(CircleShape).border(4.dp, Color.White, CircleShape).padding(8.dp).clip(CircleShape)
                    .background(if (video) Color(0xFFE5484D) else V.Gold)
                    .clickable { if (video) toggleRecord() else if (timer > 0) countdown = timer else takePhoto() },
                    contentAlignment = Alignment.Center) {
                    if (recording != null) Box(Modifier.size(26.dp).clip(RoundedCornerShape(6.dp)).background(Color.White))
                }
                // switch camera
                Box(Modifier.size(54.dp).clip(CircleShape).background(Color.Black.copy(alpha = .4f)).clickable(enabled = recording == null) { front = !front }, contentAlignment = Alignment.Center) {
                    Text("⟲", color = Color.White, fontSize = 26.sp)
                }
            }
        }
    }
}

@Composable
private fun Chip(text: String, onClick: () -> Unit) {
    Text(text, color = Color.White, fontFamily = V.Sans, fontSize = 13.sp,
        modifier = Modifier.clip(RoundedCornerShape(16.dp)).background(Color.Black.copy(alpha = .45f)).clickable(onClick = onClick).padding(horizontal = 14.dp, vertical = 8.dp))
}
