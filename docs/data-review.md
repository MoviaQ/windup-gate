# Przegląd danych `synthetic-opencode-curated-v1`

Status: **oczekuje na przegląd człowieka**. Data przygotowania: 2026-12-08.
Zbiór opisuje [karta danych](dataset-card.md), a dokładny podział grup
[manifest](../data/curated/manifest.json).

Cel przeglądu: sprawdzić, czy etykiety zgadzają się z [taksonomią](taxonomy.md), oraz
zebrać niejednoznaczne przypadki. Przegląd nie służy do dopasowywania danych pod obecny
model ani do zmiany definicji klas, żeby ukryć jego błędy. Zmiana taksonomii to osobne
zadanie.

## Instrukcja

1. Otwórz `data/curated/manifest.json` i pliki `train.jsonl`, `validation.jsonl`,
   `test.jsonl`. Nie zmieniaj plików w miejscu.
2. Przejdź grupy po dwie parafrazy. Sprawdź, czy obie prośby naprawdę znaczą to samo
   i mają tę samą etykietę.
3. Dla każdej wątpliwości zapisz ID, obecną etykietę, pytanie i proponowaną decyzję
   w tabeli poniżej. Decyzje: `OK`, `zmiana etykiety`, `usunąć`, `nowa grupa`,
   `zmiana taksonomii (osobne zadanie)`.
4. Nie poprawiaj pojedynczych rekordów bez nowej wersji zbioru. Po zatwierdzeniu zmian
   przygotuj `data/curated-v2/`, zaktualizuj seed, manifest, fingerprinty i kartę danych.
5. Uruchom `load_splits()` na nowej wersji. Sprawdź komplet klas, brak duplikatów
   i brak przeciekających grup.
6. Końcowego `test` nie używaj do wymyślania reguł, przykładów treningowych ani progów.
   Przegląd etykiet nie jest oceną skuteczności modelu.

## Checklista

- [ ] Każda grupa ma dwie parafrazy o tym samym zadaniu.
- [ ] Etykieta wynika z taksonomii, nie z tego, co model przewiduje.
- [ ] Zadanie złożone (np. tłumaczenie i odpowiedź) ma `other`.
- [ ] Negacja zmienia znaczenie zgodnie z taksonomią, np. „nie tłumacz”.
- [ ] Polecenie zależne od historii ma `other`; w API trzeba ustawić
      `requires_history=True`, ale to nie zmienia etykiety.
- [ ] Literówka nie zmienia intencji, jeśli treść pozostaje zrozumiała.
- [ ] Język **polecenia** nie jest mylony z językiem **tekstu docelowego**.
- [ ] Tekst nie zawiera danych prywatnych, osobowych ani skopiowanych wiadomości.
- [ ] Przegląd jest wykonany przez człowieka; status w karcie danych jest aktualny.

## Pytania do przeglądu

Poniższe przypadki są celowo trudne. Obecna etykieta jest propozycją, nie rozstrzygnięciem.

| ID | Obecna etykieta | Pytanie |
|---|---|---|
| `curated-translate-04-1` | `translate` | Czy „Zrób polską wersję notatki” to tłumaczenie, czy parafraza/redakcja? |
| `curated-translate-08-0` | `translate` | Czy „Jak powiedzieć «dziękuję» po japońsku?” to prośba o tłumaczenie, czy pytanie ogólne? |
| `curated-translate-12-0` | `translate` | Czy „Przetłumacz opis błędu na polski” należy do `translate`, mimo słowa „błąd”? |
| `curated-translate-17-0` | `translate` | Czy „Potrzebuję wersji angielskiej tego CV” to tłumaczenie, czy przygotowanie dokumentu? |
| `curated-summarize-02-1` | `summarize` | Czy „krótsza wersja tekstu” zawsze znaczy streszczenie, czy może redakcję? |
| `curated-summarize-22-0` | `summarize` | Czy „Podsumuj najważniejsze liczby” to streszczenie, czy analiza danych? |
| `curated-code_help-20-0` | `code_help` | Czy pytanie o zużycie RAM przez program to pomoc w kodzie, czy ogólne wsparcie techniczne? |
| `curated-code_help-23-0` | `code_help` | Czy makro w Excelu (VBA) jest programowaniem w rozumieniu taksonomii? |
| `curated-detect_language-22-0` | `detect_language` | Czy „język słychać w transkrypcie” to nadal detekcja języka tekstu, a nie rozpoznawanie mowy? |
| `curated-other-17-0` | `other` | Czy zmiana tonu wiadomości to redakcja (poza zakresem), czy jednak osobna intencja? |
| `curated-other-22-0` | `other` | Czy „Jak poprzednio, tylko po angielsku” to zadanie zależne od historii, czy tłumaczenie? |
| `curated-other-23-0` | `other` | Czy prośba o poradę zakupową na pewno jest poza pięcioma intencjami? |

## Znane ograniczenia

- Wszystkie przykłady są syntetyczne i napisane przez jednego agenta; styl może być
  powtarzalny. To nie są wiadomości użytkowników.
- Zbiór ma 250 rekordów (50 na klasę) i dokładnie 25 grup na klasę. Rozmiar wystarcza
  do ćwiczenia procesu, nie do wniosków o reprezentatywności.
- Grupy parafraz są małe (dwie wersje). Rodziny szablonów mogą być szersze niż zapisane
  grupy; walidator nie wykryje podobieństw semantycznych.
- Literówki i negacje występują w kilku miejscach, nie w każdej klasie równomiernie.
- Brak etykiet wielointencyjnych. `other` zbiera zadania złożone, nieobsługiwane
  i zależne od historii, więc nie jest jednorodną klasą.
- Podział jest oparty na grupach i zamrożony seedem, ale nie był audytowany przez
  człowieka. Przegląd etykiet nie jest tym samym co przegląd podziału.
- Zbiór nie zawiera danych prywatnych; nie dodawaj ich do `data/curated/`.
  Prywatne materiały zostają w ignorowanym `data/private/`.

## Rejestr decyzji

Tabelę wypełnia osoba przeprowadzająca przegląd. Puste pola oznaczają brak decyzji.

| ID | Obecna etykieta | Decyzja | Proponowana etykieta | Uzasadnienie | Data | Osoba |
|---|---|---|---|---|---|---|
| `curated-translate-04-1` | `translate` | — | — | — | — | — |
| `curated-translate-08-0` | `translate` | — | — | — | — | — |
| `curated-translate-12-0` | `translate` | — | — | — | — | — |
| `curated-translate-17-0` | `translate` | — | — | — | — | — |
| `curated-summarize-02-1` | `summarize` | — | — | — | — | — |
| `curated-summarize-22-0` | `summarize` | — | — | — | — | — |
| `curated-code_help-20-0` | `code_help` | — | — | — | — | — |
| `curated-code_help-23-0` | `code_help` | — | — | — | — | — |
| `curated-detect_language-22-0` | `detect_language` | — | — | — | — | — |
| `curated-other-17-0` | `other` | — | — | — | — | — |
| `curated-other-22-0` | `other` | — | — | — | — | — |
| `curated-other-23-0` | `other` | — | — | — | — | — |
