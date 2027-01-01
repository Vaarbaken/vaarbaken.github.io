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
if __name__ == "__main__": proef(); print("gemeten wind: goed")
