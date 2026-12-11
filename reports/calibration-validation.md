# Kalibracja i dobór progów (WG-010)

Run: `run-20261010T141042779261`, data: 2026-10-10T14:10:42.988394+00:00. Pełny wynik: [calibration-validation.json](calibration-validation.json).

Eksperyment izolowany: trening na curated `train`, dobór progów na curated
`validation`. Zamrożonego splitu `test` nie otwierano (nawet hashem).

## Odtworzenie

```bash
.venv/bin/python experiments/calibration.py
```

## Wersje i źródła

- Train: 150, fingerprint `1eeb5657d43e5b2dad0aa8efe97187f0c93483cda71339ff90bc6d9152baf2a7`.
- Validation: 50, fingerprint `7e19e7c227af6f886f3d56c01e9adbc280699be355657f270ef501302826823b`.
- 3 × StratifiedGroupKFold (shuffle, seed 42), grupy rozłączne.
- Baseline TF-IDF(1,2, sublinear)+LogReg(C=4): `uncalibrated_probability`.
- Calibrated: ten sam pipeline, CalibratedClassifierCV(sigmoid, ensemble=False): `sigmoid_calibrated_probability`.
- sklearn 1.9.1, Python 3.12.3; review: pending.

## Wynik

| Wariant | Acc | F1 | Brier | ECE | Default 0,6/0,15 | Wybrane |
|---|---|---|---|---|---|---|
| baseline | 0.6800 | 0.6904 | 0.5349 | 0.2703 | 4/4 (cov 0.08) | {'min_score': 0.4, 'min_margin': 0.15} 19/20 (feasible) |
| calibrated | 0.7000 | 0.6831 | 0.4108 | 0.1829 | 25/28 (cov 0.56) | {'min_score': 0.6, 'min_margin': 0.45} 22/23 (feasible) |

Cel: acc ≥ 95% i cov ≥ 30% (min 15) na 50. Siatka 441 par.

## Ograniczenia

- Synthetic curated v1 only; human review pending, not real-user quality.
- Validation holds 50 rows; threshold tuning is not independent evaluation.
- No 95% claim transfers to real messages; rerun after any data or code change.
- 50 syntetycznych przykładów to nie dowód jakości ani oszczędności LLM.
