"""Stap 4: kies per punt de beste officiele bron en schrijf het landelijke dieptebestand (eigen indeling, versie 1). Gebruik: samen.py WERKMAP UITMAP DIEPTE.BIN
Soort 1 = gemeten bodem, 2 = minimale diepte van RWS per traject, 4 = toegestane diepgang (geen diepte!), 0 = onbekend. (3 = legger waterschap: nog niet gebruikt.)
diepte = m water bij het laagste gewone peil; leeg waar het water op en neer gaat (getij of rivier): dan telt de bodem met de waterstand van dat moment."""
import json,sys,glob,os,gzip,csv,math,struct,collections as C,numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import netwerk
W,O,DB=sys.argv[1:4]; L=lambda i:json.load(open(f'{W}/v{i}.json')); P=np.load(f'{W}/punten.npy'); S=json.load(open(f'{W}/vakken.json')); N=len(P); os.makedirs(O,exist_ok=True)
R=C.defaultdict(list)
for i,(r,k) in enumerate(P[:,1:3]): R[int(r)].append((k,i))
R={r:(np.array([k for k,_ in v]),np.array([i for _,i in v])) for r,v in R.items()}
def on(a):   # punten binnen het traject
    q=R.get(a['routeid']); 
    if q is None: return []
    b,e=sorted((a['routekmbegin'],a['routekmend'])); return q[1][(q[0]>=b-1e-6)&(q[0]<=e+1e-6)]
bad=[]   # controlelijst
def note(i,why,x=''): bad.append((why,S[int(P[i,0])]['naam'],round(P[i,3]),round(P[i,4]),x))
# peil (m NAP): alleen als het eenduidig is
pl=[set() for _ in range(N)]
for f in L(50):
    a=f['attributes']; v=a['value']; n=a['name']
    ix=on(a)
    if v is None or abs(v)>60 or ('NO-polder' in n and v>0) or ('Flevoland' in n and v>0):
        if len(ix): note(ix[0],'peil onmogelijk',f'{n}: {v}')
        continue
    if n.startswith(('IJsselmeerpeil','Markermeerpeil','Drontermeer')) or 'Wolderwijd' in n: v=min(v,-.40)   # winterpeil, zoals in de app
    for i in ix: pl[i].add(round(v,2))
neg=np.zeros(N)
for f in L(62):
    d=f['attributes']['maximumnegativedeviation']
    if d and 0<d<1.5: ix=on(f['attributes']); neg[ix]=np.maximum(neg[ix],d) if len(ix) else 0
peil=np.array([min(s) if s and max(s)-min(s)<=.3 else np.nan for s in pl]); amb=np.array([len(s)>0 and max(s)-min(s)>.3 for s in pl])
seen=set()
for i in np.where(amb)[0]:
    if P[i,1] not in seen: seen.add(P[i,1]); note(i,'peil niet eenduidig',sorted(pl[i]))
tij=np.zeros(N,bool)
for f in L(198): 
    ix=on(f['attributes'])
    if len(ix): tij[ix]=True
# soort 1
bed=np.full(N,np.nan); med=bed.copy(); src=np.zeros(N,int); names=['']
fl=sorted(glob.glob(f'{W}/uit_*.npy'),key=lambda f:'nl20' in f)
for f in fl:
    A=np.load(f); n=os.path.basename(f)[4:-4]; names.append(n)
    if not len(A): continue
    i=A[:,0].astype(int); b=A[:,2]
    if n=='nl20': m=np.isnan(bed[i])
    else: m=np.isnan(bed[i])|(b>bed[i])      # bij overlap telt de ondiepste
    i=i[m]; bed[i]=b[m]; med[i]=A[m,1]; src[i]=len(names)-1
# pandpeil: brughoogte boven NAP min doorvaarthoogte boven kanaalpeil, per stuk tussen twee sluizen. FIS geeft vaak een peil voor meerdere panden tegelijk.
DGd=np.full(N,np.nan)
for f in L(37):
    v=f['attributes']['generaldepth']
    if v and .3<v<25: ix=on(f['attributes']); DGd[ix]=np.fmin(DGd[ix],v) if len(ix) else 0
brug={f['attributes']['id']:f['attributes']['referencelevel'] for f in L(3)}; kand=C.defaultdict(list); grens=C.defaultdict(set)
for f in L(15):
    a=f['attributes']; h,c=a['heightclosed'],a['clearanceheightclosed']
    if h is not None and c and c>0 and abs(h-c)>.005 and brug.get(a['parentid']) in('KP','SP','BP'): kand[a['routeid']].append((a['routekmbegin'],h-c))
for l in(64,19):
    for f in L(l): grens[f['attributes']['routeid']].add(f['attributes']['routekmbegin'])
for f in L(50): grens[f['attributes']['routeid']]|={f['attributes']['routekmbegin'],f['attributes']['routekmend']}
pand=np.zeros(N,bool)
for ro,v in kand.items():
    if ro not in R: continue
    k,ii=R[ro]; g=[-1e9,*sorted(grens[ro]),1e9]
    for b,e in zip(g,g[1:]):
        c=np.array([x for q,x in v if b<=q<e]); ix=ii[(k>=b)&(k<e)]
        if not len(c) or not len(ix): continue
        ix=ix[~tij[ix]]
        if not len(ix): continue
        m=np.nanmedian(bed[ix]) if np.isfinite(bed[ix]).sum()>=3 else np.nan; dgm=np.nanmedian(DGd[ix]) if np.isfinite(DGd[ix]).any() else np.nan
        groep=[]
        for x in sorted(set(c.round(2))): n=(np.abs(c-x)<=.1).sum(); groep.append((n,-x))
        def past(x): return np.isfinite(m) and np.isfinite(dgm) and .7*dgm<=x-m<=dgm+3
        n,x=max(groep); x=-x; fis=np.nanmedian(peil[ix]) if np.isfinite(peil[ix]).any() else np.nan
        ok=n>=2 and n>len(c)/2 and not(np.isfinite(m) and np.isfinite(dgm) and not .5*dgm<=x-m<=dgm+6)
        if not ok:
            q=[-y for _,y in groep if past(-y)]
            if q and max(q)-min(q)<=.3: x=min(q); ok=True
        if not ok: continue
        if np.isfinite(fis) and abs(fis-x)<=.35: x=min(x,fis)
        elif np.isfinite(fis): note(ix[0],'peil verbeterd met brughoogtes',f'was {fis:.2f}, nu {x:.2f} ({len(ix)*50/1000:.1f} km)')
        peil[ix]=x; amb[ix]=False; pand[ix]=True
# een FIS-peil dat over een sluis heen loopt, geldt niet zonder bevestiging door bruggen
sluis=C.defaultdict(list)
for l in(64,19):
    for f in L(l): sluis[f['attributes']['routeid']].append(f['attributes']['routekmbegin'])
for f in L(50):
    if f['attributes']['name'].startswith(('IJsselmeerpeil','Markermeerpeil','Drontermeer','Wolderwijd','Frieslandszomerboezempeil')): continue   # daar rekenen we al met het laagste peil; boven een sluis staat het water hoger
    a=f['attributes']; b,e=sorted((a['routekmbegin'],a['routekmend'])); q=[k for k in sluis[a['routeid']] if b+.3<k<e-.3]
    if not q: continue
    ix=on(a)
    if not len(ix): continue
    ix=ix[~pand[ix]&~tij[ix]&np.isfinite(peil[ix])]
    if len(ix): peil[ix]=np.nan; amb[ix]=True; note(ix[0],'peil loopt over een sluis heen',f"{a['name']}: {a['value']} ({len(ix)*50/1000:.1f} km)")
# ligt de sluis vlak bij het begin of eind van zo'n traject, dan hoort alleen het korte stuk erachter niet bij dit peil
for f in L(50):
    a=f['attributes']; b,e=sorted((a['routekmbegin'],a['routekmend']))
    if a['name'].startswith(('IJsselmeerpeil','Markermeerpeil','Drontermeer','Wolderwijd','Frieslandszomerboezempeil')): continue
    for k in sluis[a['routeid']]:
        if b<k<=b+.3: u,v=b,k
        elif e-.3<=k<e: u,v=k,e
        else: continue
        ix=np.array(on(a),int); ix=ix[(P[ix,2]>=u)&(P[ix,2]<=v)&~pand[ix]&~tij[ix]&np.isfinite(peil[ix])] if len(ix) else ix
        if len(ix): peil[ix]=np.nan; amb[ix]=True; note(ix[0],'kort stuk achter een sluis',f"{a['name']}: {a['value']} ({len(ix)*50/1000:.2f} km)")
# gestuwde rivier: het water staat vaak lager dan het stuwpeil, dus geen vaste diepte
stuw=np.zeros(N,bool)
for f in L(62):
    if f['attributes']['averagelevel']=='SP': ix=on(f['attributes']); stuw[ix]=True if len(ix) else False
for f in L(50):
    if f['attributes']['name'].startswith('Stuwpeil'): ix=on(f['attributes']); stuw[ix]=True if len(ix) else False
for f in L(54):
    if f['attributes']['referencelevel']=='SP': ix=on(f['attributes']); stuw[ix]=True if len(ix) else False
low=peil-neg; low[tij|stuw]=np.nan
# toets aan de meters: staat het water nu meer dan 15 cm onder het peil, dan geldt het hele stuk met dat peil niet als vast
M=json.load(open(f'{W}/meters.json'))['meters']; _=0
mx=np.array([[ (m['lon']-5.38720621), (m['lat']-52.1551744)] for m in M]); oor=C.defaultdict(list)
Xk=(P[:,3]-155000)*1e-5; Yk=(P[:,4]-463000)*1e-5
la0=(3235.65389*Yk-32.58297*Xk**2-.2475*Yk**2-.84978*Xk**2*Yk)/3600; lo0=(5260.52916*Xk+105.94684*Xk*Yk+2.45656*Xk*Yk**2-.81885*Xk**3)/3600
for m,(u,v) in zip(M,mx):
    q=np.hypot((lo0-u)*68.5,(la0-v)*111.2); n=np.where((q<.6)&np.isfinite(low))[0]
    if not len(n) or q.min()>.25: continue
    b=n[np.abs(peil[n]-m['nap']).argmin()]; oor[int(P[b,1]),round(peil[b],2)].append((m['nap']-peil[b],m['code'],b))
let=np.zeros(N,bool)
for (ro,pe),v in oor.items():
    if any(abs(d)<=.15 for d,*_ in v): continue   # een andere meter op hetzelfde stuk bevestigt het peil
    d,c,b=min(v)
    if d<-.15: ix=np.where((P[:,1]==ro)&(np.abs(peil-pe)<.006))[0]; let[ix]=True; note(b,'meter lager dan peil',f'{c}: {d+pe:.2f}, peil {pe} ({len(ix)*50/1000:.1f} km)')
# Dezelfde toets per stuk water: sluizen en stuwen zijn de grens, de afstand gaat over het water, en een meter telt naar twee kanten.
# FIS geeft soms een peil voor beide kanten van een sluis en de bruggen herhalen dat getal (Maximakanaal: 2,00 waar 4,70 staat). Bruggen bewijzen dus niets; een meter wel.
VER=25000; LAAG,HOOG=-.15,.35   # hoger mag iets meer: we rekenen met het laagste gewone peil
adj,water,_=netwerk.bouw(P,S,L); bij=C.defaultdict(list)
for m,(u,v) in zip(M,mx):
    q=np.hypot((lo0-u)*68500,(la0-v)*111200); j=int(q.argmin())
    if q[j]>150: continue
    for x,(d,_) in netwerk.dichtstbij(adj,{j:0},VER).items():
        if x<N and np.isfinite(low[x]): bij[x].append((d,m['nap'],m['code']))
deel=np.full(N,-1); delen=[]; buur=C.defaultdict(set)   # aaneengesloten stukken met hetzelfde peil
for i in np.where(np.isfinite(low))[0]:
    if deel[i]>=0: continue
    n=len(delen); deel[i]=n; l=[i]; g=[]; vis={i}
    while l:
        x=l.pop()
        if x<N: g.append(x)
        for y,_ in adj[x]:
            if y in vis: continue
            if y<N and(not np.isfinite(low[y]) or abs(peil[y]-peil[i])>.011):
                if np.isfinite(low[y]): buur[n].add(int(y))
                continue
            vis.add(y); l.append(y)
            if y<N: deel[y]=n
    delen.append(np.array(g))
def meters(g):   # dichtstbijzijnde afstand per meter
    o={}
    for x in g:
        for d,h,c in bij.get(x,()):
            if c not in o or d<o[c][0]: o[c]=(d,h,c)
    return sorted(o.values())
mt=[meters(g) for g in delen]; pe0=[float(peil[g[0]]) for g in delen]
def oordeel(v,p):   # 1 bevestigd, -1 tegengesproken, 0 geen meter
    if not v: return 0
    if any(abs(h-p)<=.15 for _,h,_ in v): return 1
    return 1 if LAAG<=v[0][1]-p<=HOOG else -1
oord=[oordeel(v,p) for v,p in zip(mt,pe0)]; nieuw={}
for n,g in enumerate(delen):
    if oord[n]>=0: continue
    b=[p for p in {round(float(peil[y]),2) for y in buur[n] if oord[deel[y]]==1 and not let[y]} if oordeel(mt[n],p)==1 and LAAG<=mt[n][0][1]-p<=HOOG]   # hetzelfde water zonder sluis ertussen: daar geldt het bevestigde peil van het buurstuk
    d,h,c=mt[n][0]; t=f'{c} op {d/1000:.1f} km: {h:.2f}, peil {pe0[n]:.2f} ({P[g,5].sum()/1000:.1f} km, gemeten bodem {np.isfinite(bed[g]).sum()*50/1000:.1f} km)'
    if b and not(d<=3000 or abs(min(b)-pe0[n])<=.5): b=[]   # groot verschil en de meter ver weg: er kan een sluis in de gegevens ontbreken
    if b: nieuw[n]=min(b); note(g[0],'peil van aangrenzend water genomen',f'{t}, nu {min(b):.2f}')
    else: let[g]=True; note(g[0],'meter spreekt peil tegen',t)
for n,p in nieuw.items(): g=delen[n]; low[g]+=p-peil[g]; peil[g]=p; let[g]=False
# een opgegeven peil dat voor beide kanten van een sluis geldt, zonder meter: niet te vertrouwen
span=C.defaultdict(list)
for f in L(50):
    a=f['attributes']
    if a['name'].startswith(('Kanaalpeil','Stuwpeil','Streefpeil')): span[a['routeid']].append(sorted((a['routekmbegin'],a['routekmend'])))   # een boezempeil (Lauwerpeil, Westerkwartierpeil...) geldt echt voor een heel gebied
for ro,ks in sluis.items():
    if ro not in R: continue
    k,ii=R[ro]
    for x in ks:
        if not any(b+.02<x<e-.02 for b,e in span[ro]): continue
        a=[i for i in ii[(k<x)&(k>x-1)] if np.isfinite(low[i])]; b=[i for i in ii[(k>x)&(k<x+1)] if np.isfinite(low[i])]
        if not a or not b or abs(peil[a[-1]]-peil[b[0]])>.05 or deel[a[-1]]==deel[b[0]]: continue
        for i in(a[-1],b[0]):
            n=deel[i]
            if oord[n]==0 and n not in nieuw: g=delen[n]; let[g]=True; oord[n]=-2; note(g[0],'zelfde peil aan twee kanten van een sluis, geen meter',f'peil {pe0[n]:.2f} ({P[g,5].sum()/1000:.1f} km, gemeten bodem {np.isfinite(bed[g]).sum()*50/1000:.1f} km)')
low[let]=np.nan
geen=np.concatenate([g for n,g in enumerate(delen) if oord[n]==0] or [np.zeros(0,int)]); print('km gemeten bodem met een peil zonder meter in hetzelfde water',round(P[geen[np.isfinite(bed[geen])],5].sum()/1000,1))
np.savez(f'{W}/delen.npz',deel=deel,oord=np.array(oord))
print('stukken met meter',len(oor),'bevestigd',sum(any(abs(d)<=.15 for d,*_ in v) for v in oor.values()))
np.savez(f'{W}/bodem_samen.npz',bed=bed,med=med,src=src,peil=peil,low=low,tij=tij)
# een peil dat niet bij de gemeten bodem past, geeft geen diepte (een te hoog peil toont te veel water)
trap=C.defaultdict(list)
for i in np.where(np.isfinite(low))[0]: trap[int(P[i,1]),round(peil[i],2)].append(i)
KPd=np.full(N,np.nan)
for f in L(54):
    a=f['attributes']; u=a['minimaldepthupperlimit']
    if a['referencelevel'] in('KP','SP') and u and -20<u<0: ix=on(a); KPd[ix]=np.fmax(KPd[ix],-u) if len(ix) else 0
twijfel=np.zeros(N,bool)
for (ro,pe),ix in trap.items():
    ix=np.array(ix); d=(low-bed)[ix]; g=np.isfinite(d); why=None
    if pe==1.0 and not pand[ix].any(): why='peil 1,00 is vermoedelijk een plaatshouder'
    elif g.sum() and (d[g]<=0).mean()>.05: why='bodem ligt boven het peil'
    else:
        e=(d-KPd[ix])[g&np.isfinite(KPd[ix])]
        if len(e)>=5 and np.median(e)>5: why='veel dieper dan opgegeven: peil mogelijk te hoog'
        elif len(e)>=5 and np.median(e)<-1.5: why='veel ondieper dan opgegeven: peil mogelijk te laag'
    if why: twijfel[ix]=True; note(ix[0],'peil niet vertrouwd',f'peil {pe}: {why} ({len(ix)*50/1000:.1f} km)')
for v in np.unique(P[:,0]):   # vaak minder dan de helft van de toegestane diepgang
    ix=np.where(P[:,0]==v)[0]; d=(low-bed)[ix]; g=np.isfinite(d)&np.isfinite(DGd[ix])&~twijfel[ix]
    if g.sum()>=3 and (d[g]<.5*DGd[ix][g]).mean()>.2: twijfel[ix]=True; note(ix[0],'peil niet vertrouwd',f'peil {peil[ix[0]]}: diepte past niet bij toegestane diepgang ({len(ix)*50/1000:.1f} km)')
for v in np.unique(P[:,0]):   # ook per vaarwegvak: minder dan de helft van de opgegeven diepte
    ix=np.where(P[:,0]==v)[0]; d=(low-bed)[ix]; g=np.isfinite(d)&np.isfinite(KPd[ix])&~twijfel[ix]
    if g.sum()>=3 and np.median(d[g])<.5*np.median(KPd[ix][g]): twijfel[ix]=True; note(ix[0],'peil niet vertrouwd',f'peil {peil[ix[0]]}: vak minder dan half zo diep als opgegeven ({len(ix)*50/1000:.1f} km)')
low[twijfel]=np.nan
np.savez(f'{W}/bodem_samen.npz',bed=bed,med=med,src=src,peil=peil,low=low,tij=tij)
dep=low-bed
x=np.isfinite(dep)&(dep<=.1)
for i in np.where(x)[0][::20]: note(i,'gemeten bodem boven het peil',f'bodem {bed[i]:.2f}, peil {low[i]:.2f}')
x2=np.isfinite(dep)&(dep>50)
for i in np.where(x2)[0][::20]: note(i,'gemeten diepte boven 50 m',f'{dep[i]:.1f}')
# al bekende metingen zonder getij (Friesland en meren) uit de app
b=open(DB,'rb').read(); n=struct.unpack('>I',b[:4])[0]; G=C.defaultdict(list)
for k in range(n):
    lo,la,d=struct.unpack('>iih',b[4+10*k:14+10*k])
    if d>=1000: G[lo//100,la//100].append((lo,la,(d-2000)/10))
X=(P[:,3]-155000)*1e-5; Y=(P[:,4]-463000)*1e-5
la=52.15517440+(3235.65389*Y-32.58297*X*X-.2475*Y*Y-.84978*X*X*Y-.0655*Y**3-.01709*X*X*Y*Y-.00738*X+.0053*X**4-.00039*X*X*Y**3+.00033*X**4*Y-.00012*X*Y)/3600
lo=5.38720621+(5260.52916*X+105.94684*X*Y+2.45656*X*Y*Y-.81885*X**3+.05594*X*Y**3-.05607*X**3*Y+.01199*Y-.00256*X**3*Y*Y+.00128*X*Y**4)/3600
own=np.full(N,np.nan)
for i in range(N):
    u,v=lo[i]*1e5,la[i]*1e5; p,q=int(u//100),int(v//100); c=[d for s in(-1,0,1) for t in(-1,0,1) for a,e,d in G.get((p+s,q+t),()) if math.hypot((a-u)*.682,(e-v)*1.1125)<40]
    if c: own[i]=min(c)
# soort 2
LOC={'KP','SP','BP','PP'}; tra=np.full(N,np.nan); trb=tra.copy(); ref=np.full(N,'   ')
for f in L(54):
    a=f['attributes']; u=a['minimaldepthupperlimit']; l=a['minimaldepthlowerlimit']; r=a['referencelevel']; ix=on(a)
    if not len(ix): continue
    if u is None or abs(u)>40 or (r!='NAP' and u>=0) or (l is not None and l>u+.01): note(ix[0],'trajectdiepte onmogelijk',f'{r} {l} / {u}'); continue
    if r in LOC or r=='MP': d=np.where(tij[ix]&(r=='MP'),np.nan,-u)   # middenstand zegt niets over laagwater op getijdenwater
    else: d=low[ix]-u; trb[ix]=np.fmax(trb[ix],u)
    ref[ix]=r; tra[ix]=np.fmin(tra[ix],d)
y=np.isfinite(tra)&((tra<.3)|(tra>20))
for i in np.where(y)[0][::40]: note(i,'trajectdiepte onwaarschijnlijk',f'{ref[i]} {tra[i]:.2f}')
tra[y]=np.nan; trb[y]=np.nan
# soort 4
dg=np.full(N,np.nan)
for f in L(37):
    v=f['attributes']['generaldepth']
    if v and .3<v<25: ix=on(f['attributes']); dg[ix]=np.fmin(dg[ix],v) if len(ix) else 0
z=np.isfinite(tra)&np.isfinite(dg)&(tra<dg-.05); seen=set()
for i in np.where(z)[0]:
    if P[i,0] not in seen: seen.add(P[i,0]); note(i,'trajectdiepte kleiner dan toegestane diepgang',f'{ref[i]} {tra[i]:.2f} / {dg[i]:.2f}')
MARGE=.30; tra0=tra.copy(); tra=tra-np.where(stuw&(ref!='NAP'),.80,MARGE); trb=trb+MARGE; tra[tra<.3]=np.nan   # gemeten: 4-21% van de punten is tot enkele dm ondieper dan opgegeven
np.savez(f'{W}/tussen.npz',tra=tra0,trb=trb,ref=ref,dg=dg,own=own)
kind=np.zeros(N,int); val=np.full(N,np.nan); bod=np.full(N,np.nan); bron=np.full(N,'',dtype=object)
m1=np.isfinite(bed)&~x&~x2; kind[m1]=1; val[m1]=dep[m1]; bod[m1]=bed[m1]; bron[m1]=[('rws-20m' if names[s]=='nl20' else 'rws-1m:'+names[s]) for s in src[m1]]
q=(kind==0)&(own>0); kind[q]=1; val[q]=own[q]; bron[q]='app-0.23'
t=(kind==1)&~np.isfinite(val)&np.isfinite(tra)&~stuw&~tij; kind[t]=2; val[t]=tra[t]; bron[t]='rws-traject'   # bodem bekend maar peil niet: trajectdiepte geldt wel bij het plaatselijke peil
t=(kind==0)&np.isfinite(tra); kind[t]=2; val[t]=tra[t]; bron[t]='rws-traject'
t=(kind==1)&~np.isfinite(val)&(twijfel|amb|let)&np.isfinite(dg); kind[t]=4; val[t]=dg[t]; bron[t]='rws-diepgang'   # bodem bekend, peil niet: dan de toegestane diepgang
t=(kind==0)&np.isfinite(trb)&(ref=='NAP'); kind[t]=2; bod[t]=trb[t]; bron[t]='rws-traject'
t=(kind==0)&np.isfinite(dg); kind[t]=4; val[t]=dg[t]; bron[t]='rws-diepgang'
print('km met peil uit brughoogtes',round(P[pand,5].sum()/1000))
fmt=lambda v:'' if not np.isfinite(v) else f'{math.floor(v*100+1e-6)/100:.2f}'
with gzip.open(f'{O}/diepte-landelijk-v1.csv.gz','wt',encoding='utf8',newline='') as f:
    w=csv.writer(f,delimiter=';'); w.writerow('lon lat vaarwegvak soort waarde bodem_nap water bron'.split())
    for i in range(N):
        s='' if kind[i] in(0,4) else 'peil' if np.isfinite(val[i]) else 'getij' if tij[i] else 'peil-onzeker' if twijfel[i] or amb[i] or let[i] else 'wisselend'
        w.writerow([f'{lo[i]:.5f}',f'{la[i]:.5f}',S[int(P[i,0])]['id'],kind[i],fmt(val[i]),'' if not np.isfinite(bod[i]) else f'{math.ceil(bod[i]*100-1e-6)/100:.2f}',s,bron[i]])
with open(f'{O}/controlelijst.csv','w',encoding='utf-8-sig',newline='') as f: w=csv.writer(f,delimiter=';'); w.writerow(['reden','vaarweg','RD-x','RD-y','gegevens']); w.writerows(sorted(bad))
json.dump(dict(indeling='vaarbaken-diepte',versie=1,gemaakt=__import__('datetime').date.today().isoformat(),punten=N,marge_soort2=MARGE,marge_soort2_stuwpeil=.8,
  soorten={'0':'onbekend','1':'gemeten bodem','2':'minimale diepte per traject, alleen in de vaargeul, meetdatum onbekend','4':'toegestane diepgang, GEEN diepte'},
  water={'peil':'waarde geldt bij het laagste gewone peil','getij':'alleen bodem bekend; diepte volgt uit het getij','wisselend':'alleen bodem bekend; diepte volgt uit de waterstand (rivier)','peil-onzeker':'alleen bodem bekend; peil in de bron klopt niet'},
  bronnen={'rws-1m':'Rijkswaterstaat bodemhoogte 1 m, datum per kaart in bronnen.json, meetdatum per plek onbekend','rws-20m':'Rijkswaterstaat bodemhoogte 20 m, datum in bronnen.json','rws-traject':'Rijkswaterstaat FIS-VNDS vaarwegdiepte','rws-diepgang':'Rijkswaterstaat FIS-VNDS max. toegestane afmeting','app-0.23':'metingen provincie Fryslan 2019-2023 en meren, al in Vaarbaken 0.23'}),open(f'{O}/diepte-landelijk-v1.json','w',encoding='utf8'),ensure_ascii=False,indent=1)
km=P[:,5]/1000; T=km.sum(); print('km',round(T))
for k,nm in((1,'gemeten'),(2,'trajectdiepte'),(4,'alleen diepgang'),(0,'onbekend')): print(f'{nm:16}{km[kind==k].sum():6.0f} km {100*km[kind==k].sum()/T:5.1f}%  waarvan met diepte in m: {km[(kind==k)&np.isfinite(val)].sum():.0f}')
print(C.Counter(b[0] for b in bad))
g=C.Counter()
for i in np.where(kind==0)[0]: g[S[int(P[i,0])]['naam']]+=km[i]
print([(a,round(b,1)) for a,b in g.most_common(20)])
# toets trajectdiepte en eigen dieptes aan de meting
for r in('KP','SP','MP','NAP'):
    i=np.where((ref==r)&np.isfinite(tra)&np.isfinite(dep)&~x&(src<len(names)-('nl20' in names)))[0]
    if len(i): d=low[i]-med[i]-tra0[i]; print(f'toets {r}: {len(i)} punten, {len(set(P[i,0]))} vakken; gemeten min opgegeven: mediaan {np.median(d):.2f}, ondieper dan opgegeven (>10 cm) {100*(d<-.1).mean():.0f}%, >50 cm {100*(d<-.5).mean():.0f}%')
i=np.where(np.isfinite(own)&np.isfinite(dep))[0]; d=dep[i]-own[i]; print('app 0.23 tegen nieuw:',len(i),'mediaan',np.median(d).round(2),'10-90%',np.percentile(d,[10,90]).round(2)) if len(i) else None
