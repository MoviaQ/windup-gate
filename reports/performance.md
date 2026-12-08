# Czas i zasoby (WG-011)

Data: 2026-12-08 (Asia/Tokyo). Surowy wynik: [performance.json](performance.json).

Pomiar lokalnego rozpoznawania intencji i opcjonalnego detektora języka. To nie jest
porównanie z LLM: nie mierzono LLM, więc nie wolno z tych liczb wnioskować o
oszczędnościach względem API.

## Uruchomienie

```bash
.venv/bin/python benchmarks/benchmark_gate.py \
  --repeats 1000 --startup-repeats 15 --load-repeats 15 --language-repeats 50 \
  --language-source ../language-recognition/public/windup-language-recog \
  --language-weights ../language-recognition/public/windup-language-recog/model.pt \
  --output reports/performance.json
```

Bez `--language-source` i `--language-weights` skrypt zapisuje `measured: false` dla
detektora języka. Nie podstawia zera ani nie zgaduje wyniku. Benchmark nie używa sieci.

## Metoda

- Środowisko: macOS 27.0, arm64, 12 CPU, Python 3.13.5, scikit-learn 1.9.1.
- Model intencji: `tfidf-logreg-v1-c1891f61595d`, plik 26 021 B.
- Detektor języka: `windup-language-recog-sha256-358586ac…`, wagi 67 879 025 B.
- Zegar: `time.perf_counter()` (monotoniczny). Percentyle: nearest-rank na
  posortowanych próbkach.
- Wejścia intencji: 8 jawnych lokalnych poleceń, od krótkich do dłuższych; w tym
  tekst spoza słownika. Nie użyto końcowego `test` ani danych benchmarkowych z modelu.
- Rozgrzewka: jedno wywołanie `predict` dla każdego tekstu przed pomiarem.
- Proces: 15 razy nowy proces Pythona wykonujący `import windup_gate`.
- Ładowanie modelu: 15 razy `IntentClassifier.load` tego samego artefaktu; system
  plików jest rozgrzany. Pierwszy odczyt może być wyraźnie wolniejszy.
- Predykcja intencji: 1000 pojedynczych wywołań `predict`, teksty cyklicznie.
- Detektor języka: pierwsze wywołanie obejmuje leniwe zaimportowanie źródeł i
  wczytanie wag; potem 50 rozgrzanych wywołań.
- Pamięć: szczyt RSS procesu po benchmarku (`ru_maxrss`). To inna wielkość niż
  rozmiar wag na dysku.

## Wynik

| Miara | p50 | p95 |
|---|---:|---:|
| Start nowego procesu (`import windup_gate`) | 83,0 ms | 123,7 ms |
| Ładowanie modelu intencji | 1,28 ms | 24,0 ms |
| Rozgrzana predykcja intencji | 0,36 ms | 0,84 ms |
| Detektor języka, rozgrzany | 0,41 ms | 0,87 ms |

Dodatkowo:

- Pierwsze wywołanie detektora języka: **2158 ms**. Obejmuje import Pythona/torch,
  źródła detektora, wczytanie 67,9 MB wag i pierwszą predykcję. To nie jest sam czas
  predykcji.
- Szczyt RSS po benchmarku: **109,6 MB**.
- Model intencji na dysku: **26 021 B**; wagi detektora: **67 879 025 B**.

p95 ładowania modelu (24 ms) jest wyraźnie większy od p50 (1,28 ms), bo jeden odczyt
trafił na zimniejszy stan systemu plików. Podobnie start procesu ma ogon związany z
systemem i interpreterem. Przy małej liczbie próbek p95 jest niepewne; liczby należy
traktować jako orientacyjne dla tego komputera, nie jako stałe.

## Ograniczenia

- Brak pomiaru GPU, zużycia energii i pamięci pojedynczego wywołania (RSS to szczyt
  całego procesu, nie przyrost na predykcję).
- Brak porównywalnego pomiaru LLM. Nie obliczaj „oszczędności” przez odejmowanie tych
  czasów od nieistniejącego pomiaru API.
- Detektor języka wymaga opcjonalnego extra `language` i lokalnych wag; bez nich wynik
  jest jawnie „nie zmierzono”.
- Wyniki zależą od maszyny, cache i obciążenia. Powtórz pomiar na docelowym sprzęcie.
- Model intencji jest mały i trenowany na 60 syntetycznych przykładach; czas predykcji
  nie mówi nic o jakości odpowiedzi.
- Nie mierzono zimnego startu całego CLI ani pojedynczego polecenia `windup-gate analyze`.
  Start procesu i import pakietu są podane osobno, żeby nie mieszać ich z predykcją.

## Weryfikacja

Benchmark wykonano na istniejącym `models/intent.joblib`; nie trenowano nowego modelu.
Nie zmieniono aplikacji, polityki ani danych. Pełny JSON zawiera teksty wejściowe,
wersje, sprzęt i metodę. Testy projektu przechodzą; benchmark nie jest testem
jednostkowym i nie jest częścią CI.
