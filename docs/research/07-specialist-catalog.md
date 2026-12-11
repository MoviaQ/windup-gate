# 07. Katalog specjalistów: co jeszcze może robić Gate

Data: 2026-12-09. Synteza z `deep/01–32`, nie nowy przegląd literatury.
Cel: odpowiedzieć, co dołożyć do Gate jako warstwy narzędzi/MCP dla dużego
modelu, żeby było użyteczne, a nie tylko „dużo funkcji”.

## Zasada: nie więcej funkcji, tylko więcej odjętej pracy

Każde narzędzie musi spełniać co najmniej jeden warunek:

1. Duży model musiałby inaczej przeczytać dużo tokenów (szukanie, mapa repo,
   streszczenie, diff).
2. Zadanie jest deterministyczne albo wąskie (parsowanie, walidacja, indeks,
   redakcja).
3. Mały model wystarcza (język, intencja, ranking, klasyfikacja).
4. Wynik jest znacznie mniejszy niż wejście (ścieżki, snippety, JSON, summary).
5. Błąd jest tani i odwracalny (read-only) albo narzędzie ma piaskownicę.

Narzędzie, które zwraca tyle samo kontekstu, ile model zużyłby sam, jest
kosztem, nie funkcją. Katalog narzędzi ma też koszt wyboru: według prac o tool
overload zbyt wiele narzędzi pogarsza wybór (deep/28).

## Kontrakt specjalisty

Każdy specjalista (model albo zwykły kod) powinien zwracać wspólny kształt:

```json
{
  "ok": true,
  "tool": "search_code",
  "version": "0.1.0",
  "data": {"files": [{"path": "...", "score": 0.82, "snippet": "..."}]},
  "confidence": 0.82,
  "tokens_returned": 312,
  "cost_ms": 41,
  "source": "local-index-v3"
}
```

Błędy: `ok=false`, `error.code`, `error.message` po polsku, bez stack trace
w odpowiedzi dla modelu. Wszystko read-only domyślnie; mutujące narzędzia
osobno, z allowlistą i zgodą.

## Katalog kandydatów

Legenda: **D** = deterministyczne (kod/indeks), **M** = mały model,
**P** = proces/wykonanie. Priorytet: P0 = do MVP, P1 = drugi rzut,
P2 = później/warunkowo.

### A. Kod i repozytorium (read-only)

| Narzędzie | Typ | Wejście → wyjście | Co oszczędza | Prio |
|---|---|---|---|---|
| `search_code` | D+M | query, filtry → pliki + snippety | model nie czyta całego repo | P0 |
| `repo_map` | D | root → drzewo, symbole, importy | 10k tokenów → ~500 | P0 |
| `read_snippet` | D | path + symbol/zakres → linie | nie wciąga całego pliku | P0 |
| `find_symbol` | D | nazwa → definicja | precyzja zamiast grep | P1 |
| `find_references` | D | symbol → użycia | mniej błądzenia | P1 |
| `summarize_diff` | M | base..head → zmiany + ryzyko | 20k → ~500 | P1 |
| `select_tests` | D | zmienione pliki → testy | nie odpala całego suite | P1 |
| `localize_error` | D+M | stacktrace → pliki/funkcje | szybszy debug | P1 |
| `import_graph` | D | pliki → graf zależności | rozumienie repo | P2 |
| `summarize_file` | M | plik → TL;DR + API | onboarding | P2 |
| `git_context` | P | status/diff/log/blame | kontekst bez kopiowania | P1 |

### B. Kontekst i pamięć

| Narzędzie | Typ | Wejście → wyjście | Co oszczędza | Prio |
|---|---|---|---|---|
| `compress_context` | M+D | tekst + budżet → krótszy tekst | mniej tokenów | P1 |
| `summarize_history` | M | tury → podsumowanie | długie sesje | P1 |
| `remember` / `recall` | D | notatka → zapis/odczyt | pamięć między sesjami | P1 |
| `dedupe_context` | D | lista → unikaty | mniej tokenów | P2 |

### C. Język i tekst

| Narzędzie | Typ | Wejście → wyjście | Co oszczędza | Prio |
|---|---|---|---|---|
| `detect_language` | M | tekst → język, confidence, `und` | rozpoznanie języka | P1 |
| `redact_pii` | D+M | tekst → zredagowany | bezpieczeństwo wysyłki | P0* |
| `scan_secrets` | D | tekst → kandydaci na sekrety | bezpieczeństwo | P0* |
| `normalize_text` | D | unicode, diakrytyki | stabilność | P2 |
| `spellcheck_pl` | D+M | tekst → poprawki | jakość polskich wejść | P2 |

`*` P0, jeśli cokolwiek wychodzi poza maszynę; inaczej P1.

### D. Decyzja i routing

| Narzędzie | Typ | Wejście → wyjście | Co oszczędza | Prio |
|---|---|---|---|---|
| `route` | D+M | request → specjalista/fallback | dispatch | P1 |
| `classify_intent` | M | tekst → intencja + score | routing | P1 |
| `is_out_of_scope` | M | tekst → bool + score | abstencja | P1 |
| `should_abstain` | D | predykcja → bool | selektywna decyzja | P1 |
| `needs_history` | M | tekst → bool | zależność od rozmowy | P2 |
| `estimate_difficulty` | M | tekst → easy/hard | wybór modelu | P2 |

### E. Dane, formaty i weryfikacja

| Narzędzie | Typ | Wejście → wyjście | Co oszczędza | Prio |
|---|---|---|---|---|
| `validate_json` | D | json + schema → błędy | pewność formatu | P1 |
| `schema_check_output` | D | output → schema | stabilność kontraktu | P1 |
| `json_diff` | D | a, b → różnice | mniej kontekstu | P2 |
| `csv_profile` | D | plik → typy, braki, statystyki | szybka analiza | P2 |
| `extract_table` | D+M | tekst → tabela | struktura | P2 |
| `regex_build` | D+M | przykłady → regex + testy | precyzja | P2 |
| `sql_validate` | D | query + schema → błędy | nie wykonuje | P2 |
| `check_citations` | D | answer + sources → pokrycie | mniej halucynacji | P1 |

### F. Bezpieczeństwo, uprawnienia, audyt

| Narzędzie | Typ | Wejście → wyjście | Co oszczędza | Prio |
|---|---|---|---|---|
| `check_path` | D | path → allowed? (allowlista) | bezpieczeństwo | P0 |
| `check_tool_call` | D | nazwa + argumenty → decyzja | bezpieczeństwo | P0 |
| `injection_score` | D+M | tekst → ryzyko | wczesne ostrzeżenie | P2 |
| `audit_event` | D | zdarzenie → log (bez treści) | rozliczalność | P0 |

### G. Wykonanie (mutujące, tylko z piaskownicą i zgodą)

| Narzędzie | Typ | Uwaga | Prio |
|---|---|---|---|
| `run_tests` | P | sandbox, limit CPU/RAM/czasu, egress off | P2 |
| `run_linter` / `typecheck` | P | j.w. | P2 |
| `run_snippet` | P | microVM, bez sieci | P3 |
| `apply_patch` | P | zgoda człowieka, diff przed | P3 |

## Zestaw startowy „wow” (8 narzędzi)

To jest najmniejszy zestaw, który daje spójną historię: agent dostaje zadanie
„napraw błąd” i zamiast czytać całe repo dostaje skompresowany kontekst.

1. `search_code` — znajduje pliki i snippety.
2. `repo_map` — daje mapę repo w ~500 tokenów.
3. `read_snippet` — czyta dokładny fragment.
4. `find_symbol` + `find_references` — definicja i użycia.
5. `summarize_diff` — co się zmieniło i gdzie ryzyko.
6. `select_tests` — które testy uruchomić.
7. `redact_pii` + `scan_secrets` — zanim cokolwiek pójdzie do LLM.
8. `detect_language` — tani, deterministyczny przykład specjalisty.

Do tego zawsze: `check_path`, `check_tool_call`, `audit_event` jako brama.

Drugi rzut: `compress_context`, `summarize_history`, `remember/recall`,
`localize_error`, `import_graph`, `check_citations`, `validate_json`.

## Czego nie dodawać

- Owijk `cat`, `grep`, `ls` bez kompresji: model zrobi to sam, a wybór narzędzia
  kosztuje.
- Pełnych plików jako output: to nie jest specjalista, to kontekst.
- 30 narzędzi „na wszelki wypadek”: gorszy wybór i większy prompt.
- Sieci/API keys w domyślnym trybie: Gate ma działać offline.
- Mutacji bez piaskownicy i zgody.
- Narzędzi, których nikt nie wywołuje: mierz `usage_rate` i usuwaj.
- Modeli bez własnej ewaluacji: „mały model” nie znaczy „dobry”.

## Jak zmierzyć, że narzędzie jest warte dodania

Dla każdego narzędzia osobno:

- **tokeny**: ile zwraca vs ile model zużyłby bez niego (ten sam sposób liczenia),
- **trafność**: precision@k / recall@k dla search, exact match dla parserów,
- **czas**: p50/p95, zimny start,
- **użycie**: jak często agent je wybiera, gdy jest dostępne,
- **jakość końcowa**: A/B na zadaniach (bez narzędzia vs z), parowane, przedziały,
- **bezpieczeństwo**: co może wyjść, czy jest allowlista, czy log nie zawiera treści.

Narzędzie, które nie zmienia jakości ani kosztu, jest ozdobą. Usuń albo połącz.

## Doświadczenie instalacji

„Wow” po instalacji to nie liczba funkcji, tylko pierwsze 5 minut:

1. `pip install windup-gate` albo `uvx windup-gate mcp` bez kluczy API.
2. `windup-gate doctor` sprawdza repo, uprawnienia, modele i podaje gotowy JSON
   do MCP.
3. `windup-gate demo` uruchamia przykład na próbce repo i drukuje:
   „bez Gate: 8 240 tokenów, z Gate: 410 tokenów, 12x mniej”.
4. Dokumentacja: jedna strona na narzędzie, przykład wejścia/wyjścia, limity,
   typowe błędy.
5. Wszystko read-only i offline; log na stderr, żadnych danych w sieci.

## Nie sprawdzone

- Nie zbudowano żadnego z tych narzędzi; to katalog, nie implementacja.
- Nie zmierzono oszczędności tokenów dla `search_code`; liczby w przykładzie są
  ilustracją, nie pomiarem.
- Wybór modelu dla M (język, intencja, ranking) nie był testowany.
- Nie sprawdzono na naszym repo, które funkcje `find_symbol`/`find_references`
  są wykonalne z dostępnymi parserami.

## Co dalej

1. Wybierz 6–8 narzędzi z zestawu startowego i zamknij kontrakt MCP.
2. Zbuduj `search_code` + `repo_map` + `read_snippet` jako pierwszy pion.
3. Zmierz tokeny, czas i jakość na 20–50 zadaniach, zanim dodasz kolejne.
