# WindUp Gate

Hobbystyczny projekt: mały, lokalny pre-router (pre-flight) przed dużym LLM.

Klasyfikator intencji (TF-IDF + regresja logistyczna, opcjonalnie skalibrowana sigmoidem)
kieruje żądania do zarejestrowanych lokalnych specjalistów w trybie `solve` (`local`,
`completed=true`, np. opcjonalny adapter
[Wind-Up Language Recognition](https://github.com/MoviaQ/windup-language-recog)),
`enrich` (`enrich`, `completed=false` — przygotowanie kontekstu dla dużego LLM), `assist`
albo `fallback`. Gate nie generuje odpowiedzi i nie wywołuje zewnętrznych API.

Zacznij od [zakresu projektu](docs/project-scope.md): wyjaśnia cel, obecny stan,
przepływ decyzji i granice systemu. Architektura v2 jest w
[planie pre-routera v2](plans/v2-prerouter-architecture.md). Następnie zobacz
[tablicę zadań](KANBAN.md) i [szczegółowe karty zadań](docs/tasks.md).
[Instrukcja przejęcia](docs/opencode-handoff.md) zawiera aktualny kontrakt API.
Jeśli chcesz zobaczyć, jak model liczy wynik na konkretnym poleceniu, przeczytaj
[notatnik o klasyfikatorze](docs/learning-notes.md).

## Start

Potrzebne: Python 3.11+ i `uv`. Uruchamiaj polecenia w katalogu projektu.

```bash
uv sync --locked
# Pre-flight z istniejącym skalibrowanym artefaktem z models/
.venv/bin/windup-gate preflight 'Przetłumacz proszę wiadomość na angielski' \
  --model models/intent-calibrated.joblib
.venv/bin/windup-gate preflight 'qxzvjk 987654321' \
  --model models/intent-calibrated.joblib
# Przykład treningu nowego artefaktu (nie nadpisuje istniejących plików)
.venv/bin/windup-gate train --data data/curated \
  --output /tmp/windup-gate-calibrated.joblib --calibrated --folds 5
```

W tym checkoutcie dostępne są lokalne artefakty w `models/` (katalog jest ignorowany przez
Git, więc wagi nie trafiają do repozytorium):

- `models/intent-calibrated.joblib` — TF-IDF + regresja logistyczna wytrenowane na
  `data/curated` (150 przykładów treningowych) i skalibrowane sigmoidą (`train --calibrated
  --folds 5`, schemat artefaktu 2, `score_kind=sigmoid_calibrated_probability`),
- `models/intent-curated.joblib` — ten sam zbiór `data/curated` bez kalibracji (schemat 1,
  `score_kind=uncalibrated_probability`),
- `models/intent.joblib` — starszy model demonstracyjny z `data/demo` (100 przykładów,
  niekalibrowany).

Flaga `train --calibrated` dopasowuje kalibrator sigmoid (`CalibratedClassifierCV`) na
grupowanych foldach `GroupKFold` wyłącznie w obrębie podziału `train`; `--folds N` ustawia
liczbę foldów (domyślnie 5, wymaga `--calibrated`). Bez `--calibrated` powstaje surowy model
TF-IDF + regresja logistyczna. Trening nigdy nie nadpisuje istniejącego pliku — dla nowych
eksperymentów podaj nową ścieżkę przez `--output`. Instalacja wymaga pobrania zależności;
trening i predykcja na dołączonych danych są lokalne i nie wymagają sieci ani GPU. `uv.lock`
zapisuje wersje zależności.

### Konfiguracja `gate.toml` i `preflight`

Zamiast powtarzać progi i ścieżki modeli w flagach CLI, skopiuj gotowy szablon
[`gate.toml.example`](gate.toml.example) jako swój lokalny `gate.toml`:

```bash
cp gate.toml.example gate.toml
```

Szablon zawiera router na `models/intent-calibrated.joblib`, przykładowe progi `solve`/`enrich`,
budżet kontekstu, wyłączony przykład specjalisty `detect_language` oraz zakomentowaną sekcję
pod przyszły `anna-grep` (WG-022). Plik jest czytany wbudowanym `tomllib`, bez nowych zależności.

```bash
.venv/bin/windup-gate preflight 'Jaki to język?' --target-text 'Bonjour tout le monde' --config gate.toml
.venv/bin/windup-gate preflight 'Znajdź błąd w tym kodzie' --workspace . --config gate.toml --include-context-block
```

Ścieżki względne w `gate.toml` są rozwiązywane względem katalogu pliku konfiguracyjnego;
ścieżki podane flagami CLI (np. `--model`, `--language-model`) są względne względem bieżącego
katalogu i nadpisują wartości z konfiguracji. Jawna flaga `--language-model` włącza też
specjalistę `windup_language`, nawet gdy w pliku konfiguracyjnym ma `enabled = false`. Pole `context_block` (dodawane przy
`--include-context-block`) wypełnia się dla specjalistów trybu `enrich` (np. planowanego
`anna-grep` z WG-022); dla pozostałych tras wynosi `null`. Komenda `analyze` pozostaje dostępna
dla kompatybilności z v1. Brak modelu zwraca jawny fallback oraz komunikat na stderr.

## Co oznacza wynik

- `prediction.label`: przewidywana intencja z dynamicznej taksonomii modelu (w dołączonych
  modelach: `code_help`, `detect_language`, `other`, `summarize`, `translate`).
- `prediction.score` i `prediction.score_kind`: wynik zależny od artefaktu:
  - `uncalibrated_probability` dla modeli bez kalibracji (np. `models/intent-curated.joblib`,
    `models/intent.joblib`) — surowa estymata `predict_proba`,
  - `sigmoid_calibrated_probability` dla `models/intent-calibrated.joblib` — prawdopodobieństwo
    po kalibracji sigmoidem (lepiej skalibrowane na walidacji w raporcie WG-010, nadal nie jest
    gwarancją poprawności),
  - `embedding_logreg_probability` dla eksperymentalnego klasyfikatora embeddingowego (WG-013).
  Wynik lokalnej identyfikacji języka (`result.confidence`) ma własny `score_kind` upstream.
- `prediction.margin`: różnica wyniku pierwszej i drugiej klasy.
- `route: local`: specjalista `mode="solve"` wykonał zadanie lokalnie; `result` zawiera wynik.
- `route: enrich`: specjalista `mode="enrich"` przygotował kontekst dla dużego LLM (`context`, `completed=false`).
- `route: assist`: intencja przyjęta przez politykę bez zarejestrowanego lokalnego specjalisty (`completed=false`).
- `route: fallback`: Gate odstępuje od kierowania zadania; `reason` wyjaśnia przyczynę (`completed=false`).
- `completed`: `true` wyłącznie dla `route == "local"`; `enrich`, `assist` i `fallback` mają zawsze `false` oraz `result: null`.
- `request`: oryginalne żądanie, zachowane bez skracania.

Domyślne progi polityki wynoszą `min_score=0.6`, `min_margin=0.15` dla `solve`/`assist`
oraz `enrich_min_score=0.4`, `enrich_min_margin=0.08` dla `enrich`, z budżetem
`max_chars=20000`, `max_context_chars=12000` i `max_context_items=10`. Są demonstracyjne,
nie zostały niezależnie zwalidowane. Możesz je zmieniać w `gate.toml` albo flagami
`--min-score`, `--min-margin`, `--enrich-min-score`, `--enrich-min-margin`,
`--max-chars`, `--max-context-chars` i `--max-context-items`. Niższy próg zwiększa liczbę
zaakceptowanych predykcji, ale może zwiększyć liczbę pomyłek.

```bash
.venv/bin/windup-gate analyze 'Jaki to język?' --target-text 'Bonjour tout le monde'
.venv/bin/windup-gate analyze 'Zrób to samo' --requires-history
```

Pierwsza komenda zwraca fallback bez konfiguracji opcjonalnego adaptera opisanej poniżej.
Druga jawnie wskazuje, że potrzebna jest historia rozmowy. Gate sam nie rozpoznaje
niezawodnie wszystkich zależności od historii, wielu intencji ani nieznanych języków.
Puste żądania i wejścia dłuższe niż 20 000 znaków również trafiają do fallbacku.

## Istniejący detektor języka

Nie trenujemy drugiego detektora. Adapter używa `LanguageDetector.predict_details()`
z Twojego repo `MoviaQ/windup-language-recog`, przekazuje `target_text` i zachowuje jego
decyzję `und`. Nie zastępuje jej najbardziej prawdopodobnym językiem.

Przygotowanie: zaufana lokalna kopia tego repo, jej wagi (`model.npz` w bieżącym wydaniu
upstream; starsze checkpointy `model.pt` też są obsługiwane przez upstream) i opcjonalne
zależności:

```bash
uv sync --locked --extra language
```

Na tym komputerze istniejąca publiczna kopia jest w
`../language-recognition/public/windup-language-recog`. Działające polecenie z katalogu Gate:

```bash
PYTHONPATH="../language-recognition/public/windup-language-recog" \
  .venv/bin/windup-gate analyze 'Jaki to język?' \
  --target-text 'Nie mogę zalogować się do mojego konta po zmianie hasła.' \
  --language-model '../language-recognition/public/windup-language-recog/model.npz'
```

Jeśli nie masz lokalnej kopii, pobierz ją jawnie przez
`git clone https://github.com/MoviaQ/windup-language-recog.git ../windup-language-recog`
i odpowiednio zmień obie ścieżki. Gate nie pobiera źródeł ani wag przy predykcji.
Przetestowana wersja źródeł w pierwotnej integracji to
`6504cfb2efe23eaf7ccc2009b3c97881e1e00309`; szczegóły wag, licencji i weryfikacji są w
[raporcie integracji](reports/language-integration.md).
Repo nie jest jeszcze instalowalnym pakietem Pythona, dlatego jego katalog umieszczamy
na `PYTHONPATH`, zgodnie z instrukcją upstream. Wczytuj wyłącznie zaufany kod i wagi.

Zależności PyTorch/ftfy i wagi ładowane są dopiero przy zaakceptowanej intencji
`detect_language` z podanym tekstem. Bez `--language-model` działa dotychczasowy routing.
Uruchamianie `uv sync` bez `--extra language` może usunąć opcjonalne zależności.

Adapter wymaga kalibracji w checkpointcie i respektuje niepewność upstream. Jego confidence
jest osobnym wynikiem niż score intencji; nie daje gwarancji poprawności na nowych danych.
Tekst bez wystarczających liter, brak wag/zależności i odrzucenie modelu powodują fallback.
Adapter odrzuca także wejście przekraczające limit upstream (v21: 2000 znaków), również
po normalizacji, aby nie klasyfikować po cichu uciętego fragmentu. Oryginał nadal jest w `request`.

Wynik lokalny zawiera `result.language`, `best_language`, `confidence`, `margin`,
`uncertain`, `calibrated`, `score_kind` i identyfikator SHA-256 pliku wag.
`prediction` nadal opisuje intencję. Pole `error` wyjaśnia błędy przygotowania/modelu;
CLI wypisuje je również na stderr.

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
from windup_gate.specialists.language import WindupLanguageSpecialist

intent = IntentClassifier.load(Path("models/intent-calibrated.joblib"))
language = WindupLanguageSpecialist(
    Path("../language-recognition/public/windup-language-recog/model.npz")
)
gate = Gate(intent, specialists={"detect_language": language})
decision = gate.analyze(Request("Jaki to język?", target_text="Nie mogę się zalogować."))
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
Domyślnie test rzeczywistych wag jest pomijany. Aby uruchomić go offline po przygotowaniu:

```bash
PYTHONPATH="../language-recognition/public/windup-language-recog" \
  WINDUP_LANGUAGE_TEST_MODEL="../language-recognition/public/windup-language-recog/model.npz" \
  .venv/bin/python -m pytest -q tests/test_language.py
```

## Daemon, hook i telemetria

- `windup-gate serve --config gate.toml` uruchamia lokalny daemon (loopback `127.0.0.1`
  albo gniazdo Unix) z ciepłym routerem i specjalistami; `preflight --socket`/`--url` jest
  klientem z bezpiecznym fallbackiem. Gotowy skrypt hooka `UserPromptSubmit` i pomiary
  latencji są w [dokumentacji integracji hooków](docs/integration-hooks.md), a szablon
  skryptu w [`examples/windup-gate-preflight.sh`](examples/windup-gate-preflight.sh).
- Opcjonalna telemetria jest domyślnie wyłączona. Włączasz ją jawnie przez
  `--telemetry-log PATH`; w trybie daemona loguje `serve --telemetry-log PATH` (nie klient
  `preflight --socket`). `windup-gate export-logs` deduplikuje logi do próbek JSONL w
  `data/private/` z przeznaczeniem do ręcznego etykietowania.

## Układ

```text
src/windup_gate/
  types.py                  # Request, Prediction, Decision, ContextItem, kontrakt wire
  data.py                   # JSONL, walidacja podziałów, fingerprint danych
  training.py               # trening i zapis modelu (także kalibracja sigmoidem)
  text.py                   # wspólna normalizacja tekstu
  specialists/base.py       # LocalSpecialist i wyjątki specjalistów
  specialists/intent.py     # odczyt modelu TF-IDF i predykcja
  specialists/language.py   # adapter istniejącego detektora, ładowany na żądanie
  specialists/embeddings.py # opcjonalny klasyfikator embeddingowy (eksperyment)
  policy.py                 # progi solve/enrich i budżet kontekstu
  gate.py                   # routing, rejestr specjalistów i wykonanie zadań
  baselines.py              # deterministyczny baseline regułowy
  tools.py                  # leksykalny selektor narzędzi z katalogu (WG-012)
  evaluation.py             # raport klasyfikacji, kalibracji i doboru progów
  config.py                 # wczytywanie i walidacja gate.toml + budowa Gate
  server.py                 # lokalny daemon 127.0.0.1 / Unix socket i klient
  telemetry.py              # opcjonalny lokalny log JSONL i eksport próbek
  cli.py                    # CLI: train, preflight, serve, export-logs, analyze, evaluate
```

Zamiast osobnych skryptów z pierwotnego planu używamy jednego CLI, żeby nie dublować
logiki treningu i ewaluacji. Serwer HTTP, LLM i frontend nie są wymagane na tym etapie.

Komendy CLI: `train`, `preflight`, `serve`, `export-logs`, `analyze` (kompatybilność z v1)
i `evaluate`.
