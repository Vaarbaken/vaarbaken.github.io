// Scheepsdienst van Vaarbaken bij Cloudflare. Haalt de schepen hooguit eens per halve minuut op bij de bron, voor alle gebruikers samen,
// en geeft ze door in onze eigen indeling (zie LEESMIJ.md). Een andere bron? Dan verandert alleen het deel "de bron".

// ---- de bron: Open Waters AIS
const BRON = "https://ais.openwaters.io/v1/vessels?max_age=30m&bbox=50.6,2.4,55.8,7.4";
const WIE = "Vaarbaken-server/1.0 (https://vaarbaken.github.io/)";
const VRIJWILLIGERS = "Open Waters AIS volunteer database, Open Database License (ODbL) 1.0, https://opendatacommons.org/licenses/odbl/1-0/";
// AISHub verbiedt doorgeven vanaf 1 januari 2027; van aisstream zijn geen voorwaarden bekend.
const AISHUB_TOT = Date.parse("2027-01-01T00:00:00+01:00");
const soortBron = (s) => String(s || "").split(":")[0];
const mag = (s, nu) => s !== "" && s !== "aisstream" && (s !== "aishub" || nu < AISHUB_TOT);

const tekst = (s) => String(s ?? "").replace(/@/g, " ").replace(/\s+/g, " ").trim();
const getal = (v, tot) => (typeof v === "number" && v >= 0 && v < tot ? v : null);

export function vertaal(bron, nu) {
  const schepen = [], gebruikt = new Set();
  for (const f of bron.features) {
    const p = f.properties || {}, c = f.geometry?.coordinates, s = soortBron(p.source), op = Date.parse(p.position_at);
    if ((p.kind ?? "vessel") !== "vessel" || !c || !Number.isFinite(c[0]) || !Number.isFinite(c[1]) || !op || !mag(s, nu)) continue;
    gebruikt.add(s);
    schepen.push({
      mmsi: p.mmsi ?? f.id, naam: tekst(p.name), lat: +c[1].toFixed(5), lon: +c[0].toFixed(5), op,
      knopen: getal(p.sog, 102), koers: getal(p.cog, 360) ?? getal(p.heading, 360),
      soort: p.type ?? 0, lengte: p.length ?? 0, breedte: p.beam ?? 0, bestemming: tekst(p.destination), vlag: p.flag ?? "", bron: s,
    });
  }
  const bronnen = {};
  for (const s of gebruikt) bronnen[s] = { vermelding: bron.attribution?.[s] ?? "Open Waters AIS (https://openwaters.io/ais/)", licentie: ["station", "udp", "mmsi", "peer"].includes(s) ? VRIJWILLIGERS : null };
  return { schepen, bronnen };
}

// ---- onze eigen kant
const VERS = 30_000, TE_OUD = 300_000;
const antwoord = (o, code = 200) => new Response(JSON.stringify(o), { status: code, headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" } });

export function vak(url) {
  const v = (url.searchParams.get("vak") ?? "").split(",").map((x) => (x.trim() === "" ? NaN : Number(x)));
  if (v.length !== 4 || !v.every(Number.isFinite)) return null;
  const [zuid, west, noord, oost] = v;
  return noord > zuid && oost > west && noord - zuid <= 2 && oost - west <= 3 ? v : null;
}

/** Er is er precies een van, zodat alle gebruikers dezelfde schepen delen. Bewaart niets op schijf en legt niets vast over wie iets vraagt. */
export class Schepen {
  constructor() { this.stand = null; this.op = 0; this.wacht = 0; this.bezig = null; }
  async haal() {
    const r = await fetch(BRON, { headers: { "User-Agent": WIE, Accept: "application/json" }, signal: AbortSignal.timeout(20_000) });
    if (!r.ok) { this.wacht = Date.now() + (r.status === 429 ? 60_000 : 20_000); throw new Error("bron gaf code " + r.status); }
    this.stand = vertaal(await r.json(), Date.now()); this.op = Date.now();
  }
  async fetch(request) {
    const v = vak(new URL(request.url)), nu = Date.now();
    if (!v) return antwoord({ versie: 1, fout: "vak hoort zuid,west,noord,oost te zijn, hooguit 2 bij 3 graden" }, 400);
    if (nu - this.op > VERS && (nu >= this.wacht || this.bezig)) {
      this.bezig ??= this.haal().catch((e) => { this.wacht = Math.max(this.wacht, Date.now() + 20_000); console.log(String(e)); }).finally(() => { this.bezig = null; });
      await this.bezig;
    }
    if (!this.stand || Date.now() - this.op > TE_OUD) return antwoord({ versie: 1, fout: "de schepen zijn nu niet op te halen" }, 503);
    const [zuid, west, noord, oost] = v;
    const schepen = this.stand.schepen.filter((s) => s.lat >= zuid && s.lat <= noord && s.lon >= west && s.lon <= oost && mag(s.bron, Date.now()));
    const bronnen = {}; for (const s of schepen) bronnen[s.bron] ??= this.stand.bronnen[s.bron];
    return antwoord({ versie: 1, opgehaald: this.op, bronnen, schepen });
  }
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method !== "GET") return antwoord({ versie: 1, fout: "alleen opvragen kan" }, 405);
    if (url.pathname !== "/v1/schepen") return antwoord({ versie: 1, fout: "onbekend adres" }, 404);
    if (!vak(url)) return antwoord({ versie: 1, fout: "vak hoort zuid,west,noord,oost te zijn, hooguit 2 bij 3 graden" }, 400);
    return env.SCHEPEN.get(env.SCHEPEN.idFromName("nederland"), { locationHint: "weur" }).fetch(request);
  },
};
