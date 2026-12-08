# Embeddingi jako porównanie (WG-013)

Data: 2026-12-08 (Asia/Tokyo). Surowy wynik: [embedding-comparison.json](embedding-comparison.json).

Porównanie TF-IDF, reguł słów kluczowych i małego encodera wielojęzycznego na tym samym
podziale `data/curated`. Wynik jest negatywny dla embeddingów w tym ustawieniu. To
poprawny wynik eksperymentu, nie dowód, że embeddingi są ogólnie gorsze.

## Model i przygotowanie

- Encoder: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`.
- Licencja: Apache-2.0. Wymiar: 384. Rozmiar lokalnych plików: 479 729 010 B.
- Wersje: sentence-transformers 5.7.0, transformers 5.27.0, torch 2.14.1,
  scikit-learn 1.9.1, Python 3.13.5.
- Ładowanie z lokalnego cache: `local_files_only=True`; bez pobierania przy predykcji.
- Zależność opcjonalna: `uv sync --locked --extra embeddings`. `uv.lock` jest
  zaktualizowany; podstawowy wariant projektu nadal nie wymaga torch.

Uruchomienie bez sieci:

```bash
HF_HUB_OFFLINE=1 .venv/bin/python benchmarks/embedding_intent.py \
  --repeats 10 --output reports/embedding-comparison.json
```

## Protokół

- Trening: 150 przykładów `data/curated/train` (75 grup).
- Ocena: 50 przykładów `data/curated/validation` (25 grup).
- `test` nie był używany do oceny.
- TF-IDF: ten sam pipeline co w projekcie (unigramy/bigramy, `sublinear_tf`, C=4,0).
- Embeddingi: wektory 384-wymiarowe, normalizowane, LogisticRegression C=4,0.
- Reguły: deterministyczne reguły z `baselines.py`.
- Progi polityki: domyślne 0,60 / 0,15, bez dostrajania w tym eksperymencie.
- Powtórzenia predykcji: 10 przejść po 50 tekstach = 500 pomiarów na metodę.

## Wynik

| Metoda | Accuracy | Macro-F1 | Coverage | Poprawność przyjętych |
|---|---:|---:|---:|---:|
| TF-IDF | 0,84 | 0,8349 | 34% | 100% |
| Reguły | 0,86 | 0,8654 | 66% (non-other) | 100% (non-other) |
| Embeddingi | 0,68 | 0,6858 | 36% | 94,4% |

Jakość prawdopodobieństw (tylko modele):

| Miara | TF-IDF | Embeddingi |
|---|---:|---:|
| Brier (niżej lepiej) | 0,3851 | 0,4144 |
| Log loss (niżej lepiej) | 0,8063 | 0,8205 |
| ECE (niżej lepiej) | 0,3131 | 0,1581 |

Embeddingi mają lepsze ECE, ale gorszy Brier, log loss i accuracy. Nie są lepiej
skalibrowane w sensie pełnego rozkładu klas; ECE patrzy tylko na maksymalną pewność.
Reguły mają `non_other_coverage`, którego nie należy porównywać z `coverage` polityki
modeli.

Koszt:

| Miara | TF-IDF | Reguły | Embeddingi |
|---|---:|---:|---:|
| Czas dopasowania | 152,5 ms | 0 ms | 1058,8 ms |
| Predykcja p50 / p95 | 0,37 / 1,10 ms | 0,012 / 0,016 ms | 17,18 / 22,51 ms |
| Rozmiar artefaktu | 51 899 B | 0 B | 16 971 B |
| Ładowanie encodera | — | — | 2137 ms |
| Encoder na dysku | — | — | 479 729 010 B |

Szczyt RSS procesu po benchmarku: 583,4 MB. Obejmuje torch, encoder i oba modele;
to nie jest przyrost pamięci pojedynczej predykcji.

## Interpretacja

W tym małym, syntetycznym zbiorze krótkich polskich poleceń TF-IDF i reguły wypadły
lepiej niż mini-encoder. Możliwe przyczyny: bardzo mało danych treningowych, krótkie
teksty, brak dostrajania encodera i to, że polecenia mają wyraźne słowa kluczowe.
Embeddingi nie są „z definicji” lepsze; wynik zależy od danych i kosztu.

Nie dostrajano hiperparametrów ani progu pod embeddingi. Wynik negatywny jest
wystarczającym rezultatem WG-013. Nie zmieniono domyślnego modelu ani routingu.

## Ograniczenia

- 150/50 przykładów syntetycznych; różnice między metodami są niepewne.
- Encoder jest mały i wielojęzyczny, nie dostrojony do polskich intencji.
- `test` pozostał odłożony; to nie jest końcowa ocena jakości.
- Predykcja embeddingów zawsze ma wektor dla niepustego tekstu, więc `has_features`
  nie działa jak filtr nieznanych słów w TF-IDF. To część różnicy w coverage.
- Brak pomiaru GPU, energii i pamięci pojedynczego wywołania.
- Nie mierzono kosztu pobrania modelu; użyto lokalnego cache i trybu offline.
- Brak oszczędności LLM: nie wywoływano LLM.

## Weryfikacja

Testy specjalisty embeddingów używają lekkiego, deterministycznego encodera i nie
wymagają torch. Obejmują dopasowanie, predykcję, zapis/odczyt, brak nadpisywania,
błędne etykiety, zły kształt wektorów i uszkodzony artefakt. Pełny zestaw testów
projektu przechodzi; Ruff i Pyright są czyste. Testy nie mierzą jakości modelu.
