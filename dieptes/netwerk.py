"""Welke punten liggen in hetzelfde water? Sluizen en stuwen zijn de grens. Afstanden gaan over het water."""
import collections as C,heapq,numpy as np
def bouw(P,S,L):
    """P punten, S vakken, L leest een laag. Geeft (buren met afstand, nummer van het water per knoop, aantal knopen); de eerste len(P) knopen zijn de punten."""
    N=len(P); at={f['attributes']['id']:f['attributes'] for f in L(58)}; ro=C.defaultdict(list)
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
    return adj,comp,n
def dichtstbij(adj,bron,mx):
    """bron: {knoop: naam}. Geeft per knoop (afstand, naam) van de dichtstbijzijnde bron over het water."""
    D={s:(0.,m) for s,m in bron.items()}; q=[(0.,s) for s in bron]; heapq.heapify(q)
    while q:
        d,u=heapq.heappop(q)
        if d>D[u][0]: continue
        for v,w in adj[u]:
            e=d+w
            if e<mx and(v not in D or e<D[v][0]): D[v]=(e,D[u][1]); heapq.heappush(q,(e,v))
    return D
