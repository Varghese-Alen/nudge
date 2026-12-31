package dev.nudge.app

import android.annotation.SuppressLint
import android.content.Context
import android.graphics.*
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.widget.TextView
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.sin

/** The dial with its screens around it. Tap a screen to choose it, drag one onto another to swap them. The first one is fixed. */
@SuppressLint("ViewConstructor")
class DialView(context: Context, names: List<String>, private val chosen: Int, private val ink: Int, private val back: Int, private val card: Int,
               private val pick: (Int) -> Unit, private val swap: (Int, Int) -> Unit) : ViewGroup(context) {
    private val d = resources.displayMetrics.density
    private val angles = Look.angles(names.size)
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private var over = -1

    init {
        setWillNotDraw(false)
        names.forEachIndexed { i, t ->
            addView(TextView(context).apply {
                text = t
                textSize = 14f
                typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
                gravity = android.view.Gravity.CENTER
                minHeight = (48 * d).toInt()
                setPadding((13 * d).toInt(), 0, (13 * d).toInt(), 0)
                isSelected = i == chosen
                setOnClickListener { pick(i) }
                drag(this, i)
            })
        }
        colour()
    }

    private fun colour() = (0 until childCount).forEach { i ->
        val v = getChildAt(i) as TextView
        val on = i == chosen
        v.setTextColor(if (on) back else ink)
        v.background = android.graphics.drawable.GradientDrawable().apply {
            cornerRadius = 14 * d
            setColor(if (on) ink else card)
            if (i == over) setStroke((3 * d).toInt(), ink)
        }
    }

    @SuppressLint("ClickableViewAccessibility")
    private fun drag(v: View, i: Int) {
        var x = 0f
        var y = 0f
        var moved = false
        v.setOnTouchListener { _, e ->
            when (e.actionMasked) {
                MotionEvent.ACTION_DOWN -> { x = e.rawX; y = e.rawY; moved = false; parent.requestDisallowInterceptTouchEvent(true) }
                MotionEvent.ACTION_MOVE -> if (i > 0 && (moved || hypot(e.rawX - x, e.rawY - y) > 8 * d)) {
                    moved = true
                    v.elevation = 8 * d
                    v.translationX = e.rawX - x
                    v.translationY = e.rawY - y
                    val near = (1 until childCount).filter { it != i }.minByOrNull { away(v, getChildAt(it)) }
                    val now = if (near != null && away(v, getChildAt(near)) < 48 * d) near else -1
                    if (now != over) { over = now; colour() }
                }
                MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> {
                    val to = over
                    over = -1
                    v.translationX = 0f; v.translationY = 0f; v.elevation = 0f
                    colour()
                    if (e.actionMasked == MotionEvent.ACTION_UP) { if (!moved) v.performClick() else if (to > 0) swap(i, to) }
                }
            }
            true
        }
    }

    private fun away(a: View, b: View) = hypot(a.x + a.width / 2 - b.x - b.width / 2, a.y + a.height / 2 - b.y - b.height / 2)

    override fun onMeasure(w: Int, h: Int) {
        measureChildren(MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED), MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED))
        setMeasuredDimension(MeasureSpec.getSize(w), (190 * d).toInt())
    }

    override fun onLayout(changed: Boolean, l: Int, t: Int, r: Int, b: Int) {
        for (i in 0 until childCount) {
            val v = getChildAt(i)
            val k = angles[i] / 30 + 2
            val cx = width * floatArrayOf(.15f, .25f, .5f, .75f, .85f)[k]
            val cy = d * floatArrayOf(118f, 64f, 24f, 64f, 118f)[k]
            val x = (cx - v.measuredWidth / 2).coerceIn(0f, maxOf(0f, width.toFloat() - v.measuredWidth))
            v.layout(x.toInt(), (cy - v.measuredHeight / 2).toInt(), x.toInt() + v.measuredWidth, (cy + v.measuredHeight / 2).toInt())
        }
    }

    override fun onDraw(c: Canvas) {
        val x = width / 2f
        val y = 134 * d
        val p = Path()
        for (j in 0..160) {
            val a = j / 80.0 * Math.PI
            val r = (47.7 - 2.7 * cos(a * 6)) * d
            if (j == 0) p.moveTo(x + (cos(a) * r).toFloat(), y + (sin(a) * r).toFloat()) else p.lineTo(x + (cos(a) * r).toFloat(), y + (sin(a) * r).toFloat())
        }
        paint.color = ink
        c.drawPath(p, paint)
        val a = Math.toRadians(angles[chosen].toDouble())
        paint.color = 0xffd0202c.toInt()
        c.drawCircle(x + (sin(a) * 27 * d).toFloat(), y - (cos(a) * 27 * d).toFloat(), 6 * d, paint)
    }
}
