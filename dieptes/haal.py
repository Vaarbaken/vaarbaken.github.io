"""Stap 1: vaarwegen, peilen en dieptes van Rijkswaterstaat ophalen. Gebruik: haal.py WERKMAP"""
import sys,json,urllib.request,urllib.parse,collections as C,concurrent.futures as cf
B='https://geo.rijkswaterstaat.nl/arcgis/rest/services/GDR/fis_vnds/MapServer/'
def j(u):
    for t in range(3):
        try:return json.loads(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'harbour-data-import/1.0'}),timeout=50).read())
        except Exception as e:x=e
    raise x
def one(i):
    out=[];o=0
    while 1:
        d=j(B+f'{i}/query?'+urllib.parse.urlencode(dict(where='1=1',outFields='*',returnGeometry='true',returnM='true',outSR=28992,resultOffset=o,resultRecordCount=1000,f='json')))
        if 'error' in d:raise RuntimeError(f'laag {i}: {d["error"]}')
        fs=d['features'];out+=fs;o+=len(fs)
        if not fs or not d.get('exceededTransferLimit'):break
    out.sort(key=lambda f:(f['attributes'].get('id') or 0,json.dumps({**f['attributes'],'objectid':0},sort_keys=True)))   # vaste volgorde, zodat te zien is of er iets is veranderd
    json.dump(out,open(f'{sys.argv[1]}/v{i}.json','w'));return i,len(out),out[0]
with cf.ThreadPoolExecutor(4) as p:
    for i,n,s in p.map(one,(58,55,54,37,50,62,198,3,15,19,64,12)):
        print('laag',i,n)
