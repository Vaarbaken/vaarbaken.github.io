"""Stap 5: maakt van het landelijke bestand het compacte bestand voor de app (land.bin) en zoekt per plek de waterstandmeters die er gelden. Gebruik: pak.py WERKMAP UITMAP APPBESTANDEN
Afstanden gaan over het water; sluizen en stuwen zijn de grens. Rivier: twee meters met verhouding, de app rekent met hun actuele stand. Getij: diepte bij het laagste berekende getij.
Indeling (alles big-endian): 'VBD2', i64 gemaakt (ms), u8 aantal bronbestanden, per bronbestand u8 soort bron en i32 datum (jjjjmmdd, 0 = onbekend); u16 aantal meters, per meter u16 lengte + code, f64 lat, f64 lon; u32 n; per punt i32 lon*1e5, i32 lat*1e5, u8 soort, u8 water, u8 bronbestand (0 = geen, anders 1 = het eerste), i16 diepte cm, i16 bodem cm NAP, u8 meter A, u8 meter B, u8 gewicht B (0-200). -32768 = leeg, meter 255 = geen.
water: 0 niets, 1 vast peil, 2 laagwater (getij), 3 rivier, 4 onbekend peil. Soort bron: 1 RWS 1 m, 2 RWS 20 m, 3 RWS vaarwegdiepte, 4 RWS diepgang, 5 Fryslan en meren (app 0.23).
In de werkmap staat bronnen.json: {"gemaakt": ms, "kaarten": {naam: jjjjmmdd}, "vaarwegen": jjjjmmdd}."""
import sys,json,csv,gzip,math,heapq,struct,collections as C,numpy as np
W,O,A=sys.argv[1:4]; L=lambda i:json.load(open(f'{W}/v{i}.json')); P=np.load(f'{W}/punten.npy'); S=json.load(open(f'{W}/vakken.json')); N=len(P)
R=list(csv.DictReader(gzip.open(f'{O}/diepte-landelijk-v1.csv.gz','rt',encoding='utf8'),delimiter=';')); assert len(R)==N
at={f['attributes']['id']:f['attributes'] for f in L(58)}; ro=C.defaultdict(list)
for l in(64,12):
    for f in L(l):
        a=f['attributes']
        if l==12 and not str(a['name']).startswith(('Stuw','Balgstuw')): continue
        if 'Ramspol' in str(a['name']): continue                 # staat gewoon open
        ro[a['routeid']].append(a['routekmbegin'])
adj=C.defaultdict(list); J={}; n=N
def link(u,v,w,k0,k1,r):
    lo,hi=min(k0,k1),max(k0,k1)
    if any(lo-1e-9<=k<=hi+1e-9 for k in ro.get(r,())): return
    adj[u].append((v,w)); adj[v].append((u,w))
idx=C.defaultdict(list)
for i,v in enumerate(P[:,0].astype(int)): idx[v].append(i)
for v,q in idx.items():
    a=at[S[v]['id']]; r=a['routeid']
    for u,w in zip(q,q[1:]): link(u,w,P[u,5],P[u,2],P[w,2],r)
    for j,u,k in((a['startjunctionid'],q[0],a['routekmbegin']),(a['endjunctionid'],q[-1],a['routekmend'])):
        if not j: continue
        if j not in J: J[j]=n; n+=1
        link(u,J[j],P[u,5]/2,P[u,2],k,r)
comp=np.full(n,-1); c=0
for u in range(n):
    if comp[u]>=0: continue
    l=[u]; comp[u]=c
    while l:
        x=l.pop()
        for y,_ in adj[x]:
            if comp[y]<0: comp[y]=c; l.append(y)
    c+=1
lo=np.array([float(r['lon']) for r in R]); la=np.array([float(r['lat']) for r in R])
wat=np.array([r['water'] for r in R]); bed=np.array([float(r['bodem_nap']) if r['bodem_nap'] else np.nan for r in R]); val=np.array([float(r['waarde']) if r['waarde'] else np.nan for r in R]); kind=np.array([int(r['soort']) for r in R])
def snap(p,mask,mx): 
    d=np.hypot((lo-p['lon'])*68500,(la-p['lat'])*111200); d=np.where(mask,d,1e9); j=int(d.argmin()); return (j,d[j]) if d[j]<mx else None
def dij(s,mx):
    D={s:0.}; q=[(0.,s)]
    while q:
        d,u=heapq.heappop(q)
        if d>D[u]: continue
        for v,w in adj[u]:
            e=d+w
            if e<mx and e<D.get(v,1e18): D[v]=e; heapq.heappush(q,(e,v))
    return D
def pairs(M,sn,todo,mx,alone):
    steil=lambda a,b: abs(M[a[1]]['nap']-M[b[1]]['nap'])/max(1,(a[0]+b[0])/1000)>.2 and abs(M[a[1]]['nap']-M[b[1]]['nap'])>.5
    D={m:dij(s,mx) for m,s in sn.items()}; near=C.defaultdict(list); out={}
    for m,d in D.items():
        for u,e in d.items():
            if u<N: near[u].append((e,m))
    for i in todo:
        l=sorted(near.get(int(i),[]))
        if not l: continue
        a=l[0]; b=next((x for x in l[1:] if D[a[1]].get(sn[x[1]],1e18)>=(a[0]+x[0])*.9),None)   # het tweede punt ligt aan de andere kant
        # steile rivier (Grensmaas): daar klopt een rechte lijn tussen twee meters niet
        if b and 'nap' in M[0] and steil(a,b): continue
        if b: out[int(i)]=(a[1],b[1],a[0]/(a[0]+b[0]) if a[0]+b[0] else 0)
        elif a[0]<alone: out[int(i)]=(a[1],a[1],0.)
    return out,D
T=json.load(open(f'{W}/getijpunten.json')); TK=[t for t in T if t['gem']<=.6]   # hoger: daar bepaalt de rivier de stand
M=json.load(open(f'{W}/meters.json'))['meters']
river=np.isin(wat,['wisselend']); tide=wat=='getij'
# rivierpunten: getijwater waar alleen een meter met rivierinvloed dichtbij is, telt als rivier
TS={}
for k,t in enumerate(T):
    s=snap(t,tide,4000)
    if s: TS[k]=s[0]
tp,_=pairs(T,TS,np.where(tide)[0],45000,15000)
flow={i for i,(a,b,w) in tp.items() if T[a]['gem']>.6 or T[b]['gem']>.6}
riv=river.copy(); riv[list(flow)]=True
KAN=('kanaal','zuidwillemsvaart','koppelleiding','lanaken','regelwerk','smeermaas','aflaat','kolk','heel.maas','engelen','waalwijk','terherne','ijsselmeer','harlingen')   # meters op ander water vlak naast de rivier
MS={}
for k,m in enumerate(M):
    if any(x in m['code'] for x in KAN): continue
    s=snap(m,riv,1200)
    if s: MS[k]=s[0]
# boven en beneden een stuw horen in verschillend water te liggen
by={M[k]['code']:k for k in MS}
for c0 in list(by):
    if c0.endswith('.beneden') and c0[:-8]+'.boven' in by:
        a,b=by[c0],by[c0[:-8]+'.boven']
        if comp[MS[a]]==comp[MS[b]]:
            q=[(x,np.hypot((lo-M[x]['lon'])*68500,(la-M[x]['lat'])*111200)) for x in(a,b)]; best=None
            for x,o,(_,d) in((a,b,q[0]),(b,a,q[1])):
                e=np.where(riv&(comp[:N]!=comp[MS[o]]),d,1e9); j=int(e.argmin())
                if e[j]<1500 and(best is None or e[j]<best[0]): best=(e[j],x,j)
            print('zelfde water:',c0,M[a]['nap'],M[b]['nap'],'->',best and (round(best[0]),M[best[1]]['code']))
            if best: MS[best[1]]=best[2]
            elif abs(M[a]['nap']-M[b]['nap'])>.1: MS.pop(a); MS.pop(b)
rp,RD=pairs(M,MS,np.where(riv)[0],60000,3000)
# toets: laat elke meter weg en voorspel hem uit de meters eromheen
err=[]
for k,s in MS.items():
    l=sorted((D[s],m) for m,D in RD.items() if m!=k and s in D and D[s]>50)
    if not l: continue
    a=l[0]; b=next((x for x in l[1:] if RD[a[1]].get(MS[x[1]],1e18)>=(a[0]+x[0])*.9),None)
    if b and abs(M[a[1]]['nap']-M[b[1]]['nap'])/max(1,(a[0]+b[0])/1000)<=.2: w=a[0]/(a[0]+b[0]); v=M[a[1]]['nap']*(1-w)+M[b[1]]['nap']*w; err.append((round(M[k]['nap']-v,2),M[k]['code'],M[a[1]]['code'],M[b[1]]['code'],round((a[0]+b[0])/1000)))
E=np.array([e[0] for e in err]); print('weglaattoets',len(E),'mediaan',np.median(abs(E)).round(2),'90%',np.percentile(abs(E),90).round(2)); [print(*e) for e in sorted(err,key=lambda e:-abs(e[0]))[:26]]
use=sorted({m for a,b,_ in rp.values() for m in(a,b)}); assert len(use)<255; no={m:i for i,m in enumerate(use)}
B0=json.load(open(f'{W}/bronnen.json')); BF=[]; BI={'':0}
for k in sorted({r['bron'] for r in R}-{''}):
    BF.append((1,B0['kaarten'][k[7:]]) if k.startswith('rws-1m:') else (2,B0['kaarten']['nl20']) if k=='rws-20m' else (5,0) if k=='app-0.23' else ({'rws-traject':3,'rws-diepgang':4}[k],B0['vaarwegen'])); BI[k]=len(BF)
cnt=C.Counter(); buf=[]
km=P[:,5]/1000
for i in range(N):
    br=BI[R[i]['bron']]; v=val[i]; b=bed[i]; w=0; a=z=255; g=0; k=kind[i]
    if k in(1,2):
        if np.isfinite(v): w=1
        elif riv[i]:
            w=3
            if i in rp: x,y,f=rp[i]; a,z,g=no[x],no[y],round(200*f)
        elif tide[i]:
            w=4
            if i in tp:
                x,y,f=tp[i]; w=2; v=T[x]['laag']*(1-f)+T[y]['laag']*f-b
        else: w=4
    cnt[('onbekend','gemeten','minimaal','','diepgang')[k],w,a<255]+=km[i]
    q=lambda x,f: -32768 if not np.isfinite(x) else max(-32000,min(32000,f(x*100)))
    buf.append(struct.pack('>iiBBBhhBBB',round(lo[i]*1e5),round(la[i]*1e5),k,w,br,q(v,lambda x:math.floor(x+1e-6)),q(b,lambda x:math.ceil(x-1e-6)),a,z,g))
with open(f'{A}/land.bin','wb') as f:
    f.write(b'VBD2'+struct.pack('>qB',B0['gemaakt'],len(BF))+b''.join(struct.pack('>Bi',*x) for x in BF)+struct.pack('>H',len(use)))
    for m in use: c0=M[m]['code'].encode(); f.write(struct.pack('>H',len(c0))+c0+struct.pack('>dd',M[m]['lat'],M[m]['lon']))
    f.write(struct.pack('>I',N)+b''.join(buf))
open(f'{O}/meters.txt','w',encoding='utf8',newline='\n').write('\n'.join(M[m]['code'] for m in use)+'\n')
print('meters',len(use)); [print(round(v),k) for k,v in cnt.most_common()]
