# Kalibracja i dobór progów (WG-010)

Data: 2026-12-08 (Asia/Tokyo). Pełny wynik: [calibration-validation.json](calibration-validation.json).

Porównanie wariantu niekalibrowanego i skalibrowanego na `data/curated` oraz wybór progów
`min_score`/`min_margin` na walidacji. To nadal eksperyment na danych syntetycznych,
nie pomiar skuteczności na rzeczywistych wiadomościach ani wykonania zadań.

## Protokół

- Dane: `data/curated` (`synthetic-opencode-curated-v1`); `train` 150 rekordów / 75 grup
  do dopasowania i kalibracji, `validation` 50 / 25 do wyboru progów i metryk.
  Końcowy `test` nie był używany do dopasowania, kalibracji, wyboru progów ani oceny;
  `load_splits` odczytuje go tylko do kontroli struktury i przecieków.
- Wariant niekalibrowany: TF-IDF + regresja logistyczna, ten sam pipeline co wcześniej,
  trening wyłącznie na `train`.
- Wariant skalibrowany: sigmoid (`CalibratedClassifierCV`), 5-fold `GroupKFold` po
  `group_id` z `train`, `ensemble=False`. Każdy fold ma 120 rekordów treningowych
  (60 grup) i 30 rekordów kalibracyjnych (15 grup). Kalibrator widzi wyłącznie wyniki
  out-of-fold; walidacja nie bierze udziału w dopasowaniu.
- Progi: siatka zaobserwowanych wartości `score` i `margin`, obciętych w dół do 4 miejsc
  (żeby próg nie wykluczał obserwacji, która go wygenerowała).
  Cel główny: maksymalne coverage przy poprawności przyjętych ≥ 0,95. Dodatkowo wybór
  dla coverage ≥ 0,30: maksymalna poprawność przyjętych. Próg musi przyjąć co najmniej
  jedno polecenie.
- Wybór progów odbywa się na walidacji, więc podane niżej `accepted_accuracy` jest
  optymistyczne: to nie jest niezależna ocena końcowa.

Polecenie odtwarzające artefakty i raport:

```bash
.venv/bin/python - <<'PY'
from pathlib import Path
import json
import tempfile

from windup_gate.evaluation import compare_calibration
from windup_gate.training import train, train_calibrated

with tempfile.TemporaryDirectory() as directory:
    uncalibrated = Path(directory) / "intent-curated.joblib"
    calibrated = Path(directory) / "intent-calibrated.joblib"
    train(Path("data/curated"), uncalibrated)
    train_calibrated(Path("data/curated"), calibrated)
    report = compare_calibration(
        Path("data/curated"),
        uncalibrated,
        calibrated,
    )
Path("reports/calibration-validation.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
)
PY
```

Blok używa katalogu tymczasowego, bo `train` i `train_calibrated` nie nadpisują
istniejących wag. Model w `models/intent-calibrated.joblib` jest lokalnym artefaktem
z tego samego protokołu; nie jest commitowany.

## Dane i wersje

| Element | Wartość |
|---|---|
| Źródło | `synthetic-opencode-curated-v1` |
| Fingerprint `train` | `8d5649c0d8ece1fca3a5d783f1ae9dcfddb0f5f043835b7526c370a38ec13d7f` |
| Fingerprint `validation` | `df1cd2e40b3b639e69a59c26ee08d13633cf6aafeb77d4a953d4cf4cabcae837` |
| Model niekalibrowany | `tfidf-logreg-v1-8d5649c0d8ec` |
| Model skalibrowany | `tfidf-logreg-calibrated-v1-8d5649c0d8ec` |
| `score_kind` | `uncalibrated_probability` / `sigmoid_calibrated_probability` |
| Biblioteki | scikit-learn 1.9.1, Python 3.13.5 |
| Kalibracja | sigmoid, `GroupKFold`, 5 foldów, `ensemble=False` |

Stare `models/intent.joblib` pozostało bez zmian. Nowe artefakty są lokalne i ignorowane
przez Git; raport zawiera ich metadane i polecenie odtworzenia.

## Jakość prawdopodobieństw

| Miara | Niekalibrowany | Skalibrowany | Różnica |
|---|---:|---:|---:|
| Accuracy (argmax) | 0,8400 | 0,8400 | 0,0000 |
| Macro-F1 | 0,8349 | 0,8291 | −0,0058 |
| Brier score (niżej lepiej) | 0,3851 | 0,3171 | −0,0680 |
| Log loss (niżej lepiej) | 0,8063 | 0,6468 | −0,1595 |
| ECE, 10 koszyków (niżej lepiej) | 0,3131 | 0,1817 | −0,1314 |

Kalibracja poprawia jakość prawdopodobieństw, ale nie zmienia accuracy argmax.
Macro-F1 jest minimalnie niższy, bo predykcje argmax nie są identyczne. To nie jest
dowód, że jeden wariant jest lepszy w każdym zastosowaniu.

Kalibracja nie musi być doskonała. Tabela niezawodności skalibrowanego wariantu:

| Zakres confidence | Liczba | Średnia confidence | Accuracy |
|---|---:|---:|---:|
| 0,3–0,4 | 4 | 0,356 | 1,000 |
| 0,4–0,5 | 7 | 0,447 | 0,571 |
| 0,5–0,6 | 4 | 0,539 | 0,500 |
| 0,6–0,7 | 6 | 0,651 | 0,667 |
| 0,7–0,8 | 18 | 0,746 | 0,944 |
| 0,8–0,9 | 11 | 0,835 | 1,000 |

Przy 50 przykładach jeden koszyk to kilka rekordów; różnice rzędu 0,1 nie są precyzyjne.

## Progi i coverage

Cel: poprawność przyjętych ≥ 0,95 przy coverage ≥ 0,30.

| Wariant | Próg score / margin | Przyjęte | Poprawne | Coverage | Poprawność przyjętych |
|---|---|---:|---:|---:|---:|
| Niekalibrowany, domyślny | 0,6000 / 0,1500 | 17 | 17 | 34% | 100% |
| Niekalibrowany, wybrany | 0,4593 / 0,2361 | 31 | 30 | 62% | 96,8% |
| Skalibrowany, domyślny | 0,6000 / 0,1500 | 34 | 31 | 68% | 91,2% |
| Skalibrowany, wybrany | 0,6701 / 0,4017 | 30 | 29 | 60% | 96,7% |

Dodatkowy wariant „coverage ≥ 0,30, maksymalna poprawność”:

| Wariant | Próg score / margin | Przyjęte | Poprawne | Coverage | Poprawność przyjętych |
|---|---|---:|---:|---:|---:|
| Niekalibrowany | 0,4849 / 0,2361 | 27 | 27 | 54% | 100% |
| Skalibrowany | 0,7283 / 0,5714 | 23 | 23 | 46% | 100% |

Na walidacji oba warianty osiągają cel 95% przy coverage powyżej 30%. Przedział ufności
Wilsona dla 29/30 to około 83–99%, a dla 30/31 około 84–99%. Jeden błąd na 30 predykcji
nie dowodzi, że rzeczywista poprawność wynosi co najmniej 95%.

Krzywa coverage/poprawność, pełne punkty niezdominowane:

| Niekalibrowany: coverage | Poprawność przyjętych |
|---:|---:|
| 54% | 100% |
| 62% | 96,8% |
| 64% | 93,8% |
| 68% | 91,2% |
| 72% | 88,9% |
| 74% | 86,5% |
| 80% | 85,0% |
| 86% | 83,7% |

| Skalibrowany: coverage | Poprawność przyjętych |
|---:|---:|
| 46% | 100% |
| 60% | 96,7% |
| 64% | 93,8% |
| 68% | 91,2% |
| 72% | 88,9% |
| 74% | 86,5% |
| 82% | 85,4% |
| 88% | 84,1% |
| 90% | 82,2% |

Pełne punkty z progami są w JSON. Krzywa pokazuje kompromis: podniesienie coverage
zmniejsza poprawność przyjętych. Nie ma jednego „najlepszego” progu bez celu biznesowego.

**Rekomendacja zależy od celu:** skalibrowany wariant z progami 0,6701 / 0,4017 ma
lepsze Brier, log loss i ECE przy coverage 60% i poprawności 96,7%. Niekalibrowany
z progami 0,4593 / 0,2361 daje nieco większe coverage 62% i podobną poprawność, ale
gorsze prawdopodobieństwa. Domyślne 0,6 / 0,15 dla niekalibrowanego modelu już spełnia
95% przy coverage 34% na tej walidacji, choć 17/17 to bardzo mała próba. Nie zmieniono
domyślnych progów `Policy`; to rekomendacja z walidacji, nie nowa gwarancja.

## Błędy

Przy wybranych progach oba warianty przyjmują błędne `curated-other-14-1`
(`other` → `code_help`): niekalibrowany score 0,4772 / margin 0,2864, skalibrowany
score 0,7302 / margin 0,5572. To jedyny zaakceptowany błąd w obu wariantach.

Skalibrowany domyślny próg przyjmował dodatkowo `curated-other-23-0`
(`other` → `detect_language`, score 0,6308) i `curated-translate-17-1`
(`translate` → `summarize`, score 0,6524). Wybrane progi je odrzucają. Pełna lista
wszystkich błędów, także odrzuconych, jest w JSON.

Najczęstsze kierunki pomyłek: `other` → `detect_language`/`code_help` oraz
`translate` → `summarize`/`detect_language`. To skutek wspólnych słów i małego zbioru,
nie dowód, że etykiety są poprawne. Przegląd danych z WG-008 nadal oczekuje.

## Ograniczenia

- Progi wybrano i oceniono na tych samych 50 przykładach walidacyjnych. Wynik jest
  optymistyczny; niezależna ocena wymaga zamrożonego `test` albo osobnego, zaślepionego
  zbioru.
- `validation` ma 50 przykładów, po 10 na klasę. Przedziały ufności są szerokie.
- Dane są syntetyczne, klasowo zrównoważone i napisane przez jednego agenta. Nie
  odpowiadają rozkładowi rzeczywistych próśb.
- Kalibracja sigmoid na 5 klasach i 5 foldach jest prostym wyborem, nie gwarancją
  kalibracji po zmianie danych lub modelu.
- Kalibracja nie naprawia błędnych etykiet ani słabego rozpoznania intencji.
  Wysokie `score` nadal nie oznacza poprawnej decyzji.
- Rozpoznanie intencji nie jest wykonaniem zadania; `assist` i `fallback` nadal mają
  `completed=False`.
- Nie oceniano `test`; `load_splits` odczytał go wyłącznie do walidacji struktury.
  Nie mierzono oszczędności LLM, czasu ani pamięci.

## Weryfikacja aplikacji

```bash
.venv/bin/python -m pytest -q --cov=windup_gate --cov-report=term-missing --cov-fail-under=80
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/pyright
```

Wynik: 120 testów przechodzi, 1 pominięty (opcjonalne wagi detektora języka),
pokrycie 96,95%; Ruff i Pyright bez błędów. Testy obejmują nowy schemat artefaktu,
starszy schemat, brak nadpisywania wag, grupy w foldach, brak tokenów z walidacji/testu
w słowniku, wybór progów, nieosiągalny cel i zerową liczbę przyjętych predykcji.
Pokrycie testami nie mierzy jakości AI.
