# WindUp Gate — zakres i sens projektu

Stan opisu: 2026-12-14. Ten dokument wyjaśnia projekt nowej osobie lub sesji agenta,
bez znajomości wcześniejszej rozmowy. Architektura docelowa v2 jest opisana w
[planie przebudowy v2](../plans/v2-prerouter-architecture.md), status i właściciele
w [KANBAN.md](../KANBAN.md), a szczegółowe wymagania w [kartach zadań](tasks.md).

## 1. Co budujemy i po co

WindUp Gate to hobbystyczny, edukacyjny projekt w Pythonie rozwijany w kierunku
**lokalnego pre-routera (pre-flight) przed dużym modelem LLM**.
Sprawdzamy, ile prostych decyzji i pracy przygotowawczej można wykonać małymi,
szybkimi modelami lokalnymi — albo **przejmując proste zadanie w całości**
(np. detekcja języka), albo **przygotowując gotowy kontekst** dla dużego LLM
(np. pliki/fragmenty znalezione lokalnie przez przyszłego adaptera `anna-grep`),
zamiast zmuszać duży model do wielorundowej eksploracji.

Docelowy przepływ decyzji w v2:

```text
Oryginalne żądanie (+ opcjonalny workspace / metadane)
  -> kontrola wejścia (bez cichego obcinania)
  -> Router (klasyfikator / reguły / hybryda)
  -> Polityka (osobne progi dla solve i enrich, budżet kontekstu, abstynencja)
       -> specjalista typu "solve" kończy zadanie sam: local (completed=True)
       -> specjalista typu "enrich" przygotowuje kontekst dla LLM: enrich (completed=False)
       -> brak pewności, brak specjalisty, błąd lub przekroczenie budżetu: fallback (completed=False)
```

Duży LLM jest potencjalnym odbiorcą wyników `enrich` i `fallback`, ale sam Gate
go nie wywołuje i nie wykonuje ukrytych zapytań sieciowych. Oszczędności czasu,
tokenów i kosztów wymagają osobnego benchmarku end-to-end (WG-023); sama
klasyfikacja intencji ich nie dowodzi.

## 2. Co już istnieje (stan po v1, przed przebudową v2)

| Element | Obecny stan | Ograniczenie |
|---|---|---|
| CLI `train`, `analyze`, `evaluate` | Działa lokalnie | Konfiguracja przez flagi; brak `gate.toml`, `preflight` i daemona (WG-019, WG-020) |
| Klasyfikator intencji | TF-IDF + regresja logistyczna (surowa i skalibrowana sigmoidem) | 5 sztywnych etykiet v1 w core; trening na syntetycznych danych (WG-018) |
| Polityka decyzji | Progi score i margin, odrzucenie pustych/długich wejść i jawnej potrzeby historii | Wspólne progi; brak osobnych progów `solve`/`enrich` i budżetu kontekstu (WG-017) |
| Identyfikacja języka | Adapter istniejącego `MoviaQ/windup-language-recog` | Podpięty na sztywno w `Gate`; zimny start PyTorch ~2,16 s w CLI (WG-017, WG-020) |
| Narzędzia porównawcze i badania | Reguły słów kluczowych, selektor katalogu narzędzi, benchmark latencji, eksperyment z embeddingami | Moduły badawcze nie są jeszcze wpięte w wspólny interfejs routera v2 |
| Dane | 100 przykładów `data/demo/` + 250 `data/curated/` | 100% syntetyczne; przegląd człowieka i zbiór realnych promptów nadal przed nami (WG-021) |

Detektor języka jest już projektem użytkownika i został podpięty w WG-006.
Nie trenujemy drugiego detektora. Źródła i wagi pozostają w osobnym repo:
[MoviaQ/windup-language-recog](https://github.com/MoviaQ/windup-language-recog).
Instrukcja konfiguracji jest w [README](../README.md#istniejący-detektor-języka),
a wersja, licencje i dowody integracji w [raporcie](../reports/language-integration.md).

Ważne rozróżnienie: język **polecenia** i język **analizowanego tekstu** to dwie rzeczy.
Intencję rozpoznajemy z `Request.text`; język z `Request.target_text`.

## 3. Kierunek prac w v2

Przebudowa v2 jest rozbita na małe, niezależne kroki (każdy kończy się zielonymi testami):

1. **WG-016** — porządki techniczne (deduplikacja `_is_accepted`, `tests/conftest.py`,
   `pyright` dla testów, wspólne helpery benchmarków, ochrona `data/curated/build.py`).
2. **WG-017** — kontrakt v2 (`ContextItem`, `SpecialistOutcome`, `LocalSpecialist` w trybach
   `solve`/`enrich`), wymienny `Router`, rejestr specjalistów w `Gate` oraz osobne progi i budżet
   kontekstu w `Policy`.
3. **WG-018** — dynamiczna taksonomia bez sztywnej 5-tki `LABELS` w core'u.
4. **WG-019** — konfiguracja `gate.toml` oraz komendy `preflight` i `train --calibrated`.
5. **WG-020** — lokalny daemon `windup-gate serve` (eliminacja zimnego startu modeli) i opis
   hooka przed LLM.
6. **WG-021** — opcjonalna lokalna telemetria (`data/private/logs.jsonl`) do zbierania realnych promptów.
7. **WG-022 i WG-023** — integracja `anna-grep` (`mode="enrich"`) i uczciwy benchmark end-to-end
   (dopiero po stabilizacji API `anna-grep`).

## 4. Niezmienniki projektu

Niezależnie od przejścia z v1 na v2 obowiązują stałe zasady:

- `completed=True` **wyłącznie** dla `route == "local"` (zadanie realnie zakończone lokalnie).
  `assist`, `enrich` i `fallback` zawsze mają `completed=False`.
- Oryginalne żądanie użytkownika nigdy nie jest po cichu skracane ani nadpisywane.
- Domyślne działanie jest w pełni lokalne, bez ukrytych zapytań sieciowych; ciężkie zależności
  (PyTorch, embeddingi) są ładowane leniwie.
- Model intencji i specjaliści wykonawczy mają osobne identyfikatory wersji i znaczenie score;
  nie uśredniamy ich wyników.
- `train` służy dopasowaniu, `validation` porównywaniu i doborowi progów, a `test` pozostaje
  odłożony do zamrożonej oceny końcowej.
- Dane syntetyczne i pokrycie testami nie są przedstawiane jako dowód skuteczności AI
  na rzeczywistych wiadomościach.

## 5. Odpowiedzialność modułów

| Miejsce | Odpowiedzialność |
|---|---|
| `src/windup_gate/types.py` | Wspólny kontrakt żądania, predykcji i decyzji |
| `data.py` | Odczyt JSONL, walidacja podziałów bez przecieku grup, fingerprint danych |
| `training.py` | Dopasowanie TF-IDF i regresji (surowej i skalibrowanej) wyłącznie na `train` |
| `specialists/intent.py` | Wczytanie zaufanego modelu intencji i predykcja |
| `specialists/language.py` | Leniwy adapter `windup-language-recog` |
| `specialists/embeddings.py` | Opcjonalny klasyfikator embeddingowy (eksperyment WG-013) |
| `policy.py` | Jawne zasady przyjęcia/odrzucenia predykcji i budżetowania |
| `gate.py` | Połączenie walidacji wejścia, routingu, polityki i specjalistów |
| `evaluation.py` | Ocena klasyfikacji, kalibracji i doboru progów (bez wykonywania zadań) |
| `baselines.py`, `tools.py` | Deterministyczne reguły porównawcze oraz leksykalny selektor narzędzi |
| `cli.py` | Interfejs wiersza poleceń i serializacja wyniku JSON |
| `benchmarks/` | Lokalne pomiary latencji, pamięci i porównania metod |
| `reports/` | Udokumentowane wyniki konkretnych eksperymentów z jawnymi ograniczeniami |

## 6. Dane i uczciwa ocena

- Parafrazy i warianty z tej samej rodziny mają wspólny `group_id` i trafiają do jednego podziału.
- Zbiór `data/curated/` (250 przykładów) oraz `data/demo/` (100 przykładów) są syntetyczne
  i nie zastępują prawdziwych wiadomości użytkownika.
- Prywatne logi i zbiory pozostają w ignorowanym katalogu `data/private/`; nie kopiujemy ich
  do publicznych katalogów ani raportów.
- `coverage` w ewaluatorze oznacza udział predykcji przyjętych przez politykę, nie udział
  zadań wykonanych lokalnie.

## 7. Czego nie robić przy okazji

- Nie wdrażaj funkcji z kolejnych kart WG w ramach bieżącego zadania.
- Nie nadpisuj istniejących wag modeli ani zamrożonych plików w `data/curated/` bez jawnej decyzji.
- Nie uruchamiaj `evaluate --split test` przy rutynowych zmianach aplikacji.
- Nie buduj kolejnego detektora języka i nie dodawaj wywołań zewnętrznych API LLM do Gate.
