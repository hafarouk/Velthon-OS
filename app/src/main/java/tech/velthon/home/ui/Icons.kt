package tech.velthon.home.ui

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

/** VELTHON icon set: one cream line plus exactly one gold detail, on a 24 x 24 grid. */
enum class VIcon(val line: String, val accent: String) {
    Phone("M6 3h3l1.5 5-2 1.5a12 12 0 0 0 6 6l1.5-2 5 1.5v3a2 2 0 0 1-2 2A17 17 0 0 1 4 5a2 2 0 0 1 2-2z", "M15 4a5 5 0 0 1 5 5"),
    Messages("M4 5h16v11H9l-5 4z", "M8 10h8"),
    Camera("M3 8h4l2-3h6l2 3h4v11H3z", "M12 10a3 3 0 1 1 0 6a3 3 0 1 1 0-6"),
    Gallery("M4 4h16v16H4zM4 16l5-5 4 4 3-3 4 4", "M15.5 8.5h.01"),
    Browser("M12 3a9 9 0 1 1 0 18a9 9 0 1 1 0-18M3 12h18", "M12 3c3 3 3 15 0 18"),
    Store("M4 8h16l-1 12H5zM9 8a3 3 0 0 1 6 0", "M9 12l3 4 3-4"),
    Mail("M3 6h18v12H3z", "M3 6l9 7 9-7"),
    Calendar("M4 6h16v14H4zM4 10h16M8 3v4M16 3v4", "M9 14h2v2H9z"),
    Clock("M12 3a9 9 0 1 1 0 18a9 9 0 1 1 0-18", "M12 7v5l3 2"),
    Weather("M7 18a4 4 0 0 1 0-8 5 5 0 0 1 9.6-1.5A4 4 0 0 1 17 18z", "M17 4v1M21 8h-1M20 5l-.7.7"),
    Music("M9 18V5l11-2v13", "M6 21a3 3 0 1 1 0-6a3 3 0 1 1 0 6M17 19a3 3 0 1 1 0-6a3 3 0 1 1 0 6"),
    Files("M4 5h6l2 2h8v12H4z", "M4 10h16"),
    Notes("M5 3h10l4 4v14H5z", "M8 11h8M8 15h5"),
    Settings("M4 7h10M18 7h2M4 17h2M10 17h10", "M16 5v4M8 15v4"),
    Wifi("M2 9a15 15 0 0 1 20 0M5 12.5a10 10 0 0 1 14 0", "M8.5 16a5 5 0 0 1 7 0M12 19.5h.01"),
    Bluetooth("M7 7l10 10-5 4V3l5 4L7 17", "M19 12h.01"),
    Flashlight("M7 3h10l-2 6v12H9V9z", "M7 3l2 6h6"),
    Quiet("M20 14A8 8 0 0 1 10 4a8 8 0 1 0 10 10z", "M15 4h3l-3 4h3"),
    Battery("M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z", "M12 8l-2 4h4l-2 4"),
    Display("M7 3h10v18H7z", "M10 18h4"),
    Location("M12 21s-7-6.5-7-12a7 7 0 0 1 14 0c0 5.5-7 12-7 12z", "M12 7a2 2 0 1 1 0 4a2 2 0 1 1 0-4"),
    Spaces("M4 4h7v7H4zM13 13h7v7h-7zM4 13h7v7H4z", "M13 4h7v7h-7z"),
    Search("M11 4a7 7 0 1 1 0 14a7 7 0 1 1 0-14", "M16 16l4 4"),
    Play("M7 4l12 8-12 8z", "M4 4v16"),
    Mute("M9 4a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0z", "M5 11a7 7 0 0 0 14 0M12 18v3"),
    Speaker("M4 9h4l5-4v14l-5-4H4z", "M16 9a4 4 0 0 1 0 6M18.5 6.5a8 8 0 0 1 0 11"),
    Hold("M9 6v12", "M15 6v12"),
    Add("M12 5v14", "M5 12h14"),
    Keypad("M6 5h.01M12 5h.01M18 5h.01M6 11h.01M12 11h.01M18 11h.01M6 17h.01M18 17h.01", "M12 17h.01"),
    Record("M12 4a8 8 0 1 1 0 16a8 8 0 1 1 0-16", "M12 9.5a2.5 2.5 0 1 1 0 5a2.5 2.5 0 1 1 0-5"),
    Back("M15 5l-7 7 7 7", "M15 5l-7 7"),
    Send("M4 12l16-8-6 16-2-7z", "M12 13l8-9"),
    Delete("M9 5h11v14H9l-6-7z", "M12 9l5 6M17 9l-5 6"),
    Contacts("M12 4a4 4 0 1 1 0 8a4 4 0 1 1 0-8M4 21a8 8 0 0 1 16 0", "M9 21h6"),
    Recents("M12 3a9 9 0 1 1-9 9", "M12 7v5l3 2M3 4v5h5"),
    Calc("M6 3h12v18H6z", "M9 7h6M9 12h.01M12 12h.01M15 12h.01M9 16h.01M12 16h.01M15 16h.01"),
    Vault("M4 5h16v15H4zM12 9a3 3 0 1 1 0 6a3 3 0 1 1 0-6", "M12 8V7M12 17v-1"),
    Copy("M8 8h12v12H8z", "M4 16V4h12"),
    Edit("M4 20l4-1 11-11-3-3L5 16z", "M14 7l3 3"),
}

private val parsed = HashMap<String, Path>()
private fun pathOf(d: String): Path = parsed.getOrPut(d) { PathParser().parsePathString(d).toPath() }

@Composable
fun VelthonIcon(
    icon: VIcon,
    size: Dp = 24.dp,
    line: Color = V.Cream,
    accent: Color = V.Gold,
    modifier: Modifier = Modifier,
) {
    val p = remember(icon) { pathOf(icon.line) }
    val a = remember(icon) { pathOf(icon.accent) }
    Canvas(modifier.size(size)) {
        val k = this.size.width / 24f
        val st = Stroke(width = 1.7f, cap = StrokeCap.Round, join = StrokeJoin.Round)
        scale(k, k, pivot = androidx.compose.ui.geometry.Offset.Zero) {
            drawPath(p, line, style = st)
            drawPath(a, accent, style = st)
        }
    }
}
