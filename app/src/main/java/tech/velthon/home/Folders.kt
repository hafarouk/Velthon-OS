package tech.velthon.home

import android.content.Context
import android.content.pm.ApplicationInfo
import tech.velthon.home.ui.VIcon

/** Automatic app folders. The same classification is used everywhere in VELTHON. */
enum class Folder(val title: String, val icon: VIcon) {
    Velthon("VELTHON", VIcon.Spaces),
    Communication("Communication", VIcon.Messages),
    Social("Social", VIcon.Contacts),
    Media("Music & Video", VIcon.Music),
    Photos("Photos & Camera", VIcon.Camera),
    Productivity("Productivity", VIcon.Notes),
    Finance("Finance", VIcon.Battery),
    Shopping("Shopping", VIcon.Store),
    Health("Health", VIcon.Add),
    Travel("Travel & Maps", VIcon.Location),
    Games("Games", VIcon.Play),
    Google("Google", VIcon.Search),
    Tools("Tools & System", VIcon.Settings),
}

object Folders {
    private val rules: List<Pair<Folder, List<String>>> = listOf(
        Folder.Communication to listOf("whatsapp", "telegram", "signal", "messenger", "fongo", "viber", "skype", "teams", "zoom", "discord", "botim", "imo", "line", "wechat", "outlook", "gmail", "mail", "meet", "duo"),
        Folder.Social to listOf("facebook", "instagram", "tiktok", "twitter", "x.android", "snapchat", "reddit", "linkedin", "pinterest", "threads", "tumblr", "life360", "find my", "family"),
        Folder.Finance to listOf("bank", "rbc", "td ", "tdct", "scotia", "bmo", "cibc", "tangerine", "desjardins", "paypal", "wallet", "pay", "wealthsimple", "questrade", "crypto", "coinbase", "credit", "budget", "interac"),
        Folder.Shopping to listOf("amazon", "shop", "walmart", "costco", "ebay", "temu", "aliexpress", "shein", "kijiji", "marketplace", "flipp", "ikea", "best buy", "canadian tire"),
        Folder.Health to listOf("dexcom", "libre", "health", "fit", "medical", "pharma", "doctor", "clinic", "mychart", "glucose", "insulin", "sleep", "meditation", "calm"),
        Folder.Travel to listOf("maps", "waze", "uber", "lyft", "airbnb", "booking", "expedia", "air", "transit", "presto", "go transit", "hotel", "trip", "flight"),
        Folder.Media to listOf("youtube", "netflix", "spotify", "music", "prime video", "disney", "crave", "podcast", "radio", "player", "tv", "video", "audible", "bible"),
        Folder.Photos to listOf("camera", "gallery", "photos", "lens", "snapseed", "picsart", "canva", "capcut", "editor", "scanner"),
        Folder.Productivity to listOf("docs", "sheets", "slides", "drive", "office", "word", "excel", "powerpoint", "onenote", "notion", "calendar", "notes", "keep", "todo", "tasks", "claude", "chatgpt", "gemini", "copilot", "github", "adobe", "pdf", "dropbox"),
        Folder.Tools to listOf("settings", "clock", "calculator", "file", "recorder", "compass", "security", "cleaner", "backup", "flashlight", "weather", "download", "remote", "updater", "feedback", "theme", "launcher", "sim toolkit", "phone", "contacts", "messages"),
    )

    fun of(ctx: Context, app: AppEntry): Folder {
        val pkg = app.component.packageName
        val l = app.label.lowercase()
        if (pkg == ctx.packageName) return Folder.Velthon
        rules.firstOrNull { (_, words) -> words.any { it in l || it.replace(" ", "") in pkg } }?.let { return it.first }
        val cat = runCatching { ctx.packageManager.getApplicationInfo(pkg, 0).category }.getOrDefault(-1)
        when (cat) {
            ApplicationInfo.CATEGORY_GAME -> return Folder.Games
            ApplicationInfo.CATEGORY_AUDIO, ApplicationInfo.CATEGORY_VIDEO, ApplicationInfo.CATEGORY_NEWS -> return Folder.Media
            ApplicationInfo.CATEGORY_IMAGE -> return Folder.Photos
            ApplicationInfo.CATEGORY_SOCIAL -> return Folder.Social
            ApplicationInfo.CATEGORY_MAPS -> return Folder.Travel
            ApplicationInfo.CATEGORY_PRODUCTIVITY -> return Folder.Productivity
        }
        if (pkg.startsWith("com.google.")) return Folder.Google
        if (pkg.startsWith("com.miui") || pkg.startsWith("com.xiaomi") || pkg.startsWith("com.android") || pkg.startsWith("com.mi.")) return Folder.Tools
        return Folder.Tools
    }

    fun group(ctx: Context, apps: List<AppEntry>): List<Pair<Folder, List<AppEntry>>> =
        apps.groupBy { of(ctx, it) }.toList().sortedBy { it.first.ordinal }
}
