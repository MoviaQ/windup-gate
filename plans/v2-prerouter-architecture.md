# WindUp Gate v2 — plan przebudowy na Pre-Router przed LLM

Data: 2026-12-14  
Status: plan architektoniczny (zatwierdzony kierunek; zadania rozpisane w [KANBAN.md](../KANBAN.md) i [docs/tasks.md](../docs/tasks.md)).

## 1. Dlaczego przebudowujemy (zmiana z v1 na v2)

Wersja v1 (WG-001–WG-013) była udanym laboratorium edukacyjnym: klasyfikator TF-IDF rozpoznawał 5 sztywnych intencji (`translate`, `summarize`, `code_help`, `detect_language`, `other`), a jedynym podpiętym specjalistą był `windup-language-recog`.

Nowy, docelowy cel **WindUp Gate v2** to **lokalny pre-router (pre-flight) stojący przed dużym LLM**:
małe, szybkie modele lokalne odciążają duży model na poziomie promptu — albo **przejmując proste zadanie w całości**, albo **przygotowując gotowy kontekst** (np. pliki znalezione przez `anna-grep`), żeby duży LLM nie marnował czasu i drogich tokenów na wielorundowe eksplorowanie repozytorium.

### Docelowy przepływ decyzji

```text
Oryginalny prompt (+ opcjonalny workspace / metadane)
  -> walidacja wejścia (bez cichego obcinania)
  -> Router (hybryda: szybkie reguły / klasyfikator / selektor)
  -> Polityka (progi pewności, budżet czasu i kontekstu, abstynencja)
       |
       +--> route="local"   (completed=True)
       |      Specjalista typu "solve" kończy zadanie sam (np. windup-language-recog).
       |      Duży LLM nie jest w ogóle wywoływany.
       |
       +--> route="enrich"  (completed=False)  [rozszerzenie dawnego "assist"]
       |      Specjalista typu "enrich" (np. anna-grep) wykonuje pracę przygotowawczą
       |      i zwraca ustandaryzowany kontekst (pliki, snippety, narzędzia),
       |      który trafia do dużego LLM razem z oryginalnym promptem.
       |
       +--> route="fallback" (completed=False)
              Brak pewności, brak specjalisty, błąd lub przekroczenie budżetu.
              Oryginalny prompt leci bez zmian do dużego LLM.
```

**Zasady niezmienne z v1 (zostają w v2):**
- `enrich` (dawne `assist`) i `fallback` **nigdy** nie mają `completed=True`.
- Oryginalny prompt nigdy nie jest po cichu skracany ani nadpisywany.
- Brak ukrytych wywołań sieciowych podczas predykcji; ciężkie zależności ładowane leniwie.
- Ewaluacja na odłożonym `test` oraz uczciwy pomiar end-to-end (czas + tokeny) zamiast zgadywania.

---

## 2. Audyt obecnego kodu — co trzeba poprawić przy przebudowie

Przegląd `src/windup_gate/`, `tests/`, `benchmarks/` i `docs/` wykazał konkretne blokery i długi techniczne:

| Obszar | Problem w v1 | Rozwiązanie w v2 |
|---|---|---|
| `types.py` | Globalna stała `LABELS` (5 sztywnych etykiet), `Decision.result: LanguagePrediction \| None`, `Request.target_text` skrojone pod 1 narzędzie. | Dynamiczna taksonomia; generyczne `SpecialistResult` / `ContextItem`; `Request` z `workspace` i `extra`. |
| `gate.py` | `Gate.__init__(..., language=...)` oraz 33-liniowy `if prediction.label == "detect_language":` zaszyty w routerze. | Rejestr adapterów `Mapping[str, LocalSpecialist]` z trybami `solve` i `enrich` + wspólna obsługa błędów i budżetu. |
| `data.py`, `training.py`, `intent.py`, `embeddings.py` | Walidacja na sztywno względem `LABELS` w 5 różnych plikach; brak możliwości dodania klasy bez edycji core'u. | Lista klas pobierana z manifestu/danych przy treningu i zapisywana w artefakcie modelu (`classes_`). |
| `cli.py` | Domyślnie stary model `demo`; brak `train --calibrated`, `compare-calibration`, `preflight`; na sztywno `"Language model unavailable:"`; `Policy(...)` wołane pozycyjnie; `asdict` + `json.dumps` nie serializuje `Path`. | Nowe podkomendy, `gate.toml`, ogólne błędy per specjalista, jawny serializer JSON (obsługa `Path`), argumenty nazwane w `Policy`. |
| `evaluation.py` | `_is_accepted()` duplikuje `Policy.rejection_reason()`; bezwarunkowo woła 5-klasowy polski `baselines.classify()`; `select_policy_thresholds()` ma złożoność $O(n^2)$ (wąskie gardło pod logi WG-021). | Jedno źródło prawdy (`Policy`), opcjonalny baseline zgodny z taksonomią, optymalizacja doboru progów. |
| `specialists/intent.py` & `embeddings.py` | Kolizja `schema_version=1` między różnymi typami artefaktów; `intent.py` wymaga kroku `"tfidf"`; `embeddings.py` jest martwe w runtime. | Jawne pole `artifact_kind` w metadanych artefaktu; spójny interfejs `Router`. |
| `data/curated/build.py` | Importuje produkcyjne `LABELS` i nadpisuje zamrożone pliki `train/validation/test.jsonl` w miejscu. | Zabezpieczenie przed nadpisaniem bez jawnej flagi `--force` + niezależna stała historycznej taksonomii v1. |
| Dokumentacja (`project-scope.md`, `opencode-handoff.md`) | Opisuje v1; gotowy prompt w `opencode-handoff.md` nadal każe robić ukończone WG-007. | Przepisanie `project-scope.md` i promptu startowego w `opencode-handoff.md` pod v2 już w WG-016. |
| `tools.py` & `baselines.py` | „Wyspy” niepodpięte do `Gate`; naiwny prefix-matching (`\w*`) dający false positives (`kod`→`kodeks`, `test`→`testament`); `tools.py` bez negacji. | Ujednolicenie lub świadome wpięcie do warstwy routingu + poprawa dopasowania granic słów. |
| `specialists/language.py` | Wymaga ręcznego `PYTHONPATH`; zimny start PyTorch ~2,16 s przy każdym wywołaniu CLI. | Wspólny protokół adaptera + opcjonalny lekki daemon/serwer lokalny utrzymujący wagi w RAM-ie. |
| `benchmarks/` & `tests/` | Zduplikowane `percentile()` (2 różne wzory!) i `memory_mb()`; `tests/test_pipeline.py` importuje helpery z `test_data.py` bez `conftest.py`; `pyright` nie sprawdza `tests/` ani `benchmarks/`. | Wspólne helpery benchmarkowe, `tests/conftest.py`, poszerzenie `pyright` o `tests/`. |
| Dane i integracja | 100% syntetycznych danych; brak punktu wpięcia w realny workflow przed LLM (hook / proxy / daemon). | Logowanie realnych promptów do `data/private/logs.jsonl` + tryb `preflight` (gotowy pod hooki agentowe). |

---

## 3. Docelowa architektura v2

### 3.1. Kontrakt danych (`src/windup_gate/types.py`)

```python
Route = Literal["local", "enrich", "fallback"]
SpecialistMode = Literal["solve", "enrich"]

@dataclass(frozen=True)
class Request:
    text: str
    workspace: Path | None = None
    target_text: str | None = None      # zachowane dla kompatybilności
    requires_history: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

@dataclass(frozen=True)
class ContextItem:
    """Pojedynczy element kontekstu przygotowany lokalnie dla dużego LLM (np. z anna-grep)."""
    kind: Literal["file_slice", "file_path", "tool_hint", "note"]
    source: str                         # np. "anna-grep"
    path: str | None = None
    start_line: int | None = None
    end_line: int | None = None
    content: str = ""
    score: float | None = None

@dataclass(frozen=True)
class SpecialistOutcome:
    specialist: str
    mode: SpecialistMode
    accepted: bool                      # False = specjalista sam odstąpił (np. "und" lub brak trafień)
    reason: str
    model_version: str
    payload: dict[str, Any] = field(default_factory=dict)     # dla mode="solve"
    context: tuple[ContextItem, ...] = ()                     # dla mode="enrich"
    latency_ms: float | None = None

@dataclass(frozen=True)
class Decision:
    request: Request
    route: Route
    reason: str
    handler: str | None = None
    prediction: Prediction | None = None
    completed: bool = False             # True WYŁĄCZNIE dla route="local"
    result: dict[str, Any] | None = None
    context: tuple[ContextItem, ...] = ()
    error: str | None = None
```

### 3.2. Protokół specjalisty (`src/windup_gate/specialists/base.py`)

Każdy lokalny specjalista (`windup-language-recog`, przyszły `anna-grep`, przyszły `tool-selector` itd.) implementuje jeden protokół:

```python
class LocalSpecialist(Protocol):
    name: str                           # np. "detect_language", "anna_grep"
    mode: SpecialistMode                # "solve" lub "enrich"

    def can_handle(self, request: Request) -> str | None:
        """Zwraca None jeśli wymagania są spełnione, albo kod powodu odmowy (np. 'missing_workspace')."""
        ...

    def run(self, request: Request) -> SpecialistOutcome:
        """Leniwie ładuje model/zasoby, wykonuje pracę i zwraca wynik lub jawną abstynencję."""
        ...
```

Dzięki temu `Gate.analyze()` nie zna szczegółów żadnego konkretnego modelu ani konkretnej metody routingu (woła wymienny interfejs `Router` — dziś reguły/TF-IDF, jutro One-vs-Rest lub mały model):
1. Waliduje wejście (`empty_input`, `input_too_long`, `history_required`).
2. Pyta `Router` o kandydata/kandydatów (z możliwością użycia samego routera regułowego bez ładowania `IntentClassifier`).
3. Sprawdza `Policy` — z **osobnymi progami dla trybu `solve` (wysoka precyzja, bo zastępuje LLM) i trybu `enrich` (łagodniejszy próg, bo sam specjalista może odstąpić)**.
4. Szuka specjalisty w rejestrze `self.specialists.get(label)`.
5. Sprawdza `specialist.can_handle(request)` (twardy kontekst: obecność `workspace`, `target_text` itd.).
6. Wywołuje `specialist.run(request)` z obsługą błędów (`SpecialistError`) i budżetu kontekstu (`max_context_chars`, `max_context_items`).
7. Mapuje `SpecialistOutcome` na `route="local"` (`completed=True`) albo `route="enrich"` (`completed=False`, z `context`), albo `fallback`.

### 3.3. Docelowy układ katalogów

```text
src/windup_gate/
  types.py                 # Request, Prediction, ContextItem, SpecialistOutcome, Decision
  config.py                # Odczyt gate.toml (model, progi, włączeni specjaliści, budżet kontekstu)
  policy.py                # Progi routera + budżet kontekstu dla trybu enrich
  gate.py                  # Generyczny orchestrator (zero hardcodu pod konkretny model)
  router.py                # Interfejs routera (TF-IDF, reguły, hybryda)
  telemetry.py             # Opcjonalny zapis zapytań i decyzji do data/private/logs.jsonl
  server.py                # Lekki lokalny daemon HTTP/Unix socket (eliminacja zimnego startu 2s)
  cli.py                   # train / analyze / preflight / evaluate / serve
  data.py                  # JSONL z dynamiczną taksonomią
  training.py              # Trening (surowy i skalibrowany) z zapisem klas w artefakcie
  evaluation.py            # Ewaluacja klasyfikacji + ewaluacja pre-flight (recall, kontekst, latencja)
  specialists/
    base.py                # Protokół LocalSpecialist + wspólne wyjątki
    intent.py              # Klasyfikator intencji (dynamiczne klasy)
    language.py            # Adapter windup-language-recog (mode="solve")
    anna_grep.py           # [Przyszłe] Adapter anna-grep (mode="enrich")
    tool_hints.py          # Opcjonalny adapter katalogu narzędzi (mode="enrich")
    embeddings.py          # Eksperymentalny klasyfikator embeddingowy
```

---

## 4. Kolejność wdrożenia (Fazy i zadania w Kanbanie)

Przebudowa jest podzielona na małe, niezależne etapy (każdy kończy się zielonymi testami), żeby nie rozbić projektu jednym gigantycznym commitem i żeby **nie blokować się na `anna-grep`**, który jest jeszcze w budowie:

- **Faza 1 — Fundamenty architektury (można robić od razu):**
  - **WG-016:** Porządki techniczne (deduplikacja `_is_accepted` w `evaluation.py`, `tests/conftest.py`, poszerzenie `pyright` o `tests/`, ujednolicenie helperów w `benchmarks/`).
  - **WG-017:** Nowy kontrakt `types.py` + `LocalSpecialist` (`solve` / `enrich`) + przepisanie `Gate` na rejestr specjalistów (migracja `WindupLanguageSpecialist` na nowy interfejs).
  - **WG-018:** Dynamiczna taksonomia — odpięcie `data.py`, `training.py`, `intent.py`, `policy.py`, `evaluation.py` od sztywnej 5-tki `LABELS`.
- **Faza 2 — Konfiguracja, CLI i gotowość na prawdziwe użycie (można robić od razu):**
  - **WG-019:** Plik konfiguracyjny `gate.toml` + modernizacja CLI (`preflight`, `train --calibrated`, ogólne komunikaty błędów, budżet kontekstu w `Policy`).
  - **WG-020:** Lokalny daemon / serwer (`windup-gate serve`) + klient, żeby pozbyć się 2-sekundowego zimnego startu modeli i umożliwić wpięcie jako hook przed LLM (np. `UserPromptSubmit`).
  - **WG-021:** Lokalna telemetria i pętla danych (`data/private/logs.jsonl`) + narzędzie do przeglądu i etykietowania prawdziwych promptów.
- **Faza 3 — Wpięcie `anna-grep` i weryfikacja wartości biznesowej (gdy `anna-grep` będzie gotowy):**
  - **WG-022:** Adapter `specialists/anna_grep.py` (`mode="enrich"`) z obsługą `workspace`, timeoutów, budżetu znaków/plików i jawnej abstynencji.
  - **WG-023:** Benchmark end-to-end: porównanie pracy z dużym LLM **z Gate (`anna-grep`) vs bez Gate** — mierzymy realną liczbę rund, zużycie tokenów i całkowity czas odpowiedzi.

### Co z WG-014 (wieloetykietowość)?
Zostaje **wstrzymane**. Dopóki taksonomia się zmienia pod realne narzędzia (`detect_language`, `anna_grep` itd.) i nie mamy prawdziwych promptów z użycia, budowanie wieloetykietowości na 5 syntetycznych intencjach v1 byłoby przedwczesne. Wrócimy do tego, gdy z logów WG-021 wyjdzie, że jeden prompt regularnie wymaga uruchomienia dwóch lokalnych specjalistów naraz.
