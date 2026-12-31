"""Mag een nieuw dieptebestand naar de app? Vergelijkt het met het vorige. Een grote verandering is vaker een fout in de bron dan echt; dan blijft het oude staan tot een mens heeft gekeken.
Gebruik: controle.py OUD.bin NIEUW.bin"""
import struct,sys,collections as C,numpy as np
REC=np.dtype([('lon','>i4'),('lat','>i4'),('soort','u1'),('water','u1'),('bron','u1'),('diepte','>i2'),('bodem','>i2'),('a','u1'),('b','u1'),('w','u1')])
def lees(b):
    if b[:4]!=b'VBD2': raise ValueError('onbekende indeling')
    made,n=struct.unpack('>qB',b[4:13]); p=13; src=[(0,0)]
    for _ in range(n): src.append(struct.unpack('>Bi',b[p:p+5])); p+=5
    m=struct.unpack('>H',b[p:p+2])[0]; p+=2; codes=[]
    for _ in range(m): l=struct.unpack('>H',b[p:p+2])[0]; codes.append(b[p+2:p+2+l].decode()); p+=2+l+16
    n=struct.unpack('>I',b[p:p+4])[0]; r=np.frombuffer(b[p+4:],REC)
    if len(r)!=n: raise ValueError('bestand is niet compleet')
    return dict(gemaakt=made,bronnen=src,meters=codes,r=r)
def vergelijk(o,n):
    """Geeft (lijst met bezwaren, uitleg in cijfers). o en n uit lees()."""
    a,b=o['r'],n['r']; no=[]; L=-32768; T=np.array([s for s,_ in o['bronnen']]); U=np.array([s for s,_ in n['bronnen']])
    if abs(len(b)-len(a))>.03*len(a): no.append(f'aantal plekken van {len(a)} naar {len(b)}')
    ib={(x,y):i for i,(x,y) in enumerate(zip(b['lon'].tolist(),b['lat'].tolist()))}
    j=np.array([ib.get(q,-1) for q in zip(a['lon'].tolist(),a['lat'].tolist())]); m=j>=0; x,y=a[m],b[j[m]]
    if m.mean()<.95: no.append(f'maar {100*m.mean():.0f}% van de plekken ligt nog op dezelfde plaats')
    for naam,f in(('bekende bodem of diepte',lambda r:((r['soort']==1)|(r['soort']==2)).sum()),('gemeten bodem',lambda r:(r['soort']==1).sum()),('diepte in meters',lambda r:((r['diepte']!=L)&(r['soort']<3)).sum()),('rivier met waterstand',lambda r:(r['a']!=255).sum())):
        p,q=int(f(a)),int(f(b))
        if q<.95*p: no.append(f'{naam}: van {p} naar {q} plekken')
    d=(x['diepte']!=L)&(y['diepte']!=L)&(x['soort']<3)&(y['soort']<3); dd=(y['diepte'].astype(int)-x['diepte'])[d]
    e=(x['bodem']!=L)&(y['bodem']!=L)&(x['soort']==1)&(y['soort']==1)&(T[x['bron']]==U[y['bron']]); de=(x['bodem'].astype(int)-y['bodem'])[e]   # plus = dieper geworden
    for naam,v in(('diepte',dd),('bodem',de)):
        if not len(v): no.append(f'geen {naam} om te vergelijken'); continue
        if abs(np.median(v))>5: no.append(f'{naam}: overal ongeveer {np.median(v):.0f} cm anders')
        if (v>50).mean()>.03: no.append(f'{naam}: {100*(v>50).mean():.1f}% van de plekken ineens meer dan 50 cm dieper')
        if (abs(v)>100).mean()>.03: no.append(f'{naam}: {100*(abs(v)>100).mean():.1f}% van de plekken meer dan 1 m anders')
    # Een heel stuk van ongeveer 5 km dat ineens dieper is: vaak een verkeerd peil, en gevaarlijk omdat het te veel water belooft. Voor diepte en voor bodem (rivieren).
    for naam,q,v in(('diepte',d,dd),('bodem',e,de)):
        g=C.defaultdict(list)
        for lo,la,z in zip(x['lon'][q].tolist(),x['lat'][q].tolist(),v.tolist()): g[lo//7000,la//4500].append((lo,la,z))
        diep=sorted(((int(np.median([z for *_,z in l])),*l[0][:2]) for l in g.values() if len(l)>=20),reverse=True); diep=[z for z in diep if z[0]>75]
        # Ook een korter stuk (minstens 1 km) tussen water dat gelijk blijft, zoals een kanaalpand tussen twee sluizen.
        stuk=sorted(((t,*l[0][:2]) for l in g.values() if(t:=sum(z>75 for *_,z in l))>=20 and t>.1*len(l)),reverse=True)
        if stuk: no.append(f'{naam}: {len(stuk)} plaats(en) waar minstens 1 km vaarweg ineens meer dan 75 cm dieper is, bijvoorbeeld '+', '.join(f'{la/1e5:.3f} {lo/1e5:.3f} ({t*50/1000:.1f} km)' for t,lo,la in stuk[:5]))
        if diep: no.append(f'{naam}: {len(diep)} gebied(en) in hun geheel meer dan 75 cm dieper, bijvoorbeeld '+', '.join(f'{la/1e5:.3f} {lo/1e5:.3f} (+{z} cm)' for z,lo,la in diep[:5]))
    v=y['diepte'][(y['diepte']!=L)&(y['soort']<3)]
    if len(v) and(v.max()>7000 or v.min()<-2000): no.append(f'onmogelijke diepte: {v.min()} tot {v.max()} cm')
    if len(n['meters'])<.95*len(o['meters']): no.append(f"waterstandmeters: van {len(o['meters'])} naar {len(n['meters'])}")
    return no,f'{len(b)} plekken, {int((dd!=0).sum())} dieptes en {int((de!=0).sum())} bodems veranderd'
if __name__=='__main__':
    no,t=vergelijk(*(lees(open(f,'rb').read()) for f in sys.argv[1:3])); print(t); [print('BEZWAAR',x) for x in no]; sys.exit(bool(no))
