# Benchmark czasu i zasobów (WG-011)

Lokalny pomiar bez sieci, bez LLM i bez końcowego zbioru testowego.
Wejścia to stałe neutralne teksty w `benchmarks/benchmark_gate.py`
(`BENCHMARK_INPUTS`, długości 45–597 znaków). Nic nie zmienia w aplikacji.

## Uruchomienie

```bash
.venv/bin/python benchmarks/benchmark_gate.py --output reports/performance.json
```

Domyślnie: 30× start procesu i import, 30× load modelu i zimny predict,
3×200 rozgrzanych predictów po rozgrzewce 10. Model jawnie przez `--model`
(domyślnie `../windup-gate/models/intent.joblib`, tylko odczyt).

Przydatne opcje:

```bash
.venv/bin/python benchmarks/benchmark_gate.py --help
.venv/bin/python benchmarks/benchmark_gate.py --process-repeats 5 --load-repeats 5 \
  --predict-repeats 20 --warmup 5 --warmed-runs 1 --output /tmp/smoke.json
```

## Co mierzy (osobno)

- `process_startup_ms` — start pustego procesu Pythona (koszt interpretera).
- `import_app_ms` — świeży proces tylko importujący aplikację (głównie sklearn).
- `load_intent_ms` — powtarzany `IntentClassifier.load` (odczyt wag joblib).
- `cold_first_predict_ms` — pierwszy predict w świeżym procesie (mierzy dziecko,
  bez kosztu spawnowania).
- `warmed_predict_ms` — predict po rozgrzewce, 3 przebiegi potwierdzające.
- `memory` — tylko RSS procesu (baseline / po loadzie / peak); to nie jest
  dokładna pamięć samego modelu. Rozmiar wag na dysku osobno w `environment`.
- `language` — zimny vs rozgrzany pomiar detektora tylko gdy podano
  `--language-model`; bez konfiguracji jest `null` („nie zmierzono", nie 0 ms).

Każda miara raportuje `p50`/`p95` (plus mean/min/max i liczebności).
Istniejący plik wyjściowy nie jest nadpisywany po cichu — skrypt dobiera
nazwę z przyrostkiem `-N`.

## Ograniczenia

- Wyniki dotyczą tego komputera i środowiska (wersje i sprzęt w JSON).
- Pojedynczy przebieg jest zaszumiony — raport zawiera co najmniej 2 pełne
  przebiegi; nie wyciągamy wniosków o oszczędnościach względem LLM bez
  porównywalnego pomiaru LLM.
- Teksty benchmarkowe nie pochodzą ze zbioru testowego modelu.
