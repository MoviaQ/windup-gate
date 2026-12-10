# 14. Rodziny modeli dla klasyfikacji tekstu przy małych danych

Data: 2026-12-08. Kontekst: 5 klas intencji, krótkie polskie polecenia, baseline TF-IDF + logreg.
Wyszukiwanie: `websearch`; Firecrawl nie był używany (brak klucza API).
Liczby oznaczam „według abstraktu”, gdy nie czytałem pełnej pracy; linki pochodzą z wyników wyszukiwania.
Gdy wynik nie pokazywał autorów, podaję zamiast nich wydawcę i rok.
To przegląd, nie benchmark: ranking metod trzeba zmierzyć na naszym podziale.
Przy n=50 różnice poniżej ~15 pp mogą być szumem (`03-intent-data-evaluation.md`, sekcja D).

## Macierz porównawcza (n = 150–500, 5 klas)

| Metoda (5 klas) | Oczekiwanie przy 150–500 | Koszt | Kolejność |
|---|---|---|---|
| TF-IDF + logreg (obecnie) | mocny punkt odniesienia; trudny do pobicia | ms | 1 |
| LinearSVC / NBSVM | podobnie do logreg, czasem +1–2 pp (wg prac) | ms | 2 |
| Multinomial NB | może wygrać przy bardzo małej próbce, potem słabszy | ms | 3 |
| kNN na TF-IDF | zwykle wyraźnie słabszy w wysokim wymiarze | ms | pominąć |
| Drzewa / las / boosting | wolniejsze i zwykle gorsze na samym rzadkim tekście | s–min | tylko z metadanymi |
| Prototypy na embeddingach | tani test, czy embeddingi niosą sygnał | ms | 4 |
| SetFit | najlepszy kandydat „głębszy” przy 8–64/klasę; przewaga maleje z N | min | 5 |
| Fine-tuning małego transformera | przy <320 przykładów często gorzej niż prompting | min–h | 6, ostrożnie |
| EDA / parafrazy | kilka pp, ale ryzyko zmiany etykiety | min | 7 |
| Self-training / active learning | sensowne dopiero z pulą nieoznaczonych danych | min | 8 |

Nieliniowy SVM (RBF) nie ma w tej literaturze czystego porównania z liniowym przy tak małej próbce; to hipoteza do zmierzenia, nie fakt.

## A. Klasyczne rodziny i Bayes

1. **Learning from Little** (Forman i Cohen, 2004) · https://dl.acm.org/doi/10.5555/1053072.1053089
   Co daje: setki binarnych zadań tekstowych z małym zbiorem treningowym; porównanie SVM, logreg, NB i MNB z selekcją cech IG/BNS pokazuje, że różne modele wygrywają w różnych rejonach „learning surface”.
   Jak użyć: traktować dobór modelu jako pomiar, nie założenie; NB bywa mocny, gdy brakuje przykładów rzadkiej klasy. Zastrzeżenie: angielskie zbiory Reuters/TREC/OHSUMED, zadania binarne, 2004.
2. **Simple Baseline Machine Learning Text Classifiers for Small Datasets** (SN Computer Science, 2021) · https://link.springer.com/article/10.1007/s42979-021-00480-4
   Co daje: 98 560 przebiegów na 7 zbiorach; według abstraktu najlepsze okazały się uni+bigramy, wagowanie „btc” i liniowy NBSVM, a 300 ręcznie oznaczonych przykładów wystarcza do wysokiej trafności.
   Jak użyć: dodać NBSVM i bigramy jako tani wariant obok logreg. Zastrzeżenie: angielskie zbiory, etykiety częściowo automatyczne, liczby z abstraktu.
3. **On Discriminative vs. Generative Classifiers** (Ng i Jordan, 2001) · https://proceedings.neurips.cc/paper_files/paper/2001/file/7b7a53e239400a13bd6be6c91c4f6c4e-Paper.pdf
   Co daje: NB ma wyższy błąd asymptotyczny niż logreg, ale osiąga go szybciej (rzędu log n), więc przy bardzo małej próbce może wygrać.
   Jak użyć: zostawić Multinomial NB jako trzecią rodzinę baseline’ów; jego wygrana to sygnał „wciąż mało danych”. Zastrzeżenie: teoria i zbiory UCI, nie polski tekst.
4. **Comparison of Supervised Classification Models on Textual Data** (Mathematics, 2020) · https://www.mdpi.com/2227-7390/8/5/851
   Co daje: na 20 Newsgroups i IMDb SVM 84,09%, logreg 83,63%, drzewa 64,84%; w tabeli z wyniku GB i las losowy wypadły poniżej SVM i logreg.
   Jak użyć: uzasadnienie, by boosting i las traktować jako opcję dopiero przy cechach strukturalnych. Zastrzeżenie: duże angielskie zbiory; liczby według abstraktu i tabeli z wyniku.
5. **Classification of text documents using sparse features** (scikit-learn 1.9 docs) · https://scikit-learn.org/stable/auto_examples/text/plot_document_classification_20newsgroups.html
   Co daje: NB ma najlepszy stosunek wyniku do czasu, las losowy jest wolny i mniej dokładny, a modele liniowe najlepsze przy ≥10 tys. cech (z opisu wyniku).
   Jak użyć: szybki, powtarzalny sanity check w naszym stacku przed włączeniem torch. Zastrzeżenie: dokumentacja, nie recenzowana praca; jeden zbiór.
6. **Comparisons and Selections of Features and Classifiers for Short Text Classification** (IOP Conf. Series, 2017) · https://doi.org/10.1088/1757-899x/261/1/012018
   Co daje: na krótkich tekstach TF-IDF/counts pobiły word2vec i doc2vec; LR i SVC były porównywalne i najlepsze, MNB gorszy, a kNN i drzewa dużo gorsze (autorzy ich nie raportują).
   Jak użyć: poparcie dla TF-IDF na krótkich poleceniach i powód, by nie zaczynać od kNN. Zastrzeżenie: chińskie teksty finansowe, jeden zbiór.

## B. Embeddingi, prototypy, SetFit, małe transformery

7. **Efficient Few-Shot Learning Without Prompts (SetFit)** (Tunstall i in., 2022) · https://arxiv.org/abs/2209.11055
   Co daje: kontrastywne dostrojenie Sentence Transformer na parach zdań + głowica logreg; według abstraktu wynik porównywalny z PEFT/PET, rząd wielkości szybszy trening, działa też wielojęzycznie.
   Jak użyć: to prawdziwy SetFit, którego WG-013 nie wykonał (tam był zamrożony encoder); te same podziały co TF-IDF, encoder multilingual. Zastrzeżenie: wymaga torch; według pracy przewaga nad zwykłym fine-tuningiem spada z 19,3 pp (N=8) do 5,6 pp (N=64).
8. **Hierarchical Attention Prototypical Networks** (Sun i in., 2019) · https://aclanthology.org/D19-1045/
   Co daje: prototyp klasy to średnia embeddingów wsparcia, a predykcja to najbliższy prototyp; HAPN dokłada attention na cechy, słowa i instancje.
   Jak użyć: sam prototypical network to tani, nietrenowany klasyfikator na embeddingach — dobra kontrola przed SetFit. Zastrzeżenie: setting epizodyczny 1–5 przykładów na klasę, nie 150–500.
9. **A Neural Few-Shot Text Classification Reality Check** (EACL 2021) · https://aclanthology.org/2021.eacl-main.79.pdf
   Co daje: rozkłada metody few-shot na wspólne bloki (class average, odległość, loss) i pokazuje, co naprawdę różni prototypical, matching, relation i induction networks.
   Jak użyć: porównywać metody po blokach, nie po nazwach; odtworzyć proste baseline’y, zanim wdroży się „nową” metodę. Zastrzeżenie: setting epizodyczny, angielskie benchmarki.
10. **Revisit Few-shot Intent Classification with PLMs** (Zhang i in., 2023) · https://aclanthology.org/2023.findings-acl.706/
    Co daje: według abstraktu bezpośredni fine-tuning PLM jest konkurencyjny wobec continual pre-training już od 2 przykładów na klasę; przeuczenie few-shot bywa mniejsze, niż się sądzi.
    Jak użyć: najpierw bezpośredni fine-tuning małego modelu wielojęzycznego, dopiero potem ciągły pretraining. Zastrzeżenie: BANKING77 i inne angielskie intencje, nie polski.
11. **Performance-Efficiency Trade-Offs in Adapting Language Models to Text Classification** (AACL 2022) · https://aclanthology.org/2022.aacl-short.31.pdf
    Co daje: według tekstu przy <320 przykładów fine-tuning wypada gorzej niż prompting; przy <160 przykładów BERT-large (335M) bywał gorszy od BERT 41M; destylacja pomaga małym modelom.
    Jak użyć: przy naszym N nie zakładać, że większy transformer wygra; jeśli transformer, to mały + dobry prompt albo SetFit. Zastrzeżenie: angielskie zadania, modele z epoki BERT.
12. **Pathologies of Pre-trained Language Models in Few-shot Fine-tuning** (Chen i in., 2022) · https://aclanthology.org/2022.insights-1.20.pdf
    Co daje: przy kilku przykładach na klasę zyski z fine-tuningu częściowo pochodzą z cech niezwiązanych z zadaniem (stop words, nakładanie leksykalne) oraz z uprzedzeń etykiet.
    Jak użyć: każdemu wynikowi transformera towarzyszyć permutacja etykiet i test na parafrazach. Zastrzeżenie: BERT/RoBERTa, angielski; to diagnostyka, nie metoda treningu.

## C. Augmentacja, dane nieoznaczone, active learning

13. **EDA: Easy Data Augmentation** (Wei i Zou, 2019) · https://aclanthology.org/D19-1670/
    Co daje: zamiana synonimów, wstawianie, zamiana pozycji i usuwanie; według abstraktu największe zyski na małych zbiorach, a EDA na 50% danych dorównuje treningowi na 100%.
    Jak użyć: tylko na `train`, operacje testować osobno; polskie synonimy wymagają własnego leksykonu lub parafraz LLM. Zastrzeżenie: swap i delete nie zawsze zachowują etykietę (przyznaje to sama praca); zyski mierzone na CNN/RNN.
14. **An Empirical Survey of Data Augmentation for Limited Data Learning in NLP** (TACL 2023) · https://direct.mit.edu/tacl/article/doi/10.1162/tacl_a_00542/115238/An-Empirical-Survey-of-Data-Augmentation-for
    Co daje: według abstraktu token-level augmentacja (zamiana, swap) najlepsza w supervised, roundtrip translation w semi-supervised; augmentacja może szkodzić trudnym zadaniom o niskim baseline.
    Jak użyć: wybierać metodę zależnie od tego, czy mamy nieoznaczone dane; nie zakładać, że augmentacja pomoże zawsze. Zastrzeżenie: angielskie zadania, mało przykładów na klasę.
15. **Semi-supervised learning** (scikit-learn 1.9 docs) · https://scikit-learn.org/stable/modules/semi_supervised.html
    Co daje: `SelfTrainingClassifier` opakowuje dowolny klasyfikator z `predict_proba` (także nasz logreg) i dodaje pseudo-etykiety według progu lub `k_best`; dokumentacja wprost ostrzega, że kalibracja ma znaczenie.
    Jak użyć: najtańszy eksperyment semi-supervised w naszym stacku, gdy pojawi się pula nieoznaczonych tekstów; porównać z treningiem tylko na oznaczonych. Zastrzeżenie: wymaga puli (dziś brak) i założeń o rozkładzie; pseudo-etykiety utrwalają błędy.
16. **Active Learning Literature Survey** (Settles, 2009) · https://burrsettles.com/pub/settles.activelearning_20090109.pdf
    Co daje: kanoniczny przegląd strategii AL; na 20 Newsgroups uncertainty sampling po 30 nowych etykietach dawał 0,81 accuracy wobec 0,73 dla losowania.
    Jak użyć: jeśli zdobędziemy realną pulę nieoznaczonych poleceń, etykietować najpierw najbardziej niepewne (nasz `margin` już to sygnalizuje), nie kolejne losowe. Zastrzeżenie: praca z 2009, logreg, jeden przykład.
17. **On the Fragility of Active Learners for Text Classification** (EMNLP 2024) · https://aclanthology.org/2024.emnlp-main.1240/
    Co daje: rygorystyczna ocena AL: często nie bije losowego próbkowania w sposób niezawodny; zyski pojawiają się po „warm-upie” i zależą od pipeline’u.
    Jak użyć: każdy eksperyment AL porównywać z losowaniem przy tym samym budżecie i raportować krzywe uczenia, nie jeden punkt. Zastrzeżenie: setting pretrained representations, nie nasz mały zbiór.

## D. Reprezentacja, selekcja cech, metryki

18. **An Extensive Empirical Study of Feature Selection Metrics for Text Classification** (Forman, 2003) · http://www.jmlr.org/papers/volume3/forman03a/forman03a.pdf
    Co daje: 12 metryk selekcji na 229 binarnych problemach; BNS i IG są mocne, a Naive Bayes jest szczególnie wrażliwy na liczbę cech i optimum osiąga przy mniejszym słowniku.
    Jak użyć: filtrować cechy (chi2/IG/BNS) przed modelem, a liczbę cech dobierać na walidacji, nigdy na `test`. Zastrzeżenie: angielski, zadania binarne, czasy sprzed embeddingów.
19. **Evaluation of Feature Selection Methods for Text Classification with Small Datasets Using MCDM** (Applied Soft Computing, 2020) · https://www.sciencedirect.com/science/article/pii/S1568494619306179
    Co daje: 10 metod selekcji na 10 małych zbiorach, ocenianych wielokryterialnie (skuteczność, stabilność, koszt) pięcioma metodami MCDM.
    Jak użyć: przy małym N wybierać selekcję także według stabilności między podziałami, nie tylko accuracy. Zastrzeżenie: według abstraktu; płatny dostęp, ranking zależy od wag kryteriów.
20. **TF-IDF Character N-grams versus Word Embedding-based Models for Fine-grained Event Classification** (AESPEN 2020) · https://aclanthology.org/2020.aespen-1.6/
    Co daje: na 610 tys. krótkich opisów zdarzeń char n-gramy + SVM pobiły GloVe, BERT i FastText; wyjątkiem było <~3% danych, gdzie GloVe wygrywał na macro-F1 (z tekstu pracy).
    Jak użyć: char 3–5 gramy jako drugi wariant TF-IDF; przy 150–500 przykładach nie przesądzać z góry, czy embeddings wygrają. Zastrzeżenie: angielski, inne zadanie; próg 3% nie jest uniwersalny.
21. **A Survey of Methods for Addressing Class Imbalance in Deep-Learning Based NLP** (EACL 2023) · https://aclanthology.org/2023.eacl-main.38.pdf
    Co daje: katalog metod (resampling, ważenie itd.) i dowody, że niezrównoważenie szkodzi klasom mniejszościowym, a accuracy i micro maskują te porażki.
    Jak użyć: raportować per klasa oraz macro; `other` jako klasa mniejszościowa nie może być oceniane przez accuracy. Zastrzeżenie: przegląd nastawiony na deep learning, nie na logreg.
22. **A Closer Look at Classification Evaluation Metrics** (TACL 2024) · https://direct.mit.edu/tacl/article/doi/10.1162/tacl_a_00675/122720/A-Closer-Look-at-Classification-Evaluation-Metrics
    Co daje: formalne właściwości accuracy, macro P/R/F1, MCC i kappa; wybór metryki może zmienić zwycięzcę, a uzasadnienia wyboru w praktyce są zwykle słabe.
    Jak użyć: zapisać metrykę i uzasadnienie przed eksperymentem (H1), raportować macro-F1 i MCC obok accuracy. Zastrzeżenie: teoria plus przegląd praktyki, bez jednej „właściwej” metryki.

## Kolejność eksperymentów

1. Zamrozić protokół: grupowy podział, ta sama liczba seedów dla wszystkich metod, macro-F1 + accuracy + przedział bootstrap, `test` nietknięty.
2. Odtworzyć baseline TF-IDF + logreg i zapisać wynik per klasa; bez tego każda „poprawa” jest nieporównywalna.
3. Rodziny liniowe: LinearSVC, Multinomial NB, NBSVM (uni+bigramy) na tej samej walidacji, z powtórzeniami.
4. Reprezentacje: char 3–5 gramy oraz selekcja cech (chi2/IG/BNS) przy 2–3 progach liczby cech.
5. Zamrożone embeddingi: centroidy/prototypy i kNN kosinusowe. To test, czy sygnał jest w embeddingach, zanim włączymy torch.
6. SetFit na multilingual encoderze, te same podziały. Jeśli zysk jest mniejszy niż przedział niepewności, stop.
7. Mały transformer (prompt/fine-tuning) tylko z sanity checkami: permutacja etykiet i parafrazy.
8. Augmentacja (EDA/parafrazy) na `train`, pojedyncze operacje, porównanie z brakiem augmentacji.
9. Semi-supervised i active learning dopiero, gdy będzie realna pula nieoznaczonych poleceń; zawsze z losowym baseline’em.

## Czego to nie rozstrzyga

Żadna z prac nie dotyczy polskich krótkich poleceń ani naszych pięciu intencji, więc przenoszenie liczb jest ryzykowne.
Zbiór wyników jest obciążony publikacją: metody, które nie wygrały, są rzadziej opisane.
Decyzję powinien rozstrzygnąć pomiar na `curated-v2`, nie ten przegląd.
