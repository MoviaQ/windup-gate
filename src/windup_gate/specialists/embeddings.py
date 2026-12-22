"""Optional embedding-based intent classifier for the WG-013 comparison.

The encoder is deliberately injected. Tests and callers can use a light local
encoder without installing PyTorch. The default loader uses a trusted local
sentence-transformers model and never downloads during prediction.
"""

import importlib
import platform
from collections.abc import Callable
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import sklearn
from sklearn.linear_model import LogisticRegression

from windup_gate.data import fingerprint, parse_declared_labels
from windup_gate.specialists.base import ARTIFACT_LOAD_ERRORS
from windup_gate.text import normalized_text
from windup_gate.types import EMBEDDING_ARTIFACT_KIND, Prediction

Encoder = Callable[[list[str]], np.ndarray]


class EmbeddingError(ValueError):
    """The encoder, artifact, or dependency is unavailable."""


class EmbeddingIntentClassifier:
    def __init__(
        self,
        classifier: LogisticRegression,
        encoder: Encoder,
        metadata: dict[str, Any],
    ):
        self.classifier = classifier
        self.encoder = encoder
        self.metadata = metadata
        self.labels: tuple[str, ...] = tuple(sorted(str(label) for label in classifier.classes_))

    @classmethod
    def fit(
        cls,
        texts: list[str],
        labels: list[str],
        *,
        encoder: Encoder,
        model_name: str,
        seed: int = 42,
        train_rows: list[Any] | None = None,
    ) -> "EmbeddingIntentClassifier":
        if len(texts) != len(labels) or not texts:
            raise ValueError("texts and labels must be nonempty and equally long")
        if any(not isinstance(label, str) or not label.strip() for label in labels):
            raise ValueError("labels must be nonempty strings")
        sorted_labels = sorted(set(labels))
        if len(sorted_labels) < 2:
            raise ValueError("Training requires at least two distinct labels")
        vectors = np.asarray(encoder(texts), dtype=float)
        if vectors.ndim != 2 or vectors.shape[0] != len(texts):
            raise ValueError("Encoder must return a 2D matrix with one row per text")
        classifier = LogisticRegression(C=4.0, max_iter=1000, random_state=seed)
        classifier.fit(vectors, labels)
        train_hash = fingerprint(train_rows) if train_rows is not None else ""
        metadata = {
            "artifact_kind": EMBEDDING_ARTIFACT_KIND,
            "labels": sorted_labels,
            "model_version": f"embedding-logreg-v1-{train_hash[:12] or 'unknown'}",
            "model_name": model_name,
            "train_fingerprint": train_hash,
            "train_count": len(texts),
            "seed": seed,
            "sklearn_version": sklearn.__version__,
            "python_version": platform.python_version(),
            "score_kind": "embedding_logreg_probability",
            "config": {"C": 4.0, "encoder": model_name},
        }
        return cls(classifier, encoder, metadata)

    @property
    def model_version(self) -> str:
        return self.metadata["model_version"]

    def predict(self, text: str) -> Prediction:
        vectors = np.asarray(self.encoder([text]), dtype=float)
        if vectors.ndim != 2 or vectors.shape[0] != 1:
            raise EmbeddingError("Encoder must return one vector for one text")
        probabilities = self.classifier.predict_proba(vectors)[0]
        scores = {
            str(label): float(score)
            for label, score in zip(self.classifier.classes_, probabilities, strict=True)
        }
        ranked = sorted(scores, key=lambda label: scores[label], reverse=True)
        label = ranked[0]
        return Prediction(
            label=label,
            score=scores[label],
            margin=scores[label] - scores[ranked[1]],
            model_version=self.model_version,
            scores=scores,
            # Embeddings produce a vector for any nonempty text; there is no
            # vocabulary-based unknown-token guard here.
            has_features=bool(normalized_text(text)),
            score_kind=self.metadata["score_kind"],
        )

    def save(self, path: Path) -> None:
        path = Path(path)
        if path.exists():
            raise ValueError(f"Output already exists: {path}; choose a new model path")
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "schema_version": 1,
                "classifier": self.classifier,
                "metadata": self.metadata,
            },
            path,
        )

    @classmethod
    def load(cls, path: Path, *, encoder: Encoder | None = None) -> "EmbeddingIntentClassifier":
        try:
            artifact = joblib.load(path)
        except (*ARTIFACT_LOAD_ERRORS, ImportError) as exc:
            raise EmbeddingError(f"Cannot load embedding artifact {path}: {exc}") from exc
        if not isinstance(artifact, dict) or artifact.get("schema_version") != 1:
            raise EmbeddingError(f"Unsupported embedding schema in {path}")
        classifier = artifact.get("classifier")
        metadata = artifact.get("metadata")
        if not isinstance(classifier, LogisticRegression) or not isinstance(metadata, dict):
            raise EmbeddingError(f"Invalid embedding payload in {path}")
        artifact_kind = metadata.get("artifact_kind")
        if artifact_kind is not None and artifact_kind != EMBEDDING_ARTIFACT_KIND:
            raise EmbeddingError(
                f"Expected artifact_kind={EMBEDDING_ARTIFACT_KIND!r}, got {artifact_kind!r}"
            )
        if metadata.get("sklearn_version") != sklearn.__version__:
            raise EmbeddingError("scikit-learn version differs; refit the embedding model")
        model_version = metadata.get("model_version")
        if not isinstance(model_version, str) or not model_version.strip():
            raise EmbeddingError("Missing embedding model metadata")
        score_kind = metadata.get("score_kind")
        if not isinstance(score_kind, str) or score_kind != "embedding_logreg_probability":
            raise EmbeddingError("Invalid embedding score kind")
        try:
            labels = {str(label) for label in classifier.classes_}
        except AttributeError as exc:
            raise EmbeddingError("Embedding classifier is not fitted") from exc
        if len(labels) < 2:
            raise EmbeddingError("Embedding classifier must define at least two distinct labels")
        try:
            declared = parse_declared_labels(metadata)
        except ValueError as exc:
            raise EmbeddingError(str(exc)) from exc
        if declared is not None and declared != labels:
            raise EmbeddingError("Embedding labels differ from artifact metadata")
        model_name = metadata.get("model_name")
        if not isinstance(model_name, str) or not model_name.strip():
            raise EmbeddingError("Missing encoder model name")
        if encoder is None:
            try:
                sentence_encoder = importlib.import_module(
                    "sentence_transformers"
                ).SentenceTransformer(model_name, local_files_only=True)
            except ImportError as exc:
                raise EmbeddingError(
                    "sentence-transformers is missing; install the embeddings extra"
                ) from exc
            except (OSError, ValueError, RuntimeError) as exc:
                raise EmbeddingError(
                    f"Cannot load local encoder {model_name}: {exc}; "
                    "prepare it explicitly, prediction must not download"
                ) from exc

            def encode(texts: list[str]) -> np.ndarray:
                return np.asarray(
                    sentence_encoder.encode(texts, normalize_embeddings=True),
                    dtype=float,
                )

            encoder = encode
        loaded_metadata = dict(metadata)
        loaded_metadata.setdefault("labels", sorted(labels))
        return cls(classifier, encoder, loaded_metadata)
