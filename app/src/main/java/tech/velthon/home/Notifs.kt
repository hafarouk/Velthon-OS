package tech.velthon.home

import android.app.Notification
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.provider.Settings
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import androidx.compose.runtime.mutableStateListOf
import androidx.core.app.NotificationManagerCompat

data class VNote(
    val key: String,
    val pkg: String,
    val app: String,
    val title: String,
    val text: String,
    val time: Long,
    val clearable: Boolean,
    val open: android.app.PendingIntent?,
)

/** Every notification on the phone, mirrored into VELTHON's own notification centre. */
object Notifs {
    val list = mutableStateListOf<VNote>()
    var service: NotifService? = null

    fun allowed(ctx: Context): Boolean = NotificationManagerCompat.getEnabledListenerPackages(ctx).contains(ctx.packageName)

    fun askAccess(ctx: Context) = Apps.start(ctx, Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))

    fun open(ctx: Context, n: VNote) {
        val ok = runCatching { n.open?.send(); n.open != null }.getOrDefault(false)
        if (!ok) ctx.packageManager.getLaunchIntentForPackage(n.pkg)?.let { Apps.start(ctx, it) }
        if (n.clearable) dismiss(n)
    }

    fun dismiss(n: VNote) { runCatching { service?.cancelNotification(n.key) }; list.removeAll { it.key == n.key } }

    fun clearAll() { runCatching { service?.cancelAllNotifications() }; list.removeAll { it.clearable } }

    internal fun from(ctx: Context, sbn: StatusBarNotification): VNote? {
        val n = sbn.notification ?: return null
        if (n.flags and Notification.FLAG_GROUP_SUMMARY != 0) return null
        val e = n.extras
        val title = e.getCharSequence(Notification.EXTRA_TITLE)?.toString().orEmpty()
        val text = (e.getCharSequence(Notification.EXTRA_BIG_TEXT) ?: e.getCharSequence(Notification.EXTRA_TEXT))?.toString().orEmpty()
        if (title.isBlank() && text.isBlank()) return null
        val app = runCatching {
            val pm = ctx.packageManager
            pm.getApplicationLabel(pm.getApplicationInfo(sbn.packageName, 0)).toString()
        }.getOrDefault(sbn.packageName)
        return VNote(sbn.key, sbn.packageName, app, title, text, sbn.postTime, sbn.isClearable, n.contentIntent)
    }
}

class NotifService : NotificationListenerService() {
    override fun onListenerConnected() {
        Notifs.service = this
        val all = runCatching { activeNotifications?.toList() }.getOrNull().orEmpty()
        Notifs.list.clear()
        Notifs.list.addAll(all.mapNotNull { Notifs.from(this, it) }.sortedByDescending { it.time })
    }

    override fun onListenerDisconnected() { Notifs.service = null }

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        val v = Notifs.from(this, sbn) ?: return
        Notifs.list.removeAll { it.key == v.key }
        Notifs.list.add(0, v)
    }

    override fun onNotificationRemoved(sbn: StatusBarNotification) {
        Notifs.list.removeAll { it.key == sbn.key }
    }

    companion object {
        fun component(ctx: Context) = ComponentName(ctx, NotifService::class.java)
    }
}
