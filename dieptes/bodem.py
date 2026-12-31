"""Stap 3: bodemhoogte (NAP) op elk punt, per kaart apart zodat ze tegelijk kunnen draaien. Mediaan en ondiepste tiende deel binnen 10 m (1 m-kaart) of 3x3 vakjes (20 m-kaart).
Gebruik: bodem.py WERKMAP KAART.tif [KAART.tif ...]"""
import sys,os,warnings,numpy as np,rasterio
from rasterio.windows import Window
warnings.filterwarnings('ignore'); W=sys.argv[1]; P=np.load(f'{W}/punten.npy')
for f in sys.argv[2:]:
    with rasterio.open(f) as d:
        r=10 if abs(d.res[0]-1)<.01 else 1; T=~d.transform; c,l=T*(P[:,3],P[:,4]); c=np.floor(c).astype(int); l=np.floor(l).astype(int)
        ix=np.where((c>=r)&(l>=r)&(c<d.width-r)&(l<d.height-r))[0]; B=d.block_shapes[0]; ix=ix[np.lexsort((c[ix]//B[1],l[ix]//B[0]))]; o=[]
        for i in ix:
            a=d.read(1,window=Window(c[i]-r,l[i]-r,2*r+1,2*r+1)); a=a[np.isfinite(a)&(np.abs(a)<100)]
            if len(a)>=(30 if r==10 else 1): o.append((i,np.median(a),np.percentile(a,90),len(a)))
    n=os.path.basename(f)[:-4].removesuffix('_NAP'); np.save(f'{W}/uit_{n}.npy',np.array(o).reshape(-1,4)); print(n,d.res,'in vak',len(ix),'met bodem',len(o),flush=True)
