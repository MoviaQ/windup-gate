# 07. Bezpieczeństwo i prywatność routingu (pogłębione)

Data: 2026-12-08. Uzupełnia sekcję „Granice zaufania” w `04-routing-small-models.md`.
Linki pochodzą wyłącznie z wyników wyszukiwania; liczby z prac oznaczam „według abstraktu”,
bo czytałem abstrakty i fragmenty, a nie pełne prace.

## Checklista: zanim Gate wyśle cokolwiek do LLM albo wykona narzędzie

### Decyzje projektu (do ustalenia przez Macieja)

1. **Zakres wysyłki**: czy Gate w ogóle wysyła tekst do LLM, do kogo i które pola (`Request.text`, `target_text`, metadane)? Dziś domyślnie nie wysyła (`project-scope` §7).
2. **Warunki dostawcy**: czy trening na danych jest wyłączony, jaka retencja, czy jest zero data retention (ZDR) i które funkcje go omijają. Zapisz to, co obiecuje umowa, nie to, co sugeruje strona marketingowa.
3. **Polityka logów**: co wolno zapisać, na jak długo i kto ma dostęp. Domyślnie metadane, nie treść; treść tylko do debugowania i z krótką retencją.
4. **PII i podstawa prawna**: czy dane mogą zawierać dane osobowe, czy wolno je wysłać (RODO), czy redagować przed wysyłką i co zrobić, gdy redakcja zawiedzie.
5. **Katalog narzędzi**: które narzędzia istnieją, które wykonują akcje nieodwracalne i które wymagają potwierdzenia człowieka.
6. **„Blast radius”**: co najgorszego może zrobić LLM z uprawnieniami, które mu dasz? Jeśli nie umiesz tego opisać jednym zdaniem, nie włączaj narzędzia.
7. **Feedback**: czy oceny użytkowników stają się danymi treningowymi, z jakim filtrem i czy ktoś je audytuje.
8. **Odpowiedzialność**: kto reaguje na incydent (wyciek, błędne wykonanie), jak go wykryć i jak zatrzymać.

### Techniczne zabezpieczenia

1. Waliduj wejście na granicy: typy, długość, schemat (Pydantic); za długie wejście kończy się `fallback`, nie cichym ucięciem.
2. Traktuj tekst użytkownika jako dane, nie instrukcje: osobne delimitery i rola „dane” w prompcie; nigdy nie wstawiaj go do instrukcji systemowej.
3. Wybór narzędzia to nie pozwolenie: allowlista narzędzi i sprawdzenie argumentów przed wykonaniem.
4. Normalizuj argumenty (ścieżki i URL-e rozwiąż, porównaj origin oraz segmenty, fail closed), nie sprawdzaj tylko prefiksu napisu.
5. Zasada najmniejszych uprawnień: krótkotrwałe poświadczenia na zadanie, bez szerokiego tokenu i bez dostępu do całego systemu plików.
6. Akcje nieodwracalne (usunięcie, wysyłka, płatność, merge) zawsze za potwierdzeniem człowieka.
7. Uruchamiaj kod narzędzi w sandboxie (kontener lub microVM), domyślnie bez sieci, z limitem CPU, RAM i czasu.
8. Egress allowlist: tylko znane domeny; to główna blokada eksfiltracji danych.
9. Sekrety: nie w prompcie, nie w logach, nie w środowisku widocznym dla agenta; wstrzykuj je dopiero przy wykonaniu.
10. Waliduj wyjście LLM schematem i dozwolonymi wartościami; nie wykonuj kodu ani poleceń z odpowiedzi.
11. Loguj metadane: ID, trasę, score, wersję modelu, czas, wynik walidacji; treść tylko zredagowaną i z krótką retencją.
12. Redaguj PII przed logiem i wysyłką; redakcja to filtr, nie gwarancja.
13. Monitoruj dryf: rozkład score, udział `fallback`/`other`, języki, długość wejść; próg i alert, zanim zmiana trafi do raportu.
14. Supply chain: safetensors zamiast pickle, pin revision, weryfikacja SHA-256 lub podpisu; nie wczytuj cudzych wag.
15. Limituj zasoby: timeout, maks. tokenów, maks. liczba wywołań narzędzi na żądanie.
16. Utrzymuj regresyjny zestaw ataków (wstrzyknięcia, wybór narzędzia) i uruchamiaj go przed każdym rozszerzeniem Gate.

## Literatura

### 1. OWASP Top 10 for LLM Applications 2025
OWASP Foundation, 2024. Link: https://owasp.org/www-project-top-10-for-large-language-model-applications/
Co daje: katalog dziesięciu klas ryzyka, m.in. prompt injection, ujawnienie informacji, supply chain, zatruwanie danych, złe przetwarzanie wyjścia, excessive agency i wyciek promptu systemowego.
Jak użyć: jako listę nazw ryzyk do przeglądu każdej nowej funkcji Gate.
Zastrzeżenie: to taksonomia praktyków, nie dowód skuteczności zabezpieczeń; nie zastępuje testów.
### 2. Not what you've signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection
K. Greshake, S. Abdelnabi, S. Mishra, C. Endres, T. Holz, M. Fritz, AISec '23 (ACM), arXiv 2302.12173. Link: https://arxiv.org/abs/2302.12173
Co daje: nazywa i demonstruje indirect prompt injection: instrukcje ukryte w treści, którą model czyta (strona, mail, komentarz w kodzie).
Jak użyć: traktuj każdy `target_text` i każdy wynik narzędzia jako niezaufane; oddziel dane od instrukcji.
Zastrzeżenie: demonstracje są jakościowe (Bing Chat, własne aplikacje), bez wskaźników skuteczności; to nie benchmark.
### 3. Ignore Previous Prompt: Attack Techniques For Language Models
F. Perez, I. Ribeiro, 2022 (NeurIPS ML Safety Workshop), arXiv 2211.09527. Link: https://arxiv.org/abs/2211.09527
Co daje: framework PromptInject i dwa cele ataku: goal hijacking oraz prompt leaking (wyciągnięcie promptu aplikacji).
Jak użyć: nie traktuj promptu systemowego jako sekretu; nie wkładaj do niego kluczy ani reguł, których ujawnienie jest szkodą, i testuj własne prompty tym podejściem.
Zastrzeżenie: eksperymenty na GPT-3 z 2022; nowsze modele są odporniejsze na proste wersje, ale nie na wszystkie.
### 4. InjecAgent: Benchmarking Indirect Prompt Injections in Tool-Integrated LLM Agents
Q. Zhan, Z. Liang, Z. Ying, D. Kang, Findings of ACL 2024. Link: https://arxiv.org/abs/2403.02691
Co daje: 1054 przypadki testowe, 17 narzędzi użytkownika i 62 narzędzia atakujące; celem jest bezpośrednia szkoda lub kradzież danych.
Jak użyć: jako wzór własnego zestawu regresyjnego, gdy Gate dostanie narzędzia; mierz, czy agent wykonuje wstrzykniętą akcję.
Zastrzeżenie: według abstraktu ReAct-prompted GPT-4 był podatny w 24% przypadków; to wynik konkretnych modeli i promptów, nie stała dla wszystkich agentów.
### 5. Prompt Injection Attack to Tool Selection in LLM Agents (ToolHijacker)
J. Shi, Z. Yuan, G. Tie, P. Zhou, N. Z. Gong, L. Sun, NDSS 2026, arXiv 2504.19793. Link: https://arxiv.org/abs/2504.19793
Co daje: atak na krok wyboru narzędzia: złośliwy dokument narzędzia trafia do biblioteki i wymusza wybór narzędzia atakującego dla wybranej intencji.
Jak użyć: nie zakładaj, że LLM wybierze narzędzie „rozsądnie”; trzymaj katalog narzędzi pod kontrolą wersji i allowlistą, a wybór traktuj jako niezaufaną sugestię.
Zastrzeżenie: badane zabezpieczenia (StruQ, SecAlign, detektory) autorzy oceniają jako niewystarczające; wyniki dotyczą ich modeli i benchmarków.
### 6. Presidio
Microsoft, obecnie Data Privacy Stack (MIT). Link: https://github.com/microsoft/presidio
Co daje: biblioteka do wykrywania i anonimizacji PII w tekście, obrazach i danych strukturalnych; anonimizator ma operatory replace, redact, hash, mask i encrypt.
Jak użyć: jako warstwa redakcji przed zapisem logu lub wysyłką; dodaj własne recognizery dla polskich danych i testuj na trudnych próbkach.
Zastrzeżenie: twórcy wprost piszą, że automatyczna detekcja nie znajduje wszystkiego; nie traktuj jej jako gwarancji prywatności.
### 7. Data controls in the OpenAI platform
OpenAI (dokumentacja). Link: https://developers.openai.com/api/docs/guides/your-data
Co daje: opis, co dostawca robi z danymi API: domyślnie brak treningu na danych biznesowych, logi abuse-monitoringu do 30 dni, tryby Modified Abuse Monitoring i Zero Data Retention oraz funkcje, które trzymają stan mimo ZDR.
Jak użyć: jako wzór pytań do każdego dostawcy: czy trenuje, jak długo trzyma, czy ZDR obejmuje używany endpoint i co omija ZDR.
Zastrzeżenie: to warunki jednego dostawcy w jednej chwili; nie przenoś ich na innych bez sprawdzenia umowy.
### 8. PRIPEL: Privacy-Preserving Event Log Publishing Including Contextual Information
arXiv 2006.12856, 2020. Link: https://arxiv.org/html/2006.12856v1
Co daje: pokazuje, jak publikować logi zdarzeń z różnicową prywatnością (differential privacy), zachowując część użyteczności dla analizy.
Jak użyć: jako uzasadnienie, że log z danymi osobowymi to artefakt wymagający polityki, a nie surowy plik; przy Gate wystarczy pseudonimizacja i minimalizacja, DP dopiero przy publikacji statystyk.
Zastrzeżenie: to proces mining, nie logi aplikacji LLM; przeniesienie mechanizmów jest analogią.
### 9. Detecting drift in production applications
AWS Prescriptive Guidance. Link: https://docs.aws.amazon.com/prescriptive-guidance/latest/gen-ai-lifecycle-operational-excellence/prod-monitoring-drift.html
Co daje: praktyczny podział dryfu (data vs concept) i warstwowy monitoring: statystyki na embeddingach promptów, testy dystansu (np. Wasserstein), alerty progowe.
Jak użyć: zacznij od tanich metryk, które Gate już widzi: rozkład score, udział fallback/other, język, długość; embeddingi dopiero przy wersji z modelem wektorowym.
Zastrzeżenie: poradnik dostawcy, nie recenzowana praca; KS-test bywa słaby dla wielowymiarowych embeddingów.
### 10. The Protection of Information in Computer Systems
J. H. Saltzer, M. D. Schroeder, Proceedings of the IEEE, 1975. Link: https://web.mit.edu/saltzer/www/publications/protection/Basic.html
Co daje: osiem zasad bezpiecznego projektu, m.in. least privilege, fail-safe defaults, complete mediation i separation of privilege.
Jak użyć: jako uzasadnienie dla narzędzi Gate: domyślnie brak dostępu, każde wywołanie sprawdzane, minimalne uprawnienia na jedną akcję.
Zastrzeżenie: klasyka sprzed LLM; mówi jak projektować mechanizm, nie czy konkretny model jest bezpieczny.
### 11. Practical Security Guidance for Sandboxing Agentic Workflows and Managing Execution Risk
NVIDIA Technical Blog, 2026. Link: https://developer.nvidia.com/blog/practical-security-guidance-for-sandboxing-agentic-workflows-and-managing-execution-risk/
Co daje: konkretne kontrole: egress, blokada zapisu poza workspace i w plikach konfiguracyjnych, wstrzykiwanie sekretów przy wykonaniu, sandbox całego IDE i procesów potomnych, izolacja jądra przez VM.
Jak użyć: jako listę wymagań dla wykonawcy narzędzi, zanim Gate dostanie shell lub wykonywanie kodu.
Zastrzeżenie: poradnik dostawcy narzędzi, zakłada agenta z realnym dostępem do systemu, czego Gate dziś nie ma.
### 12. Pickle Scanning
Hugging Face (dokumentacja Hub). Link: https://huggingface.co/docs/hub/security-pickle
Co daje: wyjaśnia, że pickle (domyślny format PyTorch `.pt`/`.bin`) wykonuje kod przy wczytaniu przez opcodes GLOBAL/REDUCE, i opisuje skanowanie plików na Hubie oraz zalecenia: zaufany autor, podpisane commity, `from_tf`/`from_flax`, safetensors.
Jak użyć: w Gate nie wczytuj cudzych pickle; jeśli musisz, skanuj (picklescan) i traktuj „czysto” jako brak oczywistego zagrożenia, nie gwarancję.
Zastrzeżenie: skaner rozpoznaje wzorce i da się go obejść.
### 13. Safetensors audited as really safe and becoming the default
Hugging Face, 2023. Link: https://huggingface.co/blog/safetensors-security-audit
Co daje: wynik audytu Trail of Bits: brak krytycznej luki prowadzącej do wykonania kodu; format to nagłówek JSON i surowe tensory.
Jak użyć: preferuj safetensors dla wag; w `torch.load` trzymaj `weights_only=True` i nie wyłączaj go dla plików, których nie stworzyłeś.
Zastrzeżenie: audyt nie dowodzi braku wszystkich błędów; safetensors chroni przed wykonaniem kodu, nie przed złym modelem (backdoor zostaje).
### 14. PoisonBench: Assessing Language Model Vulnerability to Poisoned Preference Data
T. Fu, M. Sharma, P. Torr, S. B. Cohen, D. Krueger, F. Barez, ICML 2025 (PMLR). Link: https://proceedings.mlr.press/v267/fu25e.html
Co daje: benchmark zatruwania danych preferencji: dwa typy ataków, osiem scenariuszy i według abstraktu 22 popularne modele; efekt rośnie log-liniowo z udziałem zatrutych danych i generalizuje na triggery spoza zatrucia.
Jak użyć: jeśli Gate zbiera oceny użytkownika do treningu, traktuj feedback jak niezaufane dane: filtruj, audytuj próbki i nie trenuj na surowym sygnale.
Zastrzeżenie: dotyczy uczenia preferencji dużych modeli, nie małego klasyfikatora TF-IDF; przeniesienie wniosku jest hipotezą.

## Podsumowanie

- Pierwsza linia obrony to decyzje: co wysyłamy, co logujemy i co wolno narzędziu zrobić.
- Prompt injection jest nierozwiązany: OWASP, Greshake i ToolHijacker pokazują, że dane mogą sterować wyborem narzędzia.
- Prywatność: redakcja PII i minimalne logi, a retencję u dostawcy trzeba sprawdzić w umowie.
- Supply chain: safetensors, pin revision i hash; cudzy pickle to wykonanie cudzego kodu.
- Monitoring dryfu i regresyjny zestaw ataków domykają pętlę po każdym rozszerzeniu Gate.

Plik: `docs/research/deep/07-safety-privacy.md`
