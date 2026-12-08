# Selekcja narzędzi (WG-012)

Data: 2026-12-08 (Asia/Tokyo). Surowy wynik: [tool-selection.json](tool-selection.json).
Katalog i metoda: [docs/tool-catalog.md](../docs/tool-catalog.md).

Eksperyment sprawdza, czy mały katalog narzędzi można zawęzić do kilku kandydatów
zamiast przekazywać cały katalog. To selekcja kandydatów, nie wykonanie narzędzi.

## Protokół

- Katalog: 8 jawnych pozycji z `data/tool_catalog/catalog.json`.
- Zapytania: 12 walidacyjnych do wyboru progu, 13 testowych ocenianych po zamrożeniu.
- Selektor: leksykalne dopasowanie słów kluczowych na granicy wyrazu; wynik to liczba
  dopasowań; maksymalnie 3 kandydatów; brak dopasowania oznacza abstencję.
- Progi sprawdzane na walidacji: 0,5 / 1,0 / 1,5 / 2,0 / 2,5 / 3,0. Reguła wyboru:
  najpierw exact match, potem kompletność, recall, mniej kandydatów, wyższy próg.
- Wybrany próg: **1,0**. Test oceniono raz, po jego zamrożeniu.
- Brak uczenia na zapytaniach; katalog i zapytania są syntetyczne i napisane razem,
  więc wynik walidacyjny nie jest niezależnym audytem.

## Wynik

| Miara | Walidacja | Test | Cały katalog (walidacja) |
|---|---:|---:|---:|
| Zapytania | 12 | 13 | 12 |
| Exact match | 100% (12/12) | 92,3% (12/13) | 0% |
| Recall@3 | 1,000 | 0,923 | 0,833 |
| Kompletność | 100% | 92,3% | 100% |
| Brak pasującej pozycji — poprawna abstencja | 100% (2/2) | 100% (2/2) | 0% (2/2 fałszywe wybory) |
| Średnia liczba kandydatów | 1,08 | 0,92 | 8,00 |
| Średni koszt kontekstu (znaki) | 84,8 | 71,2 | 610,0 |
| Udział kontekstu katalogu | 13,9% | 11,7% | 100% |

Recall dla całego katalogu na walidacji to 0,833, bo dla dwóch zapytań bez potrzebnej
pozycji baseline nie może „trafić”: zawsze zwraca wszystkie narzędzia. Kompletność
baseline wynosi 1, bo każde potrzebne narzędzie jest w pełnym katalogu — to nie czyni
go dobrym wyborem, bo koszt i fałszywe pozycje są maksymalne.

Testowe zapytanie, które zawiodło:

- `tool-test-13`: „Zrób z tego krótszą wersję” → potrzebne `summarize_text`,
  selektor zwrócił abstynencję. Brak słowa kluczowego „streść”/„skróć” w parafrazie.

To jest oczekiwane ograniczenie metody leksykalnej, nie błąd formatu. Wszystkie
zapytania z wieloma potrzebnymi pozycjami zostały rozpoznane jako zbiory dwóch
kandydatów; kolejność kandydatów nie jest kolejnością wykonania.

## Wnioski

- Zawężenie katalogu zmniejsza kontekst z 610 do około 71–85 znaków na zapytanie
  w tym małym zbiorze.
- Exact match na walidacji jest zawyżony przez wspólne autorstwo katalogu i zapytań.
  Test 12/13 pokazuje, że parafraza bez słowa kluczowego wypada.
- Samo „przekaż cały katalog” ma pełną kompletność, ale nie potrafi odrzucić zapytań
  bez pasującej pozycji i płaci pełnym kontekstem. To punkt odniesienia, nie rozwiązanie.
- Nie mierzono tokenów tokenizerem dostawcy; liczby znaków i białych tokenów są
  przybliżeniem do porównania wariantów.

## Ograniczenia

- 8 narzędzi i 25 zapytań to ćwiczenie, nie benchmark produkcyjny.
- Katalog i zapytania są syntetyczne, napisane przez jednego agenta; przegląd człowieka
  nie został wykonany.
- Brak wykonania narzędzi, API, przepisywania promptów i `completed=True`.
- Brak selekcji instrukcji bezpieczeństwa jako zwykłej pozycji katalogu.
- Wynik nie dowodzi oszczędności LLM: nie mierzono LLM ani rzeczywistego kosztu tokenów.

## Weryfikacja

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check src tests
.venv/bin/pyright
```

Testy obejmują wczytywanie katalogu i zapytań, pojedyncze i wielopozycyjne wybory,
abstynencję, deterministyczność, limit kandydatów, metryki, próg, baseline całego
katalogu oraz odrzucanie nieznanych narzędzi i błędnego katalogu.
