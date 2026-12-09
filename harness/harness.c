/* Minimal Mega Drive model for testing the MDMS menu with Musashi. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include "musashi/m68k.h"

static uint8_t *rom; static size_t romsz;
static uint8_t ram[65536];
static uint8_t z80ram[65536];
static uint8_t vram[65536], vsram[128]; static uint8_t cram[128];
static int vdpreg[32];
static int bank[8] = {0,1,2,3,4,5,6,7};
static int busreq, z80rst;
static int frame, in_vblank;
static unsigned pad_state, th = 0x40;
static FILE *ymlog, *psglog, *evlog;

/* VDP */
static int pending, vcode, vaddr; static unsigned first;
static int dmafill; static int dmafill_pending;
extern unsigned m68k_read_memory_16(unsigned);
static void dma_cmd(void) {
    int len = vdpreg[19] | (vdpreg[20] << 8); if (!len) len = 0x10000;
    unsigned src = ((vdpreg[23] & 0x7F) << 17) | (vdpreg[22] << 9) | (vdpreg[21] << 1);
    int inc = vdpreg[15] ? vdpreg[15] : 2, mode = vdpreg[23] >> 6;
    if (mode < 2) {
        while (len--) {
            unsigned w = m68k_read_memory_16(src & 0xFFFFFF); src += 2;
            switch (vcode & 0xF) {
            case 1: vram[vaddr & 0xFFFF] = w >> 8; vram[(vaddr ^ 1) & 0xFFFF] = w & 0xFF; break;
            case 3: cram[vaddr & 0x7F] = w >> 8; cram[(vaddr ^ 1) & 0x7F] = w & 0xFF; break;
            case 5: vsram[vaddr & 0x7F] = w >> 8; vsram[(vaddr ^ 1) & 0x7F] = w & 0xFF; break;
            }
            vaddr = (vaddr + inc) & 0xFFFF;
        }
    } else if (mode == 2) dmafill_pending = 1;
}
static int vdp_ctrl_w(unsigned w) {
    if (!pending && (w & 0xC000) == 0x8000) { vdpreg[(w >> 8) & 31] = w & 0xFF; return 0; }
    if (!pending) { first = w; pending = 1; vaddr = w & 0x3FFF; vcode = (w >> 14) & 3; }
    else { pending = 0; vcode |= (w >> 2) & 0x3C; vaddr |= (w & 3) << 14; if (vcode & 0x20) dma_cmd(); }
    return 0;
}
static void vdp_data_w(unsigned w) {
    int inc = vdpreg[15] ? vdpreg[15] : 2;
    pending = 0;
    if (dmafill_pending) {
        int len = vdpreg[19] | (vdpreg[20] << 8); if (!len) len = 0x10000; dmafill_pending = 0;
        vram[vaddr & 0xFFFF] = w >> 8; vram[(vaddr ^ 1) & 0xFFFF] = w & 0xFF; vaddr += inc;
        while (len--) { vram[vaddr & 0xFFFF] = w >> 8; vaddr = (vaddr + inc) & 0xFFFF; }
        return;
    }
    switch (vcode & 0xF) {
    case 1: vram[vaddr & 0xFFFF] = w >> 8; vram[(vaddr ^ 1) & 0xFFFF] = w & 0xFF; break;
    case 3: cram[vaddr & 0x7F] = w >> 8; cram[(vaddr ^ 1) & 0x7F] = w & 0xFF; break;
    case 5: vsram[vaddr & 0x7F] = w >> 8; vsram[(vaddr ^ 1) & 0x7F] = w & 0xFF; break;
    }
    vaddr = (vaddr + inc) & 0xFFFF;
}

static uint8_t romrd(unsigned a) {
    unsigned b = bank[(a >> 19) & 7];
    size_t o = ((size_t)b << 19) | (a & 0x7FFFF);
    return o < romsz ? rom[o] : 0xFF;
}
static unsigned pad_read(void) {
    unsigned b = pad_state; /* U D L R B C A S bits 0..7 */
    if (th) return 0x40 | (~b & 0x3F);
    return ((~(b >> 2)) & 0x30) & 0x30 | (~b & 3) * 0 | 0;
}
unsigned m68k_read_memory_8(unsigned a) {
    a &= 0xFFFFFF;
    if (a < 0x400000) return romrd(a);
    if (a >= 0xA00000 && a < 0xA10000) {
        if (a >= 0xA04000 && a < 0xA04004) return 0; /* YM status: never busy */
        return z80ram[a & 0xFFFF];
    }
    if (a == 0xA10001) return getenv("TMSS") ? 0xA1 : 0xA0;
    if (a == 0xA10003) { if (th) return 0x40 | (~pad_state & 0x3F); else return ((~((pad_state >> 2) & 0x30)) & 0x30) | 0; }
    if (a >= 0xA10000 && a < 0xA10020) return 0;
    if (a == 0xA11100) return busreq ? 0 : 1;
    if (a == 0xA11101) return 0;
    if (a >= 0xC00004 && a < 0xC00008) { unsigned s = 0x3600 | (in_vblank ? 8 : 0); return (a & 1) ? (s & 0xFF) : (s >> 8); }
    if (a >= 0xC00008 && a < 0xC00010) return 0;
    if (a >= 0xE00000) return ram[a & 0xFFFF];
    return 0xFF;
}
unsigned m68k_read_memory_16(unsigned a) { return (m68k_read_memory_8(a) << 8) | m68k_read_memory_8(a + 1); }
unsigned m68k_read_memory_32(unsigned a) { return (m68k_read_memory_16(a) << 16) | m68k_read_memory_16(a + 2); }
void m68k_write_memory_8(unsigned a, unsigned v) {
    a &= 0xFFFFFF; v &= 0xFF;
    if (a >= 0xE00000) { ram[a & 0xFFFF] = v; return; }
    if (a >= 0xA00000 && a < 0xA10000) {
        if (a >= 0xA04000 && a < 0xA04004) {
            static int ymaddr[2]; int part = (a & 2) >> 1;
            if (!(a & 1)) ymaddr[part] = v; else fprintf(ymlog, "%d %d %02x %02x\n", frame, part, ymaddr[part], v);
            return;
        }
        if (!busreq) fprintf(evlog, "frame %d: z80 ram write w/o bus %x\n", frame, a);
        z80ram[a & 0xFFFF] = v; return;
    }
    if (a == 0xA10003) { th = v & 0x40; return; }
    if (a >= 0xA10000 && a < 0xA10020) { fprintf(evlog, "frame %d: io write %x=%02x\n", frame, a, v); return; }
    if (a == 0xA11100) { busreq = v & 1; return; }
    if (a == 0xA11200) { z80rst = v & 1; return; }
    if (a >= 0xA130F0 && a < 0xA13100) {
        int i = (a - 0xA130F0);
        fprintf(evlog, "frame %d: mapper write %x = %02x\n", frame, a, v);
        if (i & 1) bank[i >> 1] = v & 0x3F;
        return;
    }
    if (a == 0xC00011) { fprintf(psglog, "%d %02x\n", frame, v); return; }
    if (a >= 0xC00000 && a < 0xC00004) { fprintf(evlog, "frame %d: vdp byte data write\n", frame); return; }
    if (a == 0xA14000 || a == 0xA14001 || a == 0xA14002 || a == 0xA14003) return;
    fprintf(evlog, "frame %d: stray write8 %x=%02x pc=%x\n", frame, a, v, m68k_get_reg(NULL, M68K_REG_PPC));
}
static int tmss_ok;
void m68k_write_memory_16(unsigned a, unsigned v) {
    a &= 0xFFFFFF;
    if (getenv("TMSS") && !tmss_ok && a >= 0xC00000 && a < 0xC00008) { fprintf(stderr, "VDP ACCESS BEFORE TMSS UNLOCK pc=%x\n", m68k_get_reg(NULL, M68K_REG_PPC)); tmss_ok = 1; }
    if (a >= 0xC00000 && a < 0xC00004) { vdp_data_w(v); return; }
    if (a >= 0xC00004 && a < 0xC00008) { vdp_ctrl_w(v); return; }
    if (a >= 0xA130F0 && a < 0xA13100) { /* word write: low byte goes to odd address */
        m68k_write_memory_8(a, v >> 8); m68k_write_memory_8(a + 1, v & 0xFF); return; }
    m68k_write_memory_8(a, v >> 8); m68k_write_memory_8(a + 1, v & 0xFF);
}
void m68k_write_memory_32(unsigned a, unsigned v) {
    a &= 0xFFFFFF;
    if (a == 0xA14000 && v == 0x53454741) { tmss_ok = 1; fprintf(stderr, "TMSS unlocked\n"); }
    if (a >= 0xC00000 && a < 0xC00004) { vdp_data_w(v >> 16); vdp_data_w(v & 0xFFFF); return; }
    if (a >= 0xC00004 && a < 0xC00008) { vdp_ctrl_w(v >> 16); vdp_ctrl_w(v & 0xFFFF); return; }
    m68k_write_memory_16(a, v >> 16); m68k_write_memory_16(a + 2, v & 0xFFFF);
}
unsigned m68k_read_immediate_16(unsigned a) { return m68k_read_memory_16(a); }
unsigned m68k_read_immediate_32(unsigned a) { return m68k_read_memory_32(a); }
unsigned m68k_read_disassembler_16(unsigned a) { return m68k_read_memory_16(a); }
unsigned m68k_read_disassembler_32(unsigned a) { return m68k_read_memory_32(a); }
unsigned m68k_read_disassembler_8(unsigned a) { return m68k_read_memory_8(a); }

static int irq_cb(int level) { return M68K_INT_ACK_AUTOVECTOR; }

typedef struct { int f; unsigned b; int dur; } Press;
static Press presses[256]; static int npress;
static unsigned btn(char c) { switch (c) { case 'U': return 1; case 'D': return 2; case 'L': return 4; case 'R': return 8; case 'B': return 16; case 'C': return 32; case 'A': return 64; case 'S': return 128; } return 0; }

int main(int argc, char **argv) {
    const char *romf = NULL, *pre = "out"; int frames = 60, i;
    for (i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--rom")) romf = argv[++i];
        else if (!strcmp(argv[i], "--frames")) frames = atoi(argv[++i]);
        else if (!strcmp(argv[i], "--out")) pre = argv[++i];
        else if (!strcmp(argv[i], "--press")) { /* F:BTNS:DUR */
            int f, d; char bs[16]; if (sscanf(argv[++i], "%d:%15[A-Z]:%d", &f, bs, &d) == 3) { unsigned m = 0; for (char *p = bs; *p; p++) m |= btn(*p); presses[npress++] = (Press){f, m, d}; }
        }
    }
    if (!romf) { fprintf(stderr, "need --rom\n"); return 1; }
    FILE *f = fopen(romf, "rb"); if (!f) { perror("rom"); return 1; }
    fseek(f, 0, SEEK_END); romsz = ftell(f); fseek(f, 0, SEEK_SET); rom = malloc(romsz); fread(rom, 1, romsz, f); fclose(f);
    char fn[512];
    sprintf(fn, "%s.ym", pre); ymlog = fopen(fn, "w");
    sprintf(fn, "%s.psg", pre); psglog = fopen(fn, "w");
    sprintf(fn, "%s.ev", pre); evlog = fopen(fn, "w");
    m68k_init(); m68k_set_cpu_type(M68K_CPU_TYPE_68000); m68k_set_int_ack_callback(irq_cb); m68k_pulse_reset();
    unsigned lastpc = 0;
    for (frame = 0; frame < frames; frame++) {
        pad_state = 0;
        for (i = 0; i < npress; i++) if (frame >= presses[i].f && frame < presses[i].f + presses[i].dur) pad_state |= presses[i].b;
        in_vblank = 0;
        if (getenv("PROF") && frame >= atoi(getenv("PROF")) && frame < atoi(getenv("PROF")) + 8) { int k; for (k = 0; k < 218; k++) { m68k_execute(500); fprintf(stderr, "P %d %x\n", frame, m68k_get_reg(NULL, M68K_REG_PPC)); } }
        else m68k_execute(109000);
        in_vblank = 1;
        if (vdpreg[1] & 0x20) m68k_set_irq(6);
        m68k_execute(18000);
        m68k_set_irq(0);
    }
    unsigned pc = m68k_get_reg(NULL, M68K_REG_PC), sp = m68k_get_reg(NULL, M68K_REG_SP);
    sprintf(fn, "%s.vram", pre); f = fopen(fn, "wb"); fwrite(vram, 1, 65536, f); fclose(f);
    sprintf(fn, "%s.ram", pre); f = fopen(fn, "wb"); fwrite(ram, 1, 65536, f); fclose(f);
    sprintf(fn, "%s.cram", pre); f = fopen(fn, "wb"); fwrite(cram, 1, 128, f); fclose(f);
    sprintf(fn, "%s.vsram", pre); f = fopen(fn, "wb"); fwrite(vsram, 1, 128, f); fclose(f);
    sprintf(fn, "%s.regs", pre); f = fopen(fn, "w"); for (i = 0; i < 24; i++) fprintf(f, "%d %d\n", i, vdpreg[i]); fclose(f);
    sprintf(fn, "%s.final", pre); f = fopen(fn, "w");
    fprintf(f, "pc %06x sp %08x sr %04x\nbanks", pc, sp, m68k_get_reg(NULL, M68K_REG_SR));
    for (i = 0; i < 8; i++) fprintf(f, " %d", bank[i]); fprintf(f, "\n");
    for (i = 0; i < 8; i++) fprintf(f, "D%d=%08x ", i, m68k_get_reg(NULL, M68K_REG_D0 + i)); fprintf(f, "\n");
    for (i = 0; i < 8; i++) fprintf(f, "A%d=%08x ", i, m68k_get_reg(NULL, M68K_REG_A0 + i)); fprintf(f, "\n"); fclose(f);
    fclose(ymlog); fclose(psglog); fclose(evlog);
    printf("done pc=%06x sp=%08x\n", pc, sp);
    (void)lastpc;
    return 0;
}
