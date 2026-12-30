# Vaarbaken

Website van Vaarbaken en het programma dat de open gegevens voor de app ophaalt: getij, waterstanden op de rivieren, stremmingen, vaarwegen, spoorbruggen en tonnen.

- `haal.py` haalt de gegevens op en controleert ze. Lukt een bron niet, dan blijven de vorige goede gegevens staan.
- `proef.py` controleert dat zonder internet.
- `website/` is de site zelf.
- `.github/workflows/gegevens.yml` doet dit elke tien minuten.

Bronnen: Rijkswaterstaat, Provincie Fryslân, ProRail en OpenStreetMap-bijdragers. Niet als enige bron voor navigatie gebruiken.

© 2026 Vaarbaken, alle rechten voorbehouden (zie `LICENSE`). Voor de gegevens van de bronnen gelden hun eigen voorwaarden.
