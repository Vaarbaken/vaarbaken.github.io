"""Controles op haal.py zonder internet: een mislukte of verdachte ophaalbeurt mag het vorige goede bestand nooit vervangen."""
import gzip, json, os, sys, tempfile
import haal

def run(d, part, f, *extra):
    old = haal.PARTS[part]; haal.PARTS[part] = f; sys.argv = ["haal", "--map", d, "--alleen", part, *extra]
    try: return haal.main()
    finally: haal.PARTS[part] = old
def read(d, p): return json.loads(gzip.decompress(open(os.path.join(d, p + ".json.gz"), "rb").read()))
def stand(d): return json.load(open(os.path.join(d, "stand.json"), encoding="utf8"))

def boom(old, now): raise OSError("bron stuk")
with tempfile.TemporaryDirectory() as d:
    assert not run(d, "stremmingen", lambda o, n: ([1] * 100, "")); k = stand(d)["stremmingen"]
    assert run(d, "stremmingen", boom, "--nu") and read(d, "stremmingen") == [1] * 100
    s = stand(d)["stremmingen"]; assert "bron stuk" in s["fout"] and s["gelukt"] == k["gelukt"] and s["kenmerk"] == k["kenmerk"]
    haal.get = lambda *a, **b: [1] * 5
    assert run(d, "stremmingen", haal.notices, "--nu") and len(read(d, "stremmingen")) == 100, "ineens veel minder"
    haal.get = lambda *a, **b: [2] * 90
    assert not run(d, "stremmingen", haal.notices, "--nu") and len(read(d, "stremmingen")) == 90 and stand(d)["stremmingen"]["fout"] is None
    assert not run(d, "stremmingen", boom), "nog vers: dan niet vragen"
from datetime import date, timedelta
def counts(quiet): return [(date(2027, 1, 4) + timedelta(i), 5 if i % 7 == quiet else 40) for i in range(28)]
assert haal.shift(counts(6)) == 0 and haal.shift(counts(0)) == 1 and haal.shift(counts(3)) is None and haal.shift([(d, 40) for d, _ in counts(1)]) is None
a = {"start": 0, "op": 1, "cm": [1, 2, None]}; b = {"start": 600_000, "op": 2, "cm": [9, 3, 4]}
assert haal.merge(a, b, 0) == {"start": 0, "op": 2, "cm": [1, 9, 3, 4]} and haal.merge(a, b, 600_000)["start"] == 600_000
import tonnen
def ton(x=4.5, y=52.5, **p): return tonnen.rws({"properties": p, "geometry": {"type": "MultiPoint", "coordinates": [[x, y]]}}).split("\t")
assert ton(objKleur="4", objVorm="spits", ttKleur="Kegel, punt naar boven", benaming="A 21", vTtC="L", signGroep="Iso (isophased)", signGrC="7", signPerio="(1)", lichtKlC="8", opgeheven="4") == ["450000", "5250000", "k", "4", "u", "A 21", "Iso G 8s"]
assert ton(objKleur="6,2,6", objVorm="spar", ttKleur="2 Kegels, punten naar elkaar", benaming="X", vTtC="1", signGroep="Niet toegewezen", signGrC="#")[2:] == ["p", "626", "W", "X", ""]
assert ton(objKleur="3,1", objVorm="bol", ttKleur="X", benaming="VR", vTtC="2", signGrC="#")[3] == "31v"
assert tonnen.frl({"attributes": {"TYPE_OMSCHRIJVING": "cardinaal boei zuid", "SUBTHEMA": "cardinale boei", "NAAM": "Z1", "TOPTEKEN": " ", "LICHT": " "}, "geometry": {"x": 5.7, "y": 53.0}}).split("\t")[3:5] == ["62", "S"]
# Rivierstanden: laatste stand en laagste van het etmaal, zonder uitschieters; wat nu ontbreekt, houdt zijn eigen tijd.
from datetime import datetime
T0 = 1_800_000_000_000
def water(v): return {"WaarnemingenLijst": [{"MetingenLijst": [{"Tijdstip": datetime.fromtimestamp((T0 + i * 600_000) / 1000, haal.CET).isoformat(), "Meetwaarde": {"Waarde_Numeriek": x}} for i, x in enumerate(v)]}]}
END = T0 + 9 * 600_000
assert haal.level(water([100, 98, 97, 99, 400, 101, 102, 103, 104, 105]), END) == [104, END, 97]
assert haal.level(water([100, 98, 97, 99, -999999999, 101, 102, 20, 104, 105]), END) == [104, END, 97] and haal.level(water([1, 2]), END) is None and haal.level(None, END) is None
codes = [l.strip() for l in open("rivieren.txt", encoding="utf8") if l.strip()]
haal.get = lambda u, b, *a: water([100] * 10) if b["Locatie"]["Code"] != codes[0] else None
r = haal.rivers({"meters": {codes[0]: [50, END - 1000, 40], "weg": [1, END, 1]}}, END)[0]["meters"]; assert r[codes[0]] == [50, END - 1000, 40] and r[codes[1]] == [100, END, 100] and "weg" not in r
assert codes[0] not in haal.rivers({"meters": {codes[0]: [50, END - 90_000_000, 40]}}, END)[0]["meters"]
haal.get = lambda *a: None
try: haal.rivers({}, END); assert False, "te weinig meters"
except haal.Bad: pass
# Aanlegplekken: een vreemde of halve lijst houdt de vorige op zijn plaats, en na een fout vragen we niet elke tien minuten opnieuw.
import aanleg, copy
def place(i, nr, **k): return {"id": i, "name": nr, "city": "Grou", "point": "SRID=4326;POINT(53.1 5.8)", **k}
PT = {"1": {"type": {"d": "Steiger"}, "points": [place(i, f"AB {i:03d}") for i in range(1, 501)]}}
AT = {str(i): [{"name": "Vaarwater", "value": "PIKMAR"}, {"name": "Kamperen", "value": True}, {"name": "Lengte aanleg", "value": 30}] for i in range(1, 501)}
def feed(p, a): haal.get = lambda u, *x: p if "points" in u else a
def bad(f, why):
    p, a = copy.deepcopy(PT), copy.deepcopy(AT); f(p["1"], a)
    try: aanleg.rows(p, a, {}); assert False, why
    except ValueError: pass
bad(lambda t, a: t["type"].update(d="Vlot"), "onbekende soort"); bad(lambda t, a: t["points"][0].update(point="POINT(51.0 5.8)"), "buiten Friesland"); bad(lambda t, a: t["points"][0].update(name="AB 002"), "dubbel nummer"); bad(lambda t, a: a["1"].append({"name": "Vogelrustgebied, tussen 1 mei en 1 juni", "value": True}), "andere vogelrust")
with tempfile.TemporaryDirectory() as d:
    feed(PT, AT); assert not run(d, "aanleg", haal.moorings); t = read(d, "aanleg"); assert t.count("\n") == 500 and t.split("\n")[0].split("\t") == ["AB 001", "AB-1", "Pikmar", "Grou", "53.10000", "5.80000", "S", "?", "1", "?", "?", "30", "0", "", "", ""]
    A2 = copy.deepcopy(AT); A2["2"].append({"name": "Tijdelijk buiten gebruik", "value": {"fr": "05/01/2027", "to": "20/02/2027", "re": "onderhoud"}}); feed(PT, A2); assert not run(d, "aanleg", haal.moorings, "--nu"); n = read(d, "aanleg"); assert n.split("\n")[1].endswith("2027-01-05\t2027-02-20\tonderhoud") and aanleg.changes(t, n) == "1 gewijzigd (AB 002)" and aanleg.changes(n, n) == "niets veranderd"
    half = copy.deepcopy(PT); half["1"]["points"] = half["1"]["points"][:420]; feed(half, AT); assert run(d, "aanleg", haal.moorings, "--nu") and read(d, "aanleg") == n and "veel minder" in stand(d)["aanleg"]["fout"]
    s = stand(d); s["aanleg"]["gelukt"] = 0; json.dump(s, open(os.path.join(d, "stand.json"), "w", encoding="utf8")); assert not run(d, "aanleg", boom) and "veel minder" in stand(d)["aanleg"]["fout"], "eerst wachten"
# Wind: zonder sleutel, of met een oudere berekening, blijft de vorige verwachting staan. Alle soorten berichten staan in toets_wind.py.
import toets_wind, wind
toets_wind.check([{"up": False}])
with tempfile.TemporaryDirectory() as d:
    f = wind.fetch; wind.fetch = lambda now: ({"run": now - 5, "hours": 51}, "x"); assert not run(d, "wind", haal.forecast); k = read(d, "wind")
    wind.fetch = lambda now: ({"run": 1, "hours": 51}, "x"); assert run(d, "wind", haal.forecast, "--nu") and read(d, "wind") == k
    wind.fetch = f; os.environ.pop("KNMI_SLEUTEL", None); assert run(d, "wind", haal.forecast, "--nu") and read(d, "wind") == k and "geen sleutel" in stand(d)["wind"]["fout"]
# Waarschuwingen: lukt het niet, dan blijft het vorige bestand staan met de oude controletijd, zodat de app ziet dat het niet meer vers is.
import toets_stremming
toets_stremming.proef()
import toets_regen, regen
toets_regen.proef()
import toets_gemeten
toets_gemeten.proef()
import toets_land
toets_land.proef()
import toets_waarschuwing, waarschuwing
toets_waarschuwing.check()
with tempfile.TemporaryDirectory() as d:
    f = waarschuwing.fetch; waarschuwing.fetch = lambda now: ({"gecontroleerd": now, "gemaakt": 100, "gebieden": []}, "x"); assert not run(d, "waarschuwing", haal.warnings); k = read(d, "waarschuwing")
    waarschuwing.fetch = lambda now: ({"gecontroleerd": now, "gemaakt": 99, "gebieden": []}, "x"); assert run(d, "waarschuwing", haal.warnings, "--nu") and read(d, "waarschuwing") == k
    waarschuwing.fetch = f; assert run(d, "waarschuwing", haal.warnings, "--nu") and read(d, "waarschuwing") == k and "geen sleutel" in stand(d)["waarschuwing"]["fout"]
with tempfile.TemporaryDirectory() as d:
    f = regen.fetch; regen.fetch = lambda now: ({"start": 100}, {"regen-0-0": {"start": 100}}, "x"); assert not run(d, "regen", haal.rain) and read(d, "regen") == {"start": 100} and read(d, "regen-0-0") == {"start": 100}
    regen.fetch = lambda now: ({"start": 99}, {"regen-0-0": {"start": 99}}, "x"); assert run(d, "regen", haal.rain, "--nu") and read(d, "regen-0-0") == {"start": 100}
    regen.fetch = f
print("proeven goed")
