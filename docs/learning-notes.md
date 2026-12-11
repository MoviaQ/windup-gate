# Jak działa nasz klasyfikator intencji

Krótki materiał do nauki na działającym kodzie.

## Jak uruchomić przykłady

Z katalogu tego projektu (`windup-gate-wg009`):

```bash
uv sync --locked
.venv/bin/python
```

Wszystkie bloki Pythona poniżej uruchamiaj **po kolei w jednej sesji**
`.venv/bin/python` — pierwszy blok zakłada zmienne (`MODEL_PATH`, `clf`,
`gate`, `tfidf`, `est`), z których korzystają następne. Potrzebne pliki:
`models/intent.joblib`, `src/windup_gate/`, `data/demo/validation.jsonl`,
`reports/demo-validation.md` i `reports/demo-validation.json`. Wyniki pod
blokami to dokładne wyjście z tego środowiska (scikit-learn 1.9.1, model
`tfidf-logreg-v1-c1891f61595d`, 2026-10-10). Jedyna rzecz do ewentualnej
zmiany to ścieżka modelu:

```python
from pathlib import Path
from windup_gate import Gate, Request
from windup_gate.specialists.intent import IntentClassifier

# W tym worktree używamy istniejących, zaufanych wag z głównego katalogu:
MODEL_PATH = Path("../windup-gate/models/intent.joblib")
# Gdy pracujesz w głównym katalogu projektu, użyj zamiast tego:
# MODEL_PATH = Path("models/intent.joblib")
clf = IntentClassifier.load(MODEL_PATH)
gate = Gate(clf)
tfidf = clf.pipeline.named_steps["tfidf"]
est = clf.pipeline.named_steps["classifier"]
```

## 1. Cała ścieżka na jednym poleceniu

```python
d = gate.analyze(Request("Przetłumacz proszę wiadomość na angielski"))
print(d.route, d.reason, d.prediction.label, round(d.prediction.score, 4))
```

```text
assist intent_accepted translate 0.7594
```

Kolejne kroki:

1. **Tekst** — oryginalne `Request.text`, zachowane bez skracania.
2. **Tokeny** — `TfidfVectorizer` dzieli tekst na słowa (małe litery).
3. **Unigramy/bigramy** — słownik ma 365 haseł (`ngram_range=(1, 2)`), np.
   `przetłumacz`, `wiadomość` oraz bigramy `wiadomość na`, `na angielski`.
4. **Wektor TF-IDF** — dla naszego zdania 7 niezerowych cech, np.
   `wiadomość na: 0.443`, `na angielski: 0.402`, `proszę: 0.402`.
   **IDF** (rzadkość w zbiorze treningowym) podbija słowa rzadkie w `train`;
   `sublinear_tf=True` nie dotyczy rzadkości, tylko **tłumi powtórzenia**
   w jednym tekście (liczy `1 + log(tf)` zamiast samego `tf`).
5. **Wagi regresji** — `LogisticRegression(C=4.0)` liczy dla każdej klasy
   `X @ coef + intercept_` (wyuczony wyraz wolny klasy `translate`: `-0.2289`),
   a potem zamienia 5 wyników na 5 liczb sumujących się do 1.
6. **Score klas** — `translate: 0.7594`, `other: 0.0818`, reszta po ~0.05.
7. **Margin** — `0.7594 − 0.0818 = 0.6776`, czyli różnica 1. i 2. klasy.
8. **Decyzja polityki** — `Policy(min_score=0.6, min_margin=0.15)` przyjmuje
   (`assist`), bo score i margin powyżej progów. Progi to ręczna reguła,
   nie wyuczona pewność.

## 2. Co jest wyuczone, co jest regułą, co leży w joblib

- **Wyuczone (tylko na `train`):** słownik TF-IDF, wagi **IDF** (rzadkości słów),
  macierz wag regresji `coef_` (5 × 365) i wyrazy wolne `intercept_`.
- **Ręczne reguły:** progi `Policy`, odrzucanie pustych/długich wejść,
  `other` zawsze do fallbacku, `requires_history` do fallbacku.
- **Zapisane w joblib:** dict `{"schema_version": 1, "pipeline": ..., "metadata": ...}`.
  Metadane zawierają m.in. `model_version`, `train_count: 60`, `seed: 42`,
  `sklearn_version`, `score_kind: "uncalibrated_probability"` i fingerprint danych.
  Wczytuj tylko zaufane pliki — joblib używa pickle i przy odczycie wykonuje kod.

`fit` kontra `predict` kontra `predict_proba`:

- `fit` **uczy** (tylko `training.train`, tylko na `train`); nadpisuje parametry.
- `predict` **zwraca etykietę** (`pipe.predict([tekst])` → `['translate']`).
- `predict_proba` **zwraca rozkład** (tu maksimum `0.7594`); `IntentClassifier.predict`
  bierze z niego najlepszą klasę, liczy margin i dokleja `model_version`.

## 3. Słownik i wagi: czytaj przez kroki, nie zgaduj indeksu

```python
names = tfidf.get_feature_names_out()
print(len(names), list(names[:5]))
print(tfidf.vocabulary_.get("przetłumacz"), tfidf.vocabulary_.get("na angielski"))
print(list(clf.pipeline.classes_))
idx = list(clf.pipeline.classes_).index("translate")
print(idx, est.coef_.shape, [round(float(v), 3) for v in est.coef_[idx][:5]])
print([round(float(v), 4) for v in est.intercept_])
```

```text
365 ['angielski', 'artykuł', 'artykułu', 'bez', 'bez rozwijania']
191 122
[np.str_('code_help'), np.str_('detect_language'), np.str_('other'), np.str_('summarize'), np.str_('translate')]
4 (5, 365) [0.774, -0.154, -0.127, -0.096, -0.096]
[0.0858, -0.0462, 0.114, 0.0753, -0.2289]
```

Top 4 wagi klasy `translate` (policzone, nie zgadnięte — indeks klasy bierzemy
z `classes_`, nigdy z głowy):

```python
import numpy as np
top4 = np.argsort(est.coef_[idx])[-4:][::-1]
print([(names[i], round(float(est.coef_[idx][i]), 3)) for i in top4])
```

```text
[('na', 2.413), ('tłumaczenie', 1.318), ('przetłumacz', 1.087), ('proszę', 0.836)]
```

Co wektor widzi w naszym zdaniu — tokeny, bigramy i niezerowe cechy:

```python
text = "Przetłumacz proszę wiadomość na angielski"
print(tfidf.build_tokenizer()(text))
print(tfidf.build_analyzer()(text))
vec = tfidf.transform([text])
print(vec.nnz, [(names[i], round(float(vec[0, i]), 3)) for i in vec.indices])
```

```text
['Przetłumacz', 'proszę', 'wiadomość', 'na', 'angielski']
['przetłumacz', 'proszę', 'wiadomość', 'na', 'angielski', 'przetłumacz proszę', 'proszę wiadomość', 'wiadomość na', 'na angielski']
7 [('angielski', 0.402), ('na', 0.281), ('na angielski', 0.402), ('proszę', 0.402), ('przetłumacz', 0.317), ('wiadomość', 0.373), ('wiadomość na', 0.443)]
```

Waga mówi, jak cecha **pcha** daną klasę, ale nie jest pełnym wyjaśnieniem
zdania — decyzja to suma wszystkich cech plus wyraz wolny i reguły polityki.

## 4. Obcy tekst i pewny błąd

Tekst spoza słownika ma pusty wektor i jawnie odpada:

```python
p = clf.predict("qxzvjk 987654321")
print(tfidf.transform(["qxzvjk 987654321"]).nnz, p.label, round(p.score, 4))
d = gate.analyze(Request("qxzvjk 987654321"))
print(d.route, d.reason)
```

```text
0 other 0.2224
fallback no_known_features
```

Pewny błąd z raportu walidacyjnego (`reports/demo-validation.md`,
`split: validation`, 20 przykładów): `Umów rezerwację na kolację` to w danych
`other`, a model dał `translate` ze score **0.7928** i polityka to przyjęła
(`accepted: true`). Drugi przykład z tego raportu: `Zrób angielską wersję
ogłoszenia` (prawda: `translate`) dostało `summarize` z niskim score 0.3224
i odpadło (`low_confidence`). Wniosek: wysoki score nie gwarantuje trafności.

Dlaczego? Score ma `score_kind: "uncalibrated_probability"` — model nie był
kalibrowany, a progi 0.6/0.15 są demonstracyjne. Cztery miary z raportu to
różne rzeczy: **accuracy 70% (14/20)** — wszystkie predykcje;
**macro-F1 0.6976** — średnia F1 po 5 klasach, karze słabe klasy;
**coverage 10% (2/20)** — ile predykcji polityka przyjęła;
**poprawność przyjętych 50% (1/2)** — ile z przyjętych było trafnych.
Na 2 przyjętych nie da się wiarygodnie oszacować przyszłości.

## 5. Podziały, przeuczenie i przeciek

`train` (60) uczy słownik, IDF i wagi, `validation` (20) służy do porównań
i progów, `test` (20) jest odłożony do zamrożonej oceny — nie był oceniany
ani używany do wymyślania przykładów. Uwaga: loader `load_splits` przy każdym
`evaluate` odczytuje wszystkie podziały, żeby sprawdzić strukturę i przecieki
grup, więc sam plik testu istnieje w kontrolowanym odczycie — nie wolno go
jednak używać do projektowania reguł ani przykładów.

- **Przeuczenie** — model uczy się konkretnych przykładów na pamięć zamiast
  ogólnej zasady; wtedy na treningu wypada dobrze, a na nowych tekstach źle.
  Grozi też przy wielokrotnym poprawianiu pod tę samą walidację.
- **Przeciek** — prawie identyczne teksty (np. parafrazy tego samego zadania)
  lądują po obu stronach podziału; model "poznaje" odpowiedź z treningu
  i walidacja wypada lepiej, niż będzie w prawdziwym użyciu. Dlatego parafrazy
  trzyma wspólny `group_id` w jednym podziale; sprawdzenie `train`/`validation`
  wykazało 40 grup bez przecieku. Walidator nie złapie każdego podobieństwa
  znaczeniowego — grupowanie wymaga przeglądu człowieka.

Dane są syntetyczne (Codex, 100 rekordów) i walidacja pochodzi z tego samego
generatora co trening — jest stylistycznie jednorodna, więc to **nie jest
niezależna ocena jakości**, tylko sprawdzenie, że proces działa. Nic nie mówi
o prawdziwych użytkownikach ani o oszczędnościach LLM.

## 6. Klasyfikator intencji to nie detektor języka i nie LLM

| Komponent | Zadanie | Wejście | Wyjście |
|---|---|---|---|
| Klasyfikator intencji | co użytkownik chce zrobić | `Request.text` | `Prediction` (etykieta + score + margin) |
| Detektor języka | w jakim języku jest tekst | `Request.target_text` | `LanguagePrediction` (język + confidence) |
| LLM (brak w Gate) | generowanie odpowiedzi | prompt | nowy tekst |

Gate nie generuje tekstu i nie wywołuje sieci. `assist` oznacza tylko sugestię
ścieżki: Gate **niczego nie wykonał** — `completed=False`, `result=None`.
Nawet poprawne `translate` z §1 nie przetłumaczyło zdania; tłumaczenie musiałby
zrobić inny komponent. `detect_language` bez `target_text` kończy się
fallbackiem `missing_target_text` (sprawdzone: `Jaki to język?` → score 0.6991,
ale brak tekstu do analizy). Score intencji i confidence detektora to osobne
skale — nie uśredniaj ich.

## Sprawdzenie fragmentów i ograniczenia

Każdy blok powyżej wykonano w tej rundzie na obecnym środowisku (wyniki pod
blokami). Liczby raportowe (macro-F1 0.6976, coverage 0.1, przyjęte 2/20,
poprawne 1/2) pochodzą z wcześniejszego uruchomienia poprawnym wywołaniem:

```python
from pathlib import Path
from windup_gate.evaluation import evaluate
result = evaluate(Path("data/demo"), MODEL_PATH, split="validation")
```

To zapis tamtego wywołania — nie uruchamiaj go ponownie bez potrzeby.
Ograniczenia: brak własnych wag w tym worktree (użyto zaufanego artefaktu
z głównego checkoutu), detektora języka nie uruchamiano (wymaga osobnych wag
i `--extra language`), końcowy test nie był oceniany ani używany do
projektowania przykładów.
