"""Uren, dagen en kolk bij de scheepvaartberichten.

De lijst met samenvattingen zegt alleen vanaf en tot wanneer iets geldt. Het volledige bericht zegt ook op welke dagen en uren,
en of het om een hele sluis gaat of om een kolk. Dat komt hier als extra velden bij de samenvatting; de oude velden blijven gelijk,
zodat oudere versies van de app blijven werken.

uren    dagen (code van de bron) met van en tot in minuten na middernacht, Nederlandse tijd
bij     de ene brug of sluis waar het over gaat; ontbreekt bij een heel stuk vaarweg
deel    nummer van de kolk of doorvaartopening, met hoort (sluis of brug) en delen (hoeveel er zijn)
waarde  het getal bij het bericht, bijvoorbeeld een nieuwe doorvaarthoogte in cm
vol     het volledige bericht is gelezen
"""
import concurrent.futures as cf, time, urllib.parse

URL = "https://www.vaarweginformatie.nl/frp/api/messages/ftm/"
CODES = {"OBSTRU", "NOSERV", "CLEHEI"}
EXTRA = ("uren", "bij", "deel", "hoort", "delen", "waarde", "vol")
HOUR = 3_600_000; MOST = 250; LIMIT = 90  # seconden; wat dan nog niet gelezen is, komt de volgende ronde
FIXED = "VST"

def key(row): n = row.get("ntsNumber") or {}; return tuple(n.get(k) for k in ("organisation", "year", "number", "serialNumber"))
def address(k): return URL + urllib.parse.quote("%s-%d-%05d-%d" % k)

def clock(v): return None if v is None else (v + HOUR) // 60_000 % 1440  # de bron telt in de tijd van 1 januari 1970: altijd een uur erbij, ook in de zomer

def hours(p):
    """Dagen en uren van een periode; None als het onafgebroken geldt of als de bron het niet duidelijk zegt."""
    i, a, b = p.get("interval"), clock(p.get("startTimeMs")), clock(p.get("endTimeMs"))
    if i in (None, "CON") or a is None or b is None: return None
    return {"dagen": i, "van": a, "tot": b}

def span(p):
    a = p["startDate"] + (0 if p.get("startTimeMs") is None else p["startTimeMs"] + HOUR)
    b = p.get("endDate"); return a, None if b is None else b + (24 * HOUR - 1 if p.get("endTimeMs") is None else p["endTimeMs"] + HOUR)

def fits(row, p):
    """Is dit de periode van deze samenvatting? Twee uur speling voor dagen waarop de klok verspringt."""
    a, b = span(p); e = row.get("endDate")
    return abs(a - row["startDate"]) <= 2 * HOUR and (b is None) == (e is None) and (b is None or abs(b - e) <= 2 * HOUR)

def parts(ways):
    """Per kolk en doorvaartopening: waar die bij hoort en hoeveel er zijn. Bij bruggen tellen alleen de delen die open kunnen."""
    out = {}; group = {}
    for x in (ways or {}).get("chamber", []): group.setdefault(x["ParentId"], []).append(x["Id"])
    for x in (ways or {}).get("opening", []):
        if "Id" in x and x.get("Type") != FIXED: group.setdefault(x["ParentId"], []).append(x["Id"])
    for parent, l in group.items():
        for i in l: out[i] = (parent, len(l))
    # Een vast deel dicht houdt de brug nooit helemaal tegen: dan telt er een deel meer dan er dicht kan.
    for x in (ways or {}).get("opening", []):
        if "Id" in x and x.get("Type") == FIXED: out[x["Id"]] = (x["ParentId"], len(group.get(x["ParentId"], [])) + 1)
    return out

def enrich(rows, full, where, works=()):
    """Zet de velden uit het volledige bericht bij de samenvattingen ervan. Geeft het aantal dat niet te koppelen was."""
    pool = [(s["geoObject"], l, p) for s in full["subjectLimitations"] for l in s["limitations"] for p in l.get("limitationPeriods", [])]; lost = 0
    for r in rows:
        hit = next((x for x in pool if x[0].get("name") == r["locationName"] and x[1]["limitationCode"] == r["limitationCode"] and fits(r, x[2])), None)
        r["vol"] = 1
        if hit is None: lost += 1; continue
        pool.remove(hit); geo, lim, p = hit; h = hours(p)
        if h: r["uren"] = h
        ids = geo.get("vndsIds") or []
        if len(ids) == 1 and ids[0] in where: r["deel"] = ids[0]; r["hoort"], r["delen"] = where[ids[0]]; r["bij"] = r["hoort"]
        elif len(ids) == 1 and ids[0] in works: r["bij"] = ids[0]
        if lim.get("value") is not None: r["waarde"] = {"getal": lim["value"], "eenheid": lim.get("unit"), "soort": lim.get("indicationCode"), "vlak": lim.get("referenceCode")}
    return lost

def add(rows, old, ways, get):
    """Vult de samenvattingen aan. Wat de vorige ronde al is gelezen, wordt niet opnieuw opgehaald. Een bericht dat niet lukt, blijft zoals het was en gaat de volgende ronde mee."""
    where = parts(ways); works = {x["Id"] for t in ("bridge", "lock") for x in (ways or {}).get(t, [])}; had = {(r.get("ntsSummaryId"), key(r), r.get("startDate"), r.get("endDate")): r for r in old or [] if r.get("vol")}; todo = {}
    for r in rows:
        if r.get("limitationCode") not in CODES or None in key(r) or "ntsSummaryId" not in r: continue
        o = had.get((r["ntsSummaryId"], key(r), r["startDate"], r.get("endDate")))
        if o and not ("deel" in o and where and where.get(o["deel"]) != (o["hoort"], o["delen"])): r.update({k: o[k] for k in EXTRA if k in o})
        else: todo.setdefault(key(r), []).append(r)
    def one(k):
        if time.time() > stop: return k, None
        try: return k, get(address(k), times=1)
        except Exception: return k, None
    failed = lost = 0; stop = time.time() + LIMIT
    with cf.ThreadPoolExecutor(3) as p:
        for k, full in p.map(one, list(todo)[:MOST]):
            try: lost += enrich(todo[k], full, where, works)
            except Exception:
                failed += 1
                for r in todo[k]: [r.pop(x, None) for x in EXTRA]
    return f"{min(len(todo), MOST)} volledig gelezen" + (f", {failed} niet gelukt" if failed else "") + (f", {lost} zonder periode" if lost else "")
