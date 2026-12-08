# Karty danych

Opis pochodzenia, podziału i ograniczeń zbiorów używanych w projekcie. Status przeglądu
i pytania do etykiet są w [data-review.md](data-review.md).

## synthetic-codex-demo-v1

- Autor: Codex, przykłady wygenerowane na potrzeby uruchomienia projektu 2026-10-09.
- Pochodzenie: syntetyczne polecenia; nie są pobranymi wiadomościami ani zbiorem użytkownika.
- Zakres: pięć etykiet intencji; polecenia w języku polskim.
- Liczebność: 100 rekordów, po 20 na klasę.
- Podział: 60 treningowych, 20 walidacyjnych, 20 testowych; klasy zrównoważone w każdym.
- Grupy: 50 par przykładów, każda para przypisana do jednego podzbioru.
- Zastosowanie: sprawdzenie technicznego procesu uczenia, zapisu, predykcji i raportowania.

Każdy plik JSONL ma pola `id`, `text`, `label`, `group_id`, `source`.
Parafrazy lub warianty tego samego zadania powinny mieć wspólne `group_id`, również po
dodaniu nowych danych. Walidator wykrywa powtórzone ID, znormalizowane teksty i grupy
przeciekające między podzbiorami. Nie wykrywa wszystkich podobieństw semantycznych;
grupowanie wymaga przeglądu człowieka.

Zbiór jest mały, sztuczny i stylistycznie jednorodny. Nie odzwierciedla częstości intencji,
długich promptów, historii rozmów ani rozkładu rzeczywistych użytkowników. Także przykłady
walidacyjne pochodzą od tego samego generatora, więc nie są niezależnym audytem jakości.

W modelu wektoryzer jest dopasowany wyłącznie do `train`. Przykłady walidacyjne służą
obserwacji zachowania. Wynik końcowego `test` nie został wyliczony podczas startu projektu;
walidator odczytuje go tylko w celu kontroli schematu i przecieków.

## synthetic-opencode-curated-v1

- Autor: OpenCode, syntetyczne przykłady przygotowane 2026-12-08 w ramach WG-008.
- Pochodzenie: polecenia napisane przez agenta OpenCode po polsku na potrzeby ćwiczenia.
  Nie są wiadomościami użytkowników, nie pochodzą z repo detektora języka i nie zawierają
  danych prywatnych ani osób trzecich.
- Warunki użycia: zbiór edukacyjny w tym repozytorium. Repozytorium nie ma osobnej
  licencji; nie zakładaj prawa do redystrybucji poza projektem.
- Liczebność: 250 rekordów, po 50 na każdą z pięciu etykiet.
- Podział: 150 `train` / 50 `validation` / 50 `test`, po 30/10/10 na klasę.
- Grupy: 25 grup na klasę, po dwie parafrazy. Grupa nigdy nie przechodzi między podziałami;
  po podziale jest 75 grup treningowych, 25 walidacyjnych i 25 testowych.
- Język poleceń: polski. Zbiór zawiera pytania, literówki, negacje, zadania złożone,
  nieobsługiwane prośby i polecenia zależne od historii. Etykiety wynikają z
  [taksonomii](taxonomy.md), nie z predykcji obecnego modelu.
- Seed i podział: `20261208`. Dla każdej etykiety indeksy grup są sortowane według
  `sha256(f"{seed}:{label}:{index}")`; pierwsze 15 grup trafia do `train`, kolejne 5 do
  `validation`, ostatnie 5 do `test`. Dokładne przypisanie grup jest w
  [manifest.json](../data/curated/manifest.json).
- Budowa: [build.py](../data/curated/build.py) odtwarza pliki JSONL i manifest.
  Zbiór jest zamrożony przed eksperymentami; zmiana danych wymaga nowej wersji
  i nowego katalogu, nie edycji plików w miejscu.
- Fingerprinty `load_splits()` (SHA-256 uporządkowanych rekordów):
  - `train`: `8d5649c0d8ece1fca3a5d783f1ae9dcfddb0f5f043835b7526c370a38ec13d7f`
  - `validation`: `df1cd2e40b3b639e69a59c26ee08d13633cf6aafeb77d4a953d4cf4cabcae837`
  - `test`: `8f73ef8229ea669a3715c20bc2f255cffb1dfc2881cc262fdfcff5e372ef3ab3`
- Kontrola: `load_splits()` przyjął wszystkie trzy pliki; każdy podział ma wszystkie
  pięć klas, grupy nie przeciekają, w zbiorze nie ma zduplikowanych znormalizowanych
  tekstów. Porównanie z demo: 0 wspólnych znormalizowanych tekstów. Kontrola podobieństwa
  wyrazowego (Jaccard) znalazła 11 par z wynikiem co najmniej 0,6; 9 z nich jest w tym
  samym podziale, a 2 między podziałami to wspólne szablony o różnych zadaniach
  („podtytuły” vs „wiadomość”, „docstring” vs „testy”). Nie skopiowano rekordów, ale przy
  łączeniu demo i curated trzeba zgrupować rodziny semantyczne przed nowym podziałem.
- Przegląd człowieka: **oczekuje**. Zbiór jest syntetyczny i nie został sprawdzony przez
  Macieja. Nie używaj go jako dowodu jakości na rzeczywistych wiadomościach.

Zbiór `curated` jest większy i bardziej różnorodny od demo, ale nadal pochodzi od jednego
autora (agenta) i jednego stylu. 250 przykładów to rozmiar ćwiczenia, nie dowód
reprezentatywności. Nie trenuj na nim automatycznie następnego modelu w ramach WG-008
i nie oceniaj końcowego `test` bez zamrożonego protokołu.
