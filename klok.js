// Tijdklok bij Cloudflare: start elke 10 minuten het ophalen van de gegevens bij GitHub.
// De sleutel staat alleen bij Cloudflare, als geheim met de naam GITHUB_SLEUTEL. Nooit hier invullen.
const START = "https://api.github.com/repos/Vaarbaken/vaarbaken.github.io/actions/workflows/gegevens.yml/dispatches";

export default {
  async scheduled(controller, env) {
    if (!env.GITHUB_SLEUTEL) throw new Error("GITHUB_SLEUTEL ontbreekt");
    const r = await fetch(START, {
      method: "POST",
      headers: {
        "Authorization": "Bearer " + env.GITHUB_SLEUTEL,
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "Vaarbaken-klok",
      },
      body: JSON.stringify({ ref: "main" }),
    });
    // Een fout is zo te zien bij Cloudflare.
    if (!r.ok) throw new Error("GitHub gaf code " + r.status);
    console.log("Ophalen gestart");
  },
};
