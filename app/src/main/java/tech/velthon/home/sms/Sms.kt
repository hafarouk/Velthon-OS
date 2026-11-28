package tech.velthon.home.sms

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.BroadcastReceiver
import android.content.ContentValues
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.IBinder
import android.provider.Telephony
import android.telephony.SmsManager
import androidx.core.app.NotificationCompat
import tech.velthon.home.common.People
import tech.velthon.home.common.Roles
import tech.velthon.home.common.has

data class Msg(val id: Long, val thread: Long, val address: String, val body: String, val date: Long, val mine: Boolean, val read: Boolean)
data class Thread(val id: Long, val address: String, val last: Msg, val unread: Int, val name: String?)

enum class Kind { Personal, Codes, Promos }

object Sms {
    private val codeWords = Regex("(code|otp|verification|verify|password|passcode|pin|رمز|كود)", RegexOption.IGNORE_CASE)
    private val codeNum = Regex("(?<![\\d])(\\d{3}[- ]?\\d{3}|\\d{4,8})(?![\\d])")

    fun codeIn(body: String): String? = if (codeWords.containsMatchIn(body)) codeNum.find(body)?.value?.replace("-", " ") else null

    fun kind(t: Thread): Kind = when {
        codeIn(t.last.body) != null -> Kind.Codes
        t.address.any { it.isLetter() } || t.address.filter(Char::isDigit).length in 1..6 -> Kind.Promos
        else -> Kind.Personal
    }

    private val cols = arrayOf(
        Telephony.Sms._ID, Telephony.Sms.THREAD_ID, Telephony.Sms.ADDRESS, Telephony.Sms.BODY,
        Telephony.Sms.DATE, Telephony.Sms.TYPE, Telephony.Sms.READ,
    )

    private fun read(ctx: Context, sel: String?, args: Array<String>?, order: String, limit: Int): List<Msg> {
        if (!ctx.has(Manifest.permission.READ_SMS)) return emptyList()
        return runCatching {
            ctx.contentResolver.query(Telephony.Sms.CONTENT_URI, cols, sel, args, order)?.use { c ->
                val out = ArrayList<Msg>()
                while (c.moveToNext() && out.size < limit) {
                    out += Msg(
                        c.getLong(0), c.getLong(1), c.getString(2) ?: "", c.getString(3) ?: "", c.getLong(4),
                        c.getInt(5) != Telephony.Sms.MESSAGE_TYPE_INBOX, c.getInt(6) == 1,
                    )
                }
                out
            } ?: emptyList()
        }.getOrDefault(emptyList())
    }

    fun threads(ctx: Context): List<Thread> {
        val all = read(ctx, null, null, Telephony.Sms.DATE + " DESC", 3000)
        val names = HashMap<String, String?>()
        return all.groupBy { it.thread }.map { (id, ms) ->
            val last = ms.first()
            Thread(id, last.address, last, ms.count { !it.read && !it.mine }, names.getOrPut(last.address) { People.nameFor(ctx, last.address) })
        }.sortedByDescending { it.last.date }
    }

    fun messages(ctx: Context, thread: Long): List<Msg> =
        read(ctx, Telephony.Sms.THREAD_ID + "=?", arrayOf(thread.toString()), Telephony.Sms.DATE + " ASC", 2000)

    fun threadFor(ctx: Context, address: String): Long =
        runCatching { Telephony.Threads.getOrCreateThreadId(ctx, address) }.getOrDefault(-1L)

    fun markRead(ctx: Context, thread: Long) {
        if (!Roles.isSms(ctx)) return
        runCatching {
            ctx.contentResolver.update(
                Telephony.Sms.CONTENT_URI,
                ContentValues().apply { put(Telephony.Sms.READ, 1); put(Telephony.Sms.SEEN, 1) },
                Telephony.Sms.THREAD_ID + "=? AND " + Telephony.Sms.READ + "=0", arrayOf(thread.toString()),
            )
        }
        ctx.getSystemService(NotificationManager::class.java).cancel(thread.toInt())
    }

    fun send(ctx: Context, address: String, body: String): Boolean {
        if (address.isBlank() || body.isBlank()) return false
        val sm: SmsManager = if (Build.VERSION.SDK_INT >= 31) ctx.getSystemService(SmsManager::class.java) else @Suppress("DEPRECATION") SmsManager.getDefault()
        val ok = runCatching { sm.sendMultipartTextMessage(address, null, sm.divideMessage(body), null, null) }.isSuccess
        if (ok && Roles.isSms(ctx)) runCatching {
            ctx.contentResolver.insert(Telephony.Sms.Sent.CONTENT_URI, ContentValues().apply {
                put(Telephony.Sms.ADDRESS, address); put(Telephony.Sms.BODY, body)
                put(Telephony.Sms.DATE, System.currentTimeMillis()); put(Telephony.Sms.READ, 1); put(Telephony.Sms.SEEN, 1)
            })
        }
        return ok
    }

    fun notifyIncoming(ctx: Context, address: String, body: String) {
        val nm = ctx.getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel("messages", "Messages", NotificationManager.IMPORTANCE_HIGH))
        val thread = threadFor(ctx, address)
        val open = Intent(ctx, MessagesActivity::class.java).putExtra("thread", thread).putExtra("address", address)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TOP)
        val pi = PendingIntent.getActivity(ctx, thread.toInt(), open, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val who = People.nameFor(ctx, address) ?: address
        val code = codeIn(body)
        val n = NotificationCompat.Builder(ctx, "messages")
            .setSmallIcon(android.R.drawable.sym_action_chat)
            .setContentTitle(if (code != null) "Code $code · $who" else who)
            .setContentText(body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(body))
            .setCategory(NotificationCompat.CATEGORY_MESSAGE)
            .setColor(0xFFF8C400.toInt())
            .setAutoCancel(true)
            .setContentIntent(pi)
            .build()
        if (ctx.has(Manifest.permission.POST_NOTIFICATIONS) || Build.VERSION.SDK_INT < 33) runCatching { nm.notify(thread.toInt(), n) }
    }
}

/** Incoming SMS (only delivered to the default SMS app, which must save it). */
class SmsDeliverReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, intent: Intent) {
        val parts = Telephony.Sms.Intents.getMessagesFromIntent(intent) ?: return
        if (parts.isEmpty()) return
        val address = parts[0].displayOriginatingAddress ?: parts[0].originatingAddress ?: return
        val body = parts.joinToString("") { it.displayMessageBody ?: it.messageBody ?: "" }
        runCatching {
            ctx.contentResolver.insert(Telephony.Sms.Inbox.CONTENT_URI, ContentValues().apply {
                put(Telephony.Sms.ADDRESS, address); put(Telephony.Sms.BODY, body)
                put(Telephony.Sms.DATE, System.currentTimeMillis()); put(Telephony.Sms.DATE_SENT, parts[0].timestampMillis)
                put(Telephony.Sms.READ, 0); put(Telephony.Sms.SEEN, 0)
            })
        }
        Sms.notifyIncoming(ctx, address, body)
    }
}

/** Picture messages (MMS): received by the system; full MMS support comes in the next step. */
class MmsReceiver : BroadcastReceiver() {
    override fun onReceive(ctx: Context, intent: Intent) {}
}

/** "Reply with a message" from the incoming-call screen. */
class QuickReplyService : Service() {
    override fun onBind(intent: Intent?): IBinder? = null
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val to: Uri? = intent?.data
        val body = intent?.getStringExtra(Intent.EXTRA_TEXT)
        val address = to?.schemeSpecificPart?.substringBefore('?')
        if (address != null && body != null) Sms.send(this, address, body)
        stopSelf(startId)
        return START_NOT_STICKY
    }
}
