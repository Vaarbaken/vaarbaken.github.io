"""Vrije aanlegplekken van de Marrekrite, uit de lijst achter de kaart op marrekrite.frl. Bron altijd vermelden.
Nederlandse namen van het water: aanlegnamen.txt, uit de open gegevens van de provincie Fryslân (publiek domein, 2017).
Kolommen: nummer, groep, naam, andere namen, lat, lon, soort, aan wal, kamperen, container, container in winter, lengte in m, vogelrust, dicht van, dicht tot, reden.
Wat het script niet herkent, houdt de hele nieuwe lijst tegen: dan blijft de vorige staan."""
import os, re
from datetime import datetime

URL = "https://marrekrite.frl/wp-content/uploads/cache/marrekritekaart/var/"
KIND = {"Damwand": "D", "Steiger": "S", "Tuigsteiger": "T", "Kanosteiger": "K", "Boei": "B"}
key = lambda s: re.sub(r"(?<=[A-Z])0+", "", re.sub(r"[^A-Z0-9]", "", s.upper()))
clean = lambda s: re.sub(r"\s+", " ", re.sub(r"<.*?>", " ", s or "")).strip(" .-")
title = lambda s: " ".join(w[:1].upper() + w[1:].lower() if w.isupper() or not w.islower() else w for w in clean(s).split())
yn = lambda v: "?" if v is None else "1" if v else "0"
day = lambda s: datetime.strptime(s, "%d/%m/%Y").date().isoformat() if s else ""

def names():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "aanlegnamen.txt"), encoding="utf8") as f: return dict(l.rstrip("\n").split("\t") for l in f)

def rows(points, attributes, dutch):
    out = []
    for t in points.values():
        k = KIND.get(t["type"]["d"])
        if not k: raise ValueError(f"onbekende soort {t['type']['d']}")
        for p in t["points"]:
            a = {x["name"]: x["value"] for x in attributes[str(p["id"])]}; m = re.fullmatch(r"([A-Z]+)\s*(\d+)\s*([A-Z]*\d*)", p["name"].strip().upper()); la, lo = re.findall(r"[\d.]+", p["point"].split("POINT")[1])
            if not m or not (52.7 < float(la) < 53.5 and 5.3 < float(lo) < 6.4): raise ValueError(f"vreemde plek {p['name']} {la} {lo}")
            nr = f"{m[1]} {m[2]}{m[3]}"; fr = title(a.get("Vaarwater")); own = clean(a.get("Naam")); own = "" if key(own) == key(nr) else own; name = dutch.get(key(nr)) or fr or clean(p.get("city"))
            shut = a.get("Tijdelijk buiten gebruik") or {}; rest = any(x.startswith("Vogelrustgebied") and v for x, v in a.items())
            if not name: raise ValueError(f"geen naam bij {nr}")
            # De app kent alleen deze rustperiode; een andere mag niet stil als deze worden getoond.
            if rest and not any("tussen 1 oktober en 1 april" in x for x in a): raise ValueError(f"andere vogelrust bij {nr}")
            out.append([nr, "MB " + name if k == "B" else f"{m[1]}-{int(m[2])}", name, ", ".join(dict.fromkeys(x for x in (own, fr, clean(p.get("city"))) if x and x != name)), f"{float(la):.5f}", f"{float(lo):.5f}", k, yn(a.get("Walverbinding")), yn(a.get("Kamperen")), yn(a.get("Container")),
                yn(a.get("Container") and a.get("Container open in winterperiode")), str(a.get("Lengte aanleg") or 0), yn(rest), day(shut.get("fr")), day(shut.get("to")), clean(shut.get("re"))])
    if len({r[0] for r in out}) != len(out): raise ValueError("een nummer staat er dubbel in")
    if any("\t" in c or "\n" in c for r in out for c in r): raise ValueError("vreemde tekens")
    return sorted(out)

def changes(old, new):
    """Wat is er anders, in gewone woorden voor het verslag."""
    a = {l.split("\t")[0]: l for l in old.split("\n") if l}; b = {l.split("\t")[0]: l for l in new.split("\n") if l}
    n = sorted(b.keys() - a.keys()); w = sorted(a.keys() - b.keys()); c = sorted(k for k in a.keys() & b.keys() if a[k] != b[k])
    return ", ".join(f"{len(l)} {t} ({', '.join(l[:8])}{'…' if len(l) > 8 else ''})" for l, t in ((n, "nieuw"), (w, "weg"), (c, "gewijzigd")) if l) or "niets veranderd"
