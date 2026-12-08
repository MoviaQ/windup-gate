# Katalog narzędzi i selekcja kandydatów

Mały, syntetyczny katalog do ćwiczenia wyboru narzędzi przed LLM. Selektor zwraca
kandydatów, nie wykonuje narzędzi i nie ustawia `completed=True`.

## Katalog v1

| ID | Narzędzie | Do czego |
|---|---|---|
| `translate_text` | Tłumaczenie tekstu | przełożenie maila, dokumentu lub ogłoszenia |
| `summarize_text` | Streszczenie tekstu | skrót, streszczenie, najważniejsze punkty |
| `detect_language` | Rozpoznanie języka | ustalenie języka tekstu |
| `explain_code` | Pomoc w kodzie | błędy, wyjątki, debugowanie, poprawianie kodu |
| `write_tests` | Pisanie testów | testy jednostkowe, API i przypadki testowe |
| `format_json` | Formatowanie JSON | porządkowanie i walidacja JSON |
| `search_web` | Wyszukiwanie w sieci | aktualne informacje, ceny, wersje bibliotek |
| `send_email` | Wysyłanie maila | wiadomość, odpowiedź lub przypomnienie |

Plik: `data/tool_catalog/catalog.json`. Każda pozycja ma `id`, `name`, `description`
i `keywords`. Opisy są jawne i lokalne; katalog nie zawiera instrukcji bezpieczeństwa
jako zwykłych opcjonalnych pozycji.

## Selekcja

`src/windup_gate/tools.py` implementuje deterministyczny wybór leksykalny:

- normalizacja tekstu jak w danych (NFKC, małe litery, białe znaki),
- dopasowanie słów kluczowych na granicy wyrazu, z końcówkami,
- wynik narzędzia = liczba dopasowanych słów kluczowych,
- próg `threshold` odrzuca słabe dopasowania,
- maksymalnie `k` kandydatów, sortowanie po wyniku i `id`.

Brak dopasowania daje jawne `abstained=True` z `reason="no_matching_tool"`.
To nie jest „pusty poprawny wybór”: oryginalne żądanie zostaje w wyniku.

```python
from pathlib import Path

from windup_gate.tools import ToolSelector, load_catalog

tools = load_catalog(Path("data/tool_catalog/catalog.json"))
selection = ToolSelector(tools, threshold=1.0).select(
    "Przetłumacz umowę i streść najważniejsze punkty"
)
for candidate in selection.candidates:
    print(candidate.tool_id, candidate.score, candidate.matched_keywords)
```

Wynik:

```text
summarize_text 1.0 ('streść',)
translate_text 1.0 ('przetłumacz',)
```

Kolejność kandydatów nie oznacza kolejności wykonania. To tylko uporządkowana lista
kandydatów do dalszej decyzji.

## Zbiór zapytań

- `data/tool_catalog/validation.jsonl` — 12 zapytań do wyboru progu.
- `data/tool_catalog/test.jsonl` — 13 zapytań ocenianych po zamrożeniu progu.
- Każdy wiersz ma `id`, `text`, `needed` i `source`.
- Zbiór zawiera zapytania z jedną potrzebną pozycją, z kilkoma oraz bez pasującej
  pozycji. Wersje w `needed` są sortowane przy wczytaniu; kolejność nie ma znaczenia.

Zapytania są syntetyczne i napisane razem z katalogiem. Wysoki wynik na walidacji
nie jest niezależnym dowodem jakości; to ćwiczenie procesu i ograniczeń selekcji.

## Ograniczenia

- Dopasowanie leksykalne nie rozumie parafraz („Zrób z tego krótszą wersję” nie trafia
  w `summarize_text`).
- Wspólne słowa mogą dawać fałszywych kandydatów; próg ogranicza, ale nie usuwa problemu.
- Katalog ma 8 pozycji. Przy większym katalogu potrzebne będą inne cechy i ocena
  kosztu kontekstu.
- Nie ma wykonania narzędzi, integracji API, przepisywania promptów ani `completed=True`.
- Koszt kontekstu liczymy w znakach i białych tokenach opisów, nie w tokenizerze
  konkretnego dostawcy.

Pełne metryki i błędy: [raport](../reports/tool-selection.md).
