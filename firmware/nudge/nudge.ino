// Nudge desk test, stage 1. Seeed XIAO nRF52840 + Adafruit 4694 (Sharp 2.7 inch, 400 x 240).
// Wiring: 3V3-VIN, GND-GND, D8-CLK, D10-DI, D7-CS. Optional buttons to GND stand in for the dial:
// D1 press (hold to turn off), D2 turn right, D3 turn left. Optional light on D6: a small LED with a 1 k resistor to GND.
// Board package "Seeed nRF52 Boards" (not the mbed one). Library: Adafruit GFX.
#include <Adafruit_TinyUSB.h>
#include <Adafruit_SPIFlash.h>
#include <bluefruit.h>
#include <Adafruit_LittleFS.h>
#include <InternalFileSystem.h>
#include "panel.h"
#include "device.h"

const uint8_t PIN_CS = D7, PIN_PRESS = D1, PIN_RIGHT = D2, PIN_LEFT = D3, PIN_LIGHT = D6;
const uint32_t TICK_MS = 950;  // TICK_MS also keeps the panel's VCOM flipping

Panel panel(PIN_CS);
BLEService service("6e750001-6e75-4d67-a1b2-6e7564676531");
BLECharacteristic inbox("6e750002-6e75-4d67-a1b2-6e7564676531", BLEWrite | BLEWriteWithoutResponse, 64);
BLECharacteristic status("6e750003-6e75-4d67-a1b2-6e7564676531", BLERead | BLENotify, STATUS);

struct Msg { uint8_t len; uint8_t data[64]; };  // len 0 = button press or connection change
QueueHandle_t queue;

Device device;
PictureIn incoming;                // only the Bluetooth task writes here, until pictureReady is set
volatile bool pictureReady = false;
uint32_t buttonAt = 0;

// These run in the Bluetooth task, so they only pass the message on.
void onWrite(uint16_t, BLECharacteristic *, uint8_t *data, uint16_t len) {
  if (!len || len > 64) return;
  Msg m;
  if (len > 1 && data[1] == 10) {  // the 215 pieces of the lock screen would fill the queue
    if (pictureReady || !incoming.add(data, len)) return;
    pictureReady = true;
    len = 0;
  }
  m.len = len;
  memcpy(m.data, data, len);
  xQueueSend(queue, &m, 0);
}
volatile bool pressed = false;
volatile int8_t turned = 0;
void wake() {
  Msg m = {};
  BaseType_t woke = pdFALSE;
  xQueueSendFromISR(queue, &m, &woke);
  portYIELD_FROM_ISR(woke);
}
void onPress() { pressed = true; wake(); }
void onRight() { turned = 1; wake(); }
void onLeft() { turned = -1; wake(); }

// ---------- kept when the battery is empty ----------
bool load(const char *name, void *to, uint16_t n) {
  Adafruit_LittleFS_Namespace::File f(InternalFS);
  if (!f.open(name, Adafruit_LittleFS_Namespace::FILE_O_READ)) return false;
  const bool ok = f.size() == n && f.read(to, n) == n;
  f.close();
  return ok;
}
void save(const char *name, const void *from, uint16_t n) {
  // written next to the old one first, so an empty battery at the wrong moment never loses the owner.
  // There is no room for two pictures, and the phone sends that one again.
  const bool big = n > 1000;
  const char *to = big ? name : "new";
  InternalFS.remove(to);
  Adafruit_LittleFS_Namespace::File f(InternalFS);
  if (!f.open(to, Adafruit_LittleFS_Namespace::FILE_O_WRITE)) return;
  const bool ok = f.write((const uint8_t *)from, n) == n;
  f.close();
  if (ok && !big) InternalFS.rename(to, name);
}

// ---------- one phone only ----------
// The Bluetooth library lets anybody pair at any time. Nudge allows it only after the 10 second hold, and only with the code.
bond_keys_t owner;               // the keys of the rider's phone
volatile bool secure = false;    // the phone now connected has proved who it is
volatile uint32_t connectedAt = 0;

bool safe(uint16_t handle) {     // encrypted, with a key made from the code on the screen
  BLEConnection *c = Bluefruit.Connection(handle);
  return c && c->getSecureMode().sm == 1 && c->getSecureMode().lv == 4;
}

// The library keeps the keys of every phone that ever paired. This leaves only the owner's, written the way the library does.
void onlyOwner() {
  bond_clear_prph();
  if (!device.paired) return;
  const uint8_t *a = owner.peer_id.id_addr_info.addr, n = sizeof owner, l = 6;
  char path[sizeof(BOND_FNAME_PRPH)];
  sprintf(path, BOND_FNAME_PRPH, a[0], a[1], a[2], a[3], a[4], a[5]);
  Adafruit_LittleFS_Namespace::File f(InternalFS);
  if (!f.open(path, Adafruit_LittleFS_Namespace::FILE_O_WRITE)) return;
  f.write(&n, 1); f.write((const uint8_t *)&owner, n);
  f.write(&l, 1); f.write((const uint8_t *)"phone", l);
  f.close();
}

bool adopt(uint16_t handle) {
  static bond_keys_t k;
  BLEConnection *c = Bluefruit.Connection(handle);
  if (!safe(handle) || !c->loadBondKey(&k)) return false;
  if (!device.paired || memcmp(&k, &owner, sizeof k)) {
    owner = k;
    device.paired = true;
    save("owner", &owner, sizeof owner);
    onlyOwner();
  }
  device.pairing = false;
  return true;
}

// These run one after another in the library's callback task.
void nudgeLoop() { Msg m = {}; xQueueSend(queue, &m, 0); }
void onConnect(uint16_t handle) {
  bond_keys_t k;
  connectedAt = millis();
  BLEConnection *c = Bluefruit.Connection(handle);
  if (c && !device.pairing && !c->loadBondKey(&k)) c->disconnect();  // not the owner
  nudgeLoop();
}
void onDisconnect(uint16_t, uint8_t) { secure = false; device.code[0] = 0; nudgeLoop(); }
bool onCode(uint16_t handle, const uint8_t code[6], bool) {
  if (!device.pairing) { Bluefruit.disconnect(handle); return false; }
  char c[7] = {};
  memcpy(c, code, 6);
  memcpy(device.code, c, 7);
  nudgeLoop();
  return true;
}
void onSecured(uint16_t handle) {
  if (!safe(handle)) { Bluefruit.disconnect(handle); return; }
  secure = true;
  // 105 to 120 ms between contacts, may skip 4, gives up after 6 s. Slower contact saves power, and iPhone wants a range.
  const ble_gap_conn_params_t slow = {84, 96, 4, 600};
  sd_ble_gap_conn_param_update(handle, &slow);
  nudgeLoop();
}
void onPaired(uint16_t handle, uint8_t result) {
  if (result != BLE_GAP_SEC_STATUS_SUCCESS || !device.pairing || !adopt(handle)) {
    if (result == BLE_GAP_SEC_STATUS_SUCCESS) onlyOwner();  // the library has already saved the stranger's keys
    Bluefruit.disconnect(handle);
  }
  device.code[0] = 0;  // last: while there is a code, pairing does not run out
  nudgeLoop();
}

void sleepFlashChip() {
  Adafruit_FlashTransport_QSPI flash;
  flash.begin();
  flash.runCommand(0xB9);  // deep power-down
  delayMicroseconds(5);
  flash.end();
  pinMode(PIN_QSPI_CS, OUTPUT);
  digitalWrite(PIN_QSPI_CS, HIGH);
}

void setup() {
  queue = xQueueCreate(6, sizeof(Msg));
  const uint8_t leds[] = {LED_RED, LED_GREEN, LED_BLUE};
  for (uint8_t led : leds) { pinMode(led, OUTPUT); digitalWrite(led, HIGH); }  // HIGH = off
  pinMode(VBAT_ENABLE, OUTPUT);
  digitalWrite(VBAT_ENABLE, LOW);  // Seeed: leaving it high can overload the battery sense pin while charging
  panel.begin();

  Bluefruit.configPrphBandwidth(BANDWIDTH_HIGH);  // room for a 64 byte message
  Bluefruit.autoConnLed(false);
  Bluefruit.begin(1, 0);
  Bluefruit.setTxPower(0);
  sd_power_dcdc_mode_set(NRF_POWER_DCDC_ENABLE);
  sleepFlashChip();
  InternalFS.begin();
  Settings s;
  if (load("settings", &s, sizeof s) && s.count >= 1 && s.count <= 5) device.setSettings(s);
  if (load("picture", incoming.dots, PICTURE)) device.setPicture(incoming.dots);
  // Every Nudge has its own short name, made from the chip's number, so two of them close together can be told apart.
  const char letters[] = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ";
  const uint32_t chip = NRF_FICR->DEVICEADDR[0];
  sprintf(device.firstName, "Nudge %c%c", letters[chip & 31], letters[chip >> 5 & 31]);
  if (!load("name", device.name, sizeof device.name) || !device.name[0]) memcpy(device.name, device.firstName, sizeof device.name);
  device.name[NAME] = 0;
  Bluefruit.setName(device.name);
  device.paired = load("owner", &owner, sizeof owner);
  onlyOwner();
  Bluefruit.Security.setIOCaps(true, false, false);  // Nudge shows the code, the phone types it
  Bluefruit.Security.setPairPasskeyCallback(onCode);
  Bluefruit.Security.setPairCompleteCallback(onPaired);
  Bluefruit.Security.setSecuredCallback(onSecured);
  Bluefruit.Periph.setConnectCallback(onConnect);
  Bluefruit.Periph.setDisconnectCallback(onDisconnect);

  service.begin();
  inbox.setPermission(SECMODE_NO_ACCESS, SECMODE_ENC_WITH_LESC_MITM);
  inbox.setWriteCallback(onWrite);
  inbox.begin();
  status.setPermission(SECMODE_ENC_WITH_LESC_MITM, SECMODE_NO_ACCESS);
  status.setFixedLen(STATUS);
  status.begin();

  Bluefruit.Advertising.setInterval(160, 1636);  // 100 ms for the first 30 s, then about 1 s
  Bluefruit.Advertising.setFastTimeout(30);
  setRadio();

  pinMode(PIN_LIGHT, OUTPUT);
  digitalWrite(PIN_LIGHT, LOW);
  pinMode(PIN_PRESS, INPUT_PULLUP);
  pinMode(PIN_RIGHT, INPUT_PULLUP);
  pinMode(PIN_LEFT, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_PRESS), onPress, FALLING);
  attachInterrupt(digitalPinToInterrupt(PIN_RIGHT), onRight, FALLING);
  attachInterrupt(digitalPinToInterrupt(PIN_LEFT), onLeft, FALLING);
  render();
}

void setLight(uint8_t level) {
  static uint8_t now = 0;
  if (level == now) return;
  now = level;
  if (!level) {  // the pulse maker is switched off completely, so it uses no power
    HwPWM0.stop();
    HwPWM0.removePin(PIN_LIGHT);
    digitalWrite(PIN_LIGHT, LOW);
    return;
  }
  HwPWM0.addPin(PIN_LIGHT);
  HwPWM0.begin();
  HwPWM0.setMaxValue(255);
  HwPWM0.writePin(PIN_LIGHT, level == 2 ? 160 : 24);
}

// Bluetooth is off while Nudge is off or has no phone. Only the owner's phone knows the address of a paired Nudge;
// the name and the service, which let an app find it, are sent only while pairing.
void setRadio() {
  static uint8_t now = 0;  // 0 off, 1 waiting for the owner, 2 pairing
  const uint8_t want = device.off || !(device.paired || device.pairing) ? 0 : device.pairing ? 2 : 1;
  if (want == now) return;
  now = want;
  Bluefruit.Advertising.restartOnDisconnect(want);
  Bluefruit.Advertising.stop();
  Bluefruit.Advertising.clearData();
  Bluefruit.ScanResponse.clearData();
  // The library remembers the length of the first message it ever sent, so both kinds must be equally long.
  uint8_t blank[16] = {0xFF, 0xFF};  // FFFF: the maker's number for tests
  if (want == 2) {
    char name[NAME];
    memset(name, ' ', NAME);
    memcpy(name, device.name, strlen(device.name));
    Bluefruit.Advertising.addFlags(BLE_GAP_ADV_FLAGS_LE_ONLY_GENERAL_DISC_MODE);
    Bluefruit.Advertising.addService(service);
    Bluefruit.ScanResponse.addData(BLE_GAP_AD_TYPE_COMPLETE_LOCAL_NAME, name, NAME);
  } else {
    Bluefruit.Advertising.addFlags(BLE_GAP_ADV_FLAG_BR_EDR_NOT_SUPPORTED);
    Bluefruit.Advertising.addData(BLE_GAP_AD_TYPE_MANUFACTURER_SPECIFIC_DATA, blank, sizeof blank);
    Bluefruit.ScanResponse.addData(BLE_GAP_AD_TYPE_MANUFACTURER_SPECIFIC_DATA, blank, NAME);
  }
  if (!Bluefruit.connected()) { if (want) Bluefruit.Advertising.start(0); }
  else if (want != 1 || !secure) Bluefruit.disconnect(Bluefruit.connHandle());  // it starts again after that
}

void tellPhone() {
  static uint8_t told[STATUS];
  uint8_t now[STATUS];
  device.status(now);
  if (!memcmp(now, told, STATUS)) return;
  memcpy(told, now, STATUS);
  status.write(now, STATUS);
  if (secure) status.notify(now, STATUS);
}

void render() {
  static bool resting = false;  // off and already drawn: only the panel's VCOM is flipped
  if (!device.off || device.longHold || !resting) device.draw(panel, millis(), secure);
  resting = device.off && !device.longHold;
  panel.show();
}

// The desk test has one light instead of the 12 around the dial. It blinks while pairing.
void show() {
  tellPhone();  // first: a phone that connects now must read that Nudge is pairing
  setRadio();
  setLight(device.pairing ? (millis() / 500 & 1) * 2 : device.level());
  render();
}

// A short press, a hold of 1.4 s to turn off, or a hold of 10 s to pair a phone.
void readPress() {
  const uint32_t t = millis();
  if (t - buttonAt < 250) return;
  uint32_t shown = 0;
  while (!digitalRead(PIN_PRESS)) {
    const bool off = device.off, longHold = device.longHold, pair = device.hold(millis() - t, millis());
    if (pair || off != device.off || longHold != device.longHold || millis() - shown >= TICK_MS) { show(); shown = millis(); }
    if (pair) {
      while (!digitalRead(PIN_PRESS)) { delay(100); show(); }
      buttonAt = millis();
      return;
    }
    delay(10);
  }
  device.letGo(millis() - t, millis());
  buttonAt = millis();
}

// Once a minute. The chip measures itself, in quarters of a degree, and has hardly any warmth of its own.
void readHeat() {
  static uint32_t at = 0;
  static bool first = true;
  if (!first && millis() - at < 60000) return;
  int32_t quarters;
  if (sd_temp_get(&quarters) != NRF_SUCCESS) return;
  first = false; at = millis();
  device.heat(quarters / 4, at);
}

void loop() {
  Msg m;
  if (xQueueReceive(queue, &m, pdMS_TO_TICKS(device.pairing ? 500 : TICK_MS)) == pdTRUE && m.len) {  // the chip sleeps while it waits
    const Settings before = device.settings;
    device.receive(m.data, m.len, millis());
    if (memcmp(&before, &device.settings, sizeof before)) save("settings", &device.settings, sizeof before);
  }
  if (pictureReady) {
    device.setPicture(incoming.dots);
    save("picture", device.picture, PICTURE);
    pictureReady = false;
  }
  if (pressed) { readPress(); pressed = false; }
  if (turned) {
    if (millis() - buttonAt > 250) { device.turn(turned); buttonAt = millis(); }
    turned = 0;
  }
  if (device.keep) { device.keep = false; if (Bluefruit.connected()) adopt(Bluefruit.connHandle()); }
  if (device.renamed) {
    device.renamed = false;
    Bluefruit.setName(device.name);
    save("name", device.name, sizeof device.name);
  }
  if (device.wipe) {
    device.wipe = false;
    device.reset(millis());
    Bluefruit.setName(device.name);
    const char *files[] = {"owner", "settings", "picture", "name"};
    for (const char *f : files) InternalFS.remove(f);
    memset(&owner, 0, sizeof owner);
    onlyOwner();
    tellPhone();
    delay(700);  // the phone forgets Nudge when it hears this, so it must arrive before Nudge hangs up
  }
  static bool was = false;
  if (secure && !was) device.joined(millis());
  was = secure;
  device.tick(millis());
  readHeat();
  // somebody who connects but never proves who they are must not keep the place taken
  if (Bluefruit.connected() && !secure && millis() - connectedAt > 40000) Bluefruit.disconnect(Bluefruit.connHandle());
  tellPhone();
  show();
}
