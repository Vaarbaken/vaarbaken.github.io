"""Zonder internet: houdt de controle foute dieptebestanden tegen en laat gewone veranderingen door? Gebruik: proef_controle.py"""
import gzip,os,sys,numpy as np
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H); import controle as c, bijwerk
RUW=gzip.decompress(open(f'{H}/begin/dieptes.bin.gz','rb').read()); L=-32768; fout=0
def met(f,s=None):
    o=c.lees(RUW); r=o['r'].copy(); r=f(r); r=r if r is not None else o['r'].copy(); return {**o,'r':r,**(s or {})}
def eis(naam,f,mag,s=None):
    global fout; no,_=c.vergelijk(c.lees(RUW),met(f,s)); ok=(not no)==mag; fout+=not ok; print('goed' if ok else 'FOUT',naam,'->',no or 'mag door')
rng=np.random.default_rng(1); heeft=lambda r:(r['diepte']!=L)&(r['soort']<3); bod=lambda r:r['bodem']!=L
def tel(veld,m,d):
    def f(r): q=m(r); r[veld][q]=r[veld][q]+(d(r)[q] if callable(d) else d); return r
    return f
gebied=lambda r:(abs(r['lon']-554800)<9000)&(abs(r['lat']-5161600)<7000)
eis('niets veranderd',lambda r:r,True)
eis('nieuwe metingen, een paar cm verschil',tel('diepte',heeft,lambda r:rng.integers(-8,9,len(r)).astype('i2')),True)
eis('hier en daar flink gebaggerd (1% van de plekken)',tel('diepte',lambda r:heeft(r)&(rng.random(len(r))<.01),150),True)
eis('enkele vaarwegen erbij en eraf',lambda r:np.delete(r,slice(1000,1600)),True)
eis('overal 10 cm dieper',tel('diepte',heeft,10),False)
eis('alle bodems 20 cm lager',tel('bodem',bod,-20),False)
eis('een streek 1 m dieper',tel('diepte',lambda r:heeft(r)&gebied(r),100),False)
pand=lambda r:heeft(r)&(np.cumsum(heeft(r)&gebied(r))<=30)&gebied(r)
eis('een kort kanaalpand van 1,5 km ineens 2,7 m dieper',tel('diepte',pand,270),False)
eis('bodem van een streek 1 m lager',tel('bodem',lambda r:bod(r)&gebied(r),-100),False)
eis('5% van de plekken ineens dieper',tel('diepte',lambda r:heeft(r)&(rng.random(len(r))<.05),80),False)
def weg(r): q=(r['soort']==1)&(rng.random(len(r))<.1); r['soort'][q]=0; r['diepte'][q]=L; return r
eis('10% van de metingen kwijt',weg,False)
eis('kwart van het land kwijt',lambda r:r[len(r)//4:],False)
eis('kaart 100 m verschoven',tel('lon',lambda r:np.ones(len(r),bool),146),False)
eis('waterstandmeters kwijt',lambda r:r,False,{'meters':c.lees(RUW)['meters'][:90]})
for naam,b in(('afgekapt',RUW[:-500]),('vreemd bestand',b'PK'+RUW)):
    try: c.lees(b); ok=False
    except Exception: ok=True
    fout+=not ok; print('goed' if ok else 'FOUT','onleesbaar bestand geweigerd:',naam)
l=bijwerk.lijst('',html='<a href="MN_noord_NAP.tif">MN_noord_NAP.tif</a>      25-Dec-2026 02:31    686M\n<a href="a.xml">a.xml</a> 25-Dec-2026 02:31 1K'); ok=l=={'MN_noord_NAP.tif':(20261225,'202612250231 686M')}; fout+=not ok; print('goed' if ok else 'FOUT','lijst van de bron lezen',l)
print('fouten:',fout); sys.exit(fout>0)
