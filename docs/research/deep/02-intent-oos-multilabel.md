# 02. Intencje: OOS, nieznane intencje i wiele etykiet — pogłębienie

Data: 2026-12-08. Uzupełnia plik [03](../03-intent-data-evaluation.md), nie powtarza jego pozycji.
Liczby oznaczone „według abstraktu” pochodzą z abstraktu lub fragmentu zwróconego przez wyszukiwarkę, nie z pełnej lektury pracy.

## 1. Benchmarki i ich pułapki
**HWU64 / NLU-Evaluation-Data** (Liu, Eshghi, Swietojanski, Rieser, 2019) · https://arxiv.org/html/1903.05566v3
Co: 25 716 wypowiedzi, 64 intencje, 21 domen (według abstraktu); standard few-shot i OOD obok CLINC150 i BANKING77.
Dlaczego: najbliższy „ogólny asystent” z tych trzech, wielu różnych użytkowników. Zastrzeżenie: ankieta zbiorów intencji szacuje ok. 14% kandydatów na błędy etykiet w treningu (m.in. pary `cooking_query`/`cooking_recipe`), więc idealna dokładność na nim nie istnieje.

**BANKING77** (Casanueva et al., 2020) · https://aclanthology.org/2020.nlp4convai-1.5.pdf
Co: 13 083 zapytań klientów banku, 77 bardzo drobnoziarnistych intencji w jednej domenie (według abstraktu).
Dlaczego: trudny test rozróżniania bliskich intencji (`failed top-up` vs `reverted top-up`) bez pomocy OOS. Zastrzeżenie: tylko angielski, jedna domena, brak przykładów OOS; wynik nie mówi nic o polskich poleceniach.

## 2. OOS: score'y i metody
**Energy-based margin for OOD intent detection** (2022) · https://aclanthology.org/2022.seretod-1.5
Co: energy lepiej rozdziela rozkłady IND i OOD niż sam softmax, a margin z małym zestawem oznaczonych OOD dodatkowo poprawia detekcję.
Dlaczego: energy to tani score do AUROC/AUPRC bez nowego modelu; dobry pierwszy baseline przy rozdzielaniu `other`. Zastrzeżenie: wymaga logitów i oznaczonego OOD do wariantu nadzorowanego; liczby z tabeli, nie czytałem całej pracy.

**Deep generative distance classifier with Mahalanobis space** (Xu et al., 2020) · https://aclanthology.org/2020.coling-main.125.pdf
Co: dopasowuje gaussowską analizę dyskryminacyjną w przestrzeni cech i używa odległości Mahalanobisa jako score OOD bez oznaczonych OOD.
Dlaczego: klasyczny mocny score do porównania z maksymalnym softmaxem i entropią; prosty do dodania do raportu OOD. Zastrzeżenie: kowariancja per klasa jest źle oszacowana przy pięciu klasach i małej próbie; bez regularyzacji wynik będzie niestabilny.

**KNN-Contrastive Learning (KNN-CL)** (Zhou, Liu, Qiu, ACL 2022) · https://aclanthology.org/2022.acl-long.352
Co: zamiast ściągać całą klasę, ściąga tylko k najbliższych sąsiadów, a OOD wykrywa gęstością bez założenia o rozkładzie gaussowskim.
Dlaczego: łączy naukę reprezentacji i score OOD; punkt odniesienia, jeśli wracamy do embeddingów przez SetFit. Zastrzeżenie: wymaga treningu encodera (BERT), nie działa na czystym TF-IDF; koszt większy niż progi na softmaxie.

**TEXTOIR** (Zhang et al., ACL 2021 demo) · https://aclanthology.org/2021.acl-demo.20.pdf
Co: platforma łącząca open intent detection (m.in. ADB) i discovery (DeepAligned) z protokołem KIR/LR oraz metrykami ACC dla znanych i NMI dla odkrytych.
Dlaczego: gotowy zestaw metod i protokół, który można odtworzyć zamiast wymyślać własny podział na `known`/`open`. Zastrzeżenie: to demo-platforma, a nie jedna praca z pełną analizą statystyczną; wyniki zależą od proporcji znanych intencji (KIR).

**Evaluating practical utility of confidence-score methods** (Khosla, Gangadharaiah, Insights 2022) · https://aclanthology.org/2022.insights-1.3.pdf
Co: na siedmiu benchmarkach pokazuje, że próg dobrany na walidacji słabo przenosi się na test, a wydzielenie hold-outu do wyboru progu daje czasem względne zyski do 100% (według abstraktu).
Dlaczego: bezpośredni dowód, że obecne `min_score`/`margin` na 50 przykładach nie są oceną, tylko dopasowaniem do walidacji. Zastrzeżenie: wyniki dotyczą metryk zależnych od progu; przy innym podziale zysk może być mniejszy.

**Hard-negative OOS with ChatGPT** (Li, Larson, Leach, LREC-COLING 2024) · https://aclanthology.org/2024.lrec-main.674
Co: generuje trudne OOS-y podobne do znanych intencji i pokazuje, że klasyfikatory mylą je częściej niż zwykłe OOS; dodanie ich do treningu poprawia odporność.
Dlaczego: nasze `other` powinno zawierać trudne przypadki („przetłumacz i napisz odpowiedź”), inaczej OOD jest zaniżone. Zastrzeżenie: trudne negatywy z LLM mają własny bias i wymagają przeglądu człowieka.

## 3. Open intent discovery
**An Open Intent Discovery Evaluation Framework** (Anderson et al., SIGDIAL 2024) · https://aclanthology.org/2024.sigdial-1.64
Co: formalizuje discovery jako klastrowanie semantyczne + generowanie czytelnych etykiet i porównuje kombinacje metod oraz metryk.
Dlaczego: protokół na moment, gdy pojawią się nieznane intencje; zamiast ręcznie doklejać klasę, najpierw sprawdzamy, czy grupy się rozdzielają. Zastrzeżenie: framework obejmuje discovery, nie detection; metryki klastrowania (NMI/ARI) nie mówią, czy etykieta jest użyteczna.

**Imbalanced New Intent Discovery (i-NID)** (ACL 2024) · https://aclanthology.org/2024.acl-long.217.pdf
Co: wprowadza długi ogon do novelty discovery i benchmark ImbaNID-Bench (CLINC150-LT, BANKING77-LT, StackOverflow20-LT).
Dlaczego: prawdziwe intencje nigdy nie są zbalansowane; wyniki discovery z zbalansowanych zbiorów są zbyt optymistyczne. Zastrzeżenie: benchmark i baseline autorów; liczby według abstraktu.

## 4. Few-shot
**Few-shot IC/SF benchmark** (Krone, Zhang, Diab, NLP4ConvAI 2020) · https://aclanthology.org/2020.nlp4convai-1.12
Co: definiuje few-shot splity dla ATIS, TOP, SNIPS i porównuje MAML, ProtoNet i fine-tuning; ProtoNet mocno wygrywa na klasyfikacji intencji.
Dlaczego: uczciwy protokół, jeśli porównujemy SetFit/ProtoNet na małych danych, zamiast jednego losowego splitu. Zastrzeżenie: angielskie zadania asystenckie; epizody few-shot mają dużą wariancję, trzeba powtórzeń.

**Contrastive Pre-Training and Fine-Tuning (CPFT)** (Zhang et al., EMNLP 2021) · https://aclanthology.org/2021.emnlp-main.144.pdf
Co: samonadzorowane pretrenowanie na sześciu zbiorach intencji + nadzorowany contrastive fine-tuning; według abstraktu SOTA few-shot na CLINC150, BANKING77 i HWU64.
Dlaczego: pokazuje, że zamrożony encoder vs dotrenowany kontrastowo to duża różnica; dokładnie ten krok, którego WG-013 nie wykonał. Zastrzeżenie: trzeba pilnować, by testowe części użytych zbiorów nie przeciekły do pretrenowania (autorzy deklarują wyłączenie).

## 5. Multi-intent i wiele etykiet
**Multi-intent SLU survey** (2025) · https://link.springer.com/article/10.1007/s44336-025-00029-6
Co: porządkuje definicje, datasety MixATIS/MixSNIPS (proporcje 1/2/3 intencji ok. 0,3/0,5/0,2) i podejścia: threshold multi-label, modele generacyjne, LLM.
Dlaczego: słownik dla WG-014; pokazuje też, że „intent accuracy” przy wielu intencjach oznacza zwykle wszystkie etykiety poprawne (subset), a nie średnią per etykieta. Zastrzeżenie: to survey, nie wyniki; MixATIS/MixSNIPS są sztucznie sklejone z jedno-intentowych zbiorów.

**MIDLM: Multi-Intent Detection with Bidirectional LLMs** (COLING 2025) · https://aclanthology.org/2025.coling-main.179.pdf
Co: dwukierunkowy LLM do detekcji wielu intencji, testowany na ośmiu zbiorach BlendX/MixX (ATIS, SNIPS, Banking77, CLINC150).
Dlaczego: nowoczesny punkt odniesienia i gotowy zestaw czterech domen wieloetykietowych do WG-014. Zastrzeżenie: ciężki model nie pasuje do roli Gate przed LLM, ale może być górnym odniesieniem; liczby według abstraktu.

**Segment augmentation for multi-label unknown intent detection** (ACM TKDD 2024) · https://dl.acm.org/doi/10.1145/3680286
Co: wykrywa nieznane intencje w wypowiedziach wieloetykietowych, dokładając reprezentacje segmentów i spójność między liczbą intencji a dopasowaniem znanych.
Dlaczego: dokładnie przypadek „część obsługiwana, część nie” z naszego `other`; samo kodowanie całej wypowiedzi gubi intencje. Zastrzeżenie: MultiWOZ2.3 i MixSNIPS, liczby według abstraktu.

## 6. LLM jako klasyfikator intencji
**Beyond the Known: LLMs na OOD intent detection** (LREC-COLING 2024) · https://aclanthology.org/2024.lrec-main.210.pdf
Co: ocenia ChatGPT na CLINC i Banking przy 25/50/75% znanych intencji; przy małej liczbie intencji zero-shot bywa konkurencyjny, ale przegrywa z modelami dyskryminatywnymi i potrafi „wymyślić” nową intencję.
Dlaczego: LLM jako detektor OOD ma sens, ale trzeba raportować OOS recall/F1, nie tylko accuracy. Zastrzeżenie: gpt-3.5, nie dzisiejsze modele; wynik zależy od promptu.

**When Do LLMs Replace Fine-Tuned NLU?** (arXiv 2608.20371) · https://arxiv.org/html/2608.20371
Co: porównuje dotrenowaną RoBERTę i zero-shot LLM na CLINC150: LLM ma dużo lepszy OOS recall (85,6 vs 58,1), ale gorszą dokładność in-scope (89,2 vs 96,0) (według abstraktu).
Dlaczego: argument za hybrydą: Gate tani na znanych intencjach, LLM na OOS/nowych; dokładnie rola z `docs/project-scope.md`. Zastrzeżenie: jeden zbiór i jeden model; nie czytałem całej pracy, liczby zależą od promptu.

## 7. Augmentacja danych
**Data augmentation for intent classification with off-the-shelf LMs** (Sahu et al., NLP4ConvAI 2022) · https://aclanthology.org/2022.nlp4convai-1.5
Co: generuje etykietowane wypowiedzi przez promptowanie GPT-3; według abstraktu pomaga, gdy intencje są odrębne, a szkodzi, gdy są bliskie, bo model tworzy przykłady do sąsiedniej intencji.
Dlaczego: ostrzeżenie wprost dla nas: przy pięciu granicznych intencjach augmentacja może wzmocnić szum, nie sygnał. Zastrzeżenie: cztery zbiory angielskie; wynik zależy od jakości filtra.

**DDAIR: Disambiguated Data Augmentation for Intent Recognition** (EACL 2026) · https://aclanthology.org/2026.eacl-short.20.pdf
Co: wykrywa syntetyczne przykłady bliższe innej intencji niż docelowej (embeddingi) i regeneruje je iteracyjnie, zamiast je odrzucać.
Dlaczego: konkretna procedura audytu danych z LLM przed przyjęciem ich do `curated-v2` lub multi-label. Zastrzeżenie: krótka praca; działa, gdy intencje są luźno zdefiniowane, co u nas częściowo zachodzi.

## 8. Polskie zasoby
**MInDS-14** (Gerz et al., EMNLP 2021) · https://aclanthology.org/2021.emnlp-main.591.pdf
Co: 14 intencji bankowych, po ok. 50 wypowiedzi w 14 językach (w tym polski), ze mową i tekstem z ASR.
Dlaczego: rzadki polski zestaw intencji z realnych wypowiedzi; nadaje się do sprawdzenia detektora języka i transferu, nie do treningu naszej taksonomii. Zastrzeżenie: mały, jedna domena, ASR zniekształca tekst; polski był jednym z trudniejszych języków (według wyników).

**Leyzer benchmark** (Wang et al., 2022) · https://github.com/posuer/benchmark-multilingual-intent-classification
Co: trudny polski test 568 wypowiedzi, 186 intencji w całym zbiorze (według ankiety zbiorów), licencja CC BY-NC-ND 4.0.
Dlaczego: realny polski test wielu intencji, którego nie napisał nasz agent. Zastrzeżenie: licencja ogranicza użycie do badań; nie czytałem paperu, liczby z README i ankiety.

**Novel intent discovery w Allegro** (Chrabrowa et al., EACL 2023 Findings) · https://aclanthology.org/2023.findings-eacl.68.pdf
Co: odkrywanie nowych intencji na wewnętrznych polskich danych CX Allegro (Purchase, Delivery, Retail), z pretrenowaniem in-domain i słabym nadzorem.
Dlaczego: najlepszy dowód, że discovery da się utrzymać po polsku w e-commerce; proces kończy się etykietowaniem przez konsultantów. Zastrzeżenie: dane wewnętrzne, nie do odtworzenia; wyniki nie przenoszą się wprost na nasze polecenia.

**Token-level intent labeling w SentiOne** (Lew, Obuchowski, Kutyła, LDK 2021) · https://drops.dagstuhl.de/storage/01oasics/oasics-vol093-ldk2021/OASIcs.LDK.2021.30/OASIcs.LDK.2021.30.pdf
Co: polskie rozmowy z bankowym call center (924 wiadomości, 24 intencje po filtracji) i etykiety na poziomie tokenów zamiast zdania.
Dlaczego: pokazuje, że jedna wypowiedź ma fragmenty różnych intencji; blisko naszego multi-label i uzasadnia segmenty, nie jedną etykietę. Zastrzeżenie: mały zbiór, jeden klient, anonimizowany; liczby według abstraktu.

## 9. Metryki
**A Review on Multi-Label Learning Algorithms** (Zhang, Zhou, IEEE TKDE 2013) · https://cs.nju.edu.cn/zhouzh/zhouzh.files/publication/tkde13rev.pdf
Co: systematyzuje metryki example-based (subset accuracy, Hamming, precision/recall/F1), label-based (macro/micro) i rankingowe (coverage, average precision).
Dlaczego: słownik do WG-014; pokazuje, że subset accuracy jest bardzo surowa, a Hamming łagodna, więc raportować trzeba obie. Zastrzeżenie: przegląd teoretyczny, nie porównanie empiryczne.

## Pułapki
- **KIR (znany udział intencji)**: ten sam model OOS zmienia wynik zależnie od tego, ile intencji uznano za znane; raportować KIR razem z metryką.
- **Próg**: wybrany na walidacji, oceniany na walidacji = ta sama pułapka co w WG-010; potrzebny hold-out lub procedura zagnieżdżona.
- **Parafrazy i duplikaty**: grupowanie `group_id` chroni tylko przed znanymi rodzinami; przed testem potrzebna deduplikacja semantyczna.
- **Język**: polski jest w MASSIVE/MInDS-14 trudniejszy niż angielski; nie przenosić progów z angielskich benchmarków.
- **Niezbalansowanie**: micro-F1 zdominuje `other`, a macro-F1 będzie niestabilny przy małych klasach; podawać oba i per-klasa.

## Wnioski dla WindUp Gate
1. `other` rozdzielić najpierw: OOS, historia, wiele intencji, niejednoznaczne. Inaczej energy/Mahalanobis/kNN mierzą mieszankę.
2. OOD raportować jako zadanie binarne (IND vs OOS) z AUROC i AUPRC, plus F1-OOS przy progu z hold-outu, nie z walidacji treningowej.
3. Zacząć od najtańszych score'ów: maks. softmax, entropia, energy; dopiero potem Mahalanobis i kNN/contrastive.
4. Próg kalibrować na osobnym zbiorze i raportować krzywą ryzyko/pokrycie; jedna liczba `min_score` nie jest wynikiem.
5. Dla WG-014 raportować subset accuracy, Hamming, macro/micro-F1, recall@k i per-etykieta; `other` osobno.
6. Augmentację z LLM traktować jak dane do audytu (DDAIR, hard-negative), nie jak darmową prawdę.

## Luki
- Brak polskiego publicznego zbioru intencji dla naszych pięciu klas; MASSIVE/MInDS-14/Leyzer mierzą inne domeny.
- Brak publikacji, która porównuje OOS na polskich wieloetykietowych poleceniach; to będzie nasz własny eksperyment, nie cytat.
- Nie zweryfikowałem pełnych tekstów większości prac; liczby trzeba potwierdzić przed użyciem w raporcie.

## Podsumowanie
Dostępna literatura daje gotowy zestaw score'ów OOD (softmax, entropia, energy, Mahalanobis, kNN) i metod (TEXTOIR, KNN-CL), ale prawie wszystkie wyniki są na angielskich zbiorach asystenckich.
Najbardziej przenośna lekcja: OOS to osobne zadanie, a próg trzeba wyznaczać poza zbiorem oceny.
Dla multi-label literatura jest dojrzała: osobne metryki example-based i label-based, a subset accuracy to nie to samo co F1.
Polskie zasoby istnieją (MInDS-14, Leyzer, Allegro, SentiOne), ale są małe, w innych domenach i często licencyjnie ograniczone.
Największa luka to polski, wieloetykietowy, niezależny zbiór z OOS i przeglądem człowieka.

Ścieżka pliku: `docs/research/deep/02-intent-oos-multilabel.md`
