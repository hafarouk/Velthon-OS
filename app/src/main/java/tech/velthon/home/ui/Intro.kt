package tech.velthon.home.ui

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.Easing
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathFillType
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.graphics.vector.PathParser

/**
 * VELTHON boot intro (approved "Intro B" + zoom out / zoom in to black), 8 seconds.
 * 0.0–1.1 gold line opens · 1.2–2.0 brackets rise · 1.8–2.8 V revealed top-down
 * 2.65–3.0 gold stroke · 2.8–3.3 tip drops · 3.3–3.85 VELTHON · 3.85–4.8 light sweep
 * 5.0–5.8 zoom out · 6.2–7.2 zoom into the V while the screen goes black.
 */
const val INTRO_SECONDS = 8f

private val inOut = CubicBezierEasing(.65f, 0f, .25f, 1f)
private val outSoft = CubicBezierEasing(.3f, .8f, .2f, 1f)
private val wipeE = CubicBezierEasing(.5f, 0f, .2f, 1f)
private val diveIn = CubicBezierEasing(.7f, 0f, .9f, .6f)
private val overshoot = CubicBezierEasing(.3f, 1.4f, .4f, 1f)
private val lineE = CubicBezierEasing(.6f, 0f, .2f, 1f)

private fun seg(t: Float, a: Float, b: Float, e: Easing = LinearEasing): Float =
    e.transform(((t - a) / (b - a)).coerceIn(0f, 1f))

private class LogoPart(val path: Path, val gold: Boolean)

@Composable
fun BootIntro(onFinished: () -> Unit) {
    val parts = remember {
        LogoPaths.parts.mapIndexed { i, (gold, d) ->
            val p = PathParser().parsePathString(d).toPath()
            if (i == 2) p.fillType = PathFillType.EvenOdd
            LogoPart(p, gold)
        }
    }
    val bounds = remember { parts.map { it.path.getBounds() } }
    val clock = remember { Animatable(0f) }
    LaunchedEffect(Unit) {
        clock.animateTo(INTRO_SECONDS, tween((INTRO_SECONDS * 1000).toInt(), easing = LinearEasing))
        onFinished()
    }

    Canvas(Modifier.fillMaxSize()) {
        val t = clock.value
        drawRect(Color.White)

        // logo box: 56% of the screen width, upper-middle of the screen
        val w = size.width * 0.564f
        val k = w / LogoPaths.W
        val h = LogoPaths.H * k
        val left = (size.width - w) / 2f
        val top = size.height * 0.346f

        // camera: zoom out, then dive into the V
        val cam = when {
            t < 5.0f -> 1f
            t < 5.8f -> 1f + (0.55f - 1f) * seg(t, 5f, 5.8f, inOut)
            t < 6.2f -> 0.55f
            else -> 0.55f + (9f - 0.55f) * seg(t, 6.2f, 7.2f, diveIn)
        }
        val pivot = Offset(left + 205f * k, top + 158f * k)

        withTransform({ scale(cam, cam, pivot) }) {
            // gold line under the logo
            val lineP = seg(t, 0f, 1.1f, lineE)
            val lineA = 1f - seg(t, 1.1f, 1.6f)
            if (lineA > 0f && lineP > 0f) {
                val ly = top + 356f * k
                val half = (w / 2f + 45f) * lineP
                val cx = left + w / 2f
                drawRect(
                    Brush.horizontalGradient(
                        0f to Color.Transparent, .2f to V.BrandGold, .5f to Color(0xFFFFD84D), .8f to V.BrandGold, 1f to Color.Transparent,
                        startX = cx - half, endX = cx + half,
                    ),
                    topLeft = Offset(cx - half, ly), size = Size(half * 2, 2.5f), alpha = lineA,
                )
            }

            translate(left, top) {
                scale(k, k, pivot = Offset.Zero) {
                    // brackets rise from the line
                    val bp = seg(t, 1.2f, 2.0f, outSoft)
                    if (t > 1.2f) for (i in 0..1) {
                        val b = bounds[i]
                        withTransform({ scale(1f, bp, Offset(b.center.x, b.bottom)) }) {
                            drawPath(parts[i].path, V.BrandGold)
                        }
                    }
                    // V revealed top-down
                    val vp = seg(t, 1.8f, 2.8f, wipeE)
                    if (vp > 0f) {
                        val b = bounds[2]
                        clipRect(left = b.left - 2f, top = b.top - 2f, right = b.right + 2f, bottom = b.top + b.height * vp) {
                            drawPath(parts[2].path, V.BrandInk)
                        }
                    }
                    // gold stroke
                    val sa = seg(t, 2.65f, 3.0f)
                    if (sa > 0f) drawPath(parts[3].path, V.BrandGold, alpha = sa)
                    // tip drops in
                    val tp = seg(t, 2.8f, 3.3f, overshoot)
                    if (t > 2.8f) translate(0f, -26f * (1f - tp)) {
                        drawPath(parts[4].path, V.BrandGold, alpha = seg(t, 2.8f, 3.1f))
                    }
                    // wordmark
                    val wa = seg(t, 3.3f, 3.85f)
                    if (wa > 0f) for (i in 5 until parts.size) drawPath(parts[i].path, V.BrandInk, alpha = wa)
                }
            }

            // soft gold light sweep across the logo
            val sp = seg(t, 3.85f, 4.8f, inOut)
            if (sp > 0f && sp < 1f) {
                clipRect(left, top, left + w, top + h) {
                    val x = left + w / 2f + (-260f + 520f * sp) * (w / 220f) - 40f * (w / 220f)
                    val bw = 80f * (w / 220f)
                    drawRect(
                        Brush.horizontalGradient(
                            0f to Color.Transparent, .5f to Color(0x40F8C400), 1f to Color.Transparent,
                            startX = x, endX = x + bw,
                        ),
                        topLeft = Offset(x, top), size = Size(bw, h),
                    )
                }
            }
        }

        // fade to black, ready for the lock screen
        val blackA = seg(t, 6.6f, 7.3f, CubicBezierEasing(.4f, 0f, 1f, 1f))
        if (blackA > 0f) drawRect(Color.Black, alpha = blackA)
    }
}
