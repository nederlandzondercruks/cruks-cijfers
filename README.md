# Hoeveel mensen staan in Cruks? De cijfers die de Kansspelautoriteit zelf noemde

Een tabel van [onlinecasinozondercruks.io](https://onlinecasinozondercruks.io/cruks-cijfers/), waar de reeks ook als gewone pagina met grafiek staat.

Cruks is het register waarmee je jezelf (of een ander, via een verzoek) uitsluit van risicovolle kansspelen. De Kansspelautoriteit
(KSA) beheert het en noemt het aantal inschrijvingen af en toe in nieuwsberichten, jaarverslagen en monitoringsrapportages. Er is
geen vaste reeks. Deze repository legt de losse cijfers achter elkaar: per cijfer de peildatum, het getal zoals de KSA het
schrijft, en de plek waar wij het lazen.

## Wat staat waar

| Pad | Inhoud |
|---|---|
| `data/cijfers.json` | Eén rij per gepubliceerd cijfer, oudste eerst. |
| `data/cijfers.csv` | Dezelfde rijen als CSV. |
| `data/status.json` | Uitkomst van de laatste controle van de bronnen. |
| `scripts/bijwerken.py` | Valideert de reeks en kijkt of de bronnen nog bestaan en nog zeggen wat wij noteerden. |

## Hoe een rij te lezen

- `aantal` is het getal zelf en `omschrijving` het woord erbij: `precies`, `ruim`, `meer dan`, `bijna` of `ongeveer`. "Ruim 36.000"
  staat dus als 36000 met `ruim`, nooit als een exact aantal.
- `peildatum` en `nauwkeurigheid`: de dag, de maand, of het begin of eind van een jaar. Noemt een bericht geen eigen datum, dan is
  de publicatiedag de peildatum en staat dat in `opmerking`.
- `eenheid`: de KSA schrijft soms "inschrijvingen", soms "registraties" en soms "mensen". Wij nemen het woord over. Eén persoon kan
  meer dan eens zijn ingeschreven, dus de eenheden zijn niet precies gelijk.
- `bron_url` is de pagina van de KSA; bij een rapport staat in `pdf_url` het bestand zelf. De pdf's lezen wij niet
  automatisch: de controle kijkt of de pagina nog bestaat en het bestand nog linkt.

## Wat de reeks niet is

Een lijst van alle inschrijvingen op een dag, of een telling van wie er op dit moment in staat. De rijen laten zien wat de KSA
publiceerde, met de gaten die daarbij horen. Tussen twee cijfers weten we niets. In voetnoten van de rapporten staan soms extra
getallen (aandeel jongvolwassenen, uitschrijvingen); die staan alleen in `opmerking`.

Het rapport van voorjaar 2026 laat de KSA in haar `robots.txt` buiten bereik; dat is dus niet gelezen en staat er niet in.

## Bijwerken

Een nieuw cijfer leest een mens uit het rapport; hij voegt de rij toe met bron en een controlezin.

```
python -I scripts/bijwerken.py --valideer       # opbouw controleren
python -I scripts/bijwerken.py --controleer     # bronnen lezen, schrijft data/status.json
python -I scripts/bijwerken.py --controleer --zoek-nieuw   # ook nieuwe KSA-berichten over Cruks melden (neemt nooit een cijfer over)
python -I scripts/bijwerken.py --csv            # CSV opnieuw maken
```

Twee keer per jaar kijken we naar het nieuwe monitoringsrapport. Standaardbibliotheek van Python 3, hoogstens één verzoek per
seconde, eigen User-Agent. Tests: `python -m unittest discover -s tests`.

## Licentie

Gegevens en tekst [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), code MIT. Vermeld "onlinecasinozondercruks.io, naar
publicaties van de Kansspelautoriteit". Fout gezien? Open een issue.
