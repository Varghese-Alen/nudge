package dev.nudge.app

import android.os.SystemClock

/**
 * Numbers for the desk test. Kept in memory only and lost when the app closes.
 * Google's instruction text is shown live and never saved: its terms do not allow storing it.
 */
object Stats {
    @Volatile var link = "Not connected"
    @Volatile var connected = false
    @Volatile var view = 0   // the screen on Nudge now, its place on the dial
    @Volatile var light = 0  // 0 auto, 1 off, 2 low, 3 high
    data class Near(val address: String, val name: String, val strength: Int)
    @Volatile var near = listOf<Near>()  // Nudges in pairing mode, the closest first
    @Volatile var looking = false        // searching for Nudges now
    @Volatile var picking = ""           // the one being paired now
    @Volatile var choose = false         // our Nudge is in pairing mode, so the rider chooses again
    @Volatile var problem = ""           // why pairing failed
    @Volatile var hot = 0                // 1 hot, 2 too hot
    @Volatile var software = ""          // the version on Nudge
    @Volatile var guidance = "Stopped"
    @Volatile var instruction = ""
    @Volatile var updates = 0
    @Volatile var lockedUpdates = 0
    @Volatile var longestGapMs = 0L
    @Volatile var longestLockedGapMs = 0L
    @Volatile var sent = 0
    @Volatile var steps = 0
    @Volatile var serviceRoad = 0
    @Volatile var flyover = 0
    @Volatile var startedAt = 0L
    private var last = 0L
    private var lastStep = ""

    @Synchronized fun reset() {
        updates = 0; lockedUpdates = 0; longestGapMs = 0; longestLockedGapMs = 0; sent = 0
        steps = 0; serviceRoad = 0; flyover = 0; last = 0; lastStep = ""; instruction = ""
        startedAt = SystemClock.elapsedRealtime()
    }

    @Synchronized fun update(locked: Boolean) {
        val now = SystemClock.elapsedRealtime()
        if (last > 0) {
            longestGapMs = maxOf(longestGapMs, now - last)
            if (locked) longestLockedGapMs = maxOf(longestLockedGapMs, now - last)
        }
        last = now
        updates++
        if (locked) lockedUpdates++
    }

    /** Counts how many steps mention a service road or flyover. Only the counts are kept. */
    @Synchronized fun step(number: Int?, text: String, road: String) {
        instruction = text
        val key = "$number|$text"
        if (key == lastStep) return
        lastStep = key
        steps++
        val all = "$text $road".lowercase()
        if (Regex("service (road|lane|rd)").containsMatchIn(all)) serviceRoad++
        if (Regex("fly ?-?over|overbridge|overpass").containsMatchIn(all)) flyover++
    }

    @Synchronized fun stop() { last = 0; lastStep = ""; instruction = "" }
}
