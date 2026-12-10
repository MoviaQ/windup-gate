# 19. Prywatność, prawo i licencje (deep research)

Data: 2026-12-08. Uzupełnia „Granice zaufania” w `04-routing-small-models.md` i plik `07-safety-privacy-deep.md`.
Metoda: websearch (Firecrawl niedostępny bez klucza); linki tylko z wyników wyszukiwania, nie czytałem wszystkich pełnych dokumentów.
**To nie jest porada prawna** – research i lista pytań do prawnika.

## A. RODO i prywatność

- **Opinia EROD 28/2024 o danych osobowych w modelach AI** (EROD, 2024; tłum. UODO). https://uodo.gov.pl/pl/138/3657
  Co daje: kryteria oceny anonimowości modelu AI i trzystopniowy test prawnie uzasadnionego interesu (cel, konieczność, wyważenie).
  Jak użyć: przy decyzji „trenować na realnych poleceniach czy nie”. Zastrzeżenie: opinia nie jest wiążąca; anonimowość ocenia się indywidualnie.
- **RODO – rozporządzenie (UE) 2016/679** (Parlament Europejski i Rada, 2016). https://eur-lex.europa.eu/eli/reg/2016/679/oj?locale=pl
  Co daje: pierwotny tekst zasad (art. 5), podstaw (art. 6), zgody (art. 7), usunięcia (art. 17), procesora (art. 28) i DPIA (art. 35).
  Jak użyć: sprawdzaj konkretny artykuł przed decyzją, nie streszczenie z bloga. Zastrzeżenie: wykładnia bywa sporna; to tekst, nie porada.
- **Wytyczne EROD 05/2020 dotyczące zgody** (EROD, 2020; PL na UODO). https://www.uodo.gov.pl/file/3714
  Co daje: warunki ważnej zgody: dobrowolna, konkretna, świadoma, jednoznaczna, równie łatwa do wycofania.
  Jak użyć: jeśli zbierasz polecenia na podstawie zgody, podaj cel, listę danych i prosty sposób wycofania. Zastrzeżenie: zgoda nie jest właściwa, gdy brak realnego wyboru.
- **Ocena skutków dla ochrony danych (DPIA) – wskazówki UODO** (UODO, 2025). https://uodo.gov.pl/pl/598/3617
  Co daje: kryteria, kiedy DPIA jest wymagana; przy AI m.in. innowacyjność, ocenianie, duża skala, wnioskowanie z łączenia źródeł.
  Jak użyć: przed zbieraniem realnych poleceń policz spełnione kryteria; co do zasady dwa już każą się zastanowić. Zastrzeżenie: wskazówka, nie wyrocznia; przy wątpliwości potrzebny prawnik lub IOD.
- **Opinia WP29 05/2014 o technikach anonimizacji** (Grupa Robocza Art. 29, 2014). https://ec.europa.eu/justice/article-29/documentation/opinion-recommendation/files/2014/wp216_en.pdf
  Co daje: anonimizacja musi być nieodwracalna wobec „środków racjonalnie prawdopodobnych”; trzy ryzyka: wyodrębnienie osoby, powiązanie rekordów, wnioskowanie.
  Jak użyć: zanim nazwiesz dane „anonimowymi”, sprawdź te ryzyka; pseudonimizacja to nie anonimizacja. Zastrzeżenie: opinia sprzed RODO, ale motyw 26 RODO potwierdza jej logikę.
- **Wyrok TSUE w sprawie Breyer (C-582/14)** (TSUE, 2016). https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=celex%3A62014CJ0582
  Co daje: dynamiczny adres IP z datą wizyty to dane osobowe operatora strony, jeśli ma prawne środki, by powiązać je z osobą przez dane dostawcy internetu.
  Jak użyć: logi dostępu (IP, czas, ścieżka) traktuj jak dane osobowe: cel, retencja, dostęp i podstawa. Zastrzeżenie: wyrok o dyrektywie 95/46, ale logika stosowana jest do RODO.
- **UODO: czy trzeba precyzyjnie określać okres przechowywania?** (UODO, 2020). https://www.uodo.gov.pl/pl/676/4260
  Co daje: art. 5 ust. 1 lit. e wymaga terminu usunięcia albo okresowego przeglądu; ogólne „tak długo, jak potrzebne” nie wystarcza.
  Jak użyć: ustal osobne okresy dla surowych promptów, logów, modeli i kopii; zapisz je w README i w kodzie. Zastrzeżenie: okresy zależą od celu; nie ma jednej liczby.
- **Algorithms that forget: machine unlearning and the right to erasure** (Computer Law & Security Review, 2023). https://doi.org/10.1016/j.clsr.2023.105885
  Co daje: prawo usunięcia (art. 17) wobec modeli ML jest trudne; pełny retraining daje teoretyczną gwarancję, przybliżony unlearning – nie.
  Jak użyć: projektuj dane tak, by dało się usunąć rekord i wytrenować wersję od nowa; nie obiecuj „model zapomniał” bez dowodu. Zastrzeżenie: artykuł naukowy, nie wiążąca wykładnia.
- **Dane osobowe w promptach AI – RODO i anonimizacja** (LabDostępności, 2026). https://labdostepnosci.pl/2026/08/03/dane-osobowe-w-promptach/
  Co daje: prompt to nie tylko tekst (także załączniki, metadane, historia); usunięcie nazwiska nie wystarcza; dostawcę i umowę trzeba ocenić.
  Jak użyć: jako checklistę przed wysłaniem realnego polecenia; testuj redakcję na trudnych polskich próbkach. Zastrzeżenie: blog praktyczny, nie źródło prawa.

## B. Dostawcy API: DPA, retencja, zero data retention

- **OpenAI Data Processing Addendum (DPA)** (OpenAI, 2026). https://openai.com/policies/data-processing-addendum/
  Co daje: role (OpenAI jako procesor), instrukcje, podprocesorzy, transfery do EOG przez SCC, zwrot lub usunięcie danych po zakończeniu.
  Jak użyć: przy API OpenAI zapisz endpoint, cel, kategorie danych, retencję i podprocesorów. Zastrzeżenie: DPA nie daje podstawy prawnej ani nie zastępuje informacji dla użytkowników.
- **Data controls in the OpenAI platform** (OpenAI, 2026). https://developers.openai.com/api/docs/guides/your-data
  Co daje: domyślne logi abuse-monitoringu do 30 dni; tryby Modified Abuse Monitoring i Zero Data Retention po zgodzie; ZDR wymusza `store=false`, ale część funkcji nadal trzyma stan aplikacji.
  Jak użyć: sprawdź, czy ZDR obejmuje konkretny endpoint i funkcję; nie zakładaj ZDR z samego faktu „API”. Zastrzeżenie: polityka jednego dostawcy w jednej chwili; umowa wygrywa ze stroną marketingową.
- **API and data retention** (Anthropic, 2026). https://platform.claude.com/docs/en/manage-claude/api-and-data-retention
  Co daje: warianty retencji (w tym ZDR), które funkcje są objęte, a które nie. Jak użyć: jako wzór pytań do dostawcy: endpointy, funkcje, co omija ZDR. Zastrzeżenie: dokumentacja dostawcy, nie gwarancja prawna.

## C. Licencje modeli i wag

- **Apache License 2.0** (Apache Software Foundation, 2004). https://www.apache.org/licenses/LICENSE-2.0
  Co daje: szeroka licencja praw autorskich i wyraźna patentowa; warunki redystrybucji (kopia licencji, oznaczenie zmian, NOTICE, zakaz znaków towarowych).
  Jak użyć: przy publikacji kodu lub wag dołącz LICENSE i NOTICE oraz oznacz zmienione pliki. Zastrzeżenie: nie oczyszcza danych treningowych ani praw osób trzecich.
- **MIT vs Apache 2.0 for model weights** (Open Weight Licenses, b.d.). https://openweightlicenses.com/compare/apache-2-0-vs-mit-for-models
  Co daje: oba teksty milczą o wagach; MIT nie ma wyraźnej licencji patentowej, Apache ma patent i NOTICE. Jak użyć: otwórz LICENSE konkretnej wersji modelu. Zastrzeżenie: zestawienie społecznościowe, nie porada prawna.
- **Llama 3.2 Community License Agreement** (Meta, 2024). https://dev.meta.ai/llama/llama3_2/license
  Co daje: ograniczona licencja na użycie i redystrybucję; próg 700 mln MAU; obowiązki „Built with Llama”, nazw pochodnych, przekazania umowy i Acceptable Use.
  Jak użyć: przy Llama jako baseline lub do fine-tuningu zapisz wersję i spełnij atrybucję; to nie OSI open source. Zastrzeżenie: umowa Meta z polityką użycia; przy publikacji wag przeczytaj całość.
- **Gemma Terms of Use** (Google, 2026). https://gemma.ai/resources/terms/
  Co daje: warunki użycia, modyfikacji i dystrybucji; przy dystrybucji trzeba przekazać warunki i restrykcje z Prohibited Use Policy; Google nie rości praw do outputów.
  Jak użyć: trzymaj kopię warunków i AUP z wersją modelu; sprawdź, czy Twoja wersja podlega tym warunkom (Gemma 4 ma osobną licencję). Zastrzeżenie: to nie standardowa licencja open source; warunki mogą się zmienić.
- **AI Act, art. 53 – obowiązki dostawców GPAI** (UE, 2024). https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-53
  Co daje: polityka zgodności z prawem autorskim, streszczenie danych treningowych, dokumentacja; wyjątek open source nie obejmuje modeli z ryzykiem systemowym. Jak użyć: sprawdź, czy jesteś deployerem czy dostawcą. Zastrzeżenie: role zależą od faktów.

## D. Licencje danych

- **CC BY 4.0** (Creative Commons, 2013). https://creativecommons.org/licenses/by/4.0/legalcode.en
  Co daje: kopiowanie i adaptacja także komercyjnie, pod warunkiem atrybucji, linku do licencji i oznaczenia zmian; bez dodatkowych ograniczeń.
  Jak użyć: stosuj atrybucję TASL (Tytuł, Autor, Źródło, Licencja) w dataset card i README. Zastrzeżenie: nie udziela praw do danych osobowych, wizerunku ani patentów.
- **CC BY-NC-ND 4.0** (Creative Commons, 2013). https://creativecommons.org/licenses/by-nc-nd/4.0/legalcode.en
  Co daje: tylko użycie niekomercyjne i tylko niezmieniona kopia; nie wolno udostępniać utworów zależnych.
  Jak użyć: można na niej trenować eksperymentalnie w domu, ale nie publikuj zmodyfikowanego zbioru ani wag, które go wchłonęły, bez zgody. Zastrzeżenie: „NC” zależy od celu, nie od osoby; ND jest bardzo restrykcyjne.
- **NonCommercial interpretation** (Creative Commons, b.d.). https://wiki.creativecommons.org/NonCommercial_interpretation
  Co daje: NC znaczy „nie przede wszystkim dla korzyści handlowej lub wynagrodzenia”; ocenia się użycie, nie osobę. Jak użyć: uzasadnij niekomercyjność w dokumentacji. Zastrzeżenie: interpretacja CC, nie wiążąca wykładnia sądu.
- **ODC-BY 1.0** (Open Data Commons, b.d.). https://opendatacommons.org/licenses/by/1-0/
  Co daje: licencja na bazę danych (prawa sui generis i strukturę) z atrybucją. Jak użyć: zachowaj URI i notice „Contains information from ... under the ODC Attribution License”. Zastrzeżenie: nie obejmuje treści ani danych osobowych w bazie.

## E. Prawo autorskie, dane syntetyczne i publikacja

- **Copyright and AI, Part 2: Copyrightability** (U.S. Copyright Office, 2025). https://copyright.gov/ai/Copyright-and-Artificial-Intelligence-Part-2-Copyrightability-Report.pdf
  Co daje: czysto AI-owe materiały nie są chronione; same prompty nie wystarczają; ludzka selekcja, układ i modyfikacja mogą być chronione.
  Jak użyć: przy danych syntetycznych nie zakładaj wyłączności; dokumentuj ludzki wkład (taksonomia, dobór, redakcja). Zastrzeżenie: prawo USA; Polska ma własną ustawę i wynik może być inny.
- **Copyright and AI, Part 3: Generative AI Training** (U.S. Copyright Office, 2025). https://copyright.gov/ai/Copyright-and-Artificial-Intelligence-Part-3-Generative-AI-Training-Report-Pre-Publication-Version.pdf
  Co daje: trening to zwykle kopiowanie; fair use ocenia się sprawa po sprawie. Jak użyć: zapisuj pochodzenie i licencję danych. Zastrzeżenie: stanowisko urzędu USA, nie wyrok i nie prawo polskie.
- **Prawa autorskie do wytworów sztucznej inteligencji** (KPMG, 2023). https://kpmg.com/pl/en/blogs/home/posts/2023/03/prawa-autorskie-do-wytworow-sztucznej-inteligencji-blog-prawny.html
  Co daje: polska perspektywa: utwór musi mieć ludzkiego autora i indywidualny charakter. Jak użyć: jako pytanie do prawnika o status danych syntetycznych. Zastrzeżenie: blog kancelarii z 2023; przepisy się zmieniają.

## Checklista prawno-licencyjna
### A. Przed realnymi polskimi poleceniami
- [ ] Czy dane są potrzebne? Najpierw syntetyka albo dane publiczne.
- [ ] Cel i podstawa z art. 6 RODO zapisane zdaniem; użytkownik wie, kto jest administratorem, po co, jak długo i jak usunąć.
- [ ] Minimalizacja i retencja: tylko tekst i etykieta; X/Y/Z dni, potem automatyczne usuwanie.
- [ ] PII zredagowane przed zapisem i wysyłką, test na polskich próbkach; pseudonimizacja ≠ anonimizacja.
- [ ] Prawa osób: dostęp, usunięcie z danych i modelu (retraining?).
- [ ] API: DPA, retencja, ZDR, podprocesorzy, transfer poza EOG.
- [ ] Logi to metadane, nie pełny tekst; klucze API nigdy w logach ani repo; przy wysokim ryzyku DPIA + IOD.
### B. Przed publikacją
- [ ] THIRD_PARTY.md z nazwą, wersją i licencją każdego modelu i zależności.
- [ ] Llama: „Built with Llama”, kopia umowy, nazwa pochodnej, Acceptable Use.
- [ ] Gemma: Terms + Prohibited Use Policy + Notice, bez deklaracji „open source”.
- [ ] Apache-2.0: LICENSE, NOTICE, oznaczenie zmian.
- [ ] Dataset card: źródło, autor, licencja, data, ograniczenia, dane osobowe.
- [ ] NC/ND nie publikowane z wagami; test i demo bez realnych poleceń; historia gitu czysta.
- [ ] README z sekcją prawną: licencja, atrybucje, nota prywatności, kontakt do usunięcia.
- [ ] Wagi: licencja bazowego modelu pozwala na dystrybucję; syntetyka ma pochodzenie i bez twierdzenia o wyłączności.
- [ ] AI Act: rola zapisana; brak deklaracji „anonimowe/zgodne/bezpieczne” bez dowodu.
### C. Pytania do prawnika
1. Czy realne polecenia bez identyfikatorów to dane osobowe? Jaka podstawa i informacja?
2. Czy trening na nich wymaga DPIA?
3. Jak realizować usunięcie: retraining, czyszczenie artefaktów, dokumentacja?
4. Czy publikacja wag z danych NC/ND oraz użycie Llama/Gemma w hobby wymaga zgody?
5. Status projektu (osoba/firma/fundacja) i wynikające obowiązki (RODO, AI Act, podatki)?

## Podsumowanie

1. Realne polskie polecenia to najpewniej dane osobowe: podstawa prawna, informacja, retencja i ścieżka usunięcia – nie tylko „anonimizacja nazwisk”.
2. Pseudonimizacja i redakcja PII zmniejszają ryzyko, ale nie czynią danych anonimowymi; nie ogłaszaj anonimowości bez dowodu.
3. Przy API: DPA, retencja, ZDR i podprocesorzy to warunek wstępny; polityka dostawcy to nie to samo co umowa.
4. Licencje modeli różnią się: Apache/MIT są permisywne, Llama i Gemma mają własne warunki i atrybucję; przy danych NC/ND nie publikuj zmodyfikowanej wersji.
5. Przed publikacją: THIRD_PARTY.md, dataset card, nota prywatności, kontakt do usunięcia danych i lista pytań do prawnika.
Plik: `docs/research/deep/19-privacy-legal-licensing.md`
