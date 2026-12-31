package dev.nudge.app

import android.annotation.SuppressLint
import android.bluetooth.*
import android.bluetooth.le.*
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.os.ParcelUuid
import java.util.UUID

/**
 * Pairs one Nudge, connects to it by itself after that, and sends messages. The caller checks permissions first.
 * Android asks for the 6 numbers in its own window; this app never sees them.
 */
@SuppressLint("MissingPermission")
class NudgeLink(private val context: Context) {
    private val service = UUID.fromString("6e750001-6e75-4d67-a1b2-6e7564676531")
    private val inbox = UUID.fromString("6e750002-6e75-4d67-a1b2-6e7564676531")
    private val statusId = UUID.fromString("6e750003-6e75-4d67-a1b2-6e7564676531")
    private val adapter = context.getSystemService(BluetoothManager::class.java).adapter
    private val main = Handler(Looper.getMainLooper())
    private val radio = Handler(Looper.getMainLooper())  // Android's messages; main is for our own timers, which are cleared
    private var gatt: BluetoothGatt? = null
    private var target: BluetoothGattCharacteristic? = null
    private var closed = false
    private var scanning = false
    private var busy = false
    private var nextNav: ByteArray? = null          // only the newest guidance matters
    private var nextMap: ByteArray? = null
    private var nextRide: ByteArray? = null
    private var nextTrip: ByteArray? = null
    private var nextRoad: ByteArray? = null
    private var nextSigns: ByteArray? = null
    private var nextPointer: ByteArray? = null
    private val alerts = ArrayDeque<ByteArray>()
    private val actions = ArrayDeque<ByteArray>()
    private var nextSettings: ByteArray? = null
    private var piece = -1            // the next piece of the lock screen, -1 = nothing to send
    private var tries = 0
    private var sending = ByteArray(0)
    private var turnedOff = false

    private var picked: Stats.Near? = null  // being paired now
    private var wasBonded = false
    private var attempts = 0
    private var refused = 0
    private var resetting = false
    private var listening = false
    private var askedReset = false
    private var direct = false              // trying hard to get a lost connection back
    private var ownSeen = 0L                // when our own Nudge was last seen in pairing mode
    private val OFF = "Bluetooth is off"

    fun open() {
        closed = false
        if (!listening) {
            // only the system can send these two
            context.registerReceiver(onSystem, IntentFilter(BluetoothDevice.ACTION_BOND_STATE_CHANGED).apply { addAction(BluetoothAdapter.ACTION_STATE_CHANGED) })
            listening = true
        }
        if (adapter?.isEnabled != true) { Stats.link = OFF; Stats.problem = OFF; return }
        if (Stats.problem == OFF) Stats.problem = ""
        if (Setup.nudge != null) join() else find()
    }

    fun close() {
        closed = true
        if (listening) context.unregisterReceiver(onSystem)
        listening = false
        stopScan()
        main.removeCallbacksAndMessages(null)
        drop()
        picked = null
        Stats.near = emptyList(); Stats.picking = ""; Stats.choose = false; Stats.problem = ""
        Stats.link = "Not connected"
    }

    /** Connects to our own Nudge. It may take as long as it likes, and works with the screen off. */
    private fun join() {
        if (closed) return
        stopScan()
        Stats.choose = false
        val d = adapter?.bondedDevices?.find { it.address == Setup.nudge }
        if (d == null) { if (adapter?.isEnabled == true) { Setup.forget(); find() }; return }  // forgotten in the phone's Bluetooth settings
        Stats.link = "Connecting"
        connect(d, true)
    }

    private fun connect(d: BluetoothDevice, wait: Boolean) {
        drop()
        gatt = d.connectGatt(context, wait, events, BluetoothDevice.TRANSPORT_LE, BluetoothDevice.PHY_LE_1M_MASK, radio)
    }

    private fun drop() { gatt?.disconnect(); gatt?.close(); gatt = null; clear() }

    /** The old one is lost or sold: forget it and look for another. */
    fun replace() {
        val old = adapter?.bondedDevices?.find { it.address == Setup.nudge }
        main.removeCallbacksAndMessages(null)
        Setup.forget()
        refused = 0
        Stats.choose = false; Stats.problem = ""
        drop()
        old?.let(::unbond)
        find()
    }

    /** Lists the Nudges in pairing mode. */
    fun find() {
        if (closed || picked != null) return
        stopScan()
        val scanner = adapter?.takeIf { it.isEnabled }?.bluetoothLeScanner ?: return
        Stats.near = emptyList()
        Stats.link = "Looking for Nudge"
        // older phones find nothing at all, without an error, while Location is off
        if (Build.VERSION.SDK_INT in 28..30 && !context.getSystemService(android.location.LocationManager::class.java).isLocationEnabled) Stats.problem = "Turn on Location"
        scanning = true
        scanner.startScan(
            listOf(ScanFilter.Builder().setServiceUuid(ParcelUuid(service)).build()),
            ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build(), onFound)
        Stats.looking = true
        radio.removeCallbacks(enough)
        radio.postDelayed(enough, 150000)
    }

    private val enough = Runnable { stopScan(); Stats.near = emptyList() }  // searching costs phone battery

    /** The rider chose this one. */
    fun pick(n: Stats.Near) {
        if (picked != null) return
        stopScan()
        main.removeCallbacksAndMessages(null)
        val d = adapter?.getRemoteDevice(n.address)?.let { seen[n.address] ?: it } ?: return
        picked = n
        attempts = 0
        wasBonded = d.bondState == BluetoothDevice.BOND_BONDED
        Stats.picking = n.name
        Stats.problem = ""
        connect(d, false)
        main.postDelayed({ fail("Try again") }, 60000)
    }

    private fun fail(why: String) {
        if (picked == null || closed) return
        main.removeCallbacksAndMessages(null)
        picked = null
        Stats.picking = ""
        Stats.problem = why
        drop()
        if (Setup.nudge != null) later() else Stats.choose = false
        find()
    }

    /** Nobody new was paired: our own Nudge connects again when its 2 minutes are over. */
    private fun later() {
        Stats.choose = true
        main.removeCallbacksAndMessages(null)
        main.postDelayed({ if (picked == null) join() }, 130000)
        ownSeen = android.os.SystemClock.elapsedRealtime()
        main.postDelayed(gone, 2000)
    }
    /** Nudge shows itself only while pairing, so when it falls silent the pairing is over. */
    private val gone = object : Runnable {
        override fun run() {
            if (!Stats.choose || picked != null || !scanning) return
            if (android.os.SystemClock.elapsedRealtime() - ownSeen > 10000) join() else main.postDelayed(this, 2000)
        }
    }

    /** Android has no open way to forget a device, so this may not work on every phone. */
    private fun unbond(d: BluetoothDevice) = runCatching { d.javaClass.getMethod("removeBond").invoke(d) as Boolean }.getOrDefault(false)

    private val onSystem = object : BroadcastReceiver() {
        override fun onReceive(c: Context, i: Intent) {
            if (closed) return
            if (i.action == BluetoothAdapter.ACTION_STATE_CHANGED) {
                when (i.getIntExtra(BluetoothAdapter.EXTRA_STATE, 0)) {
                    BluetoothAdapter.STATE_ON -> open()
                    BluetoothAdapter.STATE_TURNING_OFF -> { fail(OFF); scanning = false; Stats.looking = false; drop(); Stats.near = emptyList(); Stats.link = OFF; Stats.problem = OFF }
                }
                return
            }
            @Suppress("DEPRECATION")
            val d = i.getParcelableExtra<BluetoothDevice>(BluetoothDevice.EXTRA_DEVICE) ?: return
            val p = picked
            when (i.getIntExtra(BluetoothDevice.EXTRA_BOND_STATE, 0)) {
                BluetoothDevice.BOND_BONDED -> if (p?.address == d.address) gatt?.requestMtu(128)
                BluetoothDevice.BOND_NONE ->
                    if (p?.address == d.address) { if (i.getIntExtra(BluetoothDevice.EXTRA_PREVIOUS_BOND_STATE, 0) == BluetoothDevice.BOND_BONDING) fail("Not paired. Try again") }
                    else if (d.address == Setup.nudge && !resetting) { Setup.forget(); drop(); find() }  // forgotten in the phone's settings
            }
        }
    }

    @Synchronized fun sendNav(p: ByteArray) { nextNav = p; pump() }
    @Synchronized fun sendMap(p: ByteArray) { nextMap = p; pump() }
    @Synchronized fun sendRoad(p: ByteArray) { nextRoad = p; pump() }
    @Synchronized fun sendTrip(p: ByteArray) { nextTrip = p; pump() }
    @Synchronized fun sendRide(p: ByteArray) { nextRide = p; pump() }
    @Synchronized fun sendSigns(p: ByteArray) { nextSigns = p; pump() }
    @Synchronized fun sendPointer(p: ByteArray) { nextPointer = p; pump() }
    @Synchronized fun sendAlert(p: ByteArray) { if (target != null && alerts.size < 4) alerts.addLast(p); pump() }

    @Synchronized fun sendSettings(p: ByteArray) { nextSettings = p; pump() }
    @Synchronized fun sendName(p: ByteArray) { if (target != null) { actions.addLast(p); pump() } }
    @Synchronized fun sendAction(p: ByteArray) {
        if (target == null) return
        if (p[3].toInt() == Packet.OFF) turnedOff = true
        if (p[3].toInt() == Packet.RESET) askedReset = true
        actions.addLast(p)
        pump()
    }

    /** Sends the lock screen, but only if Nudge has another one. */
    @Synchronized fun sendPicture() { tries = 0; checkPicture() }

    private var nudgeCrc: Int? = null  // the picture Nudge has, null = not known
    private fun checkPicture() {
        if (nudgeCrc == null || nudgeCrc == Look.crc(Setup.picture) || tries >= 3) return
        tries++
        sending = Setup.picture
        piece = 0
        pump()
    }

    @Synchronized private fun heard(d: ByteArray?) {
        if (d == null || d.size < 7 || d[0].toInt() != 1) return
        if (askedReset && d.size > 7 && d[7].toInt() == 1) resetting = true  // Nudge has done it and hangs up now
        Stats.view = d[1].toInt()
        Stats.light = d[2].toInt()
        if (d.size >= 10) Stats.software = "${d[8]}.${d[9]}"
        hot(if (d.size >= 11) d[10].toInt() else 0)
        nudgeCrc = java.nio.ByteBuffer.wrap(d, 3, 4).order(java.nio.ByteOrder.LITTLE_ENDIAN).int
    }

    private fun hot(now: Int) { if (now != Stats.hot) { Stats.hot = now; GuideService.heat() } }

    @Synchronized private fun clear() { hot(0); target = null; busy = false; actions.clear(); nextSettings = null; piece = -1; nudgeCrc = null; Stats.connected = false; nextNav = null; nextMap = null; nextRide = null; nextTrip = null; nextRoad = null; nextSigns = null; nextPointer = null; alerts.clear() }

    private fun stopScan() {
        if (scanning) adapter?.bluetoothLeScanner?.stopScan(onFound)
        scanning = false
        Stats.looking = false
    }

    private val seen = HashMap<String, BluetoothDevice>()
    private val onFound = object : ScanCallback() {
        override fun onScanResult(type: Int, r: ScanResult) {
            if (!scanning || closed) return
            seen[r.device.address] = r.device
            if (r.device.address == Setup.nudge) ownSeen = android.os.SystemClock.elapsedRealtime()
            val name = r.scanRecord?.deviceName?.trim().orEmpty().ifEmpty { "Nudge" }
            Stats.near = (Stats.near.filter { it.address != r.device.address } + Stats.Near(r.device.address, name, r.rssi)).sortedByDescending { it.strength }
        }
        override fun onScanFailed(code: Int) { scanning = false; Stats.looking = false; Stats.link = "Search failed ($code)"; Stats.problem = "Search failed. Try again" }
    }

    private val events = object : BluetoothGattCallback() {  // all on the main thread
        override fun onConnectionStateChange(g: BluetoothGatt, status: Int, state: Int) {
            if (g !== gatt) return
            if (state == BluetoothProfile.STATE_CONNECTED) {
                if (g.device.bondState == BluetoothDevice.BOND_BONDED) g.requestMtu(128)
                else if (g.device.bondState == BluetoothDevice.BOND_NONE && !g.device.createBond()) fail("Try again")
                return  // while pairing, onSystem carries on
            }
            if (state != BluetoothProfile.STATE_DISCONNECTED) return
            val d = g.device
            val was = Stats.connected
            val tried = direct
            direct = false
            askedReset = false
            drop()
            if (closed) return
            if (resetting) {
                resetting = false
                Setup.forget()
                if (!unbond(d)) Stats.problem = "Forget this Nudge in the phone\u2019s Bluetooth settings first"
                find()
                return
            }
            if (picked != null) {
                if (d.bondState != BluetoothDevice.BOND_BONDED) { if (d.bondState == BluetoothDevice.BOND_NONE) fail("Try again"); return }
                // an old pairing that Nudge no longer knows is removed, and the phone asks for the code
                if (attempts++ < 2) { if (wasBonded && attempts == 1) unbond(d); main.postDelayed({ if (picked != null) connect(d, false) }, 1000); return }
                unbond(d)
                fail("Try again")
                return
            }
            // 19: Nudge itself hung up. Again and again means that it belongs to another phone now.
            refused = if (was || status == 8) 0 else refused + 1  // 8: out of reach
            if (refused >= 5 && status == 19) { refused = 0; unbond(d); Setup.forget(); find(); return }
            val off = turnedOff
            turnedOff = false
            // at once, because our timers may stand still while the phone sleeps. Lost on the way: look hard for 30 s, then calmly.
            if (was && !off) { Stats.link = "Connecting"; direct = true; connect(d, false); return }
            if (was || status == 8 || tried && status != 19) { refused = 0; join() }
            Stats.link = if (off) "Nudge is off" else "Not connected"
            if (refused == 0) return
            main.postDelayed({ if (picked == null && gatt == null && !Stats.choose) join() }, 500L shl refused.coerceAtMost(7))
        }
        override fun onMtuChanged(g: BluetoothGatt, mtu: Int, status: Int) { g.discoverServices() }
        override fun onServicesDiscovered(g: BluetoothGatt, status: Int) {
            val c = g.getService(service)?.getCharacteristic(inbox)
            if (c == null) { g.disconnect(); return }  // tries again
            found = c
            val s = g.getService(service)?.getCharacteristic(statusId)
            val on = s?.getDescriptor(UUID.fromString("00002902-0000-1000-8000-00805f9b34fb"))
            if (on == null || !g.setCharacteristicNotification(s, true) || !ask(g, on)) g.disconnect()
        }
        private var found: BluetoothGattCharacteristic? = null

        /** Nudge let us read its status, so the pairing is good. */
        private fun ready(g: BluetoothGatt, status: ByteArray) {
            val pairing = status.size > 7 && status[7].toInt() == 1
            val p = picked
            if (p == null && pairing) { drop(); later(); find(); return }  // the rider held the dial: maybe for another phone
            main.removeCallbacksAndMessages(null)
            picked = null
            refused = 0
            Stats.picking = ""; Stats.problem = ""; Stats.choose = false
            if (p != null) Setup.paired(g.device.address, p.name)
            synchronized(this@NudgeLink) {
                target = found
                if (pairing) actions.addLast(Packet.action(0, Packet.KEEP, 0))
                nextSettings = Setup.packet(0)
                heard(status)
            }
            Stats.link = "Connected"
            Stats.connected = true
            sendPicture()
            pump()
        }
        @Suppress("DEPRECATION")
        private fun ask(g: BluetoothGatt, on: BluetoothGattDescriptor): Boolean =
            if (Build.VERSION.SDK_INT >= 33) g.writeDescriptor(on, BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE) == BluetoothStatusCodes.SUCCESS
            else { on.value = BluetoothGattDescriptor.ENABLE_NOTIFICATION_VALUE; g.writeDescriptor(on) }
        override fun onDescriptorWrite(g: BluetoothGatt, d: BluetoothGattDescriptor, code: Int) {
            if (code != BluetoothGatt.GATT_SUCCESS || !g.readCharacteristic(d.characteristic)) g.disconnect()
        }
        // the older forms of these two are also called on new phones
        @Deprecated("Deprecated in Java") @Suppress("DEPRECATION")
        override fun onCharacteristicRead(g: BluetoothGatt, c: BluetoothGattCharacteristic, code: Int) {
            if (code == BluetoothGatt.GATT_SUCCESS && c.value.size >= 7) ready(g, c.value) else g.disconnect()
        }
        @Deprecated("Deprecated in Java") @Suppress("DEPRECATION")
        override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic) { heard(c.value) }
        override fun onCharacteristicWrite(g: BluetoothGatt, c: BluetoothGattCharacteristic, status: Int) {
            synchronized(this@NudgeLink) {
                busy = false
                if (status == BluetoothGatt.GATT_SUCCESS) Stats.sent++
                pump()
            }
        }
    }

    /** The lock screen goes last, so it never holds up a turn. Nudge tells when it has all of it; if not, it is sent again. */
    private fun nextPiece(): ByteArray? {
        if (piece < 0) return null
        val p = Packet.piece(0, sending, piece)
        piece = if (piece == Packet.PIECES - 1) -1 else piece + 1
        if (piece < 0) main.postDelayed({ synchronized(this) { if (piece < 0) checkPicture() } }, 4000)
        return p
    }

    @Suppress("DEPRECATION")
    @Synchronized private fun pump() {
        val g = gatt ?: return
        val c = target ?: return
        if (busy) return
        val p = actions.removeFirstOrNull() ?: alerts.removeFirstOrNull() ?: nextSettings?.also { nextSettings = null } ?: nextRoad?.also { nextRoad = null } ?: nextNav?.also { nextNav = null } ?: nextRide?.also { nextRide = null } ?: nextPointer?.also { nextPointer = null } ?: nextMap?.also { nextMap = null }
            ?: nextSigns?.also { nextSigns = null } ?: nextTrip?.also { nextTrip = null } ?: nextPiece() ?: return
        val type = BluetoothGattCharacteristic.WRITE_TYPE_NO_RESPONSE
        busy = if (Build.VERSION.SDK_INT >= 33) {
            g.writeCharacteristic(c, p, type) == BluetoothStatusCodes.SUCCESS
        } else {
            c.writeType = type
            c.value = p
            g.writeCharacteristic(c)
        }
    }
}
