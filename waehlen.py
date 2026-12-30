# Fasst gleiche Praxen zusammen und entscheidet, welche in die App kommen
import re,collections,json,math,sys
import praxen as X
from abgleich import *
WORT=re.compile(r'[a-zäöüß]{4,}');EGAL=set('tierarztpraxis tierarzt tierärzte tierärztin tierärztliche tierärztlicher kleintierpraxis kleintier gemeinschaftspraxis praxis tierklinik klinik fachtierarzt fachtierärztin dipl med prakt praktischer praktische kleintiere pferde großtiere grosstiere groß gross mobile mobiler überörtliche tiere vet gmbh mvz tiermedizin tiermedizinisches zentrum doktor'.split())
def namen(n):return{w for w in WORT.findall(n.lower()) if w not in EGAL}
def gleich(x,y):
    d=X.km(x['a'],x['l'],y['a'],y['l'])
    if x['t'] and x['t']==y['t']:return d<6
    if x['w'] and x['w']==y['w'] and d<.4:return True
    if d>.35:return False
    g=namen(x['n']+' '+x['b'])&namen(y['n']+' '+y['b'])
    return bool(g) and(d<.25 or len(g)>1) or(d<.04 and JA.search(x['n']) and JA.search(y['n']) and not(x['t'] and y['t']))
def gruppen(A):
    P=list(range(len(A)))
    def f(i):
        while P[i]!=i:P[i]=P[P[i]];i=P[i]
        return i
    R=collections.defaultdict(list);N=collections.defaultdict(list)
    for i,x in enumerate(A):
        N[(int(x['a']/.01),int(x['l']/.015))].append(i)
        if x['t']:R[x['t']].append(i)
    for l in R.values():
        for i in l[1:]:
            if gleich(A[l[0]],A[i]):P[f(i)]=f(l[0])
    for (u,v),l in list(N.items()):
        K=[j for a in(-1,0,1) for b in(-1,0,1) for j in N.get((u+a,v+b),[])]
        for i in l:
            for j in K:
                if j>i and f(i)!=f(j) and gleich(A[i],A[j]):P[f(j)]=f(i)
    G=collections.defaultdict(list)
    for i in range(len(A)):G[f(i)].append(A[i])
    return list(G.values())
def fasse(g):
    Q=set().union(*[x['q'] for x in g]);txt=' '.join(x['n']+' '+x['b']+' '+x['w'] for x in g)
    r=dict(q=Q,g=g,osm=[x for x in g if 'O' in x['q']],zu=[x for x in g if x['st'].startswith('perm')],offen=[x for x in g if x['st']=='o'],c=max(x['c'] for x in g),ts=max(x['ts'] for x in g),
        ja=sum(bool(JA.search(x['n']+' '+x['w'])) for x in g),nein=sum(bool(NEIN.search(x['n']+' '+x['w'])) for x in g))
    r['t']=collections.Counter(x['t'] for x in g if x['t']).most_common(1)[0][0] if any(x['t'] for x in g) else ''
    r['w']=next((x['w'] for x in sorted(g,key=lambda x:('O' not in x['q'],-x['c'])) if x['w']),'')
    return r
if __name__=='__main__':
    A=lade();G=[fasse(g) for g in gruppen(A)];print(len(A),'->',len(G),'Gruppen')
    C=collections.Counter();
    for r in G:
        C['zu' if r['zu'] else 'nein' if r['nein']>r['ja'] or(r['nein'] and not r['osm'] and not re.search(r'tier(ä|a)rzt|tierklinik|kleintierpraxis',r['g'][0]['n'],re.I)) else 'ja' if r['ja'] or r['osm'] else 'unklar']+=1
    print(C)
    K=[r for r in G if not r['zu'] and r['nein']<=r['ja'] and(r['ja'] or r['osm'])]
    D=collections.Counter()
    for r in K:
        s=r['q']-{'F'};D[(min(len(s),3),'F' in r['q'],'offen' if r['offen'] else '-','Nr' if r['t'] else 'ohne')]+=1
    for k,v in sorted(D.items(),key=lambda x:-x[1]):print(k,v)
