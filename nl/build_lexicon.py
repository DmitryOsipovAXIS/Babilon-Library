"""Bouwt lexicon.json uit een frequentielijst en de Nederlandse spaCy-analyse.

Bron van de woorden: https://github.com/hermitdave/FrequencyWords (nl, 2018).
Vereist: pip install spacy && python -m spacy download nl_core_news_sm
Opnieuw draaien overschrijft lexicon.json.
"""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path

import spacy

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "_nl_50k.txt"
OUT = ROOT / "lexicon.json"
URL = "https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/nl/nl_50k.txt"
KEEP_LINES = 35_000
LETTERS = set("abcdefghijklmnopqrstuvwxyz")

# Vorm -> verzameling (persoon, getal). "*" past bij elke persoon van dat getal.
IRREGULAR = {
    "ben": {("1", "sing")},
    "bent": {("2", "sing")},
    "is": {("3", "sing")},
    "zijn": {("*", "plur")},
    "was": {("*", "sing")},
    "waren": {("*", "plur")},
    "heb": {("1", "sing")},
    "hebt": {("2", "sing")},
    "heeft": {("3", "sing")},
    "hebben": {("*", "plur")},
    "had": {("*", "sing")},
    "hadden": {("*", "plur")},
    "kan": {("1", "sing"), ("3", "sing")},
    "kunt": {("2", "sing")},
    "kunnen": {("*", "plur")},
    "kon": {("*", "sing")},
    "konden": {("*", "plur")},
    "mag": {("1", "sing"), ("3", "sing")},
    "mogen": {("*", "plur")},
    "moet": {("1", "sing"), ("2", "sing"), ("3", "sing")},
    "moeten": {("*", "plur")},
    "wil": {("1", "sing"), ("3", "sing")},
    "wilt": {("2", "sing")},
    "willen": {("*", "plur")},
    "zal": {("1", "sing"), ("3", "sing")},
    "zult": {("2", "sing")},
    "zullen": {("*", "plur")},
    "zou": {("*", "sing")},
    "zouden": {("*", "plur")},
    "ga": {("1", "sing")},
    "gaat": {("2", "sing"), ("3", "sing")},
    "gaan": {("*", "plur")},
    "ging": {("*", "sing")},
    "gingen": {("*", "plur")},
    "doe": {("1", "sing")},
    "doet": {("2", "sing"), ("3", "sing")},
    "doen": {("*", "plur")},
    "deed": {("*", "sing")},
    "deden": {("*", "plur")},
    "zie": {("1", "sing")},
    "ziet": {("2", "sing"), ("3", "sing")},
    "zien": {("*", "plur")},
    "zag": {("*", "sing")},
    "zagen": {("*", "plur")},
    "kom": {("1", "sing")},
    "komt": {("2", "sing"), ("3", "sing")},
    "komen": {("*", "plur")},
    "kwam": {("*", "sing")},
    "kwamen": {("*", "plur")},
    "sta": {("1", "sing")},
    "staat": {("2", "sing"), ("3", "sing")},
    "staan": {("*", "plur")},
    "stond": {("*", "sing")},
    "stonden": {("*", "plur")},
    "eet": {("1", "sing"), ("2", "sing"), ("3", "sing")},
    "eten": {("*", "plur")},
    "at": {("*", "sing")},
    "aten": {("*", "plur")},
    "weet": {("1", "sing"), ("2", "sing"), ("3", "sing")},
    "weten": {("*", "plur")},
    "zit": {("1", "sing"), ("2", "sing"), ("3", "sing")},
    "zitten": {("*", "plur")},
    "zet": {("1", "sing"), ("2", "sing"), ("3", "sing")},
    "zetten": {("*", "plur")},
    "praat": {("1", "sing"), ("2", "sing"), ("3", "sing")},
    "praten": {("*", "plur")},
    "laat": {("1", "sing"), ("2", "sing"), ("3", "sing")},
    "laten": {("*", "plur")},
    "heet": {("1", "sing"), ("2", "sing"), ("3", "sing")},
    "heten": {("*", "plur")},
}

TRANSITIVE = {
    "hebben", "zien", "lezen", "kopen", "nemen", "geven", "kennen", "weten",
    "maken", "doen", "zetten", "leggen", "brengen", "schrijven", "eten",
    "drinken", "vinden", "horen", "vergeten", "gebruiken", "zoeken",
    "verkopen", "openen", "sluiten", "bouwen", "breken", "dragen", "houden",
    "volgen", "betalen", "kiezen", "sturen", "vertellen", "vragen", "leren",
    "spelen", "halen", "pakken", "raken", "ontmoeten", "bezoeken", "begrijpen",
    "betekenen", "vormen", "tonen", "noemen", "laten", "winnen", "verliezen",
    "ontvangen", "huren", "krijgen", "stellen", "trekken", "duwen", "gooien",
    "vangen", "bewaren", "veranderen", "bereiken", "verlaten", "herinneren",
    "bedoelen", "menen", "geloven", "hopen", "proberen", "beginnen", "eindigen",
    "stoppen", "helpen", "redden", "doden", "slaan", "kussen", "trouwen",
    "beantwoorden", "uitleggen", "beschrijven", "tekenen", "zingen", "spelen",
    "koken", "wassen", "dragen", "kiezen", "nodig", "bekijken", "herkennen",
    "verstaan", "bedoelen", "organiseren", "betalen", "bestellen", "serveren",
    "snijden", "bakken", "branden", "vullen", "legen", "drinken", "eten",
}

# Woorden korter dan vier letters alleen als ze echt Nederlands zijn.
# De frequentielijst komt uit ondertitels en bevat ook Engelse woorden en namen.
SHORT_NOUNS = {
    "aap", "bad", "bak", "bal", "bar", "bed", "bom", "bos", "bot", "bus",
    "cel", "dak", "dag", "dek", "gas", "gat", "gif", "god", "gok", "hal",
    "hek", "hel", "hof", "hut", "ijs", "jas", "kat", "kop", "lab", "lid",
    "lol", "lot", "mam", "man", "mes", "mis", "nek", "oog", "oma", "oom",
    "opa", "oor", "pad", "pap", "pen", "pop", "pot", "rij", "rol", "rug",
    "tas", "top", "val", "vet", "vis", "wet", "zak", "zee", "zin", "zon",
    "zus",
}
SHORT_ADJS = {
    "arm", "dik", "dol", "dom", "dun", "eng", "fel", "fit", "gek", "gul",
    "hip", "hol", "lam", "lek", "los", "moe", "nat", "oud", "suf", "ver",
    "wit",
}
SHORT_ADVS = {
    "al", "er", "mee", "min", "net", "nog", "nou", "nu", "ook", "pas",
    "toe", "weg", "wel", "zo",
}
SKIP_INF = {"wezen"}

CLOSED = {
    "ik", "jij", "hij", "zij", "wij", "jullie",
    "me", "je", "hem", "haar", "ons",
    "de", "het", "een",
    "in", "op", "aan", "met", "van", "voor", "naar", "bij", "uit", "over",
    "door", "zonder", "onder", "tegen", "naast",
    "niet",
}
BAN_ADV = {
    "niet", "geen", "maar", "want", "dus", "en", "of", "als", "dan", "dat",
    "die", "deze", "dit", "wat", "wie", "waar", "hoe", "waarom", "wanneer",
    "omdat", "toen", "echter", "namelijk", "terwijl", "zodat", "hoewel",
}


def load_raw() -> list[str]:
    if not RAW.exists():
        urllib.request.urlretrieve(URL, RAW)
    return RAW.read_text(encoding="utf-8").splitlines()


def tag_parts(tag: str) -> set[str]:
    return set(tag.split("|"))


def tense_of(parts: set[str]) -> str:
    if "verl" in parts:
        return "past"
    return "pres"


def regular_slots(parts: set[str]) -> list[tuple[str, str]]:
    if "inf" in parts or "pv" not in parts:
        return []
    if "verl" in parts and "mv" in parts:
        return [("*", "plur")]
    if "verl" in parts and "ev" in parts:
        return [("*", "sing")]
    if "tgw" in parts and "mv" in parts:
        return [("*", "plur")]
    if "met-t" in parts:
        return [("2", "sing"), ("3", "sing")]
    if "tgw" in parts and "ev" in parts:
        return [("1", "sing")]
    return []


def main() -> None:
    nlp = spacy.load("nl_core_news_sm")
    freq: dict[str, int] = {}
    order: list[str] = []
    closed_freq: dict[str, int] = {}
    for line in load_raw()[:KEEP_LINES]:
        parts = line.split()
        if len(parts) < 2:
            continue
        word = parts[0].lower()
        try:
            count = int(parts[1])
        except ValueError:
            continue
        if count < 1 or any(ch not in LETTERS for ch in word):
            continue
        if word in CLOSED:
            closed_freq[word] = max(count, closed_freq.get(word, 0))
            continue
        if len(word) < 2 or word in freq:
            continue
        freq[word] = count
        order.append(word)

    verbs: dict[tuple, list] = {}
    nouns: dict[tuple, int] = {}
    adjs: dict[tuple, int] = {}
    advs: dict[str, int] = {}

    def add_verb(text: str, person: str, number: str, tense: str, lemma: str, count: int) -> None:
        if text in CLOSED or any(ch not in LETTERS for ch in text) or len(text) < 2:
            return
        key = (text, person, number, tense)
        tran = lemma in TRANSITIVE
        slot = verbs.get(key)
        if slot is None:
            verbs[key] = [count, tran, lemma]
        else:
            slot[0] = max(slot[0], count)
            slot[1] = slot[1] or tran

    for doc, word in zip(nlp.pipe(order, batch_size=256), order):
        token = doc[0]
        if token.text.lower() != word:
            continue
        pos = token.pos_
        tag = token.tag_ or ""
        parts = tag_parts(tag)
        count = freq[word]
        if pos == "PROPN" or "eigen" in parts:
            continue
        if pos in {"VERB", "AUX"}:
            lemma = token.lemma_.lower()
            if word in IRREGULAR:
                for person, number in IRREGULAR[word]:
                    add_verb(word, person, number, tense_of(parts), lemma, count)
                continue
            if lemma not in freq and lemma != word:
                continue
            # Het tegenwoordige meervoud valt samen met de infinitief: wij lopen.
            if "inf" in parts and lemma == word and word not in SKIP_INF:
                add_verb(word, "*", "plur", "pres", lemma, count)
                continue
            for person, number in regular_slots(parts):
                add_verb(word, person, number, tense_of(parts), lemma, count)
            if "met-t" in parts and word.endswith("t") and word[:-1] in freq:
                stem = word[:-1]
                if stem not in IRREGULAR:
                    add_verb(stem, "1", "sing", "pres", lemma, freq[stem])
        elif pos == "NOUN" and "soort" in parts:
            number = "plur" if "mv" in parts else "sing"
            if number == "plur":
                gender = "de"
            elif "onz" in parts or token.morph.get("Gender") == ["Neut"]:
                gender = "het"
            elif "zijd" in parts or token.morph.get("Gender") == ["Com"]:
                gender = "de"
            else:
                continue
            if len(word) < 4 and word not in SHORT_NOUNS:
                continue
            nouns[(word, gender, number)] = count
        elif pos == "ADJ" and "comp" not in parts and "sup" not in parts:
            if "met-e" in parts:
                form = "e"
            elif "zonder" in parts:
                form = "bare"
            else:
                continue
            if len(word) < 4 and word not in SHORT_ADJS:
                continue
            adjs[(word, form)] = count
        elif pos == "ADV" and word not in BAN_ADV:
            if len(word) < 4 and word not in SHORT_ADVS:
                continue
            advs[word] = count

    for word, slots in IRREGULAR.items():
        if word in CLOSED:
            continue
        count = freq.get(word, 1)
        for person, number in slots:
            add_verb(word, person, number, "past" if word in {"was", "waren", "had", "hadden", "kon", "konden", "ging", "gingen", "deed", "deden", "zag", "zagen", "kwam", "kwamen", "stond", "stonden", "zou", "zouden", "at", "aten"} else "pres", word, count)

    payload = {
        "source": "FrequencyWords 2018 nl + spaCy nl_core_news_sm",
        "verbs": [
            [text, person, number, tense, int(tran), count]
            for (text, person, number, tense), (count, tran, _lemma) in verbs.items()
        ],
        "nouns": [
            [text, gender, number, count]
            for (text, gender, number), count in nouns.items()
        ],
        "adjs": [
            [text, form, count]
            for (text, form), count in adjs.items()
        ],
        "advs": [[text, count] for text, count in advs.items()],
        "closed_freq": closed_freq,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(f"werkwoorden: {len(payload['verbs'])}")
    print(f"zelfstandige naamwoorden: {len(payload['nouns'])}")
    print(f"bijvoeglijke naamwoorden: {len(payload['adjs'])}")
    print(f"bijwoorden: {len(payload['advs'])}")
    print(f"geschreven: {OUT.name}, {OUT.stat().st_size} bytes")


if __name__ == "__main__":
    main()
