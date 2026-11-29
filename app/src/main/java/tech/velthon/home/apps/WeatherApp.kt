package tech.velthon.home.apps

import android.content.Context
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONObject
import tech.velthon.home.R
import tech.velthon.home.Weather
import tech.velthon.home.WeatherNow
import tech.velthon.home.ui.V
import java.net.HttpURLConnection
import java.net.URL
import java.time.LocalDate
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter
import java.time.format.TextStyle
import java.util.Locale

data class Hour(val time: LocalDateTime, val temp: Int, val code: Int, val rain: Int)
data class Day(val date: LocalDate, val hi: Int, val lo: Int, val code: Int, val rain: Int, val sunrise: String, val sunset: String)
data class Forecast(val city: String, val now: Int, val feels: Int, val code: Int, val day: Boolean, val humidity: Int, val wind: Int, val uv: Double, val hours: List<Hour>, val days: List<Day>)

object ForecastRepo {
    private fun get(url: String): JSONObject {
        val c = URL(url).openConnection() as HttpURLConnection
        c.connectTimeout = 9000; c.readTimeout = 9000; c.setRequestProperty("User-Agent", "VELTHON-OS")
        return c.inputStream.bufferedReader().use { JSONObject(it.readText()) }
    }

    suspend fun load(ctx: Context): Forecast? = withContext(Dispatchers.IO) {
        runCatching {
            val p = ctx.getSharedPreferences("velthon", Context.MODE_PRIVATE)
            val g = get("https://get.geojs.io/v1/ip/geo.json")
            val lat = g.optString("latitude").toDouble(); val lon = g.optString("longitude").toDouble(); val city = g.optString("city")
            val j = get(
                "https://api.open-meteo.com/v1/forecast?latitude=$lat&longitude=$lon&timezone=auto&forecast_days=7" +
                    "&current=temperature_2m,apparent_temperature,weather_code,is_day,relative_humidity_2m,wind_speed_10m,uv_index" +
                    "&hourly=temperature_2m,weather_code,precipitation_probability" +
                    "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset",
            )
            val c = j.getJSONObject("current")
            val h = j.getJSONObject("hourly"); val ht = h.getJSONArray("time")
            val nowT = LocalDateTime.now().withMinute(0).withSecond(0).withNano(0)
            val hours = (0 until ht.length()).map { i ->
                Hour(LocalDateTime.parse(ht.getString(i)), Math.round(h.getJSONArray("temperature_2m").getDouble(i)).toInt(), h.getJSONArray("weather_code").getInt(i), h.getJSONArray("precipitation_probability").optInt(i))
            }.filter { !it.time.isBefore(nowT) }.take(24)
            val d = j.getJSONObject("daily"); val dt = d.getJSONArray("time")
            val days = (0 until dt.length()).map { i ->
                Day(
                    LocalDate.parse(dt.getString(i)), Math.round(d.getJSONArray("temperature_2m_max").getDouble(i)).toInt(), Math.round(d.getJSONArray("temperature_2m_min").getDouble(i)).toInt(),
                    d.getJSONArray("weather_code").getInt(i), d.getJSONArray("precipitation_probability_max").optInt(i),
                    d.getJSONArray("sunrise").getString(i).substringAfter('T'), d.getJSONArray("sunset").getString(i).substringAfter('T'),
                )
            }
            val f = Forecast(city, Math.round(c.getDouble("temperature_2m")).toInt(), Math.round(c.getDouble("apparent_temperature")).toInt(), c.getInt("weather_code"), c.getInt("is_day") == 1,
                c.optInt("relative_humidity_2m"), Math.round(c.optDouble("wind_speed_10m")).toInt(), c.optDouble("uv_index"), hours, days)
            Weather.now.value = WeatherNow(f.now, f.code, f.day, city, System.currentTimeMillis())
            p.edit().putInt("wxT", f.now).putInt("wxC", f.code).putBoolean("wxD", f.day).putString("wxCity", city).putLong("wxAt", System.currentTimeMillis()).apply()
            f
        }.getOrNull()
    }

    fun glyph(code: Int, day: Boolean = true) = when (code) {
        0 -> if (day) "☀" else "☾"; 1, 2 -> if (day) "⛅" else "☁"; 3 -> "☁"; 45, 48 -> "≋"
        in 51..67, in 80..82 -> "☂"; in 71..77, 85, 86 -> "❄"; in 95..99 -> "ϟ"; else -> "·"
    }
}

class WeatherActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        enableEdgeToEdge(); super.onCreate(savedInstanceState)
        setContent { WeatherScreen() }
    }
}

@Composable
private fun WeatherScreen() {
    val ctx = LocalContext.current
    var ver by remember { mutableIntStateOf(0) }
    val f by produceState<Forecast?>(null, ver) { value = ForecastRepo.load(ctx) }
    val sky = remember(f) { Weather.skyImage(ctx, Weather.sky(Weather.now.value)) }
    val big = remember { FontFamily(androidx.compose.ui.text.font.Font(R.font.clock_sofia)) }
    val glass = Modifier.clip(RoundedCornerShape(22.dp)).background(Color.Black.copy(alpha = .32f)).border(1.dp, Color.White.copy(alpha = .12f), RoundedCornerShape(22.dp))
    Box(Modifier.fillMaxSize().background(V.Bg)) {
        if (sky != null) Image(sky, null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
        Box(Modifier.fillMaxSize().background(Brush.verticalGradient(listOf(Color.Black.copy(alpha = .25f), Color.Black.copy(alpha = .65f)))))
        val x = f
        if (x == null) {
            Column(Modifier.align(Alignment.Center), horizontalAlignment = Alignment.CenterHorizontally) {
                Text("Getting the weather…", color = Color.White, fontFamily = V.Sans, fontSize = 16.sp)
                Text("Needs an internet connection", color = Color.White.copy(alpha = .6f), fontFamily = V.Sans, fontSize = 13.sp, modifier = Modifier.padding(top = 6.dp))
                Text("Try again", color = V.Gold, fontFamily = V.Sans, fontSize = 15.sp, modifier = Modifier.padding(top = 18.dp).clickable { ver++ }.padding(10.dp))
            }
            return@Box
        }
        Column(Modifier.fillMaxSize().systemBarsPadding().verticalScroll(rememberScrollState()).padding(18.dp)) {
            Text(x.city.ifBlank { "Your location" }, color = Color.White, fontFamily = V.Sans, fontSize = 22.sp, modifier = Modifier.padding(top = 20.dp))
            Text("${x.now}°", color = Color.White, fontFamily = big, fontSize = 120.sp, lineHeight = 120.sp)
            Text("${Weather.label(x.code)}  ·  Feels like ${x.feels}°", color = V.Gold, fontFamily = V.Sans, fontSize = 16.sp)
            x.days.firstOrNull()?.let { Text("High ${it.hi}°  Low ${it.lo}°", color = Color.White.copy(alpha = .8f), fontFamily = V.Sans, fontSize = 14.sp, modifier = Modifier.padding(top = 4.dp)) }

            Column(Modifier.padding(top = 22.dp).fillMaxWidth().then(glass).padding(vertical = 14.dp)) {
                Text("NEXT 24 HOURS", color = V.Gold, fontFamily = V.Sans, fontSize = 11.sp, letterSpacing = 1.5.sp, modifier = Modifier.padding(start = 16.dp, bottom = 10.dp))
                LazyRow(contentPadding = PaddingValues(horizontal = 10.dp)) {
                    items(x.hours) { h ->
                        Column(Modifier.width(58.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                            Text(h.time.format(DateTimeFormatter.ofPattern("ha")).lowercase(), color = Color.White.copy(alpha = .75f), fontFamily = V.Sans, fontSize = 12.sp)
                            Text(ForecastRepo.glyph(h.code, h.time.hour in 7..18), color = Color.White, fontSize = 22.sp, modifier = Modifier.padding(vertical = 6.dp))
                            Text("${h.temp}°", color = Color.White, fontFamily = V.Sans, fontSize = 16.sp)
                            if (h.rain >= 20) Text("${h.rain}%", color = Color(0xFF8AB4F8), fontFamily = V.Sans, fontSize = 11.sp)
                        }
                    }
                }
            }

            Column(Modifier.padding(top = 14.dp).fillMaxWidth().then(glass).padding(16.dp)) {
                Text("7 DAYS", color = V.Gold, fontFamily = V.Sans, fontSize = 11.sp, letterSpacing = 1.5.sp, modifier = Modifier.padding(bottom = 6.dp))
                val lo = x.days.minOf { it.lo }; val hi = x.days.maxOf { it.hi }
                x.days.forEachIndexed { i, d ->
                    Row(Modifier.fillMaxWidth().padding(vertical = 9.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text(if (i == 0) "Today" else d.date.dayOfWeek.getDisplayName(TextStyle.SHORT, Locale.getDefault()), color = Color.White, fontFamily = V.Sans, fontSize = 15.sp, modifier = Modifier.width(62.dp))
                        Text(ForecastRepo.glyph(d.code), color = Color.White, fontSize = 18.sp, modifier = Modifier.width(30.dp))
                        Text(if (d.rain >= 20) "${d.rain}%" else "", color = Color(0xFF8AB4F8), fontFamily = V.Sans, fontSize = 12.sp, modifier = Modifier.width(40.dp))
                        Text("${d.lo}°", color = Color.White.copy(alpha = .6f), fontFamily = V.Sans, fontSize = 15.sp, modifier = Modifier.width(36.dp))
                        // temperature range bar
                        Box(Modifier.weight(1f).height(5.dp).clip(RoundedCornerShape(3.dp)).background(Color.White.copy(alpha = .15f))) {
                            val span = (hi - lo).coerceAtLeast(1).toFloat()
                            Box(Modifier.fillMaxHeight().fillMaxWidth((d.hi - lo) / span).padding(start = ((d.lo - lo) / span * 200).dp.coerceAtMost(200.dp)).clip(RoundedCornerShape(3.dp)).background(Brush.horizontalGradient(listOf(Color(0xFF8AB4F8), V.Gold))))
                        }
                        Text("${d.hi}°", color = Color.White, fontFamily = V.Sans, fontSize = 15.sp, modifier = Modifier.padding(start = 10.dp))
                    }
                }
            }

            Row(Modifier.padding(top = 14.dp).fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                listOf("HUMIDITY" to "${x.humidity}%", "WIND" to "${x.wind} km/h", "UV" to "%.0f".format(x.uv)).forEach { (k, v) ->
                    Column(Modifier.weight(1f).then(glass).padding(14.dp)) {
                        Text(k, color = V.Gold, fontFamily = V.Sans, fontSize = 10.sp, letterSpacing = 1.2.sp)
                        Text(v, color = Color.White, fontFamily = V.Sans, fontSize = 20.sp, modifier = Modifier.padding(top = 6.dp))
                    }
                }
            }
            x.days.firstOrNull()?.let { d ->
                Row(Modifier.padding(top = 10.dp).fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                    listOf("SUNRISE" to d.sunrise, "SUNSET" to d.sunset).forEach { (k, v) ->
                        Column(Modifier.weight(1f).then(glass).padding(14.dp)) {
                            Text(k, color = V.Gold, fontFamily = V.Sans, fontSize = 10.sp, letterSpacing = 1.2.sp)
                            Text(v, color = Color.White, fontFamily = V.Sans, fontSize = 20.sp, modifier = Modifier.padding(top = 6.dp))
                        }
                    }
                }
            }
            Text("Weather data: Open-Meteo", color = Color.White.copy(alpha = .4f), fontFamily = V.Sans, fontSize = 11.sp, modifier = Modifier.padding(top = 18.dp, bottom = 30.dp))
        }
    }
}
