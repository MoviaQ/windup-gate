from pathlib import Path

import joblib
import numpy as np
import pytest

from windup_gate.data import load_splits
from windup_gate.specialists.embeddings import (
    EmbeddingError,
    EmbeddingIntentClassifier,
    Encoder,
)
from windup_gate.types import EMBEDDING_ARTIFACT_KIND, TFIDF_ARTIFACT_KIND

DATA = Path(__file__).resolve().parents[1] / "data" / "demo"


def fake_encoder(texts: list[str]) -> np.ndarray:
    rows = []
    for text in texts:
        vector = [0.0] * 12
        for index, character in enumerate(text.casefold()):
            vector[(ord(character) + index) % len(vector)] += 1.0
        rows.append(vector)
    return np.asarray(rows, dtype=float)


@pytest.fixture
def trained():
    rows = load_splits(DATA)["train"]
    model = EmbeddingIntentClassifier.fit(
        [row.text for row in rows],
        [row.label for row in rows],
        encoder=fake_encoder,
        model_name="fake-encoder",
        train_rows=rows,
    )
    return model, rows


def test_embedding_classifier_round_trip(trained):
    model, rows = trained
    assert model.metadata["train_count"] == len(rows)
    assert model.metadata["model_name"] == "fake-encoder"
    prediction = model.predict("Przetłumacz wiadomość na angielski")
    assert prediction.label in model.labels
    assert model.metadata["artifact_kind"] == EMBEDDING_ARTIFACT_KIND
    assert sum(prediction.scores.values()) == pytest.approx(1)
    assert prediction.score_kind == "embedding_logreg_probability"
    assert prediction.has_features


def test_embedding_artifact_round_trip(tmp_path, trained):
    model, _ = trained
    path = tmp_path / "embedding.joblib"
    model.save(path)
    loaded = EmbeddingIntentClassifier.load(path, encoder=fake_encoder)
    first = model.predict("Streść ten artykuł")
    second = loaded.predict("Streść ten artykuł")
    assert first.label == second.label
    assert first.score == pytest.approx(second.score)
    assert loaded.metadata["model_name"] == "fake-encoder"


def test_embedding_training_supports_custom_taxonomy_and_rejects_single_class():
    custom = EmbeddingIntentClassifier.fit(
        ["find file", "grep code", "what language", "detect lang", "hello", "weather"],
        ["code_search", "code_search", "detect_language", "detect_language", "other", "other"],
        encoder=fake_encoder,
        model_name="fake-encoder",
    )
    assert custom.labels == ("code_search", "detect_language", "other")

    with pytest.raises(ValueError, match="at least two"):
        EmbeddingIntentClassifier.fit(
            ["text"],
            ["only_one"],
            encoder=fake_encoder,
            model_name="fake-encoder",
        )


def test_embedding_save_never_overwrites(tmp_path, trained):
    model, _ = trained
    path = tmp_path / "embedding.joblib"
    model.save(path)
    with pytest.raises(ValueError, match="already exists"):
        model.save(path)


def test_embedding_invalid_artifact_is_rejected(tmp_path):
    path = tmp_path / "bad.joblib"
    path.write_bytes(b"not a model")
    with pytest.raises(EmbeddingError):
        EmbeddingIntentClassifier.load(path, encoder=fake_encoder)


def test_embedding_truncated_artifact_raises_embedding_error(tmp_path, trained):
    model, _ = trained
    path = tmp_path / "embedding.joblib"
    model.save(path)
    truncated = tmp_path / "trunc.joblib"
    truncated.write_bytes(path.read_bytes()[:1])
    with pytest.raises(EmbeddingError, match="Cannot load embedding artifact"):
        EmbeddingIntentClassifier.load(truncated, encoder=fake_encoder)


@pytest.mark.parametrize("bad_version", ["", "   "])
def test_embedding_artifact_rejects_blank_model_version(tmp_path, trained, bad_version):
    model, _ = trained
    path = tmp_path / "embedding.joblib"
    model.save(path)
    payload = joblib.load(path)
    payload["metadata"]["model_version"] = bad_version
    joblib.dump(payload, path)
    with pytest.raises(EmbeddingError, match="metadata"):
        EmbeddingIntentClassifier.load(path, encoder=fake_encoder)


@pytest.mark.parametrize("bad_score_kind", ["", "   ", "uncalibrated_probability"])
def test_embedding_artifact_rejects_invalid_score_kind(tmp_path, trained, bad_score_kind):
    model, _ = trained
    path = tmp_path / "embedding.joblib"
    model.save(path)
    payload = joblib.load(path)
    payload["metadata"]["score_kind"] = bad_score_kind
    joblib.dump(payload, path)
    with pytest.raises(EmbeddingError, match="score kind"):
        EmbeddingIntentClassifier.load(path, encoder=fake_encoder)


@pytest.mark.parametrize(
    "error_factory",
    [
        lambda: IndexError("truncated pickle"),
        lambda: __import__("struct").error("unpack requires a buffer"),
        lambda: __import__("zlib").error("incomplete stream"),
        lambda: __import__("zipfile").BadZipFile("File is not a zip file"),
        lambda: OverflowError("too large"),
        lambda: __import__("pickle").UnpicklingError("corrupt"),
    ],
)
def test_embedding_loader_wraps_corrupt_artifact_errors(tmp_path, monkeypatch, error_factory):
    path = tmp_path / "corrupt.joblib"
    path.write_bytes(b"x")

    def fail(_path):
        raise error_factory()

    monkeypatch.setattr("windup_gate.specialists.embeddings.joblib.load", fail)
    with pytest.raises(EmbeddingError, match="Cannot load embedding artifact"):
        EmbeddingIntentClassifier.load(path, encoder=fake_encoder)


def test_embedding_artifact_rejects_wrong_labels_and_metadata(tmp_path, trained):
    model, _ = trained
    path = tmp_path / "embedding.joblib"
    model.save(path)
    payload = joblib.load(path)
    payload["classifier"].classes_[0] = "invented"
    joblib.dump(payload, path)
    with pytest.raises(EmbeddingError):
        EmbeddingIntentClassifier.load(path, encoder=fake_encoder)

    model.save(tmp_path / "embedding2.joblib")
    payload = joblib.load(tmp_path / "embedding2.joblib")
    del payload["metadata"]["model_version"]
    joblib.dump(payload, tmp_path / "embedding2.joblib")
    with pytest.raises(EmbeddingError):
        EmbeddingIntentClassifier.load(tmp_path / "embedding2.joblib", encoder=fake_encoder)

    model.save(tmp_path / "embedding3.joblib")
    payload = joblib.load(tmp_path / "embedding3.joblib")
    payload["metadata"]["artifact_kind"] = TFIDF_ARTIFACT_KIND
    joblib.dump(payload, tmp_path / "embedding3.joblib")
    with pytest.raises(EmbeddingError, match="artifact_kind"):
        EmbeddingIntentClassifier.load(tmp_path / "embedding3.joblib", encoder=fake_encoder)


def test_encoder_must_return_one_row_per_text():
    class BadEncoder:
        def __call__(self, texts: list[str]) -> np.ndarray:
            return np.zeros((0, 4))

    with pytest.raises(ValueError):
        EmbeddingIntentClassifier.fit(
            ["a", "b", "c"],
            ["code_search", "detect_language", "other"],
            encoder=BadEncoder(),
            model_name="fake",
        )


def test_encoder_protocol_accepts_callable():
    encoder: Encoder = fake_encoder
    assert encoder(["a"]).shape == (1, 12)
