# Karta danych: synthetic-codex-demo-v1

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

Następny krok WG-008: osobny katalog `data/curated/`, różnorodne przykłady, weryfikacja
etykiet i nowe grupy. Prywatne dane trzymaj w ignorowanym `data/private/`; nie dodawaj ich
do repozytorium wraz z przykładami publicznymi.

---

# Karta danych: synthetic-curated-v1 (WG-008, zbiór zamrożony v1)

- Autor: Muse Spark i OpenCode (model darmowy), na zlecenie Macieja, 2026-10-10.
  Przykłady w całości jawnie syntetyczne, napisane ręcznie na potrzeby ćwiczenia.
- Pochodzenie: brak danych prywatnych, brak wiadomości użytkownika, brak detektora
  języka, brak kopiowania demo. Czytano wyłącznie `data/demo/train.jsonl`
  i `data/demo/validation.jsonl` (poziom scenariuszy, żeby ich nie powielać);
  `data/demo/test.jsonl` nie był otwierany przy tworzeniu danych.
- Powiązanie z demo: nowe scenariusze (m.in. notatka sąsiada, forum rowerowe,
  ulotka leku, pismo urzędowe, menu, dedykacja, ekspres, abstrakt, Koszyk/pytest,
  Flask, CI, raport sprzedaży w SQL, pierogi, dentysta, knajpa), celowo inne obiekty
  niż w demo train/val. Pojedyncze generyczne ramy pytań ("w jakim języku",
  "przetłumacz ... na ...") powtarzają się z natury języka poleceń — patrz ograniczenia.
- Zakres: pięć etykiet wg taksonomii v1 (`docs/taxonomy.md`); polecenia po polsku.
- Liczebność: 250 rekordów, po 50 na klasę (minimum z karty WG-008 spełnione).
  `train`: 150 (po 30 na klasę). `validation`: 50 (po 10 na klasę).
  `test`: 50 (po 10 na klasę). Każdy podział zawiera wszystkie pięć klas.
- Grupy: 50 rodzin parafraz (`cur-<etykieta>-<NN>`, po 10 na klasę), każda po
  5 wariantów (pytanie, rozkaz, literówka, negacja, wariant długi/złożony).
  Grupowanie wykonano PRZED podziałem, po znaczeniu/scenariuszu, nie wyłącznie
  po identycznym zdaniu. Każda rodzina w całości w jednym podziale.
- Podział: odtwarzalny, seed 42, orientacyjnie 60/20/20 (faktycznie 150/50/50).
  Metoda: jeden współdzielony `random.Random(42)`, etykiety w kolejności LABELS
  (`code_help`, `detect_language`, `other`, `summarize`, `translate`); na etykietę
  tasowanie 10 grup i przypisanie 6/2/2 do train/validation/test.
  Rzeczywiste grupy w `data/curated/split-manifest.json`. Pliki posortowane po `id`.
- Fingerprinty (funkcja `fingerprint` z `src/windup_gate/data.py`):
  - `train`: `1eeb5657d43e5b2dad0aa8efe97187f0c93483cda71339ff90bc6d9152baf2a7`
  - `validation`: `7e19e7c227af6f886f3d56c01e9adbc280699be355657f270ef501302826823b`
  - `test`: `1ac79fe81b31c6a2f7d54f973d56fd40a8f8b2f0bea3d1bafe7d2a8e444592b3`
- Kontrola: `load_splits(Path('data/curated'))` przechodzi (format, unikalne ID
  i znormalizowane teksty, brak przecieków grup, komplet klas w podziałach).
  Zero dokładnych (znormalizowanych) duplikatów wobec demo train/val.
  Generyczne 3-gramy ("w jakim języku", "z polskiego na") powtarzają się między
  podziałami jako naturalne ramy języka poleceń — nie są to te same scenariusze.
- Język poleceń: polski, w tym skróty ("TL;DR"), literówki celowe, pytania
  i rozkazy, teksty krótkie (2–3 słowa) i długie (opisy wielozdaniowe).
  `code_help` zawsze z jawnym kontekstem programistycznym (Python, JavaScript,
  TypeScript, C++, Java, SQL, Flask, pytest, CI). Zadania złożone/wielointencyjne
  i zależne od historii etykietowano jako `other` zgodnie z taksonomią.
- Warunki użycia: wyłącznie do ćwiczeń procesu (trening na `train`, dobór progów
  na `validation`). Zbiór `test` jest odłożony do zamrożonej oceny — nie wolno go
  używać do strojenia ani dopisywania reguł. Dopisanie danych wymaga nowej wersji
  (v2), nie dopisywania do v1.
- Przegląd człowieka: OCZEKUJĄCY. Nikt (Maciej ani nikt inny) nie zweryfikował
  etykiet. Zbiór nie jest "human reviewed" i nie wolno go tak oznaczać.
  Lista pytań i instrukcja przeglądu: `docs/data-review.md`.
- Ograniczenia: syntetyczny, od jednego autora (AI), stylistycznie węższy niż
  realne dane; brak rzeczywistych wiadomości użytkownika, więc nie usuwa blokady
  "brak danych realnych" ani nie dowodzi jakości na produkcji. Nie odzwierciedla
  częstości intencji. Podział chroni przed przeciekiem grup, ale nie przed
  powtarzalnością generycznych ram fraz — model może wykorzystać same ramki.
  Literówki są celowe i nieliczne; negacje/złożoność pokrywają tylko przykłady
  z taksonomii. Szczegóły trudnych etykiet: `docs/data-review.md`.
