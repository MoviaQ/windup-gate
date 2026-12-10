# 22. UX fallbacku: assist, doprecyzowanie i komunikacja niepewności

Data: 2026-12-09. Uzupełnia `09-multiturn-context.md` (sekcja D) i `01-selective-prediction.md`.
Metoda: websearch (Firecrawl niedostępny bez klucza API). Nie czytałem pełnych prac; liczby z abstraktów lub fragmentów wyników oznaczam „według abstraktu". Linki wyłącznie z wyników wyszukiwania.

## A. Komunikowanie niepewności i wyświetlanie pewności

### A1. „I'm Not Sure, But...": uncertainty expression and user reliance (FAccT 2024)
https://dl.acm.org/doi/10.1145/3630106.3658941
Co daje: w pre-registered eksperymencie (N=404) pierwszoosobowe „nie jestem pewien, ale..." zmniejszyło zgodę z odpowiedzią systemu i podniosło trafność; autorzy przypisują to mniejszemu overreliance na błędnych odpowiedziach (według abstraktu).
Jak użyć: fallback/assist w CLI formuluj w pierwszej osobie i krótko; testuj dokładne brzmienie, bo ogólne „to nie jest jasne" dało słabszy, nieistotny efekt.
Zastrzeżenie: pytania medyczne i wyszukiwarka z jednym LLM, nie routing intencji; nie przenosi się bez własnego testu.

## B. Pytać czy zgadywać: koszt doprecyzowania

### B1. Principles of Mixed-Initiative User Interfaces (Horvitz, CHI 1999)
https://dl.acm.org/doi/10.1145/302979.303030
Co daje: rama oczekiwanej użyteczności dla wyboru między nie działać, zapytać a działać; próg p* zależy od kosztów uwagi i pomyłki.
Jak użyć: to jest formalny opis decyzji Gate: `fallback` (nie działać), pytanie doprecyzowujące albo `assist`/`local` (działać). Pytaj tylko, gdy oczekiwana korzyść przewyższa koszt przeszkodzenia.
Zastrzeżenie: framework i studium przypadku Lookout, nie dowód empiryczny na naszych danych.

### B2. Clarify When Necessary: Resolving Ambiguity Through Interaction with LMs (NAACL 2025 Findings)
https://aclanthology.org/2025.findings-naacl.306.pdf
Co daje: framework oceny „kiedy dopytać" z uwzględnieniem preferencji użytkownika (szybkość vs staranność) i rozkładu interpretacji; INTENT-SIM liczy entropię po intencjach i bije zwykłe estymatory niepewności w QA, MT i NLI (według abstraktu).
Jak użyć: nie pytaj tylko dlatego, że entropia jest wysoka; pytaj, gdy jest realna szansa, że odpowiedź zmieni wynik. W Gate to odpowiednik porównania top-1 z drugą etykietą, a nie samego progu.
Zastrzeżenie: zadania benchmarkowe z LLM, nie mały klasyfikator.

### B3. Value of Information: A Framework for Human–Agent Communication (ACL 2026)
https://aclanthology.org/2026.acl-long.1987.pdf
Co daje: decyzyjne VoI: wartość oczekiwana pytania minus koszt poznawczy użytkownika; bez ręcznego progu; według abstraktu do 1,36 punktu użyteczności więcej w warunkach wysokiego kosztu w czterech domenach.
Jak użyć: wzór na „ask or fallback": stawka (koszt błędu) ma znaczyć więcej niż sama niepewność. Dla CLI: jedno pytanie z opcjami zamiast długiej listy możliwości.
Zastrzeżenie: domeny symulowane z agentem LLM; nie weryfikowałem wyników.

## C. Zaufanie, poleganie i complacency

### C1. Complacency and Bias in Human Use of Automation (Parasuraman i Manzey, Human Factors 2010)
https://journals.sagepub.com/doi/10.1177/0018720810376055
Co daje: integruje complacency i automation bias; występują u początkujących i ekspertów, prosta praktyka ich nie usuwa; błędy pominięcia i komisji przy niedoskonałej automatyzacji (według abstraktu).
Jak użyć: oceniaj Gate na przypadkach, gdy był pewny i się mylił; pokazuj granice działania, żeby użytkownik weryfikował `assist`, zamiast przyjmować go bez myślenia.
Zastrzeżenie: przegląd badań laboratoryjnych, głównie lotnictwo i medycyna.

### C2. To Trust or to Think: Cognitive Forcing Functions Can Reduce Overreliance on AI (Buçinca i in., CSCW 2021)
https://dl.acm.org/doi/10.1145/3449287
Co daje: interwencje wymuszające namysł zmniejszyły overreliance względem prostego XAI, ale użytkownicy ocenili je najgorzej; trade-off akceptowalność–jakość decyzji (N=199, według abstraktu).
Jak użyć: jeśli Gate pokazuje sugestię `assist`, rozważ mały opór (sugestia na żądanie albo jawne potwierdzenie) i mierz osobno satysfakcję oraz poprawność.
Zastrzeżenie: zadanie dietetyczne z symulowanym AI o trafności 75%; nie CLI.

## D. Naprawa rozmowy i odzyskiwanie zaufania po błędzie

### D1. System and User Strategies to Repair Conversational Breakdowns of Spoken Dialogue Systems: A Scoping Review (2024)
https://dl.acm.org/doi/fullHtml/10.1145/3640794.3665558
Co daje: z 818 prac wybrano 36 i uporządkowano strategie systemu w sześć kategorii: confirmation, information, solve, social, ask, disclosure; strategie użytkownika w pięć (według abstraktu).
Jak użyć: dobieraj naprawę do typu błędu: `ask` (jedno konkretne pytanie), `solve` (konkretne opcje), `disclosure` (co system umie), `social` (przeprosiny) tylko gdy pasuje. Fallback powinien nieść jedną z tych strategii, nie sam kod błędu.
Zastrzeżenie: mowa, różne metodologie; brak dowodu, która strategia wygrywa w CLI.

### D2. To Apologize or Not to Apologize? Trust Repair After Automated Vehicles' Mistakes (Cai i in., 2026)
https://journals.sagepub.com/doi/10.1177/03611981251355535
Co daje: pre-registered eksperyment (N=291 kierowców): przeprosiny AV po fałszywym alarmie pogorszyły naprawę zaufania i ocenę umiejętności, choć nie wpłynęły na integralność i życzliwość (według abstraktu).
Jak użyć: nie kończ fallbacku na „przepraszam"; podaj przyczynę techniczną i następny krok. Przeprosiny mogą sugerować niekompetencję, jeśli nie idą z działaniem.
Zastrzeżenie: scenariusz AV na wideo, kierowcy z Chin; nie uogólniaj na CLI.

## E. Smart defaults

### E1. When and why defaults influence decisions: a meta-analysis of default effects (Behavioural Public Policy, 2019)
https://www.cambridge.org/core/journals/behavioural-public-policy/article/when-and-why-defaults-influence-decisions-a-metaanalysis-of-default-effects/67AF6972CFB52698A60B6BD94B70C2C0
Co daje: 58 badań, łącznie n=73 675, d=0,68 (95% CI 0,53–0,83); efekt mocniejszy, gdy domyślna opcja jest odbierana jako rekomendacja twórcy lub status quo (według abstraktu).
Jak użyć: domyślne zachowanie Gate przy niskiej pewności (fallback bez wykonania) jest bezpieczne, ale „przykleja". Dlatego dawaj jedną wyraźną alternatywę (opcje pytania) i mierz, czy użytkownik ją wybiera, zamiast zakładać, że przeczyta JSON.
Zastrzeżenie: domeny konsumenckie i środowiskowe; nie mierzy CLI.

## F. Wyjaśnianie abstencji

### F1. „I Know That I Don't know…and I Explain Why": Robust Abstention via Counterfactual Explanations (IEEE Access, 2026)
https://doi.org/10.1109/access.2026.3705102
Co daje: abstencja oparta na odległości od kontrfaktułu, kalibrowany próg i lokalne wyjaśnienie odrzucenia (komunikat, „miernik stabilności", które cechy wystarczą, by zmienić predykcję); na danych tabelarycznych co najmniej dorównuje baseline'om (według abstraktu).
Jak użyć: powód fallbacku może być kontrastowy: „to najbliższe translate, ale summarize jest równie prawdopodobne" zamiast samego „other". Wtedy użytkownik wie, czego doprecyzować.
Zastrzeżenie: binarne dane tabelaryczne, nie tekst; generowanie kontrfaktów ma koszt.

## G. Metryki UX

### G1. PARADISE: A Framework for Evaluating Spoken Dialogue Agents (Walker, Litman, Kamm, Abella 1997)
https://aclanthology.org/P97-1035.pdf
Co daje: performance = ważona trafność zadania (kappa) minus koszty dialogu, z wagami dopasowanymi regresją do satysfakcji użytkownika; koszty obejmują tury, czas i wypowiedzi naprawcze.
Jak użyć: gotowy szablon raportu dla Gate: zdefiniuj sukces zadania, policz tury/repairs/czas i dopasuj wagi do ankiety satysfakcji. Raportuj sukces i koszt osobno, zanim złożysz je w jedną liczbę.
Zastrzeżenie: dialog głosowy; wagi nie przenoszą się między zadaniami bez ponownej estymacji.

### G2. SUS: A „Quick and Dirty" Usability Scale (Brooke 1996)
https://hci-studies.org/methods-and-measures/downloads/SUS%5FBrooke1996.pdf
Co daje: 10-item Likert, wynik 0–100, który nie jest procentem; mierzy postrzeganą użyteczność i trochę łatwość nauki, a nie jakość decyzji.
Jak użyć: tania ankieta po każdym wariancie fallbacku (sam powód vs powód + pytanie vs powód + alternatywy). Podaj przedział ufności; przy małej próbce sam średni wynik myli.
Zastrzeżenie: nie jest diagnostyczna i nie zastępuje metryk zadania.

## H. Co to znaczy dla Gate: fallback w CLI/API

1. Trasy zostają trzy. `fallback` znaczy „brak podstawy do decyzji", nie „błąd" i nie „wysłano do LLM". `assist` znaczy „wiem, czego chcesz, ale nie mam wykonawcy" i podaje propozycję; `completed=False`, `result=None`.
2. Każdy fallback ma stabilny `reason_code` (np. `low_confidence`, `ambiguous`, `unknown_intent`, `needs_history`, `no_handler`, `input_too_long`, `specialist_uncertain`), polski `message` i opcjonalnie `alternatives` (top 2 etykiety z ocenami) oraz `clarification` (jedno pytanie + 2–3 obsługiwane opcje).
3. CLI domyślnie pokazuje tekst dla człowieka, a `--json` pełną decyzję. Nie wyświetlaj surowego prawdopodobieństwa jako „pewności" bez kalibracji; w JSON może zostać dla deweloperów.
4. Komunikat: pierwsza osoba, krótko, przyczyna po polsku i jedna następna akcja: „Nie jestem pewien, czy chodzi o tłumaczenie, czy o streszczenie. Wybierz: tłumaczenie / streszczenie / pomoc w kodzie?".
5. Pytaj tylko, gdy odpowiedź zmieni wynik i gdy potrafisz obsłużyć każdą opcję. Inaczej fallback z alternatywami, bez udawanego pytania.
6. Nie przepraszaj zamiast działać. Podaj przyczynę techniczną i następny krok; samo „przepraszam" bywa szkodliwe (D2).
7. Nigdy nie wyślij danych do API z powodu fallbacku. To osobna zgoda, poza obecnym zakresem.
8. Zachowaj oryginalne żądanie; przy limicie napisz, co było za długie, zamiast ucinać.

## I. Jak to mierzyć

1. Offline: macierz kosztów (poprawne vs błędne przyjęcie `local`/`assist`, fallback konieczny vs niepotrzebny), krzywa ryzyko/pokrycie, błąd przyjęcia i wskaźnik nadmiernego fallbacku, per `reason_code`.
2. Z ludźmi: sukces zadania (niezależna ocena wyniku), czas do sukcesu, liczba tur, repair success (udział fallbacków rozwiązanych w następnej turze), porzucenie, odsetek odpowiedzi na pytanie doprecyzowujące, override `assist`.
3. Overreliance: zgodność z Gate przy błędnych `assist`/`local`, nie tylko średnia trafność. To behavioralna kalibracja, którą A1 i C2 mierzą inaczej niż deklarowane zaufanie.
4. Satysfakcja i obciążenie: SUS (G2) + NASA-TLX + jedna ocena „czy chciałbyś znowu użyć fallbacku". Raportuj przedziały ufności.
5. A/B komunikatów: pre-register jednej metryki głównej (np. repair success); nie ogłaszaj „wygranej" poniżej MDE. Przy małej próbce pokaż surowe liczby i CI.
6. Logowanie: para (żądanie → decyzja → następna akcja → wynik), z redakcją PII i retencją. Bez logu nie zmierzysz repair success.

## Podsumowanie

1. Fallback to krótka, pierwszoosobowa informacja: przyczyna + jedna konkretna następna akcja.
2. Nie pokazuj surowej pewności, dopóki nie udowodnisz, że poprawia decyzje; mierz zachowanie, nie deklaracje.
3. Pytaj tylko wtedy, gdy odpowiedź zmieni wynik, a koszt pytania liczy się do H1.
4. `assist` i `fallback` to różne komunikaty: propozycja wykonawcy vs brak podstawy do decyzji.
5. Mierz sukces zadania, czas, tury, repair success, porzucenie, SUS i obciążenie; raportuj CI, nie pojedynczą średnią.
