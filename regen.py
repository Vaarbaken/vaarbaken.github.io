"""Regen voor de komende 2 uur: radarverwachting van het KNMI (radar_forecast 2.0), CC BY 4.0. Bron vermelden: KNMI, door ons bewerkt.
Het KNMI geeft 25 beelden, elke 5 minuten een, met de regen per 5 minuten op een rooster van 1 km. De ligging, de omrekening en de tijden staan in het bestand zelf en worden daaruit gelezen; klopt er iets niet met elkaar, dan is het een fout.
Uitvoer: tegels van 0,5 x 0,75 graad, zodat de app alleen het stukje ophaalt dat ze nodig heeft. Per tegel bytes [beeld][zuid naar noord][west naar oost]: 0 is droog, 255 is onbekend, anders mm per uur = (byte / 20) in het kwadraat."""
import base64, io, json, math, os, re, urllib.parse, urllib.request
from datetime import datetime, timezone

BASE = "https://api.dataplatform.knmi.nl/open-data/v1/datasets/radar_forecast/versions/2.0/files"
SOUTH, WEST, ROWS, COLS = 50.5, 3.0, 7, 6; TLAT, TLON, N = .5, .75, 50; MINUTE = 60_000; STEPS = 25; OLD = 30 * MINUTE

def text(v):
    if hasattr(v, "flat"): v = list(v.flat)[0]
    return v.decode("latin1") if isinstance(v, bytes) else str(v)
def num(v): return float(list(v.flat)[0] if hasattr(v, "flat") else v)

def when(s):
    """Zoals 01-JAN-2027;12:35:00.000, altijd UTC. De namen van de maanden hangen hier niet af van de taal van de computer."""
    m = re.fullmatch(r"(\d\d)-([A-Z]{3})-(\d{4});(\d\d):(\d\d):(\d\d)(?:\.\d+)?", text(s).strip().upper())
    if not m: raise ValueError(f"tijd niet te lezen: {text(s)[:40]}")
    return int(datetime(int(m[3]), "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split().index(m[2]) + 1, int(m[1]), int(m[4]), int(m[5]), int(m[6]), tzinfo=timezone.utc).timestamp() * 1000)

def stereo(proj):
    """Van breedte en lengte naar kilometers op het radarbeeld (stereografisch vanaf de noordpool, op een ellipsoide)."""
    p = dict(x.split("=", 1) for x in re.findall(r"\+(\S+=\S+)", proj))
    if p.get("proj") != "stere" or float(p["lat_0"]) != 90 or float(p["lon_0"]) != 0 or float(p.get("x_0", 0)) or float(p.get("y_0", 0)): raise ValueError(f"andere projectie: {proj[:80]}")
    a, b = float(p["a"]), float(p["b"])
    if a > 10_000: a, b = a / 1000, b / 1000
    if not (6370 < a < 6385 and 6350 < b <= a): raise ValueError(f"vreemde maat van de aarde: {a} {b}")
    e = math.sqrt(1 - (b / a) ** 2); ts = math.radians(float(p["lat_ts"]))
    t = lambda f: math.tan(math.pi / 4 - f / 2) / ((1 - e * math.sin(f)) / (1 + e * math.sin(f))) ** (e / 2)
    k = a * math.cos(ts) / math.sqrt(1 - (e * math.sin(ts)) ** 2) / t(ts)
    def go(lat, lon): r = k * t(math.radians(lat)); l = math.radians(lon); return r * math.sin(l), -r * math.cos(l)
    return go

def read(f, now):
    """Het bestand, als iets wat zich gedraagt als h5py.File. Geeft begintijd, beelden in mm per uur en de plek in het beeld voor een breedte en lengte."""
    g = f["geographic"].attrs; go = stereo(text(f["geographic/map_projection"].attrs["projection_proj4_params"]))
    nx, ny = int(num(g["geo_number_columns"])), int(num(g["geo_number_rows"])); dx, dy = num(g["geo_pixel_size_x"]), num(g["geo_pixel_size_y"]); ox, oy = num(g["geo_column_offset"]), num(g["geo_row_offset"])
    if not (.9 < abs(dx) < 1.1 and .9 < abs(dy) < 1.1 and 100 < nx < 3000 and 100 < ny < 3000): raise ValueError(f"ander rooster: {nx} x {ny}, {dx} {dy}")
    # De verschuiving telt in beeldpunten vanaf de noordpool; rij 0 ligt in het noorden.
    def cell(lat, lon): x, y = go(lat, lon); return y / dy - oy, x / dx - ox
    c = [float(v) for v in list(g["geo_product_corners"])]; seen = sorted((round(r), round(k)) for r, k in (cell(c[i + 1], c[i]) for i in range(0, 8, 2)))
    for (r, k), (er, ek) in zip(seen, sorted([(0, 0), (0, nx), (ny, 0), (ny, nx)])):
        if abs(r - er) > 2 or abs(k - ek) > 2: raise ValueError(f"de hoeken van het beeld kloppen niet met de projectie: {seen}")
    out = []; start = None
    for i in range(STEPS):
        q = f[f"image{i + 1}"]; t = when(q.attrs["image_datetime_valid"]); start = t if start is None else start
        if t != start + i * 5 * MINUTE: raise ValueError(f"beeld {i + 1} heeft een andere tijd dan verwacht")
        h = q["calibration"].attrs; m = re.fullmatch(r"\s*GEO\s*=\s*([-+.\dE]+)\s*\*\s*PV\s*\+\s*([-+.\dE]+)\s*", text(h["calibration_formulas"]).upper())
        if not m: raise ValueError(f"omrekening niet te lezen: {text(h['calibration_formulas'])[:60]}")
        z = q["image_data"]
        if tuple(z.shape) != (ny, nx): raise ValueError(f"beeld is {z.shape}, niet {ny} x {nx}")
        u = text(q.attrs.get("image_geo_parameter", "")).upper()
        if "REFLECT" in u or "DBZ" in u: raise ValueError(f"dit is geen regen maar {u}")
        # Per 5 minuten in het bestand; keer 12 is per uur.
        out.append((z[()], float(m[1]) * 12, float(m[2]) * 12, {int(num(h[k])) for k in ("calibration_missing_data", "calibration_out_of_image") if k in h}))
    if not now - OLD <= start <= now + 10 * MINUTE: raise ValueError(f"radarbeeld is {(now - start) / MINUTE:.0f} minuten oud")
    return start, out, cell, nx, ny

def code(v):
    if v < .05: return 0
    return min(254, max(1, round(20 * math.sqrt(v))))

def make(f, now):
    start, img, cell, nx, ny = read(f, now); tiles = {}; seen = known = 0
    for r in range(ROWS):
        for c in range(COLS):
            la, lo = SOUTH + r * TLAT, WEST + c * TLON; at = []
            for j in range(N + 1):
                for i in range(N + 1):
                    y, x = cell(la + j * TLAT / N, lo + i * TLON / N); y, x = math.floor(y), math.floor(x); at.append((y, x) if 0 <= y < ny and 0 <= x < nx else None)
            b = bytearray()
            for z, k, d, none in img:
                known_codes = {}
                for p in at:
                    seen += 1; v = None if p is None else int(z[p])
                    if v is None or v in none: b.append(255); continue
                    known += 1
                    if v not in known_codes:
                        mm = v * k + d
                        if not -.01 <= mm <= 1000: raise ValueError(f"onmogelijke regen: {mm:.1f} mm per uur")
                        known_codes[v] = code(mm)
                    b.append(known_codes[v])
            tiles[f"regen-{r}-{c}"] = {"start": start, "bron": "KNMI, CC BY 4.0", "lat": la, "lon": lo, "dlat": TLAT / N, "dlon": TLON / N, "n": N + 1, "beelden": STEPS, "b": base64.b64encode(bytes(b)).decode()}
    if known < .9 * seen: raise ValueError(f"maar {100 * known // seen} procent van het beeld is bekend")
    return {"opgehaald": now, "start": start, "rijen": ROWS, "kolommen": COLS, "zuid": SOUTH, "west": WEST, "hoog": TLAT, "breed": TLON, "bron": "KNMI, CC BY 4.0"}, tiles

def fetch(now):
    key = os.environ.get("KNMI_SLEUTEL", "").strip()
    if not key: raise ValueError("geen sleutel van het KNMI")
    import h5py
    from waarschuwing import ask
    l = [f for f in ask(BASE + "?maxKeys=10&orderBy=lastModified&sorting=desc", key)["files"] if f["filename"].endswith(".h5")]
    if not l: raise ValueError("geen radarbestand bij het KNMI")
    name = max(l, key=lambda f: f["filename"])["filename"]
    with urllib.request.urlopen(ask(f"{BASE}/{urllib.parse.quote(name, safe='')}/url", key)["temporaryDownloadUrl"], timeout=60) as r: raw = r.read()
    with h5py.File(io.BytesIO(raw), "r") as f:
        try: return *make(f, now), name
        # De indeling staat nergens beschreven; zo is in de melding te zien wat er wel in zit.
        except KeyError as e: raise ValueError(f"{e}; erin zit {', '.join(list(f)[:8])}; {', '.join(list(f['geographic'].attrs)[:12]) if 'geographic' in f else ''}")
