# TF-IDF, reguły i hybryda — walidacja (WG-027)

Dane: `data/curated/validation.jsonl`, 50 syntetycznych przykładów. `test` nie był oceniany
(`load_splits` czyta go tylko strukturalnie). Jedna polityka dla wszystkich: domyślna `Policy`
(`min_score=0.6`, `min_margin=0.15`). Modele trenowane na `train` do katalogu tymczasowego.

Odtworzenie (pełne liczby i lista błędów: [JSON](hybrid-router-validation.json)):

```bash
.venv/bin/python benchmarks/router_comparison.py --output reports/hybrid-router-validation.json
```

## Wyniki

| Router | accuracy | macro-F1 | coverage | przyjęte poprawne | p50 / p95 ms |
|---|---|---|---|---|---|
| Reguły | 0,86 | 0,865 | 66% | 33/33 | 0,012 / 0,016 |
| TF-IDF skalibrowany | 0,84 | 0,829 | 68% | 31/34 | 0,62 / 0,87 |
| Hybryda (skalibrowany) | 0,90 | 0,897 | 82% | 38/41 | 0,017 / 0,80 |
| TF-IDF nieskalibrowany | 0,84 | 0,835 | 34% | 17/17 | 0,34 / 0,50 |
| Hybryda (nieskalibrowany) | 0,90 | 0,897 | 70% | 35/35 | 0,017 / 0,44 |

Czasy to sama predykcja w rozgrzanym procesie, na jednym komputerze (macOS arm64,
Python 3.13.5, scikit-learn 1.9.1).

## Gdzie hybryda pomaga

Względem skalibrowanego TF-IDF różni się 9 przykładów:

- 6 poprawnych etykiet, które model odrzucał jako zbyt niepewne, przechodzi dzięki regule,
  np. „Skróć artykuł, zachowując liczby” i „Przygotuj angielskie tłumaczenie umowy”.
- „Przetłumacz krótkie ogłoszenie”: model wskazywał `summarize`, reguła daje `translate`.
- „Nie streść tego, tylko wypisz autorów”: negacja daje abstynencję zamiast `summarize`.
- „Bez streszczania podaj spis autorów”: także `other` zamiast błędnej etykiety.

## Gdzie hybryda psuje

Na tych 50 przykładach nie ma wiersza, który TF-IDF obsługiwał dobrze, a hybryda źle.
To nie znaczy, że tak będzie zawsze: trafienie reguły omija model i progi `Policy`.

Względem samych reguł hybryda ma swój koszt: skalibrowany wariant przyjmuje o 8 przykładów więcej
(41 zamiast 33), ale 3 z nich błędnie (reguły miały 33/33, hybryda ma 38/41). To te, przy których
reguły się wstrzymały, a model odpowiedział.

Pozostałe błędy hybrydy pochodzą z gałęzi modelu (reguły nie miały dopasowania):

| Tekst | Oczekiwane | Hybryda | Przyjęte (skalibrowany) |
|---|---|---|---|
| Wyjaśnij, skąd bierze się tęcza | other | code_help | tak |
| Czy możesz mi doradzić, jaki telefon kupić? | other | detect_language | tak |
| Przygotuj angielską wersję CV | translate | summarize | tak |
| Dlaczego niebo jest niebieskie? | other | detect_language | nie |
| Potrzebuję wersji angielskiej tego CV | translate | detect_language | nie |

## Ograniczenia

- Dane są syntetyczne; nie mówią nic o skuteczności na prawdziwych wiadomościach.
- Reguły były poprawiane po wcześniejszych przebiegach walidacyjnych (WG-007), więc wynik reguł
  i hybrydy jest **optymistyczny**, nie niezależny.
- Trafienie reguły ma `score=1.0` (`score_kind="rule_match"`): to nie jest prawdopodobieństwo
  i progi `Policy` go nie filtrują.
- Negację reguły widzą tylko w słowie bezpośrednio przed dopasowaniem.
- Domyślny router się nie zmienia (`kind = "tfidf"`).
