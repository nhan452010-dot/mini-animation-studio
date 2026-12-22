// Shared by the compositor and the volume renderer: small maths, the pinhole camera and the aerial haze.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>
#define API extern "C" __attribute__((visibility("default")))
typedef float F;
static inline F cl(F x, F a = 0, F b = 1) { return x < a ? a : x > b ? b : x; }
static inline F sst(F a, F b, F x) { F t = cl((x - a) / (b - a)); return t * t * (3 - 2 * t); }
static inline F mixf(F a, F b, F t) { return a + (b - a) * t; }

struct Cam { F p[3], r[3], u[3], f[3], fpx, cx, cy; };   // pinhole; image y runs down
static inline void ray(const Cam& c, F x, F y, F d[3]) { F a = (x - c.cx) / c.fpx, b = (c.cy - y) / c.fpx; for (int i = 0; i < 3; i++) d[i] = c.r[i] * a + c.u[i] * b + c.f[i]; }
static inline bool proj(const Cam& c, const F P[3], F& x, F& y, F& z) { F q[3] = {P[0] - c.p[0], P[1] - c.p[1], P[2] - c.p[2]}; z = q[0] * c.f[0] + q[1] * c.f[1] + q[2] * c.f[2]; if (z < 1e-4f) return false; x = c.cx + c.fpx * (q[0] * c.r[0] + q[1] * c.r[1] + q[2] * c.r[2]) / z; y = c.cy - c.fpx * (q[0] * c.u[0] + q[1] * c.u[1] + q[2] * c.u[2]) / z; return true; }

struct Haze { F col[3], sunc[3], k, kz, sd[3], g; };   // extinction k (1/m) at z=0 with height falloff kz; in-scatter colour plus forward sun lobe
static inline F hazeT(const Haze& h, F dist, F z0, F z1) { F a = h.kz * (z1 - z0), m = fabsf(a) < 1e-3f ? 1 : (1 - expf(-a)) / a; return expf(-h.k * dist * expf(-h.kz * z0) * m); }
static inline void hazeC(const Haze& h, const F d[3], F o[3]) { F n = 1 / sqrtf(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]), c = (d[0] * h.sd[0] + d[1] * h.sd[1] + d[2] * h.sd[2]) * n; F p = (1 - h.g * h.g) / powf(1 + h.g * h.g - 2 * h.g * c, 1.5f) * .25f; for (int i = 0; i < 3; i++) o[i] = h.col[i] + h.sunc[i] * p; }

