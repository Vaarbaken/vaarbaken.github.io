# Scheepsdienst

Geeft de app en het Windows-programma de schepen in een stuk kaart, los van waar ze vandaan komen. Draait gratis bij Cloudflare.

`GET /v1/schepen?vak=zuid,west,noord,oost` (graden, hooguit 2 bij 3)

| Veld | Betekenis |
|---|---|
| `versie` | Versie van deze indeling. Een nieuw veld erbij mag; verdwijnt of verandert er een, dan komt er `/v2/` naast |
| `opgehaald` | Wanneer de server de bron voor het laatst las (milliseconden sinds 1970) |
| `bronnen` | Per bron de verplichte vermelding en de licentie |
| `schepen` | `mmsi`, `naam`, `lat`, `lon`, `op` (tijd van de positie), `knopen` en `koers` (null: onbekend), `soort` (AIS-nummer), `lengte`, `breedte` (meter, 0: onbekend), `bestemming`, `vlag`, `bron` |

Lukt het niet, dan staat er een `fout` met code 400, 404 of 503. Posities ouder dan vijf minuten na een storing geeft de dienst niet meer.
