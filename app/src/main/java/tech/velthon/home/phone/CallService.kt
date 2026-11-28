package tech.velthon.home.phone

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.media.AudioManager
import android.media.MediaRecorder
import android.media.ToneGenerator
import android.os.Build
import android.os.SystemClock
import android.telecom.Call
import android.telecom.CallAudioState
import android.telecom.InCallService
import android.telecom.VideoProfile
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import tech.velthon.home.common.People
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Live call state shared between the system call service and the VELTHON call screen. */
object Calls {
    val list = mutableStateListOf<Call>()
    val version = mutableLongStateOf(0L)          // bumps when any call changes
    val muted = mutableStateOf(false)
    val speaker = mutableStateOf(false)
    val recording = mutableStateOf<RecState?>(null)
    var service: CallService? = null

    val current: Call? get() = list.lastOrNull { stateOf(it) != Call.STATE_DISCONNECTED }

    @Suppress("DEPRECATION")
    fun stateOf(c: Call): Int = if (Build.VERSION.SDK_INT >= 31) c.details.state else c.state

    fun number(c: Call): String = c.details?.handle?.schemeSpecificPart ?: "Unknown"

    fun answer(c: Call) = c.answer(VideoProfile.STATE_AUDIO_ONLY)
    fun end(c: Call) { if (stateOf(c) == Call.STATE_RINGING) c.reject(false, null) else c.disconnect() }
    fun toggleHold(c: Call) { if (stateOf(c) == Call.STATE_HOLDING) c.unhold() else c.hold() }
    fun toggleMute() { muted.value = !muted.value; service?.setMuted(muted.value) }
    fun setSpeaker(on: Boolean) {
        speaker.value = on
        service?.setAudioRoute(if (on) CallAudioState.ROUTE_SPEAKER else CallAudioState.ROUTE_WIRED_OR_EARPIECE)
    }
}

class RecState(val file: File, val startedAt: Long, val twoWay: Boolean, val recorder: MediaRecorder)

/** Call recording. Tries the real call line first; on a locked phone Android blocks that, so it falls back to recording on speaker. */
object CallRecorder {
    fun dir(ctx: Context): File = File(ctx.getExternalFilesDir(null), "Recordings").apply { mkdirs() }

    fun start(ctx: Context, call: Call): RecState? {
        stop()
        val who = People.nameFor(ctx, Calls.number(call)) ?: Calls.number(call)
        val stamp = SimpleDateFormat("yyyy-MM-dd_HH-mm", Locale.US).format(Date())
        val file = File(dir(ctx), "Call_${who.replace(Regex("[^A-Za-z0-9+]"), "_")}_$stamp.m4a")
        val sources = listOf(MediaRecorder.AudioSource.VOICE_CALL to true, MediaRecorder.AudioSource.MIC to false)
        for ((src, twoWay) in sources) {
            if (!twoWay) Calls.setSpeaker(true)
            val r = newRecorder(ctx)
            val ok = runCatching {
                r.setAudioSource(src)
                r.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
                r.setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
                r.setAudioEncodingBitRate(64_000)
                r.setAudioSamplingRate(44_100)
                r.setOutputFile(file.absolutePath)
                r.prepare()
                r.start()
            }.isSuccess
            if (ok) {
                beep()
                val s = RecState(file, SystemClock.elapsedRealtime(), twoWay, r)
                Calls.recording.value = s
                return s
            }
            runCatching { r.release() }
        }
        return null
    }

    fun stop() {
        val s = Calls.recording.value ?: return
        runCatching { s.recorder.stop() }
        runCatching { s.recorder.release() }
        Calls.recording.value = null
    }

    private fun newRecorder(ctx: Context): MediaRecorder =
        if (Build.VERSION.SDK_INT >= 31) MediaRecorder(ctx) else @Suppress("DEPRECATION") MediaRecorder()

    /** Short tone so the other person knows the call is being recorded. */
    private fun beep() = runCatching {
        ToneGenerator(AudioManager.STREAM_VOICE_CALL, 70).startTone(ToneGenerator.TONE_PROP_BEEP2, 400)
    }
}

/** The system hands every call to this service once VELTHON is the default phone app. */
class CallService : InCallService() {
    private val cb = object : Call.Callback() {
        override fun onStateChanged(call: Call, state: Int) {
            Calls.version.longValue++
            if (state == Call.STATE_DISCONNECTED) {
                if (Calls.list.none { it != call && Calls.stateOf(it) != Call.STATE_DISCONNECTED }) CallRecorder.stop()
                cancelRinging()
            }
            if (state == Call.STATE_ACTIVE) {
                cancelRinging()
                if (Dial.autoRecord(this@CallService) && Calls.recording.value == null) CallRecorder.start(this@CallService, call)
            }
        }
    }

    override fun onCreate() {
        super.onCreate()
        Calls.service = this
    }

    override fun onDestroy() {
        Calls.service = null
        CallRecorder.stop()
        super.onDestroy()
    }

    override fun onCallAdded(call: Call) {
        Calls.list.add(call)
        call.registerCallback(cb)
        Calls.version.longValue++
        val intent = Intent(this, InCallActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)
        if (Calls.stateOf(call) == Call.STATE_RINGING) showRinging(call, intent)
        runCatching { startActivity(intent) }
    }

    override fun onCallRemoved(call: Call) {
        call.unregisterCallback(cb)
        Calls.list.remove(call)
        Calls.version.longValue++
        if (Calls.list.isEmpty()) {
            CallRecorder.stop()
            Calls.muted.value = false
            Calls.speaker.value = false
            cancelRinging()
        }
    }

    override fun onCallAudioStateChanged(audioState: CallAudioState?) {
        audioState ?: return
        Calls.muted.value = audioState.isMuted
        Calls.speaker.value = audioState.route == CallAudioState.ROUTE_SPEAKER
    }

    private fun showRinging(call: Call, intent: Intent) {
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CH, "Incoming calls", NotificationManager.IMPORTANCE_HIGH))
        val pi = PendingIntent.getActivity(this, 1, intent, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val who = People.nameFor(this, Calls.number(call)) ?: Calls.number(call)
        val n = Notification.Builder(this, CH)
            .setSmallIcon(android.R.drawable.sym_call_incoming)
            .setContentTitle("Incoming call")
            .setContentText(who)
            .setCategory(Notification.CATEGORY_CALL)
            .setOngoing(true)
            .setFullScreenIntent(pi, true)
            .setContentIntent(pi)
            .build()
        runCatching { nm.notify(NID, n) }
    }

    private fun cancelRinging() = getSystemService(NotificationManager::class.java).cancel(NID)

    companion object {
        const val CH = "calls"
        const val NID = 4401
    }
}
