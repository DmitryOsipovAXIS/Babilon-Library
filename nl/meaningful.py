"""Nederlandse zinnen van een vaste lengte.

Een tekst komt door het filter als hij volgens een kleine grammatica
in elkaar zit: bekende woorden, het juiste lidwoord, een werkwoord dat
bij het onderwerp past, een komma tussen twee delen en een punt aan het eind.
De lijst van die teksten wordt niet opgeslagen. Een zin van de gevraagde
lengte wordt meteen gebouwd.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

LETTERS = "abcdefghijklmnopqrstuvwxyz"
ALPHABET = LETTERS + " ,."
_LETTERS = set(LETTERS)

SUBJECTS = (
    ("ik", "1", "sing"),
    ("jij", "2", "sing"),
    ("hij", "3", "sing"),
    ("zij", "3", "sing"),
    ("wij", "*", "plur"),
    ("jullie", "*", "plur"),
)
SUBJECT = {text: (person, number) for text, person, number in SUBJECTS}
OBJECTS = ("me", "je", "hem", "haar", "ons")
DETERMINERS = ("de", "het", "een")
PREPS = ("in", "op", "aan", "met", "van", "voor", "naar", "bij", "uit", "over", "door", "zonder", "onder", "tegen", "naast")
PATTERNS = (
    "sv",
    "svniet",
    "svadv",
    "svop",
    "npv",
    "anpv",
    "svon",
    "svoan",
    "svprep",
    "svprepa",
)


def _pick(rng: random.Random, rows: list, weight):
    total = 0
    for row in rows:
        total += weight(row)
    if total <= 0:
        raise RuntimeError("lege keuze")
    point = rng.randrange(total)
    upto = 0
    for row in rows:
        upto += weight(row)
        if point < upto:
            return row
    return rows[-1]


def _word(rng: random.Random, items: list[tuple]) -> str:
    return _pick(rng, items, lambda item: item[1])[0]


def _det_ok(det: str, gender: str, number: str) -> bool:
    if det == "de":
        return number == "plur" or gender == "de"
    if det == "het":
        return number == "sing" and gender == "het"
    if det == "een":
        return number == "sing"
    return False


def _adj_form(det: str, gender: str, number: str) -> str:
    if det == "een" and gender == "het" and number == "sing":
        return "bare"
    return "e"


class Lexicon:
    def __init__(self, payload: dict) -> None:
        closed = {key: int(value) for key, value in payload.get("closed_freq", {}).items()}
        self.pron_groups: dict[tuple, list[tuple[str, int]]] = {}
        for text, person, number in SUBJECTS:
            key = (person, number, len(text))
            self.pron_groups.setdefault(key, []).append((text, closed.get(text, 1)))
        self.objects = [(text, closed.get(text, 1)) for text in OBJECTS]
        self.prep_freq = {prep: closed.get(prep, 1) for prep in PREPS}
        self.det_freq = {det: closed.get(det, 1) for det in DETERMINERS}

        self.nouns: dict[tuple, list[tuple[str, int]]] = {}
        self.noun_feat: dict[str, tuple[str, str]] = {}
        for text, gender, number, freq in payload["nouns"]:
            freq = int(freq)
            self.nouns.setdefault((gender, number, len(text)), []).append((text, freq))
            self.noun_feat[text] = (gender, number)

        self.adjs: dict[tuple, list[tuple[str, int]]] = {}
        self.adj_form: dict[str, str] = {}
        for text, form, freq in payload["adjs"]:
            freq = int(freq)
            self.adjs.setdefault((form, len(text)), []).append((text, freq))
            self.adj_form[text] = form

        self.pres: dict[tuple, list[tuple[str, int, bool]]] = {}
        self.past: dict[tuple, list[tuple[str, int, bool]]] = {}
        self.verb_feat: dict[str, list[tuple[str, str, bool]]] = {}
        for text, person, number, tense, tran, freq in payload["verbs"]:
            freq = int(freq)
            tran = bool(tran)
            item = (text, freq, tran)
            self.verb_feat.setdefault(text, []).append((person, number, tran))
            if tense == "past":
                self.past.setdefault((number, len(text)), []).append(item)
            else:
                self.pres.setdefault((person, number, len(text)), []).append(item)

        self.advs: dict[int, list[tuple[str, int]]] = {}
        self.adv_set: set[str] = set()
        for text, freq in payload["advs"]:
            freq = int(freq)
            self.adv_set.add(text)
            self.advs.setdefault(len(text), []).append((text, freq))

        self._pc: dict[tuple, int] = {}
        self._cc: dict[int, int] = {}
        self._sc: dict[int, int] = {}
        self._tc: dict[int, int] = {}

    def _verbs(self, person: str, number: str, length: int, tran: bool) -> list[tuple[str, int, bool]]:
        found: list[tuple[str, int, bool]] = []
        if person == "*":
            found.extend(self.pres.get(("*", number, length), ()))
        else:
            found.extend(self.pres.get((person, number, length), ()))
        found.extend(self.past.get((number, length), ()))
        if tran:
            found = [item for item in found if item[2]]
        return found

    def _subjects(self):
        for (person, number, length), group in self.pron_groups.items():
            yield person, number, length, group

    def _np_bare(self):
        for (gender, number, nlen), nouns in self.nouns.items():
            for det in DETERMINERS:
                if _det_ok(det, gender, number):
                    yield det, gender, number, nlen, nouns

    def _np_adj(self):
        for det, gender, number, nlen, nouns in self._np_bare():
            form = _adj_form(det, gender, number)
            for (aform, alen), adjs in self.adjs.items():
                if aform == form:
                    yield det, gender, number, nlen, nouns, alen, adjs

    def pattern_count(self, name: str, length: int) -> int:
        key = (name, length)
        cached = self._pc.get(key)
        if cached is not None:
            return cached
        count = self._pattern_count(name, length)
        self._pc[key] = count
        return count

    def _pattern_count(self, name: str, length: int) -> int:
        if name == "sv":
            return self._count_sv(length, False, 1)
        if name == "svniet":
            return self._count_sv(length, False, 1 + len("niet") + 1)
        if name == "svadv":
            return self._count_svadv(length)
        if name == "svop":
            return self._count_svop(length)
        if name == "npv":
            return self._count_npv(length, adj=False)
        if name == "anpv":
            return self._count_npv(length, adj=True)
        if name == "svon":
            return self._count_svon(length, adj=False)
        if name == "svoan":
            return self._count_svon(length, adj=True)
        if name == "svprep":
            return self._count_svprep(length, adj=False)
        if name == "svprepa":
            return self._count_svprep(length, adj=True)
        raise KeyError(name)

    def _count_sv(self, length: int, tran: bool, extra: int) -> int:
        total = 0
        for person, number, slen, group in self._subjects():
            vlen = length - slen - extra
            verbs = self._verbs(person, number, vlen, tran)
            if verbs:
                total += len(group) * len(verbs)
        return total

    def _count_svadv(self, length: int) -> int:
        total = 0
        for person, number, slen, group in self._subjects():
            for alen, advs in self.advs.items():
                vlen = length - slen - alen - 2
                verbs = self._verbs(person, number, vlen, False)
                if verbs:
                    total += len(group) * len(advs) * len(verbs)
        return total

    def _count_svop(self, length: int) -> int:
        total = 0
        for person, number, slen, group in self._subjects():
            for text, _freq in self.objects:
                vlen = length - slen - len(text) - 2
                verbs = self._verbs(person, number, vlen, True)
                if verbs:
                    total += len(group) * len(verbs)
        return total

    def _count_npv(self, length: int, adj: bool) -> int:
        total = 0
        if not adj:
            for det, _gender, number, nlen, nouns in self._np_bare():
                vlen = length - (len(det) + 1 + nlen) - 1
                person = "3" if number == "sing" else "*"
                verbs = self._verbs(person, number, vlen, False)
                if verbs:
                    total += len(nouns) * len(verbs)
            return total
        for det, _gender, number, nlen, nouns, alen, adjs in self._np_adj():
            vlen = length - (len(det) + 1 + alen + 1 + nlen) - 1
            person = "3" if number == "sing" else "*"
            verbs = self._verbs(person, number, vlen, False)
            if verbs:
                total += len(nouns) * len(adjs) * len(verbs)
        return total

    def _count_svon(self, length: int, adj: bool) -> int:
        total = 0
        for person, number, slen, group in self._subjects():
            if not adj:
                for det, _gender, _nnumber, nlen, nouns in self._np_bare():
                    vlen = length - slen - (len(det) + 1 + nlen) - 2
                    verbs = self._verbs(person, number, vlen, True)
                    if verbs:
                        total += len(group) * len(verbs) * len(nouns)
            else:
                for det, _gender, _nnumber, nlen, nouns, alen, adjs in self._np_adj():
                    nplen = len(det) + 1 + alen + 1 + nlen
                    vlen = length - slen - nplen - 2
                    verbs = self._verbs(person, number, vlen, True)
                    if verbs:
                        total += len(group) * len(verbs) * len(nouns) * len(adjs)
        return total

    def _count_svprep(self, length: int, adj: bool) -> int:
        total = 0
        for person, number, slen, group in self._subjects():
            for prep in PREPS:
                if not adj:
                    for det, _gender, _nnumber, nlen, nouns in self._np_bare():
                        vlen = length - slen - len(prep) - (len(det) + 1 + nlen) - 3
                        verbs = self._verbs(person, number, vlen, False)
                        if verbs:
                            total += len(group) * len(verbs) * len(nouns)
                else:
                    for det, _gender, _nnumber, nlen, nouns, alen, adjs in self._np_adj():
                        nplen = len(det) + 1 + alen + 1 + nlen
                        vlen = length - slen - len(prep) - nplen - 3
                        verbs = self._verbs(person, number, vlen, False)
                        if verbs:
                            total += len(group) * len(verbs) * len(nouns) * len(adjs)
        return total

    def clause_count(self, length: int) -> int:
        cached = self._cc.get(length)
        if cached is not None:
            return cached
        total = 0
        if length >= 5:
            for name in PATTERNS:
                total += self.pattern_count(name, length)
        self._cc[length] = total
        return total

    def sentence_count(self, length: int) -> int:
        cached = self._sc.get(length)
        if cached is not None:
            return cached
        total = self.clause_count(length - 1) if length >= 6 else 0
        if length >= 13:
            for left in range(5, length - 7):
                right = length - 3 - left
                total += self.clause_count(left) * self.clause_count(right)
        self._sc[length] = total
        return total

    def construction_count(self, length: int) -> int:
        """Hoeveel manieren er zijn om een tekst van deze lengte te bouwen."""
        cached = self._tc.get(length)
        if cached is not None:
            return cached
        if length <= 0:
            return 0
        total = self.sentence_count(length)
        for head in range(6, length - 6):
            rest = length - head - 1
            head_count = self.sentence_count(head)
            if head_count and rest > 0:
                total += head_count * self.construction_count(rest)
        self._tc[length] = total
        return total

    def sample_text(self, length: int, rng: random.Random) -> str:
        if self.construction_count(length) <= 0:
            raise ValueError(f"op lengte {length} bouwt deze grammatica geen zin")
        options = []
        single = self.sentence_count(length)
        if single:
            options.append((single, length, 0))
        for head in range(6, length - 6):
            rest = length - head - 1
            head_count = self.sentence_count(head)
            rest_count = self.construction_count(rest) if rest > 0 else 0
            if head_count and rest_count:
                options.append((head_count * rest_count, head, rest))
        _weight, head, rest = _pick(rng, options, lambda row: row[0])
        sentence = self._sample_sentence(head, rng)
        if rest == 0:
            return sentence
        return sentence + " " + self.sample_text(rest, rng)

    def _sample_sentence(self, length: int, rng: random.Random) -> str:
        options = []
        simple = self.clause_count(length - 1) if length >= 6 else 0
        if simple:
            options.append((simple, length - 1, 0))
        if length >= 13:
            for left in range(5, length - 7):
                right = length - 3 - left
                weight = self.clause_count(left) * self.clause_count(right)
                if weight:
                    options.append((weight, left, right))
        _weight, left, right = _pick(rng, options, lambda row: row[0])
        if right == 0:
            return self._sample_clause(left, rng) + "."
        return self._sample_clause(left, rng) + ", " + self._sample_clause(right, rng) + "."

    def _sample_clause(self, length: int, rng: random.Random) -> str:
        options = [(self.pattern_count(name, length), name) for name in PATTERNS]
        options = [row for row in options if row[0]]
        _count, name = _pick(rng, options, lambda row: row[0])
        return self._sample_pattern(name, length, rng)

    def _sample_pattern(self, name: str, length: int, rng: random.Random) -> str:
        if name == "sv":
            return self._sample_sv(length, rng, False, "")
        if name == "svniet":
            return self._sample_sv(length, rng, False, "niet")
        if name == "svadv":
            return self._sample_svadv(length, rng)
        if name == "svop":
            return self._sample_svop(length, rng)
        if name == "npv":
            return self._sample_npv(length, rng, False)
        if name == "anpv":
            return self._sample_npv(length, rng, True)
        if name == "svon":
            return self._sample_svon(length, rng, False)
        if name == "svoan":
            return self._sample_svon(length, rng, True)
        if name == "svprep":
            return self._sample_svprep(length, rng, False)
        if name == "svprepa":
            return self._sample_svprep(length, rng, True)
        raise KeyError(name)

    def _sample_sv(self, length: int, rng: random.Random, tran: bool, tail: str) -> str:
        extra = 1 if not tail else 1 + len(tail) + 1
        options = []
        for person, number, slen, group in self._subjects():
            verbs = self._verbs(person, number, length - slen - extra, tran)
            if verbs:
                mass = sum(item[1] for item in group) * sum(item[1] for item in verbs)
                options.append((mass, group, verbs))
        _mass, group, verbs = _pick(rng, options, lambda row: row[0])
        subject = _word(rng, group)
        verb = _word(rng, verbs)
        if tail:
            return f"{subject} {verb} {tail}"
        return f"{subject} {verb}"

    def _sample_svadv(self, length: int, rng: random.Random) -> str:
        options = []
        for person, number, slen, group in self._subjects():
            subj_mass = sum(item[1] for item in group)
            for alen, advs in self.advs.items():
                verbs = self._verbs(person, number, length - slen - alen - 2, False)
                if verbs:
                    mass = subj_mass * sum(item[1] for item in advs) * sum(item[1] for item in verbs)
                    options.append((mass, group, advs, verbs))
        _mass, group, advs, verbs = _pick(rng, options, lambda row: row[0])
        return f"{_word(rng, group)} {_word(rng, verbs)} {_word(rng, advs)}"

    def _sample_svop(self, length: int, rng: random.Random) -> str:
        options = []
        for person, number, slen, group in self._subjects():
            subj_mass = sum(item[1] for item in group)
            for text, ofreq in self.objects:
                verbs = self._verbs(person, number, length - slen - len(text) - 2, True)
                if verbs:
                    mass = subj_mass * ofreq * sum(item[1] for item in verbs)
                    options.append((mass, group, verbs, text))
        _mass, group, verbs, text = _pick(rng, options, lambda row: row[0])
        return f"{_word(rng, group)} {_word(rng, verbs)} {text}"

    def _sample_np(self, rng: random.Random, length: int, adj: bool):
        options = []
        if not adj:
            for det, gender, number, nlen, nouns in self._np_bare():
                if len(det) + 1 + nlen != length:
                    continue
                mass = self.det_freq[det] * sum(item[1] for item in nouns)
                options.append((mass, det, None, nouns, number))
        else:
            for det, gender, number, nlen, nouns, alen, adjs in self._np_adj():
                if len(det) + 1 + alen + 1 + nlen != length:
                    continue
                mass = self.det_freq[det] * sum(item[1] for item in nouns) * sum(item[1] for item in adjs)
                options.append((mass, det, adjs, nouns, number))
        if not options:
            raise RuntimeError("geen naamwoordgroep van deze lengte")
        _mass, det, adjs, nouns, number = _pick(rng, options, lambda row: row[0])
        noun = _word(rng, nouns)
        if adjs is None:
            return f"{det} {noun}", number
        return f"{det} {_word(rng, adjs)} {noun}", number

    def _sample_npv(self, length: int, rng: random.Random, adj: bool) -> str:
        options = []
        source = self._np_adj() if adj else self._np_bare()
        for row in source:
            if adj:
                det, _gender, number, nlen, nouns, alen, adjs = row
                nplen = len(det) + 1 + alen + 1 + nlen
            else:
                det, _gender, number, nlen, nouns = row
                adjs = None
                nplen = len(det) + 1 + nlen
            person = "3" if number == "sing" else "*"
            verbs = self._verbs(person, number, length - nplen - 1, False)
            if not verbs:
                continue
            noun_mass = sum(item[1] for item in nouns)
            adj_mass = sum(item[1] for item in adjs) if adjs is not None else 1
            mass = self.det_freq[det] * noun_mass * adj_mass * sum(item[1] for item in verbs)
            options.append((mass, det, adjs, nouns, verbs))
        _mass, det, adjs, nouns, verbs = _pick(rng, options, lambda row: row[0])
        noun = _word(rng, nouns)
        verb = _word(rng, verbs)
        if adjs is None:
            return f"{det} {noun} {verb}"
        return f"{det} {_word(rng, adjs)} {noun} {verb}"

    def _sample_svon(self, length: int, rng: random.Random, adj: bool) -> str:
        options = []
        for person, number, slen, group in self._subjects():
            subj_mass = sum(item[1] for item in group)
            source = self._np_adj() if adj else self._np_bare()
            for row in source:
                if adj:
                    det, _gender, _nnumber, nlen, nouns, alen, adjs = row
                    nplen = len(det) + 1 + alen + 1 + nlen
                else:
                    det, _gender, _nnumber, nlen, nouns = row
                    adjs = None
                    nplen = len(det) + 1 + nlen
                verbs = self._verbs(person, number, length - slen - nplen - 2, True)
                if not verbs:
                    continue
                adj_mass = sum(item[1] for item in adjs) if adjs is not None else 1
                mass = (
                    subj_mass
                    * sum(item[1] for item in verbs)
                    * self.det_freq[det]
                    * sum(item[1] for item in nouns)
                    * adj_mass
                )
                options.append((mass, group, verbs, det, adjs, nouns))
        _mass, group, verbs, det, adjs, nouns = _pick(rng, options, lambda row: row[0])
        subject = _word(rng, group)
        verb = _word(rng, verbs)
        noun = _word(rng, nouns)
        if adjs is None:
            return f"{subject} {verb} {det} {noun}"
        return f"{subject} {verb} {det} {_word(rng, adjs)} {noun}"

    def _sample_svprep(self, length: int, rng: random.Random, adj: bool) -> str:
        options = []
        for person, number, slen, group in self._subjects():
            subj_mass = sum(item[1] for item in group)
            for prep in PREPS:
                source = self._np_adj() if adj else self._np_bare()
                for row in source:
                    if adj:
                        det, _gender, _nnumber, nlen, nouns, alen, adjs = row
                        nplen = len(det) + 1 + alen + 1 + nlen
                    else:
                        det, _gender, _nnumber, nlen, nouns = row
                        adjs = None
                        nplen = len(det) + 1 + nlen
                    verbs = self._verbs(person, number, length - slen - len(prep) - nplen - 3, False)
                    if not verbs:
                        continue
                    adj_mass = sum(item[1] for item in adjs) if adjs is not None else 1
                    mass = (
                        subj_mass
                        * sum(item[1] for item in verbs)
                        * self.prep_freq[prep]
                        * self.det_freq[det]
                        * sum(item[1] for item in nouns)
                        * adj_mass
                    )
                    options.append((mass, group, verbs, prep, det, adjs, nouns))
        _mass, group, verbs, prep, det, adjs, nouns = _pick(rng, options, lambda row: row[0])
        subject = _word(rng, group)
        verb = _word(rng, verbs)
        noun = _word(rng, nouns)
        if adjs is None:
            return f"{subject} {verb} {prep} {det} {noun}"
        return f"{subject} {verb} {prep} {det} {_word(rng, adjs)} {noun}"

    def is_meaningful(self, text: str) -> bool:
        if not text or any(symbol not in ALPHABET for symbol in text):
            return False
        if "  " in text or text[0] == " " or text[-1] == " ":
            return False
        parts = text.split(". ")
        if len(parts) == 1:
            return text.endswith(".") and self._body(text[:-1])
        for part in parts[:-1]:
            if not part or "." in part or not self._body(part):
                return False
        last = parts[-1]
        return last.endswith(".") and "." not in last[:-1] and self._body(last[:-1])

    def _body(self, body: str) -> bool:
        if not body or body[0] == " " or body[-1] == " " or "  " in body or "." in body:
            return False
        if "," in body:
            if body.count(", ") != 1 or body.count(",") != 1:
                return False
            left, right = body.split(", ")
            return self._clause(left) and self._clause(right)
        return self._clause(body)

    def _clause(self, body: str) -> bool:
        words = body.split(" ")
        if not words or any(not word or any(ch not in _LETTERS for ch in word) for word in words):
            return False
        size = len(words)
        if size == 2:
            return self._ok_sv(words)
        if size == 3:
            return self._ok_svniet(words) or self._ok_svadv(words) or self._ok_svop(words) or self._ok_npv(words)
        if size == 4:
            return self._ok_anpv(words) or self._ok_svon(words)
        if size == 5:
            return self._ok_svoan(words) or self._ok_svprep(words)
        if size == 6:
            return self._ok_svprepa(words)
        return False

    def _agrees(self, verb: str, person: str, number: str, tran: bool) -> bool:
        for vperson, vnumber, vtran in self.verb_feat.get(verb, ()):
            if tran and not vtran:
                continue
            if vnumber != number:
                continue
            if vperson == "*" or person == "*" or vperson == person:
                return True
        return False

    def _ok_sv(self, words: list[str]) -> bool:
        subject = SUBJECT.get(words[0])
        if subject is None:
            return False
        person, number = subject
        return self._agrees(words[1], person, number, False)

    def _ok_svniet(self, words: list[str]) -> bool:
        return words[2] == "niet" and self._ok_sv(words[:2])

    def _ok_svadv(self, words: list[str]) -> bool:
        return words[2] in self.adv_set and self._ok_sv(words[:2])

    def _ok_svop(self, words: list[str]) -> bool:
        if words[2] not in OBJECTS:
            return False
        subject = SUBJECT.get(words[0])
        if subject is None:
            return False
        person, number = subject
        return self._agrees(words[1], person, number, True)

    def _np_number(self, words: list[str]) -> str | None:
        if len(words) == 2:
            det, noun = words
            feat = self.noun_feat.get(noun)
            if feat is None or not _det_ok(det, feat[0], feat[1]):
                return None
            return feat[1]
        if len(words) == 3:
            det, adj, noun = words
            feat = self.noun_feat.get(noun)
            form = self.adj_form.get(adj)
            if feat is None or form is None or not _det_ok(det, feat[0], feat[1]):
                return None
            if form != _adj_form(det, feat[0], feat[1]):
                return None
            return feat[1]
        return None

    def _ok_npv(self, words: list[str]) -> bool:
        number = self._np_number(words[:2])
        if number is None:
            return False
        person = "3" if number == "sing" else "*"
        return self._agrees(words[2], person, number, False)

    def _ok_anpv(self, words: list[str]) -> bool:
        number = self._np_number(words[:3])
        if number is None:
            return False
        person = "3" if number == "sing" else "*"
        return self._agrees(words[3], person, number, False)

    def _ok_svon(self, words: list[str]) -> bool:
        if self._np_number(words[2:]) is None:
            return False
        subject = SUBJECT.get(words[0])
        if subject is None:
            return False
        person, number = subject
        return self._agrees(words[1], person, number, True)

    def _ok_svoan(self, words: list[str]) -> bool:
        if self._np_number(words[2:]) is None:
            return False
        subject = SUBJECT.get(words[0])
        if subject is None:
            return False
        person, number = subject
        return self._agrees(words[1], person, number, True)

    def _ok_svprep(self, words: list[str]) -> bool:
        if words[2] not in PREPS or self._np_number(words[3:]) is None:
            return False
        subject = SUBJECT.get(words[0])
        if subject is None:
            return False
        person, number = subject
        return self._agrees(words[1], person, number, False)

    def _ok_svprepa(self, words: list[str]) -> bool:
        if words[2] not in PREPS or self._np_number(words[3:]) is None:
            return False
        subject = SUBJECT.get(words[0])
        if subject is None:
            return False
        person, number = subject
        return self._agrees(words[1], person, number, False)


def load_lexicon(path: Path | None = None) -> Lexicon:
    if path is None:
        path = Path(__file__).with_name("lexicon.json")
    if not path.exists():
        raise FileNotFoundError(
            f"geen woordenboek {path.name}. Maak het met: python build_lexicon.py"
        )
    payload = json.loads(path.read_text(encoding="utf-8"))
    return Lexicon(payload)
