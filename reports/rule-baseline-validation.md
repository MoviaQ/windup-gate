# Baseline regułowy na walidacji (WG-007)

Data: 2026-10-10 (Asia/Tokyo). Pełny wynik: [rule-baseline-validation.json](rule-baseline-validation.json).

Reguły `keyword-v1` zamrożono przed uruchomieniem tej ewaluacji (projekt na
taksonomii v1 i splicie `train`). Po obejrzeniu walidacji reguł nie zmieniano,
więc wynik nie jest dostrojony do walidacji. Końcowego splitu `test` nie
otwierano ani nie oceniano.

## Odtworzenie

Z katalogu worktree, istniejącym CLI (wagi tylko do odczytu, bez sieci):

```bash
.venv/bin/python -m windup_gate evaluate --data data/demo \
  --model ../windup-gate/models/intent.joblib \
  --split validation --output reports/rule-baseline-validation.json
```

## Wersje i źródła

- Dane: `synthetic-codex-demo-v1`, split `validation` (20 rekordów),
  fingerprint `5191ff8ccc1aed3626a86cd19587d0bb79c4c433f9bfd4089a5265fce4e8950e`.
- Model: `tfidf-logreg-v1-c1891f61595d`, trening na 60 przykładach
  (`train` fingerprint `c1891f61…`, seed 42, sklearn 1.9.1), progi 0,60 / 0,15.
- Reguły: `keyword-v1` (`src/windup_gate/baselines.py`); baseline najczęstszej
  klasy nadal z `train` (`majority_label=detect_language`).
- Wszystkie trzy metody oceniono na tych samych 20 rekordach i tej samej
  kolejności etykiet.

## Wynik

| Metoda | Accuracy | Macro-F1 | Dodatkowo |
|---|---|---|---|
| Model TF-IDF + regresja | 70% (14/20) | 0,6976 | coverage 10%, zaakceptowane 1/2 |
| Najczęstsza klasa z `train` | 20% (4/20) | — | tylko punkt odniesienia |
| Reguły `keyword-v1` | 70% (14/20) | 0,6571 | non-other 10/20, poprawne 10/10 |

`non_other_coverage` (50%) to udział tekstów, które reguły rozpoznały jako coś
innego niż `other`, a `non_other_accuracy` (100%, 10/10) to ich poprawność.
To nie jest to samo co przyjęcie wyniku modelu przez progi ani wykonanie
zadania — reguły nie mają prawdopodobieństw i nie przechodzą przez politykę.

## Co pokazały błędy reguł (6/20)

- Cztery pudła to `translate`: dwa bez dopasowania (`Zrób angielską wersję…`
  nie zawiera żadnego zamrożonego słowa; `Chcę przeczytać po polsku…` używa
  samych przymiotników narodowościowych bez słowa `język`) i dwa konflikty,
  bo fraza `na język angielski / polski` zapala regułę
  `detect_language:język` (język docelowy tłumaczenia mylony z rozpoznawaniem
  języka).
- `Rozpoznaj mowę…` nie zawiera słowa `język`, więc reguły je pominęły.
- `Zwięźlej…` nie pasuje do rdzenia `zwięz` (wymiana spółgłoski ź/z) —
  dopasowanie prefiksowe nie pokrywa takiej fleksji.
- Żaden błąd reguł nie udaje pewności liczbą: wpisy zawierają tylko
  `matched_rule_ids`, bez score.

Pełna lista pomyłek z dopasowaniami jest w JSON (`baselines.keyword.errors`).
Model myli się inaczej (m.in. zaakceptowane `other → translate` ze score 0,79),
co potwierdza, że wysoki score nie gwarantuje trafności.

## Ograniczenia

- Próba ma 20 syntetycznych przykładów — liczby są demonstracją procesu, nie
  oceną skuteczności na prawdziwych wiadomościach ani oszczędności LLM.
- Reguły rozumieją tylko jawne słowa i prostą negację (`nie`, `zamiast`
  do dwóch tokenów wstecz); nie obiecują pełnej polskiej negacji ani wykrywania
  wielu intencji poza konfliktem dopasowań.
- Ewentualna poprawa reguł po tej walidacji byłaby doborem na walidacji
  i wymagałaby nowego raportu, nie podmiany tego wyniku.

## Weryfikacja aplikacji

- `pytest -q --cov=windup_gate --cov-report=term-missing --cov-fail-under=80`:
  92 passed, 1 skipped (opcjonalne rzeczywiste wagi detektora), pokrycie 99,32%.
- `ruff check src tests`: OK. `ruff format --check src tests`: OK.
- `pyright`: 0 błędów, 0 ostrzeżeń.
