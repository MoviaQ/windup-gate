# Protokół kalibracji WG-010 (eksperyment izolowany)

Wersja protokołu: v1, 2026-10-10. Status przeglądu człowieka danych: oczekujący.

## Cel

Porównać wariant niekalibrowany z kalibracją sigmoid na syntetycznym zbiorze
curated v1. Wybrać progi akceptacji na walidacji według jawnego celu.
To nie jest niezależna ocena końcowa ani dowód jakości na produkcji.

## Dane

- `data/curated/train.jsonl` (150) do treningu, `data/curated/validation.jsonl`
  (50) do doboru progów. Zamrożony `test.jsonl` nie jest otwierany wcale —
  eksperyment ma własny loader (`experiments/calibration_data.py`), który czyta
  tylko train, validation i manifest, i sprawdza pola, duplikaty ID i tekstów,
  rozłączność grup oraz zgodność liczebności, grup i fingerprintów z manifestem.
- Nie używamy produkcyjnych `train` / `evaluate` / `load_splits`, bo czytają test.

## Modele

- Baseline: `TfidfVectorizer(ngram_range=(1,2), sublinear_tf=True)` +
  `LogisticRegression(C=4.0, max_iter=1000, random_state=42)`, fit na całym train.
- Calibrated: ten sam pipeline jako estimator w
  `CalibratedClassifierCV(method="sigmoid", cv=<3 jawne foldy>, ensemble=False,
  n_jobs=1)`. Foldy to `StratifiedGroupKFold(n_splits=3, shuffle=True,
  random_state=42)` zmaterializowane wyłącznie z grup train; każda część
  każdego foldu zawiera wszystkie 5 etykiet, grupy są rozłączne, każdy wiersz
  jest w held-out dokładnie raz. Funkcja fit nie otrzymuje walidacji.
- Całego train nie wektoryzujemy przed kalibracją: klony pipeline uczą słownik
  tylko na fold-train. Predykcja kalibrowana idzie przez zewnętrzne
  `predict_proba`, kolumny mapujemy przez `model.classes_` do `LABELS`.
  `has_features` liczymy z finalnego TF-IDF (dla `ensemble=False` to estimator
  dopasowany na całym train). Akceptację liczy istniejący
  `Policy.rejection_reason` przez `Prediction` ze `score_kind` wariantu
  (`uncalibrated_probability` / `sigmoid_calibrated_probability`).
  `other` i brak cech są odrzucane.

## Metryki

- Dla obu wariantów na całej walidacji (z `other`): accuracy, macro-F1, macierz
  pomyłek, raport klas, błędy z id/score/margin/accepted dla progów
  default i wybranych.
- Brier multiclass: średnia po wierszach z `sum_c (p_c − onehot_c)^2`
  (bez dzielenia przez liczbę klas i bez /2).
- ECE: dokładność vs max-prob w 10 równych koszykach (ostatni zawiera 1.0);
  puste koszyki pomijamy, liczebności jawne.

## Progi

- Siatka z góry: score 0..1 co 0.05 i margin 0..1 co 0.05 (21 × 21 = 441),
  zawiera default 0.6/0.15. Cel: accuracy ≥ 95% i coverage ≥ 30% na val50
  (min 15 przyjętych). Cel sprawdzamy na licznikach, bez zaokrągleń.
- Wybór: najpierw max coverage, potem max accepted_accuracy, potem wyższa para
  progów (deterministycznie). Gdy nic nie spełnia celu: `status="infeasible"`,
  `selected_thresholds=null` (nie zwracamy "najbliższego"). Accuracy to null,
  gdy przyjętych jest 0. Raport zawiera całą siatkę (441) i krzywą frontier
  (accepted/correct/wrong).

## Artefakty

- Schemat własny `wg010-calibration-experiment-v1` (nie produkcyjny schema 1).
- Modele w nowym unikalnym `models/calibration-v1/<run-id>/` (`mkdir` bez
  nadpisywania, zapis `xb`, roundtrip przeładowania z identycznymi probas).
- `reports/calibration-validation.json` i `.md`. Metadane: seed, foldy (ID
  i grupy), klasy, fingerprinty i SHA256 plików train/val, hash protokołu
  i `uv.lock`, wersje, data, review pending, ograniczenia syntetyczne.
  Hash testu finalnego pomijamy (plik nieotwierany).

## Odtworzenie

```bash
.venv/bin/python experiments/calibration.py
```

Jeden baseline, jeden sigmoid; regulacji nie zmieniamy po wyniku.

## Ograniczenia

- Tylko 50 walidacyjnych (10 na rodzinę); strojenie progów to nie niezależna
  ocena. Brak claimu 95% na realnych wiadomościach. Dane syntetyczne jednego
  autora AI, przegląd człowieka oczekuje.
