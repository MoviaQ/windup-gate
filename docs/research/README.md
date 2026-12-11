# Research o kierunku WindUp Gate

Data: 2026-12-08, korekta celu 2026-12-09. Ten katalog to przegląd literatury
i wniosków dla projektu, nie zobowiązanie do wdrożenia. Status zadań pozostaje
w [KANBAN.md](../../KANBAN.md).

## Cel projektu (przyjęty w tym researchu)

WindUp Gate to **warstwa dyspozycji przed dużym LLM**: zanim powstanie właściwy
prompt do dużego modelu, Gate rozpoznaje zadanie i przekazuje część pracy
wyspecjalizowanym, tanim komponentom (**specjalistom**), żeby zaoszczędzić tokeny,
czas i pieniądze przy zachowanej jakości. Specjalista może wykonać zadanie
lokalnie, przygotować kontekst albo wskazać wykonawcę; Gate może też oddać sprawę
dalej. Specjaliści są osobnymi projektami (np. `windup-language-recog`,
wyszukiwanie plików), a Gate definiuje decyzję i kontrakt.

Gate może działać w dwóch trybach: jako **bramka** (harness przechwytuje pracę
przed wysłaniem promptu) albo jako **warstwa narzędzi/MCP**, którą duży model lub
agent wywołuje w trakcie pracy (np. `search_code`, `detect_language`). To ta sama
decyzja i ten sam kontrakt specjalisty, różny sposób wywołania.

Pełne rozwinięcie, model wartości i H1: [00-synthesis.md](00-synthesis.md).

## Po co ten research

Pytania:

1. Czy hipoteza „odjąć pracę LLM-owi przez specjalistów” ma oparcie w literaturze?
2. Jak mierzyć oszczędność i jakość, żeby nie oszukiwać samych siebie?
3. Co już wynika z obecnych danych i gdzie są dziury (OOS, wiele etykiet, LID)?

## Jak czytać

- **Najpierw** [00-synthesis.md](00-synthesis.md): cel, model wartości, H1,
  wnioski, priorytety, decyzje.
- **Potem** plik tematyczny zależnie od decyzji (tabela niżej).
- **W głąb** wchodź tylko po [`deep/`](deep/): jeden temat na plik.

### Które pogłębienia obsługują który element celu

| Element celu | Pliki deep |
|---|---|
| Decyzja przyjąć/odstąpić, progi, risk | [deep/01](deep/01-selective-conformal.md) |
| Co Gate może odjąć: znane, nieznane, wiele intencji | [deep/02](deep/02-intent-oos-multilabel.md) |
| Pierwszy specjalista: język | [deep/04](deep/04-language-id.md) |
| Ekonomika offloadu, kaskady, koszt routera | [deep/05](deep/05-routing-economics.md) |
| Pomiar oszczędności przy małych próbkach | [deep/06](deep/06-evaluation-stats.md), [deep/26](deep/26-causal-measurement.md) |
| Gate musi być tani: start, pamięć, serwowanie | [deep/10](deep/10-engineering-deployment.md), [deep/11](deep/11-cost-energy.md) |
| Kiedy oddać pracę: użyteczność, VOI | [deep/13](deep/13-decision-theory-confidence.md) |
| Jak mierzyć LLM baseline i jakość odpowiedzi | [deep/17](deep/17-prompting-vs-finetuning.md), [deep/18](deep/18-human-eval-judge.md), [deep/23](deep/23-polish-llm-eval.md) |
| Co pokazać użytkownikowi przy fallbacku | [deep/22](deep/22-fallback-ux.md) |
| MCP / tool surface i tryb wywołania (agent vs harness) | [deep/27](deep/27-mcp-design.md), [deep/28](deep/28-agentic-tool-use.md), [deep/32](deep/32-agent-tool-eval.md) |
| Wyszukiwanie plików z kodem jako specjalista | [deep/29](deep/29-code-search.md) |
| Czy narzędzie naprawdę oszczędza tokeny | [deep/30](deep/30-token-economics.md) |
| Czy detektor języka jest wart swojego kosztu | [deep/31](deep/31-language-id-as-tool.md) |
| Dispatch do specjalistów przez retrieval | [deep/24](deep/24-retrieval-routing.md) |
| Jakiego modelu użyć dla specjalisty | [deep/14](deep/14-model-families-small-data.md) |
| Odporność specjalisty i wejścia | [deep/12](deep/12-robustness-adversarial.md) |
| Historia rozmowy | [deep/09](deep/09-multiturn-context.md) |
| Dane: adnotacja, syntetyka, polskie zasoby, transfer | [deep/08](deep/08-annotation-taxonomy.md), [deep/16](deep/16-synthetic-data-annotation.md), [deep/03](deep/03-polish-nlp.md), [deep/15](deep/15-crosslingual-polish.md) |
| Zaufanie, prawo, licencje, wyjaśnialność | [deep/07](deep/07-safety-privacy.md), [deep/19](deep/19-privacy-legal-licensing.md), [deep/21](deep/21-explainability-contestability.md) |
| Deferral do człowieka (opcjonalny kierunek) | [deep/25](deep/25-human-ai-deferral.md) |
| Sprawiedliwość (poboczne bez realnych danych) | [deep/20](deep/20-fairness-bias.md) |

## Pliki podstawowe

| Plik | Zakres |
|---|---|
| [00-synthesis.md](00-synthesis.md) | Cel, model wartości, H1, wnioski, priorytety, decyzje |
| [01-selective-prediction.md](01-selective-prediction.md) | Abstencja, krzywa ryzyko/pokrycie, conformal, learning to defer |
| [02-calibration-uncertainty.md](02-calibration-uncertainty.md) | Kalibracja, proper scoring rules, niepewność, OOD |
| [03-intent-data-evaluation.md](03-intent-data-evaluation.md) | Benchmarki intencji, unknown intent, wiele etykiet, dane i statystyka |
| [04-routing-small-models.md](04-routing-small-models.md) | Routing LLM, kaskady, małe modele, dystylacja |
| [05-tools-multilingual-polish.md](05-tools-multilingual-polish.md) | Selekcja narzędzi, wielojęzyczność, zasoby polskie |
| [06-reading-list.md](06-reading-list.md) | Kolejność czytania zależnie od decyzji |
| [07-specialist-catalog.md](07-specialist-catalog.md) | Katalog specjalistów/narzędzi dla Gate z priorytetami, kontraktem i kryteriami dodawania |

## Deep dives

| Plik | Co zawiera |
|---|---|
| [deep/01-selective-conformal.md](deep/01-selective-conformal.md) | Risk-coverage, AURC/AUGRC, conformal, CV+/jackknife+, ACI, SCOD, selektywna kalibracja, koszt abstencji |
| [deep/02-intent-oos-multilabel.md](deep/02-intent-oos-multilabel.md) | OOS, nieznane intencje, open intent discovery, few-shot, multi-intent, polskie zbiory intencji, metryki |
| [deep/03-polish-nlp.md](deep/03-polish-nlp.md) | KLEJ, LEPISZCZE, PL-MTEB, PIRB, PolEval, HerBERT, RoBERTa, Stella, Bielik, PLLuM, MASSIVE, Leyzer, DiaBiz, WildChat PL, Morfeusz, spaCy, Stempel |
| [deep/04-language-id.md](deep/04-language-id.md) | fastText, GlotLID, OpenLID, CLD3, langid.py, lingua, FLORES, UDHR, Tatoeba, WiLI, krótkie teksty, code-switching, metryki i projekt raportu |
| [deep/05-routing-economics.md](deep/05-routing-economics.md) | RouterBench, AutoMix, kaskady, break-even, ekonomika kosztu, SLM, kwantyzacja, energia, metryki |
| [deep/06-evaluation-stats.md](deep/06-evaluation-stats.md) | McNemar, Wilson/Clopper–Pearson, bootstrap, nested CV, Holm, MDE, non-inferiority/TOST, pre-registration, leakage, kontaminacja, kappa/alpha |
| [deep/07-safety-privacy.md](deep/07-safety-privacy.md) | OWASP LLM Top 10, prompt injection, ataki na wybór narzędzi, PII, retencja, sandbox, supply chain, poisoning; checklista |
| [deep/08-annotation-taxonomy.md](deep/08-annotation-taxonomy.md) | Guidelines, card sorting, IAA, adjudykacja, MACE, cleanlab, Snorkel, active learning, DVC, data statements; `curated-v2` krok po kroku |
| [deep/09-multiturn-context.md](deep/09-multiturn-context.md) | Reprezentacje historii, benchmarki wieloturowe, coreferencja/rewrite, pułapki ewaluacji, prywatność |
| [deep/10-engineering-deployment.md](deep/10-engineering-deployment.md) | joblib/pickle, ONNX, kwantyzacja, hashing, start procesu, lazy imports, FastAPI lifecycle, workerzy, cache, observability, uv/offline |
| [deep/11-cost-energy.md](deep/11-cost-energy.md) | Tokeny, wall clock vs CPU, MLPerf, powermetrics, CodeCarbon, Electricity Maps, break-even API vs lokalnie, continuous batching; protokół pomiaru |
| [deep/12-robustness-adversarial.md](deep/12-robustness-adversarial.md) | CheckList, contrast sets, TextAttack, ataki na tokeny, obfuskacja Unicode, PL-Guard, diakrytyki, shortcut learning, covariate shift, kontrfaktyki, code-switching; macierz testów |
| [deep/13-decision-theory-confidence.md](deep/13-decision-theory-confidence.md) | H1 jako oczekiwana użyteczność, VOI, cost-sensitive learning, decision calibration, cascade deferral, UCCI; P(True), self-consistency, semantic entropy, confidence tokens, conformal LM |
| [deep/14-model-families-small-data.md](deep/14-model-families-small-data.md) | Macierz metod, klasyczne rodziny i Bayes, embeddingi/prototypy/SetFit/transformery, augmentacja, self-training, active learning, selekcja cech, metryki |
| [deep/15-crosslingual-polish.md](deep/15-crosslingual-polish.md) | Transfer polski ↔ angielski, MASSIVE, XLM-R, polskie encodery, tokenizer tax, code-switching, metryki per język |
| [deep/16-synthetic-data-annotation.md](deep/16-synthetic-data-annotation.md) | Self-Instruct, limity syntetyki, LLM jako adnotator, model collapse, deduplikacja, kontaminacja, Vendi, DataComp-LM, cleanlab, Snorkel, Croissant; audyt `curated-v2` |
| [deep/17-prompting-vs-finetuning.md](deep/17-prompting-vs-finetuning.md) | In-context learning, demonstracje, kolejność promptów, wrażliwość na format, bias etykiet, verbalizery, CoT, prompt vs fine-tuning, niedeterminizm; zamrożony prompt H1 |
| [deep/18-human-eval-judge.md](deep/18-human-eval-judge.md) | Rubryki, uprzedzenia i rzetelność sędziego, zgodność z ludźmi, korekcja, win rate, koszt; protokół H1 A/B/C |
| [deep/19-privacy-legal-licensing.md](deep/19-privacy-legal-licensing.md) | RODO, UODO, EDPB, TSUE, AI Act, prawa autorskie, licencje modeli i danych, DPA, retencja, ZDR; checklista |
| [deep/20-fairness-bias.md](deep/20-fairness-bias.md) | Metryki sprawiedliwości, grupy, dialekt i rejestr, selektywna sprawiedliwość, audyt przy braku realnych danych |
| [deep/21-explainability-contestability.md](deep/21-explainability-contestability.md) | LIME, SHAP, IG, occlusion, wierność wyjaśnień, art. 22 RODO, contestability, rekordy decyzji, wyjaśnienia dla routingu |
| [deep/22-fallback-ux.md](deep/22-fallback-ux.md) | Komunikacja fallbacku, `reason_code` vs komunikat, pytania doprecyzowujące, koszt pytania, zaufanie i overreliance, metryki UX |
| [deep/23-polish-llm-eval.md](deep/23-polish-llm-eval.md) | Polskie benchmarki LLM, Bielik/PLLuM/Qwen, kwantyzacja i RAM, wybór modelu do baseline'u H1 |
| [deep/24-retrieval-routing.md](deep/24-retrieval-routing.md) | kNN, prototypy, semantic router, RAG dla intencji, BM25 vs dense, hybrid, re-ranking, FAISS/HNSW, abstencja z dystansu |
| [deep/25-human-ai-deferral.md](deep/25-human-ai-deferral.md) | Deferral do człowieka, komplementarność, appropriate reliance, koszt i limit odroczeń, metaanaliza zespołów człowiek–AI |
| [deep/26-causal-measurement.md](deep/26-causal-measurement.md) | A/B, switchback, interference, sequential testing, CUPED, guardrails, off-policy evaluation, bandity, counterfactual evaluation |
| [deep/27-mcp-design.md](deep/27-mcp-design.md) | MCP: JSON-RPC, stdio/HTTP, tools/resources/prompts, SDK, schematy, błędy, uprawnienia, bezpieczeństwo, minimalny zestaw narzędzi Gate |
| [deep/28-agentic-tool-use.md](deep/28-agentic-tool-use.md) | Function calling, ReAct, ToolLLM, BFCL, τ-bench, MetaTool, MCPAgentBench, tool retrieval, over-tooling, tryb agent vs harness |
| [deep/29-code-search.md](deep/29-code-search.md) | CodeSearchNet, CoIR, RepoBench, BM25/ripgrep, tree-sitter, code embeddings, ranking plików, pakowanie snippetów, budżet tokenów |
| [deep/30-token-economics.md](deep/30-token-economics.md) | Liczenie tokenów, prompt caching, lost in the middle, context rot, kompresja promptu, format outputu narzędzi, księga kosztów żądania |
| [deep/31-language-id-as-tool.md](deep/31-language-id-as-tool.md) | Czy LLM potrzebuje detektora języka: zdolności LLM, language confusion, koszt etykiety, `und`, eksperyment A–E |
| [deep/32-agent-tool-eval.md](deep/32-agent-tool-eval.md) | Ewaluacja agent+narzędzia: task success, pass@k/pass^k, trajektorie, taksonomie błędów, sędzia, protokół Gate-as-tool |

## Metoda i ograniczenia

- Źródła: websearch oraz streszczenia i strony prac. Pełne teksty nie były
  systematycznie czytane; każda pozycja ma link, żeby dało się sprawdzić szczegóły.
- Domyślny status pozycji to „opis ze streszczenia/strony”, nie „przeczytany pełny
  tekst”. Liczby z prac są oznaczone „według abstraktu” tam, gdzie mają znaczenie.
- To przegląd narracyjny, nie systematic review: brak protokołu włączenia/wyłączenia
  prac, więc lista nie jest kompletna ani wolna od doboru autora.
- Wnioski dotyczą obecnego kodu i danych w repo (2026-12-08/09). Po zmianie celu,
  zakresu lub danych trzeba je przeczytać ponownie.
- Nic tutaj nie jest oceną końcowego `test` ani nową ogólną jakością modelu.
- Weryfikacja linków: każdy draft sprawdzono curl-em i porównaniem tytułu strony
  lub PDF-a. Kilkadziesiąt stron z bot challenge (PNAS, Sagepub, ACM, Springer,
  ScienceDirect) potwierdzono tylko co do istnienia URL-a, nie treści. Log:
  [verification-log.md](verification-log.md); skrypt:
  [tools/check_links.py](tools/check_links.py).

## Konwencja

Pliki są samodzielne, więc kilka kluczowych prac (MASSIVE, CLINC150) powtarza się
w różnych kontekstach. To celowe: czytelnik nie musi skakać między plikami.

## Czego tu nie ma

- Pełnego audytu bezpieczeństwa: `deep/07` i `deep/19` dają checklisty, nie
  zastępują przeglądu prawnego ani testów przed wdrożeniem.
- Pomiaru fairness/biasu na realnych danych: brak realnych danych.
- Energii i ROI zmierzonych na naszym sprzęcie: `deep/11` daje protokół, nie wynik.
- Szczegółów treningu transformerów od zera: niepotrzebne dla decyzji w projekcie.

## Ograniczenia narzędzi

Firecrawl w tej sesji odmawiał dostępu bez klucza API (IP wyglądało jak VPN/proxy),
więc research wykonano wbudowanym wyszukiwaniem webowym. Nie zmienia to zakresu
źródeł, ale może zmienić ich kolejność i dostępność.
