// Verstuurt het bericht via een doorstuurdienst. Het adres van de ontvanger staat alleen bij die dienst, niet hier.
const ADRES = 'https://forminit.com/f/5n2l3ubktte';
// De dienst wil losse blokken: de afzender en daarna de tekstvelden die zijn ingevuld.
const inhoud = v => ({ blocks: [
  ...(v.email ? [{ type: 'sender', properties: { email: v.email } }] : []),
  ...['soort', 'bericht', 'plek', 'toestel'].filter(k => v[k]).map(k => ({ type: 'text', name: k, value: v[k] })),
] });
{
  const $ = id => document.getElementById(id), f = $('f');
  const zeg = (t, veld) => { $('melding').textContent = t; $('melding').className = 'fout'; if (veld) { veld.setAttribute('aria-invalid', 'true'); veld.focus(); } };
  // Van de knop bij iPhone en iPad: het bericht staat al klaar.
  if (new URLSearchParams(location.search).has('ios')) {
    document.querySelector('h1').textContent = 'Vaarbaken op iPhone of iPad'; $('toestel').value = 'iPhone of iPad';
    $('bericht').value = 'Ik wil Vaarbaken graag op mijn iPhone of iPad gebruiken.';
    document.querySelector('main p').textContent = 'Je bericht staat klaar. Vul je e-mailadres in als je het wilt horen zodra deze versie er komt, en klik op Versturen.';
  }
  f.addEventListener('input', e => { e.target.removeAttribute('aria-invalid'); $('melding').textContent = ''; });
  f.addEventListener('submit', async e => {
    e.preventDefault(); const v = Object.fromEntries(new FormData(f));
    for (const k in v) v[k] = v[k].trim();
    if (!v.bericht) return zeg('Schrijf eerst je bericht.', $('bericht'));
    if (v.email && !$('email').checkValidity()) return zeg('Dit e-mailadres klopt niet. Verbeter het of laat het leeg.', $('email'));
    if (!ADRES) return zeg('Versturen kan nog niet. Probeer het binnenkort nog eens.');
    if (v.website) return klaar(); // alleen automatische inzenders vullen dit in
    const b = $('stuur'); b.disabled = true; b.textContent = 'Bezig met versturen…';
    try {
      const r = await fetch(ADRES, { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify(inhoud(v)), signal: AbortSignal.timeout(20000) });
      if (!r.ok) throw r.status;
      klaar();
    } catch (x) { zeg(x === 429 ? 'Er zijn nu te veel berichten. Probeer het later nog eens; je tekst blijft staan.' : 'Versturen is niet gelukt. Controleer je internet en probeer het nog eens; je tekst blijft staan.'); }
    b.disabled = false; b.textContent = 'Versturen';
  });
  function klaar() { location.replace('bedankt.html'); }
}
