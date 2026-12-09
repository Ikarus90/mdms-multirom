/* MDMS - Mega Drive multi-game menu (own implementation).
 * Runs from ROM window 0 of an SSF-style mapper. All data comes from the
 * config block at CFG_ADDR written by the generator. */
#include "cfg.h"

#define VDPD16 (*(volatile u16 *)0xC00000)
#define VDPD32 (*(volatile u32 *)0xC00000)
#define VDPC16 (*(volatile u16 *)0xC00004)
#define VDPC32 (*(volatile u32 *)0xC00004)
#define PSG    (*(volatile u8 *)0xC00011)
#define Z80BUS (*(volatile u16 *)0xA11100)
#define Z80RST (*(volatile u16 *)0xA11200)
#define YMST   (*(volatile u8 *)0xA04000)

#define REPEAT(n) for (u32 _k = 0, _n = (n); _k < _n; _k++)
static const Cfg *const cfg = (const Cfg *)CFG_ADDR;

/* ---- VRAM layout ---- */
#define NT_A   0xC000u
#define NT_B   0xE000u
#define HSCRL  0xB800u
#define SPR_TAB 0xB000u
#define T_FONT_A 1
#define T_FONT_B 65
#define T_FONT_C 129
#define T_FRAME  193
#define T_COVER  256
#define T_BG     560
#define BG_MAXT  848

/* ---------------- libgcc-like helpers (no libc) ---------------- */
u32 __mulsi3(u32 a, u32 b) {
    u32 r = 0;
    if (((a | b) >> 16) == 0) {
        register u32 x __asm__("d0") = a; register u32 y __asm__("d1") = b;
        __asm__ volatile(".short 0xC0C1" : "+r"(x) : "r"(y) : "cc");     /* mulu.w d1,d0 */
        return x;
    }
    while (b) { if (b & 1) r += a; a <<= 1; b >>= 1; } return r; }
u32 __udivmodsi4(u32 n, u32 d, u32 *rem) {
    u32 q = 0, r = 0; int i;
    if (!d) { *rem = 0; return 0xFFFFFFFFu; }
    for (i = 31; i >= 0; i--) { r = (r << 1) | ((n >> i) & 1); if (r >= d) { r -= d; q |= (1u << i); } }
    *rem = r; return q;
}
u32 __udivsi3(u32 n, u32 d) { u32 r; return __udivmodsi4(n, d, &r); }
u32 __umodsi3(u32 n, u32 d) { u32 r; __udivmodsi4(n, d, &r); return r; }
int __divsi3(int n, int d) { int neg = 0; u32 r; if (n < 0) { n = -n; neg ^= 1; } if (d < 0) { d = -d; neg ^= 1; } u32 q = __udivmodsi4(n, d, &r); return neg ? -(int)q : (int)q; }
int __modsi3(int n, int d) { int neg = 0; u32 r; if (n < 0) { n = -n; neg = 1; } if (d < 0) d = -d; __udivmodsi4(n, d, &r); return neg ? -(int)r : (int)r; }
void *memcpy(void *d, const void *s, u32 n) { volatile u8 *dd = d; const volatile u8 *ss = s; REPEAT(n) *dd++ = *ss++; return d; }
void *memset(void *d, int c, u32 n) { volatile u8 *dd = d; REPEAT(n) *dd++ = (u8)c; return d; }

/* All mutable state lives at a fixed RAM address (the m68k backend would otherwise
 * use PC-relative addressing for statics, which cannot work from ROM). */
typedef struct {
    volatile u16 vbl_count;
    u8 is_pal, pal_div;
    u8 ymsh[2][256];
    u16 ptone[4]; u8 pvol[4];
    const u8 *mus_p, *mus_loop_p; u16 mus_wait; u8 mus_on, mus_latch;
    const u8 *sfx_p; u16 sfx_wait; u8 sfx_active, sfx_ym, sfx_psg;
    u16 ngames, sel;
    u16 bgx, bgy, pulse_ph;
    u8 anim, dir, pend, mcnt, pl_init, sbuf[3], nbuf[3], mbuf[4], mstart[4];
    s8 mfrom[4], mto[4], mcur[4];
    u16 pl_pos, pl_dst, pl_gi, t0, mend; const u32 *pl_src;
} Glob;
#define GLOB_ADDR 0xFF0200u
#define G (*(volatile Glob *)GLOB_ADDR)

/* NOTE: variable-bit tests (x & (1<<n)) are miscompiled by LLVM 18 m68k (btst with inverted condition) */
static const u8 BITV[8] = {1, 2, 4, 8, 16, 32, 64, 128};
static inline void nop(void) { __asm__ volatile("nop"); }

/* ---------------- state ---------------- */

/* ================= AUDIO ================= */

static void z80_req(void) { Z80BUS = 0x100; while (Z80BUS & 0x100) ; }
static void z80_rel(void) { Z80BUS = 0; }

static void ym_w(int part, int reg, int val) {
    volatile u8 *b = (volatile u8 *)0xA04000;
    if (part) b = (volatile u8 *)0xA04002;
    while (YMST & 0x80) ;
    b[0] = reg; nop(); nop();
    while (YMST & 0x80) ;
    b[1] = val;
}
static void psg_w(int v) { PSG = v; }

static int ch_of(int part, int reg, int val) {
    if (reg < 0x30) {
        if (reg == 0x28) { int c = val & 7; if ((c & 3) == 3) return -1; return (c & 3) + (c >> 2) * 3; }
        return -1;
    }
    if (reg >= 0xA8 && reg <= 0xAE) return -1;
    if ((reg & 3) == 3) return -1;
    return (reg & 3) + part * 3;
}

static const u8 KEYCODE[6] = {0, 1, 2, 4, 5, 6}, PARTOF[6] = {0, 0, 0, 1, 1, 1}, IDXOF[6] = {0, 1, 2, 0, 1, 2};
static void ym_keyoff_ch(int c) { ym_w(0, 0x28, KEYCODE[c]); }

static void ym_restore(int mask) {
    int c, base, s;
    for (c = 0; c < 6; c++) if (mask & BITV[c]) {
        int part = PARTOF[c], i = IDXOF[c];
        for (base = 0x30; base <= 0x90; base += 0x10)
            for (s = 0; s < 16; s += 4) ym_w(part, base + s + i, G.ymsh[part][base + s + i]);
        ym_w(part, 0xA4 + i, G.ymsh[part][0xA4 + i]); ym_w(part, 0xA0 + i, G.ymsh[part][0xA0 + i]);
        ym_w(part, 0xB0 + i, G.ymsh[part][0xB0 + i]); ym_w(part, 0xB4 + i, G.ymsh[part][0xB4 + i]);
    }
}
static void psg_restore(int mask) {
    int c;
    for (c = 0; c < 4; c++) if (mask & BITV[c]) {
        psg_w(0x80 | (c << 5) | (G.ptone[c] & 15));
        if (c < 3) psg_w((G.ptone[c] >> 4) & 0x3F);
        psg_w(0x90 | (c << 5) | G.pvol[c]);
    }
}

static void shadow_psg(int v) {
    int ch, isvol;
    if (v & 0x80) G.mus_latch = (v >> 4) & 7;
    ch = G.mus_latch >> 1; isvol = G.mus_latch & 1;
    if (v & 0x80) { if (isvol) G.pvol[ch] = v & 15; else G.ptone[ch] = (G.ptone[ch] & 0x3F0) | (v & 15); }
    else G.ptone[ch] = (G.ptone[ch] & 15) | ((u16)(v & 0x3F) << 4);
    if (G.sfx_active && (G.sfx_psg & BITV[ch])) return;
    psg_w(v);
}
static void mus_ym(int part, int reg, int val) {
    int ch = ch_of(part, reg, val);
    if (reg >= 0x30) G.ymsh[part][reg] = val;
    if (ch >= 0 && G.sfx_active && (G.sfx_ym & BITV[ch])) return;
    ym_w(part, reg, val);
}

static void mus_silence(void) {
    int c;
    for (c = 0; c < 6; c++) ym_keyoff_ch(c);
    for (c = 0; c < 4; c++) psg_w(0x9F | (c << 5));
}

static void mus_tick(void) {
    int guard = 0;
    if (!G.mus_on) return;
    if (G.mus_wait) { G.mus_wait--; return; }
    for (;;) {
        int b = *G.mus_p++;
        if (b == 0) {
            if (!G.mus_loop_p) { G.mus_on = 0; mus_silence(); return; }
            mus_silence(); G.mus_p = G.mus_loop_p;
            if (++guard > 4) return;
        } else if (b < 0x40) { G.mus_wait = b - 1; return; }
        else if (b < 0x80) { int n = (b & 0x3F) + 1; REPEAT(n) shadow_psg(*G.mus_p++); }
        else { int n = (b & 0x3F) + 1, part = (b >> 6) & 1; REPEAT(n) { int r = G.mus_p[0], v = G.mus_p[1]; G.mus_p += 2; mus_ym(part, r, v); } }
    }
}

static void sfx_stop(void) {
    if (!G.sfx_active) return;
    G.sfx_active = 0;
    { int c; for (c = 0; c < 6; c++) if (G.sfx_ym & BITV[c]) ym_keyoff_ch(c); }
    { int c; for (c = 0; c < 4; c++) if (G.sfx_psg & BITV[c]) psg_w(0x9F | (c << 5)); }
    ym_restore(G.sfx_ym); psg_restore(G.sfx_psg);
}
static void sfx_tick(void) {
    if (!G.sfx_active) return;
    if (G.sfx_wait) { G.sfx_wait--; return; }
    for (;;) {
        int b = *G.sfx_p++;
        if (b == 0) { sfx_stop(); return; }
        else if (b < 0x40) { G.sfx_wait = b - 1; return; }
        else if (b < 0x80) { int n = (b & 0x3F) + 1; REPEAT(n) psg_w(*G.sfx_p++); }
        else { int n = (b & 0x3F) + 1, part = (b >> 6) & 1; REPEAT(n) { int r = G.sfx_p[0], v = G.sfx_p[1]; G.sfx_p += 2; ym_w(part, r, v); } }
    }
}

static void audio_tick(void) {
    if (!G.mus_on && !G.sfx_active) return;
    z80_req();
    sfx_tick(); mus_tick();
    z80_rel();
}

static void sfx_play(u32 addr) {
    const u8 *h;
    int c;
    if (!addr) return;
    h = (const u8 *)addr;
    __asm__ volatile(".short 0x46FC,0x2700" ::: "memory");
    z80_req();
    sfx_stop();
    G.sfx_ym = h[0]; G.sfx_psg = h[1];
    for (c = 0; c < 6; c++) if (G.sfx_ym & BITV[c]) ym_keyoff_ch(c);
    for (c = 0; c < 4; c++) if (G.sfx_psg & BITV[c]) psg_w(0x9F | (c << 5));
    G.sfx_p = h + 2; G.sfx_wait = 0; G.sfx_active = 1;
    z80_rel();
    __asm__ volatile(".short 0x46FC,0x2000" ::: "memory");
}

static void audio_init(void) {
    int c; int i;
    for (c = 0; c < 4; c++) { G.ptone[c] = 0; G.pvol[c] = 15; }
    for (i = 0; i < 256; i++) { G.ymsh[0][i] = 0; G.ymsh[1][i] = 0; }
    G.mus_on = 0; G.sfx_active = 0; G.mus_wait = 0; G.mus_latch = 0;
    z80_req();
    ym_w(0, 0x2B, 0); ym_w(0, 0x27, 0);
    mus_silence();
    z80_rel();
}
static void music_start(void) {
    if (!(cfg->flags & F_MUSIC) || !cfg->music) return;
    G.mus_p = (const u8 *)cfg->music; G.mus_loop_p = cfg->music_loop ? (const u8 *)cfg->music_loop : 0;
    G.mus_wait = 0; G.mus_on = 1;
}

/* ================= VDP ================= */
static void vdp_reg(int r, int v) { VDPC16 = 0x8000 | ((u16)r << 8) | v; }
static void vram_addr(int a) { VDPC32 = 0x40000000u | ((u32)(a & 0x3FFF) << 16) | ((a >> 14) & 3); }
static void cram_addr(int a) { VDPC32 = 0xC0000000u | ((u32)a << 16); }
static void vsram_addr(int a) { VDPC32 = 0x40000010u | ((u32)a << 16); }

static void vram_copy(int addr, const u32 *src, int nlongs) {
    vram_addr(addr);
    REPEAT(nlongs) VDPD32 = *src++;
}
static void cram_copy(int addr, const u16 *src, int nwords) {
    cram_addr(addr);
    REPEAT(nwords) VDPD16 = *src++;
}
static void vram_fill_w(int addr, int val, int nwords) {
    vram_addr(addr);
    REPEAT(nwords) VDPD16 = val;
}
static void display(int on) { vdp_reg(1, on ? 0x64 : 0x24); }

static void vsync(void) { int c = G.vbl_count; while (c == G.vbl_count) ; }

/* ---- text ---- */
static int up_char(int c) {
    if (c >= 'a' && c <= 'z') c -= 32;
    if (c < 0x20 || c > 0x5F) c = '?';
    return c - 0x20;
}
static int slen(const char *s) { int n = 0; while (s[n]) n++; return n; }
static void put_text(int x, int y, const char *s, int fbase) {
    int i = 0;
    vram_addr(NT_A + ((u16)y * 64 + x) * 2);
    while (s[i] && x + i < 40) { VDPD16 = fbase + up_char((u8)s[i]); i++; }
}
static void clear_row(int y) { vram_fill_w(NT_A + (u16)y * 128, 0, 40); }
static void center_text(int y, const char *s, int fbase) {
    int n = slen(s);
    if (n > 40) n = 40;
    clear_row(y);
    if (n) put_text((40 - n) / 2, y, s, fbase);
}
static void num2(char *o, int v) { int t = 0; while (v >= 10) { v -= 10; t++; } o[0] = '0' + t; o[1] = '0' + v; }

/* ---- pad ---- */
#define P_UP 1
#define P_DOWN 2
#define P_LEFT 4
#define P_RIGHT 8
#define P_B 0x10
#define P_C 0x20
#define P_A 0x40
#define P_START 0x80
static int pad_read(void) {
    volatile u8 *p = (volatile u8 *)0xA10003;
    int a, b;
    p[0] = 0x40; nop(); nop(); nop(); nop(); a = p[0];
    p[0] = 0x00; nop(); nop(); nop(); nop(); b = p[0];
    return (u16)((~a) & 0x3F) | (u16)(((~b) & 0x20) << 2) | (u16)(((~b) & 0x10) << 2);
}

/* ---- UI state ---- */

static const Game *game(int i) { return (const Game *)(cfg->games) + i; }

/* ---- covers ----
 * Three VRAM tile buffers (and palette lines 1..3). Each cover is a 10x10 tile block in plane A.
 * Like the 6-Pak menu, the covers are moved by rewriting the nametable one tile column per
 * frame, one cover after the other (cascade). */
static const u16 CBASE[3] = { T_COVER, T_COVER + 100, T_COVER + 200 };
static const s8 XSLOT[3] = { 4, 15, 26 };
static void draw_cover_cols(int buf, int col) {
    int r, x, xs = col - 1, xe = col + 10, t0 = CBASE[buf];
    u16 pal = (u16)(buf + 1) << 13;
    if (xs < 0) xs = 0;
    if (xe > 39) xe = 39;
    if (xs > xe) return;
    for (r = 0; r < 10; r++) {
        vram_addr(NT_A + ((8 + r) << 7) + xs * 2);
        for (x = xs; x <= xe; x++) {
            int c = x - col;
            if (c < 0) VDPD16 = 0;
            else if (c > 9) VDPD16 = 0;
            else VDPD16 = (t0 + c) | pal;
        }
        t0 += 10;
    }
    (void)0;
}
static void load_cover_buf(int buf, int gi) {
    vram_copy(CBASE[buf] * 32, (const u32 *)game(gi)->cover_tiles, 800);
    cram_copy(32 * (buf + 1), (const u16 *)game(gi)->cover_pal, 16);
}
static void draw_title(void) {
    char buf[8];
    int n = G.ngames;
    center_text(3, game(G.sel)->name, T_FONT_B);
    num2(buf, G.sel + 1); buf[2] = '/'; num2(buf + 3, n); buf[5] = 0;
    center_text(20, buf, T_FONT_A);
}
static void show_game(int blank) {
    int n = G.ngames, s;
    if (blank) { vsync(); display(0); }
    if (n == 0) { center_text(3, "NO GAMES", T_FONT_B); if (blank) display(1); return; }
    G.sbuf[0] = 0; G.sbuf[1] = 1; G.sbuf[2] = 2;
    draw_title();
    load_cover_buf(1, G.sel); draw_cover_cols(1, XSLOT[1]);
    if (n >= 3) { load_cover_buf(0, (G.sel + n - 1) % n); draw_cover_cols(0, XSLOT[0]); }
    if (n >= 2) { load_cover_buf(2, (G.sel + 1) % n); draw_cover_cols(2, XSLOT[2]); }
    (void)s;
    if (blank) display(1);
}

/* ---- cascade animation ----
 * Move "right" (D=+1): the right cover leaves first, then the centre one takes its place, then the
 * left one takes the centre, and the new cover enters from the left. "Left" is the mirror. */
#define STAG 7
static const s8 ORD[2][2][3] = { { { 2, 1, 0 }, { 2, 1, -1 } },      /* right: n>=3 / n==2 */
                                 { { 0, 1, 2 }, { 1, 2, -1 } } };    /* left */
static const s8 EXITC[2] = { 40, -10 }, ENTERC[2] = { -10, 40 };
static const u8 VARIANT[4] = { 0, 1, 1, 0 }, CNT3[4] = { 3, 2, 2, 3 };
static int iabs(int v) { if (v < 0) return -v; return v; }
static void anim_begin(int dir) {
    int n = G.ngames, d = dir & 1, v, cnt, k, slot, steps0, ts, gi_in, gi_old;
    k = n; if (k > 3) k = 3;
    v = VARIANT[k]; cnt = CNT3[k];
    if (d == 0) G.sel = (G.sel + n - 1) % n; else G.sel = (G.sel + 1) % n;
    G.dir = d; G.anim = 1; G.pl_init = 0; G.pl_pos = 800;
    for (k = 0; k < cnt; k++) {
        slot = ORD[d][v][k];
        G.mbuf[k] = G.sbuf[slot];
        G.mfrom[k] = XSLOT[slot]; G.mcur[k] = XSLOT[slot];
        if (k == 0) G.mto[k] = EXITC[d]; else G.mto[k] = XSLOT[(int)ORD[d][v][k - 1]];
        G.mstart[k] = k * STAG;
        G.nbuf[slot] = G.sbuf[slot];
    }
    for (k = 1; k < cnt; k++) G.nbuf[(int)ORD[d][v][k - 1]] = G.mbuf[k];
    ts = ORD[d][v][cnt - 1];
    G.nbuf[ts] = G.mbuf[0];
    G.mbuf[cnt] = G.mbuf[0];                         /* the entering cover reuses the buffer that was freed */
    G.mfrom[cnt] = ENTERC[d]; G.mcur[cnt] = ENTERC[d]; G.mto[cnt] = XSLOT[ts];
    steps0 = iabs(G.mto[0] - G.mfrom[0]);
    k = cnt * STAG; if (k < steps0 + 3) k = steps0 + 3;
    G.mstart[cnt] = k;
    G.mcnt = cnt + 1;
    G.mend = k + iabs(G.mto[cnt] - G.mfrom[cnt]);
    /* which game enters, and is it the one that is leaving (always true up to 3 games)? */
    if (ts == 0) gi_in = G.sel + n - 1; else if (ts == 2) gi_in = G.sel + 1; else gi_in = G.sel;
    gi_in = gi_in % n;
    {   int os = G.sel;                                 /* selection before the move */
        if (d == 0) os = (G.sel + 1) % n; else os = (G.sel + n - 1) % n;
        slot = ORD[d][v][0];
        if (slot == 0) gi_old = os + n - 1; else if (slot == 2) gi_old = os + 1; else gi_old = os;
        gi_old = gi_old % n;
    }
    if (gi_in != gi_old) { G.pl_pos = 0; G.pl_gi = gi_in; G.pl_dst = CBASE[G.mbuf[0]] * 32; G.pl_src = (const u32 *)game(gi_in)->cover_tiles; }
    clear_row(3); clear_row(20);
    G.t0 = G.vbl_count;
}
static void req_move(int dir) {
    if (G.anim) G.pend = dir + 1; else anim_begin(dir);
}
static void preload_slice(void) {
    int cnt = 800 - G.pl_pos;
    if (cnt <= 0) return;
    if (cnt > 267) cnt = 267;
    vram_copy(G.pl_dst + G.pl_pos * 4, G.pl_src + G.pl_pos, cnt);
    G.pl_pos += cnt;
}
/* Time-based (follows the VBlank counter): a late frame can never make two covers jump at once. */
static void anim_step(void) {
    int st = (u16)(G.vbl_count - G.t0), k, e, steps, col, d = G.dir & 1, cnt = G.mcnt - 1;
    if (st > 250) st = 250;
    /* leader gone -> pre-load the entering cover (only needed with 4+ games) */
    if (st >= iabs(G.mto[0] - G.mfrom[0]) && G.pl_init == 0) {
        G.pl_init = 1;
        if (G.pl_pos < 800) cram_copy(32 * (G.mbuf[0] + 1), (const u16 *)game(G.pl_gi)->cover_pal, 16);
    }
    if (G.pl_init && G.pl_pos < 800) preload_slice();
    for (k = 0; k < G.mcnt; k++) {
        e = st - G.mstart[k];
        if (e < 0) continue;
        if (k == cnt) { while (G.pl_pos < 800) preload_slice(); }
        steps = G.mto[k] - G.mfrom[k];
        if (steps < 0) { steps = -steps; if (e > steps) e = steps; col = G.mfrom[k] - e; }
        else { if (e > steps) e = steps; col = G.mfrom[k] + e; }
        if (col != G.mcur[k]) { G.mcur[k] = col; draw_cover_cols(G.mbuf[k], col); }
    }
    if (st >= G.mend) {
        G.sbuf[0] = G.nbuf[0]; G.sbuf[1] = G.nbuf[1]; G.sbuf[2] = G.nbuf[2];
        draw_title();
        G.anim = 0;
    }
    (void)d;
}

static void draw_frame_ring(void) {
    int x;
    /* ring around centre cover: rows 7..18, cols 14..25 */
    vram_addr(NT_A + (7 * 64 + 14) * 2);
    VDPD16 = T_FRAME + 0; for (x = 0; x < 10; x++) VDPD16 = T_FRAME + 1; VDPD16 = T_FRAME + 2;
    vram_addr(NT_A + (18 * 64 + 14) * 2);
    VDPD16 = T_FRAME + 5; for (x = 0; x < 10; x++) VDPD16 = T_FRAME + 6; VDPD16 = T_FRAME + 7;
    /* side bars are sprites so they stay put while the covers slide (8x8, x = 112 / 200) */
    vram_addr(SPR_TAB);
    for (x = 0; x < 20; x++) {
        int row = x < 10 ? x : x - 10;
        int link = x + 1;
        if (x == 19) link = 0;
        VDPD16 = 128 + (8 + row) * 8;
        VDPD16 = link;
        VDPD16 = x < 10 ? T_FRAME + 3 : T_FRAME + 4;
        VDPD16 = 128 + (x < 10 ? 112 : 200);
    }
}

static void draw_bg(void) {
    int x, y;
    if (!(cfg->flags & F_BG)) { vram_fill_w(NT_B, 0, 2048); return; }
    {
        int nt = cfg->bg_ntiles;
        if (nt > BG_MAXT) nt = BG_MAXT;
        vram_copy(T_BG * 32, (const u32 *)cfg->bg_tiles, nt * 8);
    }
    {
        const u16 *map = (const u16 *)cfg->bg_map;
        int w = cfg->bg_w, h = cfg->bg_h;
        if (cfg->flags & F_BGFULL) {
            for (y = 0; y < 32; y++) {
                vram_addr(NT_B + y * 128);
                for (x = 0; x < 64; x++) {
                    if (x < w && y < h) VDPD16 = map[y * w + x] + T_BG;
                    else VDPD16 = 0;
                }
            }
        } else {
            for (y = 0; y < 32; y++) {
                int my = 0; { int t = y; while (t >= h) t -= h; my = t; }
                vram_addr(NT_B + y * 128);
                for (x = 0; x < 64; x++) {
                    int mx = x; while (mx >= w) mx -= w;
                    VDPD16 = map[my * w + mx] + T_BG;
                }
            }
        }
    }
}

static int lerp_all(int a, int b, int t) {
    int r = 0; int s;
    for (s = 1; s <= 9; s += 4) {
        int ca = (a >> s) & 7, cb = (b >> s) & 7;
        int v = ca + (((cb - ca) * (s16)t) >> 4);
        r |= (u16)v << s;
    }
    return r;
}

static void setup_vdp(void) {
    static const u8 regs[19] = { 0x04, 0x24, NT_A >> 10, 0, NT_B >> 13, 0xB000 >> 9, 0, 0,
                                 0, 0, 0xFF, 0x00, 0x81, HSCRL >> 10, 0, 0x02, 0x01, 0, 0 };
    int i;
    (void)VDPC16;
    for (i = 0; i < 19; i++) vdp_reg(i, regs[i]);
    vdp_reg(15, 2);
    vram_fill_w(0, 0, 0x8000);     /* clear 64 KB VRAM */
    vsram_addr(0); VDPD16 = 0; VDPD16 = 0;
    vram_fill_w(HSCRL, 0, 2);
}

/* ---- launch ---- */
extern u8 stub_start[], stub_end[];
__attribute__((section(".stub"), noinline, noreturn, used))
void launch_stub(void) {
    u32 sp, pc;
    *(volatile u16 *)0xA130F0 = *(volatile u16 *)0xFFFF00;
    *(volatile u8 *)0xA10009 = 0; *(volatile u8 *)0xA1000B = 0; *(volatile u8 *)0xA1000D = 0;
    *(volatile u8 *)0xA10003 = 0; *(volatile u8 *)0xA10005 = 0;
    sp = *(volatile u32 *)0; pc = *(volatile u32 *)4;
    __asm__ volatile("move.l %0,%%sp\n jmp (%1)" :: "d"(sp), "a"(pc));
    for (;;) ;
}

static void launch(int gi) {
    int start = game(gi)->start, i;
    volatile u8 *ram = (volatile u8 *)0xFF0000;
    const u8 *s = stub_start;
    __asm__ volatile(".short 0x46FC,0x2700" ::: "memory");        /* interrupts off */
    z80_req(); mus_silence(); G.sfx_active = 0; G.mus_on = 0; z80_rel();
    vdp_reg(1, 0x04);
    for (i = 1; i < 8; i++) *(volatile u16 *)(0xA130F0 + 2 * i) = 0x8000 | (start + i);
    *(volatile u16 *)0xFFFF00 = 0x8000 | start;
    { int n = (u16)(stub_end - stub_start); for (i = 0; i < n; i++) ram[i] = s[i]; }
    ((void (*)(void))0xFF0000)();
    for (;;) ;
}

/* ================= interrupts / entry ================= */
void vint_c(void) {
    G.vbl_count++;
    audio_tick();
    if (G.is_pal) { if (++G.pal_div >= 5) { G.pal_div = 0; audio_tick(); } }
}
void dummy_c(void) {}

__asm__(
    ".globl vint\nvint:\n .short 0x48E7,0xC0C0\n jsr vint_c\n movem.l (%sp)+,%d0-%d1/%a0-%a1\n rte\n"
    ".globl dummy_rte\ndummy_rte:\n rte\n"
    ".globl dummy_loop\ndummy_loop:\n bra dummy_loop\n");
extern void vint(void), dummy_rte(void), dummy_loop(void), _start(void);

__attribute__((section(".vectors"), used))
void (*const vectors[64])(void) = {
    (void (*)(void))0x01000000, _start, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop,
    dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop,
    dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop,
    dummy_rte, dummy_rte, dummy_rte, dummy_rte, dummy_rte /*HBL=28*/, dummy_rte, vint /*VBL=30*/, dummy_rte,
    dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop,
    dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop,
    dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop,
    dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop, dummy_loop };

__attribute__((section(".header"), used))
const char header[256] = {0};   /* filled in by the generator */

void main(void) {
    int i, pad, prev = 0, rep = 0, conf = 0, conf_wait = 0;
    G.ngames = cfg->ngames; G.sel = 0;
    if (cfg->magic != CFG_MAGIC) G.ngames = 0;
    G.is_pal = 0; G.anim = 0; G.pend = 0;
    if (*(volatile u8 *)0xA10001 & 0x40) G.is_pal = 1;
    /* pad ports */
    *(volatile u8 *)0xA10009 = 0x40; *(volatile u8 *)0xA1000B = 0x40;
    audio_init();
    setup_vdp();
    vram_copy(0, (const u32 *)cfg->ui_tiles, cfg->ui_ntiles * 8);
    {   /* palette line 0: background colours + UI colours */
        const u16 *bp = (const u16 *)cfg->bg_pal;
        cram_addr(0);
        for (i = 0; i < 16; i++) {
            int v = bp[i];
            if (i == 12) v = cfg->ui_col[1];
            else if (i == 13) v = cfg->ui_col[0];
            else if (i == 14) v = cfg->ui_col[2];
            else if (i == 15) v = cfg->ui_col[4];
            VDPD16 = v;
        }
    }
    draw_bg();
    vram_fill_w(NT_A, 0, 2048);
    center_text(1, cfg->title, T_FONT_A);
    center_text(22, cfg->press, T_FONT_C);
    center_text(24, cfg->help1, T_FONT_A);
    center_text(26, cfg->help2, T_FONT_A);
    center_text(27, cfg->footer, T_FONT_A);
    draw_frame_ring();
    vdp_reg(1, 0x24);
    __asm__ volatile(".short 0x46FC,0x2000" ::: "memory");        /* enable interrupts */
    show_game(1);
    music_start();

    for (;;) {
        vsync();
        /* background scroll + pulse colour */
        if ((cfg->flags & F_BG) && !(cfg->flags & F_BGFULL) && (cfg->scroll_x || cfg->scroll_y)) {
            G.bgx += (s16)cfg->scroll_x; G.bgy += (s16)cfg->scroll_y;
            vram_addr(HSCRL + 2); VDPD16 = (u16)(-(s16)(G.bgx >> 4)) & 0x3FF;
            vsram_addr(2); VDPD16 = (G.bgy >> 4) & 0x1FF;
        }
        G.pulse_ph = (G.pulse_ph + 1) & 63;
        if (!(G.pulse_ph & 1)) {
            int t = G.pulse_ph < 32 ? G.pulse_ph : 63 - G.pulse_ph;       /* 0..31 */
            cram_addr(28); VDPD16 = lerp_all(cfg->ui_col[2], cfg->ui_col[3], t >> 1);
        }
        if (G.anim) anim_step();
        else if (G.pend) { int d = G.pend - 1; G.pend = 0; anim_begin(d); }
        pad = pad_read();
        if (conf) {
            if (conf_wait) conf_wait--; else launch(G.sel);
            continue;
        }
        {
            int edge = pad & ~prev, mv = 0;
            if (pad & (P_LEFT | P_RIGHT | P_UP | P_DOWN)) {
                rep++;
                if (edge & (P_LEFT | P_RIGHT | P_UP | P_DOWN)) { mv = pad; rep = 0; }
                else if (rep > 20 && ((rep - 20) % 8) == 0) mv = pad;
            } else rep = 0;
            prev = pad;
            if (G.ngames > 1 && (mv & (P_RIGHT | P_DOWN))) { sfx_play((cfg->flags & F_SFXMOVE) ? cfg->sfx_move : 0); req_move(0); }
            else if (G.ngames > 1 && (mv & (P_LEFT | P_UP))) { sfx_play((cfg->flags & F_SFXMOVE) ? cfg->sfx_move : 0); req_move(1); }
            else if (G.ngames && (edge & (P_START | P_A | P_B | P_C))) {
                sfx_play((cfg->flags & F_SFXCONF) ? cfg->sfx_conf : 0);
                conf = 1; conf_wait = (cfg->flags & F_SFXCONF) ? cfg->conf_delay : 6;
            }
        }
    }
}

__attribute__((section(".text.start"), used, noreturn))
void _start(void) {
    u8 *p;
    __asm__ volatile(".short 0x46FC,0x2700");
    if (*(volatile u8 *)0xA10001 & 0x0F) *(volatile u32 *)0xA14000 = 0x53454741;   /* TMSS "SEGA" */
    /* Z80: load idle program (di; jr $) */
    Z80BUS = 0x100; Z80RST = 0x100; while (Z80BUS & 0x100) ;
    { volatile u8 *z = (volatile u8 *)0xA00000; z[0] = 0xF3; z[1] = 0x18; z[2] = 0xFE; }
    Z80RST = 0; { volatile int d = 100; REPEAT(d) ; } Z80RST = 0x100; Z80BUS = 0;
    for (p = (u8 *)GLOB_ADDR; p < (u8 *)(GLOB_ADDR + sizeof(Glob)); p++) *p = 0;
    main();
    for (;;) ;
}
