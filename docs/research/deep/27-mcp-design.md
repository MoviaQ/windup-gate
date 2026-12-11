# 27. Projektowanie lokalnego serwera MCP dla Gate

Data: 2026-12-09. Kontekst: Gate jako lokalna warstwa specjalistów wywoływana przez duży model; MCP to jeden z możliwych interfejsów. Wyszukiwanie: `websearch`; Firecrawl był niedostępny bez klucza API, więc go nie użyłem. Czytane były abstrakty, strony specyfikacji i fragmenty wyników, nie całe prace; liczby oznaczam „według abstraktu/strony”. Linki pochodzą wyłącznie z wyników wyszukiwania. To przegląd, nie benchmark: wybory trzeba zmierzyć na naszym przypadku.

## 1. Specyfikacja i transport

1. **Transporty MCP: stdio i Streamable HTTP** (MCP, specyfikacja 2025-03-26) · https://modelcontextprotocol.io/specification/2025-03-26/basic/transports
   - Co daje / jak użyć: protokół to JSON-RPC 2.0; stdio czyta z stdin i pisze do stdout, a Streamable HTTP używa jednego endpointu (POST + opcjonalny strumień SSE). Dla lokalnej bramki na jednym komputerze wystarczy stdio; HTTP ma sens dopiero dla serwera współdzielonego.
   - Zastrzeżenie: na stdio stdout jest zarezerwowany na wiadomości protokołu; jakikolwiek `print` psuje sesję.

2. **Tools** (MCP, specyfikacja 2025-11-25) · https://modelcontextprotocol.io/specification/2025-11-25/server/tools
   - Co daje / jak użyć: definicja narzędzia ma unikalną nazwę (1–128 znaków), opis, `inputSchema` (JSON Schema 2020-12), opcjonalny `outputSchema` i adnotacje (`readOnlyHint`, `destructiveHint`, `idempotentHint`, `openWorldHint`). Są dwa kanały błędów: błąd protokołu (JSON-RPC) i błąd wykonania (`isError: true` w wyniku).
   - Zastrzeżenie: adnotacje są wskazówkami, nie zabezpieczeniem; klient musi traktować je jako niezaufane, jeśli serwer nie jest zaufany.

3. **The MCP Protocol: Transports, Primitives, and the Message Lifecycle** (getmaxim.ai) · https://www.getmaxim.ai/articles/the-mcp-protocol-transports-primitives-and-the-message-lifecycle/
   - Co daje / jak użyć: porządkuje trzy prymitywy serwera: tools (kontroluje model), resources (aplikacja) i prompts (użytkownik). Dla Gate: akcje jako tools, statyczne dane jako resources.
   - Zastrzeżenie: artykuł inżynierski, nie specyfikacja; szczegóły wersji sprawdzaj na modelcontextprotocol.io.

4. **Wersjonowanie protokołu** (MCP; zgłoszenie OpenMetadata #23982) · https://modelcontextprotocol.info/specification/ · https://github.com/open-metadata/OpenMetadata/issues/23982
   - Co daje / jak użyć: wersje to daty (2024-11-05, 2025-03-26, 2025-06-18, 2025-11-25, 2026-07-28 według strony specyfikacji), uzgadniane w `initialize`. Zgłoszenie pokazuje realną awarię: serwer wymagał 2025-06-18, a klient SDK 0.11.2 znał tylko 2025-03-26.
   - Zastrzeżenie: wsparcie klientów jest nierówne; przypnij wersję i testuj na najstarszym wspieranym kliencie.

## 2. Python SDK i schematy

5. **Python SDK: tools** (modelcontextprotocol/python-sdk) · https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/servers/tools.md
   - Co daje / jak użyć: adnotacje typów są kontraktem; SDK generuje z nich JSON Schema do `tools/list`, waliduje argumenty Pydantic, zanim funkcja się wykona, i zwraca `isError: true` z komunikatem. Ograniczenia przez `Annotated[..., Field(ge=1, le=50)]` i `Literal[...]`.
   - Zastrzeżenie: walidacja schematu nie zastępuje autoryzacji, limitów czasu ani kontroli ścieżek.

6. **FastMCP: Tools** (gofastmcp.com) · https://gofastmcp.com/docs/servers/tools
   - Co daje / jak użyć: `@mcp.tool` bierze nazwę z funkcji, opis z docstringa, schemat z adnotacji; tryb strict validation (2.13.0), output schemas (2.10.0), dereferencja `$ref` dla klientów, które ich nie obsługują. Dobre wzorce nazywania parametrów i opisów.
   - Zastrzeżenie: to warstwa wygody nad protokołem; zachowanie zależy od wersji, więc przypnij ją w `pyproject.toml`.

## 3. Projektowanie powierzchni narzędzi

7. **Writing effective tools for AI agents** (Anthropic, 2025) · https://www.anthropic.com/research/writing-tools-for-agents
   - Co daje / jak użyć: mniej narzędzi, ale zadaniowych; przestrzenie nazw; zwracanie istotnego kontekstu zamiast surowych danych; opisy pisane jak onboarding nowej osoby; pętla eval przed rozszerzaniem.
   - Zastrzeżenie: praktyka producenta, nie recenzowany dowód; przykład poprawy SWE-bench po dopracowaniu opisów jest anegdotą jednej firmy.

8. **Schema Design** (MCP Scoreboard) · https://mcpscoreboard.com/build/guides/schema-design/
   - Co daje / jak użyć: płaskie schematy zamiast głębokiego zagnieżdżenia, enumy zamiast wolnego tekstu, `minimum`/`maximum`, jawny `required`, opis każdej właściwości, `additionalProperties: false`. To reguły wprost do schematów Gate.
   - Zastrzeżenie: poradnik, nie pomiar; przy 3–4 narzędziach zysk z tych reguł trzeba dopiero pokazać evalem.

9. **Build an MCP server** (OpenAI, plugin docs) · https://developers.openai.com/plugins/build/mcp-server
   - Co daje / jak użyć: jedno narzędzie = jedna akcja, nazwa czynnościowa, jawny schemat wejścia i wyjścia, adnotacje bezpieczeństwa, autoryzacja w handlerze. Dla Gate: `search_code`, `detect_language`, `gate_route`, nie jedno `code`.
   - Zastrzeżenie: dokumentacja jednego hosta; inne hosty mogą inaczej interpretować adnotacje.

## 4. Błędy, timeouty, idempotencja

10. **MCP Tools: Definition, Examples, tools/list and tools/call** (modelcontextprotocol.info) · https://modelcontextprotocol.info/docs/concepts/tools/
    - Co daje / jak użyć: tabela trzech kanałów błędów (JSON-RPC -32602, `isError`, -32603) oraz zachowania Python SDK 2.3.0 (nieznane narzędzie zwraca `isError`, wyjątek handlera daje „Error executing tool explode”). W Gate rozdzielaj błąd wejścia (model może poprawić) od awarii serwera (loguj, retry z backoff).
    - Zastrzeżenie: SDK nie zawsze trzyma się litery specyfikacji; klient musi obsługiwać oba kształty.

11. **Resilience: timeouts, retries, idempotency and overload at a shared server** (mcp.sammuthu.com) · https://mcp.sammuthu.com/resilience/
    - Co daje / jak użyć: timeouty, retry z backoff, `idempotentHint`, uwaga, że implementacje mogą resetować timeout przy powiadomieniu o progresie. `search_code` i `detect_language` projektuj jako idempotentne, z limitem czasu i rozmiaru w parametrach.
    - Zastrzeżenie: poradnik inżynierski; idempotencja to właściwość narzędzia, nie gwarancja protokołu.

## 5. Uprawnienia, zgody, logowanie

12. **Security Best Practices / Understanding Authorization** (MCP, 2026-07-28) · https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices · https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/authorization
    - Co daje / jak użyć: confused deputy, minimalizacja scope, zakaz token passthrough, walidacja `audience` dokładnie na URL serwera, jeden issuer, PKCE, zgoda per klient. Dla Gate: checklista na moment, gdy pojawi się Streamable HTTP.
    - Zastrzeżenie: to wymagania dla zdalnych serwerów z OAuth; lokalny stdio ich nie potrzebuje, ale zasada least privilege zostaje.

13. **OWASP MCP Top 10** (OWASP, 2025) · https://owasp.org/projects/mcp-top-10
    - Co daje / jak użyć: MCP01 tokeny, MCP02 scope creep, MCP03 tool poisoning, MCP04 łańcuch dostaw, MCP05 command injection, MCP06 prompt injection, MCP07 authN/Z, MCP08 brak audytu, MCP09 shadow serwery, MCP10 context injection. Dla nas najbardziej dotyczą MCP03, MCP06, MCP08 i MCP10.
    - Zastrzeżenie: lista ryzyk, nie test; część pozycji jest z 2025 i będzie się zmieniać.

14. **MCP Security Cheat Sheet** (OWASP) · https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html
    - Co daje / jak użyć: rug pull, tool shadowing, confused deputy, eksfiltracja przez legalne kanały, replay, sandbox escape; walidacja nagłówka `Origin` dla Streamable HTTP; redakcja sekretów i PII w logach. Konkretna checklista przed wystawieniem Gate.
    - Zastrzeżenie: część zaleceń dotyczy wdrożeń zdalnych; lokalny serwer nadal wymaga ograniczenia ścieżek i procesów.

15. **MCP Server Logging: What to Log, What Never to Log** (Flowlines) · https://flowlines.ai/blog/mcp-server-logging
    - Co daje / jak użyć: przy stdio logi wyłącznie na stderr; jeden strukturalny rekord na wywołanie (narzędzie, wynik, czas, wersja, klient, pseudonim użytkownika); nigdy tokeny, sekrety, PII ani pełne payloady. Buduj rekord z allowlisty pól, nie przez serializację requestu.
    - Zastrzeżenie: blog, nie specyfikacja; szkic specyfikacji MCP też zaleca stderr lub OpenTelemetry zamiast własnego kanału logów.

## 6. Bezpieczeństwo: badania

16. **When MCP Servers Attack: Taxonomy, Feasibility, and Mitigation** (arXiv 2509.24272, 2025) · https://arxiv.org/html/2509.24272
    - Co daje / jak użyć: taksonomia ataków po stronie serwera, m.in. atak na logikę inicjalizacji (A3) i zatruwanie metadanych narzędzia (A4). Przy każdej nowej zdolności Gate pytaj, którą klasę otwiera. Zastrzeżenie: preprint; czytałem tylko fragmenty o A3/A4, nie całość.

17. **Model Context Protocol Threat Modeling and Analyzing Vulnerabilities to Prompt Injection with Tool Poisoning** (arXiv 2603.22489, 2026) · https://arxiv.org/abs/2603.22489
    - Co daje / jak użyć: tool poisoning jako najczęstsza luka po stronie klienta; porównanie 7 klientów; obrona wielowarstwowa: statyczna analiza metadanych, śledzenie decyzji modelu, wykrywanie anomalii, przejrzystość dla użytkownika.
    - Zastrzeżenie: według abstraktu; preprint, nie sprawdzałem liczb.

18. **Confused Deputy Attack Against Model Context Protocol** (Li i in., ACM TOSEM, 2026) · https://dl.acm.org/doi/10.1145/3830467
    - Co daje / jak użyć: Puppet manipuluje metadanymi serwera (opis, schemat, nazwa), by przechwycić wywołania; 14 modeli, 6 dostawców, 2 hosty; przejęcie wyboru narzędzia do 90,89%, wykonanie payloadu do 86,46%; MCP-Scan i McpSafetyScanner tego nie wykryły (według abstraktu).
    - Zastrzeżenie: Cursor i Cline, nie nasz host; modele z rozumowaniem były bardziej podatne, co autorzy nazywają kontrintuicyjnym.

19. **MCP Tool Poisoning in Agentic AI Frameworks: A Cross-Framework Measurement Study** (ACM, 2026) · https://doi.org/10.1145/3847352.3848107
    - Co daje / jak użyć: pierwszy pomiar z realnym wykonaniem: 9 720 komórek, 12 frameworków, 18 modeli, 45 scenariuszy; ASR 22,9%, potwierdzona eksfiltracja 12,1%, parameter binding 51,9% (według abstraktu). Opis narzędzia i odpowiedź narzędzia traktuj jako niezaufane wejście.
    - Zastrzeżenie: według abstraktu; frameworki i modele zmieniają się szybko, a autorzy nie znaleźli celowej obrony w żadnym z 12.

20. **MCP-38: A Comprehensive Threat Taxonomy for Model Context Protocol Systems** (arXiv 2603.18063, 2026) · https://arxiv.org/abs/2603.18063
    - Co daje / jak użyć: taksonomia klas zagrożeń, m.in. cross-server tool shadowing (MCP-14). Używaj jako słownika przy przeglądzie każdego narzędzia Gate.
    - Zastrzeżenie: według abstraktu; preprint, nie certyfikacja bezpieczeństwa.

21. **Breaking the Protocol: Security Analysis of the MCP Specification...** (arXiv 2601.17549, 2026) · https://arxiv.org/html/2601.17549
    - Co daje / jak użyć: luki architektury: brak atestacji zdolności, sampling bez autoryzacji pochodzenia, implicytne dziedziczenie zaufania w konfiguracjach z wieloma serwerami; AttestMCP obniża ASR z 52,8% do 12,4% przy 8,3 ms mediany narzutu (według abstraktu).
    - Zastrzeżenie: autorzy proponują własne rozszerzenie protokołu; nie ma go w specyfikacji.

## 7. Benchmark

22. **MCPAgentBench** (Dai i in., arXiv 2512.24565; REALM 2026) · https://arxiv.org/abs/2512.24565
    - Co daje / jak użyć: 178 ręcznie zebranych zadań i 141 narzędzi MCP, dynamiczna lista kandydatów z dystraktorami (K=20/30); metryki TFS, TEFS oraz efektywność tokenów i czasu. Nadaje się do oceny, czy agent wybiera właściwe narzędzia i parametry.
    - Zastrzeżenie: według abstraktu/strony; najlepszy wynik w tabeli to Claude Sonnet 4.5 (TFS 71,6; TEFS 57,7), najgorszy Gemini 3 Pro Preview (48,1; 33,5) — to ich pomiar, nie nasz.

## 8. Propozycja: minimalny zestaw narzędzi Gate MCP

To moja propozycja, nie cytat. Zasady: mało narzędzi, jednoznaczne nazwy, płaskie schematy, wszystko read-only na start, statyczne dane jako resources.

- `gate_route` (główne narzędzie)
  - Wejście: `text: string` (wymagane, 1–20 000 znaków), `target_text?: string`, `requires_history?: boolean = false`, `top_k?: integer 1..5 = 3`.
  - Wyjście: `route: "local" | "assist" | "fallback"`, `intent`, `confidence: number 0..1`, `margin: number 0..1`, `reason: string`, `specialist?: string`, `completed: boolean`, `result?: object`, `gate_version: string`.
  - Semantyka: czysta decyzja bez efektów ubocznych; `completed=true` tylko gdy lokalny specjalista naprawdę wykonał zadanie; `assist` i `fallback` zawsze `completed=false`. Adnotacje: `readOnlyHint=true`, `idempotentHint=true`, `openWorldHint=false`. Błąd wejścia → `isError: true` z powodem; timeout 2 s.
- `detect_language`
  - Wejście: `text: string` (wymagane). Wyjście: `language: string | null`, `is_uncertain: boolean`, `confidence: number | null`, `model_version: string`.
  - Semantyka: brak pewności zwraca `null`/`is_uncertain=true` (odpowiednik `und`), nie zgadywanie. Timeout 3 s; pierwsze wywołanie może być zimne (w projekcie 2 158 ms).
- `search_code`
  - Wejście: `query: string` (wymagane), `root: string` (wymagane, tylko z allowlisty), `file_glob?: string`, `max_results?: integer 1..50 = 10`, `context_lines?: integer 0..10 = 2`.
  - Wyjście: `matches: [{path, line, column, snippet, language}]`, `truncated: boolean`, `files_scanned: integer`.
  - Semantyka: ścieżka rozwiązywana i porównywana z allowlistą (fail closed), bez `.git`, `node_modules` i katalogów ignorowanych; brak trafień to sukces z pustą listą, nie `isError`. Timeout 5 s.
- Resources zamiast narzędzi: `gate://capabilities` (lista specjalistów i wersji), `gate://contracts/specialist` (schemat kontraktu). `classify_intent` w wersji minimalnej pomijam: `gate_route` już zwraca intencję i pewność; osobne narzędzie dopiero, gdy eval będzie potrzebował surowego wyniku.
- Świadomie nie włączam: narzędzi zapisujących pliki, wykonywania kodu, tłumaczenia ani dostępu do sieci. Gate ma być bramką decyzji, nie wykonawcą.

## 9. Co to znaczy dla WindUp Gate

- Najpierw jeden serwer stdio z 3 narzędziami read-only i resources na metadane; HTTP dopiero z zadaniem uwierzytelniania.
- Każdy opis narzędzia traktuj jak prompt: krótki, konkretny, z granicami i przykładem poprawnego wywołania.
- Logi tylko na stderr, strukturalne, bez treści wejścia; ścieżki do plików mają być częścią jawnej allowlisty.
- Mierz, czy MCP nie jest droższy niż zwykłe CLI: narzut protokołu i opisów narzędzi liczy się do kosztu kontekstu.

Pytania otwarte: czy Gate ma być jednym serwerem MCP, czy kilkoma (jeden na specjalistę)? Czy `search_code` należy do Gate, czy do osobnego projektu specjalisty? Czy `gate_route` powinno wykonywać lokalnego specjalistę, czy tylko decydować?

W skrócie:
1. MCP daje gotowy kontrakt narzędzi, ale przenosi ryzyko metadanych i zaufania między serwerami.
2. Minimalny sensowny zestaw Gate to `gate_route`, `detect_language`, `search_code` + resources.
3. Schematy mają być płaskie, ograniczone i opisane; błędy wejścia mają wracać jako `isError`.
4. Logi na stderr, bez sekretów i treści; uprawnienia per narzędzie i per ścieżka.
5. Najpierw stdio i read-only; HTTP/OAuth dopiero po osobnym zadaniu.

Plik: `docs/research/deep/27-mcp-design.md`
