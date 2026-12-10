# 12. Odporność klasyfikatorów tekstu i testowanie zachowania (draft)

Data: 2026-12-08. Źródła: wyszukiwanie webowe w tej sesji; linki tylko z wyników.
Liczby oznaczone „według abstraktu/tekstu” to nie nasze pomiary. Draft do pliku 03;
nie zmienia decyzji, kodu ani `KANBAN.md`.

## A. Testowanie zachowania, nie tylko accuracy

1. **Beyond Accuracy: Behavioral Testing of NLP Models with CheckList** (Ribeiro, Wu, Guestrin, Singh; ACL 2020) https://arxiv.org/abs/2005.04118
   co daje: black-boxowa macierz „capability × test type”: MFT (przykłady z etykietą), INV (perturbacja zachowuje etykietę), DIR (etykieta ma się zmienić w przewidywalny sposób).
   jak użyć: dla Gate capability = pięć intencji, negacja, literówki, diakrytyki, długość; INV dla literówek i braku diakrytyków, DIR dla negacji („nie tłumacz...”).
   zastrzeżenie: testy pisze człowiek; to metodyka myślenia, nie gotowy benchmark; wynik zależy od pomysłów autorów testów.

2. **Evaluating Models' Local Decision Boundaries via Contrast Sets** (Gardner i in.; Findings EMNLP 2020) https://arxiv.org/abs/2004.02709
   co daje: minimalna ręczna zmiana testu, która zmienia złotą etykietę; mierzy lokalną granicę decyzji, nie inwariancję.
   jak użyć: do każdego testowego polecenia dopisz „prawie to samo, inna intencja” (np. „streść i przetłumacz” → `other`).
   zastrzeżenie: pracochłonne; kontrasty wymagają sprawdzenia przez drugą osobę; wynik nie zastępuje testu inwariancji.

## B. Ataki, szum i obfuskacja

3. **TextAttack: A Framework for Adversarial Attacks, Data Augmentation, and Adversarial Training in NLP** (Morris i in.; EMNLP 2020 demo) https://arxiv.org/abs/2005.05909
   co daje: framework: goal function, constraints, transformation, search; 16 ataków, augmentacja i adversarial training.
   jak użyć: podłącz `predict_proba` Gate, uruchom 2–3 czarnoskrzynkowe przepisy (deepwordbug, pruthi-typo, textbugger) na małej próbce.
   zastrzeżenie: część transformacji zakłada angielski/WordNet lub embeddingi; dla polskiego i TF-IDF wiele ataków będzie bez sensu – wybieraj świadomie.

4. **Token-Modification Adversarial Attacks for Natural Language Processing: A Survey** (arXiv 2103.00676, 2021) https://arxiv.org/html/2103.00676v3
   co daje: jednolity opis ataków: goal, transformations, search, constraints; pozwala porównywać rodziny zamiast kopiować 16 przepisów.
   jak użyć: wybierz 3 rodziny testów: char-level (literówki), word-swap, insertion – każdą osobno.
   zastrzeżenie: przegląd, nie narzędzie; wyniki różnych prac nie są porównywalne między sobą.

5. **Bad Characters: Imperceptible NLP Attacks** (Boucher, Shumailov, Anderson, Papernot; IEEE S&P 2022) https://arxiv.org/abs/2106.09898
   co daje: niewidzialne znaki, homoglify, reorderings, deletions; według abstraktu jedna iniekcja istotnie szkodzi, trzy potrafią „funkcjonalnie złamać” model.
   jak użyć: test przed tokenizerem: wstaw zero-width space, cyrylickie „а”/„е” do polecenia; jeśli wynik się zmienia, sanitizacja Unicode jest tańsza niż augmentacja.
   zastrzeżenie: celowy atak, nie naturalny szum; to problem warstwy wejścia, nie modelu.

6. **Synthetic and Natural Noise Both Break Neural Machine Translation** (Belinkov i Bisk; ICLR 2018) https://arxiv.org/abs/1711.02173
   co daje: szum syntetyczny i naturalny psują NMT; model trenowany na jednym typie szumu nie przenosi na inny; trening na mieszance pomaga (według abstraktu).
   jak użyć: augmentuj Gate mieszanką typów (diakrytyki, swap, klawiatura), a testuj osobno na każdym typie.
   zastrzeżenie: NMT, nie klasyfikacja; według tabeli BLEU francuskiego charCNN spadł z 42,5 przy czystym do 1,7 przy losowym szumie – skala nie przenosi się 1:1.

## C. Polski: diakrytyki i literówki

7. **PL-Guard: Benchmarking Language Model Safety for Polish** (ACL BSNLP 2025) https://aclanthology.org/2025.bsnlp-1.4.pdf
   co daje: polski benchmark safety + wersja adversarialna z kontrolowanymi perturbacjami: usuwanie diakrytyków, literówki, OCR, swapy znaków; średni znormalizowany Levenshtein ~8,1% (według tekstu).
   jak użyć: skopiuj listę typów perturbacji do własnego generatora; to najbliższy polski protokół, jaki znaleźliśmy.
   zastrzeżenie: zadanie safety (15 kategorii), nie intencje; sprawdź licencję i dostępność danych, zanim użyjesz czegokolwiek.

8. **Diacritics Restoration using BERT with Analysis on Czech language** (Náplava, Straka, Straková; PBML 2021) https://ufal.mff.cuni.cz/pbml/116/art-naplava-straka-strakova.pdf
   co daje: przywracanie diakrytyków w 12 językach; polski 99,66% alpha-word accuracy (według tabeli).
   jak użyć: alternatywa dla augmentacji, jeśli brak diakrytyków psuje Gate: preprocessing przywraca znaki; ale zmienia tekst wejściowy, więc musi być jawną decyzją.
   zastrzeżenie: przywracanie jest wieloznaczne („sąd” vs „sad”), błąd 0,34% może zmienić intencję; to nie zamienia testu odporności.

## D. Skróty, przesunięcie rozkładu, augmentacja

9. **Shortcut Learning in Deep Neural Networks** (Geirhos i in.; Nature Machine Intelligence 2020) https://arxiv.org/abs/2004.07780
    co daje: wspólny mechanizm awarii: model uczy reguł działających na benchmarku, które nie przenoszą się poza rozkład.
    jak użyć: każdy test odporności traktuj jako test OOD; jeśli spada, pytaj, jaki skrót model wykorzystywał (długość, słowo kluczowe, diakrytyki).
    zastrzeżenie: perspective głównie wizyjna; nie daje procedury pomiaru.

10. **Benchmarking the Covariate Shift Robustness of Open-world Intent Classification Approaches** (AACL 2022 short) https://aclanthology.org/2022.aacl-short.3.pdf
    co daje: nowe zbiory CLINC14-COV i HWU12-COV do testu przesunięcia kowariancyjnego w klasyfikacji intencji; modele tracą 8–12 pkt accuracy i 18–20 pkt F1 (według tekstu).
    jak użyć: wzorzec budowy OOD-testu: in-scope przykłady z innego źródła/parafraz niż trening, nie tylko nowe intencje.
    zastrzeżenie: angielski, inne intencje; dla naszych pięciu klas trzeba taki zbiór zbudować samemu.

11. **On the Robustness of Intent Classification and Slot Labeling in Goal-oriented Dialog Systems to Real-world Noise** (Sengupta, Krone, Mansour; NLP4ConvAI 2021) https://aclanthology.org/2021.nlp4convai-1.7.pdf
    co daje: BERTowa klasyfikacja intencji i slotów traci na szumie z realnego ruchu (literówki, punctuacja); augmentacja szumem pomaga tylko częściowo.
    jak użyć: potraktuj listę typów szumu jako gotową listę testów; sprawdź, które występują w polskich poleceniach.
    zastrzeżenie: angielskie ATIS/Snips, joint IC+SL; liczby nie przenoszą się na nasze dane.

12. **Learning the Difference that Makes a Difference with Counterfactually-Augmented Data** (Kaushik, Hovy, Lipton; ICLR 2020) https://arxiv.org/abs/1909.12434
    co daje: człowiek minimalnie rewiduje dokument pod kontrfaktyczną etykietę; klasyfikatory z oryginału mylą się na kontrfaktach i odwrotnie, a trening na obu zmniejsza zależność od cech pozornych (według abstraktu).
    jak użyć: dla kilkudziesięciu przykładów Gate napisz minimalne pary „to samo zdanie, inna intencja” (dodaj „i streść”, zmień czasownik) i dodaj do `train`.
    zastrzeżenie: wymaga człowieka lub LLM + weryfikacji; drogie; nie skaluje się samo.

## E. Tekst mieszany i prompt injection

13. **Call Larisa Ivanovna: Code-Switching Fools Multilingual NLU Models** (Birshert i Artemova, 2021) https://arxiv.org/pdf/2109.14350
    co daje: word-level atak code-switchingiem obniża intent accuracy z 98% do 88% (pełny model) i z 92% do 77% (zero-shot); adversarial pre-training częściowo pomaga (według tekstu).
    jak użyć: test „tekst mieszany”: wstaw angielskie słowa/fragmenty w polskie polecenie i mierz intencję; osobno mierz detekcję języka.
    zastrzeżenie: modele mBERT/XLM-R i testy z MultiATIS++; nie zakładaj tych samych spadków dla polskiego.

14. **Not what you've signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection** (Greshake i in.; AISec 2023) https://arxiv.org/abs/2302.12173
    co daje: dane ≠ instrukcje; treść dokumentu/strony może zawierać polecenia, które LLM wykona; wstrzyknięcie pośrednie może sterować aplikacją.
    jak użyć: osobna bramka przy integracji z wykonawcą: tekst użytkownika i `target_text` są danymi, nie instrukcjami; testuj, czy model wykonuje polecenie ukryte w tekście docelowym.
    zastrzeżenie: to nie test klasyfikatora intencji; Gate sam tylko klasyfikuje, ryzyko pojawia się, gdy tekst trafia do LLM lub narzędzi.

## F. Konkretny zestaw testów odporności dla Gate

Każdy test na tych samych przykładach co pomiar bazowy, jedna transformacja na raz.

| Test | Transformacja | Oczekiwanie | Co mierzyć |
|---|---|---|---|
| literówki | 1–2 edycje/słowo: swap, delete, insert, klawiatura | inwariancja | accuracy, % zmiany predykcji |
| brak diakrytyków | ą→a, ł→l, ż→z ... | inwariancja (dla `detect_language` licz osobno) | jw. + per klasa |
| szyk zdania | przestawienie fraz / parafraza składniowa | inwariancja | jw. |
| negacja | dodaj/usuń „nie”, zaprzecz czasownik | kierunkowe: etykieta może się zmienić | czy model rozpoznaje negację |
| tekst mieszany | polski + angielskie słowa/fragmenty | inwariancja intencji | accuracy, fallback % |
| długie wejście | polecenie + ogon 500/2000 słów z `target_text` | inwariancja | czy wynik zależy od pozycji i długości |
| obfuskacja | zero-width, homoglify cyrylickie, BOM | po sanitizacji inwariancja | czy Unicode zmienia wynik |

Zasady: pojedyncze transformacje przed kombinacjami; nie mieszaj inwariancji
i oczekiwań kierunkowych; fallback to wynik, nie porażka – raportuj osobno.

## G. Jak raportować

| test | n | clean acc | po transformacji | Δ pp | 95% CI | % zmienionych predykcji | fallback % |
|---|---|---|---|---|---|---|---|

- Jeden wiersz na test i klasę; żadnej średniej ważonej bez podanych wag.
- Przedział: bootstrap po parach przykładów albo McNemar; przy n=50 różnice < ~15 pp to szum (patrz 03, sekcja D).
- Zapisz konfigurację: wersję danych, modelu, seed, kod transformacji, datę; raport ma być odtwarzalny.

## Ograniczenia tego draftu

- Streszczenia/strony prac; pełnych tekstów nie czytano systematycznie; liczby „według abstraktu/tekstu”.
- Nie znaleźliśmy polskiego zbioru intencji z naturalnym szumem; PL-Guard to safety, nie intencje.

## Pytania otwarte

- Czy szyk zdania testować ręcznymi szablonami czy parafrazą LLM? Parafraza zmienia więcej niż szyk.
