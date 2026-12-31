package dev.nudge.app

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.*
import android.view.View
import kotlin.math.cos
import kotlin.math.min
import kotlin.math.sin

/** Small drawings in one colour: Nudge itself, its dial and a bell. */
@SuppressLint("ViewConstructor")
class Picture(context: Context, private val what: Int, private val ink: Int) : View(context) {
    private val p = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = ink; strokeCap = Paint.Cap.ROUND; strokeJoin = Paint.Join.ROUND }

    override fun onDraw(c: Canvas) {
        val w = if (what == KNOB || what == BELL || what == HOT) 24f else 47f
        val h = if (what == KNOB || what == BELL || what == HOT) 24f else 90f
        val k = min(width / w, height / h)
        c.translate((width - w * k) / 2, (height - h * k) / 2)
        c.scale(k, k)
        when (what) {
            KNOB -> {
                val edge = Path()
                for (j in 0..160) {
                    val a = j / 80.0 * Math.PI
                    val d = 11.5 * (.946 - .054 * cos(a * 6))
                    val x = (12 + cos(a) * d).toFloat()
                    val y = (12 + sin(a) * d).toFloat()
                    if (j == 0) edge.moveTo(x, y) else edge.lineTo(x, y)
                }
                p.style = Paint.Style.FILL
                c.drawPath(edge, p)
                p.color = 0xffd0202c.toInt()
                c.drawCircle(8.5f, 8.5f, 1.8f, p)
                p.color = ink
            }
            HOT -> {  // the thermometer of Nudge's own screen
                p.style = Paint.Style.STROKE; p.strokeWidth = 2f
                c.drawPath(Path().apply { moveTo(6.5f, 13.4f); lineTo(6.5f, 5.5f); arcTo(RectF(6.5f, 2.5f, 12.5f, 8.5f), 180f, 180f); lineTo(12.5f, 13.4f); arcTo(RectF(4.5f, 12f, 14.5f, 22f), -53f, 286f); close() }, p)
                c.drawLine(9.5f, 8f, 9.5f, 17f, p)
                for (y in listOf(4f, 8f, 12f)) c.drawLine(17f, y, 20f, y, p)
                p.style = Paint.Style.FILL
                c.drawCircle(9.5f, 17f, 2f, p)
            }
            BELL -> {
                p.style = Paint.Style.STROKE; p.strokeWidth = 2f
                c.drawPath(Path().apply {
                    moveTo(5.5f, 16.5f); lineTo(5.5f, 11f); arcTo(RectF(5.5f, 4.5f, 18.5f, 17.5f), 180f, 180f); lineTo(18.5f, 16.5f); lineTo(20f, 18.5f); lineTo(4f, 18.5f); close()
                    moveTo(10f, 21.5f); lineTo(14f, 21.5f)
                }, p)
            }
            else -> {
                p.style = Paint.Style.STROKE; p.strokeWidth = 2f
                c.drawRoundRect(1f, 1f, 46f, 89f, 10f, 10f, p)
                p.style = Paint.Style.FILL
                c.drawCircle(23.5f, 73f, 7.5f, p)
                if (what != NUDGE) for (i in 0 until 12) {
                    val a = i * Math.PI / 6
                    p.alpha = if (what == LIGHTS) 255 else 90
                    c.drawCircle((23.5 + 12 * sin(a)).toFloat(), (73 - 12 * cos(a)).toFloat(), 1f, p)
                    p.alpha = 255
                }
            }
        }
    }

    companion object { const val NUDGE = 0; const val DOTS = 1; const val LIGHTS = 2; const val KNOB = 3; const val BELL = 4; const val HOT = 5 }
}
