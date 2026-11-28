package tech.velthon.home.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import kotlinx.coroutines.delay
import java.text.SimpleDateFormat
import java.util.Calendar
import java.util.Date
import java.util.Locale

enum class Space(
    val title: String,
    val greeting: String,
    val why: String,
    val wanted: List<Array<String>>,
) {
    Morning("Morning", "Good morning", "Chosen by time · morning", listOf(arrayOf("weather"), arrayOf("calendar"), arrayOf("music", "spotify"), arrayOf("maps"))),
    Work("Work", "Focus time", "Chosen by time · working hours", listOf(arrayOf("gmail", "mail"), arrayOf("calendar"), arrayOf("files", "file manager"), arrayOf("notes", "keep"))),
    Home("Home", "Welcome home", "Chosen by time · evening", listOf(arrayOf("youtube"), arrayOf("gallery", "photos"), arrayOf("games"), arrayOf("music", "spotify"))),
    Night("Night", "Wind down", "Chosen by time · after 22:00", listOf(arrayOf("clock"), arrayOf("music", "spotify"), arrayOf("notes", "keep"), arrayOf("settings")));

    companion object {
        fun forHour(h: Int): Space = when (h) {
            in 5..8 -> Morning
            in 9..16 -> Work
            in 17..21 -> Home
            else -> Night
        }
    }
}

class Now(val millis: Long) {
    private val cal = Calendar.getInstance().apply { timeInMillis = millis }
    val hour = cal.get(Calendar.HOUR_OF_DAY)
    val minute = millis / 60_000
    val time: String = SimpleDateFormat("h:mm", Locale.getDefault()).format(Date(millis))
    val dateLong: String = SimpleDateFormat("EEEE · MMMM d", Locale.getDefault()).format(Date(millis))
    val dateShort: String = SimpleDateFormat("EEE d MMM", Locale.getDefault()).format(Date(millis))
}

/** The current time, refreshed every few seconds. */
@Composable
fun rememberNow(): Now {
    var t by remember { mutableLongStateOf(System.currentTimeMillis()) }
    LaunchedEffect(Unit) {
        while (true) {
            delay(5_000)
            t = System.currentTimeMillis()
        }
    }
    return remember(t / 60_000) { Now(t) }
}
