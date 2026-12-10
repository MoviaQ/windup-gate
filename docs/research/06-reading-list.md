# 06. Lista lektur według decyzji

Nie czytaj wszystkiego. Wybierz decyzję, którą teraz podejmujesz, i przeczytaj
tylko jej ścieżkę.

## Ścieżka 0: „Czy ten projekt ma sens?” (2–3 godziny)

1. [FrugalGPT](https://arxiv.org/abs/2305.05176) — abstrakt i sekcja o kaskadzie.
2. [RouteLLM](https://arxiv.org/abs/2406.18665) — wstęp i metryki kosztu/jakości.
3. [Machine Learning with a Reject Option: A Survey](https://arxiv.org/abs/2107.11277)
   — sekcje 1–2 (pojęcia i powody odrzucenia).
4. [CLINC150](https://arxiv.org/abs/1909.02027) — wstęp (OOS jako osobny problem).
5. [Leakage and the Reproducibility Crisis](https://www.cell.com/patterns/fulltext/S2666-3899(23)00159-9)
   — przejrzyj listę typów leakage.

Po tym powinieneś umieć odpowiedzieć: co Gate ma oszczędzać, wobec czego się go
mierzy i gdzie może się oszukiwać.

## Ścieżka 1: przed następnym eksperymentem z progami

1. [Selective Classification for Deep Neural Networks](https://arxiv.org/abs/1705.08500)
   — krzywa ryzyko/pokrycie.
2. [A Gentle Introduction to Conformal Prediction](https://arxiv.org/abs/2107.07511)
   — rozdziały 1–2.
3. [Conformal Risk Control](https://arxiv.org/abs/2208.02814) — idea i założenia.
4. [Statistical Comparisons of Classifiers over Multiple Data Sets](https://jmlr.org/papers/v7/demsar06a.html)
   — który test kiedy.
5. [On Over-fitting in Model Selection](https://jmlr.org/papers/v11/cawley10a.html)
   — dlaczego „najlepszy próg” jest obciążony.
6. [Pervasive Label Errors](https://arxiv.org/abs/2103.14749) — dlaczego test też
   może być błędny.

## Ścieżka 1b: przed przeglądem etykiet

1. [Datasheets for Datasets](https://arxiv.org/abs/1803.09010) — co powinien
   zawierać opis danych.
2. [Counting on Consensus](https://arxiv.org/html/2603.06865v2) — kappa vs alpha.
3. [Pervasive Label Errors](https://arxiv.org/abs/2103.14749) i
   [Learning from Noisy Labels: A Survey](https://arxiv.org/abs/2007.08199).

## Ścieżka 2: przed kalibracją i raportem niepewności

1. [On Calibration of Modern Neural Networks](https://arxiv.org/abs/1706.04599).
2. [Strictly Proper Scoring Rules](https://www.tandfonline.com/doi/abs/10.1198/016214506000001437)
   — wystarczy zrozumieć Brier i log loss.
3. [A Survey of Uncertainty in Deep Neural Networks](https://arxiv.org/abs/2107.03342)
   — słownik pojęć.
4. [Deep Ensembles: A Loss Landscape Perspective](https://arxiv.org/abs/1912.02757)
   — opcjonalnie, jeśli myślisz o wielu modelach.

## Ścieżka 3: przed decyzją o wielu etykietach (WG-014)

1. [Few-shot Learning for Multi-label Intent Detection](https://arxiv.org/abs/2010.05256).
2. [Multi-ConvFit](https://aclanthology.org/anthology-files/pdf/emnlp/2022.emnlp-main.512.pdf).
3. [WG-014 proposal](../wg-014-multilabel-proposal.md) — nasze wymagania.
4. Dokumentacja scikit-learn: metryki multi-label (subset accuracy, Hamming,
   micro/macro, ranking).

## Ścieżka 4: przed drugim językiem

1. [MASSIVE](https://arxiv.org/abs/2204.08582) — dane i protokół.
2. [PL-MTEB](https://arxiv.org/abs/2405.10138) — polskie embeddingi.
3. [KLEJ](https://arxiv.org/abs/2005.00630) i [LEPISZCZE](https://proceedings.neurips.cc/paper_files/paper/2022/file/890b206ebb79e550f3988cb8db936f42-Paper-Datasets_and_Benchmarks.pdf)
   — polskie benchmarki.
4. [PolEval](https://poleval.pl/) — co już istnieje dla polskiego.

## Ścieżka 4b: przed raportem detektora języka

1. [Automatic Language Identification in Texts: A Survey](https://doi.org/10.1613/jair.1.11675).
2. [Identifying Open Challenges in Language Identification](https://doi.org/10.18653/v1/2025.acl-long.891).
3. [GlotLID](https://arxiv.org/abs/2310.16248) — metryki F1/FPR.
4. [Code-Switched LID is Harder Than You Think](https://arxiv.org/abs/2402.01505).

## Ścieżka 5: przed rozbudową selekcji narzędzi

1. [MetaTool](https://arxiv.org/abs/2310.03128) — „czy użyć” vs „które”.
2. [LLM-Based Agents for Tool Learning: A Survey](https://link.springer.com/article/10.1007/s41019-025-00296-9).
3. [MCPAgentBench](https://arxiv.org/abs/2512.24565) — realna skala.
4. [How Many Tools Should an LLM Agent See?](https://arxiv.org/abs/2605.24660) — metryka.

## Ścieżka 6: zanim dodasz nowy model lub embedding

1. [SetFit](https://arxiv.org/abs/2209.11055).
2. [Bag of Tricks for Efficient Text Classification](https://arxiv.org/abs/1607.01759).
3. [Knowledge Distillation: A Survey](https://arxiv.org/abs/2006.05525) — jeśli
   myślisz o LLM jako nauczycielu.
4. [Small Language Models: Survey](https://arxiv.org/abs/2409.15790).

## Czego nie czytać teraz

- Szczegółów architektur transformerów i papierów o treningu LLM: nie zmienią
  następnego eksperymentu.
- Zaawansowanej teorii conformal: najpierw potrzebujesz danych i prostego progu.
- SelectiveNet: dopiero gdy prosty selektor okaże się niewystarczający.
- Paperów o wielojęzycznych LLM: dopiero po decyzji o drugim języku.

## Zasada czytania

Dla każdej pracy zapisz trzy rzeczy: (1) jakie pytanie zadaje, (2) jaki ma dowód
i na jakich danych, (3) co konkretnie zmieni w naszym następnym eksperymencie.
Jeśli punkt 3 jest pusty, odłóż pracę.
