"""Windwaarschuwingen van het KNMI voor de scheepvaart (maritime-warnings 1.0), CC BY 4.0. Bron vermelden: KNMI.
Het KNMI geeft bij elke verandering een volledig nieuw bestand, en elke ochtend rond 08:30 UTC een teken van leven. Geen waarschuwingen is een geldige stand.
Alles wat we niet kennen is een fout: dan blijft het vorige bestand staan, met de oude controletijd, en zegt de app na twee uur dat ze het niet weet.
Het veld expires gaat niet mee: volgens het KNMI is dat niet het einde van de harde wind."""
import json, math, os, urllib.parse, urllib.request
from datetime import datetime, timezone

BASE = "https://api.dataplatform.knmi.nl/open-data/v1/datasets/maritime-warnings/versions/1.0/files"
HOUR = 3_600_000; SILENT = 26 * HOUR
# Zonder deze gebieden is het bestand niet volledig.
NEED = {"IJsselmeer", "Marken", "Harlingen", "Delfzijl", "Zierikzee", "Vlissingen", "Hoek van Holland", "IJmuiden", "Texel", "Rottum"}

def when(s):
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    # Volgens het KNMI zijn alle tijden in UTC; soms staat dat er niet bij.
    return int((t if t.tzinfo else t.replace(tzinfo=timezone.utc)).timestamp() * 1000)

def rings(g):
    """Vlakken als [[ring, gat, ...], ...], elke ring als platte lijst lengte, breedte in 1/10000 graad."""
    if g["type"] not in ("Polygon", "MultiPolygon"): raise ValueError(f"onbekende vorm {g['type']}")
    out = []
    for p in [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]:
        q = []
        for r in p:
            if len(r) < 4 or r[0] != r[-1]: raise ValueError("vlak is niet gesloten")
            f = []
            for lon, lat in r:
                if not (math.isfinite(lon) and math.isfinite(lat) and -20 <= lon <= 20 and 45 <= lat <= 65): raise ValueError(f"vlak ligt verkeerd: {lon} {lat}")
                f += [round(lon * 10_000), round(lat * 10_000)]
            q.append(f)
        if not q: raise ValueError("leeg vlak")
        out.append(q)
    if not out: raise ValueError("gebied zonder vlak")
    return out

def same(a, b):
    """Hetzelfde vlak, los van volgorde en afronding: elke hoek ligt binnen 0,0003 graad van een hoek van het andere."""
    pa, pb = ([(r[i], r[i + 1]) for p in v for r in p for i in range(0, len(r), 2)] for v in (a, b))
    near = lambda l, m: all(any(abs(x - u) <= 3 and abs(y - v) <= 3 for u, v in m) for x, y in l)
    return len(a) == len(b) and near(pa, pb) and near(pb, pa)

def make(o, now):
    if o["domain"] != "maritime" or o["spatial_mode"] != "fixed-areas": raise ValueError("ander soort bestand")
    made = when(o["metadata"]["generated"])
    if not now - SILENT <= made <= now + HOUR // 6: raise ValueError(f"laatste bericht van het KNMI is van {(now - made) / HOUR:.1f} uur geleden")
    out, n, seen = [], 0, set()
    for a in o["areas"]:
        if a["id"] in seen: raise ValueError("gebied staat er dubbel in")
        seen.add(a["id"]); shape = rings(a["geometry"]); l = []
        for w in a["warnings"]:
            if w["status"] == "cancelled": continue
            if w["status"] != "active" or w["phenomenon"] != "wind" or type(w["level"]) is not int or w["level"] not in (1, 2, 3): raise ValueError(f"onbekende waarschuwing: {w['status']} {w['phenomenon']} {w['level']}")
            n += 1; x = {"code": w["level"], "vanaf": when(w["onset"]), "tekst": (w.get("description_nl") or "").strip()}
            if w.get("version_dt"): x["uitgegeven"] = when(w["version_dt"])
            # Een waarschuwing kan voor een ander vlak gelden dan het hele gebied.
            if w.get("area") and not same(s := rings(w["area"]), shape): x["vlak"] = s
            l.append(x)
        out.append({"id": a["id"], "naam": a["name_nl"].strip(), "soort": a["area_category"] or "", "vlak": shape, "waarschuwingen": sorted(l, key=lambda x: (-x["code"], x["vanaf"]))})
    if n != o["num_warnings"]: raise ValueError(f"{n} waarschuwingen, maar het KNMI telt er {o['num_warnings']}")
    if missing := NEED - {a["naam"] for a in out if a["soort"] == "coastal"}: raise ValueError(f"gebieden ontbreken: {', '.join(sorted(missing))}; wel {', '.join(a['naam'] for a in out)}")
    return {"gecontroleerd": now, "gemaakt": made, "bron": "KNMI, CC BY 4.0", "gebieden": out}

def ask(url, key):
    # De sleutel gaat alleen naar het KNMI en komt nooit in een melding of bestand.
    with urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": key, "User-Agent": "Mozilla/5.0 (compatible; data-fetch)"}), timeout=30) as r: return json.loads(r.read())

def fetch(now):
    key = os.environ.get("KNMI_SLEUTEL", "").strip()
    if not key: raise ValueError("geen sleutel van het KNMI")
    l = [f for f in ask(BASE + "?maxKeys=10&orderBy=lastModified&sorting=desc", key)["files"] if f["filename"].endswith(".json")]
    if not l: raise ValueError("geen waarschuwingen bij het KNMI")
    name = max(l, key=lambda f: f["lastModified"])["filename"]
    with urllib.request.urlopen(ask(f"{BASE}/{urllib.parse.quote(name, safe='')}/url", key)["temporaryDownloadUrl"], timeout=30) as r: return make(json.loads(r.read()), now), name
