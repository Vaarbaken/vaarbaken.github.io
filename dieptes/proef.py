"""Controle van het landelijke dieptebestand: leest alleen het eindbestand en vergelijkt met de losse bronnen. Gebruik: proef.py WERKMAP UITMAP"""
import sys,gzip,csv,json,numpy as np
W,O=sys.argv[1:3]; R=list(csv.DictReader(gzip.open(f'{O}/diepte-landelijk-v1.csv.gz','rt',encoding='utf8'),delimiter=';')); P=np.load(f'{W}/punten.npy'); Z=np.load(f'{W}/bodem_samen.npz'); fout=0
def eis(n,ok):
    global fout; fout+=not ok; print('goed' if ok else 'FOUT',n)
f=lambda s:float(s) if s else np.nan
k=np.array([int(r['soort']) for r in R]); v=np.array([f(r['waarde']) for r in R]); b=np.array([f(r['bodem_nap']) for r in R]); w=np.array([r['water'] for r in R]); lo=np.array([float(r['lon']) for r in R]); la=np.array([float(r['lat']) for r in R])
eis('evenveel regels als punten',len(R)==len(P)); eis('ligt in Nederland',lo.min()>2.4 and lo.max()<7.4 and la.min()>50.7 and la.max()<54.2)
eis('alle dieptes tussen 0 en 50 m (Grevelingen is ruim 40 m)',np.nanmin(v)>0 and np.nanmax(v)<=50); eis('onbekend heeft geen getal',np.isnan(v[k==0]).all() and np.isnan(b[k==0]).all())
eis('soort 4 heeft altijd een getal',np.isfinite(v[k==4]).all()); eis('soort 1 en 2 hebben diepte of bodem',(np.isfinite(v)|np.isfinite(b))[(k==1)|(k==2)].all())
eis('zonder vast peil geen diepte',np.isnan(v[np.isin(w,['getij','wisselend','peil-onzeker'])]).all())
m=(k==1)&np.isfinite(v)&np.isfinite(b); eis('diepte nooit groter dan peil min bodem',(v[m]<=(Z['low']-Z['bed'])[m]+.001).all()); eis('bodem nooit dieper afgerond',(b[(k==1)&np.isfinite(b)]>=Z['bed'][(k==1)&np.isfinite(b)]-.001).all())
S=json.load(open(f'{W}/vakken.json')); n=np.array([S[int(i)]['naam'] for i in P[:,0]])
def waar(naam,lo,hi,s=(1,2)): q=(n==naam)&np.isin(k,s)&np.isfinite(v); eis(f'{naam}: middelste diepte {np.median(v[q]) if q.any() else None} tussen {lo} en {hi} ({q.sum()} punten)',q.any() and lo<=np.median(v[q])<=hi)
waar('Prinses Margrietkanaal',3.5,5.5); waar('Van Starkenborghkanaal',3.5,6); waar('Amsterdam-Rijnkanaal',4,8); waar('Wilhelminakanaal',1.5,5); waar('Zuid-Willemsvaart',1.5,5); waar('Beatrixkanaal',1.8,3)
q=(n=='Waal'); eis(f'Waal: bodem bekend, geen vaste diepte ({q.sum()} punten)',q.any() and np.isfinite(b[q]).mean()>.8 and np.isnan(v[q&(k==1)]).all())
# toets aan de meters: op water met een vaste diepte mag het water nergens veel lager staan
import json as J
M=J.load(open(f'{W}/meters.json'))['meters']; vast=np.where((k==1)&np.isfinite(v)&np.isfinite(b))[0]; e=[]
for m in M:
    q=np.hypot((lo[vast]-m['lon'])*68.5,(la[vast]-m['lat'])*111.2)
    if len(q) and q.min()<.25: c=Z['peil'][vast[q<.6]]; e.append((m['nap']-c[np.abs(c-m['nap']).argmin()],m['code']))
e.sort(); d=np.array([x for x,_ in e]); print('meters bij vaste diepte',len(d),'binnen 15 cm',(abs(d)<=.15).sum(),'lager',[(c,round(x,2)) for x,c in e if x<-.15])
eis('minstens 90% van de meters staat niet lager dan 15 cm onder het peil',(d>=-.15).mean()>=.9)
i=(n=='Kanaal Zutphen-Enschede')&(P[:,2]<3); eis('voor de sluis bij Eefde geen vaste gemeten diepte',np.isnan(v[i&(k==1)]).all())
def stuk(naam,a,z,l,h): q=(n==naam)&(P[:,2]>a)&(P[:,2]<z)&(k==1)&np.isfinite(v); eis(f'{naam} km {a}-{z}: middelste diepte {np.median(v[q]).round(2) if q.any() else None} tussen {l} en {h}',q.any() and l<=np.median(v[q])<=h)
stuk('Maximakanaal',0,2.2,3.8,4.8); stuk('Maximakanaal',2.6,7,3.8,4.8)   # aan beide kanten van sluis Hintham ongeveer even diep
q=(n=='Voorhaven Prins Bernhardsluis')&(P[:,2]<.3); eis('voor de sluis bij Deventer staat rivierwater: geen vaste gemeten diepte',np.isnan(v[q&(k==1)]).all())
print('fouten:',fout); sys.exit(fout>0)
