// Picture finishing: bloom, vignette, grade, film curve and grain of a linear HDR picture. Same maths as blender/dragon-raid/comp/core.cpp.
#include "common.hpp"

static inline uint32_t hsh(uint32_t x) { x ^= x >> 16; x *= 0x7feb352du; x ^= x >> 15; x *= 0x846ca68bu; return x ^ (x >> 16); }
static void blur1(std::vector<F>& a, int w, int h, int c, F s) {   // three box passes, separable
    int r = std::max(1, (int)lroundf(sqrtf(s * s * 4 + 1) * .5f)); std::vector<F> b(a.size());
    for (int it = 0; it < 3; it++) {
#pragma omp parallel for
        for (int y = 0; y < h; y++) for (int k = 0; k < c; k++) { F q = 0; auto A = [&](int x) { return a[((size_t)y * w + std::min(std::max(x, 0), w - 1)) * c + k]; }; for (int x = -r; x <= r; x++) q += A(x); for (int x = 0; x < w; x++) { b[((size_t)y * w + x) * c + k] = q / (2 * r + 1); q += A(x + r + 1) - A(x - r); } }
#pragma omp parallel for
        for (int x = 0; x < w; x++) for (int k = 0; k < c; k++) { F q = 0; auto B = [&](int y) { return b[((size_t)std::min(std::max(y, 0), h - 1) * w + x) * c + k]; }; for (int y = -r; y <= r; y++) q += B(y); for (int y = 0; y < h; y++) { a[((size_t)y * w + x) * c + k] = q / (2 * r + 1); q += B(y + r + 1) - B(y - r); } }
    }
}
struct Post { F expo, bloom, bthr, vig, grain, sat, contrast, lift[3], gain[3], warm, ca; uint32_t seed; F sharp; };
API void post(const F* fb, int W, int H, const Post* P, uint8_t* out) {
    int w = W / 4, h = H / 4; std::vector<F> s((size_t)w * h * 3), acc((size_t)w * h * 3, 0);
#pragma omp parallel for
    for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { F m[3] = {0, 0, 0}; for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) { const F* p = fb + ((size_t)(y * 4 + j) * W + x * 4 + i) * 4; for (int c = 0; c < 3; c++) m[c] += std::min(p[c] * P->expo, 40.f) / 16; } F L = .25f * m[0] + .6f * m[1] + .15f * m[2] + .0001f, k = std::max(0.f, L - P->bthr) / L; for (int c = 0; c < 3; c++) s[((size_t)y * w + x) * 3 + c] = m[c] * (k + .035f); }
    F sg[4] = {2.2f, 7, 22, 60}, wt[4] = {.42f, .30f, .18f, .10f}, prev = 0; for (int l = 0; l < 4; l++) { blur1(s, w, h, 3, sqrtf(sg[l] * sg[l] - prev * prev)); prev = sg[l];
#pragma omp parallel for
        for (size_t i = 0; i < s.size(); i++) acc[i] += s[i] * wt[l]; }
#pragma omp parallel for schedule(static, 16)
    for (int y = 0; y < H; y++) { uint32_t rs = hsh(P->seed * 7919u + y * 104729u + 1); for (int x = 0; x < W; x++) {
        size_t i = ((size_t)y * W + x) * 4; F bx = cl((x + .5f) / 4 - .5f, 0, w - 1.001f), by = cl((y + .5f) / 4 - .5f, 0, h - 1.001f); int ix = (int)bx, iy = (int)by; F fx = bx - ix, fy = by - iy, c[3]; F nx = (x + .5f) / W - .5f, ny = (y + .5f) / H - .5f, vg = 1 - P->vig * sst(.18f, .85f, sqrtf(nx * nx * .9f + ny * ny) * 1.25f);
        for (int k = 0; k < 3; k++) { F b = mixf(mixf(acc[((size_t)iy * w + ix) * 3 + k], acc[((size_t)iy * w + ix + 1) * 3 + k], fx), mixf(acc[((size_t)(iy + 1) * w + ix) * 3 + k], acc[((size_t)(iy + 1) * w + ix + 1) * 3 + k], fx), fy); F v = fb[i + k];
            if (P->sharp > 0 && x > 0 && y > 0 && x < W - 1 && y < H - 1) { F m = .25f * (fb[i + k - 4] + fb[i + k + 4] + fb[i + k - 4 * (size_t)W] + fb[i + k + 4 * (size_t)W]); F dlt = (v - m) * P->sharp; v = std::max(0.f, v + cl(dlt, -.18f * v, .18f * v)); }
            c[k] = std::max(0.f, (v * P->expo + b * P->bloom) * vg * P->gain[k] + P->lift[k]); }
        F L = .2126f * c[0] + .7152f * c[1] + .0722f * c[2]; for (int k = 0; k < 3; k++) c[k] = std::max(0.f, mixf(L, c[k], P->sat));
        F mxx = std::max(c[0], std::max(c[1], c[2])); F ds = sst(1.6f, 14.f, mxx) * .75f; for (int k = 0; k < 3; k++) c[k] = mixf(c[k], mxx * .55f + c[k] * .45f, ds);       // very bright light bleaches towards white
        rs = rs * 1664525u + 1013904223u; F g1 = (rs >> 16) / 65535.f; rs = rs * 1664525u + 1013904223u; F g2 = (rs >> 16) / 65535.f; F gr = (g1 + g2 - 1);
        for (int k = 0; k < 3; k++) { F v = c[k]; v = v * (2.51f * v + .03f) / (v * (2.43f * v + .59f) + .14f); v = cl(v); v = v <= .0031308f ? 12.92f * v : 1.055f * powf(v, 1 / 2.4f) - .055f; F q = v - .5f; v = .5f + q * (1 + P->contrast * (1 - 4 * q * q)); v += gr * P->grain * (.35f + 1.3f * v * (1 - v) * 2); rs = rs * 1664525u + 1013904223u; out[((size_t)y * W + x) * 3 + k] = (uint8_t)cl(v * 255 + .5f + ((rs >> 16) / 65535.f - .5f) * .8f, 0, 255.f); }
    } }
}
