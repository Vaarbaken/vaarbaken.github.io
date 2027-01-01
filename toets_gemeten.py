"""Toetst gemeten.py met nagemaakte antwoorden. Gebruik: python toets_gemeten.py"""
import gemeten as G
from datetime import datetime, timezone
NOW = 1_800_000_000_000; M = 60_000; iso = lambda t: datetime.fromtimestamp(t / 1000, timezone.utc).isoformat()
def w(c, code, vals, h="0", la=52.5, lo=5.2, k="00", kind="meting"):
    return {"Locatie": {"Code": c, "Lat": la, "Lon": lo}, "AquoMetadata": {"ProcesType": kind, "WaardeBepalingsMethode": {"Code": code}}, "MetingenLijst": [{"Tijdstip": iso(NOW - a * M), "Meetwaarde": {"Waarde_Numeriek": x}, "WaarnemingMetadata": {"Bemonsteringshoogte": h, "Kwaliteitswaardecode": k}} for a, x in vals]}
def run(s, d, names={"a": "A", "b": "B", "c": "C", "d": "D"}): return {r[0]: r[3:] for r in G.make({"WaarnemingenLijst": s}, {"WaarnemingenLijst": d}, names, NOW)}
T = lambda a: NOW - a * M; D = lambda c, *v, **k: w(c, G.DIR, v, **k)
def proef():
    # Omgerekend naar 10 m gaat voor; vlaag van hetzelfde moment.
    assert run([w("a", G.MEAN, [(20, 9)]), w("a", G.MEAN10, [(20, 8)]), w("a", G.GUST10, [(20, 11)]), w("a", G.GUST, [(20, 12)])], [D("a", (20, 180))]) == {"A": [T(20), 8, 180, 11, 0]}
    # Alleen op masthoogte: gemerkt. Hoogte 1000 cm is wel 10 m.
    assert run([w("a", G.MEAN, [(20, 9)])], [D("a", (20, 360))]) == {"A": [T(20), 9, 0, None, 1]}
    assert run([w("a", G.MEAN, [(20, 9)], "1000"), w("a", G.MEAN, [(20, 12)], "5922")], [D("a", (20, 90))])["A"] == [T(20), 9, 90, None, 0]
    # Richting nog niet binnen: het moment ervoor, waar beide er zijn. Nooit een richting van een ander moment.
    assert run([w("a", G.MEAN10, [(20, 8), (30, 7)])], [D("a", (30, 10))])["A"][:3] == [T(30), 7, 10]
    assert run([w("a", G.MEAN10, [(20, 8)])], [D("a", (30, 10))]) == {}
    # Twee meters: de hoogste.
    assert run([w("a", G.MEAN10, [(20, 7)]), w("a", G.MEAN10, [(20, 9)], "150000")], [D("a", (20, 10))])["A"][1] == 9
    # Te oud, in de toekomst, onmogelijk, afgekeurd, geschat, verwachting of onbekende plek: geen getal.
    for bad in (w("a", G.MEAN10, [(121, 8)]), w("a", G.MEAN10, [(-11, 8)]), w("a", G.MEAN10, [(20, 61)]), w("a", G.MEAN10, [(20, -1)]), w("a", G.MEAN10, [(20, 8)], k="99"), w("a", "other:FW010", [(20, 8)]), w("a", "other:F132", [(20, 8)]), w("a", G.MEAN10, [(20, 8)], kind="verwachting"), w("zz", G.MEAN10, [(20, 8)])):
        assert run([bad], [D("a", (20, 1), (121, 1), (-11, 1)), D("zz", (20, 1))]) == {}, bad
    assert run([w("a", G.MEAN10, [(20, 8)])], [D("a", (20, 1), k="50")]) == {}
    # Een vlaag lager dan het gemiddelde kan niet.
    assert run([w("a", G.MEAN10, [(20, 8)]), w("a", G.GUST10, [(20, 7)])], [D("a", (20, 1))])["A"][3] is None
    # Stilte tussen drie plekken met stevige wind is een kapotte meter; stilte overal is echt.
    def four(x, rest): l = dict(zip("abcd", (x, *rest))); return run([w(c, G.MEAN10, [(20, v)], lo=5 + i / 10) for i, (c, v) in enumerate(l.items())], [D(c, (20, 1)) for c in l])
    assert set(four(0, (8, 6, 7))) == {"B", "C", "D"}; assert len(four(0, (8, 2, 7))) == 4; assert len(four(0, (0, 1, 0))) == 4
    # Leeg of mislukt.
    assert G.make(None, {}, {}, NOW) == []
    n = G.places(); assert len(n) == len(set(n.values())) == 50 and "markermeer.midden" in n
    def broken(*a): raise OSError("weg")
    try: G.fetch(broken, NOW); raise SystemExit("een storing moet een fout zijn")
    except ValueError: pass
    verloop()
def verloop():
    now = NOW // G.STEP * G.STEP; ten = lambda l, k=0: [(20 + 10 * i, x) for i, x in enumerate(l)]; n = {"a": "A", "b": "B"}
    C = lambda s, d: G.course({"WaarnemingenLijst": s}, {"WaarnemingenLijst": d}, n, NOW); off = NOW - now
    at = lambda a: now - a * M; W = lambda c, code, v, **k: w(c, code, [(a + off / M, x) for a, x in v], **k)
    # Een gat blijft een gat, zonder richting geen getal, en een reeks mengt geen hoogtes.
    c = C([W("a", G.MEAN10, [(20, 8), (30, 7), (50, 6)]), W("a", G.MEAN, [(40, 12)])], [W("a", G.DIR, [(20, 360), (30, 90), (40, 90)])]); assert c == {"A": {"mast": 0, "p": {at(20): (8, 0, None), at(30): (7, 90, None)}}}, c
    d = G.pack(c, NOW, 1); i = lambda a: (at(a) - d["start"]) // G.STEP; o = d["plekken"]["A"]; assert (o["v"][i(20)], o["r"][i(20)], o["v"][i(40)], o["r"][i(40)]) == (80, 0, None, None) and len(o["v"]) == 146 and G.unpack(d) == c
    # Ouder dan een etmaal, afgekeurd of niet op een heel tienminutenmoment: weg.
    assert C([W("a", G.MEAN10, [(1450, 8), (25, 8)]), W("b", G.MEAN10, [(20, 8)], k="99")], [W(x, G.DIR, [(1450, 1), (25, 1), (20, 1)]) for x in "ab"]) == {}
    # Aanvullen: nieuw gaat voor, oud blijft; andere hoogte: alleen het nieuwe.
    a, b = {"A": {"mast": 0, "p": {1: (1, 1, 4), 2: (2, 2, 5), 3: (3, 3, 6)}}, "B": {"mast": 0, "p": {1: (5, 5, None)}}}, {"A": {"mast": 0, "p": {2: (3, 3, None), 3: (3, 4, None)}}, "B": {"mast": 1, "p": {2: (9, 9, None)}}}
    assert G.join(a, b) == {"A": {"mast": 0, "p": {1: (1, 1, 4), 2: (3, 3, None), 3: (3, 4, 6)}}, "B": {"mast": 1, "p": {2: (9, 9, None)}}} and G.join(a, {}) == a
    # Vlagen: van hetzelfde moment, nooit lager dan de wind. Een bestand van voor de vlagen blijft leesbaar.
    c2 = C([W("a", G.MEAN10, [(20, 8), (30, 7), (40, 9)]), W("a", G.GUST10, [(20, 11), (40, 8)]), W("a", G.GUST, [(30, 12)])], [W("a", G.DIR, [(20, 1), (30, 1), (40, 1)])]); assert [c2["A"]["p"][at(k)][2] for k in (20, 30, 40)] == [11, 12, None] and G.unpack(G.pack(c2, NOW, 1)) == c2
    o2 = G.pack(c, NOW, 1); del o2["plekken"]["A"]["g"]; assert G.unpack(o2) == c
    # Vlagen van het KNMI alleen waar ze ontbreken en de wind gelijk is.
    w2 = {"A": {"mast": 0, "p": {1: (8, 1, None), 2: (8, 1, 10), 3: (8, 1, None)}}}; assert G.gusts(w2, {"A": {1: (8.1, 12), 2: (8, 13), 3: (9, 14), 4: (8, 15)}}) == {"A"} and [w2["A"]["p"][k][2] for k in (1, 2, 3)] == [12, 10, None]
    # Temperatuur: het nieuwste; een meter boven op een platform, een onmogelijk getal en twee verschillende getallen tegelijk doen niet mee.
    def air(*l): return lambda u, b, n: {"WaarnemingenLijst": [{"Locatie": {"Code": b["Locatie"]["Code"], "Lat": 53.43, "Lon": 5.76}, "AquoMetadata": {"ProcesType": "meting", "WaardeBepalingsMethode": {"Code": "x"}}, "MetingenLijst": [{"Tijdstip": datetime.fromtimestamp((NOW - m * 60000) / 1000, timezone.utc).isoformat(), "Meetwaarde": {"Waarde_Numeriek": x}, "WaarnemingMetadata": {"Kwaliteitswaardecode": "00", "Bemonsteringshoogte": h}} for m, x, h in l]}]}
    hot = G.warm(air((30, 3.0, "0"), (20, 4.04, "0"), (10, 9.0, "2440"), (10, 99.0, "0")), NOW); assert len(hot) == len(G.WARM) and hot[0] == ["Ameland, Nes", 53.43, 5.76, NOW - 20 * 60000, 4.0], hot[0]
    assert G.warm(air((20, 4.0, "0"), (20, 6.0, "0")), NOW) == [] == G.warm(air((100, 4.0, "0")), NOW) and set(G.WARM) <= set(G.places().values())
    # Wanneer alles opnieuw: eerste keer, na een storing van de server, en om de zes uur. Anders het antwoord van net.
    real, keep = G.ask, G.last; seen = []; empty = {"WaarnemingenLijst": []}; fail = [0]
    def ask(get, now, m): seen.append(m); return empty, empty, n, fail[0]
    try:
        G.ask = ask; G.last = None; old = lambda got, full: {**G.pack(c, NOW - got * M, NOW - full * M)}
        assert G.history(None, None, NOW)[0]["volledig"] == NOW and G.history(None, old(70, 70), NOW)[1] and G.history(None, old(10, 361), NOW)[1] and seen == [1440] * 3
        r, full = G.history(None, old(10, 100), NOW); assert not full and seen[-1] == G.RECENT and G.unpack(r) == c and r["volledig"] == NOW - 100 * M
        G.last = (NOW - M, (empty, empty, n, 0)); k = len(seen); G.history(None, old(10, 100), NOW); assert len(seen) == k
        fail[0] = 2; r, full = G.history(None, old(10, 400), NOW); assert full and G.unpack(r) == c and r["volledig"] == NOW - 400 * M; assert G.history(None, None, NOW)[0]["volledig"] == 0
    finally: G.ask, G.last = real, keep
if __name__ == "__main__": proef(); print("gemeten wind: goed")
