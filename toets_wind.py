"""Zonder internet: maakt zelf GRIB-berichten en kijkt of wind.py de juiste wind eruit haalt."""
import base64, math, struct, wind
from datetime import datetime, timezone
NX, NY, LA, LO, DY, DX = 391, 390, 49.0, 0.0, .018, .029
def n3(v): return (abs(v) | (0x800000 if v < 0 else 0)).to_bytes(3, "big")
def n2(v): return (abs(v) | (0x8000 if v < 0 else 0)).to_bytes(2, "big")
def ibm(v):
    if v == 0: return bytes(4)
    s = 128 if v < 0 else 0; v = abs(v); e = 64
    while v >= 1: v /= 16; e += 1
    while v < 1 / 16: v *= 16; e -= 1
    return bytes([s | e]) + int(v * 16777216).to_bytes(3, "big")
def grib(code, f, run, hour, tri=0, bits=12, up=True, comp=0, level=10):
    vals = [f(LA + j * DY, LO + i * DX) for j in (range(NY) if up else range(NY - 1, -1, -1)) for i in range(NX)]
    lo = min(vals); e = -6; raw = int(''.join(format(round((x - lo) * 64), f'0{bits}b') for x in vals), 2)
    pad = -len(vals) * bits % 8; body = (raw << pad).to_bytes((len(vals) * bits + pad) // 8, "big"); r = datetime.fromtimestamp(run / 1000, timezone.utc)
    pds = (28).to_bytes(3, "big") + bytes([253, 99, 1, 255, 128, code, 105]) + level.to_bytes(2, "big") + bytes([r.year % 100, r.month, r.day, r.hour, 0, 1, *((hour - 1, hour) if tri == 2 else (hour, 0)), tri, 0, 0, 0, 21, 0]) + n2(0)
    a, b = round(LA * 1000), round((LA + (NY - 1) * DY) * 1000); a, b = (a, b) if up else (b, a)
    gds = (32).to_bytes(3, "big") + bytes([0, 255, 0]) + struct.pack(">HH", NX, NY) + n3(a) + n3(round(LO * 1000)) + bytes([128 | comp]) + n3(b) + n3(round((LO + (NX - 1) * DX) * 1000)) + struct.pack(">HH", 29, 18) + bytes([64 if up else 0]) + bytes(4)
    bds = (11 + len(body)).to_bytes(3, "big") + bytes([pad]) + n2(e) + ibm(lo) + bytes([bits]) + body
    m = pds + gds + bds + b"7777"; return b"GRIB" + (len(m) + 8).to_bytes(3, "big") + b"\1" + m
H = wind.HOUR; RUN = int(datetime(2026, 12, 31, 6, tzinfo=timezone.utc).timestamp() * 1000); NOW = RUN + 3 * H + 5 * 60_000
U = lambda la, lo: 3 + (lo - 5) * 2; V = lambda la, lo: 4 + (la - 52) * 3
def turned(b): k = (32).to_bytes(3, "big") + bytes([0, 255]); return b.replace(k + b"\0", k + b"\x0a")
def file(h, **k): return b"".join((grib(11, U, RUN, h), grib(33, lambda a, b: 40, RUN, h, level=100), grib(33, U, RUN, h, **k), grib(34, V, RUN, h, **k), grib(162, lambda a, b: 1.5 * U(a, b), RUN, h, 2), grib(163, lambda a, b: 1.5 * V(a, b), RUN, h, 2)))
def check(kinds=({}, {"comp": 8}, {"up": False}, {"bits": 13}, {"bits": 16})):
    for k in kinds:
        run, hour, (la, lo, dy, dx, ny, nx), s, r, g, c = wind.field(file(5, **k), NOW); assert c is None; assert (run, hour) == (RUN, 5) and len(s) == ny * nx == len(r) == len(g) and la <= 50.7 and la + (ny - 1) * dy >= 53.75 and lo <= 3.1 and lo + (nx - 1) * dx >= 7.35
        for j in range(0, ny, 9):
            for i in range(0, nx, 9):
                u, v = U(la + j * dy, lo + i * dx), V(la + j * dy, lo + i * dx); q = j * nx + i; f = math.hypot(u, v); d = (math.degrees(math.atan2(-u, -v)) + 360) % 360
                assert abs(s[q] / 5 - f) < .11 and abs(g[q] / 5 - 1.5 * f) < .12 and (f < .5 or abs((r[q] * 360 / 256 - d + 180) % 360 - 180) < 1.2), (k, j, i)
    # Wind uit het westen (u positief) heet west.
    assert wind.field(b"".join(grib(c, (lambda a, b: 5) if c in (33, 162) else (lambda a, b: 0), RUN, 5) for c in (33, 34, 162, 163)), NOW)[4][0] == 192
    assert wind.field(file(1), NOW) is None and wind.field(file(60), NOW) is None
    def bad(f, why):
        try: f()
        except (ValueError, IndexError): return
        assert False, why
    ok = file(5, comp=0); bad(lambda: wind.field(turned(ok), NOW), "gedraaid rooster"); bad(lambda: wind.field(grib(33, U, RUN, 5) + grib(34, V, RUN, 5), NOW), "geen vlagen"); bad(lambda: wind.field(ok[:-9], NOW), "afgebroken"); bad(lambda: wind.field(grib(11, U, RUN, 5), NOW), "geen wind")
    # Temperatuur in halve graden vanaf -50; ontbreekt ze, is ze dubbel of onmogelijk, dan blijft de wind gewoon goed.
    T = lambda la, lo: 270 + (la - 50) * 2 + (lo - 3); w = file(5); t = grib(11, T, RUN, 5, level=2); run, hour, (la, lo, dy, dx, ny, nx), s, r, g, c = wind.field(w + t, NOW); assert len(c) == len(s) and (s, r, g) == wind.field(w, NOW)[3:6]
    for j in range(0, ny, 9):
        for i in range(0, nx, 9): assert abs(c[j * nx + i] / 2 - 50 - (T(la + j * dy, lo + i * dx) - 273.15)) < .28, (j, i)
    for x in (t + t, grib(11, lambda a, b: a / 10, RUN, 5, level=2), turned(t), grib(11, lambda a, b: 280, RUN, 5, level=2)): assert wind.field(w + x, NOW)[3:] == (s, r, g, None)
    # Het hele bestand: gaten, een oude berekening en overal dezelfde wind worden geweigerd.
    one = wind.field; fake = lambda run, val=lambda h: 30, warm=lambda h: bytes([100 + h] * 4): (lambda b, now: (run, b, (50.7, 3.1, .036, .058, 2, 2), bytes([val(b), 25, 25, 25]), bytes(4), bytes([40] * 4), warm(b)))
    try:
        wind.field = fake(RUN); o = wind.make(range(3, 54), NOW); b = base64.b64decode(o["b"]); assert o["run"] == RUN and o["start"] == RUN + 3 * H and o["hours"] == 51 and len(b) == 3 * 51 * 4 and b[:4] == bytes([30, 25, 25, 25]) and b[-4:] == bytes([40] * 4); t = base64.b64decode(o["t"]); assert len(t) == 51 * 4 and t[:4] == bytes([103] * 4) and t[-1] == 153
        wind.field = fake(RUN, warm=lambda h: None if h == 9 else bytes(4)); assert "t" not in wind.make(range(3, 54), NOW); wind.field = fake(RUN)
        bad(lambda: wind.make([h for h in range(3, 54) if h != 20], NOW), "gat"); bad(lambda: wind.make(range(3, 30), NOW), "te kort"); bad(lambda: wind.make(range(3, 54), NOW + 30 * H), "oud"); wind.field = fake(RUN, lambda h: 25); bad(lambda: wind.make(range(3, 54), NOW), "gelijk")
    finally: wind.field = one
if __name__ == "__main__": check(); print("windtoets goed")
