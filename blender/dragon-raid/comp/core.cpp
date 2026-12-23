// Deep 2.5D compositor: relit plates with depth, wind-bent barley rows, depth-sorted layers, particles, post. Linear HDR, OpenMP + AVX2/F16C.
#include <immintrin.h>
#include <omp.h>
#include "common.hpp"

// ------------------------------------------------------------------ 8-channel half-float textures with mips (x wraps, y clamps)
struct Tex { int n; std::vector<int> w, h; std::vector<std::vector<uint16_t>> d; };
API void* tex_new(const uint16_t* src, int w, int h, int levels) {
    Tex* t = new Tex; t->n = 0; std::vector<uint16_t> a(src, src + (size_t)w * h * 8);
    for (int l = 0; l < levels; l++) {
        t->w.push_back(w); t->h.push_back(h); t->d.push_back(a); t->n++; if (w < 4 || h < 4) break;
        int W = w / 2, H = h / 2; std::vector<uint16_t> b((size_t)W * H * 8);
#pragma omp parallel for
        for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
            auto g = [&](int X, int Y) { return _mm256_cvtph_ps(_mm_loadu_si128((const __m128i*)&a[((size_t)Y * w + X) * 8])); };
            __m256 s = _mm256_mul_ps(_mm256_add_ps(_mm256_add_ps(g(2 * x, 2 * y), g(2 * x + 1, 2 * y)), _mm256_add_ps(g(2 * x, 2 * y + 1), g(2 * x + 1, 2 * y + 1))), _mm256_set1_ps(.25f)); _mm_storeu_si128((__m128i*)&b[((size_t)y * W + x) * 8], _mm256_cvtps_ph(s, 0));
        }
        a.swap(b); w = W; h = H;
    }
    return t;
}
API void tex_free(void* t) { delete (Tex*)t; }
static inline __m256 fetch(const Tex& t, int l, int x, int y) { int w = t.w[l], h = t.h[l]; x %= w; if (x < 0) x += w; y = y < 0 ? 0 : y >= h ? h - 1 : y; return _mm256_cvtph_ps(_mm_loadu_si128((const __m128i*)&t.d[l][((size_t)y * w + x) * 8])); }
static inline __m256 bil(const Tex& t, int l, F u, F v) { F k = 1.f / (1 << l); F x = u * k - .5f, y = v * k - .5f; int ix = (int)floorf(x), iy = (int)floorf(y); F fx = x - ix, fy = y - iy; __m256 a = fetch(t, l, ix, iy), b = fetch(t, l, ix + 1, iy), c = fetch(t, l, ix, iy + 1), d = fetch(t, l, ix + 1, iy + 1); __m256 X = _mm256_set1_ps(fx), Y = _mm256_set1_ps(fy); a = _mm256_fmadd_ps(X, _mm256_sub_ps(b, a), a); c = _mm256_fmadd_ps(X, _mm256_sub_ps(d, c), c); return _mm256_fmadd_ps(Y, _mm256_sub_ps(c, a), a); }
static inline __m256 bsp(const Tex& t, int l, F u, F v) {   // cubic B-spline: smooth when a mip level is magnified for lens blur
    F k = 1.f / (1 << l); F x = u * k - .5f, y = v * k - .5f; int ix = (int)floorf(x), iy = (int)floorf(y); F f = x - ix, g = y - iy; F wx[4] = {(1 - f) * (1 - f) * (1 - f) / 6, (4 - 6 * f * f + 3 * f * f * f) / 6, (1 + 3 * f + 3 * f * f - 3 * f * f * f) / 6, f * f * f / 6}, wy[4] = {(1 - g) * (1 - g) * (1 - g) / 6, (4 - 6 * g * g + 3 * g * g * g) / 6, (1 + 3 * g + 3 * g * g - 3 * g * g * g) / 6, g * g * g / 6}; __m256 s = _mm256_setzero_ps();
    for (int j = 0; j < 4; j++) { __m256 q = _mm256_setzero_ps(); for (int i = 0; i < 4; i++) q = _mm256_fmadd_ps(_mm256_set1_ps(wx[i]), fetch(t, l, ix + i - 1, iy + j - 1), q); s = _mm256_fmadd_ps(_mm256_set1_ps(wy[j]), q, s); } return s;
}
static inline __m256 trilin(const Tex& t, F u, F v, F lod, bool soft) { lod = cl(lod, 0, t.n - 1.001f); int l = (int)lod; F f = lod - l; __m256 a, b; if (soft) { a = bsp(t, l, u, v); b = bsp(t, l + 1, u, v); } else { a = bil(t, l, u, v); if (f < .02f) return a; b = bil(t, l + 1, u, v); } return _mm256_fmadd_ps(_mm256_set1_ps(f), _mm256_sub_ps(b, a), a); }

// ------------------------------------------------------------------ ground rasters: (nl, ny, nx) floats on a regular world grid
struct Grid { F x0, y0, dx; int nx, ny, nl; const F* d; };
static inline F gs(const Grid& g, int l, F x, F y) { F a = cl((x - g.x0) / g.dx, 0, g.nx - 1.001f), b = cl((y - g.y0) / g.dx, 0, g.ny - 1.001f); int i = (int)a, j = (int)b; F f = a - i, e = b - j; const F* p = g.d + ((size_t)l * g.ny + j) * g.nx + i; return mixf(mixf(p[0], p[1], f), mixf(p[g.nx], p[g.nx + 1], f), e); }
enum { G_H, G_LX, G_LY, G_MASK, G_BURN, G_SUN, G_TR, G_TG, G_TB, G_FB, G_FF, G_VI, G_N };   // height, lean x/y, field mask, burn, sun visibility, tint rgb, fire light from behind / front, violet light

struct Row { F y, off, sc; int tex; uint32_t seed; };
struct RowP { F sun[3], sky[3], fireb[3], firef[3], viol[3], focus, coc, t, emb[3], H; int nt; F cut; };
static inline uint32_t hsh(uint32_t x) { x ^= x >> 16; x *= 0x7feb352du; x ^= x >> 15; x *= 0x846ca68bu; return x ^ (x >> 16); }
static inline F n1(F x, uint32_t s) { int i = (int)floorf(x); F f = x - i; f = f * f * (3 - 2 * f); F a = (hsh(i * 2654435761u + s) & 0xffff) / 65535.f, b = (hsh((i + 1) * 2654435761u + s) & 0xffff) / 65535.f; return a + (b - a) * f; }

// day/fire/burnt: arrays of nt textures. day: a,sun3,sky3 ; fire: a,back3,front3 ; burnt: a,back3,front3,sky(1). lay: premultiplied layer (H,W,4) with world-y in ly, drawn between rows.
API void rows(F* fb, const F* zb, int W, int H, const Cam* cam, const Row* R, int n, int first, int last, const Grid* g, const Haze* hz, const RowP* P, void** day, void** fire, void** burnt, const F* lay, const F* ly) {
    const int BL = 24; int nb = (W + BL - 1) / BL; const Cam& c = *cam; std::vector<std::vector<int>> buck;
    if (lay) { buck.resize(n + 1); std::vector<F> ys(n); for (int i = 0; i < n; i++) ys[i] = -R[i].y; for (int i = 0; i < W * H; i++) if (lay[i * 4 + 3] > .002f || lay[i * 4] + lay[i * 4 + 1] + lay[i * 4 + 2] > .002f) { int k = std::upper_bound(ys.begin(), ys.end(), -ly[i], [](F a, F b) { return a < b; }) - ys.begin(); buck[k].push_back(i); } }
    auto flush = [&](int k) { if (!lay) return; for (int i : buck[k]) { F* o = fb + (size_t)i * 4; const F* l = lay + (size_t)i * 4; F a = 1 - l[3]; for (int q = 0; q < 3; q++) o[q] = l[q] + o[q] * a; o[3] = l[3] + o[3] * a; } };
    for (int ri = first; ri < last; ri++) {
        flush(ri); const Row& r = R[ri]; F dy = r.y - c.p[1]; if (dy * c.f[1] < P->cut) continue;
        // screen extent per column block from projected foot and tip samples
        F d0 = dy / std::max(.2f, c.f[1]); F half = d0 * (W * .5f / c.fpx) * 1.15f + .8f, xc = c.p[0] + d0 * c.f[0]; int m = 160; std::vector<F> lo(nb, 1e9), hi(nb, -1e9);
        F ppx[2] = {0, 0}, ppy[2] = {0, 0}; bool ok0 = false;
        for (int k = 0; k <= m; k++) { F x = xc - half + 2 * half * k / m, h = gs(*g, G_H, x, r.y), px, py, qx, qy, z; F A[3] = {x, r.y, h - .08f}, B[3] = {x, r.y, h + P->H * r.sc * 1.42f + .1f}; F za = 0, zb_ = 0; for (int i = 0; i < 3; i++) { za += (A[i] - c.p[i]) * c.f[i]; zb_ += (B[i] - c.p[i]) * c.f[i]; } const F zn = .06f; if (za < zn && zb_ > zn) { F e = (zn - za) / (zb_ - za); A[2] += (B[2] - A[2]) * e; } else if (zb_ < zn && za > zn) { F e = (zn - zb_) / (za - zb_); B[2] += (A[2] - B[2]) * e; }      // looking up or down steeply, one end of the stalks is behind the lens: cut them there
            bool ok = proj(c, A, px, py, z) && proj(c, B, qx, qy, z); if (ok && ok0) { int b0 = std::max(0, (int)floorf((std::min(std::min(px, qx), std::min(ppx[0], ppx[1])) - 2) / BL)), b1 = std::min(nb - 1, (int)floorf((std::max(std::max(px, qx), std::max(ppx[0], ppx[1])) + 2) / BL)); F a = std::min(std::min(py, qy), std::min(ppy[0], ppy[1])), b = std::max(std::max(py, qy), std::max(ppy[0], ppy[1])); for (int bi = b0; bi <= b1; bi++) { lo[bi] = std::min(lo[bi], a); hi[bi] = std::max(hi[bi], b); } } ppx[0] = px; ppx[1] = qx; ppy[0] = py; ppy[1] = qy; ok0 = ok; }
        // one-dimensional tables along the row
        const int NT = 1024; F tx0 = xc - half - 2, tdx = (2 * half + 4) / (NT - 1); static thread_local std::vector<F> tab; tab.assign((size_t)NT * G_N, 0); F* T = tab.data();
        for (int k = 0; k < NT; k++) { F x = tx0 + tdx * k; for (int l = 0; l < G_N; l++) T[k * G_N + l] = gs(*g, l, x, r.y); }
        const Tex &TD = *(Tex*)day[r.tex]; const Tex* TF = fire ? (Tex*)fire[r.tex] : nullptr; const Tex* TB = burnt ? (Tex*)burnt[r.tex] : nullptr; F tw = TD.w[0], ppm = 1100; uint32_t sd = r.seed; F fade = sst(.20f, .80f, dy / std::max(.2f, c.f[1]));       // rows dissolve just before they pass the lens
#pragma omp parallel for schedule(dynamic, 2)
        for (int bi = 0; bi < nb; bi++) {
            if (hi[bi] < 0 || lo[bi] > H) continue; int ya = std::max(0, (int)floorf(lo[bi]) - 1), yb = std::min(H - 1, (int)ceilf(hi[bi]) + 1), xa = bi * BL, xb = std::min(W, xa + BL); F hd[3] = {0, 0, 0}, hc[3]; ray(c, (xa + xb) * .5f, (ya + yb) * .5f, hd); hazeC(*hz, hd, hc);
            for (int y = ya; y <= yb; y++) { F* o = fb + ((size_t)y * W + xa) * 4;
                for (int x = xa; x < xb; x++, o += 4) {
                    F d[3]; ray(c, x + .5f, y + .5f, d); F t = dy / d[1]; if (t < .05f || t > 1e4f) continue; F X = c.p[0] + t * d[0], Z = c.p[2] + t * d[2]; F q = (X - tx0) / tdx; if (q < 0 || q >= NT - 1) continue; int k = (int)q; F f = q - k; const F *A = T + (size_t)k * G_N, *B = A + G_N;
                    F s = Z - mixf(A[G_H], B[G_H], f); if (s < -.06f || s > P->H * 1.42f * r.sc) continue; F lx = mixf(A[G_LX], B[G_LX], f), lyy = mixf(A[G_LY], B[G_LY], f); F HH = P->H * r.sc; F jit = .84f + .32f * n1(X * 1.9f, sd); lx *= jit; F th2 = lx * lx + lyy * lyy; F qh = cl(s / HH, 0, 1.4f); F comp = 1 / std::max(.30f, 1 - .30f * th2 + .012f * th2 * th2); F s0 = s * (1 + (comp - 1) * cl(qh * 1.2f)); F q0 = cl(s0 / HH, 0, 1.3f); F DX = HH * lx * q0 * q0 * .52f * (1 - .11f * th2); F X0 = X - DX;
                    F hs = r.sc * (.845f + .20f * n1(X0 * .55f, sd + 7) + .11f * n1(X0 * 2.7f, sd + 11)); F tz = s0 / hs; if (tz > 1.195f) continue; F u = (X0 * ppm + r.off) , v = (1.20f - tz) * ppm; if (sd & 1) u = -u; u = fmodf(u, tw); if (u < 0) u += tw;
                    F mk = mixf(A[G_MASK], B[G_MASK], f); if (mk < .999f) { F e = n1(X0 * 6.f, sd + 3) * .7f + .15f; mk = sst(e - .12f, e + .12f, mk); } mk *= fade; if (mk < .004f) continue; if (zb) { const F* zp = zb + (size_t)y * W + x; F lim = t - .35f; int xl = x > 0 ? -1 : 0, xr = x < W - 1 ? 1 : 0, yu = y > 0 ? -W : 0, yd = y < H - 1 ? W : 0; F vis = ((zp[0] > lim) * 2 + (zp[xl] > lim) + (zp[xr] > lim) + (zp[yu] > lim) + (zp[yd] > lim)) / 6.f; mk *= vis; if (mk < .004f) continue; }      // stooks and walls hide the rows behind them
                    F tpp = ppm * t / c.fpx, coc = P->coc * fabsf(t - P->focus) / (t * P->focus) * c.fpx; F fl = sqrtf(tpp * tpp + coc * coc * tpp * tpp * .20f); F lod = log2f(std::max(fl * .92f, 1.f)); bool soft = coc > 2.5f || tpp < .55f; if (soft) lod = std::max(lod - .6f, 0.f); alignas(32) F S[8]; _mm256_store_ps(S, trilin(TD, u, v, lod, soft)); F a = S[0], br = mixf(A[G_BURN], B[G_BURN], f); if (a < .003f && br <= .01f) continue;
                    F sun = mixf(A[G_SUN], B[G_SUN], f) * (1 + .30f * lx * q0), rgb[3]; F tint[3] = {mixf(A[G_TR], B[G_TR], f), mixf(A[G_TG], B[G_TG], f), mixf(A[G_TB], B[G_TB], f)}; F vi = mixf(A[G_VI], B[G_VI], f); for (int i = 0; i < 3; i++) rgb[i] = (S[1 + i] * P->sun[i] * sun + S[4 + i] * (P->sky[i] + vi * P->viol[i])) * tint[i];
                    F Fb = mixf(A[G_FB], B[G_FB], f), Ff = mixf(A[G_FF], B[G_FF], f); alignas(32) F U[8]; if (TF && Fb + Ff > 1e-3f) { _mm256_store_ps(U, trilin(*TF, u, v, lod, soft)); for (int i = 0; i < 3; i++) rgb[i] += (U[1 + i] * Fb * P->fireb[i] + U[4 + i] * Ff * P->firef[i]) * tint[i]; }
                    if (TB && br > .01f) {   // ears burn first: charred stand replaces straw, with a glowing edge while it burns
                        F e = br * 1.30f - .30f * n1(X0 * 11.f, sd + 17) + .22f * (q0 - .6f); F w = sst(.20f, .55f, e); alignas(32) F V[8]; _mm256_store_ps(V, trilin(*TB, u * (F)TB->w[0] / tw, v + 60 * br, lod, soft)); F cut = sst(.0f, .25f, 1.12f - .55f * br - q0 + .25f * n1(X0 * 17.f, sd + 29)); F gl = sst(.16f, .34f, e) * sst(.80f, .46f, e) * (.4f + 1.2f * n1(X0 * 23.f + q0 * 15.f + P->t * 1.7f, sd + 5)); F a2 = V[0] * cut; for (int i = 0; i < 3; i++) { F b2 = (V[1 + i] * Fb * P->fireb[i] + V[4 + i] * Ff * P->firef[i]) * cut + V[0] * cut * .022f * (P->sky[i] * .9f + P->sun[i] * sun * .10f); rgb[i] = mixf(rgb[i], b2, w) + gl * P->emb[i] * mixf(a, a2, w); } a = mixf(a, a2, w);
                    }
                    F Tr = hazeT(*hz, t, c.p[2], Z); for (int i = 0; i < 3; i++) rgb[i] = rgb[i] * Tr + a * hc[i] * (1 - Tr); F na = 1 - a * mk; for (int i = 0; i < 3; i++) o[i] = rgb[i] * mk + o[i] * na; o[3] = a * mk + o[3] * na;
                } }
        }
    }
    if (last == n) flush(n);
}

// ------------------------------------------------------------------ plates
static inline void cub(F f, F w[4]) { w[0] = f * (-.5f + f * (1 - .5f * f)); w[1] = 1 + f * f * (-2.5f + 1.5f * f); w[2] = f * (.5f + f * (2 - 1.5f * f)); w[3] = f * f * (-.5f + .5f * f); }
// imgs: ng half-float images (h,w,4) premultiplied (alpha in the first); gain: ng*3; depth: z along plate camera axis (<=0 or huge = sky), smoothed for the search; depth0: the same pixel by pixel, for what is drawn later. sunk: index of the group that the sun raster dims.
API void plate(F* fb, F* zb, int W, int H, const Cam* cam, const uint16_t** imgs, int ng, const F* gain, const F* depth, const F* depth0, int w, int h, const Cam* pc, const Grid* g, int sunk, const F* sund, const Haze* hz, int over, F drift_h, const F* drift) {
    const Cam &c = *cam, &p = *pc;
    // colour, coverage and depth seen through the picture point (px, py); zlim: depth of what is already there
    auto look = [&](F px, F py, F zlim, F col[3], F& al, F& D) -> bool {
        F d[3]; ray(c, px, py, d); F u, v, z, Q[3]; D = 1e6f;
        if (!depth) { F P[3]; if (drift_h > 0 && d[2] > .004f) { F k = drift_h / d[2]; for (int i = 0; i < 3; i++) P[i] = p.p[i] + d[i] * k - (i < 2 ? drift[i] : 0); } else for (int i = 0; i < 3; i++) P[i] = p.p[i] + d[i] * 1e4f; if (!proj(p, P, u, v, z)) return false; }
        else {
            F P[3] = {p.p[0] + d[0], p.p[1] + d[1], p.p[2] + d[2]}; if (!proj(p, P, u, v, z)) return false;
            for (int it = 0; it < 6; it++) { int iu = (int)cl(u, 0, w - 1), iv = (int)cl(v, 0, h - 1); F zp = depth[(size_t)iv * w + iu]; if (!(zp > 0) || zp > 9e4f) zp = 9e4f; F e[3]; ray(p, u, v, e); for (int i = 0; i < 3; i++) Q[i] = p.p[i] + e[i] * zp - c.p[i]; D = Q[0] * c.f[0] + Q[1] * c.f[1] + Q[2] * c.f[2]; if (D < .05f) D = .05f; for (int i = 0; i < 3; i++) P[i] = c.p[i] + d[i] * D; if (!proj(p, P, u, v, z)) break; }
        }
        if (depth) {   // behind an edge the search jumps between the near and the far surface: fill the uncovered strip from the far one
            auto own = [&](F a, F b) { F zp = depth[(size_t)(int)cl(b, 0, h - 1) * w + (int)cl(a, 0, w - 1)], e[3]; if (!(zp > 0) || zp > 9e4f) zp = 9e4f; ray(p, a, b, e); F r = 0; for (int i = 0; i < 3; i++) r += (p.p[i] + e[i] * zp - c.p[i]) * c.f[i]; return std::max(r, .05f); };
            F D1 = own(u, v); if (fabsf(D1 - D) > .03f * D + .05f) { F P[3] = {c.p[0] + d[0] * D1, c.p[1] + d[1] * D1, c.p[2] + d[2] * D1}, u2, v2; if (proj(p, P, u2, v2, z)) { F D2 = own(u2, v2); if (D2 > D1) { u = u2; v = v2; D1 = D2; } } D = D1; }
        }
        if (u < 0 || v < 0 || u > w || v > h) { if (over) return false; u = cl(u, 0, w); v = cl(v, 0, h); }
        if (over && depth && D > zlim * 1.03f + .02f) return false;
        F fx = u - .5f, fy = v - .5f; int ix = (int)floorf(fx), iy = (int)floorf(fy); F wx[4], wy[4]; cub(fx - ix, wx); cub(fy - iy, wy); col[0] = col[1] = col[2] = al = 0; F Pw[3] = {c.p[0] + d[0] * D, c.p[1] + d[1] * D, c.p[2] + d[2] * D}; F sh = 1; if (g && sund && sunk >= 0 && D < 9e3f) { F k = Pw[2] / sund[2]; sh = gs(*g, 0, Pw[0] - sund[0] * k, Pw[1] - sund[1] * k); }
        for (int k = 0; k < ng; k++) { __m128 s = _mm_setzero_ps(), mn = _mm_set1_ps(1e30f), mx = _mm_set1_ps(-1e30f); for (int j = 0; j < 4; j++) { int Y = std::min(std::max(iy + j - 1, 0), h - 1); __m128 q = _mm_setzero_ps(); for (int i = 0; i < 4; i++) { int X = std::min(std::max(ix + i - 1, 0), w - 1); __m128 e = _mm_cvtph_ps(_mm_loadl_epi64((const __m128i*)(imgs[k] + ((size_t)Y * w + X) * 4))); if ((i == 1 || i == 2) && (j == 1 || j == 2)) { mn = _mm_min_ps(mn, e); mx = _mm_max_ps(mx, e); } q = _mm_fmadd_ps(_mm_set1_ps(wx[i]), e, q); } s = _mm_fmadd_ps(_mm_set1_ps(wy[j]), q, s); } s = _mm_min_ps(_mm_max_ps(s, mn), mx); alignas(16) F S[4]; _mm_store_ps(S, s); F m = k == sunk ? sh : 1; for (int i = 0; i < 3; i++) col[i] += S[i] * gain[k * 3 + i] * m; if (k == 0) al = S[3]; }
        if (depth && hz && D < 8e4f) { F hc[3], ln = sqrtf(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]); hazeC(*hz, d, hc); F Tr = hazeT(*hz, D * ln, c.p[2], Pw[2]); for (int i = 0; i < 3; i++) col[i] = col[i] * Tr + al * hc[i] * (1 - Tr); }
        if (depth0) { F zp = depth0[(size_t)(int)cl(v, 0, h - 1) * w + (int)cl(u, 0, w - 1)], e[3]; if (!(zp > 0) || zp > 9e4f) zp = 9e4f; ray(p, u, v, e); D = 0; for (int i = 0; i < 3; i++) D += (p.p[i] + e[i] * zp - c.p[i]) * c.f[i]; D = std::max(D, .05f); }
        return true;
    };
    std::vector<F> rgba((size_t)W * H * 4), zs((size_t)W * H);
#pragma omp parallel for schedule(dynamic, 8)
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { size_t n = (size_t)y * W + x; F D; zs[n] = look(x + .5f, y + .5f, zb ? zb[n] : 1e9f, &rgba[n * 4], rgba[n * 4 + 3], D) ? D : -1; }
#pragma omp parallel for schedule(dynamic, 8)
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
        size_t n = (size_t)y * W + x; F q[4], D = zs[n]; for (int i = 0; i < 4; i++) q[i] = D < 0 ? 0 : rgba[n * 4 + i];
        if (depth) {   // outlines: nine samples instead of one, or thin straws and leaves break up into dots
            bool edge = false; for (int j = -1; j < 2 && !edge; j++) for (int i = -1; i < 2; i++) { int X = x + i, Y = y + j; if (X < 0 || Y < 0 || X >= W || Y >= H) continue; F e = zs[(size_t)Y * W + X]; if ((e < 0) != (D < 0) || fabsf(e - D) > .03f * std::min(e, D) + .05f) { edge = true; break; } }
            if (edge) { for (int j = -1; j < 2; j++) for (int i = -1; i < 2; i++) if (i || j) { F r[4], E; if (look(x + .5f + i / 3.f, y + .5f + j / 3.f, zb ? zb[n] : 1e9f, r, r[3], E)) { for (int k = 0; k < 4; k++) q[k] += r[k]; if (D < 0) D = E; } } for (F& k : q) k /= 9; }
        }
        if (D < 0) continue;
        F* o = fb + n * 4; if (over) { for (int i = 0; i < 3; i++) o[i] = q[i] + o[i] * (1 - q[3]); o[3] = q[3] + o[3] * (1 - q[3]); } else { for (int i = 0; i < 3; i++) o[i] = q[i]; o[3] = 1; } if (zb && (q[3] > .5f || !over)) zb[n] = D;
    }
}

// layer over with optional per-pixel depth test against zb (soft over a few centimetres)
API void layer(F* fb, F* zb, int W, int H, const F* l, const F* lz, F zadd) {
    std::vector<F> z0; if (lz && zb) z0.assign(zb, zb + (size_t)W * H);
#pragma omp parallel for
    for (int i = 0; i < W * H; i++) { const F* s = l + (size_t)i * 4; if (s[3] <= 0 && s[0] + s[1] + s[2] <= 0) continue; F m = 1; if (lz && zb) { int x = i % W, y = i / W; F g = 0; int n = 0; for (int j = std::max(y - 1, 0); j <= std::min(y + 1, H - 1); j++) for (int q = std::max(x - 1, 0); q <= std::min(x + 1, W - 1); q++, n++) g += sst(-.10f, .10f, z0[(size_t)j * W + q] - lz[i] - zadd); m = g / n; if (m <= 0) continue; } F a = 1 - s[3] * m; F* o = fb + (size_t)i * 4; for (int k = 0; k < 3; k++) o[k] = s[k] * m + o[k] * a; o[3] = s[3] * m + o[3] * a; if (zb && lz && s[3] * m > .5f) zb[i] = lz[i]; }
}

// air between the camera and a premultiplied layer (depth lz along the view axis); k scales the density
API void air(F* l, const F* lz, int W, int H, const Cam* cam, const Haze* hz, F k) {
    const Cam& c = *cam; Haze h = *hz; h.k *= k;
#pragma omp parallel for schedule(dynamic, 8)
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { F* o = l + ((size_t)y * W + x) * 4; if (o[3] < .002f && o[0] + o[1] + o[2] < .002f) continue; F d[3], hc[3], z = std::min(lz[(size_t)y * W + x], 5000.f); ray(c, x + .5f, y + .5f, d); hazeC(h, d, hc); F ln = sqrtf(d[0] * d[0] + d[1] * d[1] + d[2] * d[2]), T = hazeT(h, z * ln, c.p[2], c.p[2] + d[2] * z); for (int i = 0; i < 3; i++) o[i] = o[i] * T + o[3] * hc[i] * (1 - T); }
}

// ------------------------------------------------------------------ particles: capsules between two screen points with radii, soft edge; premultiplied colour + alpha
struct Splat { F x0, y0, x1, y1, r0, r1, z, col[3], a, soft; };
API void splats(F* fb, const F* zb, int W, int H, const Splat* s, int n) {
    const int T = 64; int tx = (W + T - 1) / T, ty = (H + T - 1) / T; std::vector<std::vector<int>> bin(tx * ty);
    for (int i = 0; i < n; i++) { const Splat& p = s[i]; F r = std::max(p.r0, p.r1) * (1 + p.soft) + 1.5f; int a = std::max(0, (int)floorf((std::min(p.x0, p.x1) - r) / T)), b = std::min(tx - 1, (int)floorf((std::max(p.x0, p.x1) + r) / T)), c = std::max(0, (int)floorf((std::min(p.y0, p.y1) - r) / T)), d = std::min(ty - 1, (int)floorf((std::max(p.y0, p.y1) + r) / T)); for (int Y = c; Y <= d; Y++) for (int X = a; X <= b; X++) bin[Y * tx + X].push_back(i); }
#pragma omp parallel for schedule(dynamic, 1)
    for (int q = 0; q < tx * ty; q++) for (int i : bin[q]) {
        const Splat& p = s[i]; int X0 = (q % tx) * T, Y0 = (q / tx) * T, X1 = std::min(W, X0 + T), Y1 = std::min(H, Y0 + T); F r = std::max(p.r0, p.r1) * (1 + p.soft) + 1.5f; X0 = std::max(X0, (int)floorf(std::min(p.x0, p.x1) - r)); X1 = std::min(X1, (int)ceilf(std::max(p.x0, p.x1) + r) + 1); Y0 = std::max(Y0, (int)floorf(std::min(p.y0, p.y1) - r)); Y1 = std::min(Y1, (int)ceilf(std::max(p.y0, p.y1) + r) + 1); F dx = p.x1 - p.x0, dy = p.y1 - p.y0, L2 = dx * dx + dy * dy + 1e-6f;
        for (int y = Y0; y < Y1; y++) for (int x = X0; x < X1; x++) { size_t k = (size_t)y * W + x; if (zb && zb[k] < p.z) continue; F ax = x + .5f - p.x0, ay = y + .5f - p.y0, t = cl((ax * dx + ay * dy) / L2); F ex = ax - t * dx, ey = ay - t * dy, e = sqrtf(ex * ex + ey * ey), R = mixf(p.r0, p.r1, t); F w = p.soft > 0 ? expf(-2.2f * (e / R) * (e / R)) : cl(R + .5f - e) * std::min(1.f, R * 2 + .2f); if (w < .002f) continue; F* o = fb + k * 4; F na = 1 - p.a * w; for (int c = 0; c < 3; c++) o[c] = p.col[c] * w + o[c] * na; }
    }
}

// ------------------------------------------------------------------ post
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

// tap k of n along a streak: its place t (parts of the streak) and its weight. The exposure opens and closes gradually, bright points leave streaks with soft ends instead of bars
static inline F tap(int k, int n, F& t) { if (n < 2) { t = 0; return 1; } F u = (k + .5f) / n, a = std::min(1.f, std::min(u, 1 - u) / .38f); t = (u - .5f) * 1.36f; return a * a * (3 - 2 * a); }

// motion blur of a premultiplied layer along a field of movements (pixels during the exposure, given at a coarse size w x h)
API void smear(const F* in, F* out, int W, int H, const F* v, int w, int h) {
#pragma omp parallel for schedule(dynamic, 8)
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
        F bx = cl((x + .5f) * w / W - .5f, 0, w - 1.001f), by = cl((y + .5f) * h / H - .5f, 0, h - 1.001f); int i = (int)bx, j = (int)by; F f = bx - i, g = by - j; const F* p = v + ((size_t)j * w + i) * 2; F dx = mixf(mixf(p[0], p[2], f), mixf(p[2 * w], p[2 * w + 2], f), g), dy = mixf(mixf(p[1], p[3], f), mixf(p[2 * w + 1], p[2 * w + 3], f), g);
        F L = hypotf(dx, dy); int n = L < .6f ? 1 : std::min(72, (int)(L * 1.2f) + 3); F s[4] = {0, 0, 0, 0}, sum = 0;
        for (int k = 0; k < n; k++) { F t, g_ = tap(k, n, t), a = cl(x + dx * t, 0, W - 1.001f), b = cl(y + dy * t, 0, H - 1.001f); int u = (int)a, r = (int)b; F e = a - u, q = b - r; const F *c = in + ((size_t)r * W + u) * 4, *d = c + (size_t)W * 4; sum += g_; for (int m = 0; m < 4; m++) s[m] += g_ * mixf(mixf(c[m], c[m + 4], e), mixf(d[m], d[m + 4], e), q); }
        F* o = out + ((size_t)y * W + x) * 4; for (int m = 0; m < 4; m++) o[m] = s[m] / sum;
    }
}

// screen-space displacement (heat shimmer) and rotational shake blur: out = average of n taps of in along (dx,dy) + displacement field at quarter size
API void warp(const F* in, F* out, int W, int H, const F* disp, int w, int h, const F* mot, int n) {
#pragma omp parallel for schedule(dynamic, 8)
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { F ox = 0, oy = 0; if (disp) { F bx = cl((x + .5f) * w / W - .5f, 0, w - 1.001f), by = cl((y + .5f) * h / H - .5f, 0, h - 1.001f); int i = (int)bx, j = (int)by; F f = bx - i, g = by - j; const F* p = disp + ((size_t)j * w + i) * 2; ox = mixf(mixf(p[0], p[2], f), mixf(p[2 * w], p[2 * w + 2], f), g); oy = mixf(mixf(p[1], p[3], f), mixf(p[2 * w + 1], p[2 * w + 3], f), g); }
        F s[3] = {0, 0, 0}, sum = 0; for (int k = 0; k < n; k++) { F t, e_ = tap(k, n, t); sum += e_; F u = x + ox + (mot ? mot[0] * t - mot[2] * t * (y - H * .5f) : 0), v = y + oy + (mot ? mot[1] * t + mot[2] * t * (x - W * .5f) : 0); u = cl(u, 0, W - 1.001f); v = cl(v, 0, H - 1.001f); int i = (int)u, j = (int)v; F f = u - i, g = v - j; const F* p = in + ((size_t)j * W + i) * 4; const F* q = p + (size_t)W * 4; for (int c = 0; c < 3; c++) s[c] += e_ * mixf(mixf(p[c], p[c + 4], f), mixf(q[c], q[c + 4], f), g); } F* o = out + ((size_t)y * W + x) * 4; for (int c = 0; c < 3; c++) o[c] = s[c] / sum; o[3] = 1; }
}
