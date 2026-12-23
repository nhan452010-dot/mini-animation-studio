// Fire, smoke and dust solver. Collocated state (8 floats per cell), MacCormack advection with clamping, exact projection of the
// face velocities by multigrid-preconditioned CG, fuel -> heat + soot + expansion, buoyancy, drag of a solid height field, open sides.
// Writes per frame two uint8 grids (density, flame; sqrt(value / scale)) to stdout; elements.py packs them into the cache.
#include "vol.hpp"
#include <immintrin.h>
enum { U, V, W, T, FU, SO, DU, FL };          // velocity, heat, fuel, soot, dust, luminous reaction
typedef std::vector<float> Vec;
struct alignas(32) C8 { float c[8]; };

int nx, ny, nz; float vox; V3 org, up, wind; bool openS[6]; float t_now = 0;   // sides: x-, x+, y-, y+, z-, z+
std::vector<short> hgt;                       // solid cells per column
inline size_t id(int i, int j, int k) { return ((size_t)i * ny + j) * nz + k; }

// ---------- pressure: -lap p = b, Dirichlet (p = 0 on the face) on open sides, Neumann on walls and solids ----------
struct Level {
  int nx, ny, nz; size_t sy, sx; bool solid = false; std::vector<short> h; Vec p, b, r;
  size_t at(int i, int j, int k) const { return (size_t)(i + 1) * sx + (size_t)(j + 1) * sy + (k + 1); }
  void init(int a, int c, int d) { nx = a; ny = c; nz = d; sy = nz + 2; sx = sy * (ny + 2); size_t n = sx * (nx + 2); p.assign(n, 0); b.assign(n, 0); r.assign(n, 0); }
  int hh(int i, int j) const { return h[i * ny + j]; }
};
std::vector<Level> L;
// calls f(k, neighbour sum, diagonal) for the fluid cells of column (i, j) of field q
template <bool S, class Fn> inline void column(const Level& l, const float* q, int i, int j, Fn f) {
  const size_t o = l.at(i, j, 0), sx = l.sx, sy = l.sy; const int n = l.nz;
  float d0 = 0; d0 += i > 0 ? 1 : openS[0] * 2; d0 += i < l.nx - 1 ? 1 : openS[1] * 2; d0 += j > 0 ? 1 : openS[2] * 2; d0 += j < l.ny - 1 ? 1 : openS[3] * 2;
  const float lo = openS[4] ? 3 : 1, hi = openS[5] ? 3 : 1; const float* c = q + o;
  if (!S) {
#pragma omp simd
    for (int k = 0; k < n; k++) f(k, o + k, c[k - (ptrdiff_t)sx] + c[k + sx] + c[k - (ptrdiff_t)sy] + c[k + sy] + c[k - 1] + c[k + 1], d0 + (k == 0 ? lo : k == n - 1 ? hi : 2.f));
  } else {
    int h = l.hh(i, j), a = i > 0 ? l.hh(i - 1, j) : 0, b = i < l.nx - 1 ? l.hh(i + 1, j) : 0, e = j > 0 ? l.hh(i, j - 1) : 0, g = j < l.ny - 1 ? l.hh(i, j + 1) : 0;
    const float ea = i > 0 ? 1 : openS[0] * 2, eb = i < l.nx - 1 ? 1 : openS[1] * 2, ee = j > 0 ? 1 : openS[2] * 2, eg = j < l.ny - 1 ? 1 : openS[3] * 2;
#pragma omp simd
    for (int k = h; k < n; k++) {
      float A = k >= a ? ea : 0.f, B = k >= b ? eb : 0.f, E = k >= e ? ee : 0.f, G = k >= g ? eg : 0.f, Z = k > h ? 1.f : (h ? 0.f : lo - 1), Y = k < n - 1 ? 1.f : hi - 1;
      f(k, o + k, (k >= a ? c[k - (ptrdiff_t)sx] : 0.f) + (k >= b ? c[k + sx] : 0.f) + (k >= e ? c[k - (ptrdiff_t)sy] : 0.f) + (k >= g ? c[k + sy] : 0.f) + (k > h ? c[k - 1] : 0.f) + c[k + 1], A + B + E + G + Z + Y + 1e-6f);
    }
  }
}
template <bool S> void smooth_t(Level& l, int col) {
  float* p = l.p.data(); const float* b = l.b.data();
#pragma omp parallel for schedule(static)
  for (int i = 0; i < l.nx; i++) for (int j = 0; j < l.ny; j++) { int q = (i + j + col) & 1; column<S>(l, p, i, j, [&](int k, size_t o, float s, float d) { p[o] = ((k ^ q) & 1) ? p[o] : (b[o] + s) / d; }); }
}
void relax(Level& l, int col) { l.solid ? smooth_t<true>(l, col) : smooth_t<false>(l, col); }
template <bool S> void apply_t(const Level& l, const float* x, const float* b, float* r) {   // r = b - A x (or A x when b is null)
#pragma omp parallel for schedule(static)
  for (int i = 0; i < l.nx; i++) for (int j = 0; j < l.ny; j++) {
    if (b) column<S>(l, x, i, j, [&](int, size_t o, float s, float d) { r[o] = b[o] - (d * x[o] - s); });
    else column<S>(l, x, i, j, [&](int, size_t o, float s, float d) { r[o] = d * x[o] - s; });
  }
}
void apply(const Level& l, const float* x, const float* b, float* r) { l.solid ? apply_t<true>(l, x, b, r) : apply_t<false>(l, x, b, r); }
void vcycle(size_t n) {
  Level& l = L[n];
  if (n + 1 == L.size()) { for (int s = 0; s < 24; s++) relax(l, s & 1); for (int s = 0; s < 24; s++) relax(l, !(s & 1)); return; }
  relax(l, 0); relax(l, 1); apply(l, l.p.data(), l.b.data(), l.r.data());
  Level& c = L[n + 1]; std::fill(c.p.begin(), c.p.end(), 0.f);
#pragma omp parallel for schedule(static)
  for (int i = 0; i < c.nx; i++) for (int j = 0; j < c.ny; j++) { const float *a = &l.r[l.at(2 * i, 2 * j, 0)], *b = a + l.sy, *d = a + l.sx, *e = d + l.sy; float* o = &c.b[c.at(i, j, 0)]; for (int k = 0; k < c.nz; k++) { int m = 2 * k; o[k] = .5f * (a[m] + a[m + 1] + b[m] + b[m + 1] + d[m] + d[m + 1] + e[m] + e[m + 1]); } }
  vcycle(n + 1);
#pragma omp parallel for schedule(static)
  for (int i = 0; i < l.nx; i++) for (int j = 0; j < l.ny; j++) { const float* a = &c.p[c.at(i / 2, j / 2, 0)]; float* o = &l.p[l.at(i, j, 0)]; int h = l.solid ? l.hh(i, j) : 0; for (int k = h; k < l.nz; k++) o[k] += a[k >> 1]; }
  relax(l, 1); relax(l, 0);
}
double pdot(const Vec& a, const Vec& b) { double s = 0;
#pragma omp parallel for reduction(+ : s) schedule(static)
  for (size_t i = 0; i < a.size(); i++) s += a[i] * b[i]; return s; }
Vec X, B, R, Q, D;
int solve(int maxit, float tol) {               // warm-started PCG on X
  Level& l = L[0]; apply(l, X.data(), B.data(), R.data()); double bb = pdot(B, B) + 1e-20, rz = 0; int it = 0;
  for (; it < maxit; it++) {
    if (pdot(R, R) < tol * tol * bb) break;
    std::copy(R.begin(), R.end(), l.b.begin()); std::fill(l.p.begin(), l.p.end(), 0.f); vcycle(0);
    double n = pdot(R, l.p), be = it ? n / rz : 0; rz = n;
#pragma omp parallel for schedule(static)
    for (size_t i = 0; i < D.size(); i++) D[i] = l.p[i] + float(be) * D[i];
    apply(l, D.data(), nullptr, Q.data()); float al = n / (pdot(D, Q) + 1e-30);
#pragma omp parallel for schedule(static)
    for (size_t i = 0; i < D.size(); i++) { X[i] += al * D[i]; R[i] -= al * Q[i]; }
  }
  return it;
}

// ---------- advection ----------
std::vector<C8> A0, A1, A2;
struct Loc { const C8* p; float fx, fy, fz; };
inline Loc loc(const std::vector<C8>& a, float x, float y, float z) {
  x = clampf(x, 0, nx - 1.001f); y = clampf(y, 0, ny - 1.001f); z = clampf(z, 0, nz - 1.001f); int i = x, j = y, k = z; return {&a[id(i, j, k)], x - i, y - j, z - k};
}
inline __m256 tri(const Loc& l) {
  const size_t sy = nz, sx = (size_t)ny * nz; auto g = [&](size_t o) { __m256 a = _mm256_load_ps(l.p[o].c), b = _mm256_load_ps(l.p[o + 1].c); return _mm256_fmadd_ps(_mm256_sub_ps(b, a), _mm256_set1_ps(l.fz), a); };
  __m256 fy = _mm256_set1_ps(l.fy), a = g(0), b = g(sy), c = g(sx), d = g(sx + sy); a = _mm256_fmadd_ps(_mm256_sub_ps(b, a), fy, a); c = _mm256_fmadd_ps(_mm256_sub_ps(d, c), fy, c); return _mm256_fmadd_ps(_mm256_sub_ps(c, a), _mm256_set1_ps(l.fx), a);
}
inline V3 vel(const std::vector<C8>& a, float x, float y, float z) { alignas(32) float q[8]; _mm256_store_ps(q, tri(loc(a, x, y, z))); return {q[0], q[1], q[2]}; }
void advect(float dt) {
  const float s = dt / vox; const size_t sy = nz, sx = (size_t)ny * nz;
#pragma omp parallel for schedule(dynamic, 4)
  for (int i = 0; i < nx; i++) for (int j = 0; j < ny; j++) for (int k = 0; k < nz; k++) {
    size_t o = id(i, j, k); const float* c = A0[o].c; V3 m = vel(A0, i - .5f * s * c[0], j - .5f * s * c[1], k - .5f * s * c[2]);
    _mm256_store_ps(A1[o].c, tri(loc(A0, i - s * m.x, j - s * m.y, k - s * m.z)));
  }
#pragma omp parallel for schedule(dynamic, 4)
  for (int i = 0; i < nx; i++) for (int j = 0; j < ny; j++) for (int k = 0; k < nz; k++) {
    size_t o = id(i, j, k); const float* c = A0[o].c; V3 m = vel(A0, i - .5f * s * c[0], j - .5f * s * c[1], k - .5f * s * c[2]), n = vel(A0, i + .5f * s * c[0], j + .5f * s * c[1], k + .5f * s * c[2]);
    __m256 bk = tri(loc(A1, i + s * n.x, j + s * n.y, k + s * n.z)), h = _mm256_load_ps(A1[o].c), f = _mm256_fmadd_ps(_mm256_set1_ps(.5f), _mm256_sub_ps(_mm256_load_ps(c), bk), h);
    Loc l = loc(A0, i - s * m.x, j - s * m.y, k - s * m.z); __m256 lo = _mm256_load_ps(l.p->c), hi = lo;
    for (size_t q : {size_t(1), sy, sy + 1, sx, sx + 1, sx + sy, sx + sy + 1}) { __m256 v = _mm256_load_ps(l.p[q].c); lo = _mm256_min_ps(lo, v); hi = _mm256_max_ps(hi, v); }
    _mm256_store_ps(A2[o].c, _mm256_min_ps(hi, _mm256_max_ps(lo, f)));
  }
  A0.swap(A2);
}

// ---------- scene ----------
struct Source { int type; V3 c, r, v; float fuel, heat, soot, dust, vmix, nf, ns, thr, div, spread; std::vector<float> env; float rate; };   // type 0: layer on the ground or roof, 1: ellipsoid, 2: burning spray along +x (r = reach, nozzle radius, share of the speed lost at full reach): droplets drag the gas along and feed it with fuel
std::vector<Source> src; float prof, zref, gust; std::vector<V3> curl; const int CN = 64;
V3 tile(V3 p) {                                 // smooth periodic divergence-free noise, about unit variance
  float x = p.x, y = p.y, z = p.z; int i = std::floor(x), j = std::floor(y), k = std::floor(z); float a = x - i, b = y - j, c = z - k; int m = CN - 1; auto g = [&](int u, int v, int w) { return curl[((((i + u) & m) * CN) + ((j + v) & m)) * CN + ((k + w) & m)]; };
  return mix(mix(mix(g(0, 0, 0), g(0, 0, 1), c), mix(g(0, 1, 0), g(0, 1, 1), c), b), mix(mix(g(1, 0, 0), g(1, 0, 1), c), mix(g(1, 1, 0), g(1, 1, 1), c), b), a);
}
void make_curl() {
  Vec p[3]; for (int q = 0; q < 3; q++) { p[q].resize(CN * CN * CN);
#pragma omp parallel for
    for (int i = 0; i < CN; i++) for (int j = 0; j < CN; j++) for (int k = 0; k < CN; k++) p[q][(i * CN + j) * CN + k] = gfbm(V3(i, j, k) * (1.f / 8), CN / 8, 2, 100 + q * 7, .5f); }
  curl.resize(CN * CN * CN); double s = 0; auto g = [&](int q, int i, int j, int k) { int m = CN - 1; return p[q][((i & m) * CN + (j & m)) * CN + (k & m)]; };
  for (int i = 0; i < CN; i++) for (int j = 0; j < CN; j++) for (int k = 0; k < CN; k++) { V3 v(g(2, i, j + 1, k) - g(2, i, j - 1, k) - g(1, i, j, k + 1) + g(1, i, j, k - 1), g(0, i, j, k + 1) - g(0, i, j, k - 1) - g(2, i + 1, j, k) + g(2, i - 1, j, k), g(1, i + 1, j, k) - g(1, i - 1, j, k) - g(0, i, j + 1, k) + g(0, i, j - 1, k)); curl[(i * CN + j) * CN + k] = v; s += dot(v, v); }
  float n = 1 / std::sqrt(s / curl.size() / 3); for (auto& v : curl) v = v * n;
}
V3 ambient(V3 p) {                              // wind profile plus gusts carried by the wind
  float f = prof > 0 ? std::pow(std::max(p.z - org.z, .15f) / zref, prof) : 1; V3 u = wind * f; if (gust > 0) { V3 g = tile((p - wind * t_now) * (1.f / 1.3f) + V3(7, 3, 11)); u += g * (gust * len(u)); } return u;
}
float env_at(const std::vector<float>& e, float t) { if (e.empty()) return 1; if (t <= e[0]) return e[1]; for (size_t i = 2; i < e.size(); i += 2) if (t < e[i]) return mixf(e[i - 1], e[i + 1], (t - e[i - 2]) / (e[i] - e[i - 2])); return e.back(); }

int main(int ac, char** av) {
  Args a(ac, av); vox = a.f("vox", .1f); auto n = a.l("n"); nx = n[0]; ny = n[1]; nz = n[2]; org = a.v("org", V3(0)); up = norm(a.v("up", V3(0, 0, 1))); wind = a.v("wind", V3(0)); auto os = a.l("open"); for (int s = 0; s < 6; s++) openS[s] = os.empty() ? s != 4 : os[s] > 0;
  int frames = a.i("frames", 100), minsub = a.i("minsub", 2), maxsub = a.i("maxsub", 5); prof = a.f("prof", 0); zref = a.f("zref", 6); gust = a.f("gust", 0);
  float cflm = a.f("cfl", 3), buoy = a.f("buoy", 22), burn = a.f("burn", 2.2f), rich = a.f("rich", .25f), heat = a.f("heat", 1.6f), ysoot = a.f("ysoot", .5f), expn = a.f("expn", 1.5f), rad = a.f("rad", 1.2f), cool = a.f("cool", .35f), flup = a.f("flup", 5), fldn = a.f("fldn", 2.6f), conf = a.f("conf", .3f), force = a.f("force", 6), fscale = a.f("fscale", .35f), wsoot = a.f("wsoot", .3f), wdust = a.f("wdust", 1.2f), sdec = a.f("sdec", .15f), ddec = a.f("ddec", .1f), drag = a.f("drag", 1), ero = a.f("ero", 0), eth = a.f("eth", 4), erad = a.f("erad", 1e9f), sdens = a.f("sdens", 1.5f), sflame = a.f("sflame", 1.2f), ftop = a.f("ftop", 6), fside = a.f("fside", 1.2f), tol = a.f("tol", .02f), warm = a.f("warm", 0), core = a.f("core", .8f), dforce = a.f("dforce", 0), fmix = a.f("fmix", .05f), etime = a.f("etime", 1e9f); int sponge = a.i("sponge", 8);
  for (int s = 0; s < 12; s++) { std::string k = "s" + std::to_string(s); auto q = a.l(k.c_str()); if (q.empty()) continue; Source z; z.type = q[0]; z.c = {q[1], q[2], q[3]}; z.r = {q[4], q[5], q[6]}; z.v = {q[7], q[8], q[9]}; z.fuel = q[10]; z.heat = q[11]; z.soot = q[12]; z.dust = q[13]; z.vmix = q[14]; z.nf = q[15]; z.ns = q[16]; z.thr = q[17]; z.div = q[18]; z.spread = q[19]; z.rate = q[20]; z.env = a.l(("e" + std::to_string(s)).c_str()); src.push_back(z); }
  size_t N = (size_t)nx * ny * nz; A0.assign(N, C8{}); A1 = A0; A2 = A0; hgt.assign(nx * ny, 0); make_curl(); std::vector<float> heatrel(N, 0.f), lat(N);
  auto pos = [&](int i, int j, int k) { return org + V3(i + .5f, j + .5f, k + .5f) * vox; };
  auto gab = a.l("gable");                       // half length x, half width y, eaves z, ridge z, wall inset
  if (!gab.empty()) for (int i = 0; i < nx; i++) for (int j = 0; j < ny; j++) { V3 p = pos(i, j, 0); float h = std::max(0.f, 1 - std::fabs(p.y) / gab[1]); if (std::fabs(p.x) < gab[0] && h > 0) hgt[i * ny + j] = std::lround((gab[2] + h * (gab[3] - gab[2]) - org.z) / vox); }
  bool solid = false; for (short h : hgt) solid |= h > 0;
  { int x = nx, y = ny, z = nz; std::vector<short> h = hgt; for (;;) { L.emplace_back(); Level& l = L.back(); l.init(x, y, z); l.solid = solid; l.h = h; if ((x | y | z) & 1 || std::min({x, y, z}) <= 4) break; std::vector<short> c(x / 2 * (y / 2)); for (int i = 0; i < x / 2; i++) for (int j = 0; j < y / 2; j++) c[i * (y / 2) + j] = (h[2 * i * y + 2 * j] + h[2 * i * y + 2 * j + 1] + h[(2 * i + 1) * y + 2 * j] + h[(2 * i + 1) * y + 2 * j + 1] + 4) / 8; h = c; x /= 2; y /= 2; z /= 2; } }
  X.assign(L[0].p.size(), 0.f); B = R = Q = D = X; std::vector<uint8_t> out(2 * N);
#pragma omp parallel for
  for (int i = 0; i < nx; i++) for (int j = 0; j < ny; j++) for (int k = hgt[i * ny + j]; k < nz; k++) { V3 v = ambient(pos(i, j, k)); float* c = A0[id(i, j, k)].c; c[0] = v.x; c[1] = v.y; c[2] = v.z; }
  double t0 = omp_get_wtime(); const size_t sy = nz, sx = (size_t)ny * nz; int ntot = frames + int(warm * 30); t_now = -int(warm * 30) / 30.f;
  for (int fr = 0; fr < ntot; fr++) {
    float vm = 0;
#pragma omp parallel for reduction(max : vm)
    for (size_t o = 0; o < N; o++) { const float* c = A0[o].c; vm = std::max(vm, std::max(std::fabs(c[0]), std::max(std::fabs(c[1]), std::fabs(c[2])))); }
    for (auto& s : src) vm = std::max(vm, len(s.v) * env_at(s.env, t_now) * (s.vmix > 0));
    int sub = clampf(std::ceil(vm / 30 / vox / cflm), minsub, maxsub), its = 0; float dt = 1 / 30.f / sub;
    for (int ss = 0; ss < sub; ss++) {
      advect(dt); t_now += dt;
      // vorticity magnitude for the confinement
      if (conf > 0)
#pragma omp parallel for schedule(static)
        for (int i = 1; i < nx - 1; i++) for (int j = 1; j < ny - 1; j++) for (int k = 1; k < nz - 1; k++) { const C8* c = &A0[id(i, j, k)]; V3 w(c[sy].c[2] - c[-(ptrdiff_t)sy].c[2] - c[1].c[1] + c[-1].c[1], c[1].c[0] - c[-1].c[0] - c[sx].c[2] + c[-(ptrdiff_t)sx].c[2], c[sx].c[1] - c[-(ptrdiff_t)sx].c[1] - c[sy].c[0] + c[-(ptrdiff_t)sy].c[0]); lat[id(i, j, k)] = len(w) * (.5f / vox); }
      // forces and combustion
#pragma omp parallel for schedule(dynamic, 4)
      for (int i = 0; i < nx; i++) for (int j = 0; j < ny; j++) for (int k = 0; k < nz; k++) {
        size_t o = id(i, j, k); float* c = A2[o].c; const float* q = A0[o].c; int h = hgt[i * ny + j]; heatrel[o] = 0;
        if (k < h) { for (int m = 0; m < 8; m++) c[m] = 0; continue; }
        for (int m = 0; m < 8; m++) c[m] = q[m];
        V3 f = up * (buoy * c[T] - wsoot * c[SO] - wdust * c[DU]); float hot = std::max(std::max(c[FL], std::min(1.f, .5f * c[T])), std::min(1.f, 2 * (c[DU] + dforce * c[SO])) * std::min(1.f, (std::fabs(c[0]) + std::fabs(c[1]) + std::fabs(c[2])) * .12f));
        if (conf > 0 && i > 1 && j > 1 && k > 1 && i < nx - 2 && j < ny - 2 && k < nz - 2 && k > h + 1) {
          V3 g(lat[o + sx] - lat[o - sx], lat[o + sy] - lat[o - sy], lat[o + 1] - lat[o - 1]); const C8* e = &A0[o]; V3 w(e[sy].c[2] - e[-(ptrdiff_t)sy].c[2] - e[1].c[1] + e[-1].c[1], e[1].c[0] - e[-1].c[0] - e[sx].c[2] + e[-(ptrdiff_t)sx].c[2], e[sx].c[1] - e[-(ptrdiff_t)sx].c[1] - e[sy].c[0] + e[-(ptrdiff_t)sy].c[0]);
          float gl = len(g); if (gl > 1e-4f) f += cross(g / gl, w * .5f) * (conf * (.35f + .65f * sat(hot + c[SO] + c[DU])));
        }
        if (force > 0 && hot > .03f) f += tile((V3(i, j, k) * vox - up * (4.5f * t_now) - wind * (.6f * t_now)) * (1.f / fscale * 4)) * (force * hot);
        c[0] += f.x * dt; c[1] += f.y * dt; c[2] += f.z * dt;
        if (c[FU] > 0) { float mx = rich + (1 - rich) * sat(1.35f * (1 - c[FU])), df = std::min(c[FU], burn * mx * dt); c[FU] -= df; c[T] = std::min(1.5f, c[T] + heat * df); c[SO] += ysoot * df * (.4f + 1.2f * c[FU]); c[FL] = std::min(1.f, c[FL] + flup * df * (1.05f - c[FL])); heatrel[o] = expn * df / dt; }
        float t2 = c[T] * c[T]; c[T] = std::max(0.f, c[T] - dt * (rad * t2 * t2 + cool * c[T])); c[FL] = std::max(0.f, c[FL] - dt * fldn * (1 - .4f * c[FL])); c[SO] *= 1 - sdec * dt; c[DU] *= 1 - ddec * dt;
        if (k == h && drag > 0) { float s = 1 / (1 + dt * drag * std::hypot(c[0], c[1]) * .02f / vox); c[0] *= s; c[1] *= s; if (ero > 0 && t_now < etime) { V3 p = pos(i, j, k); float r = std::hypot(p.x, p.y), sp = std::hypot(c[0], c[1]); if (r < erad && sp > eth) { float w = gfbm(V3(p.x * 1.1f, p.y * 1.1f, 2.5f * t_now), 0, 4, 5, .6f) * 3 + .6f; c[DU] = std::min(3.f, c[DU] + ero * dt * (sp - eth) * clampf(w, .04f, 2) * smooth(erad, erad * .7f, r)); } } }
        int e = 1 << 20; if (openS[0]) e = std::min(e, i); if (openS[1]) e = std::min(e, nx - 1 - i); if (openS[2]) e = std::min(e, j); if (openS[3]) e = std::min(e, ny - 1 - j); if (openS[4]) e = std::min(e, k); if (openS[5]) e = std::min(e, nz - 1 - k);
        if (e < sponge) { float s = 1 - e / float(sponge), g = 1 - std::exp(-dt * 14 * s * s), d = 1 - dt * 5 * s * s; V3 am = ambient(pos(i, j, k)); bool top = openS[5] && e == nz - 1 - k; if (top) g *= .15f; c[0] += (am.x - c[0]) * g; c[1] += (am.y - c[1]) * g; c[2] += (am.z - c[2]) * g; c[T] *= d; if (!top) { c[SO] *= d; c[DU] *= d; } }
      }
      A0.swap(A2);
      for (auto& s : src) {
        float en = env_at(s.env, t_now); if (en <= 0) continue; V3 ax = len(s.v) > 0 ? norm(s.v) : up;
        if (s.type == 2) {
          float ts = 0; for (size_t q = 0; q + 2 < s.env.size() && s.env[q + 1] <= 0; q += 2) ts = s.env[q]; const float V0 = s.v.x, Ls = s.r.x, front = Ls / s.r.z * (1 - std::exp(-V0 * s.r.z / Ls * std::max(0.f, t_now - ts)));
          int i0 = std::max(0.f, (s.c.x - org.x) / vox), i1 = std::min<float>(nx, (s.c.x + std::min(front, Ls) - org.x) / vox + 1);
#pragma omp parallel for schedule(dynamic, 2)
          for (int i = i0; i < i1; i++) {
            float x = org.x + (i + .5f) * vox - s.c.x, R = s.r.y + s.spread * x, sp = V0 * (1 - s.r.z * x / Ls);
            for (int j = std::max(0.f, (s.c.y - R - org.y) / vox); j < std::min<float>(ny, (s.c.y + R - org.y) / vox + 1); j++) for (int k = std::max(0.f, (s.c.z - R - org.z) / vox); k < std::min<float>(nz, (s.c.z + R - org.z) / vox + 1); k++) {
              V3 q = pos(i, j, k) - s.c; float rr = std::hypot(q.y, q.z) / R, m = smooth(1, .35f, rr); if (m <= 0) continue; float ns = gfbm(V3((x - V0 * .8f * t_now) * s.nf * .5f, q.y * s.nf / (.5f + .12f * x), q.z * s.nf / (.5f + .12f * x)), 0, 3, 41, .55f), w = smooth(s.thr - .25f, s.thr + .25f, .5f + .9f * ns);
              float* c = A0[id(i, j, k)].c; m *= std::min(1.f, en) * smooth(1, .55f, x / Ls) * smooth(0, 2, front - x + .3f + .09f * Ls * ns * smooth(0, 6, x)); float near = smooth(2.5f, .5f, x), g = 1 - std::exp(-dt * m * mixf(s.vmix * (.1f + .9f * w), 250, near)), r = 1 - std::exp(-dt * m * mixf(s.rate * w, 200, near));
              c[0] += (sp - c[0]) * g; c[1] += (sp * s.spread * q.y / R - c[1]) * g; c[2] += (sp * s.spread * q.z / R - c[2]) * g; if (c[FU] < s.fuel) c[FU] += (s.fuel - c[FU]) * r; if (c[T] < s.heat) c[T] += (s.heat - c[T]) * r; c[FL] = std::max(c[FL], std::min(.5f, c[FU]) * near); heatrel[id(i, j, k)] += s.div * m * w;
            }
          }
          continue;
        }
        int i0 = std::max(0.f, (s.c.x - s.r.x - org.x) / vox - 1), i1 = std::min<float>(nx, (s.c.x + s.r.x - org.x) / vox + 2), j0 = std::max(0.f, (s.c.y - s.r.y - org.y) / vox - 1), j1 = std::min<float>(ny, (s.c.y + s.r.y - org.y) / vox + 2);
#pragma omp parallel for schedule(dynamic, 2)
        for (int i = i0; i < i1; i++) for (int j = j0; j < j1; j++) {
          int h = hgt[i * ny + j], k0 = h, k1 = nz; if (s.type == 0) k1 = std::min<float>(nz, h + std::max(1.f, 1.1f * s.r.z / vox)); else k0 = std::max<float>(h, (s.c.z - s.r.z - org.z) / vox - 1), k1 = std::min<float>(nz, (s.c.z + s.r.z - org.z) / vox + 2);
          for (int k = k0; k < k1; k++) {
            V3 p = pos(i, j, k), q = p - s.c, e = q / s.r; float m = s.type == 0 ? smooth(1, .75f, std::fabs(e.x)) * smooth(1, .75f, std::fabs(e.y)) * smooth(1.1f, .4f, (p.z - org.z - h * vox) / s.r.z) : smooth(1.08f, .82f, len(e)); if (m <= 0) continue;
            float w = 1; if (s.nf > 0) { V3 np = p * s.nf; np = s.type == 0 ? V3(np.x, np.y, s.ns * t_now) : np - ax * (s.ns * t_now); w = smooth(s.thr - .25f, s.thr + .25f, .5f + .9f * gfbm(np, 0, 3, 17 + (&s - &src[0]) * 5, .55f)); }
            m *= w * std::min(1.f, en); float* c = A0[id(i, j, k)].c, r = 1 - std::exp(-s.rate * dt * m); auto to = [&](int f, float v) { if (v > c[f]) c[f] += (v - c[f]) * r; };
            to(FU, s.fuel); to(T, s.heat); to(SO, s.soot); to(DU, s.dust); if (s.fuel > 0) to(FL, .5f * s.heat);
            if (s.vmix > 0) { V3 rad3 = q - ax * dot(q, ax), v = s.v * en + rad3 * (s.spread * len(s.v) * en); float g = 1 - std::exp(-s.vmix * dt * m); c[0] += (v.x - c[0]) * g; c[1] += (v.y - c[1]) * g; c[2] += (v.z - c[2]) * g; }
            heatrel[id(i, j, k)] += s.div * m * std::max(1.f, en);
          }
        }
      }
      // projection: face velocity = mean of the two cells, 0 on walls; cells receive the mean of the face corrections, plus a share fmix of the mean of the faces themselves, which damps the checkerboard of a collocated grid
      const Level& l = L[0];
      auto faces = [&](int i, int j, int k, float f[6], bool op[6]) {
        const float* c = A0[id(i, j, k)].c; auto H = [&](int a, int b) { return k >= hgt[a * ny + b]; };
        op[0] = i ? H(i - 1, j) : openS[0]; op[1] = i < nx - 1 ? H(i + 1, j) : openS[1]; op[2] = j ? H(i, j - 1) : openS[2]; op[3] = j < ny - 1 ? H(i, j + 1) : openS[3]; op[4] = k ? k > hgt[i * ny + j] : openS[4]; op[5] = k < nz - 1 ? true : openS[5];
        const C8* q = &A0[id(i, j, k)]; f[0] = i ? .5f * (c[0] + q[-(ptrdiff_t)sx].c[0]) : c[0]; f[1] = i < nx - 1 ? .5f * (c[0] + q[sx].c[0]) : c[0]; f[2] = j ? .5f * (c[1] + q[-(ptrdiff_t)sy].c[1]) : c[1]; f[3] = j < ny - 1 ? .5f * (c[1] + q[sy].c[1]) : c[1]; f[4] = k ? .5f * (c[2] + q[-1].c[2]) : c[2]; f[5] = k < nz - 1 ? .5f * (c[2] + q[1].c[2]) : c[2];
        for (int m = 0; m < 6; m++) if (!op[m]) f[m] = 0;
      };
#pragma omp parallel for schedule(static)
      for (int i = 0; i < nx; i++) for (int j = 0; j < ny; j++) for (int k = hgt[i * ny + j]; k < nz; k++) { float f[6]; bool op[6]; faces(i, j, k, f, op); B[l.at(i, j, k)] = heatrel[id(i, j, k)] * vox - (f[1] - f[0] + f[3] - f[2] + f[5] - f[4]); }
      its += solve(6, tol);
#pragma omp parallel for schedule(static)
      for (int i = 0; i < nx; i++) for (int j = 0; j < ny; j++) for (int k = 0; k < nz; k++) {
        size_t o = id(i, j, k); float* c = A2[o].c; for (int m = 0; m < 8; m++) c[m] = A0[o].c[m]; if (k < hgt[i * ny + j]) continue;
        float f[6]; bool op[6]; faces(i, j, k, f, op); size_t q = l.at(i, j, k); const float* p = &X[q]; const float P = *p; const ptrdiff_t st[3] = {(ptrdiff_t)l.sx, (ptrdiff_t)l.sy, 1}; const bool bd[6] = {i == 0, i == nx - 1, j == 0, j == ny - 1, k == 0, k == nz - 1};
        for (int d = 0; d < 3; d++) {
          float gl = !op[2 * d] ? c[d] : bd[2 * d] ? 2 * P : P - p[-st[d]], gr = !op[2 * d + 1] ? c[d] : bd[2 * d + 1] ? -2 * P : p[st[d]] - P;
          float fl = op[2 * d] ? f[2 * d] - gl : 0, fr2 = op[2 * d + 1] ? f[2 * d + 1] - gr : 0; c[d] = (1 - fmix) * (c[d] - .5f * (gl + gr)) + fmix * .5f * (fl + fr2);
        }
      }
      A0.swap(A2);
    }
    if (fr < ntot - frames) continue;
    float md = 0, mf = 0; double sd = 0, sf = 0; uint8_t* o8 = out.data();
#pragma omp parallel for reduction(max : md, mf) reduction(+ : sd, sf)
    for (int i = 0; i < nx; i++) for (int j = 0; j < ny; j++) for (int k = 0; k < nz; k++) {
      size_t o = id(i, j, k); const float* c = A0[o].c; auto ed = [&](int s, int q, float w) { return openS[s] ? smooth(.5f, 1, (q + .5f) * vox / w * .5f + .4f) : 1.f; };
      float fd = ed(0, i, fside) * ed(1, nx - 1 - i, fside) * ed(2, j, fside) * ed(3, ny - 1 - j, fside) * ed(4, k, fside) * (openS[5] ? smooth(0, 1, (nz - 1 - k) * vox / ftop) : 1.f), d = (c[SO] + c[DU]) * fd, f = c[FL] * (1 - core * smooth(.2f, .75f, c[FU])) * fd; md = std::max(md, d); mf = std::max(mf, f); sd += d; sf += f;
      o8[o] = std::min(255.f, 255 * std::sqrt(d / sdens) + .5f); o8[N + o] = std::min(255.f, 255 * std::sqrt(f / sflame) + .5f); if (o8[o] < 3) o8[o] = 0; if (o8[N + o] < 3) o8[N + o] = 0;
    }
    fwrite(o8, 1, 2 * N, stdout); fflush(stdout); int f0 = fr - (ntot - frames) + 1; double el = omp_get_wtime() - t0;
    if (f0 % 5 == 0 || f0 == 1) fprintf(stderr, "frame %d/%d sub %d cg %.1f vmax %.1f dens max %.2f sum %.0f flame max %.2f sum %.0f | %.2f s/frame\n", f0, frames, sub, its / float(sub), vm, md, sd * vox * vox * vox, mf, sf * vox * vox * vox, el / (fr + 1));
  }
}
