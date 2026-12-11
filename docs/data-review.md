# Przegląd danych curated v1 (WG-008) — pytania i instrukcja

Stan: 2026-10-10. Zbiór `data/curated/` (synthetic-curated-v1, 250 rekordów)
nie przeszedł przeglądu człowieka. Etykiety pochodzą od AI (Muse Spark / OpenCode)
na podstawie taksonomii v1. Nie zmieniaj definicji klas, żeby "naprawić" błędy
modelu; propozycje zmian taksonomii zgłoś jako osobne zadanie z zależnościami.

## Pytania o niejednoznaczne etykiety (do rozstrzygnięcia przez Macieja)

1. `cur-detect_language-02` ("Czy ten akapit jest po francusku?") — pytanie TAK/NIE
   o język. Oznaczono `detect_language` (zgodnie z przykładem granicznym taksonomii:
   "Czy poniższy akapit jest francuski?" → `detect_language`). Alternatywa `other`
   byłaby niezgodna z taksonomią. Do potwierdzenia.
2. `cur-detect_language-05` ("Nie tłumacz tego, tylko ...") — negacja czasownika
   "tłumacz" może kusić ku `other`, ale żądanie to czyste rozpoznanie języka.
   Oznaczono `detect_language`. Do potwierdzenia.
3. `cur-translate-04` ("Nie zostawiaj tego po polsku, przełóż na hiszpański") —
   jedno zadanie tłumaczenia mimo negacji formy wyjściowej. Oznaczono `translate`.
   Do potwierdzenia.
4. `cur-summarize-03` ("Nie tłumacz tego raportu, tylko go streść") — jedno zadanie
   streszczenia mimo negacji tłumaczenia. Oznaczono `summarize`. Do potwierdzenia.
5. `cur-other-07` ("Wyjaśnij ten kod i przetłumacz wyjaśnienie na angielski") —
   kod jest, ale zadanie jest podwójne (code_help + translate). Zgodnie z taksonomią
   (tłumaczenie połączone z innym zadaniem → poza `translate`) oznaczono `other`.
   Do potwierdzenia; częsty błąd to oznaczenie `code_help`.
6. `cur-other-02` / `cur-other-03` (tłumaczenie + odpowiedź / streszczenie +
   tłumaczenie) — zadania złożone, oznaczone `other`. Do potwierdzenia.
7. `cur-other-04` / `cur-other-09` (zależne od historii: "jak wczoraj", "ten krytyk
   ze wczorajszego tekstu") — bez historii niewykonalne jako samodzielne polecenie,
   oznaczono `other`. Do potwierdzenia.
8. `cur-other-05` ("Nie tłumacz, wymyśl tytuł") — parafraza przykładu granicznego
   z taksonomii, nowy scenariusz (plakat charytatywny). Oznaczono `other`.
   Do potwierdzenia.
9. `cur-code_help-08` (CI/virtualenv/workflow) — nie jest to pisanie funkcji, ale
   konfiguracja uruchomienia kodu i testów; uznano za `code_help` (środowisko
   programistyczne, kod workflow). Alternatywa `other`. Do rozstrzygnięcia;
   w razie wątpliwości doprecyzuj taksonomię osobnym zadaniem, nie na własną rękę.
10. `cur-code_help-04` (SQL: indeksy, JOIN, test czasu) — analiza dotyczy kodu bazy
    mimo biznesowego kontekstu (raport sprzedaży). Oznaczono `code_help`.
    Do potwierdzenia.
11. `cur-translate-05` (wierszyk z prośbą o zachowanie rymów) — nadal jedno zadanie
    tłumaczenia z życzeniem stylistycznym, oznaczono `translate`. Do potwierdzenia.
12. Bardzo krótkie: `cur-summarize-07-0` ("TL;DR tego tekstu?"), `cur-other-00-2`
    ("Znasz jakieś dobre dowcipy?") — eliptyczne, ale intencja jednoznaczna
    w kontekście samodzielnego polecenia. Do potwierdzenia, czy akceptujemy taką
    krótkość w danych.
13. Literówki celowe (m.in. `bląd`, `funckję`, `petla`, `tlumacz`, `watek`) —
    teksty mają pozostać zrozumiałe; jeżeli któraś literówka zmienia znaczenie,
    popraw tekst i wydaj v2 (nie edytuj v1 po cichu).

## Instrukcja przeglądu dla Macieja (krok po kroku)

1. Otwórz taksonomię (`docs/taxonomy.md`) i czytaj każde pytanie poniżej wyłącznie
   przez nią, nie przez to, co model "potrafi odgadnąć".
2. Dla każdej z 50 rodzin (`group_id`) przeczytaj 5 wariantów w plikach
   `data/curated/train.jsonl`, `validation.jsonl`, `test.jsonl` (nie otwieraj
   `data/demo/test.jsonl` do strojenia; tu też go nie potrzebujesz).
3. Przy każdym rekordzie zapisz: zgoda / sprzeciw / niepewne + jednozdaniowe
   uzasadnienie z powołaniem na wiersz taksonomii.
4. Osobno oceń: czy 5 wariantów rodziny to rzeczywiście ten sam scenariusz
   (parafrazy), oraz czy dwa różne `group_id` to rzeczywiście różne scenariusze
   (brak ukrytych duplikatów semantycznych).
5. Zwróć uwagę na: negacje (czy odwracają intencję, czy tylko formę?), zadania
   podwójne (zawsze `other`?), zależność od historii (czy samodzielne polecenie
   ma sens bez wczorajszego kontekstu?), `code_help` bez kodu (odrzuć).
6. Wynik zapisz jako nowy plik (np. `reports/curated-review-maciej.md`): lista
   decyzji, znalezione błędy etykiet, propozycje nowych scenariuszy. Nie edytuj
   plików `data/curated/*.jsonl` w ramach przeglądu — poprawki wchodzą jako v2.
7. Dopiero po zapisaniu raportu z przeglądu można zmienić status
   "przegląd człowieka: oczekujący" w karcie danych. Nie oznaczaj zbioru jako
   "human reviewed" na podstawie tego pliku — ten plik to lista pytań AI, nie przegląd.

## Czego nie robić

- Nie trenuj ani nie oceniaj modelu w ramach przeglądu etykiet.
- Nie używaj `test` do wymyślania reguł ani poprawek (test jest odłożony).
- Nie kopiuj zdań z `data/demo/test.jsonl` ani nie dopisuj rekordów do v1.
- Nie zmieniaj `LABELS`, taksonomii, walidatora ani kodu przy okazji.
