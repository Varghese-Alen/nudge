package dev.nudge.app

import android.Manifest
import android.annotation.SuppressLint
import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.icu.lang.UCharacter
import android.icu.lang.UProperty
import android.icu.text.BreakIterator
import android.location.Geocoder
import android.location.Location
import android.net.Uri
import android.os.*
import android.text.Editable
import android.text.InputFilter
import android.text.InputType
import android.text.TextWatcher
import android.view.Gravity
import android.view.View
import android.view.ViewGroup.LayoutParams.MATCH_PARENT
import android.view.ViewGroup.LayoutParams.WRAP_CONTENT
import android.widget.*
import com.google.android.libraries.navigation.*
import java.net.HttpURLConnection
import java.net.URL
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZonedDateTime
import kotlin.concurrent.thread

/** The app: where to go, and how Nudge looks and behaves. Pages are built in code, one at a time. */
@SuppressLint("SetTextI18n")
class MainActivity : Activity() {
    private enum class Page { HOME, DIAL, ALERTS, LOCK, DEVICE, TEST }
    private var page = Page.HOME
    private var navigator: Navigator? = null
    private var place: Place? = null
    private var pretend = false
    private var riding = false
    private var note = ""
    private var signs = ""
    private var after: (() -> Unit)? = null  // what to do once permission is given
    private var chosen = 0                   // the screen chosen on the Dial page
    private var typedPlace = ""
    private var numbers: TextView? = null
    private var top: TextView? = null
    private var drawn = ""
    private lateinit var scroll: ScrollView
    private val ui = Handler(Looper.getMainLooper())
    private val onMove = object : RoadSnappedLocationProvider.LocationListener {
        override fun onLocationChanged(l: Location) { GuideService.moved(l) }
    }
    private val onArrival = Navigator.ArrivalListener { if (it.isFinalDestination) end(Packet.ARRIVED) }

    private val night get() = resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK == Configuration.UI_MODE_NIGHT_YES
    private val ink get() = if (night) 0xfff1f2f2.toInt() else 0xff111213.toInt()
    private val back get() = if (night) Color.BLACK else 0xfff0f0f1.toInt()
    private val card get() = if (night) 0xff1b1d1e.toInt() else Color.WHITE
    private val mute get() = if (night) 0xffa3a7aa.toInt() else 0xff5b5f63.toInt()
    private val soft get() = if (night) 0xff303335.toInt() else 0xffdfe1e2.toInt()
    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    override fun onCreate(b: Bundle?) {
        setTheme(if (night) android.R.style.Theme_DeviceDefault_NoActionBar else android.R.style.Theme_DeviceDefault_Light_NoActionBar)
        super.onCreate(b)
        Setup.open(this)
        @Suppress("DEPRECATION")
        if (!night) window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR or View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR
        scroll = ScrollView(this).apply { fitsSystemWindows = true; isFillViewport = true; setBackgroundColor(back) }
        setContentView(scroll)
        show()
        if (b == null) { shared(intent); test(intent) }
        if (allowed()) connect()  // our own Nudge connects by itself
    }

    override fun onNewIntent(i: Intent) { super.onNewIntent(i); shared(i); test(i) }
    override fun onStart() { super.onStart(); if (Setup.nudge == null && !GuideService.open && allowed()) connect() }
    override fun onStop() { if (Setup.nudge == null && Stats.picking.isEmpty()) disconnect(); super.onStop() }  // nothing to search for
    override fun onResume() { super.onResume(); tick() }

    /** Test builds have a second icon that opens this page. */
    private fun test(i: Intent?) { if (i?.component?.className?.endsWith("DeskTest") == true) open(Page.TEST) }
    private fun allowed() = needed().all { checkSelfPermission(it) == PackageManager.PERMISSION_GRANTED }
    override fun onPause() { ui.removeCallbacksAndMessages(null); GuideService.picture(); if (page == Page.DEVICE) GuideService.rename(Setup.nudgeName); super.onPause() }
    @Deprecated("Deprecated in Java")
    override fun onBackPressed() { if (page == Page.HOME) @Suppress("DEPRECATION") super.onBackPressed() else open(Page.HOME) }

    override fun onDestroy() {
        if (isFinishing) {
            end(Packet.STOPPED)
            navigator?.removeArrivalListener(onArrival)
            if (navigator != null) NavigationApi.getRoadSnappedLocationProvider(application)?.removeLocationListener(onMove)
            navigator?.cleanup()
            disconnect()
        }
        super.onDestroy()
    }

    // ---------- a place shared from Google Maps ----------
    private fun shared(i: Intent?) {
        if (i?.action != Intent.ACTION_SEND) return
        val text = i.getStringExtra(Intent.EXTRA_TEXT) ?: return
        val link = Place.link(text)
        val title = Place.title(text)
        if (link == null) { say("Share a place from Google Maps"); return }
        say("Finding the place")
        thread {
            val found = runCatching { follow(link, title) }.getOrNull()
            runOnUiThread {
                if (isDestroyed) return@runOnUiThread
                if (found == null) say("Could not read this place. Drop a pin in Google Maps and share that")
                else if (riding) AlertDialog.Builder(this).setTitle("Go to ${found.name}?")
                    .setPositiveButton("Yes") { _, _ -> end(Packet.STOPPED); arrive(found) }.setNegativeButton("No", null).show()
                else arrive(found)
            }
        }
    }

    private fun arrive(p: Place) { place = p; page = Page.HOME; show() }

    /** Google's short link leads to a long one with the place in it. Only Google's own addresses are opened. */
    private fun follow(first: String, title: String): Place? {
        var link: String? = first
        var words: String? = null
        for (hop in 0..5) {
            val now = link ?: break
            Place.find(now, title)?.let { return it }
            words = Place.words(now) ?: words
            val c = URL(now).openConnection() as HttpURLConnection
            c.instanceFollowRedirects = false
            c.connectTimeout = 8000
            c.readTimeout = 8000
            val to = try { if (c.responseCode in 300..399) c.getHeaderField("Location") else null } finally { c.disconnect() }
            if (to != null) { Place.find(to, title)?.let { return it }; words = Place.words(to) ?: words }
            link = Place.link(to)
        }
        // some links have only a name and an address: the phone looks it up, and the rider sees the address before starting
        val at = words?.let { @Suppress("DEPRECATION") Geocoder(this).getFromLocationName(it, 1) }?.firstOrNull() ?: return null
        return Place.of(words.split(",")[0] + "\n" + (at.getAddressLine(0) ?: ""), at.latitude, at.longitude)
    }

    // ---------- building blocks ----------
    private fun shape(colour: Int, radius: Int = 18) = GradientDrawable().apply { cornerRadius = dp(radius).toFloat(); setColor(colour) }
    private fun words(t: String, size: Float, strong: Boolean = false, colour: Int = ink) = TextView(this).apply {
        text = t; textSize = size; setTextColor(colour)
        if (strong) typeface = Typeface.create("sans-serif-medium", Typeface.BOLD)
    }
    private fun card() = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; background = shape(card); setPadding(dp(18), dp(16), dp(18), dp(16)) }
    private fun LinearLayout.gap(v: View, top: Int = 12, h: Int = WRAP_CONTENT) = addView(v, LinearLayout.LayoutParams(MATCH_PARENT, h).apply { topMargin = dp(top) })
    private fun LinearLayout.title(t: String) = gap(words(t, 14f, true, mute).apply { setPadding(dp(6), 0, 0, 0); if (Build.VERSION.SDK_INT >= 28) isAccessibilityHeading = true }, 18)

    private fun button(t: String, main: Boolean = false, on: Boolean = true, tap: () -> Unit) = words(t, 17f, true, if (main) back else ink).apply {
        gravity = Gravity.CENTER; background = shape(if (main) ink else soft); minHeight = dp(54); isEnabled = on; alpha = if (on) 1f else .4f
        setOnClickListener { tap() }
        accessibilityDelegate = asButton
    }
    private val asButton = object : View.AccessibilityDelegate() {
        override fun onInitializeAccessibilityNodeInfo(v: View, i: android.view.accessibility.AccessibilityNodeInfo) { super.onInitializeAccessibilityNodeInfo(v, i); i.className = Button::class.java.name }
    }

    private fun list(vararg rows: View) = LinearLayout(this).apply {
        orientation = LinearLayout.VERTICAL; background = shape(card); clipToOutline = true
        rows.forEachIndexed { i, v ->
            if (i > 0) addView(View(context).apply { setBackgroundColor(soft) }, LinearLayout.LayoutParams(MATCH_PARENT, dp(1)))
            addView(v, LinearLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        }
    }
    private fun row(t: String, value: String = "", tap: () -> Unit) = LinearLayout(this).apply {
        gravity = Gravity.CENTER_VERTICAL; minimumHeight = dp(54); setPadding(dp(18), 0, dp(16), 0)
        addView(words(t, 17f), LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        addView(words("$value  \u203A", 17f, false, mute))
        setOnClickListener { tap() }
    }
    private fun toggle(t: String, on: Boolean, change: (Boolean) -> Unit) = Switch(this).apply {
        text = t; textSize = 17f; setTextColor(ink); minHeight = dp(54); setPadding(dp(18), 0, dp(16), 0); isChecked = on
        // black and white, not the accent colour of the phone
        fun two(yes: Int, no: Int) = android.content.res.ColorStateList(arrayOf(intArrayOf(android.R.attr.state_checked), intArrayOf()), intArrayOf(yes, no))
        thumbTintList = two(ink, if (night) 0xff8a8e91.toInt() else 0xffb4b7ba.toInt())
        trackTintList = two(mute, soft)
        setOnCheckedChangeListener { _, v -> change(v) }
    }
    private fun choice(names: List<String>, on: Int, enabled: Boolean = true, pick: (Int) -> Unit) = LinearLayout(this).apply {
        background = shape(soft, 14); setPadding(dp(3), dp(3), dp(3), dp(3)); alpha = if (enabled) 1f else .4f
        names.forEachIndexed { i, t ->
            addView(words(t, if (names.size > 4) 12f else if (names.size > 3) 14f else 16f, i == on, if (i == on) back else ink).apply {
                gravity = Gravity.CENTER; minHeight = dp(48); maxLines = 1; isSelected = i == on; isEnabled = enabled
                if (i == on) background = shape(ink, 11)
                setOnClickListener { pick(i) }
                accessibilityDelegate = asButton
            }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
        }
    }
    private fun field(label: String, value: String, type: Int, max: Int, typed: (String) -> Unit) = LinearLayout(this).apply {
        gravity = Gravity.CENTER_VERTICAL; minimumHeight = dp(54); setPadding(dp(18), 0, dp(18), 0)
        val e = EditText(context).apply {
            setText(value); textSize = 17f; setTextColor(ink); gravity = Gravity.END; background = null; inputType = type; isSingleLine = true
            contentDescription = label
            if (max > 0) filters = arrayOf(InputFilter.LengthFilter(max))
            addTextChangedListener(object : TextWatcher {
                override fun afterTextChanged(s: Editable) = typed(s.toString())
                override fun beforeTextChanged(s: CharSequence, a: Int, b: Int, c: Int) {}
                override fun onTextChanged(s: CharSequence, a: Int, b: Int, c: Int) {}
            })
        }
        addView(words(label, 17f, false, mute))
        addView(e, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
    }
    private fun lockPicture(wide: Int) = FrameLayout(this).apply {
        background = shape(0xff060605.toInt(), wide / 4).apply { setStroke(dp(2), 0xff9a9c9e.toInt()) }
        setPadding(dp(wide / 14 + 2), dp(wide / 10 + 2), dp(wide / 14 + 2), dp(wide / 10 + 2))
        addView(ImageView(context).apply { setImageBitmap(lockBitmap()); contentDescription = "Lock screen" }, FrameLayout.LayoutParams(dp(wide), dp(wide * 5 / 3)))
    }
    private fun lockBitmap(): Bitmap {
        val p = Setup.picture
        return Bitmap.createBitmap(IntArray(96000) { if (Setup.lockScreen && p[it shr 3].toInt() shr (7 - (it and 7)) and 1 == 1) 0xffdfe2d8.toInt() else 0xff060605.toInt() }, 240, 400, Bitmap.Config.ARGB_8888)
    }

    // ---------- pages ----------
    private fun open(p: Page) {
        if (page == Page.LOCK && p != Page.LOCK) GuideService.picture()
        if (page == Page.DEVICE && p != Page.DEVICE) GuideService.rename(Setup.nudgeName)
        getSystemService(android.view.inputmethod.InputMethodManager::class.java).hideSoftInputFromWindow(scroll.windowToken, 0)
        page = p
        show()
        scroll.scrollTo(0, 0)
    }

    private fun name(id: Int) = when (id) { Look.NEXT -> if (Setup.roadAhead) "Road" else "Arrow"; Look.MAP -> "Map"; Look.TRIP -> "Trip"; Look.SPEED -> "Speed"; else -> "Compass" }

    private fun choosing() = Setup.nudge == null || Stats.choose || Stats.picking.isNotEmpty()
    private fun state() = listOf(Stats.connected, Stats.hot, Stats.light, riding, GuideService.open, Setup.nudge, Stats.choose, Stats.picking, Stats.near.map { it.name + it.address }, Stats.looking, Stats.problem, Stats.software, arrival()).joinToString()

    private fun show() {
        numbers = null
        top = null
        drawn = state()
        val col = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(18), dp(12), dp(18), dp(24)) }
        if (page != Page.HOME) col.addView(words("\u2039  " + when (page) { Page.DIAL -> "Dial"; Page.ALERTS -> "Alerts"; Page.LOCK -> "Lock screen"; Page.DEVICE -> "Manage device"; else -> "Desk test" }, 21f, true).apply {
            minHeight = dp(48); gravity = Gravity.CENTER_VERTICAL; contentDescription = "Back"; setOnClickListener { open(Page.HOME) }; accessibilityDelegate = asButton
        })
        when (page) { Page.HOME -> if (choosing() && !riding) choosePage(col) else home(col); Page.DEVICE -> devicePage(col); Page.DIAL -> dialPage(col); Page.ALERTS -> alertPage(col); Page.LOCK -> lockPage(col); Page.TEST -> testPage(col) }
        val y = scroll.scrollY
        scroll.removeAllViews()
        scroll.addView(col, FrameLayout.LayoutParams(MATCH_PARENT, WRAP_CONTENT))
        scroll.post { scroll.scrollTo(0, y) }
    }

    /** Until a Nudge belongs to this phone, there is only this page. */
    private fun choosePage(c: LinearLayout) {
        c.gravity = Gravity.CENTER
        val found = Stats.near
        val picking = Stats.picking
        c.addView(Picture(this, if (picking.isEmpty() && found.isEmpty()) Picture.DOTS else Picture.LIGHTS, ink), LinearLayout.LayoutParams(MATCH_PARENT, dp(164)))
        fun big(t: String) = c.gap(words(t, 30f, true).apply { gravity = Gravity.CENTER }, 22)
        fun small(t: String) = c.gap(words(t, 17f, false, mute).apply { gravity = Gravity.CENTER }, 6)
        if (picking.isNotEmpty()) { big("Type the code on $picking"); small("Your phone asks for it"); return }
        if (found.isEmpty()) { big("Hold the dial"); small("10 seconds, until the lights blink") }
        else {
            big("Choose your Nudge")
            c.gap(list(*found.map { n -> row(n.name, "Connect") { GuideService.pick(n); show() } }.toTypedArray()), 22)
        }
        if (Stats.problem.isNotEmpty()) small(Stats.problem)
        if (!Stats.looking) c.gap(button("Find my Nudge", true) { go { if (GuideService.open) GuideService.find() else connect() } }, 22)
    }

    /** When we get there, or nothing. */
    private fun arrival(): String {
        val s = if (riding) navigator?.currentTimeAndDistance?.seconds ?: return "" else return ""
        val t = LocalTime.now().plusSeconds(s.toLong())
        return "Arrive " + android.text.format.DateFormat.getTimeFormat(this).format(java.util.Date.from(t.atDate(LocalDate.now()).atZone(java.time.ZoneId.systemDefault()).toInstant()))
    }

    private fun tile(art: View, wide: Int, t: String, value: String, tap: () -> Unit) = card().apply {
        minimumHeight = dp(136)
        addView(art, LinearLayout.LayoutParams(wide, dp(52)))
        addView(Space(context), LinearLayout.LayoutParams(0, 0, 1f))  // a plain View here would fill the whole page
        addView(words(t, 17f, true).apply { setPadding(0, dp(12), 0, 0) })
        addView(words(value, 14f, false, mute).apply { maxLines = 1; ellipsize = android.text.TextUtils.TruncateAt.END })
        contentDescription = "$t, $value"
        accessibilityDelegate = asButton
        setOnClickListener { tap() }
    }
    private fun LinearLayout.pair(a: View, b: View, top: Int = 12) = gap(LinearLayout(context).apply {
        addView(a, LinearLayout.LayoutParams(0, MATCH_PARENT, 1f).apply { marginEnd = dp(6) })
        addView(b, LinearLayout.LayoutParams(0, MATCH_PARENT, 1f).apply { marginStart = dp(6) })
    }, top)

    private fun home(c: LinearLayout) {
        c.addView(LinearLayout(this).apply {
            gravity = Gravity.CENTER_VERTICAL
            addView(words("Nudge", 32f, true), LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            this@MainActivity.top = words(Stats.link, 15f, false, mute).also { addView(it) }
        })
        if (Stats.hot > 0) c.gap(card().apply {
            orientation = LinearLayout.HORIZONTAL; gravity = Gravity.CENTER_VERTICAL
            addView(Picture(context, Picture.HOT, ink), LinearLayout.LayoutParams(dp(40), dp(40)))
            addView(LinearLayout(context).apply {
                orientation = LinearLayout.VERTICAL; setPadding(dp(14), 0, 0, 0)
                addView(words(if (Stats.hot == 2) "Nudge is too hot" else "Nudge is hot", 17f, true))
                addView(words("Move to shade", 14f, false, mute))
            })
        }, 14)
        // the ride, always in white on dark
        val white = Color.WHITE
        val hero = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(dp(20), dp(18), dp(20), dp(20)); background = shape(if (night) 0xff1f2223.toInt() else 0xff111213.toInt(), 24) }
        fun strong(t: String, tap: () -> Unit) = button(t, tap = tap).apply { background = shape(white); setTextColor(0xff111213.toInt()) }
        val p = place
        if (riding && p != null) {
            hero.addView(words(p.name.lines()[0], 25f, true, white))
            arrival().let { if (it.isNotEmpty()) hero.gap(words(it, 16f, false, 0xffb9bdc0.toInt()), 4) }
            hero.gap(strong("Stop") { end(Packet.STOPPED) }, 16)
        } else if (p != null) {
            hero.addView(words(p.name, 23f, true, white))
            hero.gap(LinearLayout(this).apply {
                background = shape(0xff303335.toInt(), 14); setPadding(dp(3), dp(3), dp(3), dp(3))
                listOf("Scooter", "Bicycle").forEachIndexed { i, t ->
                    val on = Setup.bicycle == (i == 1)
                    addView(words(t, 16f, on, if (on) 0xff111213.toInt() else white).apply {
                        gravity = Gravity.CENTER; minHeight = dp(48); isSelected = on
                        if (on) background = shape(white, 11)
                        setOnClickListener { Setup.bicycle = i == 1; show() }
                        accessibilityDelegate = asButton
                    }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
                }
            }, 14)
            hero.gap(strong("Start") { go { connect(); begin() } })
            hero.gap(words("Another place", 16f, true, 0xffb9bdc0.toInt()).apply { gravity = Gravity.CENTER; minHeight = dp(48); accessibilityDelegate = asButton; setOnClickListener { maps() } }, 4)
        } else {
            hero.addView(words("Where to?", 25f, true, white))
            hero.gap(strong("Choose in Google Maps") { maps() }, 14)
            hero.gap(words("Tap Share, then Nudge", 15f, false, 0xffb9bdc0.toInt()).apply { gravity = Gravity.CENTER }, 10)
        }
        c.gap(hero, 14)
        if (signs.isNotEmpty()) c.gap(words(signs, 20f).apply { setPadding(dp(6), 0, dp(6), 0) })
        if (note.isNotEmpty()) c.gap(words(note, 15f, false, mute).apply { setPadding(dp(6), 0, dp(6), 0) })
        val off = (0..3).count { !Setup.wants(it) }
        c.pair(tile(Picture(this, Picture.KNOB, ink), dp(44), "Dial", Setup.dial.joinToString { name(it) }) { chosen = 0; open(Page.DIAL) },
            tile(LinearLayout(this).apply { addView(lockPicture(24)) }, WRAP_CONTENT, "Lock screen", if (!Setup.lockScreen) "Off" else Setup.name.ifBlank { "No name" }) { open(Page.LOCK) })
        c.pair(tile(Picture(this, Picture.BELL, ink), dp(44), "Alerts", if (off == 0) "All on" else if (off == 4) "Off" else "${4 - off} on") { open(Page.ALERTS) },
            tile(Picture(this, Picture.NUDGE, ink), dp(28), "Manage device", Setup.nudgeName) { open(Page.DEVICE) })
        c.title("Light")
        c.gap(choice(listOf("Auto", "Off", "Low", "High"), if (Stats.connected) Stats.light else -1, Stats.connected) { Stats.light = it; GuideService.act(Packet.LIGHT, it); show() }, 6)
        c.gap(button("Turn off", on = Stats.connected) { GuideService.act(Packet.OFF, 0); say("Press the dial to turn it on") }, 18)
        c.gap(words("Directions: Google Maps", 13f, false, mute).apply { gravity = Gravity.CENTER }, 12)
    }

    private fun disconnect() { stopService(Intent(this, GuideService::class.java)) }

    private fun devicePage(c: LinearLayout) {
        c.gap(card().apply {
            addView(LinearLayout(context).apply {
                gravity = Gravity.CENTER_VERTICAL
                addView(Picture(context, Picture.NUDGE, ink), LinearLayout.LayoutParams(dp(38), dp(72)))
                addView(LinearLayout(context).apply {
                    orientation = LinearLayout.VERTICAL; setPadding(dp(16), 0, 0, 0)
                    this@MainActivity.top = words(Stats.link, 18f, true).also { addView(it) }
                    addView(words("Only this phone can connect", 15f, false, mute))
                }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            })
            gap(button(if (GuideService.open) "Disconnect" else "Reconnect", on = !riding) {
                if (GuideService.open) disconnect() else go { connect() }
                ui.postDelayed(::show, 200)
            }, 14)
        })
        c.gap(list(field("Name", Setup.nudgeName, InputType.TYPE_CLASS_TEXT, 12) { t -> Packet.name(0, t)?.let { Setup.rename(String(it, 4, it.size - 4, Charsets.US_ASCII)) } }.also { it.getChildAt(1).isEnabled = Stats.connected }))
        if (Stats.software.isNotEmpty()) c.gap(list(LinearLayout(this).apply {
            gravity = Gravity.CENTER_VERTICAL; minimumHeight = dp(54); setPadding(dp(18), 0, dp(18), 0)
            addView(words("Software", 17f, false, mute), LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f))
            addView(words(Stats.software, 17f))
        }))
        c.gap(button("Reset Nudge", on = Stats.connected && !riding) {
            AlertDialog.Builder(this).setTitle("Reset Nudge?").setNegativeButton("Cancel", null)
                .setPositiveButton("Reset") { _, _ -> page = Page.HOME; GuideService.act(Packet.RESET, 0) }.show()
        }, 28)
        if (!Stats.connected && !riding) c.gap(button("Pair another Nudge") {
            AlertDialog.Builder(this).setTitle("Forget this Nudge and pair another?").setNegativeButton("Cancel", null)
                .setPositiveButton("Pair another") { _, _ -> page = Page.HOME; GuideService.replace(); if (!GuideService.open) go { connect() }; show() }.show()
        })
    }

    private fun dialPage(c: LinearLayout) {
        val dial = Setup.dial
        chosen = chosen.coerceIn(0, dial.size - 1)
        fun set(d: List<Int>, at: Int) { Setup.order(d.toIntArray()); chosen = at; GuideService.settings(); GuideService.act(Packet.SHOW, at); show() }
        val left = (Look.MAP..Look.COMPASS).filter { it !in dial }
        fun add(id: Int) = set(dial.toMutableList().apply { add(chosen + 1, id) }, chosen + 1)
        c.gap(DialView(this, dial.map(::name), chosen, ink, back, card, { chosen = it; GuideService.act(Packet.SHOW, it); show() }) { a, b ->
            set(dial.toMutableList().apply { this[a] = dial[b]; this[b] = dial[a] }, b)
        }, 4)
        c.gap(LinearLayout(this).apply {
            addView(button("Remove", on = chosen > 0) { set(dial.filterIndexed { i, _ -> i != chosen }, chosen - 1) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f).apply { marginEnd = dp(5) })
            addView(button("Add", on = left.isNotEmpty()) { add(left[0]) }, LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f).apply { marginStart = dp(5) })
        })
        if (left.isNotEmpty()) c.gap(LinearLayout(this).apply {
            left.forEach { id ->
                addView(words(name(id), 14f, true).apply { gravity = Gravity.CENTER; background = shape(card, 14); minHeight = dp(48); setOnClickListener { add(id) }; accessibilityDelegate = asButton },
                    LinearLayout.LayoutParams(0, WRAP_CONTENT, 1f).apply { marginStart = dp(3); marginEnd = dp(3) })
            }
        }, 9)
        c.title("First screen")
        c.gap(choice(listOf("Arrow", "Road ahead"), if (Setup.roadAhead) 1 else 0) { Setup.roadAhead = it == 1; show() }, 6)
        c.title("Press")
        c.gap(choice(listOf("Light", "Next screen"), if (Setup.pressIsNext) 1 else 0) { Setup.pressIsNext = it == 1; GuideService.settings(); show() }, 6)
    }

    private fun alertPage(c: LinearLayout) = c.gap(list(*listOf("Calls", "Road notes", "Traffic", "Phone battery").mapIndexed { i, t ->
        toggle(t, Setup.wants(i)) {
            Setup.want(i, it)
            if (it && i == Setup.CALLS && checkSelfPermission(Manifest.permission.READ_PHONE_STATE) != PackageManager.PERMISSION_GRANTED)
                requestPermissions(arrayOf(Manifest.permission.READ_PHONE_STATE), 2)
        }
    }.toTypedArray()))

    private fun lockPage(c: LinearLayout) {
        var name = Setup.name
        var phone = Setup.phone
        var emoji = Setup.emoji
        val big = lockPicture(108)
        c.addView(big, LinearLayout.LayoutParams(WRAP_CONTENT, WRAP_CONTENT).apply { gravity = Gravity.CENTER_HORIZONTAL; topMargin = dp(6) })
        val grid = GridLayout(this).apply { columnCount = 6 }
        fun save() {
            Setup.owner(name, phone, emoji)
            (big.getChildAt(0) as ImageView).setImageBitmap(lockBitmap())
            for (i in 0 until grid.childCount) grid.getChildAt(i).let { v ->
                val on = (v as TextView).text.toString() in emoji
                v.isSelected = on
                v.background = shape(card, 14).apply { if (on) setStroke(dp(3), ink) }
            }
        }
        c.gap(list(field("Name", name, InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_CAP_WORDS, 32) { name = it; save() },
            field("Phone", phone, InputType.TYPE_CLASS_PHONE, 17) { phone = it; save() }))
        c.title("Emoji")
        EMOJI.forEach { e ->
            grid.addView(words(e, 25f).apply {
                gravity = Gravity.CENTER; minHeight = dp(48)
                setOnClickListener { emoji = if (e in emoji) emoji - e else (emoji + e).takeLast(3); save() }
            }, GridLayout.LayoutParams(GridLayout.spec(GridLayout.UNDEFINED), GridLayout.spec(GridLayout.UNDEFINED, 1f)).apply { width = 0; setMargins(dp(3), dp(3), dp(3), dp(3)) })
        }
        c.gap(grid, 6)
        c.gap(list(field("Other emoji", "", InputType.TYPE_CLASS_TEXT, 0) { t -> emojiIn(t).let { if (it.isNotEmpty()) { emoji = it; save() } } }))
        c.gap(list(toggle("Show when off", Setup.lockScreen) { Setup.lockScreen = it; GuideService.settings(); save() }))
        save()
    }

    /** Up to 3 emoji out of what was typed. Letters and numbers are left out. */
    private fun emojiIn(t: String): List<String> {
        val b = BreakIterator.getCharacterInstance().apply { setText(t) }
        val out = mutableListOf<String>()
        var from = b.first()
        var to = b.next()
        while (to != BreakIterator.DONE) {
            val g = t.substring(from, to)
            if (g.codePointAt(0) > 0x2000 && UCharacter.hasBinaryProperty(g.codePointAt(0), UProperty.EMOJI)) out += g
            from = to
            to = b.next()
        }
        return out.take(3)
    }

    /** For testing on a desk: a typed place, a pretend ride, every alert, and the numbers. */
    private fun testPage(c: LinearLayout) {
        c.gap(list(field("Latitude, longitude", typedPlace, InputType.TYPE_CLASS_TEXT, 60) { typedPlace = it }, toggle("Pretend ride, 3 times speed", pretend) { pretend = it }))
        c.gap(button("Use this place") {
            val p = Place.find(typedPlace, "")
            if (p == null) say("Type a place like 9.9312, 76.2673") else if (riding) say("Stop the ride first") else { place = p; open(Page.HOME) }
        })
        c.title("Try an alert")
        c.gap(list(row("Service road") { GuideService.alert(Setup.ROAD, Packet.SERVICE_ROAD, "Service road", "Keep left") },
            row("Slow traffic") { GuideService.alert(Setup.TRAFFIC, Packet.SLOW, "Slow", "1.5 km ahead") },
            row("Incoming call") { GuideService.alert(Setup.CALLS, Packet.CALL, "Anna", "Incoming") },
            row("Outgoing call") { GuideService.alert(Setup.CALLS, Packet.CALL_OUT, "Anna", "Outgoing") },
            row("Phone battery") { GuideService.alert(Setup.BATTERY, Packet.PHONE_BATTERY, "12%", "Phone battery") }), 6)
        c.title("Numbers")
        numbers = words("", 15f).also { it.background = shape(card); it.setPadding(dp(18), dp(14), dp(18), dp(14)); c.gap(it, 6) }
    }

    private fun tick() {
        top?.text = Stats.link
        // not while typing or dragging: those pages change only when the rider changes them
        if ((page == Page.HOME || page == Page.DEVICE && currentFocus !is EditText) && drawn != state()) show()
        val min = if (Stats.startedAt > 0) (SystemClock.elapsedRealtime() - Stats.startedAt) / 60000 else 0
        numbers?.text = """
            Nudge: ${Stats.link}
            Guidance: ${Stats.guidance}
            ${Stats.instruction}

            Minutes since start: $min
            Updates from Google: ${Stats.updates}, with the phone locked: ${Stats.lockedUpdates}
            Longest gap: ${Stats.longestGapMs / 1000.0} s, locked: ${Stats.longestLockedGapMs / 1000.0} s
            Messages sent to Nudge: ${Stats.sent}

            Steps: ${Stats.steps}
            Mention a service road: ${Stats.serviceRoad}
            Mention a flyover: ${Stats.flyover}
        """.trimIndent()
        ui.postDelayed(::tick, 500)
    }

    private fun maps() {
        try { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse("https://www.google.com/maps")).setPackage("com.google.android.apps.maps")) }
        catch (e: android.content.ActivityNotFoundException) { say("Install Google Maps first") }
    }

    private fun go(then: () -> Unit) { after = then; if (ready()) { after = null; then() } }

    private fun needed(): MutableList<String> {
        val need = mutableListOf(Manifest.permission.ACCESS_FINE_LOCATION)
        if (Build.VERSION.SDK_INT >= 31) need += listOf(Manifest.permission.BLUETOOTH_SCAN, Manifest.permission.BLUETOOTH_CONNECT)
        return need
    }

    private fun ready(): Boolean {
        val need = needed()
        val missing = need.filter { checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED }
        if (missing.isEmpty()) return true
        if (Setup.wants(Setup.CALLS)) need += Manifest.permission.READ_PHONE_STATE  // only for the call alert; Nudge works without it
        if (Build.VERSION.SDK_INT >= 33) need += Manifest.permission.POST_NOTIFICATIONS
        requestPermissions(need.toTypedArray(), 1)
        return false
    }

    override fun onRequestPermissionsResult(code: Int, asked: Array<out String>, answers: IntArray) {
        super.onRequestPermissionsResult(code, asked, answers)
        val next = after
        after = null
        if (code == 2) { if (GuideService.open) connect(); return }
        if (asked.indices.any { answers[it] != PackageManager.PERMISSION_GRANTED && asked[it] != Manifest.permission.READ_PHONE_STATE &&
                asked[it] != Manifest.permission.POST_NOTIFICATIONS && asked[it] != Manifest.permission.ACCESS_COARSE_LOCATION }) say("Nudge needs Bluetooth and precise location")
        else next?.invoke()
    }

    private fun connect() { startForegroundService(Intent(this, GuideService::class.java)) }

    private fun begin() {
        val p = place ?: return
        // Nudge needs the radio more than tunnel beacons do
        NavigationApi.setBluetoothLocationSnappingEnabled(false)
        NavigationApi.getNavigator(this, object : NavigationApi.NavigatorListener {  // shows Google's terms the first time
            override fun onNavigatorReady(n: Navigator) { route(n, p, Setup.bicycle, false) }
            override fun onError(code: Int) {
                say(when (code) {
                    NavigationApi.ErrorCode.NOT_AUTHORIZED -> "Google refused the key. Check that the Navigation SDK is switched on for it"
                    NavigationApi.ErrorCode.TERMS_NOT_ACCEPTED -> "Google's terms were not accepted"
                    NavigationApi.ErrorCode.NETWORK_ERROR -> "No internet"
                    NavigationApi.ErrorCode.LOCATION_PERMISSION_MISSING -> "Location is not allowed"
                    else -> "Google navigation error $code"
                })
            }
        })
    }

    /** Google has no cycling routes in some countries, India among them. There, [backup] asks for a scooter route without highways. */
    private fun route(n: Navigator, p: Place, cycling: Boolean, backup: Boolean) {
        if (navigator !== n) {
            navigator = n
            n.addArrivalListener(onArrival)
            NavigationApi.getRoadSnappedLocationProvider(application)?.addLocationListener(onMove)
        }
        n.setAudioGuidanceSettings(AudioGuidanceSettings.builder()
            .setGuidanceMode(AudioGuidanceSettings.GuidanceMode.SILENT).setVibrationEnabled(false).build())
        val to = Waypoint.builder().setLatLng(p.lat, p.lng).setTitle(p.name).build()
        n.setDestination(to, RoutingOptions()
            .travelMode(if (cycling && !backup) RoutingOptions.TravelMode.CYCLING else RoutingOptions.TravelMode.TWO_WHEELER)
            .avoidHighways(backup)) { route ->
            if (cycling && !backup && route.routeStatus == Navigator.RouteStatus.NO_ROUTE_FOUND) { route(n, p, true, true); return@setDestination }
            if (route.routeStatus != Navigator.RouteStatus.OK) { say("No route: ${route.routeStatus}"); return@setDestination }
            Stats.reset()
            GuideService.bicycle = cycling
            GuideService.goal = p
            note = if (!cycling) "" else if (backup) "Google has no cycling route here. This is a scooter route that avoids highways. It does not know cycle lanes, and some roads may not suit a bicycle."
                else "Google's cycling directions are in beta. Take care: streets may be missing or not suit a bicycle."
            val path = n.currentRouteSegment?.latLngs.orEmpty()
            val seconds = n.currentTimeAndDistance?.seconds?.toDouble() ?: -1.0
            val now = LocalTime.now().let { it.hour * 60 + it.minute }
            val trip = RouteCheck.trip(GuideService.roads(this), DoubleArray(path.size) { path[it].latitude }, DoubleArray(path.size) { path[it].longitude },
                LocalDate.now(), ZonedDateTime.now().offset.totalSeconds / 60)
            GuideService.trip = trip
            signs = trip.words(seconds, now)
            show()
            val no = trip.refused()
            if (no == null) { guide(n); return@setDestination }
            AlertDialog.Builder(this).setTitle(no).setCancelable(false)
                .setPositiveButton("Do not ride") { _, _ -> n.clearDestinations(); signs = ""; note = ""; show() }
                .setNegativeButton("Start anyway") { _, _ -> guide(n) }.show()
        }
    }

    private fun guide(n: Navigator) {
        riding = true
        page = Page.HOME
        show()
        GuideService.arrived = false
        GuideService.navigator = n
        n.unregisterServiceForNavUpdates()
        val options = NavigationUpdatesOptions.builder().setNumNextStepsToPreview(Int.MAX_VALUE)  // all steps, to find the main road
            .setGeneratedStepImagesType(NavigationUpdatesOptions.GeneratedStepImagesType.NONE).build()
        if (!n.registerServiceForNavUpdates(packageName, GuideService::class.java.name, options)) say("Google's feed did not start")
        n.startGuidance()
        if (pretend) n.simulator.simulateLocationsAlongExistingRoute(SimulationOptions().speedMultiplier(3f))
    }

    private fun end(state: Int) {
        riding = false; signs = ""; note = ""
        GuideService.navigator = null
        navigator?.run {
            simulator.unsetUserLocation()
            stopGuidance()
            unregisterServiceForNavUpdates()
            clearDestinations()
        }
        GuideService.ended(state)
        if (!isFinishing) show()
    }

    private fun say(t: String) = Toast.makeText(this, t, Toast.LENGTH_LONG).show()

    private companion object {
        val EMOJI = listOf("\uD83D\uDE00", "\uD83D\uDE0E", "\uD83E\uDD70", "\uD83D\uDC31", "\uD83D\uDC36", "\uD83D\uDC18",
            "\uD83D\uDEB2", "\uD83D\uDEF5", "\uD83C\uDFCD\uFE0F", "\u2615", "\uD83C\uDF3B", "\u2B50")
    }
}
