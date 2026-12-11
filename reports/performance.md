# Performance report (WG-011)

Dwa pełne lokalne przebiegi, bez sieci i bez LLM. Surowe dane:
`reports/performance.json` (przebieg 1) i `reports/performance-1.json`
(przebieg 2). Metoda i wejścia: `docs/benchmark.md`.
Model: `../windup-gate/models/intent.joblib` (26 021 B, tylko odczyt).

## Latencje (ms)

| miara | przebieg 1 p50 | przebieg 1 p95 | przebieg 2 p50 | przebieg 2 p95 |
|---|---|---|---|---|
| start procesu (n=30) | 15,55 | 21,81 | 14,96 | 18,75 |
| import aplikacji (n=30) | 1611,07 | 1830,34 | 1399,81 | 1431,81 |
| load intent (n=30) | 2,30 | 2,50 | 2,33 | 2,61 |
| zimny first predict (n=30) | 0,94 | 1,41 | 0,92 | 1,01 |
| warmed run0 (n=200) | 0,80 | 1,04 | 0,80 | 1,08 |
| warmed run1 (n=200) | 0,77 | 0,91 | 0,79 | 0,93 |
| warmed run2 (n=200) | 0,77 | 0,90 | 0,81 | 0,95 |

Rozgrzewka 10, wejścia stałe 45–597 znaków (7 tekstów, patrz JSON).
Dominuje import aplikacji (~1,4–1,6 s, głównie sklearn); sam predict
to poniżej 1 ms po rozgrzewce i ~0,9 ms na zimno.

## Pamięć i środowisko

- RSS procesu: baseline ~14,5 MB → po loadzie ~120,9/121,1 MB,
  peak ~120,9/121,2 MB. To pamięć całego procesu, nie samego modelu.
- Wagi na dysku: 26 021 B (osobna wielkość niż RSS).
- Środowisko: Python 3.12.3, scikit-learn 1.9.1, joblib 1.6.0,
  Linux minipclaw x86_64, 4 CPU / 4 wątki, RAM 7 998 192 kB.
- Detektor języka: nie skonfigurowano → `language: null` (nie zmierzono,
  nie 0 ms). Nie instalowano ekstra `language`, nie szukano wag.

## Ograniczenia

- Pomiar dotyczy tego komputera; import wahał się między przebiegami
  (1,40 vs 1,61 s p50) — to szum rozruchu, nie regresja.
- Brak porównywalnego pomiaru LLM, więc brak wniosków o oszczędnościach.
- Wejścia syntetyczne, nie zbiór testowy; pokrycie testami nie mierzy jakości.
