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
    p = L.places(); assert p[370].startswith("Eindhoven") and sum(n[0] != "=" for n in p.values()) == 21 and len(set(p.values())) == len(p)
    import gemeten; assert {n[1:] for n in p.values() if n[0] == "="} <= set(gemeten.places().values()) and not {n for n in p.values()} & set(gemeten.places().values())
    assert L.number("0-20000-0-06370") == L.number("06370") == L.number("6370") == 370 and L.number("78990") is None and L.stamp(L.called(END)) == END - L.STEP
    name = L.called(END); t, s = L.read(file(END), name); assert t == END and s[370] == (51.45, 5.4, 7.0, 180, 10.0) and len(s) == 6
    # Ontbrekend, NaN, onmogelijk, windstil zonder richting of wisselende richting (990): dat station niet. Vlaag onder het gemiddelde: geen vlaag.
    for k in (dict(v=-9999.0), dict(v=float("nan")), dict(v=61.0), dict(d=990.0), dict(d=float("nan"))): assert L.read(file(END, **k), name)[1] == {}, k
    assert L.read(file(END, g=5.0), name)[1][370][4] is None and L.read(file(END, d=360.0), name)[1][370][3] == 0
    # Andere eenheid, tijd die niet bij de naam past, ontbrekende grootheid of verkeerde lengte: het hele bestand niet.
    for k in (dict(ff=D([[7.0]] * 6, units="knots")), dict(ff=D([[7.0]] * 6)), dict(dd=D([[7.0]] * 5)), dict(time=D([0.0], units="seconds since 1950-01-01 00:00:00")), dict(time=D([0.0], units="iets"))): bad(L.read, file(END, **k), name)
    f = file(END); del f["gff"]; bad(L.read, f, name); bad(L.read, file(END + L.STEP), name)
    # De controle met Rijkswaterstaat.
    water = {n[1:]: {END: (7.2, 185), END - L.STEP: (7.2, 185)} for n in p.values() if n[0] == "="}; calls = []
    def get(n, key, **k): calls.append(n); return L.read(file(L.stamp(n) + L.STEP, **k), n)
    os.environ["KNMI_SLEUTEL"] = "x"; top = lambda key: END
    rows, note = L.fetch(NOW, water, get, top); assert rows == [["Eindhoven, luchthaven", 51.45, 5.4, END, 7.0, 180, 10.0, 0]] and "10 van 10" in note, (rows, note)
    inland, _ = L.history(NOW, {"Berkhout": {"mast": 0, "p": {1: (1, 1)}}, "Ell": {"mast": 0, "p": {END - 3 * L.STEP: (4, 4)}}}, get); e = inland["Eindhoven, luchthaven"]["p"]
    assert set(inland) == {"Eindhoven, luchthaven", "Ell"} and len(e) == 2 + L.MORE and END - 3 * L.STEP not in e and len(calls) == 2 + L.MORE, (inland.keys(), len(e))
    for k in (dict(v=14.0), dict(d=90.0)):
        bad(L.fetch, NOW, water, lambda n, key: get(n, key, **k), top); assert L.last is None and L.history(NOW, {"Ell": inland["Ell"]}, get)[0] == {"Ell": inland["Ell"]}
    bad(L.fetch, NOW, {}, get, top); bad(L.fetch, NOW, water, get, lambda key: NOW - 121 * M)
    def gone(*a): raise OSError("weg")
    bad(L.fetch, NOW, water, gone, top); L.fetch(NOW, water, get, top); assert len(L.history(NOW, {}, gone)[0]["Eindhoven, luchthaven"]["p"]) == 2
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
