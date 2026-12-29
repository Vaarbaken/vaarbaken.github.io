"""Zet betonning van Rijkswaterstaat en Fryslân om naar de regels die de app leest."""
import math, re

def num(v): return str(int(v)) if isinstance(v, float) and v == int(v) else "" if v is None else str(v)
def clean(s): return re.sub(r"\s+", " ", s).strip()
def line(lon, lat, shape, colors, top, name, light):
    return "\t".join((str(math.floor(lon * 1e5 + .5)), str(math.floor(lat * 1e5 + .5)), shape, colors, top, clean(name), clean(light)))

TOP = {"Cilinder": "c", "Cilinder boven bol": "c", "Kegel, punt naar boven": "u", "Kegel boven bol": "u", "Liggend kruis": "x", "Bol": "b", "2 Kegels, punten naar boven": "N",
       "2 Kegels punten van elkaar af": "E", "2 Kegels, punten naar beneden": "S", "2 Kegels, punten naar elkaar": "W"}

def rws(o):
    c = (o.get("geometry") or {}).get("coordinates"); p = o["properties"]; s = lambda k: num(p.get(k)).strip()
    if not c: return None
    if isinstance(c[0], list): c = c[0]
    colors = "".join(x for x in s("objKleur") if x.isdigit())
    if not colors: return None
    # In de bron staan de lichtvelden één kolom verschoven: de periode staat bij lichtKlC en de kleur bij opgeheven.
    sign, light = s("signGroep"), ""
    if sign and sign != "Niet toegewezen" and s("signGrC") != "#":
        kind = "Q+LFl" if sign.startswith("quick-flash plus") else "VQ+LFl" if sign.startswith("very quick-flash plus") else sign.split(" ")[0]
        g = s("signPerio"); g = g if g.startswith("(") and g != "(1)" else ""
        try: v = float(s("lichtKlC")); sec = f" {int(v) if v % 1 == 0 else v}s"
        except ValueError: sec = ""
        light = kind + g + {"1": " W", "3": " R", "4": " G", "6": " Y"}.get(s("opgeheven"), "") + sec
    return line(c[0], c[1], {"stomp": "s", "spits": "k", "bol": "b", "Pilaar": "z"}.get(s("objVorm"), "p"), colors + ("v" if s("vTtC") == "2" else ""), TOP.get(s("ttKleur"), "-"), s("benaming"), light)

COLORS = (("noord", "26"), ("oost", "262"), ("zuid", "62"), ("west", "626"), ("groen-wit", "4141"), ("rood-wit", "3131"), ("rood-groen", "343"), ("groen-rood", "434"), ("gelijke vaarwaters", "3434"), ("rood", "3"), ("groen", "4"))

def frl(o):
    g, a = o.get("geometry") or {}, o["attributes"]; s = lambda k: num(a.get(k)).strip(); t = s("TYPE_OMSCHRIJVING")
    if "x" not in g or t.startswith(("staak", "geleidelicht")): return None
    colors = next((c for k, c in COLORS if k in t), "6")
    top = {"spits": "u", "cilinder": "c", "noord": "N", "oost": "E", "zuid": "S", "west": "W", "bol": "b"}.get(s("TOPTEKEN"), "-")
    if top == "-" and t.startswith("cardinaal"): top = {"26": "N", "262": "E", "62": "S", "626": "W"}[colors]
    shape = "l" if t.startswith(("landbaken", "lichtopstand", "havenlicht")) else "p" if len(colors) > 1 else {"3": "s", "4": "k"}.get(colors, "b")
    return line(g["x"], g["y"], shape, colors, top, "" if s("SUBTHEMA") == "meerboei" else s("NAAM"), re.sub(r"Lamp.*", "", s("LICHT")).strip())
