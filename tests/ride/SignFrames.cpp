// Feeds the rides from SignRide.java to the real device code and keeps every picture. Usage: sign-frames <signs.bin> <out>
// For each step it keeps 11 pictures: arrow, map, trip, road ahead, then 7 alerts. Last come 6 pictures without a ride.
// Steps are 5 seconds apart, so a big sign stays for two steps.
#include <map>
#include <string>
#include <vector>
#include "../../firmware/nudge/device.h"

SPIClass SPI;
uint8_t SPIClass::transfer(uint8_t) { return 0; }
void digitalWrite(int, int) {}

int main(int, char **a) {
  static const struct { uint8_t kind; const char *one, *two; } alerts[] = {
    {AL_CALL, "Anna", "Incoming"}, {AL_CALL_OUT, "Anna", "Outgoing"}, {AL_SERVICE, "Service road", "Keep left"}, {AL_FLYOVER, "Take flyover", "Keep right"},
    {AL_SLOW, "Slow", "1.5 km ahead"}, {AL_ROUTE, "New route", "4 min longer"}, {AL_BATTERY, "12%", "Phone battery"}};
  FILE *f = fopen(a[1], "rb");
  Panel p(7);
  p.begin();
  std::map<std::string, uint16_t> seen;
  std::string frames;
  std::vector<uint16_t> index;
  std::vector<uint8_t> nav;
  auto keep = [&] {
    std::string g((char *)p.getBuffer(), 12000);
    auto it = seen.find(g);
    if (it == seen.end()) { it = seen.emplace(g, seen.size()).first; frames += g; }
    index.push_back(it->second);
  };
  for (int hi; (hi = fgetc(f)) != EOF;) {
    int steps = hi << 8 | fgetc(f);
    Device d[11];
    for (Device &x : d) x.paired = true;
    d[1].view = 1;  // the map on a new dial
    d[2].view = 2;
    for (int s = 0; s < steps; s++) {
      const uint32_t t = 1000 + s * 5000;
      for (int n = fgetc(f); n--;) {
        uint8_t b[64]; int len = fgetc(f);
        if (len > 64 || (int)fread(b, 1, len, f) != len) return 1;
        if (b[1] == 1 && nav.empty()) nav.assign(b, b + len);
        for (int i = 0; i < 11; i++) if (b[1] != 6 || i == 3) d[i].receive(b, len, t);
      }
      for (int i = 0; i < 11; i++) {
        if (i > 3) {
          const auto &al = alerts[i - 4];
          std::vector<uint8_t> b = {1, 2, 0, al.kind, 4, (uint8_t)strlen(al.one)};
          b.insert(b.end(), al.one, al.one + strlen(al.one)); b.push_back(strlen(al.two)); b.insert(b.end(), al.two, al.two + strlen(al.two));
          d[i].receive(b.data(), b.size(), t);
        }
        d[i].draw(p, t, true);
        keep();
      }
    }
  }
  // ready, waiting, phone lost, new route, no GPS, arrived
  static const int state[] = {STOPPED, -1, GUIDING, REROUTING, NO_GPS, ARRIVED};
  for (int i = 0; i < 6; i++) {
    Device d;
    d.paired = true;
    if (state[i] >= 0) { nav[3] = state[i]; d.receive(nav.data(), nav.size(), 0); }
    d.draw(p, i == 2 ? 6000 : 0, false);
    keep();
  }
  FILE *o = fopen((std::string(a[2]) + ".idx").c_str(), "wb"); fwrite(index.data(), 2, index.size(), o); fclose(o);
  o = fopen((std::string(a[2]) + ".frames").c_str(), "wb"); fwrite(frames.data(), 1, frames.size(), o); fclose(o);
  printf("%zu pictures, %zu different\n", index.size(), seen.size());
}
