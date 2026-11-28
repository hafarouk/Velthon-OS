package tech.velthon.home

import android.content.Context
import android.graphics.BitmapFactory
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.util.Calendar

data class WeatherNow(val tempC: Int, val code: Int, val day: Boolean, val city: String, val at: Long)

/** Weather from Open-Meteo (no account needed); location from the network, so no location permission. */
object Weather {
    val now = mutableStateOf<WeatherNow?>(null)

    private fun get(url: String): JSONObject {
        val c = URL(url).openConnection() as HttpURLConnection
        c.connectTimeout = 8000; c.readTimeout = 8000
        c.setRequestProperty("User-Agent", "VELTHON-OS")
        return c.inputStream.bufferedReader().use { JSONObject(it.readText()) }
    }

    fun cached(ctx: Context): WeatherNow? {
        val p = ctx.getSharedPreferences("velthon", Context.MODE_PRIVATE)
        if (!p.contains("wxAt")) return null
        return WeatherNow(p.getInt("wxT", 0), p.getInt("wxC", 0), p.getBoolean("wxD", true), p.getString("wxCity", "") ?: "", p.getLong("wxAt", 0))
    }

    /** Refreshes at most every 30 minutes. */
    suspend fun refresh(ctx: Context) {
        val c = cached(ctx)
        if (now.value == null) now.value = c
        if (c != null && System.currentTimeMillis() - c.at < 30 * 60_000) return
        val w = withContext(Dispatchers.IO) {
            runCatching {
                val g = get("https://get.geojs.io/v1/ip/geo.json")
                val lat = g.optString("latitude").toDouble()
                val lon = g.optString("longitude").toDouble()
                val city = g.optString("city")
                val j = get("https://api.open-meteo.com/v1/forecast?latitude=$lat&longitude=$lon&current=temperature_2m,weather_code,is_day&timezone=auto")
                val cur = j.getJSONObject("current")
                WeatherNow(Math.round(cur.getDouble("temperature_2m")).toInt(), cur.getInt("weather_code"), cur.getInt("is_day") == 1, city, System.currentTimeMillis())
            }.getOrNull()
        } ?: return
        ctx.getSharedPreferences("velthon", Context.MODE_PRIVATE).edit()
            .putInt("wxT", w.tempC).putInt("wxC", w.code).putBoolean("wxD", w.day).putString("wxCity", w.city).putLong("wxAt", w.at).apply()
        now.value = w
    }

    fun label(code: Int): String = when (code) {
        0 -> "Clear"; 1 -> "Mostly clear"; 2 -> "Partly cloudy"; 3 -> "Cloudy"
        45, 48 -> "Fog"
        in 51..57 -> "Drizzle"; in 61..67, in 80..82 -> "Rain"
        in 71..77, 85, 86 -> "Snow"; in 95..99 -> "Thunderstorm"
        else -> ""
    }

    /** Which sky picture fits the weather and the time of day. */
    fun sky(w: WeatherNow?): String {
        val hour = Calendar.getInstance().get(Calendar.HOUR_OF_DAY)
        val day = w?.day ?: (hour in 7..18)
        val code = w?.code ?: 1
        return when {
            code in 95..99 -> "storm"
            code in 71..77 || code == 85 || code == 86 -> "snow"
            code in 51..67 || code in 80..82 -> "rain"
            code == 45 || code == 48 -> "fog"
            !day && code >= 2 -> "night_cloudy"
            !day -> "night"
            code == 3 -> "cloudy"
            code == 2 -> "partly"
            else -> "sunny"
        }
    }

    private val skies = HashMap<String, ImageBitmap>()
    fun skyImage(ctx: Context, name: String): ImageBitmap? = skies[name] ?: runCatching {
        ctx.assets.open("sky/$name.jpg").use { BitmapFactory.decodeStream(it) }.asImageBitmap()
    }.getOrNull()?.also { skies[name] = it }
}

data class Verse(val text: String, val ref: String)

/** One Bible verse per day (the same list as V Launcher). */
object Verses {
    private var list: JSONArray? = null
    fun enabled(ctx: Context) = ctx.getSharedPreferences("velthon", Context.MODE_PRIVATE).getBoolean("verse", true)
    fun setEnabled(ctx: Context, on: Boolean) = ctx.getSharedPreferences("velthon", Context.MODE_PRIVATE).edit().putBoolean("verse", on).apply()

    fun today(ctx: Context): Verse? = runCatching {
        val a = list ?: JSONArray(ctx.assets.open("bible_verses.json").bufferedReader().use { it.readText() }).also { list = it }
        val day = Calendar.getInstance().get(Calendar.DAY_OF_YEAR) + Calendar.getInstance().get(Calendar.YEAR) * 7
        val o = a.getJSONObject(day % a.length())
        Verse(o.optString("en"), o.optString("ref_en", o.optString("ref")))
    }.getOrNull()
}
