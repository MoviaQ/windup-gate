# 10. Inżynieria i wdrożenie małych modeli lokalnie

Data: 2026-12-08. Pogłębienie wątków z `04-routing-small-models.md` i `00-synthesis.md`. Linki tylko z wyników wyszukiwania (websearch); Firecrawl był niedostępny bez klucza API. Liczby spoza repo oznaczam „według źródła”.

**Punkt wyjścia (WG-011, `reports/performance.md`):** predykcja p50 0,36 ms, p95 0,84 ms; ładowanie modelu 1,28 ms; start procesu 83,0 ms; pierwsze wywołanie detektora języka 2158 ms; RSS 109,6 MB; model 26 021 B. Dziś dominuje start i zimny detektor, nie predykcja.

## Bezpieczeństwo i format artefaktu
### 1. Serialization and memory-mapped loading
joblib (dokumentacja). Link: https://joblib.readthedocs.io/en/stable/user_guide/persistence.html
Co daje: `dump`/`load`, mmap dużych tablic i ostrzeżenie, że joblib to pickle: wczytanie z niezaufanego źródła to uruchomienie cudzego kodu.
Jak użyć: traktuj `models/*.joblib` jako zaufany lokalny artefakt i nigdy nie wczytuj modelu z URL-a. Zastrzeżenie: twórcy nie obiecują sandboxa.
### 2. Model persistence
scikit-learn 1.9.1 (dokumentacja). Link: https://scikit-learn.org/stable/model_persistence.html
Co daje: porównanie pickle, joblib, cloudpickle, skops.io i ONNX; tylko ONNX i skops nie wykonują kodu przy wczytaniu.
Jak użyć: gdy artefakt przekroczy granicę zaufania, wybierz skops.io albo ONNX. Zastrzeżenie: modele z innej wersji scikit-learn mogą się wczytać, ale wynik jest nieobsługiwany.
### 3. On the (In)Security of Loading Machine Learning Models
G. Digregorio i in., Politecnico di Milano, arXiv 2509.06703 (2025/2026). Link: https://arxiv.org/html/2509.06703v3
Co daje: pokazuje deserializację modeli jako wektor wykonania kodu i opisuje m.in. CVE-2025-54886 w skops.io.
Jak użyć: ufaj formatowi tylko po weryfikacji źródła i hasha, nie po rozszerzeniu pliku. Zastrzeżenie: to badanie ataków, nie dowód, że ONNX jest wolny od błędów.

## Runtime, kwantyzacja i rozmiar modelu
### 4. Accelerate and simplify Scikit-learn model inference with ONNX Runtime
Microsoft Open Source Blog, 2020. Link: https://opensource.microsoft.com/blog/2020/12/17/accelerate-simplify-scikit-learn-model-inference-onnx-runtime/
Co daje: konwersja sklearn→ONNX i benchmark, w którym ONNX Runtime jest zwykle szybszy, zwłaszcza dla pojedynczych obserwacji.
Jak użyć: dopiero gdy profil pokaże dominację predykcji; porównaj predykcje ONNX z oryginałem na walidacji. Zastrzeżenie: blog z 2020 r. na konkretnym CPU; zysk zależy od modelu i batcha.
### 5. Benchmark ONNX conversion
sklearn-onnx (dokumentacja). Link: http://onnx.ai/sklearn-onnx/auto_tutorial/plot_bbegin_measure_time.html
Co daje: gotowy wzorzec `measure_time` dla sklearn kontra ONNX Runtime przy różnych batchach.
Jak użyć: powtórz ten schemat (powtórzenia, mediana, osobno batch 1 i większy) zamiast jednego przebiegu. Zastrzeżenie: liczby ilustracyjne; według źródła przewaga ONNX jest największa dla małych batchy.
### 6. Characterizing and Understanding the Behavior of Quantized Models for Reliable Deployment
arXiv 2204.04220 (2022). Link: https://arxiv.org/pdf/2204.04220
Co daje: według źródła w niemal 30% przypadków model po kwantyzacji miał wyższą dokładność niż oryginał, ale zdarzają się poważne spadki.
Jak użyć: oceniaj kwantyzację per model i per zbiór walidacyjny, nie „bo int8 zwykle wystarcza”. Zastrzeżenie: analiza ogólna, nic nie gwarantuje dla TF-IDF + logreg.
### 7. Implementation of Lightweight ML Models for Real-time Text Classification on Resource-Constrained Devices
Al-Helali, Palanichamy i in., Journal of Informatics and Web Engineering, 2025. Link: https://doi.org/10.33093/jiwe.2025.4.3.7
Co daje: TF-IDF + logreg/NB/drzewo na 10 tys. recenzji, selekcja cech chi² i symulowana kwantyzacja int8; według źródła rozmiar logreg spadł do ok. 0,04 MB przy zbliżonej accuracy.
Jak użyć: to kształt eksperymentu jak w Gate: najpierw selekcja cech, potem sprawdzenie accuracy na walidacji. Zastrzeżenie: symulacja nie uwzględnia kalibrowanych zakresów ani kerneli sprzętowych, więc czasy nie są realne.

## Cechy, start procesu i warm start
### 8. HashingVectorizer
scikit-learn 1.9.1 (dokumentacja). Link: https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.HashingVectorizer.html
Co daje: bezstanowy wektoryzator: brak słownika, mała pamięć, szybki pickle i streaming, kosztem braku `inverse_transform`, IDF i ryzyka kolizji.
Jak użyć: rozważ dopiero, gdy rosnący słownik stanie się problemem pamięci; dziś model ma 26 KB. Zastrzeżenie: bez słownika trudniej wyjaśnić predykcję, co utrudnia audyt.
### 9. Combining Hashing and Abstraction in Sparse High Dimensional Feature Spaces
AAAI 2012. Link: https://doi.org/10.1609/aaai.v26i1.8117
Co daje: według źródła redukcja z ok. 2^26 do 2^16 wymiarów przez hashing nie psuje istotnie jakości, ale zejście do 2^10 już zniekształca dane.
Jak użyć: jeśli użyjesz hashingu, dobierz `n_features` na walidacji, nie „im mniej, tym lepiej”. Zastrzeżenie: to SVM-y na innych zbiorach; przeniesienie na Gate jest hipotezą.
### 10. The Import Tax: A Longitudinal Measurement of Startup Cost in the Python Ecosystem
arXiv 2609.02753 (2026). Link: https://arxiv.org/html/2609.02753v3
Co daje: według źródła mediana kosztu importu pakietu to 12,3 ms, 99. percentyl 400 ms; precompiled bytecode zdejmuje 92% kary zimnego startu dla mediany pakietu na macOS, a lazy mode w Pythonie 3.15 tnie koszt importów zależnych do ok. 0,41×.
Jak użyć: mierz `python -X importtime` i usuń ciężkie importy ze ścieżki startu CLI; torch jest opcjonalny i już leniwy. Zastrzeżenie: to mediana 500 popularnych pakietów, nie naszego.
### 11. Python Lazy Imports: Speed Up Startup With the lazy Keyword
Real Python, 2026. Link: https://realpython.com/python315-lazy-imports/
Co daje: opisuje PEP 810 (`lazy import`) i według źródła pokazuje start `--help` z 68 ms do 32 ms przy 222→76 importowanych modułach.
Jak użyć: nie przenoś projektu na 3.15 od razu; w `cli.py` trzymaj ciężkie importy wewnątrz funkcji, jak adapter języka. Zastrzeżenie: lazy import przesuwa koszt i błąd na pierwsze użycie.
### 12. Model Lifecycle: Loading, Warmup, Unloading
Serving Systems (materiały, 2026). Link: https://infra.pidoku.co.in/inference-engineering/serving-systems/08-model-lifecycle/
Co daje: rozdziela „proces słucha na porcie” od „model gotowy”; readiness dopiero po warmupie ścieżek zależnych od ruchu.
Jak użyć: w przyszłym serwerze Gate ładuj model w lifespan, zrób jedną predykcję rozgrzewającą i wystawiaj `/ready` osobno od `/health`. Zastrzeżenie: kontekst LLM na GPU; dla małego klasyfikatora warmup to jedno wywołanie.

## Serwowanie, observability i cache
### 13. Serve a Model with FastAPI: Load Once, Don't Block, Measure
AnybodyCanAI, 2026. Link: https://www.anybodycan-ai.com/tutorials/deploy-a-model-with-fastapi
Co daje: porównuje pięć wzorców tego samego modelu przy 1–64 użytkownikach; według źródła ładowanie modelu per żądanie dało p50 131 ms zamiast 17 ms, a `async def` z predykcją CPU blokował health check.
Jak użyć: model raz w lifespan, endpoint zwykły `def` albo `run_in_executor`; batching i workerzy dopiero po pomiarze. Zastrzeżenie: jeden model embeddingów i 3 rdzenie; ranking konfiguracji zmieniał się z obciążeniem.
### 14. ADR 014: Single worker pod ML inference
Duque Ortega Mutis, 2026. Link: https://duqueom.github.io/ML-MLOps-Portfolio/decisions/014-single-worker-pod-ml-inference/
Co daje: przypadek, w którym `uvicorn --workers N` pod wspólnym limitem CPU powodował thrashing; według źródła 1 worker + HPA obniżył p50 z 1700 do 200 ms.
Jak użyć: nie ustawiaj `--workers` „na wszelki wypadek”; policz rdzenie i zmierz 1 vs 2 vs N. Zastrzeżenie: jeden system na Kubernetesie z własnym limitem CPU.
### 15. OpenTelemetry – FastAPI
FastAPI (dokumentacja). Link: https://fastapi.tiangolo.com/advanced/opentelemetry/
Co daje: natywne OTEL w FastAPI: span serwera na żądanie, metryki `http.server.request.duration` i `http.server.active_requests`, logi błędów walidacji i wyjątków.
Jak użyć: włącz przy pierwszym serwerze, wyklucz `/health` i dodaj span wokół wektoryzacji, predykcji oraz polityki. Zastrzeżenie: dotyczy FastAPI 0.142+ według źródła; starsze wersje wymagają `FastAPIInstrumentor`.
### 16. Caching and Indexing for Low-Latency, High-Availability Inference Systems
S. Yarlagadda (Amazon), Zenodo, bez daty w wyniku. Link: https://zenodo.org/records/24511443/files/Caching_and_Indexing_for_Inference_Systems_Sowmya_Yarlagadda.pdf
Co daje: porządkuje cache wyników inferencji: kompletny klucz (model, wersja cech, konfiguracja), unieważnianie przy redeployu i ryzyko „semantic hit” jako cichej regresji.
Jak użyć: klucz cache w Gate musi zawierać znormalizowany tekst i hash modelu; zacznij od exact-match. Zastrzeżenie: przegląd architektoniczny, nie pomiar; semantyczny cache dla deterministycznego TF-IDF nie jest potrzebny.

## Pomiar, pakowanie i offline
### 17. Profiling and Optimization
36-750 Statistical Computing (CMU). Link: https://36-750.github.io/tools/profiling/
Co daje: rozdziela profilowanie deterministyczne i statystyczne, pokazuje `timeit`/`cProfile` i przypomina, że czas wykonania jest zmienną losową z szumem.
Jak użyć: zapisz profil przed optymalizacją i raportuj medianę oraz p95 z wielu przebiegów, nie jeden najlepszy czas. Zastrzeżenie: materiał kursowy; narzędzia trzeba dobrać do macOS.
### 18. Measuring memory usage in Python: it's tricky!
Itamar Turner-Trauring, 2021. Link: https://pythonspeed.com/articles/measuring-memory-python/
Co daje: wyjaśnia różnicę między RSS (pamięć fizyczna procesu) a pamięcią zaalokowaną; RSS zależy od swapu i innych procesów.
Jak użyć: raportuj osobno RSS i alokacje (`tracemalloc`/memray); `ru_maxrss` to szczyt, nie bieżąca wartość. Zastrzeżenie: RSS bywa mylący przy swapie, a alokacje nie widzą pamięci natywnej.
### 19. Working on projects (uv)
Astral (dokumentacja uv). Link: https://docs.astral.sh/uv/guides/projects/
Co daje: `uv.lock` to uniwersalny lockfile z dokładnymi wersjami; `uv sync --locked` odmawia instalacji przy nieaktualnym locku, a `uv run` synchronizuje środowisko automatycznie.
Jak użyć: trzymaj `uv.lock` w repo i instaluj przez `uv sync --locked`; offline użyj wheelhouse z `--offline --no-index`. Zastrzeżenie: `uv.lock` nie jest czytany przez inne narzędzia; eksportuj do `pylock.toml`/`requirements.txt`.
### 20. Offline and Air-Gapped Deployment
Axolotl (dokumentacja). Link: https://docs.axolotl.ai/docs/airgapped.html
Co daje: konkretny przepływ: host ze stagingiem buduje wheelhouse, model, dane i `uv`; cel dostaje bundle z `SHA256SUMS` i instaluje wyłącznie lokalnie (`uv pip sync --offline --no-index --no-build --find-links`).
Jak użyć: wzór dla Gate: `uv export --locked`, pobranie wheels, modelu i zależności języka, SHA-256, a na maszynie bez sieci weryfikacja sum przed instalacją. Zastrzeżenie: to instrukcja treningu większego projektu; bundle Gate będzie mały, ale zasada „żadnego cichego sięgnięcia do sieci” zostaje.

## Co realnie optymalizować w Gate (kolejność od pomiaru)
1. **Najpierw end-to-end.** Mierz całe żądanie (CLI albo HTTP), nie tylko `predict`: predykcja to 0,36 ms, a start procesu 83 ms, więc bez tego optymalizujesz niewłaściwą rzecz.
2. **Serwer:** model raz w lifespan, `/ready` po warmupie, zwykły `def` dla pracy CPU. To usuwa największy widoczny narzut.
3. **Workerzy:** zacznij od 1 procesu; zwiększaj tylko przy nasyceniu rdzenia. Każdy worker powtarza import (83 ms) i kopię modelu.
4. **Cache:** tylko exact-match, klucz = znormalizowany tekst + hash modelu + wersja polityki. Włącz, gdy rozkład żądań pokaże powtórzenia.
5. **Batching:** dopiero gdy pojawi się kolejka. Przy pojedynczych żądaniach batch 1 jest optymalny, a według źródła batching dodaje opóźnienie zbierania.
6. **Zimny detektor języka (2158 ms):** przy częstym `detect_language` ładuj na starcie, przy rzadkim zostaw leniwy. To decyzja zależna od ruchu.
7. **ONNX/kwantyzacja:** dopiero gdy profil pokaże dominację predykcji. Według źródła sam narzut lokalnego HTTP (ok. 0,54 ms) bywa większy niż predykcja Gate (0,36 ms).
8. **Feature hashing:** dopiero gdy słownik urośnie na tyle, że pamięć stanie się problemem; dziś model ma 26 KB.

**Czego nie robić przed pomiarem:** przepisywania w Rust/C++, kwantyzacji 26-kilobajtowego modelu, konwersji do ONNX „bo szybciej”, semantycznego cache'u, wieloprocesowego serwera, async endpointu dla CPU, gRPC i brokera kolejek. Każda z tych zmian ma koszt utrzymania, a obecne dane nie pokazują, żeby którakolwiek rozwiązywała zmierzony bottleneck.

**Co zmierzyć już teraz:** start CLI (`python -X importtime -m windup_gate`), zimny vs ciepły detektor języka, RSS dla każdego wariantu w osobnym procesie, p50/p95 pełnego `analyze` i udział `fallback` na realistycznym zbiorze.

## Podsumowanie
- Dziś Gate jest zdominowany przez start procesu (83 ms) i zimny detektor języka (2158 ms), nie przez predykcję (0,36 ms).
- Najpierw bezpieczeństwo artefaktu: joblib to pickle, więc tylko własne pliki, weryfikacja źródła i hasha.
- Serwer: model raz w lifespan, readiness po warmupie, workerzy i batching dopiero po pomiarze.
- Kwantyzacja, ONNX i hashing są sensowne dopiero, gdy pomiar wskaże problem z rozmiarem, pamięcią lub predykcją.
- Offline: wheelhouse + `uv.lock` + SHA-256 i instalacja z `--no-index`, bez cichego sięgania do sieci.

Plik: `docs/research/deep/10-engineering-deployment.md`
