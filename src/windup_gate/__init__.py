"""Local classifiers and explicit routing before generative models."""

from windup_gate.config import ConfigError, GateConfig, SpecialistConfig, build_gate, load_config
from windup_gate.gate import Gate
from windup_gate.policy import Policy
from windup_gate.specialists.base import (
    LocalSpecialist,
    SpecialistError,
    SpecialistInputError,
    SpecialistRuntimeError,
)
from windup_gate.types import (
    ContextItem,
    Decision,
    LanguagePrediction,
    Prediction,
    Request,
    Router,
    SpecialistOutcome,
    serialize_decision,
)

__all__ = [
    "ConfigError",
    "ContextItem",
    "Decision",
    "Gate",
    "GateConfig",
    "LanguagePrediction",
    "LocalSpecialist",
    "Policy",
    "Prediction",
    "Request",
    "Router",
    "SpecialistConfig",
    "SpecialistError",
    "SpecialistInputError",
    "SpecialistOutcome",
    "SpecialistRuntimeError",
    "build_gate",
    "load_config",
    "serialize_decision",
]
__version__ = "0.1.0"
