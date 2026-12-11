"""Optional embedding-based intent classifier for the WG-013 comparison.

The encoder is deliberately injected. Tests and callers can use a light local
encoder without installing PyTorch. The default loader uses a trusted local
sentence-transformers model and never downloads during prediction.
"""

import platform
from collections.abc import Callable
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import sklearn
from sklearn.linear_model import LogisticRegression

from windup_gate.data import fingerprint, normalized_text
from windup_gate.types import LABELS, Prediction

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
        if set(labels) != set(LABELS):
            raise ValueError("Training labels must match the current taxonomy")
        vectors = np.asarray(encoder(texts), dtype=float)
        if vectors.ndim != 2 or vectors.shape[0] != len(texts):
            raise ValueError("Encoder must return a 2D matrix with one row per text")
        classifier = LogisticRegression(C=4.0, max_iter=1000, random_state=seed)
        classifier.fit(vectors, labels)
        train_hash = fingerprint(train_rows) if train_rows is not None else ""
        metadata = {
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
            model_version=self.metadata["model_version"],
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
        except (OSError, ValueError, EOFError, KeyError, TypeError, AttributeError) as exc:
            raise EmbeddingError(f"Cannot load embedding artifact {path}: {exc}") from exc
        if not isinstance(artifact, dict) or artifact.get("schema_version") != 1:
            raise EmbeddingError(f"Unsupported embedding schema in {path}")
        classifier = artifact.get("classifier")
        metadata = artifact.get("metadata")
        if not isinstance(classifier, LogisticRegression) or not isinstance(metadata, dict):
            raise EmbeddingError(f"Invalid embedding payload in {path}")
        if metadata.get("sklearn_version") != sklearn.__version__:
            raise EmbeddingError("scikit-learn version differs; refit the embedding model")
        if not isinstance(metadata.get("model_version"), str) or not isinstance(
            metadata.get("score_kind"), str
        ):
            raise EmbeddingError("Missing embedding model metadata")
        try:
            labels = {str(label) for label in classifier.classes_}
        except AttributeError as exc:
            raise EmbeddingError("Embedding classifier is not fitted") from exc
        if labels != set(LABELS):
            raise EmbeddingError("Embedding labels differ from the current taxonomy")
        model_name = metadata.get("model_name")
        if not isinstance(model_name, str) or not model_name.strip():
            raise EmbeddingError("Missing encoder model name")
        if encoder is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:
                raise EmbeddingError(
                    "sentence-transformers is missing; install the embeddings extra"
                ) from exc
            try:
                sentence_encoder = SentenceTransformer(model_name, local_files_only=True)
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
        return cls(classifier, encoder, metadata)
