package tech.velthon.home.ui

import android.content.Context
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import tech.velthon.home.R

/** One VELTHON look. Every screen reads its colours from the active theme. */
data class VTheme(
    val id: String,
    val name: String,
    val light: Boolean,
    val bg: Color,
    val surface: Color,
    val surface2: Color,
    val panel: Color,
    val bubble: Color,
    val text: Color,
    val muted: Color,
    val dim: Color,
    val card: Color,
    val cardEdge: Color,
    val accent: Color,
    val accentEdge: Color,
    val onAccent: Color,
)

object Themes {
    val GoldNight = VTheme(
        "night", "Gold Night", false,
        bg = Color(0xFF000000), surface = Color(0xFF141413), surface2 = Color(0xFF2A2925), panel = Color(0xFF0F0F0E), bubble = Color(0xFF1B1A17),
        text = Color(0xFFF4EFE2), muted = Color(0xFFBDB6A6), dim = Color(0xFF8F897B),
        card = Color(0x0FF4EFE2), cardEdge = Color(0x14F4EFE2),
        accent = Color(0xFFF8C400), accentEdge = Color(0x40F8C400), onAccent = Color(0xFF0B0B0B),
    )
    val IvoryLight = VTheme(
        "ivory", "Ivory Light", true,
        bg = Color(0xFFFFFFFF), surface = Color(0xFFF3F1EC), surface2 = Color(0xFFE6E2D8), panel = Color(0xFFFAF9F6), bubble = Color(0xFFEFECE4),
        text = Color(0xFF0B0B0B), muted = Color(0xFF55504A), dim = Color(0xFF7D776C),
        card = Color(0x0D0B0B0B), cardEdge = Color(0x1A0B0B0B),
        accent = Color(0xFF9C7300), accentEdge = Color(0x4D9C7300), onAccent = Color(0xFFFFFFFF),
    )
    val Graphite = VTheme(
        "graphite", "Graphite Silver", false,
        bg = Color(0xFF0E0F11), surface = Color(0xFF1A1C20), surface2 = Color(0xFF2A2D33), panel = Color(0xFF15171A), bubble = Color(0xFF202328),
        text = Color(0xFFEDEFF2), muted = Color(0xFFA9AEB6), dim = Color(0xFF7C828C),
        card = Color(0x0FEDEFF2), cardEdge = Color(0x17EDEFF2),
        accent = Color(0xFFC9CED6), accentEdge = Color(0x40C9CED6), onAccent = Color(0xFF0E0F11),
    )
    val RoyalBlue = VTheme(
        "royal", "Royal Blue", false,
        bg = Color(0xFF050A18), surface = Color(0xFF0F1830), surface2 = Color(0xFF1C2847), panel = Color(0xFF0A1124), bubble = Color(0xFF14203D),
        text = Color(0xFFF2F4FA), muted = Color(0xFFAEB6CC), dim = Color(0xFF7D88A6),
        card = Color(0x0FF2F4FA), cardEdge = Color(0x17F2F4FA),
        accent = Color(0xFFF8C400), accentEdge = Color(0x40F8C400), onAccent = Color(0xFF050A18),
    )
    val all = listOf(GoldNight, IvoryLight, Graphite, RoyalBlue)

    fun load(ctx: Context) {
        val id = ctx.getSharedPreferences("velthon", Context.MODE_PRIVATE).getString("theme", GoldNight.id)
        V.theme = all.firstOrNull { it.id == id } ?: GoldNight
    }

    fun set(ctx: Context, t: VTheme) {
        V.theme = t
        ctx.getSharedPreferences("velthon", Context.MODE_PRIVATE).edit().putString("theme", t.id).apply()
    }
}

/** VELTHON colours and type. Names are kept from the first version; values follow the chosen theme. */
object V {
    var theme by mutableStateOf(Themes.GoldNight)

    val Bg: Color get() = theme.bg
    val Surface: Color get() = theme.surface
    val Surface2: Color get() = theme.surface2
    val Panel: Color get() = theme.panel
    val Bubble: Color get() = theme.bubble
    val Gold: Color get() = theme.accent
    val Ink: Color get() = theme.onAccent
    val Cream: Color get() = theme.text
    val Muted: Color get() = theme.muted
    val Dim: Color get() = theme.dim
    val Tile: Color get() = theme.surface
    val Card: Color get() = theme.card
    val CardEdge: Color get() = theme.cardEdge
    val GoldEdge: Color get() = theme.accentEdge

    /** Brand colours that never change (logo, boot intro). */
    val BrandGold = Color(0xFFF8C400)
    val BrandInk = Color(0xFF0B0B0B)

    val Sans = FontFamily(
        Font(R.font.velthon_sans, FontWeight.Normal),
        Font(R.font.velthon_sans_medium, FontWeight.Medium),
    )
}
