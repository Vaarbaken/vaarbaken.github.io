"""Houdt de dieptemetingen bij. Kijkt of Rijkswaterstaat nieuwe bodemkaarten of vaarweggegevens heeft, rekent dan het dieptebestand opnieuw uit en zet het klaar voor de app.
Klopt er iets niet, dan blijft het vorige bestand staan en eindigt dit programma met een fout; de reden staat in UITMAP/bezwaar.txt.
Gebruik: bijwerk.py WERKMAP UITMAP [--toch] [--kaarten MAP]   (--toch: een mens heeft de verandering bekeken en goedgekeurd; --kaarten: al opgehaalde bodemkaarten, voor een proef)
WERKMAP bewaart tussenstanden, UITMAP krijgt dieptes.bin.gz en dieptes.json."""
import argparse,concurrent.futures as cf,datetime as dt,glob,gzip,hashlib,json,os,re,shutil,subprocess,sys,time,urllib.request
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H); import controle
B='https://downloads.rijkswaterstaatdata.nl/'; UA={'User-Agent':'harbour-data-import/1.0'}
# De bodemkaarten van de binnenwateren. De drie kaarten van de open Noordzee (ZD_noordzee_...) hebben we niet nodig.
K1='MN_noord MN_zuid NN_lemmer_delfzijl NN_waddenzee ON_noord ON_oost ON_zuid WNN_n WNZ_noord WNZ_zuid ZD_noord ZD_zuid ZN_midden ZN_west ZN_zuid_oost'.split()
class Bezwaar(Exception): pass
def vraag(u,t=60): return urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=t)
def lijst(m,html=None):
    """Naam -> (datum jjjjmmdd, kenmerk) uit de lijst van de bron."""
    s=html if html is not None else vraag(f'{B}{m}/').read().decode('utf8','replace'); o={}
    for n,d,g in re.findall(r'<a href="([^"/]+\.tif)">[^<]*</a>\s+(\d\d-\w{3}-\d{4} \d\d:\d\d)\s+(\S+)',s):
        x=dt.datetime.strptime(d,'%d-%b-%Y %H:%M'); o[n]=(int(x.strftime('%Y%m%d')),f'{x:%Y%m%d%H%M} {g}')
    return o
def bron():
    een,twee=lijst('bodemhoogte_1mtr'),lijst('bodemhoogte_20mtr'); o={}
    for k in K1:
        if k+'_NAP.tif' not in een: raise Bezwaar(f'bodemkaart {k} staat niet meer bij de bron')
        o[k]=(*een[k+'_NAP.tif'],f'{B}bodemhoogte_1mtr/{k}_NAP.tif')
    if 'bodemhoogte_20mtr.tif' not in twee: raise Bezwaar('de bodemkaart van 20 m staat niet meer bij de bron')
    o['nl20']=(*twee['bodemhoogte_20mtr.tif'],f'{B}bodemhoogte_20mtr/bodemhoogte_20mtr.tif')
    for n in een:
        if n[:-8] not in K1 and 'noordzee' not in n: print('LET OP, kaart die we nog niet gebruiken:',n)
    return o
def kenmerk(*fs):
    h=hashlib.sha256()
    for f in fs: h.update(open(f,'rb').read())
    return h.hexdigest()[:16]
def vaarwegen(W):
    """Kenmerk van de inhoud; volgnummers van de bron tellen niet mee."""
    h=hashlib.sha256()
    for f in sorted(glob.glob(f'{W}/v[0-9]*.json')):
        l=sorted(json.dumps({'g':x.get('geometry'),**{k:v for k,v in x['attributes'].items() if k not in('objectid','geogeneration')}},sort_keys=True) for x in json.load(open(f)))
        h.update(json.dumps(l).encode())
    return h.hexdigest()[:16]
def draai(n,*a):
    t=time.time(); r=subprocess.run([sys.executable,f'{H}/{n}.py',*a],capture_output=True,text=True,encoding='utf8',env={**os.environ,'PYTHONIOENCODING':'utf8'}); print(f'--- {n} {time.time()-t:.0f} s\n{r.stdout[-6000:]}{r.stderr[-3000:]}',flush=True)
    if r.returncode: raise Bezwaar(f'stap {n} is niet goed afgelopen')
def kaart(k,b,W,M):
    """Haalt een kaart op, leest de bodem op onze punten en ruimt de opgehaalde kaart weer op."""
    if M and os.path.exists(f'{M}/{k}.tif'): draai('bodem',W,f'{M}/{k}.tif'); return
    f=f'{W}/{k}.tif'
    try:
        for n in range(3):
            try:
                with vraag(b[2],120) as r, open(f,'wb') as o: shutil.copyfileobj(r,o,1<<20); w=int(r.headers['Content-Length'])
                if os.path.getsize(f)!=w: raise IOError('niet compleet')
                break
            except Exception:
                if n==2: raise Bezwaar(f'bodemkaart {k} ophalen mislukt')
                time.sleep(20)
        draai('bodem',W,f)
    finally:
        if os.path.exists(f): os.remove(f)
def main():
    p=argparse.ArgumentParser(); p.add_argument('werk'); p.add_argument('uit'); p.add_argument('--toch',action='store_true'); p.add_argument('--kaarten'); a=p.parse_args(); W,U=a.werk,a.uit
    os.makedirs(W,exist_ok=True); os.makedirs(U,exist_ok=True); sp=f'{W}/stand.json'; S=json.load(open(sp)) if os.path.exists(sp) else {}
    if os.path.exists(f'{U}/bezwaar.txt'): os.remove(f'{U}/bezwaar.txt')
    if not os.path.exists(f'{U}/dieptes.bin.gz') or not os.path.exists(f'{U}/dieptes.json'):   # nog nooit gedraaid of kwijtgeraakt: begin bij het bestand uit de opslagplaats
        for n in('dieptes.bin.gz','dieptes.json'): shutil.copy(f'{H}/begin/{n}',f'{U}/{n}')
    try:
        K=bron(); draai('haal',W); vw=vaarwegen(W); code=kenmerk(*sorted(glob.glob(f'{H}/*.py')),f'{H}/meren.bin',f'{H}/meters.json',f'{H}/getijpunten.json')
        nu={'kaarten':{k:v[1] for k,v in K.items()},'vaarwegen':vw,'code':code}
        if S.get('klaar')==nu: print('niets nieuws bij de bron'); return 0
        dag=int(dt.date.today().strftime('%Y%m%d')); vd=S.get('vaarwegdatum',dag) if S.get('klaar',{}).get('vaarwegen')==vw else dag
        draai('punten',W); pk=kenmerk(f'{W}/punten.npy',f'{H}/bodem.py'); had=S.setdefault('gelezen',{})
        todo=[k for k in K if had.get(k)!=[K[k][1],pk] or not os.path.exists(f'{W}/uit_{k}.npy')]; print('bodemkaarten opnieuw lezen:',' '.join(todo) or 'geen',flush=True)
        with cf.ThreadPoolExecutor(3) as x:
            for k,_ in zip(todo,x.map(lambda k:kaart(k,K[k],W,a.kaarten),todo)): had[k]=[K[k][1],pk]
        json.dump(S,open(sp,'w'))   # het zware werk is gedaan, ook als hierna iets wordt tegengehouden
        for n in('meters.json','getijpunten.json'): shutil.copy(f'{H}/{n}',W)
        json.dump({'gemaakt':int(time.time()*1000),'kaarten':{k:v[0] for k,v in K.items()},'vaarwegen':vd},open(f'{W}/bronnen.json','w'))
        T=f'{W}/tussen'; os.makedirs(T,exist_ok=True); draai('samen',W,T,f'{H}/meren.bin'); draai('proef',W,T); draai('pak',W,T,T)
        raw=open(f'{T}/land.bin','rb').read(); new=controle.lees(raw); old=controle.lees(gzip.decompress(open(f'{U}/dieptes.bin.gz','rb').read()))
        los=set(new['meters'])-set(open(f'{H}/../rivieren.txt',encoding='utf8').read().split())
        if los: raise Bezwaar('waterstandmeters die de server niet ophaalt: '+', '.join(sorted(los)))
        no,t=controle.vergelijk(old,new); print(t)
        if no and not a.toch: raise Bezwaar('; '.join(no))
        for x in no: print('GOEDGEKEURD DOOR EEN MENS:',x)
        z=gzip.compress(raw,9,mtime=0)
        with open(f'{U}/dieptes.bin.gz.nieuw','wb') as f: f.write(z)
        os.replace(f'{U}/dieptes.bin.gz.nieuw',f'{U}/dieptes.bin.gz')
        json.dump({'indeling':'VBD2','gemaakt':new['gemaakt'],'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(z),'punten':len(new['r']),'uitleg':t,'bronnen':{**{k:v[0] for k,v in K.items()},'vaarwegen':vd}},open(f'{U}/dieptes.json','w'),indent=1)
        S.update(klaar=nu,vaarwegdatum=vd); json.dump(S,open(sp,'w')); print('nieuw dieptebestand klaar,',len(z)//1024,'KB'); return 0
    except Exception as e:
        t=str(e) if isinstance(e,Bezwaar) else f'{type(e).__name__}: {e}'; open(f'{U}/bezwaar.txt','w',encoding='utf8').write(t+'\n'); print('TEGENGEHOUDEN:',t); return 1
if __name__=='__main__': sys.exit(main())
