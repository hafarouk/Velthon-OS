package tech.velthon.home

import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.net.Uri
import android.provider.MediaStore
import android.provider.Settings
import android.provider.Telephony
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.core.graphics.drawable.toBitmap

data class AppEntry(val label: String, val component: ComponentName, val icon: ImageBitmap)

object Apps {
    /** All launchable apps, alphabetical, without VELTHON Home itself. */
    fun load(ctx: Context): List<AppEntry> {
        val pm = ctx.packageManager
        val main = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
        return pm.queryIntentActivities(main, 0)
            .filter { it.activityInfo.name != MainActivity::class.java.name }
            .map {
                val icon = runCatching { it.loadIcon(pm).toBitmap(144, 144, Bitmap.Config.ARGB_8888) }
                    .getOrElse { Bitmap.createBitmap(1, 1, Bitmap.Config.ARGB_8888) }
                AppEntry(
                    it.loadLabel(pm).toString(),
                    ComponentName(it.activityInfo.packageName, it.activityInfo.name),
                    icon.asImageBitmap(),
                )
            }
            .sortedBy { it.label.lowercase() }
    }

    fun launch(ctx: Context, app: AppEntry) = start(
        ctx,
        Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER).setComponent(app.component)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED),
    )

    fun appInfo(ctx: Context, app: AppEntry) = start(
        ctx, Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + app.component.packageName)),
    )

    fun start(ctx: Context, intent: Intent): Boolean = runCatching {
        ctx.startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); true
    }.getOrDefault(false)

    /** Opens the phone's default app for a role (dialer, SMS, camera…). */
    fun openRole(ctx: Context, role: String, all: List<AppEntry>): Boolean {
        when (role) {
            "phone" -> return start(ctx, Intent(ctx, tech.velthon.home.phone.PhoneActivity::class.java))
            "messages" -> return start(ctx, Intent(ctx, tech.velthon.home.sms.MessagesActivity::class.java))
        }
        val pm = ctx.packageManager
        val pkg: String? = when (role) {
            "phone" -> defaultPkg(pm, Intent(Intent.ACTION_DIAL))
            "messages" -> Telephony.Sms.getDefaultSmsPackage(ctx)
            "camera" -> defaultPkg(pm, Intent(MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA))
            "browser" -> defaultPkg(pm, Intent(Intent.ACTION_VIEW, Uri.parse("https://velthon.tech")))
            "store" -> "com.android.vending"
            else -> null
        }
        val byPkg = pkg?.let { p -> all.firstOrNull { it.component.packageName == p } }
        val app = byPkg ?: when (role) {
            "gallery" -> find(all, "gallery", "photos")
            "store" -> find(all, "play store", "store")
            else -> null
        }
        if (app != null) return launch(ctx, app)
        return when (role) {
            "phone" -> start(ctx, Intent(Intent.ACTION_DIAL))
            "camera" -> start(ctx, Intent(MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA))
            "browser" -> start(ctx, Intent(Intent.ACTION_VIEW, Uri.parse("https://velthon.tech")))
            else -> false
        }
    }

    private fun defaultPkg(pm: PackageManager, i: Intent): String? =
        pm.resolveActivity(i, PackageManager.MATCH_DEFAULT_ONLY)?.activityInfo?.packageName
            ?.takeIf { it != "android" }

    fun find(all: List<AppEntry>, vararg words: String): AppEntry? =
        words.firstNotNullOfOrNull { w -> all.firstOrNull { it.label.lowercase().contains(w) } }

    /** Up to [n] apps for a Space, chosen by name, topped up with other apps. */
    fun forSpace(all: List<AppEntry>, wanted: List<Array<String>>, n: Int = 4): List<AppEntry> {
        val picked = LinkedHashSet<AppEntry>()
        wanted.forEach { words -> find(all, *words)?.let(picked::add) }
        all.forEach { if (picked.size < n) picked.add(it) }
        return picked.take(n)
    }
}
