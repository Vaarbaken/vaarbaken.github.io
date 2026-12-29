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
print("proeven goed")
