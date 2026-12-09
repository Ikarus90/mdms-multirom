import sys, struct
from PIL import Image
import os
NOBG=os.environ.get("NOBG")
LV=[0,36,73,109,146,182,219,255]
def render(pre):
    vram=open(pre+'.vram','rb').read(); cram=open(pre+'.cram','rb').read(); vs=open(pre+'.vsram','rb').read()
    regs=dict(l.split() for l in open(pre+'.regs')); regs={int(k):int(v) for k,v in regs.items()}
    pal=[]
    for i in range(64):
        w=struct.unpack('>H',cram[i*2:i*2+2])[0]
        pal.append((LV[(w>>1)&7],LV[(w>>5)&7],LV[(w>>9)&7]))
    ntA=(regs[2]&0x38)<<10; ntB=(regs[4]&7)<<13; hs=(regs[13]&0x3F)<<10
    W=[32,64,0,128][regs[16]&3]; H=[32,64,0,128][(regs[16]>>4)&3]
    mode=regs[11]&3
    def hsc(y):
        o=hs+(32*(y//8) if mode==2 else (4*y if mode==3 else 0))
        return struct.unpack('>HH',vram[o:o+4])
    vA,vB=struct.unpack('>HH',vs[:4])
    sat=(regs[5]&0x7F)<<9
    disp=bool(regs[1]&0x40)
    def pix(nt,hsx,vsy,x,y):
        px=(x-hsx)%(W*8); py=(y+vsy)%(H*8)
        e=struct.unpack('>H',vram[nt+((py//8)*W+px//8)*2:nt+((py//8)*W+px//8)*2+2])[0]
        tx,ty=px%8,py%8
        if e&0x800: tx=7-tx
        if e&0x1000: ty=7-ty
        b=vram[((e&0x7FF)*32+ty*4+tx//2)&0xFFFF]
        c=(b>>4) if tx%2==0 else b&15
        return (e>>13)&3,c
    im=Image.new('RGB',(320,224)); p=im.load()
    bd=pal[regs[7]&63]
    for y in range(224):
        for x in range(320):
            hA,hB=hsc(y)
            pb,cb=pix(ntB,hB,vB,x,y); pa,ca=pix(ntA,hA,vA,x,y)
            if NOBG: cb=0
            if ca: p[x,y]=pal[pa*16+ca]
            elif cb: p[x,y]=pal[pb*16+cb]
            else: p[x,y]=bd
    # sprites (first hit wins), drawn over everything with low priority
    sp=[]; i=0
    for _ in range(80):
        yy,sl,at,xx=struct.unpack('>HHHH',vram[sat+i*8:sat+i*8+8])
        sp.append((yy&0x3FF,(sl>>8)&15,at,xx&0x1FF)); i=sl&0x7F
        if i==0: break
    for yy,sz,at,xx in reversed(sp):
        w=((sz>>2)&3)+1; h=(sz&3)+1
        for ty in range(h*8):
            for tx in range(w*8):
                px=xx-128+tx; py=yy-128+ty
                if not(0<=px<320 and 0<=py<224): continue
                ftx=(w*8-1-tx) if at&0x800 else tx; fty=(h*8-1-ty) if at&0x1000 else ty
                t=(at&0x7FF)+(ftx//8)*h+fty//8
                b=vram[(t*32+(fty%8)*4+(ftx%8)//2)&0xFFFF]
                c=(b>>4) if (ftx%8)%2==0 else b&15
                if c: p[px,py]=pal[((at>>13)&3)*16+c]
    return im if disp else Image.new('RGB',(320,224))
if __name__=='__main__':
    render(sys.argv[1]).resize((640,448),Image.NEAREST).save(sys.argv[2])
