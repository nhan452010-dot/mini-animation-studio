// Physically based sky (Rayleigh, Mie, ozone, multiple scattering after Hillaire 2020) with ray-marched clouds.
// Output: float32 RGBA; RGB = radiance, A = cloud opacity. mode=latlong (env map) or mode=persp (shot background).
#include "vol.hpp"
static const float RG = 6360, RT = 6460;  // km
static V3 RAY(5.802e-3f, 13.558e-3f, 33.1e-3f), OZO(0.650e-3f, 1.881e-3f, 0.085e-3f);
static float MIES = 3.996e-3f, MIEE = 4.44e-3f, G = 0.8f, HAZEH = 1.2f; static V3 SUNE(20, 19.4f, 18.6f);
struct Med { V3 s, e; float ray, mie; };
static inline Med medium(float h) {
  float r = std::exp(-h / 8.f), m = std::exp(-h / HAZEH), o = std::max(0.f, 1 - std::fabs(h - 25) / 15);
  Med q; q.ray = r; q.mie = m; q.s = RAY * r + V3(MIES * m); q.e = RAY * r + V3(MIEE * m) + OZO * o; return q;
}
static inline float hit(float r, float mu, float R) { float d = r * r * (mu * mu - 1) + R * R; return d < 0 ? -1 : -r * mu + std::sqrt(d); }
static inline bool ground(float r, float mu) { return mu < 0 && r * r * (mu * mu - 1) + RG * RG >= 0; }
static const int TW = 256, TH = 128, MW = 32; static std::vector<V3> TL(TW * TH), ML(MW * MW);
static V3 bil(const std::vector<V3>& t, int w, int h, float u, float v) {
  float x = clampf(u, 0, 1) * (w - 1), y = clampf(v, 0, 1) * (h - 1); int i = std::min((int)x, w - 2), j = std::min((int)y, h - 2); float a = x - i, b = y - j;
  return mix(mix(t[j * w + i], t[j * w + i + 1], a), mix(t[(j + 1) * w + i], t[(j + 1) * w + i + 1], a), b);
}
static V3 trans(float r, float mu) {  // Bruneton mapping
  float H = std::sqrt(RT * RT - RG * RG), rho = std::sqrt(std::max(0.f, r * r - RG * RG)), d = std::max(0.f, hit(r, mu, RT)), dmin = RT - r, dmax = rho + H;
  return bil(TL, TW, TH, (d - dmin) / (dmax - dmin), rho / H);
}
static V3 multi(float h, float mus) { return bil(ML, MW, MW, 0.5f + 0.5f * mus, h / (RT - RG)); }
static float phR(float c) { return 3 / (16 * M_PI) * (1 + c * c); }
static float hg(float c, float g) { float d = 1 + g * g - 2 * g * c; return (1 - g * g) / (4 * M_PI * d * std::sqrt(d)); }
static float phM(float c) { return 3 / (8 * M_PI) * (1 - G * G) * (1 + c * c) / ((2 + G * G) * std::pow(1 + G * G - 2 * G * c, 1.5f)); }
static V3 march(V3 o, V3 d, V3 sun, float tmax, int n, bool ms, V3* Tout, bool iso = false, V3* fms = nullptr) {
  V3 L(0.f), T(1.f), F(0.f); float c = dot(d, sun), pr = iso ? 1 / (4 * M_PI) : phR(c), pm = iso ? 1 / (4 * M_PI) : phM(c), t0 = 0;
  for (int i = 0; i < n; i++) {
    float t1 = tmax * (i + 1.f) * (i + 1.f) / (n * n), t = 0.5f * (t0 + t1), dt = t1 - t0; t0 = t1;
    V3 p = o + d * t; float r = len(p), h = std::max(0.f, r - RG), mus = dot(p, sun) / r; Med m = medium(h);
    V3 Ts = ground(r, mus) ? V3(0.f) : trans(r, mus), S = (RAY * (m.ray * pr) + V3(MIES * m.mie * pm)) * Ts;
    if (ms) S += multi(h, mus) * m.s;
    V3 st = vexp(-m.e * dt), k = (V3(1.f) - st) / (m.e + V3(1e-9f)); L += T * S * k; F += T * m.s * k; T *= st;
  }
  if (Tout) *Tout = T; if (fms) *fms = F; return L;
}
static void luts(V3) {
#pragma omp parallel for
  for (int j = 0; j < TH; j++) for (int i = 0; i < TW; i++) {
    float H = std::sqrt(RT * RT - RG * RG), rho = H * j / (TH - 1), r = std::sqrt(rho * rho + RG * RG), dmin = RT - r, dmax = rho + H, d = dmin + (dmax - dmin) * i / (TW - 1);
    float mu = d == 0 ? 1 : clampf((H * H - rho * rho - d * d) / (2 * r * d), -1, 1); V3 od(0.f); int N = 64;
    for (int k = 0; k < N; k++) { float t = d * (k + .5f) / N; od += medium(std::sqrt(r * r + t * t + 2 * r * mu * t) - RG).e * (d / N); }
    TL[j * TW + i] = vexp(-od);
  }
#pragma omp parallel for
  for (int j = 0; j < MW; j++) for (int i = 0; i < MW; i++) {
    float mus = 2.f * i / (MW - 1) - 1, h = (RT - RG) * j / (MW - 1) * .999f + .005f; V3 sun(std::sqrt(std::max(0.f, 1 - mus * mus)), 0, mus), o(0, 0, RG + h), L(0.f), F(0.f); int N = 8;
    for (int a = 0; a < N; a++) for (int b = 0; b < N; b++) {
      float ct = 1 - 2 * (a + .5f) / N, st = std::sqrt(1 - ct * ct), ph = 2 * M_PI * (b + .5f) / N; V3 d(st * std::cos(ph), st * std::sin(ph), ct); float r = len(o); bool g = ground(r, ct);
      float tm = g ? -r * ct - std::sqrt(std::max(0.f, r * r * (ct * ct - 1) + RG * RG)) : hit(r, ct, RT); V3 T, f, l = march(o, d, sun, tm, 20, false, &T, true, &f);
      if (g) { V3 q = norm(o + d * tm); float m = dot(q, sun); if (m > 0) l += T * trans(RG, m) * (m * .3f / M_PI); }
      L += l; F += f;
    }
    float w = 1.f / (N * N); L = L * w; F = F * w; ML[j * MW + i] = L / (V3(1.f) - F);
  }
}
// ---- clouds (metres, z up, camera near origin)
static Vol BASE, DET; static float COV = .45f, SIG = .05f, Z0 = 1100, Z1 = 3200, WS = 1, SEED = 0, EROD = .35f, WX = 0, WY = 0, DARK = 1, GAIN = 2.2f, UND = 0, TOPL = 0; static std::vector<float> CELLS;
static inline float alt(const V3& p) { return p.z + (p.x * p.x + p.y * p.y) / (2 * 6.36e6f); }
static float cloud(const V3& p, float h, bool detail) {
  if (UND > 0) { V3 b((p.x + WX) * WS / 3900.f, (p.y + WY) * WS / 3900.f, .61f); h += UND * ((BASE.at(b) - .40f) * 2.4f + (BASE.at(b * 3.3f) - .40f) * .8f); }      // lumpy, sagging base
  float hn = (h - Z0) / (Z1 - Z0); if (hn <= 0 || hn >= 1) return 0;
  V3 q((p.x + WX) * WS, (p.y + WY) * WS, h * WS); V3 lo(q.x / 21000.f + SEED, q.y / 21000.f + SEED * .7f, .37f);
  float c = COV + 0.55f * (BASE.at(lo) - .45f) * 2.f, top = 1.f;
  for (size_t i = 0; i + 4 < CELLS.size() + 1 && i + 4 <= CELLS.size() - 1 + 1; i += 5) { if (i + 4 >= CELLS.size()) break; float dx = p.x - CELLS[i], dy = p.y - CELLS[i + 1], g = std::exp(-(dx * dx + dy * dy) / (CELLS[i + 2] * CELLS[i + 2])); c += CELLS[i + 3] * g; top = std::max(top * (1), CELLS[i + 4] * g); }
  if (c <= 0) return 0; c = std::min(c, 1.f);
  float cap = mixf(.30f, 1.f, sat(c * 1.1f)), prof = smooth(0, .07f, hn) * smooth(cap, cap * .35f, hn);
  float n = BASE.at(V3(q.x / 5200.f, q.y / 5200.f, q.z / 5200.f)); float d = remap(n * prof, 1 - c, 1, 0, 1); if (d <= 0) return 0; d = std::min(1.f, d);
  if (detail) { V3 w = V3(q.x / 900.f, q.y / 900.f, q.z / 900.f); float e = .50f * DET.at(w) + .30f * DET.at(w * 3.1f + V3(.3f)) + .20f * DET.at(w * 9.7f + V3(.7f)); e = mixf(1 - e, e, sat(hn * 6)); d = remap(d, (1 - e) * EROD * (1 - .35f * d), 1, 0, 1); }
  return d > 0 ? std::min(1.f, d * GAIN) : 0;
}
int main(int ac, char** av) {
  Args A(ac, av); std::string mode = A.s("mode", "latlong"), out = A.s("out", "sky.raw"); int W = A.i("w", 2048), H = A.i("h", 1024);
  float saz = A.f("sunaz", -50) * M_PI / 180, sel = A.f("sunel", 16) * M_PI / 180, haze = A.f("haze", 2.0f); MIES *= haze; MIEE *= haze; HAZEH = A.f("hazeh", 1.2f);
  V3 sun(std::sin(saz) * std::cos(sel), std::cos(saz) * std::cos(sel), std::sin(sel)); luts(sun);
  COV = A.f("cov", .45f); SIG = A.f("sigma", .05f); Z0 = A.f("z0", 1100); Z1 = A.f("z1", 3200); WS = A.f("cscale", 1); SEED = A.f("seed", 0); EROD = A.f("erode", .35f); WX = A.f("wx", 0); WY = A.f("wy", 0); DARK = A.f("dark", 1); GAIN = A.f("gain", 2.2f); UND = A.f("und", 0); TOPL = A.f("topl", 0); CELLS = A.l("cells");
  float cirrus = A.f("cirrus", 0); int NS = A.i("steps", 150); float cloudFar = A.f("far", 60000), sunscale = A.f("cloudsun", 1);
  bool clouds = COV > -1;
  BASE.alloc(128); DET.alloc(32);
#pragma omp parallel for
  for (int z = 0; z < 128; z++) for (int y = 0; y < 128; y++) for (int x = 0; x < 128; x++) {
    V3 p((x + .5f) / 128, (y + .5f) / 128, (z + .5f) / 128); float pf = .5f + .5f * gfbm(p * 4.f, 4, 5, 3, .55f) * 1.7f, wf = wfbm(p * 4.f, 4, 11);
    float pw = remap(sat(pf), wf - 1, 1, 0, 1), er = wfbm(p * 8.f, 8, 23); BASE.d[(z * 128 + y) * 128 + x] = sat(remap(pw, (1 - er) * .45f - .1f, 1, 0, 1)); }
#pragma omp parallel for
  for (int z = 0; z < 32; z++) for (int y = 0; y < 32; y++) for (int x = 0; x < 32; x++) DET.d[(z * 32 + y) * 32 + x] = wfbm(V3((x + .5f) / 32, (y + .5f) / 32, (z + .5f) / 32) * 4.f, 4, 41);
  // sky-view table
  int SW = 720, SH = 360; std::vector<V3> SV(SW * SH); V3 eye(0, 0, RG + .25f);
#pragma omp parallel for schedule(dynamic)
  for (int j = 0; j < SH; j++) for (int i = 0; i < SW; i++) {
    float v = 2.f * j / (SH - 1) - 1, el = (v < 0 ? -v * v : v * v) * M_PI / 2, az = 2 * M_PI * i / (SW - 1) - M_PI; V3 d(std::sin(az) * std::cos(el), std::cos(az) * std::cos(el), std::sin(el));
    float r = len(eye), tm = ground(r, d.z) ? -r * d.z - std::sqrt(std::max(0.f, r * r * (d.z * d.z - 1) + RG * RG)) : hit(r, d.z, RT); SV[j * SW + i] = march(eye, d, sun, tm, 48, true, nullptr) * SUNE;
  }
  auto sky = [&](V3 d) { float el = std::asin(clampf(d.z, -1, 1)), az = std::atan2(d.x, d.y), v = (el < 0 ? -1 : 1) * std::sqrt(std::fabs(el) / (M_PI / 2)); return bil(SV, SW, SH, (az + M_PI) / (2 * M_PI), .5f + .5f * v); };
  V3 sunCol = trans(RG + .2f, sun.z) * SUNE; printf("SUN %g %g %g\n", sunCol.x, sunCol.y, sunCol.z); V3 zen = sky(V3(0, 0, 1)), hor(0.f); for (int k = 0; k < 16; k++) hor += sky(norm(V3(std::sin(k * .3927f), std::cos(k * .3927f), .12f))) / 16.f;
  printf("ZENITH %g %g %g\nHORIZON %g %g %g\n", zen.x, zen.y, zen.z, hor.x, hor.y, hor.z);
  V3 cr, cu, cf; float f = 1, cx = 0, cy = 0; if (mode == "persp") { auto m = A.l("cam"); cr = V3(m[0], m[1], m[2]); cu = V3(m[3], m[4], m[5]); cf = V3(m[6], m[7], m[8]); f = m[9]; cx = W * .5f; cy = H * .5f; }
  std::vector<float> img((size_t)W * H * 4);
#pragma omp parallel for schedule(dynamic, 4)
  for (int j = 0; j < H; j++) for (int i = 0; i < W; i++) {
    V3 d; if (mode == "persp") d = norm(cr * ((i + .5f - cx) / f) + cu * ((cy - j - .5f) / f) + cf); else { float az = 2 * M_PI * (i + .5f) / W - M_PI, el = M_PI / 2 - M_PI * (j + .5f) / H; d = V3(std::sin(az) * std::cos(el), std::cos(az) * std::cos(el), std::sin(el)); }
    V3 S = sky(d), L(0.f); float T = 1, tc = 0, tw = 0;
    if (clouds && d.z > .004f) {
      float a = (d.x * d.x + d.y * d.y) / (2 * 6.36e6f); auto isect = [&](float z) { return 2 * z / (d.z + std::sqrt(d.z * d.z + 4 * a * z)); };      // stable near the zenith
      float t0 = isect(std::max(150.f, Z0 - 1.4f * UND)), t1 = std::min(isect(Z1), t0 + 26000.f); if (t0 < cloudFar) {
        float big = std::max(45.f, (t1 - t0) / NS), jit = h01(hash3(i, j, 5)), c = dot(d, sun); float t = t0 + big * jit, dt = big; bool fine = false; int miss = 0; float seen = t0;      // long steps through clear air, short ones inside a cloud
        while (T > .004f && t < t1) {
          V3 p = d * t; float h = alt(p); if (!fine) { if (cloud(p, h, false) <= 0) { t += big; continue; } fine = true; miss = 0; seen = t; t = std::max(t0, t - big); dt = clampf(t * .0019f, 9.f, 60.f); t += dt * jit; continue; }
          float dn = cloud(p, h, true); if (dn <= 0) { if (cloud(p, h, false) <= 0) miss++; if (miss * dt > big * 1.2f) { fine = false; t = std::max(t, seen) + big * .5f; continue; } t += dt; continue; } miss = 0; t += dt;
          float od = 0, ls = 55, lt = 0; for (int s = 0; s < 7; s++) { V3 q = p + sun * (lt + ls * .5f); od += cloud(q, alt(q), s < 3) * ls; lt += ls; ls *= 1.75f; }
          float hn = sat((h - Z0) / (Z1 - Z0)), sg = SIG * dn; V3 sc = trans(RG + h * .001f, sun.z) * SUNE * sunscale, E(0.f); float aa = 1, bb = 1, cc = 1;
          for (int o = 0; o < 4; o++) { float ph = mixf(hg(c, .78f * cc), hg(c, -.18f * cc), .35f); E += sc * (aa * ph * std::exp(-od * SIG * bb)); aa *= .52f; bb *= .42f; cc *= .55f; }
          V3 amb = (mix(hor * .55f + V3(sunCol) * .012f, zen * 1.15f, .25f + .75f * hn)) * ((.30f + .70f * hn) * (.45f + .55f * std::exp(-dn * 2.2f))) * DARK;
          if (TOPL > 0) { float ou = 0; for (int s = 0; s < 3; s++) { V3 q = p + V3(0, 0, s == 0 ? 90.f : s == 1 ? 330.f : 900.f); ou += cloud(q, alt(q), false) * (s == 0 ? 180.f : s == 1 ? 320.f : 900.f); } amb = amb * (.55f + TOPL * std::exp(-ou * SIG * .055f)); }      // daylight that filters down through thin places
          V3 Lc = E + amb * (1.f / 1.f) * .55f; float st = std::exp(-sg * dt); L += Lc * (T * (1 - st)); tc += t * T * (1 - st); tw += T * (1 - st); T *= st;
        }
      }
    }
    if (cirrus > 0 && d.z > .02f) { float t = 9000 / d.z; V3 p = d * t; V3 q(p.x / 34000.f + .3f, p.y / 9000.f + .1f, .2f); float n = BASE.at(q) * .6f + BASE.at(q * 2.7f) * .4f, w = smooth(.42f, .95f, n + .25f * BASE.at(V3(p.x / 90000.f, p.y / 90000.f, .6f))) * cirrus * smooth(.02f, .16f, d.z); float c = dot(d, sun); V3 e = sunCol * (hg(c, .7f) * .55f + .035f) + zen * .4f; S = mix(S, e, w * .55f); }
    float Ta = tw > 0 ? std::exp(-(tc / tw) * .001f * (MIEE * 1.6f + .012f)) : 1; float al = 1 - T; V3 R = S * T + (L * Ta + S * (al * (1 - Ta))); float* o = &img[((size_t)j * W + i) * 4]; o[0] = R.x; o[1] = R.y; o[2] = R.z; o[3] = al;
  }
  write_raw(out, img.data(), img.size() * 4); return 0;
}
