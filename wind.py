"""Windverwachting van het KNMI (HARMONIE-AROME Cy43, P1), CC BY 4.0. Bron vermelden: KNMI, door ons bewerkt.
Het KNMI geeft een tar met per uur een GRIB-bestand (editie 1). Hieruit: wind (33, 34) en vlagen (162, 163) op 10 m hoogte, voor Nederland, elk tweede roosterpunt (ongeveer 4 km).
Uitvoer: drie blokken bytes [uur][zuid naar noord][west naar oost]: snelheid en vlagen in stappen van 0,2 m/s, daartussen de richting waar de wind vandaan komt in 1/256 cirkel; 255 is onbekend.
Daarnaast "t": de temperatuur op 2 m in halve graden vanaf -50 °C, zelfde volgorde. Die mag ontbreken: dan gaat de wind gewoon door.
Alles wat niet klopt met de verwachte indeling is een fout: dan blijft de vorige verwachting staan."""
import base64, json, math, os, struct, tarfile, urllib.parse, urllib.request
from datetime import datetime, timezone

BASE = "https://api.dataplatform.knmi.nl/open-data/v1/datasets/harmonie_arome_cy43_p1/versions/1.0/files"
BOX = (50.7, 53.75, 3.1, 7.35); STEP = 2; HOUR = 3_600_000; AHEAD = 51; LEAST = 40
WANT = {(33, 105, 10): "u", (34, 105, 10): "v", (162, 105, 10): "gu", (163, 105, 10): "gv"}; WARM = (11, 105, 2)

def ibm(b):
    a = struct.unpack(">I", b)[0]; return (-1 if a >> 31 else 1) * (a & 0xFFFFFF) / 16777216 * 16.0 ** ((a >> 24 & 127) - 64)
def sign(b): n = int.from_bytes(b, "big"); top = 1 << (8 * len(b) - 1); return -(n - top) if n >= top else n

def messages(b):
    i = b.find(b"GRIB")
    while i >= 0 and i + 8 <= len(b):
        n = int.from_bytes(b[i + 4:i + 7], "big")
        if b[i + 7] != 1 or b[i + n - 4:i + n] != b"7777": raise ValueError("geen goed GRIB-bericht")
        yield b[i:i + n]; i = b.find(b"GRIB", i + n)

def head(m):
    """Wat staat er in dit bericht: (code, laagsoort, laag), begin van de berekening en het uur waarvoor het geldt."""
    p = m[8:]; year = (p[24] - 1) * 100 + p[12]; run = datetime(year, p[13], p[14], p[15], p[16], tzinfo=timezone.utc)
    if p[17] != 1: raise ValueError("tijd niet in uren")
    return (p[8], p[9], int.from_bytes(p[10:12], "big")), int(run.timestamp() * 1000), p[19] if p[20] in (2, 3, 4, 5) else p[18]

def grid(m):
    """Het rooster en een functie die de waarde op rij j (van zuid) en kolom i (van west) geeft."""
    p = m[8:]; n = int.from_bytes(p[:3], "big"); flag = p[7]; dec = sign(p[26:28])
    if not flag & 128: raise ValueError("bericht zonder rooster")
    g = p[n:]; o = n + int.from_bytes(g[:3], "big")
    # Soort 0 is een gewoon rooster, niet gedraaid: langs het rooster is dan hetzelfde als naar het oosten en noorden. Een gedraaid rooster (10) komt hier niet door.
    if g[5] != 0: raise ValueError(f"ander soort rooster {g[5]}")
    nx, ny = struct.unpack(">HH", g[6:10]); la1, lo1, la2, lo2 = (sign(g[k:k + 3]) / 1000 for k in (10, 13, 17, 20)); scan = g[27]
    if scan & 128 or scan & 32: raise ValueError(f"onbekende volgorde {scan}")
    up = bool(scan & 64)
    if (la2 > la1) != up or lo2 <= lo1: raise ValueError(f"volgorde {scan} klopt niet met de hoekpunten {la1} {lo1} {la2} {lo2}")
    if flag & 64:
        # Een kaart van gaten mag, zolang er geen gat in zit.
        k = int.from_bytes(p[o:o + 3], "big"); q = p[o + 6:o + 6 + (nx * ny + 7) // 8]
        if p[o + 4:o + 6] != b"\0\0" or int.from_bytes(q, "big") >> -(nx * ny) % 8 != (1 << nx * ny) - 1: raise ValueError("rooster met gaten")
        o += k
    d = p[o:]; size = int.from_bytes(d[:3], "big"); kind = d[3] >> 4
    if kind & 0b1100: raise ValueError(f"andere inpakking {kind}")
    scale = 2.0 ** sign(d[4:6]) / 10.0 ** dec; ref = ibm(d[6:10]) / 10.0 ** dec; bits = d[10]
    if bits and 11 + (nx * ny * bits + 7) // 8 > size: raise ValueError("bericht is te kort")
    def at(j, i):
        if not bits: return ref
        q = ((j if up else ny - 1 - j) * nx + i) * bits; a = 11 + (q >> 3); e = 11 + (q + bits + 7 >> 3)
        return ref + (int.from_bytes(d[a:e], "big") >> (e - 11) * 8 - q - bits & (1 << bits) - 1) * scale
    return (nx, ny, min(la1, la2), lo1, abs(la2 - la1) / (ny - 1), (lo2 - lo1) / (nx - 1)), at

def field(b, now):
    """Een uur: (begin, uur, rooster, snelheid, richting, vlagen), of None als dat uur niet nodig is."""
    got = {}; run = hour = None
    for m in messages(b):
        k, r, h = head(m); n = WANT.get(k) or ("t" if k == WARM else None)
        if not n: continue
        if run is None:
            run, hour = r, h; t = run + hour * HOUR
            if t < now - HOUR or t > now + AHEAD * HOUR: return None
        if (r, h) != (run, hour): raise ValueError("tijden in een bestand verschillen")
        if n == "t":
            # Twee keer temperatuur: dan is niet te zeggen welke goed is.
            try: got[n] = None if n in got else grid(m)
            except (ValueError, IndexError, struct.error): got[n] = None
            continue
        if n in got: raise ValueError("dubbele gegevens")
        got[n] = grid(m)
    warm = got.pop("t", None)
    if run is None: raise ValueError("geen wind in het bestand")
    if len(got) != 4: raise ValueError(f"wind of vlagen ontbreken, wel {sorted(got)}")
    gs = {g for g, _ in got.values()}
    if len(gs) != 1: raise ValueError("roosters verschillen")
    shape = gs.pop(); nx, ny, la, lo, dy, dx = shape
    j0, i0 = math.floor((BOX[0] - la) / dy), math.floor((BOX[2] - lo) / dx); js = range(j0, math.ceil((BOX[1] - la) / dy) + STEP, STEP); is_ = range(i0, math.ceil((BOX[3] - lo) / dx) + STEP, STEP)
    if j0 < 0 or i0 < 0 or js[-1] >= ny or is_[-1] >= nx: raise ValueError(f"Nederland valt buiten het rooster {la} {lo} {dy} {dx} {ny} {nx}")
    u, v, gu, gv = (got[k][1] for k in ("u", "v", "gu", "gv")); s, r, g = bytearray(), bytearray(), bytearray()
    for j in js:
        for i in is_:
            a, b_ = u(j, i), v(j, i); f = math.hypot(a, b_); w = math.hypot(gu(j, i), gv(j, i))
            if f > 50 or w > 90: raise ValueError("onmogelijke wind")
            s.append(round(f * 5)); g.append(min(254, round(max(w, f) * 5))); r.append(round((math.degrees(math.atan2(a, b_)) + 180) % 360 / 360 * 256) & 255)
    c = None
    if warm and warm[0] == shape:
        c = [warm[1](j, i) - 273.15 for j in js for i in is_]; c = bytes(round((x + 50) * 2) for x in c) if -40 <= min(c) and max(c) <= 48 and max(c) > min(c) else None
    return run, hour, (round(la + j0 * dy, 5), round(lo + i0 * dx, 5), round(dy * STEP, 6), round(dx * STEP, 6), len(js), len(is_)), bytes(s), bytes(r), bytes(g), c

def make(files, now):
    h = {}; run = shape = None
    for b in files:
        f = field(b, now)
        if f is None: continue
        if run is None: run, shape = f[0], f[2]
        if (f[0], f[2]) != (run, shape): raise ValueError("uren horen niet bij elkaar")
        h[f[1]] = f[3:]
    if len(h) < LEAST or max(h) - min(h) + 1 != len(h): raise ValueError(f"maar {len(h)} uren, of een gat ertussen")
    if not now - 24 * HOUR < run <= now: raise ValueError("berekening is niet van vandaag")
    k = sorted(h); raw = b"".join(h[x][p] for p in range(3) for x in k); sp = sorted(raw[:len(raw) // 3])
    # Overal bijna windstil of overal precies gelijk is geen verwachting maar een fout.
    if sp[-1] == sp[0] or sp[-1] < 5: raise ValueError("wind is overal gelijk")
    return {"run": run, "start": run + k[0] * HOUR, "hours": len(k), "lat": shape[0], "lon": shape[1], "dlat": shape[2], "dlon": shape[3], "ny": shape[4], "nx": shape[5], "bron": "KNMI HARMONIE-AROME Cy43, CC BY 4.0, bewerkt", "b": base64.b64encode(raw).decode(), **({"t": base64.b64encode(b"".join(h[x][3] for x in k)).decode()} if all(h[x][3] for x in k) else {})}

def ask(url, key):
    # De sleutel gaat alleen naar het KNMI en komt nooit in een melding of bestand.
    with urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": key, "User-Agent": "Mozilla/5.0 (compatible; data-fetch)"}), timeout=60) as r: return json.loads(r.read())

def fetch(now):
    key = os.environ.get("KNMI_SLEUTEL", "").strip()
    if not key: raise ValueError("geen sleutel van het KNMI")
    l = [f for f in ask(BASE + "?maxKeys=5&orderBy=lastModified&sorting=desc", key)["files"] if f["filename"].endswith(".tar")]
    if not l: raise ValueError("geen bestanden bij het KNMI")
    name = max(l, key=lambda f: f["lastModified"])["filename"]
    with urllib.request.urlopen(ask(f"{BASE}/{urllib.parse.quote(name, safe='')}/url", key)["temporaryDownloadUrl"], timeout=120) as r, tarfile.open(fileobj=r, mode="r|") as t:
        return make((t.extractfile(m).read() for m in t if m.isfile()), now), name
