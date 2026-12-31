"""Stap 2: punten om de 50 m langs alle Nederlandse binnenvaarwegen (FIS-VNDS laag 58), in RD, met route en kilometer. Gebruik: punten.py WERKMAP"""
import json,math,re,sys,collections as C,numpy as np
W=sys.argv[1]; L=lambda i:json.load(open(f'{W}/v{i}.json'))
SEA=re.compile(r'VSS|Voorzorg|Vrij+e Scheepv|DW ?-?Route|Two way|Junction|^(Aanloop )?(Eurogeul|IJgeul|Maasgeul)$|^Oliegeul$|Windfarm|Aanbevolen route|Noordzee(?!kanaal|haven)|Westpit|Noord Hinder|West Friesland|Ankergebied|Albertkanaal|Bruine Bank',re.I)
fw={f['attributes']['id']:f['attributes'] for f in L(55)}
seen=set(); P=[]; S=[]; ends=C.defaultdict(dict); km=0; weg=C.Counter()
for f in L(58):
    a=f['attributes']; g=f.get('geometry',{}).get('paths')
    if a['id'] in seen or not g: continue
    seen.add(a['id']); x,y=g[0][0]; n=(fw.get(a['fairwayid'],{}).get('name') or '').strip()
    if not(0<x<290000 and 300000<y<640000) or a['foreigncode'] or SEA.search(n): weg[n]+=1; continue
    q=[p for z in g for p in z]; s=[0]
    for z in g:
        for u,v in zip(z,z[1:]): s.append(s[-1]+math.dist(u,v))
        if z is not g[-1]: s.append(s[-1])
    T=s[-1]
    if T<=0: continue
    i=len(S); S.append(dict(id=a['id'],naam=n,route=a['routeid'],vaarweg=a['fairwayid'],km=round(T/1000,4))); km+=T/1000
    m=max(1,round(T/50)); d=(np.arange(m)+.5)/m*T; X=np.interp(d,s,[p[0] for p in q]); Y=np.interp(d,s,[p[1] for p in q]); K=np.interp(d,[0,T],[a['routekmbegin'],a['routekmend']])
    P+=[(i,a['routeid'],k,x,y,T/m) for k,x,y in zip(K,X,Y)]
    ends[a['routeid'],round(a['routekmbegin'],3)]['b']=q[0]; ends[a['routeid'],round(a['routekmend'],3)]['e']=q[-1]
D=[math.dist(v['b'],v['e']) for v in ends.values() if len(v)==2]
print('vakken',len(S),'km',round(km),'punten',len(P),'| aansluiting begin/eind binnen 5 m:',sum(d<5 for d in D),'van',len(D)); print('weggelaten',len(weg),weg.most_common(12))
np.save(f'{W}/punten.npy',np.array(P)); json.dump(S,open(f'{W}/vakken.json','w'))
