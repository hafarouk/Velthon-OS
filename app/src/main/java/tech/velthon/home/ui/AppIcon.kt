package tech.velthon.home.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.ColorMatrix
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import tech.velthon.home.AppEntry

/** Every app drawn the VELTHON way: a theme tile with a line icon, a one-colour shape, or a toned-down original. */
@Composable
fun AppIcon(app: AppEntry, size: Dp = 56.dp, modifier: Modifier = Modifier) {
    val shape = RoundedCornerShape(size * 0.3f)
    Box(
        modifier.size(size).clip(shape).background(if (V.theme.light) V.Tile else androidx.compose.ui.graphics.Color(0xFF0B0B0B)).border(1.dp, V.Gold.copy(alpha = .5f), shape),
        contentAlignment = Alignment.Center,
    ) {
        when {
            app.vicon != null -> VelthonIcon(app.vicon, size * 0.5f, line = V.Gold, accent = V.Gold)
            app.mono -> Image(app.icon, app.label, Modifier.size(size * 0.9f), colorFilter = ColorFilter.tint(V.Gold))
            else -> Image(
                app.icon, app.label, Modifier.size(size * 0.62f).clip(RoundedCornerShape(size * 0.16f)),
                colorFilter = ColorFilter.colorMatrix(ColorMatrix().apply { setToSaturation(0.15f) }),
                alpha = 0.92f,
            )
        }
    }
}
