"""Toetst regen.py met een nagemaakt radarbestand. Gebruik: python toets_regen.py"""
import base64, copy, math, time
import regen as R
NOW = int(time.time() * 1000) // 300_000 * 300_000; P = "+proj=stere +lat_0=90 +lon_0=0.0 +lat_ts=60.0 +a=6378.137 +b=6356.752 +x_0=0 +y_0=0"
MON = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
def stamp(t): g = time.gmtime(t / 1000); return f"{g.tm_mday:02}-{MON[g.tm_mon - 1]}-{g.tm_year};{g.tm_hour:02}:{g.tm_min:02}:{g.tm_sec:02}.000".encode()
class Node(dict):
    def __init__(s, attrs=None, **k): super().__init__(**k); s.attrs = attrs or {}
    def __getitem__(s, k): h, _, t = k.partition("/"); v = super().__getitem__(h); return v[t] if t else v
class Img:
    def __init__(s, f, ny=765, nx=700): s.f = f; s.shape = (ny, nx)
    def __getitem__(s, k): return s if k == () else s.f(*k)
def file(rain, start=NOW, formula=b"GEO = 0.010000 * PV + 0.000000"):
    f = Node(geographic=Node({"geo_number_columns": 700, "geo_number_rows": 765, "geo_pixel_size_x": 1.0, "geo_pixel_size_y": -1.0, "geo_column_offset": 0.0, "geo_row_offset": 3649.98,
        "geo_product_corners": [0.0, 49.362064, 0.0, 55.973602, 10.856453, 55.388973, 9.0093, 48.895303]}, map_projection=Node({"projection_proj4_params": P.encode()})))
    for i in range(25): f[f"image{i + 1}"] = Node({"image_datetime_valid": stamp(start + i * 300_000)}, image_data=Img(lambda y, x, i=i: rain(i, y, x)), calibration=Node({"calibration_formulas": formula, "calibration_missing_data": 65535, "calibration_out_of_image": 65535}))
    return f
def at(tiles, lat, lon, i):
    r, c = int((lat - R.SOUTH) / R.TLAT), int((lon - R.WEST) / R.TLON); t = tiles[f"regen-{r}-{c}"]; n = t["n"]; b = base64.b64decode(t["b"]); return b[(i * n + round((lat - t["lat"]) / t["dlat"])) * n + round((lon - t["lon"]) / t["dlon"])]
def fails(f):
    try: R.make(f, NOW)
    except (ValueError, KeyError): return
    raise SystemExit("dit had een fout moeten zijn")
def proef():
    # De hoeken zoals het KNMI ze voor dit beeld geeft, liggen op de hoeken van het rooster.
    go = R.stereo(P)
    for lon, lat, x, y in ((0, 49.362064, 0, -4415), (0, 55.973602, 0, -3650), (10.856453, 55.388973, 700, -3650), (9.0093, 48.895303, 700, -4415)):
        a, b = go(lat, lon); assert abs(a - x) < .2 and abs(b - y) < .2, (lon, lat, a, b)
    # Een bui van 10 km bij Nes die elke 5 minuten 2 km naar het oosten schuift: 1 mm per 5 minuten is 12 mm per uur.
    _, _, cell, _, _ = R.read(file(lambda i, y, x: 0), NOW); cy, cx = cell(53.43, 5.77)
    d, t = R.make(file(lambda i, y, x: 100 if math.hypot(y - cy, x - cx - 2 * i) < 5 else 0), NOW); assert d["start"] == NOW and len(t) == 42
    assert at(t, 53.43, 5.77, 0) == round(20 * math.sqrt(12)) and at(t, 53.43, 5.77, 12) == 0 and at(t, 53.43, 5.77 + 24 / 66.3, 12) > 0 and at(t, 52.37, 5.07, 0) == 0
    # Onbekend is geen droog weer.
    _, t = R.make(file(lambda i, y, x: 65535 if math.hypot(y - cy, x - cx) < 5 else 0), NOW); assert at(t, 53.43, 5.77, 0) == 255
    fails(file(lambda i, y, x: 65535)); fails(file(lambda i, y, x: 0, NOW - 31 * 60_000)); fails(file(lambda i, y, x: 0, NOW + 11 * 60_000)); fails(file(lambda i, y, x: 60000)); fails(file(lambda i, y, x: 0, formula=b"GEO = LOG(PV)"))
    f = file(lambda i, y, x: 0); f["image7"].attrs["image_datetime_valid"] = stamp(NOW); fails(f)
    f = file(lambda i, y, x: 0); f["geographic"].attrs["geo_row_offset"] = 3600.0; fails(f)
    f = file(lambda i, y, x: 0); del f["image25"]; fails(f)
    f = file(lambda i, y, x: 0); f["image3"]["image_data"] = Img(lambda y, x: 0, 700, 765); fails(f)
    assert [R.code(v) for v in (0, .04, .06, 1, 1000)] == [0, 0, 5, 20, 254]
if __name__ == "__main__": t = time.time(); proef(); print(f"regen: goed, {time.time() - t:.0f} s")
