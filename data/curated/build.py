"""Build the frozen synthetic curated dataset and its split manifest.

Run from the repository root with ``.venv/bin/python data/curated/build.py``.
All examples are synthetic and were not written by a human reviewer. The split
is deterministic: for each label, group indices are ordered by
``sha256(f"{SEED}:{label}:{index}")`` and the first 15 groups go to train, the
next 5 to validation, and the last 5 to test (two variants per group).

The files are frozen before experiments. Additions require a new dataset version
and a new directory; do not edit the committed JSONL in place.
"""

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import TypedDict

from windup_gate.data import fingerprint, load_splits

CURATED_V1_LABELS = ("code_help", "detect_language", "other", "summarize", "translate")


class CuratedManifest(TypedDict):
    source: str
    seed: int
    labels: list[str]
    group_split_sizes: dict[str, int]
    rule: str
    groups: dict[str, dict[str, str]]
    split_counts: dict[str, dict[str, int]]
    file_sha256: dict[str, str]
    fingerprints: dict[str, str]


SEED = 20261208
SOURCE = "synthetic-opencode-curated-v1"
SPLITS = ("train", "validation", "test")
GROUP_SPLIT_SIZES = {"train": 15, "validation": 5, "test": 5}
OUTPUT = Path(__file__).resolve().parent

GROUPS: dict[str, list[tuple[str, ...]]] = {
    "detect_language": [
        ("W jakim języku jest ta wiadomość?", "Jakiego języka użyto w tej wiadomości?"),
        ("Rozpoznaj język tego tekstu", "Wskaż język poniższego tekstu"),
        ("Czy to norweski czy szwedzki?", "Rozpoznaj, czy tekst jest norweski czy szwedzki"),
        ("Jaki język występuje w tym dokumencie?", "Określ język dokumentu"),
        ("Zidentyfikuj język załączonego akapitu", "Podaj, w jakim języku jest ten akapit"),
        ("Sprawdź język tego zdania", "Ustal język zdania"),
        ("Czy to turecki czy azerski?", "Rozpoznaj, czy tekst jest turecki czy azerski"),
        ("Potrzebuję kodu języka dla tego fragmentu", "Zwróć kod językowy tego fragmentu"),
        ("Wykryj, w jakim języku napisano notatkę", "Jaki język ma ta notatka?"),
        ("Czy ten mail jest po niemiecku?", "Sprawdź, czy mail jest niemiecki"),
        ("Powiedz mi, jakim językiem jest ten komentarz", "Jaki język ma ten komentarz?"),
        ("Jaki to jezyk?", "Rozpoznaj jezyk tego tekstu"),
        ("Czy tekst jest francuski czy hiszpański?", "Odgadnij język tekstu"),
        ("W jakim języku jest tytuł piosenki?", "Rozpoznaj język tytułu piosenki"),
        ("Wykryj język wiadomości z forum", "Jaki język mają wpisy z forum?"),
        ("Ustal, czy to polski czy ukraiński", "Czy ten tekst jest ukraiński?"),
        ("Jaki język jest użyty w nagłówku?", "Zidentyfikuj język nagłówka"),
        ("Podaj język tej recenzji", "W jakim języku napisana jest recenzja?"),
        ("Czy to po japońsku?", "Sprawdź, w jakim języku jest to zdanie"),
        ("Rozpoznanie języka: co to za tekst?", "Jaki to język? Proszę o odpowiedź"),
        ("Czy wiadomość jest po arabsku?", "Jaki język ma ta wiadomość?"),
        ("Określ język dwóch krótkich cytatów", "Powiedz, w jakim języku są cytaty"),
        ("Jaki język słychać w tym transkrypcie?", "Rozpoznaj język transkryptu"),
        ("Czy to po portugalsku czy po hiszpańsku?", "Podaj nazwę języka tego zdania"),
        ("W jakim języku napisano ten opis produktu?", "Podaj język opisu produktu"),
    ],
    "translate": [
        ("Przetłumacz ten tekst na angielski", "Przełóż tekst na angielski"),
        (
            "Proszę o tłumaczenie maila na niemiecki",
            "Potrzebuję niemieckiego tłumaczenia maila",
        ),
        (
            "Przetłumacz zdanie z polskiego na francuski",
            "Zrób francuskie tłumaczenie zdania",
        ),
        (
            "Tłumaczenie tej instrukcji na hiszpański poproszę",
            "Przetłumacz instrukcję na hiszpański",
        ),
        ("Przełóż opis produktu na polski", "Zrób polską wersję opisu produktu"),
        ("Przetłumacz komentarz z niemieckiego", "Tłumaczenie komentarza z niemieckiego"),
        (
            "Potrzebuję tłumaczenia umowy na angielski",
            "Przygotuj angielskie tłumaczenie umowy",
        ),
        ("Przetłumacz ten akapit na ukraiński", "Przełóż akapit na ukraiński"),
        (
            "Jak powiedzieć „dziękuję” po japońsku?",
            "Przetłumacz „dziękuję” na japoński",
        ),
        (
            "Zrób tłumaczenie ulotki na czeski",
            "Przetłumacz ulotkę na czeski",
        ),
        ("Przetlumacz ten list na angielski", "Przetłumacz list na angielski prosze"),
        (
            "Przetłumacz odpowiedź z angielskiego na polski",
            "Tłumaczenie odpowiedzi z angielskiego",
        ),
        (
            "Przetłumacz opis błędu na polski",
            "Zrób polskie tłumaczenie opisu błędu",
        ),
        (
            "Czy możesz przetłumaczyć ten artykuł na francuski?",
            "Proszę przetłumaczyć artykuł na francuski",
        ),
        (
            "Tłumaczenie wiadomości z rosyjskiego na polski",
            "Przetłumacz wiadomość z rosyjskiego",
        ),
        ("Przetłumacz podtytuły na angielski", "Zrób angielskie tłumaczenie podtytułów"),
        (
            "Przełóż pytania z ankiety na niemiecki",
            "Przetłumacz pytania ankiety na niemiecki",
        ),
        ("Potrzebuję wersji angielskiej tego CV", "Przygotuj angielską wersję CV"),
        ("Przetłumacz SMS na polski", "Tłumaczenie SMS-a na polski"),
        ("Jak brzmi ten zwrot po włosku?", "Przetłumacz zwrot na włoski"),
        ("Przetłumacz tę piosenkę na polski", "Zrób polskie tłumaczenie piosenki"),
        (
            "Tłumaczenie etykiety z hiszpańskiego",
            "Przetłumacz etykietę z hiszpańskiego",
        ),
        (
            "Przełóż komentarz klienta na angielski",
            "Przetłumacz komentarz klienta na angielski",
        ),
        ("Przetłumacz krótkie ogłoszenie", "Tłumaczenie krótkiego ogłoszenia"),
        (
            "Czy da się przetłumaczyć ten dokument na niderlandzki?",
            "Przetłumacz dokument na niderlandzki",
        ),
    ],
    "summarize": [
        (
            "Streść artykuł o zmianach klimatu",
            "Przedstaw w skrócie główne tezy artykułu o klimacie",
        ),
        (
            "Podsumuj najważniejsze punkty raportu",
            "Przedstaw raport w formie głównych punktów",
        ),
        (
            "Skróć tekst do pięciu zdań",
            "Zrób krótszą wersję tekstu w pięciu zdaniach",
        ),
        ("Przygotuj streszczenie spotkania", "Podsumuj decyzje z zebrania"),
        ("Streść tę rozmowę", "Podsumuj rozmowę w kilku zdaniach"),
        (
            "Wybierz kluczowe informacje z dokumentu",
            "Wypisz kluczowe informacje z dokumentu",
        ),
        ("Podsumuj ten wątek na forum", "Streść wątek z forum"),
        (
            "Skróć opis produktu do trzech punktów",
            "Przedstaw opis produktu w trzech punktach",
        ),
        ("Streść recenzję w dwóch akapitach", "Zrób streszczenie recenzji"),
        ("Podsumuj wyniki ankiety", "Streść wyniki ankiety"),
        ("Streszcz ten list", "Podsumuj ten list krotko"),
        (
            "Przygotuj krótkie podsumowanie maila",
            "Streść maila w kilku zdaniach",
        ),
        (
            "Wypisz najważniejsze wnioski z raportu",
            "Podsumuj wnioski z raportu",
        ),
        ("Streść instrukcję obsługi", "Zrób streszczenie instrukcji obsługi"),
        ("Podsumuj zmiany w projekcie", "Streść zmiany w projekcie"),
        ("Skróć artykuł, zachowując liczby", "Zrób skrót artykułu z liczbami"),
        ("Streść komentarze pod postem", "Podsumuj komentarze pod postem"),
        ("Przygotuj podsumowanie raportu rocznego", "Streść raport roczny"),
        (
            "Podsumuj rozmowę kwalifikacyjną",
            "Streść notatki z rozmowy",
        ),
        ("Wypisz główne tezy eseju", "Streść tezy eseju"),
        (
            "Zrób krótkie podsumowanie transkryptu",
            "Streść transkrypt spotkania",
        ),
        ("Streść ogłoszenie do dwóch zdań", "Podsumuj ogłoszenie w dwóch zdaniach"),
        (
            "Podsumuj najważniejsze liczby z raportu",
            "Streść dane liczbowe z raportu",
        ),
        ("Streść historię klienta", "Zrób podsumowanie historii klienta"),
        (
            "Skróć długi opis do listy punktów",
            "Podsumuj długi opis jako listę punktów",
        ),
    ],
    "code_help": [
        (
            "Wyjaśnij błąd w tym kodzie Pythona",
            "Pomóż mi zrozumieć ten błąd Pythona",
        ),
        (
            "Napisz test jednostkowy dla tej funkcji",
            "Dodaj testy do tej funkcji",
        ),
        (
            "Dlaczego ta pętla nie kończy się?",
            "Napraw pętlę, która się nie kończy",
        ),
        (
            "Zrefaktoryzuj tę klasę JavaScript",
            "Podziel tę klasę JavaScript na mniejsze moduły",
        ),
        (
            "Znajdź błąd w zapytaniu SQL",
            "Popraw zapytanie SQL, które zwraca duplikaty",
        ),
        (
            "Co robi ta funkcja w TypeScripcie?",
            "Wyjaśnij działanie tej funkcji TypeScript",
        ),
        (
            "Dodaj obsługę błędów do tego kodu",
            "Zabezpiecz funkcję przed wyjątkami",
        ),
        (
            "Napisz skrypt w Pythonie do sortowania plików",
            "Stwórz program sortujący pliki",
        ),
        ("Pomóż debugować aplikację w Javie", "Znajdź przyczynę wyjątku w Javie"),
        (
            "Napisz testy dla endpointu REST",
            "Dodaj testy API dla tego endpointu",
        ),
        ("Wytlumacz ten blad w kodzie", "Napraw blad w funkcji Python"),
        (
            "Dlaczego ten test jednostkowy nie przechodzi?",
            "Sprawdź, czemu test się wysypuje",
        ),
        ("Zoptymalizuj tę funkcję w Go", "Przyspiesz ten kod w Go"),
        (
            "Napisz klasę w Kotlinie do walidacji",
            "Dodaj walidację w Kotlinie",
        ),
        (
            "Wyjaśnij, co robi ten fragment kodu",
            "Opisz działanie tego fragmentu",
        ),
        (
            "Popraw literówkę w nazwie zmiennej",
            "Zmień nazwę zmiennej na poprawną",
        ),
        (
            "Jak napisać rekurencję w Rust?",
            "Pokaż przykład rekurencji w Rust",
        ),
        (
            "Sprawdź, czy ta funkcja ma wyciek pamięci",
            "Znajdź wyciek pamięci w kodzie",
        ),
        (
            "Dodaj typy do tego pliku TypeScript",
            "Uzupełnij typy w pliku TypeScript",
        ),
        (
            "Napisz dokumentację dla tej funkcji",
            "Dodaj docstring do funkcji",
        ),
        (
            "Dlaczego program zużywa tyle RAM?",
            "Znajdź przyczynę wysokiego zużycia pamięci",
        ),
        ("Popraw formatowanie tego kodu", "Sformatuj ten plik Python"),
        (
            "Napisz zapytanie SQL zwracające aktywnych użytkowników",
            "Stwórz zapytanie SQL o aktywnych użytkowników",
        ),
        ("Pomóż napisać makro w Excelu", "Napisz makro VBA do raportu"),
        ("Znajdź podatność w tym kodzie", "Sprawdź bezpieczeństwo tej funkcji"),
    ],
    "other": [
        ("Jaka będzie pogoda w weekend?", "Czy jutro będzie słonecznie?"),
        (
            "Napisz przepis na ciasto",
            "Podaj przepis na obiad",
        ),
        (
            "Przetłumacz ofertę i napisz mail zwrotny",
            "Przełóż wiadomość, a potem odpowiedz na nią",
        ),
        (
            "Streść raport i przygotuj prezentację",
            "Podsumuj raport, a następnie zrób z niego slajdy",
        ),
        (
            "Nie tłumacz tekstu, policz znaki",
            "Zamiast streszczenia podaj liczbę słów",
        ),
        ("Napisz opowiadanie o podróży", "Ułóż krótki wiersz o deszczu"),
        ("Wykonaj ponownie poprzednią operację", "Powtórz poprzednie polecenie"),
        (
            "Kontynuuj z miejsca, w którym skończyliśmy",
            "Dokończ poprzednie zadanie",
        ),
        ("Jak masz na imię?", "Kim jesteś?"),
        ("Dzień dobry, jak leci?", "Hej, jak minął dzień?"),
        (
            "Zamów pizzę na jutro wieczorem",
            "Zarezerwuj bilet na pociąg",
        ),
        ("Napisz podanie o urlop", "Przygotuj wniosek o urlop"),
        (
            "Przetłumacz i streść ten sam dokument",
            "Najpierw streść, potem przetłumacz artykuł",
        ),
        (
            "Napisz kod i wyjaśnij go po angielsku",
            "Stwórz funkcję, przetłumacz komentarz i dodaj testy",
        ),
        (
            "Dlaczego niebo jest niebieskie?",
            "Wyjaśnij, skąd bierze się tęcza",
        ),
        (
            "Nie streść tego, tylko wypisz autorów",
            "Bez streszczania podaj spis autorów",
        ),
        (
            "Jakie są najlepsze restauracje w Krakowie?",
            "Poleć hotel w Gdańsku",
        ),
        (
            "Zmień ton tej wiadomości na formalny",
            "Popraw styl tego maila",
        ),
        ("Policz, ile to będzie kosztować", "Oblicz budżet projektu"),
        (
            "Przypomnij mi o spotkaniu jutro",
            "Ustaw przypomnienie na piątek",
        ),
        (
            "Napisz odpowiedź na tego maila",
            "Zredaguj odpowiedź dla klienta",
        ),
        (
            "Streść, przetłumacz i wyślij raport",
            "Przygotuj streszczenie, tłumaczenie i wyślij",
        ),
        (
            "Zrób tak jak ostatnio, ale krócej",
            "Jak poprzednio, tylko po angielsku",
        ),
        (
            "Czy możesz mi doradzić, jaki telefon kupić?",
            "Który laptop będzie lepszy?",
        ),
        ("Zagraj coś spokojnego", "Włącz muzykę"),
    ],
}


def group_split(label: str, index: int) -> str:
    """Order groups by a stable hash; keep exact 15/5/5 per label."""
    ordered = sorted(
        range(len(GROUPS[label])),
        key=lambda item: hashlib.sha256(f"{SEED}:{label}:{item}".encode()).hexdigest(),
    )
    position = ordered.index(index)
    boundary = 0
    for split in SPLITS:
        boundary += GROUP_SPLIT_SIZES[split]
        if position < boundary:
            return split
    raise AssertionError(f"Group {label}-{index} has no split")


def rows_for(split: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for label in CURATED_V1_LABELS:
        for index in range(len(GROUPS[label])):
            if group_split(label, index) != split:
                continue
            for variant, text in enumerate(GROUPS[label][index]):
                rows.append(
                    {
                        "id": f"curated-{label}-{index:02d}-{variant}",
                        "text": text,
                        "label": label,
                        "group_id": f"curated-{label}-{index:02d}",
                        "source": SOURCE,
                    }
                )
    return rows


def build_dataset(output: Path = OUTPUT, *, force: bool = False) -> CuratedManifest:
    targets = [output / f"{split}.jsonl" for split in SPLITS] + [output / "manifest.json"]
    existing = [path for path in targets if path.exists()]
    if existing and not force:
        joined = ", ".join(str(path) for path in existing)
        raise FileExistsError(
            f"Refusing to overwrite frozen curated dataset files ({joined}). "
            "Pass --force to regenerate intentionally."
        )
    if set(GROUPS) != set(CURATED_V1_LABELS):
        raise ValueError("GROUPS keys do not match CURATED_V1_LABELS")
    for label, groups in GROUPS.items():
        if len(groups) != sum(GROUP_SPLIT_SIZES.values()):
            raise ValueError(f"Unexpected group count for {label}")
        if not all(len(group) == 2 for group in groups):
            raise ValueError(f"Expected 2 variants per group for {label}")

    output.mkdir(parents=True, exist_ok=True)
    file_sha256: dict[str, str] = {}
    groups_manifest: dict[str, dict[str, str]] = {}
    counts: dict[str, dict[str, int]] = {}
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        staging = Path(tmp)
        for split in SPLITS:
            rows = rows_for(split)
            text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
            (staging / f"{split}.jsonl").write_text(text, encoding="utf-8")
            counts[split] = {
                label: sum(row["label"] == label for row in rows) for label in CURATED_V1_LABELS
            }
            file_sha256[split] = hashlib.sha256(text.encode("utf-8")).hexdigest()
        for label in CURATED_V1_LABELS:
            groups_manifest[label] = {
                f"{label}-{index:02d}": group_split(label, index)
                for index in range(len(GROUPS[label]))
            }
        loaded = load_splits(staging)
        manifest: CuratedManifest = {
            "source": SOURCE,
            "seed": SEED,
            "labels": list(CURATED_V1_LABELS),
            "group_split_sizes": GROUP_SPLIT_SIZES,
            "rule": (
                "For each label, order group indices by sha256(f'{seed}:{label}:{index}'); "
                "first 15 groups -> train, next 5 -> validation, last 5 -> test."
            ),
            "groups": groups_manifest,
            "split_counts": counts,
            "file_sha256": file_sha256,
            "fingerprints": {split: fingerprint(loaded[split]) for split in SPLITS},
        }
        (staging / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        names = (*(f"{split}.jsonl" for split in SPLITS), "manifest.json")
        backup = staging / "backup"
        backup.mkdir()
        backed_up: set[str] = set()
        replaced: list[str] = []
        try:
            for name in names:
                target = output / name
                if target.is_file() or target.is_symlink():
                    shutil.copy2(target, backup / name, follow_symlinks=False)
                    backed_up.add(name)
                (staging / name).replace(target)
                replaced.append(name)
        except BaseException:
            for name in reversed(replaced):
                target = output / name
                if name in backed_up:
                    (backup / name).replace(target)
                else:
                    target.unlink(missing_ok=True)
            raise
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=OUTPUT,
        help="Target directory for generated JSONL files and manifest.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing frozen dataset files.",
    )
    args = parser.parse_args(argv)
    try:
        manifest = build_dataset(args.output, force=args.force)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    for split in SPLITS:
        print(split, manifest["split_counts"][split], manifest["fingerprints"][split])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
