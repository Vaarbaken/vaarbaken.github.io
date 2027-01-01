"""Toetst land.py met nagemaakte bestanden. Gebruik: python toets_land.py. Met h5py erbij wordt ook een echt HDF5-bestand geschreven en gelezen."""
import io, os
from datetime import datetime, timezone
import land as L
NOW = 1_800_000_600_000; END = NOW // L.STEP * L.STEP - 2 * L.STEP; M = L.MINUTE
class V(list):
    """Zoals een reeks uit numpy: .flat en .size."""
    flat = property(lambda s: [y for x in s for y in (x if isinstance(x, list) else [x])]); size = property(lambda s: len(s.flat)); shape = property(lambda s: (len(s),))
class D:
    def __init__(s, v, **a): s.v, s.attrs, s.name = V(v), a, "x"; s.size = s.v.size; s.shape = s.v.shape
    def __getitem__(s, k): return s.v
def file(t, n=None, v=7.0, d=180.0, g=10.0, **change):
    n = n or [370, 235, 249, 273, 344, 248]; f = {"station": D([b"06%03d" % x for x in n]), "lat": D([51.45 + i / 10 for i in range(len(n))]), "lon": D([5.4] * len(n)), "time": D([(t - int(datetime(1950, 1, 1, tzinfo=timezone.utc).timestamp() * 1000)) / 1000], units="seconds since 1950-01-01 00:00:00"),
        "ff": D([[v]] * len(n), units="m s-1", _FillValue=-9999.0), "dd": D([[d]] * len(n), units="degrees"), "gff": D([[g]] * len(n), units="m s-1")}
    f.update(change); return f
def bad(f, *a):
    try: r = f(*a)
    except (ValueError, OSError, KeyError): return True
    raise SystemExit(f"had moeten mislukken: {r}")
def proef():
    p = L.places(); assert p[370].startswith("Eindhoven") and sum(n[0] not in "=+" for n in p.values()) == 21 and len(set(p.values())) == len(p)
    import gemeten; assert {n[1:] for n in p.values() if n[0] in "=+"} <= set(gemeten.places().values()) and not {n for n in p.values()} & set(gemeten.places().values())
    assert L.number("0-20000-0-06370") == L.number("06370") == L.number("6370") == 370 and L.number("78990") is None and L.stamp(L.called(END)) == END
    name = L.called(END); t, s = L.read(file(END), name); assert t == END and s[370] == (51.45, 5.4, 7.0, 180, 10.0, (10.0, None), None) and len(s) == 6
    # Ontbrekend, NaN, onmogelijk, windstil zonder richting of wisselende richting (990): dat station niet. Vlaag onder het gemiddelde: geen vlaag.
    for k in (dict(v=-9999.0), dict(v=float("nan")), dict(v=61.0), dict(d=990.0), dict(d=float("nan"))): assert L.read(file(END, **k), name)[1] == {}, k
    assert L.read(file(END, g=5.0), name)[1][370][4] is None and L.read(file(END, d=360.0), name)[1][370][3] == 0
    # Van de twee soorten vlagen de hoogste; fx in een andere eenheid is ook fout.
    fx = lambda x, u="m s-1": D([[x]] * 6, units=u, _FillValue=-9999.0); assert [L.read(file(END, fx=fx(x)), name)[1][370][4] for x in (12.0, 9.0, -9999.0)] == [12.0, 10.0, 10.0]; bad(L.read, file(END, fx=fx(12.0, "km/h")), name)
    # Temperatuur: alleen in graden Celsius; klopt ze niet, dan blijft de wind.
    ta = lambda x, u="degrees Celsius", n=6: D([[x]] * n, units=u, _FillValue=-9999.0); assert [L.read(file(END, ta=k), name)[1][370][2::4] for k in (ta(4.1), ta(-9999.0), ta(60.0), ta(277.0, "K"), ta(4.1, n=5))] == [(7.0, 4.1)] + [(7.0, None)] * 4
    def two(x): return {END: L.read(file(END, ta=ta(x)), name)[1]}
    rws = [[n, 52, 5, END, 4.0] for n in ("Berkhout", "Marknesse", "Wijdenes")]; o, said = L.warm(two(4.1), rws); assert [r[0] for r in o] == ["Eindhoven, luchthaven", "Den Helder, De Kooy", "Rotterdam, luchthaven"] and o[0] == ["Eindhoven, luchthaven", 51.45, 5.4, END, 4.1] and "3 van 3" in said, o
    assert L.warm(two(5.0), rws)[0] == [] and L.warm(two(4.1), rws[:2])[0] == []
    # Andere eenheid, tijd die niet bij de naam past, ontbrekende grootheid of verkeerde lengte: het hele bestand niet.
    for k in (dict(ff=D([[7.0]] * 6, units="knots")), dict(ff=D([[7.0]] * 6)), dict(dd=D([[7.0]] * 5)), dict(time=D([0.0], units="seconds since 1950-01-01 00:00:00")), dict(time=D([0.0], units="iets"))): bad(L.read, file(END, **k), name)
    f = file(END); del f["gff"]; bad(L.read, f, name); assert L.read(file(END + L.STEP), name)[0] == END + L.STEP; bad(L.read, file(END + 2 * L.STEP), name); bad(L.read, file(END - L.STEP), name)
    # De controle met Rijkswaterstaat.
    # Wind die elke tien minuten anders is, zodat een verkeerde tijd opvalt.
    sp = lambda t: 6 + (t // L.STEP * 7 % 5) / 2; dr = lambda t: 180 + t // L.STEP * 7 % 5 * 3
    water = {n[1:]: {END + k * L.STEP: (sp(END + k * L.STEP), dr(END + k * L.STEP), None) for k in range(-8, 3)} for n in p.values() if n[0] == "="}; calls = []; os.environ["KNMI_SLEUTEL"] = "x"
    def source(shift, wrong=0, **k):
        def get(n, key): calls.append(n); t = L.stamp(n) + shift; return L.read(file(t, **{"v": sp(t + wrong), "d": float(dr(t + wrong)), "g": 20.0, **k}), n)
        return get
    for shift in (0, L.STEP):
        get = source(shift); top = lambda key: END - shift; calls.clear(); rows, note = L.fetch(NOW, water, get, top)
        assert rows == [["Eindhoven, luchthaven", 51.45, 5.4, END, sp(END), dr(END), 20.0, 0]] and "20 van 20" in note, (shift, rows, note)
        inland, more, _ = L.history(NOW, {"Berkhout": {"mast": 0, "p": {1: (1, 1, None)}}, "Ell": {"mast": 0, "p": {END - 6 * L.STEP: (4, 4, 5)}}}, get); e = inland["Eindhoven, luchthaven"]["p"]
        assert set(inland) == {"Eindhoven, luchthaven", "Ell"} and len(e) == L.FRESH + L.MORE and END - 6 * L.STEP not in e and all(v == (sp(t), dr(t), 20.0) for t, v in e.items()) and len(calls) == len(set(calls)) == L.FRESH + L.MORE, (shift, len(e), len(calls))
        assert more["Berkhout"][END] == (sp(END), 20.0) and L.compare({END: {249: (0, 0, 7, 1, 12, (10.0, 12.0), None)}}, {"Berkhout": {END: (7, 1, 12.0)}}) == {"n": 1, "gff": 0, "fx": 1}
        # Klopt de tijd in het bestand niet, of de wind niet, dan doet niets mee.
        for g in (source(shift, L.STEP), source(shift, -L.STEP), source(shift, v=14.0), source(shift, d=90.0)):
            bad(L.fetch, NOW, water, g, top); assert L.last is None and L.history(NOW, {"Ell": inland["Ell"]}, get)[0] == {"Ell": inland["Ell"]}
    # Rijkswaterstaat loopt twee metingen achter: er blijft genoeg over om te vergelijken, en de nieuwste meting van het land komt mee.
    late = {k: {t: x for t, x in v.items() if t <= END - 2 * L.STEP} for k, v in water.items()}; assert L.fetch(NOW, late, source(0), lambda key: END)[0][0][3] == END
    # Wind die uren gelijk blijft zegt niets over de tijd: liever geen meting dan een verkeerde.
    bad(L.fetch, NOW, {k: {t: (7.0, 180, None) for t in v} for k, v in water.items()}, source(shift, v=7.0, d=180.0), top)
    bad(L.fetch, NOW, {}, get, top); bad(L.fetch, NOW, water, get, lambda key: NOW - 121 * M)
    def gone(*a): raise OSError("weg")
    bad(L.fetch, NOW, water, gone, top); L.fetch(NOW, water, get, top); assert len(L.history(NOW, {}, gone)[0]["Eindhoven, luchthaven"]["p"]) == L.FRESH
    del os.environ["KNMI_SLEUTEL"]; bad(L.fetch, NOW, water, get, top); L.last = None
    try: import h5py, numpy as np
    except ImportError: return "zonder h5py"
    b = io.BytesIO()
    with h5py.File(b, "w") as h:
        for k, v in file(END).items():
            x = h.create_dataset(k, data=np.array(list(v.v), dtype=h5py.string_dtype() if k == "station" else "f8"))
            for a, w in v.attrs.items(): x.attrs[a] = np.array([w]) if isinstance(w, float) else w
    with h5py.File(b, "r") as h: assert L.read(h, name) == (t, s)
    return "met een echt HDF5-bestand"
if __name__ == "__main__": print("wind op land: goed,", proef())
