#ifndef CFG_H
#define CFG_H
typedef unsigned char u8; typedef signed char s8;
typedef unsigned short u16; typedef signed short s16;
typedef unsigned int u32;

#define CFG_ADDR 0x8000u
#define CFG_MAGIC 0x4D444D53u /* 'MDMS' */

#define F_BG       0x0001  /* has background */
#define F_BGFULL   0x0002  /* background is a full 40x28 screen map (else tiled pattern) */
#define F_MUSIC    0x0004
#define F_SFXMOVE  0x0008
#define F_SFXCONF  0x0010

typedef struct {
    u8 start, nblk; u16 rsv;
    u32 cover_tiles;   /* ROM address of 100 tiles (80x80 px, 4bpp) */
    u32 cover_pal;     /* ROM address of 16 CRAM words */
    char name[36];
} Game;                /* 48 bytes */

typedef struct {
    u32 magic;
    u16 version, ngames, flags, conf_delay;
    u32 ui_tiles; u16 ui_ntiles, rsv1;
    u32 bg_tiles; u16 bg_ntiles, bg_w, bg_h, rsv2; u32 bg_map; u32 bg_pal;
    s8 scroll_x, scroll_y;
    u16 ui_col[5];     /* text, accent, pulse1, pulse2, shadow  (CRAM words) */
    char title[40], press[40], help1[40], help2[40], footer[40];
    u32 music, music_loop, sfx_move, sfx_conf, games;
} Cfg;                 /* 272 bytes */

_Static_assert(sizeof(Game)==48,"Game size");
_Static_assert(sizeof(Cfg)==272,"Cfg size");
#endif
