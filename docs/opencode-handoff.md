# Przejęcie pracy w OpenCode

Otwórz ten sam katalog projektu albo osobny checkout zsynchronizowany przez Git.
Przeczytaj `AGENTS.md` i sprawdź `KANBAN.md`. Zadanie nie jest przypisane do OpenCode,
dopóki nie wpiszesz właściciela i nie przeniesiesz go do „W toku”.

## WG-006 — integracja ukończona

Używamy istniejącego repo [MoviaQ/windup-language-recog](https://github.com/MoviaQ/windup-language-recog).
Codex dodał adapter `WindupLanguageSpecialist` i obsługę `local` w Gate. Nie trzeba
budować nowego detektora. Uruchomienie opisuje README; ślad testu zawiera
`reports/language-integration.md`.

Zakres:

- `src/windup_gate/specialists/language.py` — adapter istniejącego modelu.
- `gate.py`, `types.py`, `cli.py` — minimalne rozszerzenie do podłączenia wykonawcy.
- Nowe testy, aktualizacja README i tablicy.

Warunki odbioru:

1. `Request.target_text` to tekst do analizy; nie uruchamiaj detektora na całym poleceniu.
2. Zachowaj dotychczasowe wywołania `Gate(intent, policy)` i dotychczasowe pola JSON.
3. Wynik języka ma osobny identyfikator modelu, score i rodzaj score; nie porównuj jego
   wartości z wynikiem modelu intencji tak, jakby były jedną skalą.
4. `local` i `completed=True` zwracaj dopiero po poprawnej lokalnej identyfikacji języka.
   Dodaj jawne pole wyniku; sam przewidywany intent nie jest wynikiem zadania.
5. Zbyt krótki/niejednoznaczny tekst i brak wag dają czytelny fallback. Błąd nie może
   udawać udanej identyfikacji.
6. Wnioskowanie nie pobiera niczego z internetu. Pobranie wag jest osobnym, opisanym krokiem.
7. Testy nie wymagają sieci. Integrację z rzeczywistymi wagami oznacz jako opcjonalną,
   a kontrakt i ścieżki błędów testuj także bez pobierania dużych modeli.
8. Podaj licencję, rozmiar wag i odtwarzalną instrukcję przygotowania. Wagi pozostają poza Git.

Detektor pozostaje w osobnym repo i trafia na `PYTHONPATH`. `--language-model` wskazuje
lokalne wagi, a `uv sync --locked --extra language` instaluje PyTorch/ftfy. Gate nie kopiuje
kodów ani wag. Lokalny handler jest na razie niewielką gałęzią `Gate.analyze`, bez osobnego
katalogu `handlers/`.

## Dobre pierwsze zadanie: WG-007

Dodaj baseline słów kluczowych w `src/windup_gate/baselines.py` i testy jego kontraktu.
Nie zmieniaj produkcyjnej polityki Gate przy okazji. Porównaj go na walidacji, korzystając
z tych samych etykiet. Integracja raportu wymaga też zmiany `evaluation.py` — wpisz ten zakres
przed przejęciem, jeśli inna sesja pracuje nad ewaluacją.

## Obecny kontrakt

- `Request(text, target_text=None, requires_history=False)`.
- Specjalista implementuje `predict(text) -> Prediction`.
- `Prediction`: `label`, `score`, `margin`, `model_version`, `scores`, `has_features`, `score_kind`.
- `Gate(intent, policy=None, *, language=None).analyze(request) -> Decision`.
- `Decision`: `request`, `route`, `reason`, `handler`, `prediction`, `completed`, `result`, `error`.
- `LanguagePrediction`: `language`, `best_language`, `confidence`, `margin`, `uncertain`,
  `calibrated`, `model_version`, `score_kind`.
- `WindupLanguageSpecialist(model_path).predict(text) -> LanguagePrediction`; ładowanie
  źródeł i wag jest leniwe, przy pierwszym potrzebnym wywołaniu.
- `result` jest obecne wyłącznie dla udanego lokalnego wykonania, niezależnie od predykcji intencji.
- `Policy(min_score=0.6, min_margin=0.15, max_chars=20000)`.
- `train(directory, output, seed=42)` — wyłącznie trening; nie nadpisuje modelu.
- `evaluate(directory, model_path, split="validation", ...)` — ocena intencji, nie całego zadania.

Rozszerzenia kontraktu udokumentuj tutaj. Nie zmieniaj znaczenia istniejącego `completed`.
W trakcie wspólnej pracy uzgodnij zmiany interfejsu z właścicielem zależnego zadania.

## Przykładowe polecenie dla OpenCode

> Przeczytaj AGENTS.md, README.md i KANBAN.md. Jeśli WG-007 jest wolne, przejmij je jako
> OpenCode i wykonaj według docs/opencode-handoff.md. Zachowaj cudze zmiany, dodaj testy,
> uruchom sprawdzenia z README i zaktualizuj tablicę. Nie używaj końcowego zbioru testowego
> modelu do strojenia.
