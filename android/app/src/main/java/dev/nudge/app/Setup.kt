package dev.nudge.app

import android.content.Context
import android.content.SharedPreferences
import android.graphics.*
import android.location.Location
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZonedDateTime

/** What the rider chose. Kept on this phone only, and sent to Nudge. */
object Setup {
    const val CALLS = 0
    const val ROAD = 1
    const val TRAFFIC = 2
    const val BATTERY = 3
    private lateinit var saved: SharedPreferences
    @Volatile var dial = intArrayOf(Look.NEXT, Look.MAP, Look.TRIP); private set
    @Volatile var dark = false; private set
    @Volatile var picture = ByteArray(12000); private set
    @Volatile private var alertsOff = 0

    fun open(c: Context) {
        if (::saved.isInitialized) return
        saved = c.applicationContext.getSharedPreferences("nudge", Context.MODE_PRIVATE)
        dial = Look.dial(saved.getString("dial", null))
        alertsOff = saved.getInt("alertsOff", 0)
        GuideService.roadAhead = saved.getBoolean("roadAhead", false)
        picture = draw()
        look(null)
    }

    /** The one Nudge that belongs to this phone. */
    val nudge: String? get() = saved.getString("nudge", null)
    val nudgeName get() = saved.getString("nudgeName", "Nudge")!!
    fun paired(address: String, name: String) = saved.edit().putString("nudge", address).putString("nudgeName", name).apply()
    fun rename(name: String) = saved.edit().putString("nudgeName", name).apply()
    fun forget() = saved.edit().remove("nudge").remove("nudgeName").apply()

    var pressIsNext: Boolean
        get() = saved.getBoolean("pressIsNext", false)
        set(v) = saved.edit().putBoolean("pressIsNext", v).apply()
    var roadAhead: Boolean
        get() = GuideService.roadAhead
        set(v) { GuideService.roadAhead = v; saved.edit().putBoolean("roadAhead", v).apply() }
    var bicycle: Boolean
        get() = saved.getBoolean("bicycle", false)
        set(v) = saved.edit().putBoolean("bicycle", v).apply()
    var lockScreen: Boolean
        get() = saved.getBoolean("lockScreen", true)
        set(v) = saved.edit().putBoolean("lockScreen", v).apply()
    val name get() = saved.getString("name", "")!!
    val phone get() = saved.getString("phone", "")!!
    val emoji get() = saved.getString("emoji", "")!!.split(' ').filter { it.isNotEmpty() }

    fun order(d: IntArray) { dial = d; saved.edit().putString("dial", d.joinToString(",")).apply() }

    fun owner(name: String, phone: String, emoji: List<String>) {
        saved.edit().putString("name", name).putString("phone", phone).putString("emoji", emoji.joinToString(" ")).apply()
        picture = draw()
    }

    fun wants(alert: Int) = alertsOff shr alert and 1 == 0
    fun want(alert: Int, on: Boolean) {
        alertsOff = if (on) alertsOff and (1 shl alert).inv() else alertsOff or (1 shl alert)
        saved.edit().putInt("alertsOff", alertsOff).apply()
    }

    /** Is it dark outside? True if that has changed. Without a place, dark is from 18:30 to 6:15. */
    fun look(at: Location?): Boolean {
        val sun = if (at == null) doubleArrayOf(375.0, 1110.0)
            else RouteCheck.sun(at.latitude, at.longitude, LocalDate.now(), ZonedDateTime.now().offset.totalSeconds / 60) ?: return false
        val now = LocalTime.now().let { it.hour * 60 + it.minute }
        val d = now < sun[0] || now >= sun[1]
        return (d != dark).also { dark = d }
    }

    fun packet(seq: Int): ByteArray = Packet.settings(seq, dial, pressIsNext, lockScreen, dark)

    /** The lock screen: up to 3 emoji, the name in one or two lines, and the phone number. */
    private fun draw(): ByteArray {
        val b = Bitmap.createBitmap(Look.W, Look.H, Bitmap.Config.ARGB_8888)
        val c = Canvas(b)
        val p = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.WHITE }
        val wide = 212f
        val e = emoji
        if (e.isNotEmpty()) {
            p.textSize = floatArrayOf(0f, 120f, 96f, 66f)[e.size]
            val slot = 224f / e.size
            val m = p.fontMetrics
            e.forEachIndexed { i, g ->
                val w = p.measureText(g)
                c.save()
                c.translate(8 + i * slot, 90f)
                if (w > slot) c.scale(slot / w, slot / w)
                c.drawText(g, 0f, -(m.ascent + m.descent) / 2, p)
                c.restore()
            }
        }
        p.typeface = Typeface.create(Typeface.DEFAULT, Typeface.BOLD)
        var size = 46f
        var lines = listOf<String>()
        while (size > 18) {
            p.textSize = size
            val l = mutableListOf<String>()
            for (w in name.trim().split(Regex("\\s+")).filter { it.isNotEmpty() }) {
                if (l.isNotEmpty() && p.measureText(l.last() + " " + w) <= wide) l[l.size - 1] = l.last() + " " + w else l += w
            }
            lines = l
            if (l.size < 3 && l.all { p.measureText(it) <= wide }) break
            size -= 2
        }
        var y = if (e.isEmpty()) 120f else 212f
        for (l in lines.take(3)) { c.drawText(l, 14f, y, p); y += size * 1.08f }
        if (phone.isNotBlank()) {
            y = maxOf(y + 14, 300f)
            p.typeface = Typeface.create("sans-serif-medium", Typeface.NORMAL)
            p.textSize = 20f
            c.drawText("If found, call", 14f, y, p)
            p.typeface = Typeface.create(Typeface.DEFAULT, Typeface.BOLD)
            p.textSize = 34f
            while (p.measureText(phone.trim()) > wide && p.textSize > 14) p.textSize -= 1
            c.drawText(phone.trim(), 14f, y + 36, p)
        }
        val px = IntArray(Look.W * Look.H)
        b.getPixels(px, 0, Look.W, 0, 0, Look.W, Look.H)
        b.recycle()
        return Look.dots(px, if (e.isEmpty()) 0 else 170)
    }
}
