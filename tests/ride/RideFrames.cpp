// Feeds a sample ride to the real device code and keeps every picture it draws. Usage: ride-frames <in.bin> <out> <ms per step>
// For each step it draws 20 pictures: first the arrow choice, then the road ahead choice, each with 3 dial positions and 7 alerts.
#include <map>
#include <string>
#include <vector>
#include "../../firmware/nudge/device.h"

SPIClass SPI;
uint8_t SPIClass::transfer(uint8_t) { return 0; }
void digitalWrite(int, int) {}
typedef std::vector<uint8_t> Bytes;

int main(int, char **a) {
  std::vector<std::vector<Bytes>> steps;
  FILE *f = fopen(a[1], "rb");
  for (int n; (n = fgetc(f)) != EOF;) {
    steps.push_back({});
    while (n--) { Bytes b(fgetc(f)); if (fread(b.data(), 1, b.size(), f) != b.size()) return 1; steps.back().push_back(b); }
  }
  fclose(f);
  const uint32_t ms = atoi(a[3]);
  static const struct { uint8_t kind; const char *one, *two; } alerts[] = {
    {AL_SERVICE, "Service road", "Keep left"}, {AL_FLYOVER, "Take flyover", "Keep right"}, {AL_SLOW, "Slow", "1.5 km ahead"},
    {AL_ROUTE, "New route", "4 min longer"}, {AL_CALL, "Anna", "Incoming"}, {AL_CALL_OUT, "Anna", "Outgoing"}, {AL_BATTERY, "12%", "Phone battery"}};

  Panel canvas(7);
  canvas.begin();
  std::map<std::string, uint16_t> seen;
  std::string frames;
  auto keep = [&] {
    std::string s((char *)canvas.getBuffer(), 12000);
    auto it = seen.find(s);
    if (it != seen.end()) return it->second;
    frames += s;
    return seen[s] = seen.size();
  };
  std::vector<uint16_t> index(steps.size() * 20);
  long rows[6] = {};
  for (int col = 0; col < 20; col++) {
    const bool road = col >= 10;
    const int kind = col % 10;
    Device d;
    d.paired = true;
    Panel own(7);
    own.begin();
    for (size_t s = 0; s < steps.size(); s++) {
      const uint32_t t = 1000 + s * ms;
      for (const Bytes &b : steps[s]) if (road || b[1] != 6) d.receive(b.data(), b.size(), t);
      if (kind < 3) d.view = kind;
      else {
        const auto &al = alerts[kind - 3];
        Bytes b = {1, 2, 0, al.kind, 6, (uint8_t)strlen(al.one)};
        b.insert(b.end(), al.one, al.one + strlen(al.one)); b.push_back(strlen(al.two)); b.insert(b.end(), al.two, al.two + strlen(al.two));
        d.receive(b.data(), b.size(), t);
      }
      d.draw(canvas, t, true);
      index[s * 20 + col] = keep();
      if (kind < 3) { d.draw(own, t, true); rows[kind + 3 * road] += own.show(); }
    }
  }
  // waiting, ready, phone lost, new route, no GPS, arrived
  Bytes nav = steps[0][1];
  for (int i = 0; i < 6; i++) {
    Device d;
    d.paired = true;
    if (i) { static const uint8_t state[] = {0, STOPPED, GUIDING, REROUTING, NO_GPS, ARRIVED}; nav[3] = state[i]; d.receive(nav.data(), nav.size(), 0); }
    d.draw(canvas, i == 2 ? 6000 : 0, false);
    index.push_back(keep());
  }
  FILE *o = fopen((std::string(a[2]) + ".idx").c_str(), "wb"); fwrite(index.data(), 2, index.size(), o); fclose(o);
  o = fopen((std::string(a[2]) + ".frames").c_str(), "wb"); fwrite(frames.data(), 1, frames.size(), o); fclose(o);
  printf("%s: %zu steps, %zu different pictures. Screen rows sent for each step: arrow %.0f, road ahead %.0f, map %.0f, trip %.0f\n", a[2], steps.size(), seen.size(),
         rows[0] / (double)steps.size(), rows[3] / (double)steps.size(), rows[1] / (double)steps.size(), rows[2] / (double)steps.size());
}
