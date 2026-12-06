"""Фразы фиксированной длины: словарь словоформ и согласование.

Строка проходит фильтр, если её можно разобрать как одну или несколько
коротких фраз: слова известны, род, число, лицо и падеж сходятся,
запятая стоит между частями, точка заканчивает фразу.
Список таких строк не хранится. На заданную длину фраза собирается сразу.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

LETTERS = "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"
ALPHABET = LETTERS + " ,."
_LETTERS = set(LETTERS)

# text, person, number, gender. None — «я/ты» в прошедшем (муж. или жен.).
# «*» — множественное, род глаголу не нужен.
PRONOUNS = (
    ("я", "1per", "sing", None),
    ("ты", "2per", "sing", None),
    ("он", "3per", "sing", "masc"),
    ("она", "3per", "sing", "femn"),
    ("оно", "3per", "sing", "neut"),
    ("мы", "1per", "plur", "*"),
    ("вы", "2per", "plur", "*"),
    ("они", "3per", "plur", "*"),
)
PRONOUN = {text: (person, number, gender) for text, person, number, gender in PRONOUNS}

# «в лесу» у разбора имеет падеж loc2, «в доме» — loct.
PREPS = {
    "в": frozenset({"loct", "loc2"}),
    "на": frozenset({"loct", "loc2"}),
    "о": frozenset({"loct", "loc2"}),
    "у": frozenset({"gent"}),
    "к": frozenset({"datv"}),
    "с": frozenset({"ablt"}),
    "из": frozenset({"gent"}),
    "для": frozenset({"gent"}),
    "от": frozenset({"gent"}),
    "без": frozenset({"gent"}),
    "по": frozenset({"datv"}),
}

PATTERNS = ("sv", "sneg", "eto", "nadj", "svo", "sav", "sva", "anv", "svp", "anne")


def _pick(rng: random.Random, rows: list, weight):
    total = 0
    for row in rows:
        total += weight(row)
    if total <= 0:
        raise RuntimeError("пустой выбор")
    point = rng.randrange(total)
    upto = 0
    for row in rows:
        upto += weight(row)
        if point < upto:
            return row
    return rows[-1]


def _word(rng: random.Random, items: list[tuple]) -> str:
    return _pick(rng, items, lambda item: item[1])[0]


class Lexicon:
    def __init__(self, payload: dict) -> None:
        self.noun_feats: dict[str, list[tuple[str, str, str]]] = {}
        self.verb_feats: dict[str, list[tuple]] = {}
        self.adj_feats: dict[str, list[tuple[str, str]]] = {}
        self.adv_set: set[str] = set()

        self.pron_groups: dict[tuple, list[tuple[str, int]]] = {}
        self.noun_groups: dict[tuple, list[tuple[str, int]]] = {}
        self.nomn_len: dict[int, list[tuple[str, int]]] = {}
        self.case_len: dict[tuple[str, int], list[tuple[str, int]]] = {}
        self.adj: dict[tuple, list[tuple[str, int]]] = {}
        self.adv_len: dict[int, list[tuple[str, int]]] = {}

        self.np: dict[tuple, list[tuple[str, int, bool]]] = {}
        self.past_sing: dict[tuple, list[tuple[str, int, bool]]] = {}
        self.past_plur: dict[int, list[tuple[str, int, bool]]] = {}
        self.n_np: dict[tuple, int] = {}
        self.n_np_tran: dict[tuple, int] = {}
        self.n_past_sing: dict[tuple, int] = {}
        self.n_past_sing_tran: dict[tuple, int] = {}
        self.n_past_plur: dict[int, int] = {}
        self.n_past_plur_tran: dict[int, int] = {}

        closed = {key: int(value) for key, value in payload.get("closed_freq", {}).items()}
        for text, person, number, gender in PRONOUNS:
            freq = closed.get(text, 1)
            key = (person, number, gender, len(text))
            self.pron_groups.setdefault(key, []).append((text, freq))
        self.prep_freq = {prep: closed.get(prep, 1) for prep in PREPS}
        self.eto_freq = closed.get("это", 1)

        nomn_seen: dict[int, dict[str, int]] = {}
        case_seen: dict[tuple[str, int], dict[str, int]] = {}
        for text, case, number, gender, freq in payload["nouns"]:
            freq = int(freq)
            self.noun_feats.setdefault(text, []).append((case, number, gender))
            if case == "nomn":
                group = self.noun_groups.setdefault((number, gender, len(text)), [])
                group.append((text, freq))
                nomn_seen.setdefault(len(text), {})[text] = max(
                    freq, nomn_seen.setdefault(len(text), {}).get(text, 0)
                )
            slot = case_seen.setdefault((case, len(text)), {})
            slot[text] = max(freq, slot.get(text, 0))

        for length, words in nomn_seen.items():
            self.nomn_len[length] = list(words.items())
        for key, words in case_seen.items():
            self.case_len[key] = list(words.items())

        for text, tense, person, number, gender, tran, freq in payload["verbs"]:
            freq = int(freq)
            tran = bool(tran)
            person = person or None
            gender = gender or None
            self.verb_feats.setdefault(text, []).append(
                (tense, person, number, gender, tran)
            )
            item = (text, freq, tran)
            length = len(text)
            if tense == "past" and number == "plur":
                self.past_plur.setdefault(length, []).append(item)
            elif tense == "past":
                self.past_sing.setdefault((gender, length), []).append(item)
            else:
                self.np.setdefault((person, number, length), []).append(item)

        self._index_verb_counts()

        for text, number, gender, freq in payload["adjs"]:
            freq = int(freq)
            self.adj_feats.setdefault(text, []).append((number, gender))
            self.adj.setdefault((number, gender, len(text)), []).append((text, freq))

        for text, freq in payload["advs"]:
            freq = int(freq)
            self.adv_set.add(text)
            self.adv_len.setdefault(len(text), []).append((text, freq))

        self.prep_len: dict[tuple[str, int], list[tuple[str, int]]] = {}
        self.prep_n: dict[tuple[str, int], int] = {}
        lengths = {nlen for _case, nlen in self.case_len}
        for prep, cases in PREPS.items():
            for nlen in lengths:
                items = self._prep_nouns(cases, nlen)
                if items:
                    self.prep_len[(prep, nlen)] = items
                    self.prep_n[(prep, nlen)] = len(items)

        self._pc: dict[tuple[str, int], int] = {}
        self._cc: dict[int, int] = {}
        self._sc: dict[int, int] = {}
        self._tc: dict[int, int] = {}

    def _index_verb_counts(self) -> None:
        for key, items in self.np.items():
            self.n_np[key] = len(items)
            self.n_np_tran[key] = sum(1 for item in items if item[2])
        for key, items in self.past_sing.items():
            self.n_past_sing[key] = len(items)
            self.n_past_sing_tran[key] = sum(1 for item in items if item[2])
        for key, items in self.past_plur.items():
            self.n_past_plur[key] = len(items)
            self.n_past_plur_tran[key] = sum(1 for item in items if item[2])

    def _n_verbs(self, person: str, number: str, gender, vlen: int, tran: bool) -> int:
        if vlen < 2:
            return 0
        if tran:
            total = self.n_np_tran.get((person, number, vlen), 0)
            if number == "plur":
                total += self.n_past_plur_tran.get(vlen, 0)
            elif gender is None:
                total += self.n_past_sing_tran.get(("masc", vlen), 0)
                total += self.n_past_sing_tran.get(("femn", vlen), 0)
            else:
                total += self.n_past_sing_tran.get((gender, vlen), 0)
            return total
        total = self.n_np.get((person, number, vlen), 0)
        if number == "plur":
            total += self.n_past_plur.get(vlen, 0)
        elif gender is None:
            total += self.n_past_sing.get(("masc", vlen), 0)
            total += self.n_past_sing.get(("femn", vlen), 0)
        else:
            total += self.n_past_sing.get((gender, vlen), 0)
        return total

    def _verbs(self, person: str, number: str, gender, vlen: int, tran: bool) -> list:
        if vlen < 2:
            return []
        found = []
        buckets = [self.np.get((person, number, vlen), ())]
        if number == "plur":
            buckets.append(self.past_plur.get(vlen, ()))
        elif gender is None:
            buckets.append(self.past_sing.get(("masc", vlen), ()))
            buckets.append(self.past_sing.get(("femn", vlen), ()))
        else:
            buckets.append(self.past_sing.get((gender, vlen), ()))
        for bucket in buckets:
            for item in bucket:
                if tran and not item[2]:
                    continue
                found.append(item)
        return found

    def _subjects(self):
        for (person, number, gender, slen), group in self.pron_groups.items():
            yield person, number, gender, slen, group
        for (number, gender, slen), group in self.noun_groups.items():
            yield "3per", number, gender, slen, group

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
            return self._count_subject_verb(length, tran=False, gap=1)
        if name == "sneg":
            return self._count_subject_verb(length, tran=False, gap=4)
        if name == "eto":
            return len(self.nomn_len.get(length - 4, ()))
        if name == "nadj":
            return self._count_noun_adj(length)
        if name == "svo":
            return self._count_svo(length)
        if name == "sav":
            return self._count_with_adv(length)
        if name == "sva":
            return self._count_with_adv(length)
        if name == "anv":
            return self._count_adj_noun_verb(length, negated=False)
        if name == "anne":
            return self._count_adj_noun_verb(length, negated=True)
        if name == "svp":
            return self._count_svp(length)
        raise KeyError(name)

    def _count_subject_verb(self, length: int, tran: bool, gap: int) -> int:
        total = 0
        for person, number, gender, slen, group in self._subjects():
            vlen = length - slen - gap
            nv = self._n_verbs(person, number, gender, vlen, tran)
            if nv:
                total += len(group) * nv
        return total

    def _count_noun_adj(self, length: int) -> int:
        total = 0
        for (number, gender, nlen), nouns in self.noun_groups.items():
            adjs = self.adj.get((number, gender, length - nlen - 1), ())
            if adjs:
                total += len(nouns) * len(adjs)
        return total

    def _count_svo(self, length: int) -> int:
        total = 0
        for person, number, gender, slen, group in self._subjects():
            room = length - slen - 2
            for vlen in range(2, room - 1):
                nlen = room - vlen
                if nlen < 2:
                    continue
                nv = self._n_verbs(person, number, gender, vlen, True)
                nn = len(self.case_len.get(("accs", nlen), ()))
                if nv and nn:
                    total += len(group) * nv * nn
        return total

    def _count_with_adv(self, length: int) -> int:
        total = 0
        for person, number, gender, slen, group in self._subjects():
            for alen, advs in self.adv_len.items():
                vlen = length - slen - alen - 2
                nv = self._n_verbs(person, number, gender, vlen, False)
                if nv:
                    total += len(group) * len(advs) * nv
        return total

    def _count_adj_noun_verb(self, length: int, negated: bool) -> int:
        extra = 5 if negated else 2
        total = 0
        for (number, gender, nlen), nouns in self.noun_groups.items():
            for alen, adjs in self._adj_lengths(number, gender):
                vlen = length - alen - nlen - extra
                nv = self._n_verbs("3per", number, gender, vlen, False)
                if nv:
                    total += len(adjs) * len(nouns) * nv
        return total

    def _adj_lengths(self, number: str, gender: str):
        for (anum, agen, alen), adjs in self.adj.items():
            if anum == number and agen == gender:
                yield alen, adjs

    def _count_svp(self, length: int) -> int:
        total = 0
        for person, number, gender, slen, group in self._subjects():
            for vlen in range(2, length):
                nv = self._n_verbs(person, number, gender, vlen, False)
                if not nv:
                    continue
                for prep in PREPS:
                    nlen = length - slen - vlen - len(prep) - 3
                    nn = self.prep_n.get((prep, nlen), 0)
                    if nn:
                        total += len(group) * nv * nn
        return total

    def clause_count(self, length: int) -> int:
        cached = self._cc.get(length)
        if cached is not None:
            return cached
        total = 0
        if length >= 4:
            for name in PATTERNS:
                total += self.pattern_count(name, length)
        self._cc[length] = total
        return total

    def sentence_count(self, length: int) -> int:
        cached = self._sc.get(length)
        if cached is not None:
            return cached
        total = self.clause_count(length - 1) if length >= 5 else 0
        if length >= 4 + 3 + 4:
            for left in range(4, length - 6):
                right = length - 3 - left
                total += self.clause_count(left) * self.clause_count(right)
        self._sc[length] = total
        return total

    def construction_count(self, length: int) -> int:
        """Сколько способов собрать фразу этой длины. Список фраз не строится."""
        cached = self._tc.get(length)
        if cached is not None:
            return cached
        if length <= 0:
            return 0
        total = self.sentence_count(length)
        for head in range(5, length - 5):
            rest = length - head - 1
            head_count = self.sentence_count(head)
            if head_count and rest > 0:
                total += head_count * self.construction_count(rest)
        self._tc[length] = total
        return total

    def sample_text(self, length: int, rng: random.Random) -> str:
        total = self.construction_count(length)
        if total <= 0:
            raise ValueError(f"на длине {length} такая грамматика фразу не собирает")
        options = []
        single = self.sentence_count(length)
        if single:
            options.append((single, length, 0))
        for head in range(5, length - 5):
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
        simple = self.clause_count(length - 1) if length >= 5 else 0
        if simple:
            options.append((simple, length - 1, 0))
        if length >= 11:
            for left in range(4, length - 6):
                right = length - 3 - left
                weight = self.clause_count(left) * self.clause_count(right)
                if weight:
                    options.append((weight, left, right))
        _weight, left, right = _pick(rng, options, lambda row: row[0])
        if right == 0:
            return self._sample_clause(left, rng) + "."
        return self._sample_clause(left, rng) + ", " + self._sample_clause(right, rng) + "."

    def _sample_clause(self, length: int, rng: random.Random) -> str:
        options = []
        for name in PATTERNS:
            count = self.pattern_count(name, length)
            if count:
                options.append((count, name))
        _count, name = _pick(rng, options, lambda row: row[0])
        return self._sample_pattern(name, length, rng)

    def _sample_pattern(self, name: str, length: int, rng: random.Random) -> str:
        if name == "sv":
            return self._sample_subject_verb(length, rng, tran=False, gap=1, middle="")
        if name == "sneg":
            return self._sample_subject_verb(length, rng, tran=False, gap=4, middle="не")
        if name == "eto":
            noun = _word(rng, self.nomn_len[length - 4])
            return f"это {noun}"
        if name == "nadj":
            return self._sample_noun_adj(length, rng)
        if name == "svo":
            return self._sample_svo(length, rng)
        if name == "sav":
            return self._sample_with_adv(length, rng, adverb_first=True)
        if name == "sva":
            return self._sample_with_adv(length, rng, adverb_first=False)
        if name == "anv":
            return self._sample_adj_noun_verb(length, rng, negated=False)
        if name == "anne":
            return self._sample_adj_noun_verb(length, rng, negated=True)
        if name == "svp":
            return self._sample_svp(length, rng)
        raise KeyError(name)

    def _sample_subject_verb(self, length, rng, tran, gap, middle) -> str:
        options = []
        for person, number, gender, slen, group in self._subjects():
            vlen = length - slen - gap
            verbs = self._verbs(person, number, gender, vlen, tran)
            if verbs:
                mass = sum(item[1] for item in group) * sum(item[1] for item in verbs)
                options.append((mass, group, verbs))
        _mass, group, verbs = _pick(rng, options, lambda row: row[0])
        subject = _word(rng, group)
        verb = _word(rng, verbs)
        if middle:
            return f"{subject} {middle} {verb}"
        return f"{subject} {verb}"

    def _sample_noun_adj(self, length, rng) -> str:
        options = []
        for (number, gender, nlen), nouns in self.noun_groups.items():
            adjs = self.adj.get((number, gender, length - nlen - 1), ())
            if adjs:
                mass = sum(item[1] for item in nouns) * sum(item[1] for item in adjs)
                options.append((mass, nouns, adjs))
        _mass, nouns, adjs = _pick(rng, options, lambda row: row[0])
        return f"{_word(rng, nouns)} {_word(rng, adjs)}"

    def _sample_svo(self, length, rng) -> str:
        options = []
        for person, number, gender, slen, group in self._subjects():
            room = length - slen - 2
            subj_mass = sum(item[1] for item in group)
            for vlen in range(2, room - 1):
                nlen = room - vlen
                verbs = self._verbs(person, number, gender, vlen, True)
                objs = self.case_len.get(("accs", nlen), ())
                if verbs and objs:
                    mass = subj_mass * sum(item[1] for item in verbs) * sum(item[1] for item in objs)
                    options.append((mass, group, verbs, objs))
        _mass, group, verbs, objs = _pick(rng, options, lambda row: row[0])
        return f"{_word(rng, group)} {_word(rng, verbs)} {_word(rng, objs)}"

    def _sample_with_adv(self, length, rng, adverb_first: bool) -> str:
        options = []
        for person, number, gender, slen, group in self._subjects():
            subj_mass = sum(item[1] for item in group)
            for alen, advs in self.adv_len.items():
                vlen = length - slen - alen - 2
                verbs = self._verbs(person, number, gender, vlen, False)
                if verbs:
                    mass = subj_mass * sum(item[1] for item in advs) * sum(item[1] for item in verbs)
                    options.append((mass, group, advs, verbs))
        _mass, group, advs, verbs = _pick(rng, options, lambda row: row[0])
        subject = _word(rng, group)
        adverb = _word(rng, advs)
        verb = _word(rng, verbs)
        if adverb_first:
            return f"{subject} {adverb} {verb}"
        return f"{subject} {verb} {adverb}"

    def _sample_adj_noun_verb(self, length, rng, negated: bool) -> str:
        extra = 5 if negated else 2
        options = []
        for (number, gender, nlen), nouns in self.noun_groups.items():
            noun_mass = sum(item[1] for item in nouns)
            for alen, adjs in self._adj_lengths(number, gender):
                vlen = length - alen - nlen - extra
                verbs = self._verbs("3per", number, gender, vlen, False)
                if verbs:
                    mass = noun_mass * sum(item[1] for item in adjs) * sum(item[1] for item in verbs)
                    options.append((mass, adjs, nouns, verbs))
        _mass, adjs, nouns, verbs = _pick(rng, options, lambda row: row[0])
        adjective = _word(rng, adjs)
        noun = _word(rng, nouns)
        verb = _word(rng, verbs)
        if negated:
            return f"{adjective} {noun} не {verb}"
        return f"{adjective} {noun} {verb}"

    def _sample_svp(self, length, rng) -> str:
        options = []
        for person, number, gender, slen, group in self._subjects():
            subj_mass = sum(item[1] for item in group)
            for vlen in range(2, length):
                verbs = self._verbs(person, number, gender, vlen, False)
                if not verbs:
                    continue
                verb_mass = sum(item[1] for item in verbs)
                for prep in PREPS:
                    nlen = length - slen - vlen - len(prep) - 3
                    nouns = self.prep_len.get((prep, nlen), ())
                    if nouns:
                        mass = subj_mass * verb_mass * sum(item[1] for item in nouns) * self.prep_freq[prep]
                        options.append((mass, group, verbs, prep, nouns))
        _mass, group, verbs, prep, nouns = _pick(rng, options, lambda row: row[0])
        return f"{_word(rng, group)} {_word(rng, verbs)} {prep} {_word(rng, nouns)}"

    def _prep_nouns(self, cases: frozenset[str], nlen: int) -> list[tuple[str, int]]:
        merged: dict[str, int] = {}
        for case in cases:
            for text, freq in self.case_len.get((case, nlen), ()):
                merged[text] = max(freq, merged.get(text, 0))
        return list(merged.items())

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
        if not body or body[0] == " " or body[-1] == " " or "  " in body:
            return False
        if "." in body:
            return False
        if "," in body:
            if body.count(", ") != 1 or body.count(",") != 1:
                return False
            left, right = body.split(", ")
            return self._clause(left) and self._clause(right)
        return self._clause(body)

    def _clause(self, body: str) -> bool:
        words = body.split(" ")
        if not words or any(not self._is_word(word) for word in words):
            return False
        size = len(words)
        if size == 2:
            return self._ok_eto(words) or self._ok_sv(words) or self._ok_nadj(words)
        if size == 3:
            return (
                self._ok_sneg(words)
                or self._ok_anv(words)
                or self._ok_sav(words)
                or self._ok_sva(words)
                or self._ok_svo(words)
            )
        if size == 4:
            return self._ok_anne(words) or self._ok_svp(words)
        return False

    def _is_word(self, word: str) -> bool:
        return bool(word) and all(symbol in _LETTERS for symbol in word)

    def _subjects_of(self, word: str) -> list[tuple[str, str, str | None]]:
        found = []
        pronoun = PRONOUN.get(word)
        if pronoun is not None:
            found.append(pronoun)
        for case, number, gender in self.noun_feats.get(word, ()):
            if case == "nomn":
                found.append(("3per", number, gender))
        return found

    def _verb_ok(self, word: str, person: str, number: str, gender, tran: bool) -> bool:
        for tense, vperson, vnumber, vgender, vtran in self.verb_feats.get(word, ()):
            if tran and not vtran:
                continue
            if tense == "past":
                if number == "plur" and vnumber == "plur":
                    return True
                if number == "sing" and vnumber == "sing":
                    if gender is None and vgender in {"masc", "femn"}:
                        return True
                    if gender is not None and vgender == gender:
                        return True
            elif vperson == person and vnumber == number:
                return True
        return False

    def _ok_sv(self, words: list[str]) -> bool:
        return any(
            self._verb_ok(words[1], person, number, gender, False)
            for person, number, gender in self._subjects_of(words[0])
        )

    def _ok_sneg(self, words: list[str]) -> bool:
        if words[1] != "не":
            return False
        return any(
            self._verb_ok(words[2], person, number, gender, False)
            for person, number, gender in self._subjects_of(words[0])
        )

    def _ok_eto(self, words: list[str]) -> bool:
        if words[0] != "это":
            return False
        return any(case == "nomn" for case, _number, _gender in self.noun_feats.get(words[1], ()))

    def _ok_nadj(self, words: list[str]) -> bool:
        return self._noun_adj(words[0], words[1])

    def _noun_adj(self, noun: str, adjective: str) -> bool:
        for case, number, gender in self.noun_feats.get(noun, ()):
            if case != "nomn":
                continue
            for anumber, agender in self.adj_feats.get(adjective, ()):
                if anumber == number and agender == gender:
                    return True
        return False

    def _ok_svo(self, words: list[str]) -> bool:
        if not any(case == "accs" for case, _number, _gender in self.noun_feats.get(words[2], ())):
            return False
        return any(
            self._verb_ok(words[1], person, number, gender, True)
            for person, number, gender in self._subjects_of(words[0])
        )

    def _ok_sav(self, words: list[str]) -> bool:
        if words[1] not in self.adv_set:
            return False
        return any(
            self._verb_ok(words[2], person, number, gender, False)
            for person, number, gender in self._subjects_of(words[0])
        )

    def _ok_sva(self, words: list[str]) -> bool:
        if words[2] not in self.adv_set:
            return False
        return any(
            self._verb_ok(words[1], person, number, gender, False)
            for person, number, gender in self._subjects_of(words[0])
        )

    def _ok_anv(self, words: list[str]) -> bool:
        return self._adj_noun_verb(words[0], words[1], words[2])

    def _ok_anne(self, words: list[str]) -> bool:
        return words[2] == "не" and self._adj_noun_verb(words[0], words[1], words[3])

    def _adj_noun_verb(self, adjective: str, noun: str, verb: str) -> bool:
        for case, number, gender in self.noun_feats.get(noun, ()):
            if case != "nomn":
                continue
            if not any(
                anumber == number and agender == gender
                for anumber, agender in self.adj_feats.get(adjective, ())
            ):
                continue
            if self._verb_ok(verb, "3per", number, gender, False):
                return True
        return False

    def _ok_svp(self, words: list[str]) -> bool:
        cases = PREPS.get(words[2])
        if cases is None:
            return False
        if not any(case in cases for case, _number, _gender in self.noun_feats.get(words[3], ())):
            return False
        return any(
            self._verb_ok(words[1], person, number, gender, False)
            for person, number, gender in self._subjects_of(words[0])
        )


def load_lexicon(path: Path | None = None) -> Lexicon:
    if path is None:
        path = Path(__file__).with_name("lexicon.json")
    if not path.exists():
        raise FileNotFoundError(f"нет словаря {path.name}. Соберите его командой: python build_lexicon.py")
    payload = json.loads(path.read_text(encoding="utf-8"))
    return Lexicon(payload)
