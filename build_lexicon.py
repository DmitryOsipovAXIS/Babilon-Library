"""Собирает lexicon.json из частотного списка и разбора pymorphy3.

Источник слов: https://github.com/hermitdave/FrequencyWords (ru, 2018).
Нужен пакет pymorphy3. Повторный запуск перезаписывает lexicon.json.
"""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path

import pymorphy3

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "_ru_50k.txt"
OUT = ROOT / "lexicon.json"
URL = "https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/ru/ru_50k.txt"
KEEP_LINES = 40_000

LETTERS = set("абвгдеёжзийклмнопрстуфхцчшщъыьэюя")
BAD = {"Name", "Surn", "Patr", "Geox", "Orgn", "Trad", "Abbr", "Init"}
CASES = {"nomn", "accs", "gent", "datv", "ablt", "loct", "loc2"}
SKIP_LEMMA = {"быть", "бывать"}
SKIP_ADJ = {"который", "какой", "чей"}
PRONOUNS = {"я", "ты", "он", "она", "оно", "мы", "вы", "они"}
PREPS = {"в", "на", "у", "к", "с", "о", "из", "для", "от", "без", "по"}
CLOSED = PRONOUNS | PREPS | {"это", "не"}
BAN_ADV = {
    "не", "ни", "бы", "же", "ли", "как", "так", "вот", "ну", "да", "нет",
    "чем", "что", "чтобы", "если", "когда", "или", "либо", "но", "то",
    "это", "кто", "где", "куда", "откуда", "почему", "зачем", "ведь",
    "лишь", "уж", "ж", "б", "раз",
}
SHORT_NOUNS = {"ад", "ум", "яд", "юг", "уж", "ас", "щи"}
CONTENT = {"NOUN", "VERB", "ADJF", "ADVB"}


def load_raw() -> list[str]:
    if not RAW.exists():
        urllib.request.urlretrieve(URL, RAW)
    return RAW.read_text(encoding="utf-8").splitlines()


def main() -> None:
    morph = pymorphy3.MorphAnalyzer()
    nouns: dict[tuple, int] = {}
    verbs: dict[tuple, list] = {}
    adjs: dict[tuple, int] = {}
    advs: dict[str, int] = {}
    closed_freq: dict[str, int] = {}

    for line in load_raw()[:KEEP_LINES]:
        parts = line.split()
        if len(parts) < 2:
            continue
        word = parts[0].lower()
        try:
            freq = int(parts[1])
        except ValueError:
            continue
        if freq < 1 or any(ch not in LETTERS for ch in word):
            continue
        if word in CLOSED:
            closed_freq[word] = max(freq, closed_freq.get(word, 0))
            continue
        if len(word) < 2:
            continue

        parses = []
        for parse in morph.parse(word):
            stack = parse.methods_stack
            analyzer = type(stack[0][0]).__name__ if stack else ""
            if parse.score < 0.1 or analyzer != "DictionaryAnalyzer":
                continue
            if BAD & parse.tag.grammemes:
                continue
            parses.append(parse)
        if not parses or parses[0].tag.POS not in CONTENT:
            continue
        best_score = parses[0].score

        for parse in parses:
            if parse.score < best_score * 0.55:
                continue
            tag = parse.tag
            pos = tag.POS
            if "Fixd" in tag.grammemes and len(parse.normal_form) <= 3:
                continue
            if len(word) <= 2 and pos != "VERB" and parse.normal_form not in SHORT_NOUNS:
                continue
            if pos == "NOUN" and tag.case in CASES and tag.number:
                gender = "*" if tag.number == "plur" else tag.gender
                if tag.number == "sing" and not gender:
                    continue
                nouns[(word, tag.case, tag.number, gender)] = freq
            elif (
                pos == "VERB"
                and "indc" in tag.grammemes
                and parse.normal_form not in SKIP_LEMMA
                and tag.tense in {"pres", "past", "futr"}
                and tag.number
            ):
                if tag.tense == "past":
                    if tag.number == "sing" and not tag.gender:
                        continue
                    gender = "*" if tag.number == "plur" else tag.gender
                    person = ""
                else:
                    if not tag.person:
                        continue
                    person = tag.person
                    gender = ""
                key = (word, tag.tense, person, tag.number, gender)
                slot = verbs.get(key)
                tran = "tran" in tag.grammemes
                if slot is None:
                    verbs[key] = [freq, tran]
                else:
                    slot[1] = slot[1] or tran
            elif (
                pos == "ADJF"
                and tag.case == "nomn"
                and tag.number
                and parse.normal_form not in SKIP_ADJ
            ):
                gender = "*" if tag.number == "plur" else tag.gender
                if tag.number == "sing" and not gender:
                    continue
                adjs[(word, tag.number, gender)] = freq
            elif pos == "ADVB" and word not in BAN_ADV:
                advs[word] = freq

    payload = {
        "source": "FrequencyWords 2018 ru + pymorphy3",
        "nouns": [
            [text, case, number, gender, freq]
            for (text, case, number, gender), freq in nouns.items()
        ],
        "verbs": [
            [text, tense, person, number, gender, int(tran), freq]
            for (text, tense, person, number, gender), (freq, tran) in verbs.items()
        ],
        "adjs": [
            [text, number, gender, freq]
            for (text, number, gender), freq in adjs.items()
        ],
        "advs": [[text, freq] for text, freq in advs.items()],
        "closed_freq": closed_freq,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(f"существительных разборов: {len(payload['nouns'])}")
    print(f"глаголов: {len(payload['verbs'])}")
    print(f"прилагательных: {len(payload['adjs'])}")
    print(f"наречий: {len(payload['advs'])}")
    print(f"записано {OUT.name}, {OUT.stat().st_size} байт")


if __name__ == "__main__":
    main()
