package tech.velthon.home

import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.net.Uri
import android.os.Build
import android.provider.MediaStore
import android.provider.Settings
import android.provider.Telephony
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.core.graphics.drawable.toBitmap
import tech.velthon.home.ui.VIcon as I

/** [vicon]: the VELTHON icon for this app, if we have one. [mono]: [icon] is a one-colour shape to tint cream. */
data class AppEntry(
    val label: String,
    val component: ComponentName,
    val icon: ImageBitmap,
    val vicon: tech.velthon.home.ui.VIcon? = null,
    val mono: Boolean = false,
    val clone: Boolean = false,
    val user: android.os.UserHandle? = null,
)

object Apps {
    /** All launchable apps, alphabetical, without VELTHON Home itself. */
    /** Labels VELTHON replaces with its own app: the phone's versions are hidden from Home. */
    private val replaced = setOf("phone", "contacts", "messages", "messaging", "calculator", "notes", "settings", "clock", "gallery", "camera", "photos", "file manager", "files", "music", "recorder", "sound recorder", "calendar", "weather", "browser", "mi browser")

    private fun velthonIcon(label: String, pkg: String): tech.velthon.home.ui.VIcon? {
        val l = label.lowercase()
        return when {
            pkg == "com.android.vending" -> I.Store
            "camera" in l -> I.Camera
            "gallery" in l || "photos" in l -> I.Gallery
            "clock" in l || "alarm" in l -> I.Clock
            "calendar" in l -> I.Calendar
            "weather" in l -> I.Weather
            "music" in l || "spotify" in l -> I.Music
            "file" in l -> I.Files
            "note" in l || "keep" in l -> I.Notes
            "mail" in l -> I.Mail
            "chrome" in l || "browser" in l -> I.Browser
            "maps" in l -> I.Location
            "recorder" in l -> I.Record
            "youtube" in l || "video" in l -> I.Play
            "contact" in l -> I.Contacts
            "message" in l -> I.Messages
            "phone" in l || "dialer" in l -> I.Phone
            "calculator" in l -> I.Calc
            "setting" in l -> I.Settings
            "security" in l || "cleaner" in l -> I.Battery
            "search" in l || "google" == l -> I.Search
            else -> null
        }
    }

    /** All launchable apps, alphabetical, in VELTHON style. */
    fun load(ctx: Context): List<AppEntry> {
        val pm = ctx.packageManager
        val main = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
        return pm.queryIntentActivities(main, 0)
            .filter { it.activityInfo.name != MainActivity::class.java.name }
            .mapNotNull {
                val pkg = it.activityInfo.packageName
                val label = it.loadLabel(pm).toString()
                val ours = pkg == ctx.packageName
                if (!ours && label.lowercase() in replaced) return@mapNotNull null
                val d = runCatching { it.loadIcon(pm) }.getOrNull()
                var mono = false
                val bmp = runCatching {
                    val m = if (Build.VERSION.SDK_INT >= 33 && d is android.graphics.drawable.AdaptiveIconDrawable) d.monochrome else null
                    if (m != null) { mono = true; m.toBitmap(160, 160, Bitmap.Config.ARGB_8888) }
                    else d!!.toBitmap(144, 144, Bitmap.Config.ARGB_8888)
                }.getOrElse { Bitmap.createBitmap(1, 1, Bitmap.Config.ARGB_8888) }
                AppEntry(label, ComponentName(pkg, it.activityInfo.name), bmp.asImageBitmap(), velthonIcon(label, pkg), mono)
            }
            .plus(loadClones(ctx))
            .sortedBy { it.label.lowercase() }
    }

    /** Apps copied into VELTHON's second space (see [Clones]). */
    private fun loadClones(ctx: Context): List<AppEntry> {
        val la = ctx.getSystemService(android.content.pm.LauncherApps::class.java) ?: return emptyList()
        return Clones.profiles(ctx).flatMap { user ->
            runCatching { la.getActivityList(null, user) }.getOrDefault(emptyList())
                .filter { it.componentName.packageName != ctx.packageName }
                .map { info ->
                    val label = info.label.toString()
                    val d = runCatching { info.getIcon(0) }.getOrNull()
                    var mono = false
                    val bmp = runCatching {
                        val m = if (Build.VERSION.SDK_INT >= 33 && d is android.graphics.drawable.AdaptiveIconDrawable) d.monochrome else null
                        if (m != null) { mono = true; m.toBitmap(160, 160, Bitmap.Config.ARGB_8888) } else d!!.toBitmap(144, 144, Bitmap.Config.ARGB_8888)
                    }.getOrElse { Bitmap.createBitmap(1, 1, Bitmap.Config.ARGB_8888) }
                    AppEntry(label, info.componentName, bmp.asImageBitmap(), velthonIcon(label, info.componentName.packageName), mono, clone = true, user = user)
                }
        }
    }

    fun launch(ctx: Context, app: AppEntry): Boolean {
        if (app.user != null) return runCatching {
            ctx.getSystemService(android.content.pm.LauncherApps::class.java).startMainActivity(app.component, app.user, null, null); true
        }.getOrDefault(false)
        return startMain(ctx, app)
    }

    private fun startMain(ctx: Context, app: AppEntry) = start(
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
            "camera" -> return start(ctx, Intent(ctx, tech.velthon.home.media.CameraActivity::class.java))
            "gallery" -> return start(ctx, Intent(ctx, tech.velthon.home.media.GalleryActivity::class.java))
            "browser" -> return start(ctx, Intent(ctx, tech.velthon.home.apps.BrowserActivity::class.java))
            "music" -> return start(ctx, Intent(ctx, tech.velthon.home.media.MusicActivity::class.java))
            "files" -> return start(ctx, Intent(ctx, tech.velthon.home.apps.FilesActivity::class.java))
            "calendar" -> return start(ctx, Intent(ctx, tech.velthon.home.apps.CalendarActivity::class.java))
            "weather" -> return start(ctx, Intent(ctx, tech.velthon.home.apps.WeatherActivity::class.java))
            "recorder" -> return start(ctx, Intent(ctx, tech.velthon.home.media.RecorderActivity::class.java))
            "clock" -> return start(ctx, Intent(ctx, tech.velthon.home.clock.ClockActivity::class.java))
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
