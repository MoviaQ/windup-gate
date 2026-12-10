# 09. Kontekst rozmowy i zależność od historii (deep research)

Data: 2026-12-08. Uzupełnia `03-intent-data-evaluation.md` (sekcja „Historia rozmowy”).
Metoda: wyszukiwanie web (Firecrawl niedostępny bez klucza). Nie czytałem pełnych prac;
liczby pochodzą z abstraktów lub fragmentów zwróconych przez wyszukiwanie i są tak oznaczone.
Linki pochodzą wyłącznie z wyników wyszukiwania.

## A. Jak używać historii

- **CASA-NLU: Context-Aware Self-Attentive NLU for Task-Oriented Chatbots** (Gupta i in., 2019) https://aclanthology.org/D19-1127
  Co daje: łączy bieżącą wypowiedź z poprzednimi intencjami, slotami, aktami dialogowymi i wypowiedziami w zmiennym oknie kontekstu.
  Jak użyć: traktuj historię jako kilka jawnych sygnałów, nie jeden sklejony tekst; osobno mierz, który sygnał pomaga (u autorów najwięcej dawała historia intencji).
  Zastrzeżenie: według abstraktu do +7% na rozpoznaniu intencji, ale na angielskich dialogach zadaniowych; to nie nasze polskie 5 etykiet.
- **LARA: Linguistic-Adaptive Retrieval-Augmentation for Multi-Turn Intent Classification** (Liu i in., 2024) https://aclanthology.org/2024.emnlp-industry.82
  Co daje: wieloturowa klasyfikacja intencji w 6 językach; mały dostrojony model plus doretrieverowany kontekst podawany LLM-owi.
  Jak użyć: jako wzorzec „historia przez wyszukiwanie”, nie przez wklejanie wszystkiego; autorzy porównują naiwną konkatenację z selektywną.
  Zastrzeżenie: według abstraktu +3,67% średniej dokładności nad najlepszym modelem jednoturowym; naiwna konkatenacja 60,08% vs selektywna 60,97% (według tabeli z wyników wyszukiwania). Dane branżowe e-commerce, nie nasza domena.
- **Investigating the Representation of Open Domain Dialogue Context for Transformer Models** (SIGDIAL 2023) https://aclanthology.org/2023.sigdial-1.50.pdf
  Co daje: porównuje reprezentacje historii: pełny tekst, okna tur, doretrieverowane tury, streszczenie i streszczenie plus ostatnie tury.
  Jak użyć: lista konkretnych wariantów do ablation, gdybyśmy kiedyś dodali historię; retrieval i summary to hipotezy do zmierzenia, nie oczywiste ulepszenia.
  Zastrzeżenie: zadanie to wybór wiedzy i generowanie odpowiedzi w dialogu otwartym, nie klasyfikacja intencji; wyniki nie przenoszą się bez własnego pomiaru.
- **Improved intent classification based on context information using a windows-based approach** (2024) https://arxiv.org/html/2411.06022
  Co daje: bada, ile tur historii podawać do klasyfikatora intencji na rzeczywistym korpusie brazylijskiego portugalskiego.
  Jak użyć: jako dowód, że „cała historia” może szkodzić: bez kontekstu 85,32% accuracy, cały kontekst 66,52%, tylko ostatnia tura użytkownika 87,18%, użytkownik plus system 86,08% (według tabeli z wyników wyszukiwania).
  Zastrzeżenie: jeden korpus jednej firmy, klasy niezbalansowane (autorzy to zauważają); nie czytałem pełnej pracy.
- **Integrating Dialog History into End-to-End Spoken Language Understanding Systems** (Ganhotra i in., 2021) https://www.isca-archive.org/interspeech_2021/ganhotra21_interspeech.pdf
  Co daje: koduje transkrypcje historii i poprzednie etykiety SLU jako embeddingi BERT i dokłada je do modelu RNN-T.
  Jak użyć: pokazuje, że historia jako wejście modelu (a nie dopisek do promptu) daje mierzalny zysk; autorzy porównują też ostatnie 4 vs 2 wypowiedzi.
  Zastrzeżenie: według abstraktu 8% poprawy dla dialog action i 30% dla caller intent; to angielski call center i mowa, nie polski tekst.

## B. Coreferencja i przepisywanie poleceń

- **GECOR: An End-to-End Generative Ellipsis and Co-reference Resolution Model for Task-Oriented Dialogue** (Quan i in., 2019) https://aclanthology.org/D19-1462/
  Co daje: z bieżącej wypowiedzi i kontekstu generuje „pełną” wypowiedź użytkownika, z mechanizmem kopiowania brakujących fragmentów.
  Jak użyć: konkretna alternatywa dla doklejania historii: najpierw przepisz turę na samodzielną, potem klasyfikuj.
  Zastrzeżenie: domena restauracyjna CamRest676 z ręczną anotacją; błąd przepisania przenosi się na klasyfikację.
- **CREAD: Combined Resolution of Ellipses and Anaphora in Dialogues** (Tseng i in., 2021) https://aclanthology.org/2021.naacl-main.265.pdf
  Co daje: łączy rozpoznawanie coreferencji z przepisywaniem zapytania (query rewrite) na zbiorze MuDoCo.
  Jak użyć: pokazuje, że zaimek i elipsa to jeden problem; mierz przepisanie osobno od końcowej intencji.
  Zastrzeżenie: według autorów modelowanie coreferencji poprawia rewrite o 2,3% F1 (z wyników wyszukiwania); angielski, średnio 2,6 tury na dialog.

## C. Benchmarki wieloturowe

- **MultiWOZ 2.4** (Ye, Manotumruksa, Yilmaz, 2022) https://aclanthology.org/2022.sigdial-1.34.pdf
  Co daje: poprawione anotacje stanu dialogu dla walidacji i testu MultiWOZ 2.1 oraz benchmark ośmiu modeli DST.
  Jak użyć: wzorzec raportowania wieloturowego z ostrzeżeniem, że liczby zależą od jakości anotacji i metryki. JGA dla STAR to 56,36% na 2.1 i 73,62% na 2.4 (według tabeli z wyników wyszukiwania).
  Zastrzeżenie: JGA to nie accuracy intencji na turę; domena rezerwacji po angielsku.
- **Towards Scalable Multi-Domain Conversational Agents: The Schema-Guided Dialogue Dataset (SGD)** (Rastogi i in., 2020) https://arxiv.org/html/1909.05855
  Co daje: ponad 16 tys. dialogów treningowych, 16 domen, opisy schematów usług i nieznane usługi w zbiorach oceny.
  Jak użyć: wzorzec, że etykiety z opisami pozwalają generalizować na nowe usługi; nasze 5 klas też mogłoby mieć opisy.
  Zastrzeżenie: angielski asystent wirtualny i ogromny zbiór; nie jest zamiennikiem polskich poleceń.
- **Building a Conversational Agent Overnight with Dialogue Self-Play (M2M)** (Shah i in., 2018) https://research.google/pubs/building-a-conversational-agent-overnight-with-dialogue-self-play/
  Co daje: symulowany użytkownik i system tworzą dialogi, potem ludzie je parafrazują; 3 tys. dialogów w dwóch domenach według strony Google Research.
  Jak użyć: uczciwy sposób generowania danych wieloturówych, gdy będzie potrzebny: symulacja plus parafraza, z jawnym oznaczeniem syntetyczności.
  Zastrzeżenie: intencje to akty dialogowe (15), nie nasza taksonomia; dane są częściowo syntetyczne.
- **Taskmaster (Taskmaster-1/2/3)** (Byrne i in., 2019; Byrne i in., 2020) https://github.com/google-research-datasets/Taskmaster
  Co daje: ponad 55 tys. mówionych i pisanych dialogów zadaniowych w kilkunastu domenach.
  Jak użyć: przypomnienie, że w realnych dialogach „intencja” bywa zastąpiona strukturą argumentów API, a historia jest naturalna, nie opcjonalna.
  Zastrzeżenie: po angielsku, bez etykiet intencji w naszym sensie; liczba dialogów według README.
- **DIET: Lightweight Language Understanding for Dialogue Systems** (Bunk i in., 2020) https://arxiv.org/abs/2004.09936
  Co daje: Dual Intent and Entity Transformer; mocny jednoturowy NLU z wymiennymi embeddingami.
  Jak użyć: jako baseline „bez historii”, który historia musi najpierw pobić; nie zakładaj z góry, że transformer z historią wygra.
  Zastrzeżenie: według abstraktu bije dostrajanie BERT i jest ~6 razy szybszy w treningu, ale to model jednoturowy, po angielsku.

## D. Ewaluacja, szum i doprecyzowanie

- **Mismatch between Multi-turn Dialogue and its Evaluation Metric in Dialogue State Tracking** (Kim i in., 2022) https://aclanthology.org/2022.acl-short.33.pdf
  Co daje: pokazuje, że joint goal accuracy (JGA) może zaniżać późne tury: jeden wcześniejszy błąd zeruje wszystkie kolejne oceny; proponuje relative slot accuracy.
  Jak użyć: jeśli kiedyś będziemy oceniać z historią, raportuj osobno metrykę per tura i metrykę wspólną dla całego dialogu; nie tylko JGA.
  Zastrzeżenie: dotyczy slotów DST na MultiWOZ, nie intencji; według autorów analizowali 642 z 999 dialogów testowych z JGA=0 na końcu.
- **Caro: Out-of-Domain Intent Detection Considering Multi-Turn Dialogue Contexts** (Zhu i in., 2024) https://aclanthology.org/2024.lrec-main.1097.pdf
  Co daje: wykrywanie OOD z kontekstem wieloturowym; autorzy wprost piszą o długich historiach pełnych nieistotnego szumu i stosują wielopoglądowy bottleneck informacyjny.
  Jak użyć: historię trzeba testować także przy odrzucaniu (`other`/OOD), nie tylko przy klasyfikacji 5 klas.
  Zastrzeżenie: zbiory STAR po angielsku; metoda jest cięższa niż potrzebna teraz.
- **Conformal Intent Classification and Clarification for Fast and Accurate Intent Recognition** (2024) https://aclanthology.org/2024.findings-naacl.156.pdf
  Co daje: predykcja zbioru intencji z gwarancją pokrycia i generowanie pytań doprecyzowujących, gdy zbiór jest szeroki.
  Jak użyć: wsparcie dla uczciwej polityki „zapytaj albo fallback”, zamiast udawania, że z samego tekstu znamy brakujący kontekst.
  Zastrzeżenie: to nie jest model historii; gwarancje działają przy założeniu wymienialności danych, którego nie mamy na małej próbce.

## E. Prywatność historii

- **PII Management Overview** (dokumentacja Rasa, 2025) https://rasa.com/docs/reference/config/pii-management/overview
  Co daje: praktyczny katalog: redakcja i maskowanie PII w wiadomościach, slotach i metadanych oraz polityki retencji w tracker store.
  Jak użyć: checklista, gdyby historia była przechowywana: minimalizacja, maskowanie, retencja, brak pełnych logów.
  Zastrzeżenie: dokumentacja produktu, nie badanie naukowe; WindUp Gate nie ma dziś serwera ani store’u.
- **CAMP: Cumulative Agentic Masking and Pruning for Cross-Turn PII Protection in Multi-Turn LLM Conversations** (2026) https://arxiv.org/html/2604.16521
  Co daje: modeluje kumulatywne ujawnianie PII: każda tura może ponownie wysłać całą historię do LLM-a, więc ryzyko rośnie z długością sesji; proponuje warstwę maskowania i przycinania.
  Jak użyć: argument, że jeśli historia trafi kiedykolwiek do LLM/API, trzeba redagować ją przed wysłaniem, nie po.
  Zastrzeżenie: preprint z 2026; nie czytałem pełnej pracy i nie weryfikowałem wyników.

## F. `requires_history`: pole API czy detektor?

Pole API (obecny `Request.requires_history`) ma zero błędu modelu, jest jawnym kontraktem aplikacji i nie wymaga danych historii; kosztem jest to, że wywołujący musi sam wiedzieć, że tura jest zależna, a to nie jest „detekcja”.
Detektor z samego bieżącego tekstu nie odróżni wiarygodnie „Zrób to samo” od samodzielnego polecenia bez wiedzy, czego brakuje; z historią staje się kolejnym modelem wieloturowym z własnymi false positive/negative, a jego błąd wpływa na routing.
Wniosek: na teraz zostaw `requires_history` jako pole API. Detektor to osobne zadanie po dodaniu historii, nie skrót.

## G. Minimalny, uczciwy projekt, gdyby kiedyś dodać historię

1. Kontrakt: `Request.history: tuple[Turn, ...]` plus jawne `max_turns` i flaga „obcięto historię”; nigdy cichego ucinania.
2. Reprezentacja: najpierw ostatnie 2–3 tury użytkownika i ostatnie etykiety; streszczenie i retrieval dopiero po zmierzeniu prostego wariantu.
3. Wejście: osobny eksperyment, nie zmiana głównego modelu. Wariant A: przepisanie tury (coreferencja/elipsa). Wariant B: model z cechami historii. Zawsze baseline bez historii i „oracle history” jako górna granica.
4. Dane: podział grupami po dialogu/sesji, nie po turze; inaczej ta sama rozmowa przecieka do testu.
5. Ocena: accuracy per tura, macro-F1 na podzbiorze tur zależnych od historii, coverage/fallback oraz metryka wspólna dla całego dialogu. Pre-register przed uruchomieniem.
6. Prywatność: historia to PII; maskowanie przed zapisem i wysłaniem, retencja, brak pełnej historii w raportach.

Czego teraz nie robić: nie doklejać całej historii „na wszelki wypadek” (sekcja A pokazuje, że to może pogorszyć wynik); nie budować streszczeń ani retrievalu, zanim nie ma baseline’u na ostatnich turach; nie trenować i nie oceniać na losowym podziale tur; nie wysyłać historii do zdalnego LLM/API (poza zakresem i ryzyko prywatności); nie zmieniać kontraktu `Request` bez decyzji, wersji i testów; nie używać `other` jako wiecznego worka na „potrzebuje historii” — najpierw rozdziel etykiety.

## Podsumowanie

1. Historia pomaga głównie przy elipsie, zaimkach i krótkich kontynuacjach, a szkodzi, gdy jest długa i niepowiązana.
2. Najprostsza uczciwa reprezentacja to ostatnie tury i poprzednie etykiety; summary/retrieval wymagają własnego pomiaru.
3. Ewaluacja musi łączyć metrykę per tura z metryką całego dialogu; samo JGA zeruje późne tury po jednym błędzie.
4. `requires_history` zostaje na razie polem API; detektor to późniejsze, osobne zadanie.
5. Prywatność historii to warunek wstępny, nie dodatek: maskowanie, retencja, brak wysyłki do API.
