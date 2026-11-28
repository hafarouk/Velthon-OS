package tech.velthon.home.ui

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import tech.velthon.home.R

object V {
    val Gold = Color(0xFFF8C400)
    val Ink = Color(0xFF0B0B0B)
    val Cream = Color(0xFFF4EFE2)
    val Muted = Color(0xFFBDB6A6)
    val Dim = Color(0xFF8F897B)
    val Tile = Color(0xFF141414)
    val Card = Color(0x0FF4EFE2)
    val CardEdge = Color(0x12F4EFE2)
    val GoldEdge = Color(0x2EF8C400)

    val Sans = FontFamily(
        Font(R.font.velthon_sans, FontWeight.Normal),
        Font(R.font.velthon_sans_medium, FontWeight.Medium),
    )
}
