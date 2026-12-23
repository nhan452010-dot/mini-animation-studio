// Shared helpers: small vector type, tileable noise, trilinear lookups, raw IO.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>
#include <omp.h>

struct V3 {
  float x, y, z;
  V3(float a = 0) : x(a), y(a), z(a) {}
  V3(float a, float b, float c) : x(a), y(b), z(c) {}
  V3 operator+(const V3& o) const { return {x + o.x, y + o.y, z + o.z}; }
  V3 operator-(const V3& o) const { return {x - o.x, y - o.y, z - o.z}; }
  V3 operator*(const V3& o) const { return {x * o.x, y * o.y, z * o.z}; }
  V3 operator/(const V3& o) const { return {x / o.x, y / o.y, z / o.z}; }
  V3 operator*(float s) const { return {x * s, y * s, z * s}; }
  V3 operator/(float s) const { return {x / s, y / s, z / s}; }
  V3& operator+=(const V3& o) { x += o.x; y += o.y; z += o.z; return *this; }
  V3& operator*=(const V3& o) { x *= o.x; y *= o.y; z *= o.z; return *this; }
  V3 operator-() const { return {-x, -y, -z}; }
};
inline V3 operator*(float s, const V3& v) { return v * s; }
inline float dot(const V3& a, const V3& b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline V3 cross(const V3& a, const V3& b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
inline float len(const V3& a) { return std::sqrt(dot(a, a)); }
inline V3 norm(const V3& a) { return a / (len(a) + 1e-20f); }
inline V3 vexp(const V3& a) { return {std::exp(a.x), std::exp(a.y), std::exp(a.z)}; }
inline float clampf(float x, float a, float b) { return x < a ? a : (x > b ? b : x); }
inline float sat(float x) { return clampf(x, 0.f, 1.f); }
inline float mixf(float a, float b, float t) { return a + (b - a) * t; }
inline V3 mix(const V3& a, const V3& b, float t) { return a + (b - a) * t; }
inline float smooth(float a, float b, float x) { float t = sat((x - a) / (b - a)); return t * t * (3 - 2 * t); }
inline float remap(float v, float a, float b, float c, float d) { return c + (v - a) / (b - a) * (d - c); }

inline uint32_t hash3(int x, int y, int z, uint32_t s = 0) {
  uint32_t h = s * 374761393u + uint32_t(x) * 668265263u + uint32_t(y) * 2147483647u + uint32_t(z) * 1274126177u;
  h = (h ^ (h >> 13)) * 1274126177u; h ^= h >> 16; h *= 2246822519u; h ^= h >> 13; h *= 3266489917u; return h ^ (h >> 16);
}
inline float h01(uint32_t h) { return (h & 0xffffff) / 16777216.f; }
inline int wrap(int a, int n) { a %= n; return a < 0 ? a + n : a; }

// Tileable gradient noise with integer period P (cells). About [-1, 1].
inline float gnoise(V3 p, int P, uint32_t seed) {
  int ix = (int)std::floor(p.x), iy = (int)std::floor(p.y), iz = (int)std::floor(p.z);
  float fx = p.x - ix, fy = p.y - iy, fz = p.z - iz;
  auto q = [](float t) { return t * t * t * (t * (t * 6 - 15) + 10); };
  float u = q(fx), v = q(fy), w = q(fz), r[8];
  for (int c = 0; c < 8; c++) {
    int dx = c & 1, dy = (c >> 1) & 1, dz = c >> 2;
    uint32_t h = P > 0 ? hash3(wrap(ix + dx, P), wrap(iy + dy, P), wrap(iz + dz, P), seed) : hash3(ix + dx, iy + dy, iz + dz, seed);
    static const float G[16][3] = {{1,1,0},{-1,1,0},{1,-1,0},{-1,-1,0},{1,0,1},{-1,0,1},{1,0,-1},{-1,0,-1},{0,1,1},{0,-1,1},{0,1,-1},{0,-1,-1},{1,1,0},{-1,1,0},{0,-1,1},{0,-1,-1}};
    const float* g = G[h & 15];
    r[c] = g[0] * (fx - dx) + g[1] * (fy - dy) + g[2] * (fz - dz);
  }
  float a = mixf(mixf(r[0], r[1], u), mixf(r[2], r[3], u), v), b = mixf(mixf(r[4], r[5], u), mixf(r[6], r[7], u), v);
  return mixf(a, b, w);
}
inline float gfbm(V3 p, int P, int oct, uint32_t seed, float gain = 0.5f) {
  float s = 0, a = 1, t = 0;
  for (int o = 0; o < oct; o++) { s += a * gnoise(p, P, seed + o * 31); t += a; a *= gain; p = p * 2.f; P *= 2; }
  return s / t;
}
// Tileable inverted Worley noise: 1 at feature points, falling to 0.
inline float worley(V3 p, int P, uint32_t seed) {
  int ix = (int)std::floor(p.x), iy = (int)std::floor(p.y), iz = (int)std::floor(p.z); float best = 9;
  for (int dz = -1; dz <= 1; dz++) for (int dy = -1; dy <= 1; dy++) for (int dx = -1; dx <= 1; dx++) {
    int cx = ix + dx, cy = iy + dy, cz = iz + dz;
    uint32_t h = P > 0 ? hash3(wrap(cx, P), wrap(cy, P), wrap(cz, P), seed) : hash3(cx, cy, cz, seed);
    float ox = h01(h), oy = h01(h * 1664525u + 1013904223u), oz = h01(h * 22695477u + 12345u);
    float ex = cx + ox - p.x, ey = cy + oy - p.y, ez = cz + oz - p.z; best = std::min(best, ex * ex + ey * ey + ez * ez);
  }
  return 1.f - std::min(1.f, std::sqrt(best));
}
inline float wfbm(V3 p, int P, uint32_t seed) { return 0.625f * worley(p, P, seed) + 0.25f * worley(p * 2.f, P * 2, seed + 7) + 0.125f * worley(p * 4.f, P * 4, seed + 13); }

struct Vol {  // periodic scalar volume
  int n = 0; std::vector<float> d;
  void alloc(int N) { n = N; d.assign((size_t)N * N * N, 0.f); }
  float at(V3 p) const {  // p in tiles [0,1) wraps
    float x = p.x * n - 0.5f, y = p.y * n - 0.5f, z = p.z * n - 0.5f;
    int ix = (int)std::floor(x), iy = (int)std::floor(y), iz = (int)std::floor(z); float fx = x - ix, fy = y - iy, fz = z - iz;
    int m = n - 1, x0 = ix & m, x1 = (ix + 1) & m, y0 = iy & m, y1 = (iy + 1) & m, z0 = iz & m, z1 = (iz + 1) & m;
    size_t N = n; const float* D = d.data();
    auto g = [&](int a, int b, int c) { return D[(c * N + b) * N + a]; };
    float a = mixf(mixf(g(x0, y0, z0), g(x1, y0, z0), fx), mixf(g(x0, y1, z0), g(x1, y1, z0), fx), fy);
    float b = mixf(mixf(g(x0, y0, z1), g(x1, y0, z1), fx), mixf(g(x0, y1, z1), g(x1, y1, z1), fx), fy);
    return mixf(a, b, fz);
  }
};

struct Args {  // key=value command line
  std::map<std::string, std::string> m;
  Args(int c, char** v) { for (int i = 1; i < c; i++) { std::string s = v[i]; auto k = s.find('='); if (k != std::string::npos) m[s.substr(0, k)] = s.substr(k + 1); } }
  float f(const char* k, float d) const { auto i = m.find(k); return i == m.end() ? d : std::stof(i->second); }
  int i(const char* k, int d) const { auto j = m.find(k); return j == m.end() ? d : std::stoi(j->second); }
  std::string s(const char* k, const char* d) const { auto i = m.find(k); return i == m.end() ? d : i->second; }
  std::vector<float> l(const char* k) const { std::vector<float> r; auto i = m.find(k); if (i == m.end()) return r; std::stringstream ss(i->second); std::string t; while (std::getline(ss, t, ',')) r.push_back(std::stof(t)); return r; }
  V3 v(const char* k, V3 d) const { auto r = l(k); return r.size() < 3 ? d : V3(r[0], r[1], r[2]); }
};
inline void write_raw(const std::string& p, const void* d, size_t bytes) { FILE* f = fopen(p.c_str(), "wb"); if (!f) { perror(p.c_str()); exit(1); } fwrite(d, 1, bytes, f); fclose(f); }
