// The rules of the real board, against a pretend charger and a pretend magnet.
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <initializer_list>
#include "../../firmware/nudge/charger.h"
#include "../../firmware/nudge/dial.h"
static int checks = 0;
#define CHECK(x) do { checks++; if (!(x)) { printf("FAILED line %d: %s\n", __LINE__, #x); exit(1); } } while (0)

struct Fake {  // remembers like the BQ25628E does
  uint8_t mem[256] = {};
  int heat = 613, feeds = 0, stuckAt = -1;
  bool dead = false, on = false, never = false;
  Fake() { mem[0x17] = 0x4F; }
  bool write(uint8_t r, uint16_t v, uint8_t n) {
    if (dead) return false;
    CHECK(n == 1 || n == 2);
    if (r == 0x16 && v & 4) { feeds++; v &= ~4; }  // the feed bit goes back to 0
    if (r != stuckAt) mem[r] = v;
    if (n == 2 && r != stuckAt) mem[r + 1] = v >> 8;
    if (r == 0x26) { mem[0x1D] = never ? 0 : 0x40; mem[0x34] = heat; mem[0x35] = heat >> 8; }
    return true;
  }
  bool read(uint8_t r, uint16_t &v, uint8_t n) { if (dead) return false; v = mem[r] | (n == 2 ? mem[r + 1] << 8 : 0); return true; }
  void wait(uint32_t) {}
  void allow(bool y) { on = y; }
};

int main() {
  // the battery's sensor, against the table in ELECTRONICS.md
  const int table[][2] = {{767, 0}, {613, 25}, {462, 45}, {425, 50}, {389, 55}, {355, 60}};
  for (auto &q : table) CHECK(lroundf(batteryHeat(q[0])) == q[1]);

  { Fake f; Charger<Fake> c(f);
    c.tick(false, 0); CHECK(!f.on);
    c.tick(true, 1000); CHECK(f.on && c.on);                       // USB in, all right: charge
    CHECK(f.mem[0x17] == 0x0E && f.mem[0x02] == 0x60 && f.mem[0x03] == 0x01 && f.mem[0x04] == 0x20 && f.mem[0x05] == 0x0D);
    c.tick(true, 60999); CHECK(f.feeds == 0); c.tick(true, 61000); CHECK(f.feeds == 1 && f.on);
    f.mem[0x05] = 0x0E; c.tick(true, 121000); CHECK(!f.on);        // a wrong voltage: off
    c.tick(true, 130999); CHECK(!f.on); c.tick(true, 131000); CHECK(f.on && f.mem[0x05] == 0x0D);  // 10 s later: written again
    f.heat = 380; c.tick(true, 191000); CHECK(!f.on);              // too hot
    c.tick(true, 201000); CHECK(!f.on); f.heat = 500; c.tick(true, 211000); CHECK(f.on);
    f.dead = true; c.tick(true, 271000); CHECK(!f.on);             // no answer
    f.dead = false; c.tick(true, 281000); CHECK(f.on);
    c.tick(false, 281100); CHECK(!f.on);                           // USB out: off at once
    f.mem[0x06] = 0; c.tick(true, 281200); CHECK(f.on && f.mem[0x06] == 0x90 && f.mem[0x07] == 0x01); }
  for (int bad : {851, 900, 229, 100, 0, 389}) { Fake f; f.heat = bad; Charger<Fake> c(f); c.tick(true, 5); CHECK(!f.on); }  // broken, shorted, 55 C
  for (const Rule &r : RULES) { Fake f; f.stuckAt = r.reg; Charger<Fake> c(f); c.tick(true, 5); CHECK(!f.on); }              // any line that does not stick
  { Fake f; f.stuckAt = CHIP_HOT; Charger<Fake> c(f); c.tick(true, 5); CHECK(!f.on); }
  { Fake f; f.never = true; Charger<Fake> c(f); c.tick(true, 5); CHECK(!f.on && c.sensor() == -1); }
  { Fake f; f.dead = true; Charger<Fake> c(f); c.tick(true, 5); CHECK(!f.on); }
  { Fake f; Charger<Fake> c(f); c.tick(true, 0xFFFFFF00u); CHECK(f.on); c.tick(true, 0xFFFFFF00u + 60000); CHECK(f.on && f.feeds == 1); }  // the clock starts again from 0

  // the dial
  for (float zero : {0.f, 77.f, -170.f, 180.f}) {
    Dial d; d.zero = zero;
    uint32_t t = 0;
    auto at = [&](float deg, uint8_t n, float mt = 43) { const float a = (deg + zero) / 57.29578f; return d.read(mt * cosf(a), mt * sinf(a), n, t += 40); };
    at(0, 5); d.spot = d.nearest(5); CHECK(d.spot == 2 && d.good);
    CHECK(!at(17, 5) && at(19, 5) && d.spot == 3);                  // 15 degrees is the middle, 3 more to change
    CHECK(!at(13, 5) && d.spot == 3 && at(11, 5) && d.spot == 2);
    CHECK(at(60, 5) && d.spot == 4 && at(-60, 5) && d.spot == 0);
    CHECK(at(60, 3) && d.spot == 2 && at(0, 3) && d.spot == 1 && at(-55, 3) && d.spot == 0);
    CHECK(!at(0, 1) && !at(90, 1) && d.spot == 0);
    at(60, 5); CHECK(d.spot == 4 && at(60, 2) && d.spot == 1);      // fewer screens now
    int changes = 0; d.spot = 2; at(0, 5); for (int i = 0; i < 1000; i++) changes += at(15 + (i & 1 ? 2.5f : -2.5f), 5); CHECK(changes == 0);  // shaking on the line
    CHECK(!at(0, 5, 47) && !d.down); at(0, 5, 52); CHECK(d.down);    // pressed: the magnet is closer
    CHECK(!at(40, 5, 52)); at(0, 5, 47); CHECK(d.down); at(0, 5, 43); CHECK(!d.down);
    for (int i = 0; i < 2000; i++) at(0, 5, 43 - i * .003f);         // heat makes the magnet weaker, slowly
    CHECK(!d.down); at(0, 5, 37 * 1.2f); CHECK(d.down);
    at(0, 5, 5); CHECK(!d.good && !d.down);                          // no magnet
  }
  { Dial d; uint32_t t = 0; d.read(52, 0, 3, t); for (int i = 0; i < 50; i++) d.read(43, 0, 3, t += 40); CHECK(!d.down); d.read(52, 0, 3, t += 40); CHECK(d.down); }  // held while it started
  { Dial d; uint32_t t = 0; d.read(43, 0, 3, t); d.read(52, 0, 3, t += 40); CHECK(d.down); while (t < 29000) d.read(52, 0, 3, t += 40); CHECK(d.down); while (t < 35000) d.read(52, 0, 3, t += 40); CHECK(!d.down); }
  printf("%d checks, all good\n", checks);
}
