package dev.nudge.app

import android.Manifest
import android.app.*
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.location.Location
import android.os.*
import android.telephony.TelephonyManager
import com.google.android.libraries.mapsplatform.turnbyturn.TurnByTurnManager
import com.google.android.libraries.mapsplatform.turnbyturn.model.NavInfo
import com.google.android.libraries.mapsplatform.turnbyturn.model.NavState
import com.google.android.libraries.navigation.Navigator
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZonedDateTime

/** Receives Google's turn-by-turn feed about once a second and passes a small message to Nudge. */
class GuideService : Service() {
    private lateinit var thread: HandlerThread
    private lateinit var messenger: Messenger
    private var seq = 0
    private var mapAt = 0L
    private var stepNumber = -1
    private var stepRoad = ""
    private var onRoad = ""  // the road you are on now: the one the last step led to
    @Volatile private var line: Array<DoubleArray>? = null  // the route: latitudes, longitudes
    private var hasSigns = false
    private val main = Handler(Looper.getMainLooper())

    override fun onCreate() {
        super.onCreate()
        Setup.open(this)
        val feed = TurnByTurnManager.createInstance()
        val power = getSystemService(PowerManager::class.java)
        thread = HandlerThread("nudge-feed").apply { start() }
        messenger = Messenger(object : Handler(thread.looper) {
            override fun handleMessage(m: Message) {
                if (m.what != TurnByTurnManager.MSG_NAV_INFO) return
                val info = feed.readNavInfoFromBundle(m.data) ?: return
                Stats.update(!power.isInteractive)
                forward(info)
            }
        })
        link = NudgeLink(this).also { it.open() }
        current = this
    }

    override fun onStartCommand(i: Intent?, flags: Int, id: Int): Int {
        getSystemService(NotificationManager::class.java)
            .createNotificationChannel(NotificationChannel("link", "Nudge connection", NotificationManager.IMPORTANCE_LOW))
        getSystemService(NotificationManager::class.java)
            .createNotificationChannel(NotificationChannel("hot", "Nudge is hot", NotificationManager.IMPORTANCE_DEFAULT))
        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val note = Notification.Builder(this, "link").setSmallIcon(android.R.drawable.ic_menu_directions)
            .setContentTitle("Nudge").setContentIntent(open).setOngoing(true).build()
        if (Build.VERSION.SDK_INT >= 29) startForeground(1, note, ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE)
        else startForeground(1, note)
        listenForCalls()
        return START_NOT_STICKY
    }

    /** Nudge is too warm, or cool again. */
    private fun tellHeat() {
        val n = getSystemService(NotificationManager::class.java)
        if (Stats.hot == 0) { n.cancel(2); return }
        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        n.notify(2, Notification.Builder(this, "hot").setSmallIcon(android.R.drawable.stat_sys_warning)
            .setContentTitle(if (Stats.hot == 2) "Nudge is too hot" else "Nudge is hot").setContentText("Move to shade").setContentIntent(open).setAutoCancel(true).build())
    }

    override fun onBind(i: Intent?): IBinder = messenger.binder

    override fun onDestroy() {
        current = null
        if (listening) unregisterReceiver(onCall)
        link?.close()
        link = null
        thread.quitSafely()
        super.onDestroy()
    }

    private var listening = false
    private var ringing = false
    private val onCall = object : BroadcastReceiver() {  // no number and no name: Android would want the call log for that
        override fun onReceive(c: Context, i: Intent) {
            val state = i.getStringExtra(TelephonyManager.EXTRA_STATE)
            if (state == TelephonyManager.EXTRA_STATE_RINGING && !ringing) alert(Setup.CALLS, Packet.CALL, "Call", "Incoming")
            if (state == TelephonyManager.EXTRA_STATE_OFFHOOK && !ringing) alert(Setup.CALLS, Packet.CALL_OUT, "Call", "Outgoing")
            ringing = state != TelephonyManager.EXTRA_STATE_IDLE
        }
    }

    private fun listenForCalls() {
        if (listening || checkSelfPermission(Manifest.permission.READ_PHONE_STATE) != PackageManager.PERMISSION_GRANTED) return
        val f = IntentFilter(TelephonyManager.ACTION_PHONE_STATE_CHANGED)
        if (Build.VERSION.SDK_INT >= 33) registerReceiver(onCall, f, RECEIVER_NOT_EXPORTED) else registerReceiver(onCall, f)
        listening = true
    }

    private fun forward(n: NavInfo) {
        val state = when (n.navState) {
            NavState.ENROUTE -> Packet.GUIDING
            NavState.REROUTING -> Packet.REROUTING
            else -> Packet.STOPPED
        }
        if (arrived) return
        Stats.guidance = when (state) { Packet.GUIDING -> "Guiding"; Packet.REROUTING -> "Finding a new route"; else -> "Stopped" }
        val step = n.currentStep
        val next = n.remainingSteps?.firstOrNull()
        if (step != null) Stats.step(step.stepNumber, step.fullInstructionText.orEmpty(), step.fullRoadName.orEmpty())
        if (n.routeChanged) { onRoad = ""; stepNumber = -1; line = null; mapAt = 0 }
        if (step != null) {
            if (stepNumber >= 0 && step.stepNumber != stepNumber) onRoad = stepRoad
            stepNumber = step.stepNumber ?: -1
            stepRoad = Packet.shortRoad(step.simpleRoadName ?: step.fullRoadName)
        }
        val arrival = n.timeToFinalDestinationSeconds?.let {
            LocalTime.now().plusSeconds(it.toLong()).let { t -> t.hour * 60 + t.minute }
        } ?: Packet.NO_TIME
        if (state == Packet.GUIDING && roadAhead) sendRoad(n)  // before the guidance, so a new turn never shows with the old road
        link?.sendNav(Packet.nav(seq++, state,
            step?.let { Maneuvers.arrow(it.maneuver) } ?: Packet.NONE,
            step?.roundaboutTurnNumber?.coerceAtLeast(0) ?: 0,
            n.distanceToCurrentStepMeters?.toLong() ?: 0,
            n.distanceToFinalDestinationMeters?.toLong() ?: 0,
            arrival,
            next?.let { Maneuvers.arrow(it.maneuver) } ?: Packet.NONE,
            next?.distanceFromPrevStepMeters?.toLong() ?: 0,
            step?.simpleRoadName ?: step?.fullRoadName))
        if (state == Packet.GUIDING) { sendDial(); sendMap(n) }
    }

    /** About once a second, only if the rider chose Road ahead: a close-up of the next stretch. */
    private fun sendRoad(n: NavInfo) {
        val route = line ?: return
        val me = here ?: return
        if (SystemClock.elapsedRealtime() - hereAt > 4000) return
        val toEnd = n.distanceToFinalDestinationMeters?.toDouble() ?: return
        val toTurn = n.distanceToCurrentStepMeters?.toDouble() ?: return
        RouteMap.ahead(seq++, route[0], route[1], me.latitude, me.longitude, toEnd, toTurn)?.let { link?.sendRoad(it) }
    }

    /** About once a second, only for the screens on the dial. */
    private fun sendDial() {
        val now = SystemClock.elapsedRealtime()
        if (Look.SPEED in Setup.dial) link?.sendRide(Packet.ride(seq++, bicycle, if (now - speedAt < 5000) speed else -1.0))
        val me = here ?: return
        val to = goal ?: return
        if (Look.COMPASS !in Setup.dial || now - hereAt > 4000) return
        val t = Look.toward(me.latitude, me.longitude, to.lat, to.lng)
        link?.sendPointer(Packet.pointer(seq++, t[1], heading, t[0]))
    }

    private fun batteryLow() {
        val b = getSystemService(BatteryManager::class.java)
        val left = b.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
        if (left !in 1..15 || b.isCharging) { if (left > 20) batteryTold = false; return }
        if (!batteryTold) alert(Setup.BATTERY, Packet.PHONE_BATTERY, "$left%", "Phone battery")
        batteryTold = true
    }
    private var batteryTold = false
    private var traffic = 0

    /** Every 5 seconds: bicycle or not, your speed, and the rest of the trip. Google's navigator must be used on the main thread. */
    private fun sendMap(n: NavInfo) {
        val now = SystemClock.elapsedRealtime()
        if (now - mapAt < 5000) return
        mapAt = now
        if (Setup.look(here)) link?.sendSettings(Setup.packet(seq++))
        batteryLow()
        link?.sendRide(Packet.ride(seq++, bicycle, if (now - speedAt < 10000) speed else -1.0))
        val toEnd = n.distanceToFinalDestinationMeters?.toDouble() ?: return
        val left = n.timeToFinalDestinationSeconds?.toLong() ?: return
        val clock = LocalTime.now().let { it.hour * 60 + it.minute }
        val toTurn = n.distanceToCurrentStepMeters?.toDouble() ?: return
        val from = mutableListOf(0.0)
        val names = mutableListOf(onRoad)
        var d = toTurn
        from += d
        names += stepRoad
        for (s in n.remainingSteps.orEmpty()) {
            d += s.distanceFromPrevStepMeters?.toDouble() ?: break
            from += d
            names += Packet.shortRoad(s.simpleRoadName ?: s.fullRoadName)
        }
        val road = RouteMap.mainRoad(from.toDoubleArray(), names.toTypedArray(), toEnd)
        val a = seq++
        val b = seq++
        main.post {
            val nav = navigator ?: return@post
            val path = nav.currentRouteSegment?.latLngs ?: return@post
            val route = arrayOf(DoubleArray(path.size) { path[it].latitude }, DoubleArray(path.size) { path[it].longitude })
            if (line == null || trip == null) trip = RouteCheck.trip(roads(this), route[0], route[1], LocalDate.now(), ZonedDateTime.now().offset.totalSeconds / 60)
            line = route
            val map = RouteMap.build(a, route[0], route[1],
                toEnd, from.getOrElse(road) { -1.0 }, from.getOrElse(road + 1) { toEnd }) ?: return@post
            link?.sendMap(map)
            trip?.let { t ->
                val signs = t.map(seq++, route[0], route[1], toEnd, left.toDouble(), clock)
                if (signs != null && (signs.size > 4 || hasSigns)) { link?.sendSigns(signs); hasSigns = signs.size > 4 }
                t.alert(seq++, toEnd, left.toDouble(), clock, toTurn)?.let { if (Setup.wants(Setup.ROAD)) link?.sendAlert(it) }
            }
            val slow = nav.currentTimeAndDistance?.delaySeverity ?: 0
            if (slow == 1 && traffic != 1) alert(Setup.TRAFFIC, Packet.SLOW, "Slow traffic", "On the way")
            traffic = slow
            link?.sendTrip(Packet.trip(b, slow, left, clock, names.getOrElse(road) { "" }))
        }
    }

    private fun finish(state: Int) {
        link?.sendNav(Packet.nav(seq++, state, if (state == Packet.ARRIVED) Packet.DESTINATION else Packet.NONE,
            0, 0, 0, Packet.NO_TIME, 0, 0, ""))
    }

    companion object {
        private var current: GuideService? = null
        private var link: NudgeLink? = null
        @Volatile var arrived = false
        @Volatile var bicycle = false
        @Volatile var roadAhead = false  // the rider's choice for the first dial position
        @Volatile private var here: Location? = null
        @Volatile private var hereAt = 0L
        @Volatile private var speed = -1.0
        @Volatile private var heading = 0.0
        @Volatile var goal: Place? = null
        @Volatile private var speedAt = 0L

        fun moved(l: Location) {
            hereAt = SystemClock.elapsedRealtime()
            here = l
            if (l.hasBearing()) heading = l.bearing.toDouble()  // kept while standing still
            if (l.hasSpeed()) { speed = l.speed * 3.6; speedAt = hereAt }
        }
        var navigator: Navigator? = null  // main thread only
        var trip: RouteCheck.Trip? = null  // the signs on this route, main thread only
        private var checked: List<RouteCheck.Road>? = null
        fun roads(c: Context) = checked ?: c.assets.open("checked-routes.txt").bufferedReader().use { RouteCheck.read(it.readText()) }.also { checked = it }

        fun ended(state: Int) {
            arrived = state == Packet.ARRIVED
            Stats.guidance = if (arrived) "Arrived" else "Stopped"
            Stats.stop()
            current?.finish(state)
        }
        fun alert(about: Int, kind: Int, line1: String, line2: String) { if (Setup.wants(about)) link?.sendAlert(Packet.alert(0, kind, 6, line1, line2)) }
        val open get() = link != null
        fun heat() { current?.tellHeat() }
        fun settings() { link?.sendSettings(Packet.settings(0, Setup.dial, Setup.pressIsNext, Setup.lockScreen, Setup.dark)) }
        fun picture() { link?.sendPicture() }
        fun find() { link?.find() }
        fun replace() { if (link != null) link?.replace() else Setup.forget() }
        fun pick(n: Stats.Near) { link?.pick(n) }
        fun rename(name: String) { Packet.name(0, name)?.let { link?.sendName(it) } }
        fun act(what: Int, value: Int) { link?.sendAction(Packet.action(0, what, value)) }
    }
}
