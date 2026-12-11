# 00. Cel projektu i wnioski z researchu

Data: 2026-12-08, korekta celu 2026-12-09. Ten plik jest streszczeniem decyzyjnym.
Szczegóły: `01`–`06` oraz [`deep/`](deep/).

## 1. Cel, w jednym akapicie

WindUp Gate to **warstwa dyspozycji przed dużym modelem językowym**. Zanim zostanie
zbudowany i wysłany właściwy prompt do dużego LLM, Gate ma rozpoznać zadanie
i przekazać część pracy wyspecjalizowanym, tanim komponentom (**specjalistom**).
Cel to oszczędność: mniej tokenów, mniej wywołań, mniej czasu i pieniędzy przy
jakości nie gorszej niż sam LLM.

Gate może to robić w dwóch trybach:

- **bramka**: harness przechwytuje część pracy, zanim prompt pójdzie do LLM;
- **warstwa narzędzi / MCP**: duży model albo agent sam wywołuje specjalistę
  w trakcie pracy (np. `search_code`, `detect_language`).

To nie dwa projekty: ta sama decyzja i ten sam kontrakt specjalisty, różny sposób
wywołania. Wybór trybu jest osobną decyzją projektową (plik
[deep/28](deep/28-agentic-tool-use.md)).

Specjalista może:

- wykonać całe zadanie lokalnie (`local`, `completed=True`, z wynikiem),
- przygotować materiał, skrócić kontekst albo wskazać wykonawcę i narzędzia
  (`assist`, bez `completed`),
- a jeśli Gate nie ma wystarczającej podstawy, sprawa idzie dalej (`fallback`).

Specjaliści to osobne projekty (np. `windup-language-recog`, wyszukiwanie plików).
Gate jest warstwą decyzji i kontraktem, nie miejscem, w którym każdy specjalista
musi być zaimplementowany.

To nie jest projekt generowania odpowiedzi. `assist` i `fallback` nigdy nie
znaczą „wykonane”.

## 2. Model wartości: co znaczy „oszczędność”

Dla jednego żądania `x`:

```text
C_L(x)  = koszt samego dużego LLM (tokeny wejścia + wyjścia, czas)
C_G(x)  = koszt Gate (predykcja, polityka, start, detektor itd.)
C_S(x)  = koszt specjalisty (jeśli pracował)
ΔQ(x)   = jakość(Gate + specjalista) - jakość(sam LLM)
```

- **Pełny offload**: zysk = `C_L(x) - C_G(x) - C_S(x)`, jeśli `ΔQ(x) >= 0`.
- **Assist**: zysk z mniejszego promptu (mniej tokenów, mniej narzędzi) minus
  koszt przygotowania; jakość musi się nie pogorszyć.
- **Zły routing**: płacisz `C_G` + `C_L` + karę za ponowienie, a czasem tracisz
  jakość.
- **Fallback** nie jest porażką sam z siebie, ale nie zarabia: koszt Gate zostaje.

To jest formalnie maksymalizacja oczekiwanej użyteczności (plik
[deep/13](deep/13-decision-theory-confidence.md)):

```text
EU(a|x) = p_a(x)·V - (1 - p_a(x))·K - c_a
odroczyć do LLM, gdy: (p_D - p_A)·(V + K) > c_D - c_A
```

`p_A`, `p_D` to prawdopodobieństwa poprawnej odpowiedzi specjalisty i LLM;
`V` zysk z poprawnej, `K` kara za błędną, `c` koszty. Wniosek: sama pewność
klasyfikatora nie wystarcza; liczy się, czy specjalista jest wystarczająco dobry,
żeby różnica kosztów się opłacała.

## 3. H1: hipoteza i kryterium

> **H1**: Gate obniża mierzalny koszt obsługi o co najmniej 20%, przy jakości
> końcowej co najwyżej 2 pp gorszej niż sam LLM, na ustalonym zbiorze zadań.

Elementy do ustalenia przed testem:

- **Wykonawca LLM**: jeden lokalny model instruct, wersja i licencja zapisane.
- **Zbiór zadań**: walidacja, 20–50 poleceń z rubricą; nie `test`.
- **Jakość**: rubryka binarna lub krótka skala, ocena w zaślepieniu.
- **Koszt**: tokeny, czas i pieniądze osobno; nie sklejać bez wag.
- **Test**: jednostronny non-inferiority (margines 2 pp) + test redukcji kosztu,
  np. bootstrap różnicy.
- **`n`**: przy `n=50` MDE to 15–24 pp, więc 2 pp jest poza zasięgiem. Wstępnie
  250–500 przykładów oceny albo powtórzone pomiary par.

Trzy wyniki, których nie wolno mieszać: **potwierdzona**, **obalona**,
**nierozstrzygnięta** (obecny stan).

## 4. Co z tego wynika dla researchu

Rdzeń pytania to nie „jaka to intencja?”, tylko „**czy i komu mogę oddać tę pracę
przed LLM, i czy na tym zarabiam?**”. Dlatego najważniejsze są:

1. selektywna decyzja (przyjąć/odrzucić) i jej koszt ([deep/01](deep/01-selective-conformal.md));
2. OOS/nieznane/niejednoznaczne, bo tam Gate nie może oddać pracy ([deep/02](deep/02-intent-oos-multilabel.md));
3. routing i kaskady, czyli ekonomika offloadu ([deep/05](deep/05-routing-economics.md));
4. specjalista językowy jako pierwszy działający przykład ([deep/04](deep/04-language-id.md));
5. pomiar: małe próbki, przedziały, pre-register ([deep/06](deep/06-evaluation-stats.md));
6. koszt i inżynieria, bo Gate sam musi być tani ([deep/10](deep/10-engineering-deployment.md),
   [deep/11](deep/11-cost-energy.md));
7. bezpieczeństwo i prawo, zanim cokolwiek wyjdzie na zewnątrz
   ([deep/07](deep/07-safety-privacy.md), [deep/19](deep/19-privacy-legal-licensing.md));
8. MCP/tool surface, jeśli Gate ma być wywoływany przez agenta
   ([deep/27](deep/27-mcp-design.md), [deep/28](deep/28-agentic-tool-use.md),
   [deep/32](deep/32-agent-tool-eval.md));
9. wyszukiwanie kodu jako pierwszy konkretny specjalista poza językiem
   ([deep/29](deep/29-code-search.md));
10. ekonomika tokenów ([deep/30](deep/30-token-economics.md)) i pytanie, czy
    detektor języka naprawdę pomaga ([deep/31](deep/31-language-id-as-tool.md)).

## 5. Dziewięć wniosków

### 1. Gate jest dispatcherem, więc mierzy się go na żądaniach, nie na etykietach
Jednostką wyniku jest żądanie: decyzja, koszt, jakość, czas. Macro-F1 intencji
mówi tylko, czy dispatcher ma dobrą mapę. Nie mówi, czy oddał pracę dobrze.
→ [deep/05](deep/05-routing-economics.md), [deep/13](deep/13-decision-theory-confidence.md)

### 2. Bez drugiego końca (LLM) nie zmierzysz oszczędności
Trzeba mieć model docelowy i porównać A (LLM), B (Gate → specjalista → LLM),
C (Gate → LLM z wybranym kontekstem). Inaczej projekt mierzy klasyfikację.
→ [deep/05](deep/05-routing-economics.md), [deep/17](deep/17-prompting-vs-finetuning.md)

### 3. 50 przykładów nie rozstrzyga niczego poniżej ~15 pp
Przy accuracy 0,8 i `n=50` przedział Wilsona to ok. 0,67–0,89; McNemar przy mocy
80% wykrywa różnice rzędu 15–24 pp. Obecne porównania 84% vs 86% to szum.
→ [deep/06](deep/06-evaluation-stats.md)

### 4. Progi są parametrem trenowanym, nie obserwacją
Wybór progu na walidacji i raportowanie na tej samej walidacji daje wynik
optymistyczny (Cawley & Talbot). WG-010 tak zrobił i sam to przyznał.
Docelowo: osobny zbiór kalibracyjny, przedziały, pre-register.
→ [deep/01](deep/01-selective-conformal.md), [deep/06](deep/06-evaluation-stats.md)

### 5. `other` miesza cztery różne powody, a każdy ma inną decyzję
OOS, historia, wiele intencji, niejednoznaczność. OOS to osobne zadanie
(AUROC, AUPRC, F1-OOS, KIR, hard negatives). Bez rozdzielenia energy,
Mahalanobis i kNN mierzą mieszankę.
→ [deep/02](deep/02-intent-oos-multilabel.md), [deep/01](deep/01-selective-conformal.md)

### 6. Specjalista potrzebuje kontraktu, nie tylko modelu
Wejście, wyjście, `completed`, koszt, confidence, wersja, źródło. Detektor
języka jest wzorcem: zwraca `LanguagePrediction`, zachowuje `und`, ma SHA-256 wag.
Wyszukiwanie plików jako osobny projekt musi zwracać to samo, czego Gate oczekuje.
→ [deep/04](deep/04-language-id.md), [05](05-tools-multilingual-polish.md)

### 7. Model liniowy zostaje baseline'em, a „embeddingi gorsze” to za szeroki wniosek
TF-IDF + logreg/SVM to mocny start. WG-013 porównał zamrożony MiniLM + głowicę,
nie SetFit. Na polskim MiniLM ma 48,91 średnio w PL-MTEB, mmlw-roberta-base 62,52.
→ [deep/14](deep/14-model-families-small-data.md), [deep/15](deep/15-crosslingual-polish.md)

### 8. Najpierw mierzyć, potem optymalizować i wysyłać
Predykcja intencji 0,36 ms, start procesu 83 ms, zimny detektor języka 2158 ms.
Optymalizuj to, co dominuje. Przed wysyłką do LLM: PII, uprawnienia, licencje.
→ [deep/10](deep/10-engineering-deployment.md), [deep/11](deep/11-cost-energy.md),
[deep/07](deep/07-safety-privacy.md), [deep/19](deep/19-privacy-legal-licensing.md)

### 9. MCP to kontrakt i granica zaufania, nie tylko transport
Schemat wejścia/wyjścia, opis narzędzia, błędy, timeouty, uprawnienia i logi
decydują, czy specjalista jest bezpieczny i użyteczny. Metadane narzędzi są
niezaufane: tool poisoning, shadowing i confused deputy są realne. Zacznij od
kilku read-only narzędzi przez stdio i uzasadnij każde nowe ewaluacją.
→ [deep/27](deep/27-mcp-design.md), [deep/28](deep/28-agentic-tool-use.md),
[deep/32](deep/32-agent-tool-eval.md)

## 6. Priorytety

### P0 — sens i pomiar

| # | Pozycja | Co można bez Macieja | Warunek wejścia |
|---|---|---|---|
| 1 | Cel + H1 + protokół | szkic i wymagane `n` | Maciej akceptuje 2 pp / 20% i wybiera LLM |
| 2 | Kontrakt specjalisty | dokument z polami i przykładami | decyzja, które specjalisty są w Gate, a które osobno |
| 3 | `curated-v2` + niezależne dane | lista sporów i propozycja v2 bez edycji v1 | Maciej wybiera źródło danych i licencję |
| 4 | Selektywna ocena | cross-fitting, krzywa ryzyko/pokrycie, MDE | brak; wynik eksploracyjny |
| 5 | Rozdzielenie `other` + OOD | propozycja taksonomii z obecnych danych | Maciej akceptuje taksonomię |
| 6 | Minimalny baseline LLM | rubricka i protokół promptu | Maciej wybiera model i zakres |

### P1

7. Multi-label (WG-014) zgodnie z propozycją.
8. SetFit naprawdę (fine-tuning encodera na parach).
9. Selekcja narzędzi/instrukcji jako retrieval (BM25/embedding + re-ranking).

### P2

10. Drugi język na równoległych danych (MASSIVE), metryki per język.
11. Dystylacja z LLM jako wsparcie danych, z audytem człowieka.

### Kolejność

Cel/H1 → kontrakt specjalisty → `curated-v2` + dane → selektywna ocena →
`other`/OOD → baseline LLM → multi-label → SetFit/narzędzia → drugi język.

To różni się od [propozycji WG-014](../wg-014-multilabel-proposal.md), która
sugeruje multi-label jako pierwszy krok. Uzasadnienie: multi-label zmienia
kontrakt API, a rozdzielenie `other` jest tańsze i najpierw naprawia pomiar OOD.
Decyzja należy do Macieja.

## 7. Czego nie robić

- Nie dokładać architektur przed danymi i naprawą pomiaru.
- Nie porównywać metod na jednej różnicy accuracy przy 20–50 przykładach.
- Nie ogłaszać „95% @ 30%” z progów dobranych i ocenionych na tym samym zbiorze.
- Nie traktować `assist` jako wykonania zadania.
- Nie wysyłać danych do zewnętrznego API bez reguły, co wolno wysłać.
- Nie mieszać języka polecenia z językiem tekstu docelowego.
- Nie trenować wyłącznie na danych wygenerowanych rekurencyjnie.
- Nie optymalizować 0,36 ms predykcji, gdy dominuje start procesu i zimny detektor.
- Nie rozbudowywać Gate o specjalistów, których kontraktu nie da się zmierzyć.

## 8. Kiedy dane syntetyczne przestają wystarczać

Wystarczą do: testów regresji kodu, formatu danych, prototypu CLI, demonstracji
procesu. Nie wystarczą do: wniosków o użytkownikach, doboru progów, kalibracji,
porównań metod o różnicach mniejszych niż MDE i decyzji o wdrożeniu.

## 9. Co by zmieniło te wnioski

- **Decyzja „to projekt czysto edukacyjny”**: H1 i baseline LLM są opcjonalne,
  priorytetem są małe eksperymenty i nauka (patrz [06](06-reading-list.md)).
- **Realne dane użytkownika**: trzeba powtórzyć research danych (taksonomia,
  prywatność, podział, etykiety).
- **Nowy specjalista**: wracamy do `deep/02` (OOS), `deep/12` (odporność)
  i `deep/07` (bezpieczeństwo), zanim dostanie uprawnienia.
- **Drugi język**: `deep/15` i `deep/03`.
- **Multi-label**: `deep/02` i propozycja WG-014.

## 10. Decyzje do podjęcia przez Macieja

1. Którzy specjaliści wchodzą do Gate, a które zostają osobnymi projektami?
2. Czy Gate ma być tylko bramą „oddać / nie oddać”, czy dispatcherem wybierającym
   specjalistę?
3. Czy H1 zostaje w wersji 2 pp / 20%, czy zmieniasz liczby?
4. Skąd niezależne dane: publiczne polskie polecenia, MASSIVE, czy `data/private`?
5. Co pierwsze: rozdzielenie `other`/OOD czy multi-label (WG-014)?
6. Czy wolno uruchomić lokalny LLM jako baseline i jaki model wybieramy?

## 11. Propozycja doprecyzowania dokumentacji projektu

Obecny [zakres projektu](../project-scope.md) akcentuje „lokalny specjalista
potrafi wykonać całe zadanie”, co sugeruje, że chodzi głównie o lokalne wykonanie.
Jeśli cel jest szerszy, proponuję zdanie do wstawienia w §1:

> Celem Gate jest odjęcie części pracy od dużego modelu: rozpoznanie zadania
> i przekazanie go do wyspecjalizowanego, taniego komponentu przed wysłaniem
> pełnego promptu do LLM. Specjalista może wykonać zadanie lokalnie, przygotować
> kontekst albo wskazać wykonawcę; Gate może też oddać sprawę dalej. Specjaliści
> są osobnymi projektami, a Gate definiuje decyzję i kontrakt.

To zdanie nie zmienia kodu ani zakresu zadań; porządkuje sens projektu.
