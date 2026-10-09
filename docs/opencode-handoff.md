# Przejęcie pracy w OpenCode

Otwórz ten sam katalog projektu albo osobny checkout zsynchronizowany przez Git.
Przeczytaj `AGENTS.md` i sprawdź `KANBAN.md`. Zadanie nie jest przypisane do OpenCode,
dopóki nie wpiszesz właściciela i nie przeniesiesz go do „W toku”.

## Dobre pierwsze zadanie: WG-006

Dodaj lokalny detektor języka i handler `detect_language`. Obecna intencja jedynie
rozpoznaje prośbę o identyfikację języka; Gate zwraca fallback, bo wykonawcy jeszcze nie ma.

Zakres:

- `src/windup_gate/specialists/language.py` — adapter wybranego modelu.
- `src/windup_gate/handlers/` — wynik lokalnej identyfikacji języka.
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

Nie ma jeszcze decyzji o bibliotece detektora. fastText jest kandydatem z planu;
sprawdź zgodność z używanym Pythonem i systemem przed dodaniem zależności.

## Alternatywa: WG-007

Dodaj baseline słów kluczowych w `src/windup_gate/baselines.py` i testy jego kontraktu.
Nie zmieniaj produkcyjnej polityki Gate przy okazji. Porównaj go na walidacji, korzystając
z tych samych etykiet. Integracja raportu wymaga też zmiany `evaluation.py` — wpisz ten zakres
przed przejęciem, jeśli inna sesja pracuje nad ewaluacją.

## Obecny kontrakt v0.1

- `Request(text, target_text=None, requires_history=False)`.
- Specjalista implementuje `predict(text) -> Prediction`.
- `Prediction`: `label`, `score`, `margin`, `model_version`, `scores`, `has_features`, `score_kind`.
- `Gate(intent, policy=None).analyze(request) -> Decision`.
- `Decision`: `request`, `route`, `reason`, `handler`, `prediction`, `completed`.
- `Policy(min_score=0.6, min_margin=0.15, max_chars=20000)`.
- `train(directory, output, seed=42)` — wyłącznie trening; nie nadpisuje modelu.
- `evaluate(directory, model_path, split="validation", ...)` — ocena intencji, nie całego zadania.

Rozszerzenia kontraktu udokumentuj tutaj. Nie zmieniaj znaczenia istniejącego `completed`.
W trakcie wspólnej pracy uzgodnij zmiany interfejsu z właścicielem zależnego zadania.

## Przykładowe polecenie dla OpenCode

> Przeczytaj AGENTS.md, README.md i KANBAN.md. Jeśli WG-006 jest wolne, przejmij je jako
> OpenCode i wykonaj według docs/opencode-handoff.md. Zachowaj cudze zmiany, dodaj testy,
> uruchom sprawdzenia z README i zaktualizuj tablicę. Nie używaj końcowego zbioru testowego
> modelu do strojenia.
