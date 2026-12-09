# Test harness: a minimal Mega Drive model (68000 via Musashi, VDP, YM/PSG logging, SSF mapper, DMA, TMSS)
# Needs Musashi in ./musashi :   git clone https://github.com/kstenerud/Musashi harness/musashi
MUS = musashi
SRC = $(MUS)/m68kcpu.c $(MUS)/m68kdasm.c $(MUS)/m68kops.c $(MUS)/softfloat/softfloat.c

all: harness dasm

$(MUS)/m68kops.c: $(MUS)/m68kmake.c
	cd $(MUS) && gcc -o m68kmake m68kmake.c && ./m68kmake

harness: harness.c $(MUS)/m68kops.c
	gcc -O2 -w -I. -o $@ harness.c $(SRC) -lm

dasm: dasm.c $(MUS)/m68kops.c
	gcc -O2 -w -I. -o $@ dasm.c $(MUS)/m68kdasm.c

clean:
	rm -f harness dasm *.ev *.vram *.cram *.vsram *.ram *.psg *.ym *.regs *.final
