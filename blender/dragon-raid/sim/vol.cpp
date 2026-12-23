// Volume ray marcher for the cached fire, smoke and dust. All instances of a picture are marched together on one depth lattice that does not
// depend on zmin/zmax, so slabs compose exactly. Light: sun and sky optical depth on half-resolution grids (swept, shared between instances),
// fire glow as a sum of Gaussians that approximates 1 / (4 pi r^2).
#include "../comp/common.hpp"
#include <immintrin.h>
#include <omp.h>
typedef std::vector<F> Vec;
struct Mip { int n[3]; std::vector<uint8_t> v; };
struct Grid { int n[3], b[3], h[3]; std::vector<uint8_t> v, skip; Vec d, f; std::vector<Mip> mip; };   // v: interleaved (density, flame) codes; skip: distance to the next used brick; d, f: decoded half-resolution means; mip: the codes at 1/2, 1/4, 1/8, .. resolution, for elements so far away that a pixel covers several voxels
struct InstC { Grid* g; F vox, org[3], W2L[12], L2W[12], sd, sf, ext, fext, dens, emis, fade, smoke[3]; int ramp; F bend[4]; int mip; F soft, hot; };   // bend: the element follows a curve along its x axis: y += b0 x^2 + b1 x^3, z += b2 x^2 + b3 x^3 (metres, x > 0)
struct alignas(32) Cell { F v[8]; };                                             // optical depth to sun and up (all instances), glow rgb, the same depths of this instance alone
struct Inst { InstC c; F scale, lo[3], hi[3], blo[3], bhi[3], slope; bool bent; std::vector<Cell> L; Vec em; int q[3]; };   // lo, hi: box of the grid; blo, bhi: box around the bent grid; slope: steepest part of the bend
static inline void bend(const F* b, F x, F& y, F& z) { if (x > 0) { F q = x * x; y += q * (b[0] + b[1] * x); z += q * (b[2] + b[3] * x); } }
struct Stage { std::vector<Inst> in; F sun[3]; };
const int BR = 8;
static inline F dec(F s, F q) { q *= 1 / 255.f; return s * q * q; }

API Grid* grid_make(const uint8_t* a, const uint8_t* b, F w, const int* n) {      // a, b: density grid followed by flame grid of two frames, blended by w
  Grid* g = new Grid; size_t N = 1; for (int i = 0; i < 3; i++) { g->n[i] = n[i]; g->b[i] = (n[i] + BR - 1) / BR; g->h[i] = n[i] / 2; N *= n[i]; }
  g->v.resize(2 * N + 64); int wb = int(w * 256 + .5f);
#pragma omp parallel for schedule(static)
  for (size_t o = 0; o < N; o++) { g->v[2 * o] = (a[o] * (256 - wb) + b[o] * wb + 128) >> 8; g->v[2 * o + 1] = (a[N + o] * (256 - wb) + b[N + o] * wb + 128) >> 8; }
  const int *B = g->b, *h = g->h; g->skip.assign((size_t)B[0] * B[1] * B[2], 15); g->d.resize((size_t)h[0] * h[1] * h[2]); g->f = g->d; const uint8_t* v = g->v.data();
  auto at = [&](int i, int j, int k) { return 2 * (((size_t)i * n[1] + j) * n[2] + k); };
#pragma omp parallel for schedule(static)
  for (int i = 0; i < B[0]; i++) for (int j = 0; j < B[1]; j++) for (int k = 0; k < B[2]; k++) {
    int m = 0; for (int x = std::max(0, i * BR - 2); x < std::min(n[0], i * BR + BR + 2); x++) for (int y = std::max(0, j * BR - 2); y < std::min(n[1], j * BR + BR + 2); y++) { int z0 = std::max(0, k * BR - 2), z1 = std::min(n[2], k * BR + BR + 2); const uint8_t* p = v + at(x, y, z0); for (int z = 0; z < 2 * (z1 - z0); z++) m |= p[z]; }
    if (m) g->skip[(i * B[1] + j) * B[2] + k] = 0;
  }
  std::vector<uint8_t> s = g->skip; for (int r = 1; r < 12; r++) { std::vector<uint8_t> t = s; for (int i = 0; i < B[0]; i++) for (int j = 0; j < B[1]; j++) for (int k = 0; k < B[2]; k++) { size_t o = (i * B[1] + j) * B[2] + k; if (s[o] != 15) continue; bool hit = false; for (int x = std::max(0, i - 1); x <= std::min(B[0] - 1, i + 1) && !hit; x++) for (int y = std::max(0, j - 1); y <= std::min(B[1] - 1, j + 1) && !hit; y++) for (int z = std::max(0, k - 1); z <= std::min(B[2] - 1, k + 1); z++) if (s[(x * B[1] + y) * B[2] + z] != 15) { hit = true; break; } if (hit) t[o] = r; } s.swap(t); }
  g->skip = s;
#pragma omp parallel for schedule(static)
  for (int i = 0; i < h[0]; i++) for (int j = 0; j < h[1]; j++) for (int k = 0; k < h[2]; k++) { F d = 0, f = 0; for (int x = 0; x < 2; x++) for (int y = 0; y < 2; y++) { const uint8_t* p = v + at(2 * i + x, 2 * j + y, 2 * k); d += p[0] * p[0] + p[2] * p[2]; f += p[1] * p[1] + p[3] * p[3]; } size_t o = ((size_t)i * h[1] + j) * h[2] + k; g->d[o] = d / (8 * 65025.f); g->f[o] = f / (8 * 65025.f); }
  return g;
}
API void grid_free(Grid* g) { delete g; }
static void mips(Grid& g) {                                                       // density: mean; flame: fourth-power mean of the codes, which keeps the light of thin filaments
  const int* n = g.n; const uint8_t* v = g.v.data(); g.mip.reserve(4);
  for (int l = 0; l < 4; l++) {
    Mip m; for (int a = 0; a < 3; a++) m.n[a] = std::max(2, (n[a] + 1) / 2); m.v.assign(2 * (size_t)m.n[0] * m.n[1] * m.n[2] + 64, 0);
#pragma omp parallel for schedule(static)
    for (int i = 0; i < m.n[0]; i++) for (int j = 0; j < m.n[1]; j++) for (int k = 0; k < m.n[2]; k++) {
      F d = 0, f = 0; for (int x = 0; x < 2; x++) for (int y = 0; y < 2; y++) for (int z = 0; z < 2; z++) { const uint8_t* p = v + 2 * (((size_t)std::min(2 * i + x, n[0] - 1) * n[1] + std::min(2 * j + y, n[1] - 1)) * n[2] + std::min(2 * k + z, n[2] - 1)); F a = p[0], b = F(p[1]) * p[1]; d += a * a; f += b * b; }
      uint8_t* o = &m.v[2 * (((size_t)i * m.n[1] + j) * m.n[2] + k)]; o[0] = uint8_t(sqrtf(d / 8) + .5f); o[1] = uint8_t(sqrtf(sqrtf(f / 8)) + .5f);
    }
    g.mip.push_back(std::move(m)); n = g.mip.back().n; v = g.mip.back().v.data(); if (n[0] < 8 && n[1] < 8 && n[2] < 8) break;
  }
}

// flame strength x -> opacity weight (returned) and source radiance: edge, body, core
static const F RAMP[2][3][3] = {{{.8f * 4, .08f * 4, .01f * 4}, {15, .30f * 15, .05f * 15}, {40, .62f * 40, .22f * 40}}, {{.13f * 3, .004f * 3, .58f * 3}, {.40f * 11, .045f * 11, 11}, {.80f * 40, .42f * 40, 40}}};
static inline F flame(int r, F x, F c[3]) { F a = sst(.10f, .42f, x), b = sst(.58f, 1.1f, x); for (int i = 0; i < 3; i++) c[i] = mixf(mixf(RAMP[r][0][i], RAMP[r][1][i], a), RAMP[r][2][i], b); return sst(.08f, .5f, x) * (.35f + .65f * x); }

static void blur(Vec& a, const int n[3], F s) {                                   // separable Gaussian, zero outside
  int r = std::max(1, int(2.6f * s)); std::vector<F> w(r + 1); F t = 0; for (int i = 0; i <= r; i++) { w[i] = expf(-.5f * i * i / (s * s)); t += i ? 2 * w[i] : w[i]; } for (F& x : w) x /= t;
  size_t st[3] = {(size_t)n[1] * n[2], (size_t)n[2], 1}; Vec o(a.size());
  for (int ax = 0; ax < 3; ax++) {
    int u = (ax + 1) % 3, v = (ax + 2) % 3;
#pragma omp parallel for schedule(static)
    for (int i = 0; i < n[u]; i++) for (int j = 0; j < n[v]; j++) { size_t b = i * st[u] + j * st[v]; for (int k = 0; k < n[ax]; k++) { F q = 0; for (int m = std::max(-r, -k); m <= std::min(r, n[ax] - 1 - k); m++) q += w[abs(m)] * a[b + (k + m) * st[ax]]; o[b + k * st[ax]] = q; } }
    a.swap(o);
  }
}
// optical depth from every half-resolution cell towards direction s (local), swept slice by slice; widen > 0 blurs each slice (sky cone)
static void sweep(const Vec& sig, const int n[3], const F s[3], F cell, F widen, Vec& tau) {
  int a = 0; for (int i = 1; i < 3; i++) if (fabsf(s[i]) > fabsf(s[a])) a = i; int u = (a + 1) % 3, v = (a + 2) % 3; size_t st[3] = {(size_t)n[1] * n[2], (size_t)n[2], 1}; tau.assign(sig.size(), 0);
  F du = s[u] / fabsf(s[a]), dv = s[v] / fabsf(s[a]), len = cell / fabsf(s[a]); int dir = s[a] > 0 ? 1 : -1, nu = n[u], nv = n[v]; Vec prev((size_t)nu * nv, 0), cur = prev, sp = prev;
  for (int q = 0; q < n[a]; q++) {
    int k = dir > 0 ? n[a] - 1 - q : q;
#pragma omp parallel for schedule(static)
    for (int i = 0; i < nu; i++) for (int j = 0; j < nv; j++) {
      auto lk = [&](F x, F y) { if (x < -1 || y < -1 || x > nu || y > nv) return 0.f; x += 1; y += 1; int ix = x, iy = y; F fx = x - ix, fy = y - iy; auto g = [&](int p, int r) { p--; r--; return p < 0 || r < 0 || p >= nu || r >= nv ? 0.f : prev[p * nv + r] + .5f * len * sp[p * nv + r]; }; return mixf(mixf(g(ix, iy), g(ix, iy + 1), fy), mixf(g(ix + 1, iy), g(ix + 1, iy + 1), fy), fx); };
      F x = i + du, y = j + dv, t = widen > 0 ? .4f * lk(x, y) + .15f * (lk(x + widen, y) + lk(x - widen, y) + lk(x, y + widen) + lk(x, y - widen)) : lk(x, y); size_t o = i * st[u] + j * st[v] + k * st[a]; cur[i * nv + j] = t + .5f * len * sig[o]; tau[o] = cur[i * nv + j];
    }
    for (int i = 0; i < nu; i++) for (int j = 0; j < nv; j++) sp[i * nv + j] = sig[i * st[u] + j * st[v] + k * st[a]]; prev.swap(cur);
  }
}
static inline void xf(const F* M, const F* p, F w, F* o) { for (int i = 0; i < 3; i++) o[i] = M[4 * i] * p[0] + M[4 * i + 1] * p[1] + M[4 * i + 2] * p[2] + M[4 * i + 3] * w; }
static inline __m256 lit(const Inst& I, const F l[3]) {                            // light grid at a local point (metres)
  const int* n = I.c.g->h; F q[3]; int i[3]; for (int a = 0; a < 3; a++) { q[a] = cl((l[a] - I.c.org[a]) / (2 * I.c.vox) - .5f, 0, n[a] - 1.001f); i[a] = q[a]; q[a] -= i[a]; }
  const Cell* p = &I.L[((size_t)i[0] * n[1] + i[1]) * n[2] + i[2]]; size_t sy = n[2], sx = sy * n[1]; auto g = [&](size_t o) { __m256 a = _mm256_load_ps(p[o].v), b = _mm256_load_ps(p[o + 1].v); return _mm256_fmadd_ps(_mm256_sub_ps(b, a), _mm256_set1_ps(q[2]), a); };
  __m256 fy = _mm256_set1_ps(q[1]), a = g(0), b = g(sy), c = g(sx), d = g(sx + sy); a = _mm256_fmadd_ps(_mm256_sub_ps(b, a), fy, a); c = _mm256_fmadd_ps(_mm256_sub_ps(d, c), fy, c); return _mm256_fmadd_ps(_mm256_sub_ps(c, a), _mm256_set1_ps(q[0]), a);
}
static bool box(const F o[3], const F d[3], const F lo[3], const F hi[3], F& a, F& b) { for (int i = 0; i < 3; i++) { F v = fabsf(d[i]) < 1e-9f ? 1e-9f : d[i], x = (lo[i] - o[i]) / v, y = (hi[i] - o[i]) / v; a = std::max(a, std::min(x, y)); b = std::min(b, std::max(x, y)); } return a < b; }
static F tauFrom(const Inst& I, const F P[3], const F dir[3], int ch) {            // optical depth of instance I from a world point towards dir
  F l[3], d[3], a = 0, b = 1e9f; xf(I.c.W2L, P, 1, l); xf(I.c.W2L, dir, 0, d); if (!box(l, d, I.lo, I.hi, a, b)) return 0; F e[3] = {l[0] + d[0] * a, l[1] + d[1] * a, l[2] + d[2] * a}; alignas(32) F v[8]; _mm256_store_ps(v, lit(I, e)); return v[ch];
}

API Stage* stage_make(const InstC* c, int n, const F* sun) {
  Stage* S = new Stage; S->in.resize(n); for (int i = 0; i < 3; i++) S->sun[i] = sun[i]; const F upw[3] = {0, 0, 1}; std::vector<Vec> ts(n), tu(n);
  for (int m = 0; m < n; m++) {
    Inst& I = S->in[m]; I.c = c[m]; if (I.c.mip && I.c.g->mip.empty()) mips(*I.c.g); const Grid& g = *I.c.g; const int* h = g.h; I.scale = sqrtf(I.c.L2W[0] * I.c.L2W[0] + I.c.L2W[4] * I.c.L2W[4] + I.c.L2W[8] * I.c.L2W[8]); for (int a = 0; a < 3; a++) { I.lo[a] = I.c.org[a]; I.hi[a] = I.c.org[a] + g.n[a] * I.c.vox; I.q[a] = (h[a] + 1) / 2; I.blo[a] = I.lo[a]; I.bhi[a] = I.hi[a]; }
    I.bent = false; I.slope = 0; for (int a = 0; a < 4; a++) I.bent |= I.c.bend[a] != 0;
    if (I.bent) for (int i = 0; i <= 32; i++) { F x = I.hi[0] * i / 32, y = 0, z = 0, y2 = 0, z2 = 0, e = I.hi[0] / 64; bend(I.c.bend, x, y, z); bend(I.c.bend, x + e, y2, z2); I.blo[1] = std::min(I.blo[1], I.lo[1] + y); I.bhi[1] = std::max(I.bhi[1], I.hi[1] + y); I.blo[2] = std::min(I.blo[2], I.lo[2] + z); I.bhi[2] = std::max(I.bhi[2], I.hi[2] + z); I.slope = std::max(I.slope, std::max(fabsf(y2 - y), fabsf(z2 - z)) / e); }
    size_t N = g.d.size(); Vec sig(N); F kd = I.c.sd * I.c.ext * I.c.dens * I.c.fade; for (size_t o = 0; o < N; o++) sig[o] = g.d[o] * kd; F cell = 2 * I.c.vox * I.scale;
    F s[3], u[3]; xf(I.c.W2L, sun, 0, s); xf(I.c.W2L, upw, 0, u); auto nrm = [](F* v) { F l = sqrtf(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]); for (int i = 0; i < 3; i++) v[i] /= l; }; nrm(s); nrm(u);
    sweep(sig, h, s, cell, 0, ts[m]); sweep(sig, h, u, cell, 1.f, tu[m]);
    // glow: emission at quarter resolution, blurred at octave scales and dimmed by the smoke in between
    const int* q = I.q; size_t Q = (size_t)q[0] * q[1] * q[2]; Vec e[3], ds(Q, 0), acc[3]; for (int a = 0; a < 3; a++) { e[a].assign(Q, 0); acc[a].assign(Q, 0); } F kf = I.c.fext * I.c.fade * I.c.emis;
    for (int i = 0; i < h[0]; i++) for (int j = 0; j < h[1]; j++) for (int k = 0; k < h[2]; k++) { size_t o = ((size_t)i * h[1] + j) * h[2] + k, p = ((size_t)(i / 2) * q[1] + j / 2) * q[2] + k / 2; ds[p] += sig[o] * .125f; F x = g.f[o] * I.c.sf; if (x > .02f) { F col[3], w = flame(I.c.ramp, x, col) * kf * .125f; for (int a = 0; a < 3; a++) e[a][p] += col[a] * w; } }
    I.em.resize(4 * Q); for (size_t p = 0; p < Q; p++) { for (int a = 0; a < 3; a++) I.em[4 * p + a] = e[a][p]; I.em[4 * p + 3] = ds[p]; }
    F qc = 2 * cell; for (int o = 0; o < 4; o++) { F s1 = .8f * (1 << o), inc = o ? sqrtf(s1 * s1 * .75f) : s1; for (int a = 0; a < 3; a++) blur(e[a], q, inc); blur(ds, q, inc); for (size_t p = 0; p < Q; p++) { F w = .869f * s1 * qc * expf(-.7f * ds[p] * s1 * qc); for (int a = 0; a < 3; a++) acc[a][p] += w * e[a][p]; } }
    I.L.resize(N);
#pragma omp parallel for schedule(static)
    for (int i = 0; i < h[0]; i++) for (int j = 0; j < h[1]; j++) for (int k = 0; k < h[2]; k++) {
      size_t o = ((size_t)i * h[1] + j) * h[2] + k; Cell& C = I.L[o]; C.v[0] = C.v[5] = ts[m][o]; C.v[1] = C.v[6] = tu[m][o]; C.v[7] = 0; F x[3] = {cl(i * .5f - .25f, 0, q[0] - 1.001f), cl(j * .5f - .25f, 0, q[1] - 1.001f), cl(k * .5f - .25f, 0, q[2] - 1.001f)}; int a = x[0], b = x[1], d = x[2]; F fx = x[0] - a, fy = x[1] - b, fz = x[2] - d;
      for (int ch = 0; ch < 3; ch++) { auto G = [&](int u, int v, int w) { return acc[ch][((size_t)std::min(a + u, q[0] - 1) * q[1] + std::min(b + v, q[1] - 1)) * q[2] + std::min(d + w, q[2] - 1)]; }; C.v[2 + ch] = mixf(mixf(mixf(G(0, 0, 0), G(0, 0, 1), fz), mixf(G(0, 1, 0), G(0, 1, 1), fz), fy), mixf(mixf(G(1, 0, 0), G(1, 0, 1), fz), mixf(G(1, 1, 0), G(1, 1, 1), fz), fy), fx); }
    }
  }
  if (n > 1) for (int m = 0; m < n; m++) {                                       // shadows of the other instances, on a coarse grid
    Inst& I = S->in[m]; const int* h = I.c.g->h; int q[3]; for (int a = 0; a < 3; a++) q[a] = (h[a] + 3) / 4 + 1; Vec x((size_t)q[0] * q[1] * q[2] * 2, 0);
#pragma omp parallel for schedule(dynamic, 1)
    for (int i = 0; i < q[0]; i++) for (int j = 0; j < q[1]; j++) for (int k = 0; k < q[2]; k++) { F l[3] = {I.lo[0] + (4 * i + .5f) * 2 * I.c.vox, I.lo[1] + (4 * j + .5f) * 2 * I.c.vox, I.lo[2] + (4 * k + .5f) * 2 * I.c.vox}, P[3]; bend(I.c.bend, l[0], l[1], l[2]); xf(I.c.L2W, l, 1, P); F* o = &x[2 * (((size_t)i * q[1] + j) * q[2] + k)]; for (int r = 0; r < n; r++) if (r != m) { o[0] += tauFrom(S->in[r], P, S->sun, 5); o[1] += tauFrom(S->in[r], P, upw, 6); } }
#pragma omp parallel for schedule(static)
    for (int i = 0; i < h[0]; i++) for (int j = 0; j < h[1]; j++) for (int k = 0; k < h[2]; k++) { int a = i / 4, b = j / 4, d = k / 4; F fx = (i & 3) * .25f, fy = (j & 3) * .25f, fz = (k & 3) * .25f; for (int ch = 0; ch < 2; ch++) { auto G = [&](int u, int v, int w) { return x[2 * (((size_t)(a + u) * q[1] + b + v) * q[2] + d + w) + ch]; }; I.L[((size_t)i * h[1] + j) * h[2] + k].v[ch] += mixf(mixf(mixf(G(0, 0, 0), G(0, 0, 1), fz), mixf(G(0, 1, 0), G(0, 1, 1), fz), fy), mixf(mixf(G(1, 0, 0), G(1, 0, 1), fz), mixf(G(1, 1, 0), G(1, 1, 1), fz), fy), fx); } }
  }
  return S;
}
API void stage_free(Stage* s) { delete s; }
API void stage_glow(Stage* S, const F* L, const int* own, int k) {               // lamps L (x, y, z, power rgb, radius) of instance own[j] (-1: none) light the smoke of all other instances
  for (size_t m = 0; m < S->in.size(); m++) {
    Inst& I = S->in[m]; const int* h = I.c.g->h; int q[3]; for (int a = 0; a < 3; a++) q[a] = (h[a] + 3) / 4 + 1; Vec x((size_t)q[0] * q[1] * q[2] * 3, 0);
#pragma omp parallel for schedule(static)
    for (int i = 0; i < q[0]; i++) for (int j = 0; j < q[1]; j++) for (int w = 0; w < q[2]; w++) {
      F l[3] = {I.lo[0] + (4 * i + .5f) * 2 * I.c.vox, I.lo[1] + (4 * j + .5f) * 2 * I.c.vox, I.lo[2] + (4 * w + .5f) * 2 * I.c.vox}, P[3]; bend(I.c.bend, l[0], l[1], l[2]); xf(I.c.L2W, l, 1, P); F* o = &x[3 * (((size_t)i * q[1] + j) * q[2] + w)];
      for (int r = 0; r < k; r++) if (own[r] != (int)m) { const F* A = L + 7 * r; F d2 = A[6] * A[6]; for (int a = 0; a < 3; a++) d2 += (P[a] - A[a]) * (P[a] - A[a]); for (int a = 0; a < 3; a++) o[a] += A[3 + a] / (157.9f * d2); }
    }
#pragma omp parallel for schedule(static)
    for (int i = 0; i < h[0]; i++) for (int j = 0; j < h[1]; j++) for (int w = 0; w < h[2]; w++) { int a = i / 4, b = j / 4, d = w / 4; F fx = (i & 3) * .25f, fy = (j & 3) * .25f, fz = (w & 3) * .25f; Cell& C = I.L[((size_t)i * h[1] + j) * h[2] + w]; for (int ch = 0; ch < 3; ch++) { auto G = [&](int u, int v, int t) { return x[3 * (((size_t)(a + u) * q[1] + b + v) * q[2] + d + t) + ch]; }; C.v[2 + ch] += mixf(mixf(mixf(G(0, 0, 0), G(0, 0, 1), fz), mixf(G(0, 1, 0), G(0, 1, 1), fz), fy), mixf(mixf(G(1, 0, 0), G(1, 0, 1), fz), mixf(G(1, 1, 0), G(1, 1, 1), fz), fy), fx); }
  }
}
}

template <class G_> static inline void tap(const G_& g, F x, F y, F z, F& d, F& f) {   // trilinear lookup of the codes
  int i = x, j = y, k = z; F fx = x - i, fy = y - j, fz = z - k; const uint8_t* p = &g.v[2 * (((size_t)i * g.n[1] + j) * g.n[2] + k)]; const size_t sy = 2 * g.n[2], sx = sy * g.n[1];
  auto ld = [&](const uint8_t* q) { int32_t w; memcpy(&w, q, 4); return _mm_cvtepi32_ps(_mm_cvtepu8_epi32(_mm_cvtsi32_si128(w))); };
  __m128 a = ld(p), b = ld(p + sy), c = ld(p + sx), e = ld(p + sx + sy), Y = _mm_set1_ps(fy); a = _mm_fmadd_ps(_mm_sub_ps(b, a), Y, a); c = _mm_fmadd_ps(_mm_sub_ps(e, c), Y, c); a = _mm_fmadd_ps(_mm_sub_ps(c, a), _mm_set1_ps(fx), a);
  alignas(16) F v[4]; _mm_store_ps(v, a); d = v[0] + (v[2] - v[0]) * fz; f = v[1] + (v[3] - v[1]) * fz;
}
static inline void tapM(const Grid& g, F lod, F x, F y, F z, F& d, F& f) {        // lookup in the reduced grids, blended between two levels
  lod = std::min(lod, F(g.mip.size())); int l = lod; F e = lod - l; auto get = [&](int m, F& D, F& L) { if (!m) { tap(g, x, y, z, D, L); return; } const Mip& q = g.mip[m - 1]; F s = 1.f / (1 << m); tap(q, cl((x + .5f) * s - .5f, 0, q.n[0] - 1.001f), cl((y + .5f) * s - .5f, 0, q.n[1] - 1.001f), cl((z + .5f) * s - .5f, 0, q.n[2] - 1.001f), D, L); };
  get(l, d, f); if (e > .02f && l < (int)g.mip.size()) { F D, L; get(l + 1, D, L); d = mixf(d, D, e); f = mixf(f, L, e); }
}
static inline void tapS(const Grid& g, F x, F y, F z, F& d, F& f) {                // quadratic B-spline: smooth when a voxel covers many pixels
  F q[3] = {x, y, z}, w[3][3]; int c[3]; for (int a = 0; a < 3; a++) { c[a] = int(q[a] + .5f); c[a] = std::min(std::max(c[a], 1), g.n[a] - 2); F t = cl(q[a] - c[a], -.5f, .5f); w[a][0] = .5f * (.5f - t) * (.5f - t); w[a][1] = .75f - t * t; w[a][2] = .5f * (.5f + t) * (.5f + t); }
  d = f = 0; for (int i = 0; i < 3; i++) for (int j = 0; j < 3; j++) { F u = w[0][i] * w[1][j]; const uint8_t* p = &g.v[2 * (((size_t)(c[0] + i - 1) * g.n[1] + c[1] + j - 1) * g.n[2] + c[2] - 1)]; d += u * (w[2][0] * p[0] + w[2][1] * p[2] + w[2][2] * p[4]); f += u * (w[2][0] * p[1] + w[2][1] * p[3] + w[2][2] * p[5]); }
}

struct Look { F sun[3], sky[3], h0, step; int haze; Haze hz; };
struct Act { const Inst* I; F o[3], d[3], a, b, skip, sp; };                       // ray in voxel units of the instance; sp: fastest change of a grid coordinate along the ray
static inline F at(const Act& q, const Grid& G, F t, F x[3]) {                     // grid coordinates of the ray at t, straightened when the element is bent; returns the distance to the grid in voxels when it is beside it, otherwise 0
  for (int i = 0; i < 3; i++) x[i] = q.o[i] + q.d[i] * t;
  if (q.I->bent) { F y = 0, z = 0, v = q.I->c.vox; bend(q.I->c.bend, q.I->lo[0] + (x[0] + .5f) * v, y, z); x[1] -= y / v; x[2] -= z / v; F o = std::max(std::max(-.5f - x[1], x[1] - G.n[1] + .5f), std::max(-.5f - x[2], x[2] - G.n[2] + .5f)); if (o > 0) return o; }
  for (int i = 0; i < 3; i++) x[i] = cl(x[i], 0, G.n[i] - 1.001f); return 0;
}
static void march(const Stage& S, const Cam& cam, const Look& lk, F px, F py, F z0, F z1, F fp, F jit, F out[4]) {
  F d[3]; ray(cam, px, py, d); F dl = sqrtf(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]); Act A[64]; int na = 0; F zb = 1e9f, ze = 0; z0 = std::max(z0, 0.f); out[0] = out[1] = out[2] = out[3] = 0;
  for (const Inst& I : S.in) {
    Act& q = A[na]; F o[3], e[3]; xf(I.c.W2L, cam.p, 1, o); xf(I.c.W2L, d, 0, e); q.a = 0; q.b = z1; if (z1 <= 0 || !box(o, e, I.blo, I.bhi, q.a, q.b) || q.b <= z0) continue;
    q.b = 1e9f; q.a = 0; box(o, e, I.blo, I.bhi, q.a, q.b); for (int i = 0; i < 3; i++) { q.o[i] = (o[i] - I.lo[i]) / I.c.vox - .5f; q.d[i] = e[i] / I.c.vox; } q.I = &I; q.skip = 0; q.sp = std::max(fabsf(q.d[0]), std::max(fabsf(q.d[1]), fabsf(q.d[2])) + I.slope * fabsf(q.d[0])); zb = std::min(zb, q.a); ze = std::max(ze, q.b); if (++na == 64) break;
  }
  if (!na) return;
  const F h = lk.h0; zb = std::max(zb, z0); ze = std::min(ze, z1); if (zb >= ze) return; F T = 1, C[3] = {0, 0, 0};
  const F cs = (d[0] * S.sun[0] + d[1] * S.sun[1] + d[2] * S.sun[2]) / dl, g = .55f, ph = (.6f * (1 - g * g) / powf(1 + g * g - 2 * g * cs, 1.5f) + .4f) / 12.566f; F hc[3] = {0, 0, 0}; if (lk.haze) hazeC(lk.hz, d, hc);
  for (int64_t bl = int64_t(zb / (64 * h)); bl * 64 * h < ze && T > .002f; bl++) {    // blocks of 64 finest steps (the first metre before the lens is thinned out); the step length is a function of the block only
    F b0 = bl * 64 * h, b1 = b0 + 64 * h, want = 1e9f; bool any = false; for (int m = 0; m < na; m++) if (A[m].a < b1 && A[m].b > b0) { any = true; want = std::min(want, std::max(A[m].I->c.vox * A[m].I->scale * .7f * lk.step / dl, b0 * fp * lk.step)); }
    if (!any) { F nx = 1e9f; for (int m = 0; m < na; m++) if (A[m].a >= b1) nx = std::min(nx, A[m].a); if (nx > 1e8f) break; bl = std::max(bl, int64_t(nx / (64 * h)) - 1); continue; }
    int lv = std::min(6, std::max(0, int(std::log2(want / h) + .01f))); F st = h * (1 << lv); int ns = 64 >> lv, s0 = 0; if (zb > b0) s0 = int((zb - b0) / st);
    F H0 = 1, H1 = 1; if (lk.haze) { H0 = hazeT(lk.hz, b0 * dl, cam.p[2], cam.p[2] + d[2] * b0); H1 = hazeT(lk.hz, b1 * dl, cam.p[2], cam.p[2] + d[2] * b1); }
    for (int s = s0; s < ns; s++) {
      F c0 = b0 + s * st, c1 = c0 + st; if (c0 >= ze) break; F t = c0 + jit * st, w = std::min(c1, z1) - std::max(c0, z0); if (w <= 0) continue; w *= dl; F sig = 0, Sr[3] = {0, 0, 0}, nxt = 1e9f;
      for (int m = 0; m < na; m++) {
        Act& q = A[m]; if (t > q.b) continue; if (t < q.a) { nxt = std::min(nxt, q.a); continue; } if (t < q.skip) { nxt = std::min(nxt, q.skip); continue; }
        const Inst& I = *q.I; const Grid& G = *I.c.g; F x[3]; if (F o = at(q, G, t, x)) { q.skip = t + o / q.sp; nxt = std::min(nxt, q.skip); continue; }
        int bi = int(x[0]) / BR, bj = int(x[1]) / BR, bk = int(x[2]) / BR, sk = G.skip[(bi * G.b[1] + bj) * G.b[2] + bk];
        if (sk && I.bent) { F e = 1e9f; const int B[3] = {bi, bj, bk}; for (int i = 0; i < 3; i++) e = std::min(e, std::min(x[i] - (B[i] - sk + 1) * BR, (B[i] + sk) * BR - x[i])); q.skip = t + std::max(e, 0.f) / q.sp; nxt = std::min(nxt, q.skip); continue; }
        if (sk) { F e = 1e9f; const int B[3] = {bi, bj, bk}; for (int i = 0; i < 3; i++) if (fabsf(q.d[i]) > 1e-9f) e = std::min(e, ((q.d[i] > 0 ? (B[i] + sk) * BR : (B[i] - sk + 1) * BR) - q.o[i]) / q.d[i]); q.skip = std::max(e, t); nxt = std::min(nxt, q.skip); continue; }
        nxt = 0; F D, L; F near = t * fp / (I.c.vox * I.scale); F bs = sst(.42f, .30f, near); F lod = I.c.mip && near > 1 ? log2f(near) : 0; if (lod > .02f) tapM(G, lod, x[0], x[1], x[2], D, L); else if (bs < 1) tap(G, x[0], x[1], x[2], D, L); if (bs > 0) { F D2, L2; tapS(G, x[0], x[1], x[2], D2, L2); if (bs < 1) D = mixf(D, D2, bs), L = mixf(L, L2, bs); else D = D2, L = L2; }
        if (D < .4f && L < .4f) continue; F d0 = dec(I.c.sd, D), ds[3] = {d0, d0, d0}, y[3], fs[3] = {dec(I.c.sf, L), 0, 0};
        if (bs > .5f) fs[1] = fs[2] = fs[0]; else if (L > 0 || D > 60) for (int e = 1; e < 3; e++) {                                 // thin sheets and dense smoke: two more stratified taps
          F j = jit + e / 3.f, u = c0 + (j - int(j)) * st, D2 = 0, L2 = 0; if (at(q, G, u, y) == 0) { if (lod > .02f) tapM(G, lod, y[0], y[1], y[2], D2, L2); else tap(G, y[0], y[1], y[2], D2, L2); } fs[e] = dec(I.c.sf, L2); ds[e] = dec(I.c.sd, D2);
        }
        F fd = I.c.fade; if (I.c.soft > 0) { F u = (z1 - t) * dl / I.c.soft; if (u < 1) fd *= u * (2 - u); }      // thins out towards the surface that cuts it off, or every scale of the skin would show as a dot
        F sd = (ds[0] + ds[1] + ds[2]) / 3 * I.c.ext * I.c.dens * fd;
        const F em = I.c.hot > 0 ? I.c.emis * (1 + I.c.hot * expf(-std::max(I.c.org[0] + (x[0] + .5f) * I.c.vox, 0.f) / .9f)) : I.c.emis;      // hottest where it leaves the body
        for (int e = 0; e < 3; e++) if (fs[e] > .08f) { F c[3], sf = flame(I.c.ramp, fs[e], c) * I.c.fext * fd / 3; sig += sf; for (int i = 0; i < 3; i++) Sr[i] += sf * em * c[i]; }
        if (sd > 1e-4f) {
          F l[3]; for (int i = 0; i < 3; i++) l[i] = I.c.org[i] + (x[i] + .5f) * I.c.vox; alignas(32) F v[8]; _mm256_store_ps(v, lit(I, l)); F ts = .72f * expf(-v[0]) + .28f * expf(-.3f * v[0]), tu = .6f * expf(-.9f * v[1]) + .4f * expf(-.25f * v[1]); sig += sd;
          for (int i = 0; i < 3; i++) Sr[i] += sd * I.c.smoke[i] * (lk.sun[i] * ph * ts + lk.sky[i] * tu + v[2 + i]);
        }
      }
      if (sig > 0) { F e = expf(-sig * w * sst(.1f, 1.3f, t * dl)), a = T * (1 - e), Hz = mixf(H0, H1, (s + .5f) / ns); for (int i = 0; i < 3; i++) C[i] += a * (Sr[i] / sig * Hz + hc[i] * (1 - Hz)); T *= e; if (T < .002f) break; }
      else if (nxt > t + st) { if (nxt > b1) { bl = std::max(bl, int64_t(std::min(nxt, ze + 65 * h) / (64 * h)) - 1); break; } s = std::max(s, int((nxt - b0) / st) - 1); }
    }
  }
  for (int i = 0; i < 3; i++) out[i] = C[i]; out[3] = 1 - T;
}

// renders at w x h and enlarges with a clamped cubic; pixels beside jumps of zmin or zmax are traced at full size
API void stage_render(const Stage* S, const Cam* cam, int W, int H, int w, int h, const F* sun, const F* sky, const F* zmin, const F* zmax, F z0, F z1, const Haze* hz, F step, int seed, F* out) {
  const F sx = F(W) / w, sy = F(H) / h; Look lk; for (int i = 0; i < 3; i++) { lk.sun[i] = sun[i]; lk.sky[i] = sky[i]; } lk.haze = hz != nullptr; if (hz) lk.hz = *hz; else memset(&lk.hz, 0, sizeof(Haze)); lk.step = step; lk.h0 = 1e9f; for (const Inst& I : S->in) lk.h0 = std::min(lk.h0, I.c.vox * I.scale * .7f * step); if (S->in.empty()) { memset(out, 0, sizeof(F) * 4 * W * H); return; }
  auto ign = [&](int x, int y) { double v = 52.9829189 * std::fmod(.06711056 * (x + 5.588238 * (seed & 63)) + .00583715 * (y + 5.588238 * (seed & 63)), 1.0); return F(v - std::floor(v)); };
  auto zr = [&](int x, int y, F& a, F& b) { size_t o = (size_t)y * W + x; a = zmin ? zmin[o] : z0; b = zmax ? zmax[o] : z1; }; Vec lo((size_t)w * h * 4); const F fp = sx / cam->fpx;
#pragma omp parallel for schedule(dynamic, 1)
  for (int ty = 0; ty < h; ty += 16) for (int tx = 0; tx < w; tx += 32) for (int y = ty; y < std::min(h, ty + 16); y++) for (int x = tx; x < std::min(w, tx + 32); x++) { F X = (x + .5f) * sx, Y = (y + .5f) * sy, a, b; zr(std::min(W - 1, int(X)), std::min(H - 1, int(Y)), a, b); march(*S, *cam, lk, X, Y, a, b, fp, ign(x, y), &lo[4 * ((size_t)y * w + x)]); }
  if (w == W && h == H) { memcpy(out, lo.data(), lo.size() * sizeof(F)); return; }
  auto ker = [](F t, F k[4]) { F a = -.4f; auto f = [&](F x) { x = fabsf(x); return x < 1 ? ((a + 2) * x - (a + 3)) * x * x + 1 : x < 2 ? ((a * x - 5 * a) * x + 8 * a) * x - 4 * a : 0.f; }; for (int i = 0; i < 4; i++) k[i] = f(t - (i - 1)); };
#pragma omp parallel for schedule(dynamic, 8)
  for (int y = 0; y < H; y++) {
    F v = (y + .5f) / sy - .5f; int iy = std::floor(v); F ky[4]; ker(v - iy, ky);
    for (int x = 0; x < W; x++) {
      F u = (x + .5f) / sx - .5f; int ix = std::floor(u); F kx[4], *o = out + 4 * ((size_t)y * W + x); bool edge = false;
      if (zmin || zmax) { F a, b, a0 = 1e9f, a1 = 0, c0 = 1e9f, c1 = 0; const int R = int(1.6f * sx + 1); for (int q = 0; q < 9; q++) { zr(std::min(W - 1, std::max(0, x + (q % 3 - 1) * R)), std::min(H - 1, std::max(0, y + (q / 3 - 1) * R)), a, b); a0 = std::min(a0, a); a1 = std::max(a1, a); c0 = std::min(c0, b); c1 = std::max(c1, b); } edge = (zmin && a1 > a0 * 1.12f + .05f) || (zmax && c1 > c0 * 1.12f + .05f); }
      if (edge) { F a, b; zr(x, y, a, b); march(*S, *cam, lk, x + .5f, y + .5f, a, b, fp, ign(x, y), o); continue; }
      ker(u - ix, kx); __m128 s = _mm_setzero_ps(), mx = s; for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) { __m128 q = _mm_loadu_ps(&lo[4 * ((size_t)std::min(h - 1, std::max(0, iy + j - 1)) * w + std::min(w - 1, std::max(0, ix + i - 1)))]); s = _mm_fmadd_ps(q, _mm_set1_ps(kx[i] * ky[j]), s); mx = _mm_max_ps(mx, q); }
      _mm_storeu_ps(o, _mm_max_ps(_mm_setzero_ps(), _mm_min_ps(mx, s)));
    }
  }
}
API void stage_transmit(const Stage* S, const F* P, int64_t n, const F* dir, F* out) {
#pragma omp parallel for schedule(static)
  for (int64_t i = 0; i < n; i++) { F t = 0; for (const Inst& I : S->in) t += tauFrom(I, P + 3 * i, dir, 5); out[i] = expf(-t); }
}
API void stage_emission(const Stage* S, int i, int* n, F* out) { const Inst& I = S->in[i]; for (int a = 0; a < 3; a++) n[a] = I.q[a]; if (out) memcpy(out, I.em.data(), I.em.size() * sizeof(F)); }   // quarter resolution (r, g, b per metre, smoke extinction)
