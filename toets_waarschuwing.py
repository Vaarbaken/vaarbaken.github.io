"""Zonder internet: maakt zelf een bestand zoals het KNMI dat beschrijft en kijkt of waarschuwing.py er niets van mist of verzint."""
import copy, waarschuwing as w
H = w.HOUR; NOW = w.when("2026-12-31T18:20:00Z")
def box(x, y, d=.2): return {"type": "Polygon", "coordinates": [[[x, y], [x + d, y], [x + d, y + d], [x, y + d], [x, y]]]}
def warn(level=1, **k): return {"status": "active", "phenomenon": "wind", "level": level, "onset": "2026-12-31T20:00:00Z", "expires": "2027-01-01T04:00:00Z", "version_dt": "2026-12-31T14:10:00", "description_nl": " Zuidwest 6 ", "area": None, **k}
def doc(warnings=(), made="2026-12-31T08:30:00Z"):
    a = [{"id": f"k{i}", "name_nl": n, "area_category": "coastal", "geometry": box(4 + i * .3, 52), "warnings": []} for i, n in enumerate(sorted(w.NEED))]
    a[1]["warnings"] = list(warnings); return {"metadata": {"generated": made}, "domain": "maritime", "spatial_mode": "fixed-areas", "num_warnings": sum(x["status"] == "active" for x in warnings), "areas": a}
def check():
    o = w.make(doc(), NOW); assert len(o["gebieden"]) == 10 and all(not a["waarschuwingen"] for a in o["gebieden"]) and o["gecontroleerd"] == NOW
    assert o["gebieden"][0]["vlak"] == [[[40000, 520000, 42000, 520000, 42000, 522000, 40000, 522000, 40000, 520000]]]
    l = w.make(doc([warn(1), warn(3), warn(2, status="cancelled")]), NOW)["gebieden"][1]["waarschuwingen"]
    assert [x["code"] for x in l] == [3, 1] and l[0] == {"code": 3, "vanaf": NOW + 100 * 60_000, "tekst": "Zuidwest 6", "uitgegeven": NOW - 250 * 60_000}, l
    own = w.make(doc([warn(area=box(4.3, 52)), warn(area=box(4.3, 53))]), NOW)["gebieden"][1]["waarschuwingen"]; assert ["vlak" in x for x in own] == [False, True]
    turned = box(4.3, 52); turned["coordinates"][0] = [[x + .0001, y] for x, y in turned["coordinates"][0][1:4] + turned["coordinates"][0][:2]]; assert "vlak" not in w.make(doc([warn(area=turned)]), NOW)["gebieden"][1]["waarschuwingen"][0]
    multi = doc(); g = multi["areas"][0]["geometry"]; multi["areas"][0]["geometry"] = {"type": "MultiPolygon", "coordinates": [g["coordinates"], box(6, 53)["coordinates"]]}; assert len(w.make(multi, NOW)["gebieden"][0]["vlak"]) == 2
    def bad(d, why, now=NOW):
        try: w.make(d, now)
        except (ValueError, KeyError, TypeError, AttributeError): return
        assert False, why
    for k in ({"level": 4}, {"level": 0}, {"level": True}, {"level": None}, {"phenomenon": "fog"}, {"status": "nieuw"}, {"onset": None}): bad(doc([warn(**k)]), k)
    bad(doc(), "KNMI zwijgt", NOW + 17 * H); bad(doc(made="2027-01-01T08:30:00Z"), "uit de toekomst"); bad({}, "leeg")
    def change(f, why): d = copy.deepcopy(doc([warn()])); f(d); bad(d, why)
    change(lambda d: d.update(num_warnings=2), "aantal klopt niet"); change(lambda d: d["areas"].pop(), "gebied weg"); change(lambda d: d["areas"][0].update(id="k1"), "dubbel"); change(lambda d: d["areas"][0]["geometry"]["coordinates"][0].pop(), "open vlak")
    change(lambda d: d["areas"][0].update(geometry=box(52, 4)), "lengte en breedte verwisseld"); change(lambda d: d["areas"][0].update(geometry=None), "geen vlak"); change(lambda d: d.update(domain="public"), "ander soort")
if __name__ == "__main__": check(); print("waarschuwingstoets goed")
