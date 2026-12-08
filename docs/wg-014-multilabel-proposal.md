# WG-014 — propozycja: wiele etykiet intencji

Status: **propozycja do decyzji**. Nie zaimplementowano modelu, danych ani zmian API.
Data: 2026-12-08. Zakres: pierwszy podproblem — wiele etykiet. Dodatkowy język
poleceń jest osobnym, późniejszym etapem.

## 1. Problem

Obecny model zwraca jedną etykietę z pięciu. Przez to zadania złożone trafiają do
`other`, nawet jeśli jedna część jest obsługiwana. Przykłady z `data/curated`:

| ID | Tekst | Obecna etykieta | Propozycja etykiet |
|---|---|---|---|
| `curated-other-02-0` | Przetłumacz ofertę i napisz mail zwrotny | `other` | `translate`, `other` |
| `curated-other-03-0` | Streść raport i przygotuj prezentację | `other` | `summarize`, `other` |
| `curated-other-12-0` | Przetłumacz i streść ten sam dokument | `other` | `translate`, `summarize` |
| `curated-other-21-0` | Streść, przetłumacz i wyślij raport | `other` | `summarize`, `translate`, `other` |

`other` w propozycji nie musi być wyłączne: oznacza część poza zakresem, zależną od
historii albo niejednoznaczną. To ważna decyzja projektowa; alternatywa to traktowanie
`other` jako etykiety wykluczającej wszystkie pozostałe.

## 2. Proponowana taksonomia

Pięć obecnych etykiet zostaje bez zmian. Zmienia się **liczba etykiet na przykład**:

- `labels` to niepusty, posortowany zbiór etykiet z `{detect_language, translate,
  summarize, code_help, other}`.
- `other` może współwystępować z etykietą obsługiwaną. Wtedy polityka i tak wybiera
  fallback, ale evaluator widzi, którą część rozpoznaliśmy.
- `requires_history` pozostaje polem `Request`, nie etykietą.
- Pytanie teoretyczne bez kodu, zwykła rozmowa i zadania poza pięcioma intencjami nadal
  dostają `other`.
- Nie dodajemy nowych intencji (np. „napisz odpowiedź”) w tym etapie. To osobna
  taksonomia i osobny zbiór danych.

Granice etykiet:

- `translate` + `summarize` = dwa zadania, nie `other` tylko dlatego, że są dwa.
- `translate` + „napisz odpowiedź” = `translate` + `other`, bo odpowiedź nie jest
  obsługiwaną intencją.
- „Nie tłumacz, tylko streść” = `summarize`; negacja wyłącza tłumaczenie.
- „Zrób tak jak wcześniej, tylko po angielsku” = `other` (+ `requires_history=True`),
  bo zależy od historii i od niejednoznacznego kontekstu.
- `detect_language` może współwystępować z `translate`, jeśli prośba naprawdę zawiera
  oba zadania; nie zgadujemy intencji z języka tekstu docelowego.

## 3. Format danych v2

Nowy katalog, bez modyfikowania `data/curated/`: `data/multilabel-v1/`.

```json
{"id":"ml-0001","text":"Przetłumacz umowę i streść najważniejsze punkty","labels":["summarize","translate"],"group_id":"ml-para-001","source":"synthetic-multilabel-v1","requires_history":false}
```

Zasady:

- `labels` zamiast `label`; lista niepusta, bez duplikatów, posortowana.
- `group_id` grupuje parafrazy i tłumaczenia tego samego przykładu; grupa nie może
  przechodzić między podziałami.
- `requires_history` jest jawnym polem danych tylko do adnotacji; API nadal używa
  `Request.requires_history`.
- Podział 60/20/20 grup, seed i fingerprinty zapisane w manifeście.
- Osobny `test`, zamrożony przed eksperymentami; nie używamy go do strojenia progów.
- Minimum na start: 30–40 przykładów na etykietę, w tym co najmniej 20 przykładów
  wieloetykietowych i 10 bez pasującej intencji. To rozmiar ćwiczenia, nie dowód
  reprezentatywności.
- Przegląd człowieka obowiązkowy; status „oczekuje” w karcie danych, dopóki nie zostanie
  wykonany.

## 4. Kontrakt API i migracja

Proponowana zmiana jest rozszerzeniem, nie cichym zastąpieniem:

- `Prediction` dostaje `labels: tuple[str, ...]` oraz `label` jako pole zgodności
  (pierwsza etykieta według stałej kolejności albo `other`, jeśli występuje).
  Stare pola `score`, `margin`, `scores` zostają; `scores` nadal mapuje etykietę na
  wynik, a próg polityki działa per etykieta.
- `Decision` dostaje `handlers: tuple[str, ...]`; dla jednej etykiety ma jeden element,
  dla wielu — listę kandydatów. `completed` pozostaje `False` dla `assist` i `fallback`.
- `Policy` dostaje próg per etykieta i regułę „jeśli `other` jest w `labels`, fallback”.
  Domyślne progi nie zmieniają się bez osobnej decyzji.
- Artefakt modelu: nowy `schema_version=3` z listą etykiet i progami; schema 1/2 nadal
  się wczytują i zwracają jednoelementową listę `labels`.
- `evaluate()` dostaje metryki wieloetykietowe i nadal zwraca stare pola dla zgodności.

Kolejność wdrożenia:

1. Dane i przegląd etykiet (bez modelu).
2. Typy i odczyt artefaktów z kompatybilnością.
3. Trening `OneVsRestClassifier`/wieloetykietowa regresja logistyczna na TF-IDF.
4. Evaluator: subset accuracy, hamming loss, per-label precision/recall/F1, micro/macro,
   recall@k i coverage przy progach.
5. Routing i testy `assist`/`fallback`, bez wykonania nowych zadań.
6. Dopiero potem decyzja o dodatkowym języku poleceń.

## 5. Metryki odbioru

- Subset accuracy (cały zbiór etykiet poprawny).
- Hamming loss (udział błędnych etykiet).
- Per-label precision, recall i F1, osobno dla każdej z pięciu etykiet.
- Micro/macro F1; `other` raportowany osobno.
- Recall@k dla listy etykiet (k = 1..3) i exact match.
- Coverage i poprawność przyjętych predykcji przy progach wybranych na walidacji.
- Dla każdego języka osobno, jeśli w przyszłości dojdzie drugi język.
- Recognition of multiple intents nadal nie oznacza wykonania zadań; `completed`
  zachowuje dotychczasowe znaczenie.

## 6. Ryzyka i decyzje do podjęcia

- Czy `other` może współwystępować z etykietami obsługiwanymi? Rekomendacja: tak,
  bo inaczej tracimy informację o rozpoznanej części.
- Czy `label` ma być pierwszą etykietą, czy zawsze `other` przy wielu? Rekomendacja:
  pierwsza etykieta według stałej kolejności, a `labels` jest źródłem prawdy.
- Minimalna liczebność i sposób przeglądu etykiet.
- Czy nowe intencje (np. „napisz odpowiedź”) są potrzebne teraz, czy później.
- Czy wieloetykietowość ma dotyczyć tylko danych syntetycznych, czy czekamy na realne
  wiadomości. Bez realnych danych wynik pozostaje ćwiczeniem.
- Kolejność: najpierw wiele etykiet, potem drugi język. Nie łączyć ich w jednym
  eksperymencie bez osobnych etapów.

## 7. Czego ta propozycja nie robi

- Nie zmienia `types.py`, `Prediction`, `Policy`, `Gate` ani CLI.
- Nie trenuje modelu wieloetykietowego.
- Nie dodaje danych ani nie modyfikuje `data/curated`.
- Nie ocenia końcowego `test`.
- Nie dodaje drugiego języka poleceń; to osobny etap po decyzji o wieloetykietowości.

## 8. Następny krok

Maciej wybiera, czy pierwszym wdrożeniem jest wieloetykietowość (rekomendacja tej
propozycji), czy dodatkowy język poleceń. Po decyzji powstaje osobna karta z konkretnym
zakresem plików, liczebnością danych i kryteriami odbioru. Dopiero wtedy rozpoczynamy
implementację.
