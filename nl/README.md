# Babilon-Library, Nederlands

Dezelfde bibliotheek als in de map hierboven, met het Nederlandse alfabet en een Nederlandse grammatica. Het Russische notitieboek blijft op zijn plaats.

## Het alfabet

Het alfabet is vast en geordend: 26 kleine letters, een spatie, een komma en een punt. Dat zijn 29 tekens. Een string van lengte 10 is een getal met grondtal 29, van links naar rechts, van het hoogste cijfer naar het laagste. Elke string heeft één nummer, en elk nummer heeft één string. Nummer 0 is `aaaaaaaaaa`. Het aantal adressen is

\[
29^{10} = 420\,707\,233\,300\,201.
\]

De plank met alle strings wordt niet gebouwd en niet opgeslagen. `to_index` leest één string als getal, `from_index` zet dat getal terug om in de string. Hetzelfde paar functies werkt voor lengte 30 en lengte 100. Alleen de grootte van het nummer verandert. Het grootste adres heeft 15 cijfers bij lengte 10, 44 cijfers bij lengte 30 en 147 cijfers bij lengte 100.

Letters met een accent, zoals é en ë, staan buiten dit alfabet. De ij telt als twee letters, i en j. Het woord `alfabetten` heeft lengte 10 en dus een adres: `5_588_983_743_888`.

## Zinnen volgens de regels

Daarna staat er een filter. Een string komt erdoor wanneer hij als korte zin gelezen kan worden: elk woord staat in een lijst van woordvormen, het lidwoord past bij het zelfstandig naamwoord, het bijvoeglijk naamwoord heeft de juiste vorm (`een groot huis`, `de grote man`), het werkwoord past bij het onderwerp, een komma staat tussen twee delen en een punt sluit de zin. Het woordenboek bevat veelvoorkomende Nederlandse vormen uit [FrequencyWords](https://github.com/hermitdave/FrequencyWords) (de Nederlandse lijst van 2018), ontleed met spaCy. Het klaargezette bestand is `lexicon.json`. Passende zinnen worden niet als lijst bewaard. De grammatica bouwt één zin van de gevraagde lengte en berekent meteen haar nummer in de volledige bibliotheek. Op lengte 100 worden een paar korte zinnen aan elkaar gezet, zodat de som van de lengtes precies 100 is.

Het filter kijkt naar grammaticale mogelijkheid. Een zin als «het huis loopt» komt erdoor. Dagelijkse betekenis volgt daar niet uit. Frequente woorden worden vaker gekozen, en een zinsbouw naar verhouding van het aantal manieren waarop je hem kunt vullen. Zet een getal in `PHRASE_SEED` om dezelfde trekking opnieuw te krijgen.

## Vier pixels

De laatste cel zet dezelfde notatie op een plaatje van 2×2. De pixels worden van links naar rechts en daarna van boven naar beneden gelezen. Met twee kleuren, papier en inkt, zijn er precies 16 plaatjes, en het notitieboek tekent ze allemaal. Met 256 grijstinten blijft de formule dezelfde en zijn er \(256^4 = 4\,294\,967\,296\) plaatjes; er wordt er één getoond.

## Openen

Open `babilon_library.ipynb` vanuit deze map en voer alle cellen uit. Het filter heeft `meaningful.py` en `lexicon.json` naast het notitieboek nodig. Het woordenboek opnieuw bouwen is niet nodig.

Om `lexicon.json` opnieuw te maken:

```bash
pip install spacy
python -m spacy download nl_core_news_sm
python build_lexicon.py
```

Het script haalt de frequentielijst op en overschrijft het woordenboek.

## Bestanden

| Bestand | Rol |
| --- | --- |
| `babilon_library.ipynb` | adressen van strings, het zinsfilter, vier pixels |
| `meaningful.py` | bouwt en keurt een zin van een vaste lengte |
| `lexicon.json` | woordvormen met grammaticale kenmerken |
| `build_lexicon.py` | bouwt het woordenboek opnieuw |
