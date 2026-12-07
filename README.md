# Babilon-Library

Ноутбук про библиотеку всех строк заданной длины и про то, что номер строки уже является самой строкой. Рядом — тот же приём для картинки из четырёх пикселей.

A notebook about the library of every string of a fixed length, and about the fact that a string’s number already is the string. The same device is then applied to a four-pixel picture.

Нидерландская версия — в папке `nl/`: 26 букв, пробел, запятая и точка, грамматика нидерландских фраз. Ноутбук `nl/babilon_library.ipynb`, описание `nl/README.md`.

The Dutch version lives in `nl/`: 26 letters, a space, a comma and a period, and a grammar of Dutch phrases. Notebook: `nl/babilon_library.ipynb`. Notes: `nl/README.md`.

## Русский

Алфавит фиксирован и упорядочен: 33 строчные русские буквы (ё сразу после е), пробел, запятая и точка. Это 36 знаков. Строка длины 10 — запись числа в системе с основанием 36, слева направо, от старшего разряда к младшему. У каждой строки ровно один номер, у каждого номера ровно одна строка. Номер 0 — `аааааааааа`. Всего адресов

\[
36^{10} = 3\,656\,158\,440\,062\,976.
\]

Полка из всех строк не строится и не хранится. `to_index` читает одну строку в число, `from_index` восстанавливает строку из числа. Та же пара функций работает для длины 30 и 100: меняется только величина номера. У самого большого адреса длины 10 — 16 цифр, длины 30 — 47, длины 100 — 156.

Дальше в ноутбуке стоит фильтр фраз. Строка проходит его, если она читается как короткая фраза: слова есть в словаре словоформ, сходятся род, число, лицо и падеж, запятая стоит между частями, точка заканчивает фразу. Словарь — частые русские формы из [FrequencyWords](https://github.com/hermitdave/FrequencyWords) (русский список 2018 года) с разбором OpenCorpora через pymorphy3; готовый файл — `lexicon.json`. Подходящие фразы списком не хранятся: грамматика собирает одну фразу нужной длины и сразу считает её номер в полной библиотеке. На длине 100 несколько коротких предложений склеиваются так, чтобы сумма длин была ровно 100.

Фильтр проверяет грамматическую возможность. Фразу вроде «дорога поёт» он пропустит. Повседневный смысл отсюда не следует. Частые слова выбираются чаще, схема фразы — пропорционально числу способов её собрать. Повторить выборку можно числом в `PHRASE_SEED`.

Последняя ячейка переносит ту же запись на изображение 2×2. Пиксели читаются слева направо и сверху вниз. При двух цветах, бумаге и туши, картинок ровно 16, и ноутбук рисует их все. При 256 оттенках серого формула та же, картинок \(256^4 = 4\,294\,967\,296\); показана одна.

### Как открыть

Откройте `babilon_library.ipynb` из этой папки и выполните все ячейки. Для фильтра нужны `meaningful.py` и `lexicon.json` рядом с ноутбуком. Пересобирать словарь не требуется.

Чтобы собрать `lexicon.json` заново:

```bash
pip install pymorphy3
python build_lexicon.py
```

Скрипт скачает частотный список и перезапишет словарь.

### Файлы

| Файл | Зачем |
| --- | --- |
| `babilon_library.ipynb` | адреса строк, фильтр фраз, четыре пикселя |
| `meaningful.py` | сборка и проверка фразы фиксированной длины |
| `lexicon.json` | словоформы с грамматическими признаками |
| `build_lexicon.py` | пересборка словаря |

## English

The alphabet is fixed and ordered: the 33 lowercase Russian letters (ё immediately after е), a space, a comma, and a period. That is 36 symbols. A string of length 10 is a base-36 numeral, read left to right from the highest place to the lowest. Each string has one number, and each number has one string. Number 0 is `аааааааааа`. There are

\[
36^{10} = 3\,656\,158\,440\,062\,976
\]

addresses.

The shelf of all strings is never built or stored. `to_index` turns one string into a number, and `from_index` turns that number back into the string. The same pair of functions works for length 30 and length 100; only the size of the number changes. The largest address has 16 digits at length 10, 47 digits at length 30, and 156 digits at length 100.

The notebook then adds a phrase filter. A string passes when it can be read as a short phrase: every word is in a dictionary of word forms, gender, number, person, and case agree, a comma stands between clauses, and a period ends the phrase. The dictionary is frequent Russian forms from [FrequencyWords](https://github.com/hermitdave/FrequencyWords) (the 2018 Russian list), tagged with OpenCorpora through pymorphy3. The prepared file is `lexicon.json`. Passing phrases are not stored as a list. The grammar builds one phrase of the requested length and immediately computes its address in the full library. At length 100, several short sentences are joined so their lengths sum to exactly 100.

The filter checks grammatical possibility. It will accept a sentence such as “the road sings.” Everyday sense does not follow. Frequent words are drawn more often, and a phrase pattern is drawn in proportion to how many ways it can be filled. Set `PHRASE_SEED` to repeat a sample.

The last cell applies the same notation to a 2×2 image. Pixels are read left to right, then top to bottom. With two colors, paper and ink, there are exactly 16 pictures, and the notebook draws all of them. With 256 shades of gray the formula is unchanged and there are \(256^4 = 4\,294\,967\,296\) pictures; one of them is shown.

### How to open it

Open `babilon_library.ipynb` from this folder and run all cells. The filter needs `meaningful.py` and `lexicon.json` beside the notebook. Rebuilding the dictionary is unnecessary.

To rebuild `lexicon.json`:

```bash
pip install pymorphy3
python build_lexicon.py
```

The script downloads the frequency list and overwrites the dictionary.

### Files

| File | Role |
| --- | --- |
| `babilon_library.ipynb` | string addresses, the phrase filter, four pixels |
| `meaningful.py` | builds and checks a phrase of a fixed length |
| `lexicon.json` | word forms with grammatical features |
| `build_lexicon.py` | rebuilds the dictionary |
