"""Zonder internet: uren, kolk en getal uit het volledige bericht, en wat er gebeurt als een bericht niet te lezen is."""
import copy, stremming
from datetime import datetime, timedelta, timezone
def ms(*a, zomer=False): return int(datetime(*a, tzinfo=timezone(timedelta(hours=2 if zomer else 1))).timestamp() * 1000)
H = 3_600_000; NR = {"organisation": "Provincie Één", "year": 2026, "number": 2670, "serialNumber": 11}
WAYS = {"bridge": [{"Id": 20}], "lock": [{"Id": 10}], "chamber": [{"Id": 1, "ParentId": 10}, {"Id": 2, "ParentId": 10}], "opening": [{"Id": 5, "ParentId": 20, "Type": "VST"}, {"Id": 6, "ParentId": 20, "Type": "DR"}]}
def row(i, name, a, b, code="OBSTRU"): return {"ntsSummaryId": i, "ntsNumber": dict(NR), "startDate": a, "limitationCode": code, "locationName": name, **({"endDate": b} if b else {})}
def lim(name, ids, code, *p, **w): return {"geoObject": {"name": name, "vndsIds": ids}, "limitations": [{"limitationCode": code, "limitationPeriods": list(p), **w}]}
def proef():
    d0, d1 = ms(2027, 1, 4), ms(2027, 6, 7, zomer=True)
    p = lambda i, a, b: {"startDate": d0, "endDate": d1, "startTimeMs": (a - 1) * H, "endTimeMs": (b - 1) * H, "interval": i}
    full = {"subjectLimitations": [lim("Brug", [20], "OBSTRU", p("WRK", 7, 9), p("SAT", 7, 9), p("WRK", 13, 16)), lim("Westkolk", [1], "OBSTRU", {"startDate": d0, "startTimeMs": 21 * H, "endTimeMs": 5 * H, "interval": "NTI"}),
        lim("Vast deel", [5], "OBSTRU", {"startDate": d0, "endDate": d1}), lim("Draaideel", [6], "CLEHEI", {"startDate": d0, "endDate": d1}, value=540.0, unit="CM", indicationCode="MAX", referenceCode="KP")]}
    rows = [row(1, "Brug", d0 + 7 * H, d1 + 9 * H), row(2, "Brug", d0 + 7 * H, d1 + 9 * H), row(3, "Brug", d0 + 13 * H, d1 + 16 * H), row(4, "Westkolk", d0 + 22 * H, None), row(5, "Vast deel", d0, d1 + 24 * H - 1),
        row(6, "Draaideel", d0, d1 + 24 * H - 1, "CLEHEI"), row(7, "Onbekend", d0, d1), row(8, "Brug", d0, d1, "WAVWAS")]
    asked = []
    def get(u, times=3): asked.append(u); return copy.deepcopy(full)
    r = copy.deepcopy(rows); note = stremming.add(r, None, WAYS, get)
    assert asked == [stremming.URL + "Provincie%20%C3%89%C3%A9n-2026-02670-11"], asked
    assert [x.get("uren") for x in r[:4]] == [{"dagen": "WRK", "van": 420, "tot": 540}, {"dagen": "SAT", "van": 420, "tot": 540}, {"dagen": "WRK", "van": 780, "tot": 960}, {"dagen": "NTI", "van": 1320, "tot": 360}], r[:4]
    assert (r[3]["deel"], r[3]["hoort"], r[3]["delen"]) == (1, 10, 2) and "deel" not in r[0] and (r[4]["bij"], r[4]["delen"]) == (20, 2) and [x.get("bij") for x in r[:4]] == [20, 20, 20, 10] and "bij" not in r[6] and r[5]["delen"] == 1
    assert r[5]["waarde"] == {"getal": 540.0, "eenheid": "CM", "soort": "MAX", "vlak": "KP"} and "uren" not in r[6] and "vol" not in r[7] and "1 zonder periode" in note, note
    # De oude velden blijven gelijk, voor de apps die er al zijn.
    assert [{k: v for k, v in x.items() if k not in stremming.EXTRA} for x in r] == rows
    # Tweede ronde: niets opnieuw ophalen. Een nieuw volgnummer wel.
    again = copy.deepcopy(rows); asked.clear(); stremming.add(again, r, WAYS, get); assert not asked and again == r
    new = copy.deepcopy(rows); [x["ntsNumber"].update(serialNumber=12) for x in new]; stremming.add(new, r, WAYS, get); assert len(asked) == 1
    # Lukt het niet, of is het onleesbaar, dan blijft de samenvatting staan en volgt een nieuwe poging.
    def boom(u, times=3): raise OSError("weg")
    for bad in (boom, lambda u, times=3: {"iets": 1}, lambda u, times=3: None):
        x = copy.deepcopy(rows); assert "1 niet gelukt" in stremming.add(x, None, WAYS, bad) and x == rows; asked.clear(); stremming.add(x, x, WAYS, get); assert asked and x == r
    x = copy.deepcopy(rows); stremming.add(x, None, None, get); assert "deel" not in x[3] and "uren" in x[3]
if __name__ == "__main__": proef(); print("goed")
