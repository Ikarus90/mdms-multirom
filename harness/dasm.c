#include <stdio.h>
#include <stdlib.h>
#include "musashi/m68k.h"
static unsigned char *d; static size_t n;
unsigned m68k_read_disassembler_16(unsigned a){return a+1<n?(d[a]<<8)|d[a+1]:0;}
unsigned m68k_read_disassembler_32(unsigned a){return (m68k_read_disassembler_16(a)<<16)|m68k_read_disassembler_16(a+2);}
unsigned m68k_read_disassembler_8(unsigned a){return a<n?d[a]:0;}
int main(int c,char**v){FILE*f=fopen(v[1],"rb");fseek(f,0,SEEK_END);n=ftell(f);fseek(f,0,SEEK_SET);d=malloc(n);fread(d,1,n,f);
unsigned a=strtoul(v[2],0,16),e=strtoul(v[3],0,16);char b[128];while(a<e){int l=m68k_disassemble(b,a,M68K_CPU_TYPE_68000);printf("%06x: %s\n",a,b);a+=l;}}
