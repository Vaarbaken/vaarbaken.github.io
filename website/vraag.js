// Telt de downloads en stelt na een klik op downloaden een vrijwillige vraag. De download zelf wacht nergens op.
{
  const DOEL = 'https://forminit.com/f/5n2l3ubktte', VANAF = 100, EIGEN = 5; // EIGEN: onze eigen downloads van voor de teller
  const $ = id => document.getElementById(id), kaart = $('vraagkaart'), f = $('vraagform');
  fetch('https://api.github.com/repos/Vaarbaken/vaarbaken.github.io/releases?per_page=100').then(r => r.ok ? r.json() : []).then(l => {
    const n = l.flatMap(r => r.assets).filter(a => /\.(apk|msi)$/.test(a.name)).reduce((s, a) => s + a.download_count, 0) - EIGEN;
    if (n >= VANAF) { $('aantal').textContent = n.toLocaleString('nl-NL'); $('teller').hidden = false; }
  }).catch(() => {});
  const klaar = () => { try { return localStorage.getItem('gevraagd'); } catch { return null; } };
  const onthoud = () => { try { localStorage.setItem('gevraagd', '1'); } catch { } };
  let toestel = '';
  for (const a of document.querySelectorAll('#halen .haal a.knop')) a.addEventListener('click', () => {
    toestel = a.href.endsWith('.msi') ? 'Windows' : 'Android';
    if (klaar()) return;
    kaart.hidden = false; kaart.scrollIntoView({ block: 'nearest' });
  });
  const zeg = t => { $('vraagmelding').textContent = t; };
  $('neevraag').addEventListener('click', () => { onthoud(); kaart.hidden = true; });
  f.addEventListener('submit', async e => {
    e.preventDefault(); const d = new FormData(f), doel = d.getAll('doel'), mist = d.get('mist').trim(), mail = d.get('email').trim();
    if (!doel.length && !mist) return zeg('Kies eerst waarvoor je Vaarbaken gaat gebruiken.');
    if (mail && !$('vraagmail').checkValidity()) return zeg('Dit e-mailadres klopt niet. Verbeter het of laat het leeg.');
    const knop = $('stuurvraag'); knop.disabled = true; zeg('');
    const bericht = `Waarvoor: ${doel.join(', ') || 'niet ingevuld'}\nMist nu: ${mist || 'niet ingevuld'}`;
    const blocks = [...(mail ? [{ type: 'sender', properties: { email: mail } }] : []), ...[['soort', 'Download'], ['bericht', bericht], ['toestel', toestel]].map(([name, value]) => ({ type: 'text', name, value }))];
    try {
      if (!d.get('website')) { const r = await fetch(DOEL, { method: 'POST', headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify({ blocks }), signal: AbortSignal.timeout(20000) }); if (!r.ok) throw r.status; }
      onthoud(); f.hidden = true; $('vraagdank').hidden = false;
    } catch { zeg('Versturen is niet gelukt. Controleer je internet en probeer het nog eens. Het downloaden gaat gewoon door.'); }
    knop.disabled = false;
  });
}
