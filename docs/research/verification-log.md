# Log weryfikacji draftów

Data: 2026-12-08. Każdy draft subagenta jest sprawdzany przeze mnie zanim trafi do
dokumentu końcowego. Tu zapisuję, co faktycznie sprawdzono, a czego nie.

## 05-routing-economics-deep.md

- [x] Wszystkie 15 linków rozwiązuje się (HTTP 200, curl z 2026-12-08).
- [x] Tytuły stron zgadzają się z pozycjami w drafcie (arXiv/DOI/JOSS/ACL/ICLR).
- [x] PDF-y sprawdzone przez `pdftotext`: tytuły i autorzy zgodni.
- [ ] Liczby oznaczane „według abstraktu” nie były konfrontowane z pełnymi pracami.
- [ ] Wnioski eksperymentalne nie były jeszcze przenoszone do plików końcowych.

## 07-safety-privacy-deep.md

- [x] 14 linków sprawdzonych: 13 tytułów zgodnych; Presidio FAQ zwracało 404.
- [x] Poprawione: Presidio → https://github.com/microsoft/presidio,
      OWASP → https://owasp.org/www-project-top-10-for-large-language-model-applications/
      (poprzedni link prowadził do archiwum, nie do Top 10).
- [x] Po poprawkach wszystkie linki rozwiązują się i mają pasujący tytuł.
- [ ] Liczby „według abstraktu” (np. 24% InjecAgent) nie były konfrontowane z pełną pracą.
- [ ] Checklista nie była jeszcze przenoszona do dokumentu końcowego.

## 02-intent-oos-multilabel-deep.md

- [x] 24 linki sprawdzone: 22 rozwiązują się z pasującym tytułem/treścią.
- [x] PDF-y sprawdzone przez `pdftotext` (13/13 HTTP 200, tytuły zgodne).
- [ ] 2 linki nie dały się zweryfikować treściowo z powodu bot challenge:
      https://dl.acm.org/doi/10.1145/3680286 oraz Springer 10.1007/s44336-025-00029-6.
      URL-e istnieją, ale nie potwierdzono treści.
- [ ] Liczby „według abstraktu” nie były konfrontowane z pełnymi pracami.
- [ ] Sekcje nie były jeszcze scalane z dokumentem końcowym.

## 01-selective-conformal-deep.md

- [x] 19 linków sprawdzonych: 15 tytułów zgodnych lub PDF-y odczytane.
- [x] JMLR 21-0048 i ACCV2022 PDF sprawdzone przez `pdftotext`: tytuły zgodne.
- [ ] Project Euclid PDF: HTTP 200, ale `pdftotext` nie odczytał treści; link istnieje,
      treści nie potwierdzono.
- [ ] Sagepub (Kaiser & Herzog): bot challenge, treści nie potwierdzono.
- [x] Sprawdzone własne obliczenie z draftu: Beta(136,15) dla n=150, α=0,1 →
      średnia 0,9007, SD 0,0243 (zgodne).
- [ ] Liczby „według abstraktu” nie były konfrontowane z pełnymi pracami.
- [ ] Nie scalono z dokumentem końcowym.

## 06-evaluation-stats-deep.md

- [x] 21 linków sprawdzonych: 17 potwierdzonych tytułem albo PDF-em.
- [x] PDF-y Diettericha, Agrestiego–Coulla, Noseka, Raschki, Cawleya i EMA
      odczytane przez `pdftotext`, tytuły zgodne.
- [x] Poprawiono końcową kropkę w URL-u PMC4974794 (powodowała 404).
- [ ] Efron & Tibshirani PDF: HTTP 200, ale `pdftotext` nic nie zwrócił.
- [ ] 2 linki Sagepub: bot challenge; treści nie potwierdzono.
- [ ] McGill checklist i PubMed: HTTP 200/203, ale bez czytelnego tytułu HTML.
- [ ] Liczby „według abstraktu” nie były konfrontowane z pełnymi pracami.

## 04-language-id-deep.md

- [x] 16 linków sprawdzonych; PDF-y (Vatanen, Mateju, CLD3) odczytane przez
      `pdftotext`, tytuły zgodne.
- [x] Poprawione: UDHR `http://www.unicode.org/udhr/d/` → `https://www.unicode.org/udhr/`
      (stary link 404).
- [x] Poprawione: fastText LID wskazywał 1802.06893 („Learning Word Vectors for
      157 Languages”, inna praca) → dokumentacja lid.176 + paper klasyfikatora
      1607.01759.
- [ ] Nie scalono z dokumentem końcowym.

## 09-multiturn-context-deep.md

- [x] 17 linków sprawdzonych: 11 PDF-ów odczytanych przez `pdftotext` z pasującym
      tytułem, pozostałe strony mają pasujące tytuły HTML.
- [ ] Liczby „według abstraktu” nie były konfrontowane z pełnymi pracami.
- [ ] Nie scalono z dokumentem końcowym.

## 03-polish-nlp-deep.md

- [x] 29 linków sprawdzonych: 26 potwierdzonych tytułem albo PDF-em.
- [x] Poprawione: usunięto końcowe kropki z URL-i (pl_alpaca, Snowball), które
      psuły link.
- [x] Poprawione: link do `speakleash-instruct-creator` zwracał 404 nawet bez
      kropki; usunięto link i oznaczono, że repo nie jest obecnie dostępne.
- [ ] PDF-y PL-MTEB, RANLP i AESPen nie były odczytywane przez `pdftotext`
      w tej rundzie (linki HTTP 200).
- [ ] Licencje i liczby „według karty/strony” nie były konfrontowane ze źródłami
      pierwotnymi.
- [ ] Nie scalono z dokumentem końcowym.

## 11-cost-energy-deep.md

- [x] 11 linków sprawdzonych: 10 potwierdzonych tytułem albo PDF-em.
- [x] Rillor PDF odczytany przez `pdftotext`: tytuł zgodny.
- [ ] Springer (I/O for LLM inference): bot challenge, treści nie potwierdzono.
- [ ] Liczby „według źródła” nie były mierzone na naszym laptopie.
- [ ] Nie scalono z dokumentem końcowym.

## 08-annotation-taxonomy-deep.md

- [x] 23 linki sprawdzone: 18 potwierdzonych tytułem albo PDF-em.
- [x] Poprawione: końcowy przecinek w URL-u Sagepub.
- [x] Poprawione: linki Elsevier (jclinepi) zamienione na DOI w nawiasach
      ostrych, bo oryginalne URL-e z nawiasami łamały się przy kopiowaniu.
- [ ] 5 stron z bot challenge (AI Magazine, Sagepub, PDF Krippendorffa,
      DOI Elsevier x2): URL-e istnieją, treści nie potwierdzono.
- [ ] Liczby „według abstraktu” nie były konfrontowane z pełnymi pracami.
- [ ] Nie scalono z dokumentem końcowym.

## 14-model-families-small-data-deep.md

- [x] 22 linki sprawdzone: wszystkie rozwiązują się; tytuły zgodne tam, gdzie
      strona je zwróciła.
- [x] PDF-y (Forman, Dopierre, Aina, Chen, Henning, Settles, Ng–Jordan)
      odczytane przez `pdftotext`, tytuły zgodne.
- [ ] 5 stron z bot challenge (TACL x2, ACM, ScienceDirect, Springer):
      URL-e istnieją, treści nie potwierdzono.
- [ ] Liczby „według abstraktu” nie były konfrontowane z pełnymi pracami.
- [ ] Nie scalono z dokumentem końcowym.

## 13-decision-theory-confidence-deep.md

- [x] 14/14 linków rozwiązuje się z pasującym tytułem (Springer: bot challenge,
      URL istnieje).
- [x] Wzór EU i warunek odroczenia są spójne z plikiem 01 (risk-coverage,
      koszt odrzucenia).
- [ ] H1 w 00 jeszcze nie odwołuje się wprost do EU/VOI (do uzupełnienia przy scalaniu).
- [ ] Nie scalono z dokumentem końcowym.

## 10-engineering-deployment-deep.md

- [x] 20 linków sprawdzonych: 18 potwierdzonych tytułem albo PDF-em.
- [ ] 2 strony z bot challenge (Real Python, DOI AAAI): URL-e istnieją,
      treści nie potwierdzono.
- [ ] Liczby „według źródła” nie były mierzone na naszym laptopie.
- [ ] Nie scalono z dokumentem końcowym.

## 12-robustness-adversarial-deep.md

- [x] 14/14 linków sprawdzonych; PDF-y odczytane przez `pdftotext`, tytuły zgodne.
- [ ] Liczby „według abstraktu/tekstu” nie były konfrontowane z pełnymi pracami.
- [ ] Nie scalono z dokumentem końcowym.

## 17-prompting-vs-finetuning-deep.md

- [x] 18 linków sprawdzonych: 17 potwierdzonych tytułem; arXiv 2608.08869 miał
      inny tytuł niż w drafcie i został poprawiony.
- [ ] IEEE DOI (MSR 2025) zwróciło HTTP 202 bez tytułu; treści nie potwierdzono.
- [ ] Liczby „według abstraktu” nie były konfrontowane z pełnymi pracami.
- [ ] Nie scalono z dokumentem końcowym.

## 18-human-eval-judge-deep.md

- [x] 16/16 linków rozwiązuje się z pasującym tytułem albo PDF-em.
- [ ] Liczby „według abstraktu/tekstu” nie były konfrontowane z pełnymi pracami.
- [ ] Protokół H1 nie był jeszcze przenoszony do dokumentu końcowego.

## 15-crosslingual-polish-deep.md

- [x] 19 linków sprawdzonych: 18 potwierdzonych tytułem albo PDF-em.
- [x] Poprawione: link scispace (403) → arXiv 2005.00633 (From Zero to Hero,
      Lauscher i in.).
- [ ] Liczby „według abstraktu/tabeli” nie były konfrontowane z pełnymi pracami.
- [ ] Nie scalono z dokumentem końcowym.

## 16-synthetic-data-annotation-deep.md

- [x] 19 linków sprawdzonych: 16 potwierdzonych tytułem; brak zerwanych.
- [ ] 3 strony z bot challenge / brakiem tytułu (PNAS, Sagepub, IEEE DOI):
      URL-e istnieją, treści nie potwierdzono.
- [ ] Liczby „według abstraktu” nie były konfrontowane z pełnymi pracami.
- [ ] Nie scalono z dokumentem końcowym.

## 19-privacy-legal-licensing.md

- [x] 24 linki sprawdzone: wszystkie rozwiązują się (HTTP 200); PDF-y prawne
      i dokumenty KE/UODO istnieją.
- [ ] Treści dokumentów prawnych nie były czytane w całości; to research, nie
      porada prawna.
- [ ] Nie scalono z dokumentem końcowym.

## Stan końcowy (2026-12-08)

- 19 draftów, wszystkie przeniesione do `docs/research/deep/` (nazwy bez sufiksu
  `-deep`). Ten log zachowuje nazwy robocze z momentu weryfikacji.
- Każdy link sprawdzony co najmniej pod kątem HTTP i tytułu; strony z bot
  challenge oznaczono jako niepotwierdzone treściowo.
- Nie weryfikowano pełnych tekstów prac ani liczb oznaczonych „według abstraktu”.

## Fala 5 (2026-12-09)

Uruchomiona po decyzji o dalszym researchu; pliki trafiają bezpośrednio do `deep/`.
Po korekcie użytkownika (cel projektu = odjąć pracę dużemu LLM-owi) temat `20`
(fairness) pozostaje poboczny bez realnych danych. Temat `23` nie jest celem
projektu, ale służy wyborowi lokalnego modelu do baseline'u H1, więc zostaje jako
wsparcie pomiaru.

### 21-explainability-contestability.md

- [x] 21 URL-i sprawdzonych: wszystkie rozwiązują się; PDF-y i tytuły zgodne
      tam, gdzie treść była dostępna.
- [ ] 4 strony z bot challenge (Oxford, ACM x3, ICO): URL-e istnieją, treści
      nie potwierdzono.
- [ ] Liczby „według abstraktu” nie były konfrontowane z pełnymi pracami.
- [ ] Nie włączono do 00-synthesis (temat pomocniczy, nie rdzeń).

### 25-human-ai-deferral.md

- [x] 18 URL-i sprawdzonych: wszystkie rozwiązują się; tytuły zgodne tam, gdzie
      strona je zwróciła.
- [ ] 4 strony z bot challenge (ACM, QJE, Wiley, Springer x2): URL-e istnieją,
      treści nie potwierdzono.
- [ ] Liczby „według abstraktu” nie były konfrontowane z pełnymi pracami.
- [ ] Nie włączono do 00-synthesis (opcjonalny kierunek „deferral do człowieka”).

### 20-fairness-bias.md

- [x] 12 URL-i sprawdzonych: wszystkie rozwiązują się; PDF-y odczytane.
- [ ] 4 strony z bot challenge (ACM x3, Benjamins, ScienceDirect): treści
      nie potwierdzono.
- [ ] Oznaczone jako poboczne wobec celu (brak realnych danych o grupach).

### 22-fallback-ux.md

- [x] 12 URL-i sprawdzonych: wszystkie rozwiązują się; PDF-y (PARADISE, SUS,
      clarify, VOI) odczytane.
- [ ] 6 stron z bot challenge / HTTP 202 (ACM x4, Sagepub x2, IEEE): treści
      nie potwierdzono.
- [ ] Protokół UX nie był jeszcze włączony do H1.

### 24-retrieval-routing.md

- [x] 20 URL-i sprawdzonych: wszystkie rozwiązują się; tytuły i PDF-y zgodne.
- [ ] 3 strony z bot challenge (ACM x2, Springer): treści nie potwierdzono.
- [ ] Rekomendacje WG-012 nie były jeszcze wdrażane.

### 26-causal-measurement.md

- [x] 15 URL-i sprawdzonych: wszystkie rozwiązują się; PDF-y zgodne.
- [ ] 5 stron z bot challenge (ACM x3, INFORMS): treści nie potwierdzono.
- [ ] Protokół przyczynowy nie był jeszcze włączony do H1.

### 23-polish-llm-eval.md

- [x] 24 URL-i sprawdzonych: wszystkie rozwiązują się; tytuły i PDF-y zgodne.
- [ ] Liczby „według abstraktu/strony” nie były konfrontowane ze źródłami.
- [ ] Shortlista modeli (Bielik 4.5B, PLLuM 12B, Qwen2.5-7B) nie była testowana
      na naszym sprzęcie.
- [ ] Służy wyborowi baseline'u H1, nie jest celem projektu.

## Fala 6 (2026-12-09): MCP i warstwa narzędzi

Uruchomiona po doprecyzowaniu wizji: Gate jako callowalna warstwa specjalistów
(MCP albo bramka) dla dużego modelu/agenta, nie tylko klasyfikator przed promptem.

### 32-agent-tool-eval.md

- [x] 20/20 linków rozwiązuje się z pasującym tytułem albo PDF-em.
- [ ] Liczby „według abstraktu” nie były konfrontowane z pełnymi pracami.
- [ ] Protokół Gate-as-tool nie był jeszcze wdrażany.

### 27-mcp-design.md

- [x] 24/24 linków rozwiązuje się z pasującym tytułem.
- [ ] 2 strony z bot challenge (ACM DOI x2): URL-e istnieją, treści nie potwierdzono.
- [ ] Proponowany zestaw narzędzi MCP nie był implementowany.
- [ ] Liczby „według abstraktu/strony” nie były konfrontowane ze źródłami.

### 29-code-search.md

- [x] 19/19 linków rozwiązuje się z pasującym tytułem albo PDF-em.
- [ ] Liczby „według abstraktu” nie były konfrontowane z pełnymi pracami.
- [ ] Narzędzie `search_code` nie było jeszcze prototypowane.

### 31-language-id-as-tool.md

- [x] 12 URL-i sprawdzonych: 11 potwierdzonych tytułem; link do ada.cx jest
      za Cloudflare (HTTP 403), treści nie potwierdzono.
- [ ] Eksperyment A–E (czy etykieta języka pomaga LLM) nie był uruchamiany.
- [ ] Liczby „według abstraktu” nie były konfrontowane z pełnymi pracami.

### 30-token-economics.md

- [x] 13 URL-i sprawdzonych: 12 potwierdzonych tytułem albo PDF-em.
- [ ] 1 strona z bot challenge (ACM): treści nie potwierdzono.
- [ ] Księga kosztów nie była jeszcze zastosowana do naszych pomiarów.
- [ ] Liczby „według abstraktu” nie były konfrontowane z pełnymi pracami.

### 28-agentic-tool-use.md

- [x] 19 URL-i sprawdzonych: wszystkie rozwiązują się; tytuły zgodne.
- [ ] 2 strony z bot challenge (ACM, SSRN): treści nie potwierdzono.
- [ ] Rekomendacja trybu A/B nie była testowana w Gate.
- [ ] Liczby „według abstraktu” nie były konfrontowane z pełnymi pracami.
