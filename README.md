# WindUp Gate

Hobbystyczny projekt: małe lokalne klasyfikatory przejmujące rutynowe decyzje przed LLM.

Pierwsza wersja działa: TF-IDF + regresja logistyczna rozpoznaje pięć intencji i zwraca
decyzję `assist` lub `fallback`. Nie generuje odpowiedzi, nie wywołuje API i nie wykonuje
jeszcze zadań użytkownika. Detektor języka i ścieżka `local` to kolejne zadanie.

Zobacz [tablicę zadań](KANBAN.md), [plan nauki](plans/windup-gate-plan.md)
i [instrukcję przejęcia pracy w OpenCode](docs/opencode-handoff.md).

## Start

Potrzebne: Python 3.11+ i `uv`. Uruchamiaj polecenia w katalogu projektu.

```bash
uv sync --locked
.venv/bin/windup-gate train
.venv/bin/windup-gate analyze 'Przetłumacz proszę wiadomość na angielski'
.venv/bin/windup-gate analyze 'qxzvjk 987654321'
```

Instalacja wymaga pobrania zależności. Trening i predykcja na dołączonych danych są lokalne
i nie wymagają sieci ani GPU. `uv.lock` zapisuje wersje zależności.

W tym checkoutcie model został już wytrenowany jako `models/intent.joblib`.
Jeżeli plik istnieje, pomiń trening albo podaj nową ścieżkę:

```bash
.venv/bin/windup-gate train --output models/intent-v2.joblib
```

Trening nie nadpisuje istniejącego modelu. Wagi są ignorowane przez Git i można je
odtworzyć z danych. Brak modelu przy `analyze` zwraca jawny fallback oraz komunikat na stderr.

## Co oznacza wynik

- `prediction.label`: przewidywana intencja (`translate`, `summarize`, `code_help`,
  `detect_language` lub `other`).
- `score`: niekalibrowana estymata prawdopodobieństwa, a nie gwarancja poprawności.
- `margin`: różnica wyniku pierwszej i drugiej klasy.
- `route: assist`: sugerowana ścieżka; zadanie nadal musi wykonać inny komponent.
- `route: fallback`: Gate odstępuje od kierowania zadania; `reason` wyjaśnia przyczynę.
- `completed: false`: żadna odpowiedź ani akcja nie została wykonana.
- `request`: oryginalne żądanie, zachowane bez skracania.

Domyślne progi wynoszą `min_score=0.6`, `min_margin=0.15`. Są demonstracyjne,
nie zostały skalibrowane. Możesz je zmieniać przez `--min-score` i `--min-margin`.
Niższy próg zwiększa liczbę zaakceptowanych predykcji, ale może zwiększyć liczbę pomyłek.

```bash
.venv/bin/windup-gate analyze 'Jaki to język?' --target-text 'Bonjour tout le monde'
.venv/bin/windup-gate analyze 'Zrób to samo' --requires-history
```

Pierwsza komenda nadal zwraca fallback: detektor języka nie jest jeszcze podłączony.
Druga jawnie wskazuje, że potrzebna jest historia rozmowy. Gate sam nie rozpoznaje
niezawodnie wszystkich zależności od historii, wielu intencji ani nieznanych języków.
Puste żądania i wejścia dłuższe niż 20 000 znaków również trafiają do fallbacku.

## Dane i ewaluacja

`data/demo/` zawiera **100 przykładów syntetycznych przygotowanych przez Codex**:
60 treningowych, 20 walidacyjnych i 20 testowych. To dane do demonstracji procesu,
nie rzeczywiste wiadomości użytkownika. Pochodzenie i ograniczenia opisuje
[karta danych](docs/dataset-card.md); reguły etykietowania opisuje [taksonomia](docs/taxonomy.md).

```bash
.venv/bin/windup-gate evaluate --output reports/my-validation.json
```

Domyślnie oceniany jest zbiór walidacyjny. Raport zawiera macro-F1, metryki klas,
macierz pomyłek, baseline najczęstszej klasy oraz coverage i poprawność zaakceptowanych
predykcji intencji. Te dwie ostatnie miary dotyczą **klasyfikacji**, nie zakończonych zadań.
Zobacz [raport startowy](reports/demo-validation.md).

Końcowy zbiór testowy jest odłożony i nie został użyty do strojenia ani oceny startowej.
Do jednorazowej oceny zamrożonego wariantu służy `evaluate --split test`.
Nie dobieraj progów na końcowym teście. Po wykorzystaniu go do poprawiania modelu
potrzebny będzie nowy odłożony zbiór.

Wyniki syntetycznego demo nie określają jakości na prawdziwych danych. Szczególnie
krótkie, złożone lub nietypowo sformułowane żądania mogą zostać błędnie sklasyfikowane
także z wysokim score. Wersja startowa nie osiąga celów jakości z planu.

## Użycie z Pythona

```python
from pathlib import Path

from windup_gate import Gate, Request
from windup_gate.specialists.intent import IntentClassifier

intent = IntentClassifier.load(Path("models/intent.joblib"))
gate = Gate(intent)
decision = gate.analyze(Request("Streść ten artykuł"))
print(decision.route, decision.reason)
```

Wczytuj wyłącznie własne lub zaufane pliki `joblib`: ten format używa pickle i podczas
odczytu może wykonywać kod. Model wymaga tej samej wersji scikit-learn; w innym środowisku
należy odtworzyć środowisko z lockfile albo ponownie wytrenować model.
Zobacz [oficjalne zasady zapisu modeli scikit-learn](https://scikit-learn.org/stable/model_persistence.html).

## Sprawdzenie zmian

```bash
.venv/bin/python -m pytest -q --cov=windup_gate --cov-report=term-missing --cov-fail-under=80
.venv/bin/ruff check src tests
.venv/bin/ruff format --check src tests
.venv/bin/pyright
uv build
```

Testy sprawdzają zachowanie kodu. Ich pokrycie nie mierzy skuteczności klasyfikatora.

## Układ

```text
src/windup_gate/
  types.py               # Request, Prediction, Decision i protokół specjalisty
  data.py                # JSONL, walidacja podziałów, fingerprint danych
  training.py            # trening i zapis modelu
  specialists/intent.py  # odczyt modelu i predykcja
  policy.py              # progi i powody odstąpienia od decyzji
  gate.py                # routing bez wykonywania zadań
  evaluation.py          # raport klasyfikacji
  cli.py                 # train / analyze / evaluate
```

Zamiast osobnych skryptów z pierwotnego planu używamy jednego CLI, żeby nie dublować
logiki treningu i ewaluacji. Serwer HTTP, LLM i frontend nie są wymagane na tym etapie.
