import math
def dxf(path, ents):
    o = ['0','SECTION','2','ENTITIES']
    for e in ents:
        if e[0] == 'L': o += ['0','LINE','8','0','10',repr(float(e[1])),'20',repr(float(e[2])),'11',repr(float(e[3])),'21',repr(float(e[4]))]
        if e[0] == 'C': o += ['0','CIRCLE','8','0','10',repr(float(e[1])),'20',repr(float(e[2])),'40',repr(float(e[3]))]
        if e[0] == 'A': o += ['0','ARC','8','0','10',repr(float(e[1])),'20',repr(float(e[2])),'40',repr(float(e[3])),'50',repr(float(e[4])),'51',repr(float(e[5]))]
    open(path,'w').write('\n'.join(o+['0','ENDSEC','0','EOF',''])) 
def pts(ents):
    P=[]
    for e in ents:
        if e[0]=='L': P+=[(e[1],e[2]),(e[3],e[4])]
        else:
            a0,a1=(0,360) if e[0]=='C' else (e[4],e[5])
            while a1<=a0: a1+=360
            A=[a0,a1]+[q for q in range(-360,721,90) if a0<q<a1]
            P+=[(e[1]+e[3]*math.cos(math.radians(a)),e[2]+e[3]*math.sin(math.radians(a))) for a in A]
    return P
def box(ents):
    P=pts(ents); return min(p[0] for p in P),min(p[1] for p in P),max(p[0] for p in P),max(p[1] for p in P)
def poly(*p): return [('L',*p[i],*p[(i+1)%len(p)]) for i in range(len(p))]
