import sys,struct,collections
import os
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','app'))
from mdms import vgmconv
def decode(s):
    i=0; tick=0; exp=collections.defaultdict(list)
    while i<len(s):
        b=s[i]; i+=1
        if b==0: break
        if b<0x40: tick+=b
        elif b<0x80:
            n=(b&63)+1
            for k in range(n): exp[tick].append(('psg',s[i+k]))
            i+=n
        else:
            n=(b&63)+1; part=(b>>6)&1
            for k in range(n): exp[tick].append(('ym',part,s[i+2*k],s[i+2*k+1]))
            i+=2*n
    return exp
def load(pre):
    got=collections.defaultdict(list)
    for l in open(pre+'.ym'):
        f,p,rg,v=l.split(); got[int(f)].append(('ym',int(p),int(rg,16),int(v,16)))
    for l in open(pre+'.psg'):
        f,v=l.split(); got[int(f)].append(('psg',int(v,16)))
    return got
if __name__=='__main__':
    # usage: cmpmus.py <harness-out-prefix> <ticks> <music.vgm>
    r=vgmconv.convert(open(sys.argv[3],'rb').read())
    exp=decode(r['stream']); got=load(sys.argv[1]); N=int(sys.argv[2])
    best=max(range(15,40),key=lambda off:sum(1 for t in range(N) if sorted(exp.get(t,[]))==sorted(got.get(t+off,[]))))
    ok=sum(1 for t in range(N) if sorted(exp.get(t,[]))==sorted(got.get(best+t,[])))
    print('best offset',best,'ticks matching',ok,'of',N)
    bad=[t for t in range(N) if sorted(exp.get(t,[]))!=sorted(got.get(best+t,[]))][:5]
    for t in bad: print(t,exp.get(t),got.get(best+t))
