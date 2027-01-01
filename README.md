# Vaarbaken

Website van Vaarbaken en het programma dat de open gegevens voor de app ophaalt: getij, waterstanden op de rivieren, stremmingen, vaarwegen, spoorbruggen, tonnen, windverwachting, gemeten wind, windwaarschuwingen en regen voor de komende 2 uur.

- `haal.py` haalt de gegevens op en controleert ze. Lukt een bron niet, dan blijven de vorige goede gegevens staan.
- `proef.py` controleert dat zonder internet.
- `dieptes/` rekent uit hoe diep de vaarwegen zijn en kijkt elke dag of er nieuwe metingen zijn (`.github/workflows/dieptes.yml`). Ziet de uitkomst er vreemd uit, dan blijft het vorige bestand staan.
- `website/` is de site zelf.
- `.github/workflows/gegevens.yml` haalt de gegevens elke tien minuten op.

Bronnen: Rijkswaterstaat, Provincie Fryslân, ProRail, KNMI en OpenStreetMap-bijdragers. Niet als enige bron voor navigatie gebruiken.

© 2026 Vaarbaken, alle rechten voorbehouden (zie `LICENSE`). Voor de gegevens van de bronnen gelden hun eigen voorwaarden.
