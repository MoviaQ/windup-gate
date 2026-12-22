"""Inference from an explicitly supplied, trusted local model artifact."""

from pathlib import Path
from typing import Any

import joblib
import sklearn
from sklearn.calibration import CalibratedClassifierCV
from sklearn.pipeline import Pipeline

from windup_gate.data import parse_declared_labels
from windup_gate.specialists.base import ARTIFACT_LOAD_ERRORS
from windup_gate.types import TFIDF_ARTIFACT_KIND, Prediction


class ModelError(ValueError):
    """A local model is absent, corrupt, or incompatible."""


def _validated_pipeline(pipeline: Any) -> set[str]:
    try:
        labels = {str(label) for label in pipeline.classes_}
        vectorizer = pipeline.named_steps["tfidf"]
        features = vectorizer.transform(["validation"])
        pipeline.named_steps["classifier"].predict_proba(features)
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise ModelError("Model pipeline is not fitted or has an invalid structure") from exc
    if len(labels) < 2:
        raise ModelError("Model pipeline must define at least two distinct labels")
    return labels


class IntentClassifier:
    def __init__(self, pipeline: Any, base_pipeline: Pipeline, metadata: dict[str, Any]):
        self.pipeline = pipeline
        self.base_pipeline = base_pipeline
        self.metadata = metadata
        self.labels: tuple[str, ...] = tuple(sorted(str(label) for label in pipeline.classes_))

    @classmethod
    def load(cls, path: Path) -> "IntentClassifier":
        # joblib uses pickle: callers must only load artifacts they trust.
        try:
            artifact = joblib.load(path)
        except (*ARTIFACT_LOAD_ERRORS, ImportError) as exc:
            raise ModelError(f"Cannot load model {path}: {exc}") from exc
        if not isinstance(artifact, dict) or artifact.get("schema_version") not in (1, 2):
            raise ModelError(f"Unsupported model schema in {path}")
        schema_version = artifact["schema_version"]
        metadata = artifact.get("metadata")
        pipeline = artifact.get("pipeline")
        if not isinstance(metadata, dict):
            raise ModelError(f"Invalid model payload in {path}")
        artifact_kind = metadata.get("artifact_kind")
        if artifact_kind is not None and artifact_kind != TFIDF_ARTIFACT_KIND:
            raise ModelError(
                f"Expected artifact_kind={TFIDF_ARTIFACT_KIND!r}, got {artifact_kind!r}"
            )
        if metadata.get("sklearn_version") != sklearn.__version__:
            raise ModelError("scikit-learn version differs; retrain with the current environment")
        model_version = metadata.get("model_version")
        if not isinstance(model_version, str) or not model_version.strip():
            raise ModelError("Missing model version")
        metadata = dict(metadata)
        if schema_version == 1:
            score_kind = metadata.get("score_kind", "uncalibrated_probability")
            if not isinstance(score_kind, str) or score_kind != "uncalibrated_probability":
                raise ModelError("Invalid score kind")
        else:
            score_kind = metadata.get("score_kind")
            if score_kind != "sigmoid_calibrated_probability":
                raise ModelError(
                    "Calibrated artifact must declare score_kind='sigmoid_calibrated_probability'"
                )
        metadata["score_kind"] = score_kind
        try:
            declared = parse_declared_labels(metadata)
        except ValueError as exc:
            raise ModelError(str(exc)) from exc

        if schema_version == 1:
            if not isinstance(pipeline, Pipeline):
                raise ModelError(f"Invalid model payload in {path}")
            base_pipeline = pipeline
            base_labels = _validated_pipeline(base_pipeline)
            if declared is not None and base_labels != declared:
                raise ModelError("Model labels differ from artifact metadata")
        else:
            base_pipeline = artifact.get("base_pipeline")
            if not isinstance(pipeline, CalibratedClassifierCV) or not isinstance(
                base_pipeline, Pipeline
            ):
                raise ModelError(f"Invalid model payload in {path}")
            base_labels = _validated_pipeline(base_pipeline)
            if declared is not None and base_labels != declared:
                raise ModelError("Model labels differ from artifact metadata")
            try:
                classes = getattr(pipeline, "classes_", None)
                if classes is None:
                    raise AttributeError("missing classes_")
                labels = {str(label) for label in classes}
                probabilities = pipeline.predict_proba(["validation"])
            except (AttributeError, KeyError, TypeError, ValueError) as exc:
                raise ModelError("Calibrated model is not fitted or is invalid") from exc
            if labels != base_labels or probabilities.shape != (1, len(base_labels)):
                raise ModelError("Calibrated model labels differ from base pipeline")
        metadata.setdefault("labels", sorted(base_labels))
        return cls(pipeline, base_pipeline, metadata)

    @property
    def model_version(self) -> str:
        return self.metadata["model_version"]

    def predict(self, text: str) -> Prediction:
        features = self.base_pipeline.named_steps["tfidf"].transform([text])
        probabilities = self.pipeline.predict_proba([text])[0]
        scores = {
            str(label): float(score)
            for label, score in zip(self.pipeline.classes_, probabilities, strict=True)
        }
        ranked = sorted(scores, key=lambda label: scores[label], reverse=True)
        label = ranked[0]
        return Prediction(
            label=label,
            score=scores[label],
            margin=scores[label] - scores[ranked[1]],
            model_version=self.model_version,
            scores=scores,
            has_features=bool(features.nnz),
            score_kind=self.metadata["score_kind"],
        )
