# Jak działa nasz klasyfikator intencji

Notatnik do nauki na działającym kodzie projektu. Wszystkie przykłady sprawdzono
2026-12-08 na modelu `tfidf-logreg-v1-c1891f61595d` (scikit-learn 1.9.1,
Python 3.13.5). Liczby są z jednego przebiegu; po ponownym treningu mogą się zmienić.

Pliki, które warto mieć otwarte:

- `src/windup_gate/training.py` — trening i zapis modelu,
- `src/windup_gate/specialists/intent.py` — wczytanie modelu i predykcja,
- `src/windup_gate/policy.py` — przyjęcie lub odrzucenie predykcji,
- `src/windup_gate/evaluation.py` — metryki i błędy,
- `docs/taxonomy.md` — definicje pięciu etykiet,
- `reports/demo-validation.md` — przykładowy raport walidacyjny.

## 1. Od polecenia do decyzji

Wejście to tekst polecenia, np. `Przetłumacz wiadomość na angielski`. Model zamienia
tekst na wektor liczb, a potem regresja logistyczna liczy pięć wyników — po jednym na
etykietę. Najwyższy wynik staje się predykcją. Na końcu `Policy` sprawdza, czy wynik
jest wystarczająco wysoki i wyraźny, żeby przyjąć decyzję.

To klasyfikacja intencji, nie wykonanie zadania. Poprawne `translate` nadal daje
`route="assist"` i `completed=False`, bo Gate nie ma tłumacza (poza detektorem języka).

## 2. Tokeny i n-gramy

`TfidfVectorizer` w `training.py` ma `ngram_range=(1, 2)`, `lowercase=True` i domyślny
wzorzec tokenów `(?u)\b\w\w+\b`. Oznacza to:

- tekst jest zamieniany na małe litery,
- token to ciąg co najmniej dwóch znaków słownych (jednoliterowe znaki są pomijane),
- liczą się pojedyncze słowa (unigramy) i pary sąsiednich słów (bigramy).

Dla polecenia `Przetłumacz wiadomość na angielski` wektor ma 7 niezerowych cech:

```text
'przetłumacz wiadomość': 0.4353
'wiadomość na':          0.4353
'angielski':             0.3953
'na angielski':          0.3953
'wiadomość':             0.3670
'przetłumacz':           0.3118
'na':                    0.2767
```

Bigramy pomagają odróżnić sformułowania, ale zwiększają liczbę cech. Ten model ma
365 cech w słowniku. Nie jest to ręcznie wpisana lista pojęć: słownik powstaje
wyłącznie z `train` podczas `fit`.

## 3. TF-IDF

TF-IDF łączy dwie rzeczy:

- **TF** — jak często słowo występuje w danym tekście (z `sublinear_tf` liczony
  łagodniej niż zwykła liczba wystąpień),
- **IDF** — jak rzadkie słowo jest w całym zbiorze treningowym; rzadsze słowa dostają
  większą wagę.

Wartości są później normalizowane, dlatego suma kwadratów wektora wynosi około 1.
Liczby powyżej nie są liczbą wystąpień słów. To wagi cech, których używa klasyfikator.

## 4. Regresja logistyczna, score i margin

Klasyfikator ma pięć klas i dla każdej własny wektor współczynników oraz intercept.
Dla naszego przykładu otrzymujemy:

| Etykieta | decision (score przed softmax) | predict_proba |
|---|---:|---:|
| `translate` | 1,8867 | 0,7220 |
| `other` | −0,1617 | 0,0931 |
| `detect_language` | −0,5204 | 0,0650 |
| `code_help` | −0,5798 | 0,0613 |
| `summarize` | −0,6249 | 0,0586 |

`predict_proba` zamienia decyzje na wartości dodatnie sumujące się do 1 (softmax).
`predict` wybiera etykietę z najwyższą wartością. `margin` to różnica między najlepszą
i drugą klasą: `0,7220 − 0,0931 = 0,6289`.

Ta wartość **nie jest skalibrowanym prawdopodobieństwem**. Model nie był kalibrowany,
a `score_kind` mówi `uncalibrated_probability`. Wysokie `score` nie gwarantuje trafności.

## 5. Co jest ręczne, co wyuczone, co jest w joblib

| Element | Skąd pochodzi |
|---|---|
| Etykiety i ich definicje | ręcznie, `types.py` i `docs/taxonomy.md` |
| Słownik unigramów/bigramów | wyuczony z `train` przez `fit` |
| IDF, współczynniki, intercept | wyuczone z `train` |
| Progi `min_score`, `min_margin` | ręcznie, `policy.py`; demonstracyjne |
| Wersja modelu, fingerprint, seed | zapisane w metadanych artefaktu |
| Słownik, wagi i metadane razem | plik joblib, np. `models/intent.joblib` |

Joblib przechowuje cały obiekt pipeline oraz metadane. Ładowanie joblib używa pickle,
więc wolno wczytywać wyłącznie zaufane artefakty. Nie pobieraj cudzych plików pickle.

`fit` uczy parametry, `predict` zwraca etykietę, a `predict_proba` zwraca wektor
wartości dla wszystkich klas. `predict` i `predict_proba` nie zmieniają modelu.

## 6. Jak czytać wagi

Kod uruchamiany z katalogu projektu:

```python
from pathlib import Path

from windup_gate.specialists.intent import IntentClassifier

model = IntentClassifier.load(Path("models/intent.joblib"))
pipeline = model.pipeline
vectorizer = pipeline.named_steps["tfidf"]
classifier = pipeline.named_steps["classifier"]

translate_index = list(classifier.classes_).index("translate")
for feature in ("przetłumacz", "angielski", "na"):
    index = vectorizer.vocabulary_[feature]
    print(feature, round(float(classifier.coef_[translate_index][index]), 3))
```

Rzeczywisty wynik:

```text
przetłumacz 1.087
angielski 0.774
na 2.413
```

Dodatnia waga zwiększa wynik `translate`, ujemna go zmniejsza. Nie zakładaj, że indeks
klasy to 0, 1, 2 — używaj `classifier.classes_`, bo kolejność może się zmienić.

Uwaga: pojedyncza waga nie wyjaśnia całego zdania. Cechy są skorelowane (np. `na`,
`na angielski`, `angielski`), a przy 60 przykładach treningowych model może nauczyć się
przypadkowych wzorców. Duża waga `na` dla `translate` jest przykładem kruchej cechy,
a nie dowodem, że słowo „na” znaczy „tłumacz”.

## 7. Pewny błąd i brak kalibracji

W raporcie walidacyjnym polecenie `Umów rezerwację na kolację` dostało `translate`
z wynikiem około 0,793 i zostało przyjęte przez progi, choć etykieta jest błędna.
To pokazuje, że `score` nie jest prawdopodobieństwem poprawności.

Drugi przykład to tekst spoza słownika: `qxzvjk 987654321`. Model zwraca `other`
z wynikiem 0,2224 i marginesem 0,0062, ale `has_features=False`, bo wektor ma zero
niezerowych cech. `Policy` odrzuca taki wynik jako `no_known_features` jeszcze przed
sprawdzeniem progu. Sama liczba z modelu nie chroni przed nieznanym tekstem — chroni
ją jawna kontrola cech.

Sprawdzenie decyzji:

```python
from windup_gate.policy import Policy

print(Policy().rejection_reason(model.predict("Przetłumacz wiadomość na angielski")))
print(Policy().rejection_reason(model.predict("qxzvjk 987654321")))
```

Wynik: `None` dla pierwszego tekstu i `no_known_features` dla drugiego.

## 8. Metryki w raporcie

Na 20 przykładach walidacyjnych obecny model ma:

- **accuracy** 0,70 (14/20) — udział wszystkich poprawnych etykiet,
- **macro-F1** 0,6976 — średnia F1 liczona po klasach z równą wagą, więc słabsze klasy
  nie znikają pod większymi,
- **coverage** 0,10 (2/20) — udział predykcji przyjętych przez `Policy`,
- **poprawność przyjętych** 0,50 (1/2) — tylko wśród przyjętych predykcji.

`coverage` nie jest udziałem wykonanych zadań. Reguły z `baselines` mają osobne
`non_other_coverage`, którego nie wolno porównywać z `coverage` polityki tak, jakby
to była ta sama miara.

## 9. Train, validation, test, przeuczenie i przeciek

- `train` służy do `fit`: z niego powstają słownik, IDF i wagi.
- `validation` służy do porównywania wariantów i obserwacji błędów. Nie uczymy na nim.
- `test` jest zamrożony do końcowej oceny. Nie otwieraj go, żeby wymyślać przykłady
  ani reguły.

Dane demo mają 60/20/20 rekordów i 30/10/10 grup. Para parafraz ma wspólny `group_id`
i musi zostać w jednym podziale. Gdyby jedna wersja zdania była w `train`, a jej
parafraza w `validation`, wynik byłby zawyżony. `data.py` odrzuca m.in. powtórzone ID,
powtórzony znormalizowany tekst i grupę przeciekającą między podziałami.

Przy 60 przykładach i 365 cechach model łatwo zapamiętuje szczegóły treningu
(przeuczenie). Wysoka trafność na `train` nie dowodzi dobrej generalizacji.

## 10. Intencja, język i LLM to różne zadania

- **Klasyfikator intencji** czyta `Request.text` i zwraca jedną z pięciu etykiet.
  Nie generuje tekstu.
- **Detektor języka** czyta `Request.target_text` i zwraca język, pewność i margines.
  Ma osobny identyfikator modelu i inny rodzaj score. Ładuje się leniwie.
- **LLM** generowałby odpowiedź lub wykonywał zadanie. Obecny Gate go nie wywołuje;
  `assist` i `fallback` to tylko decyzje routingu.

Rozpoznanie intencji nie jest wykonaniem zadania. Poprawne `detect_language` może
zakończyć się `local` i `completed=True` tylko dlatego, że istnieje osobny specjalista
językowy. Dla `translate`, `summarize` i `code_help` takiego wykonawcy nie ma.

## 11. Co dalej poczytać i poćwiczyć

1. Zmień tekst na `Streść ten artykuł` i sprawdź, które cechy mają niezerowe wartości.
2. Porównaj `predict` z `predict_proba` dla `qxzvjk 987654321`.
3. Znajdź w `reports/demo-validation.md` błąd zaakceptowany przez politykę.
4. Uruchom `evaluate` na `validation` i porównaj `accuracy`, `macro_f1`, `coverage`
   oraz `accepted_accuracy`. Nie uruchamiaj `--split test`.
5. Przeczytaj `docs/dataset-card.md`, żeby zobaczyć, skąd pochodzą dane i czego nie
   wolno z nich wnioskować.

## 12. Weryfikacja

Fragmenty sprawdzono na istniejącym `models/intent.joblib`; nie trenowano nowego modelu.
Stan aplikacji: 100 testów przechodzi, 1 pominięty (opcjonalne wagi detektora języka),
pokrycie 99,34%; Ruff i Pyright bez błędów. To sprawdzenie kodu, nie pomiar jakości AI.
Wyniki powyżej pochodzą z 20 syntetycznych przykładów walidacyjnych i nie dowodzą
skuteczności na rzeczywistych wiadomościach.
