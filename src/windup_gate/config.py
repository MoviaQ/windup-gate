"""Load local gate.toml configuration using Python's built-in tomllib."""

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from windup_gate.gate import Gate
from windup_gate.policy import Policy
from windup_gate.specialists.base import LocalSpecialist
from windup_gate.specialists.intent import IntentClassifier, ModelError
from windup_gate.specialists.language import WindupLanguageSpecialist

DEFAULT_ROUTER_MODEL = Path("models/intent.joblib")
SUPPORTED_SPECIALIST_KINDS = frozenset({"windup_language"})

_TOP_LEVEL_KEYS = frozenset({"router", "policy", "specialists"})
_ROUTER_KEYS = frozenset({"model"})
_POLICY_KEYS = frozenset(
    {
        "min_score",
        "min_margin",
        "enrich_min_score",
        "enrich_min_margin",
        "max_chars",
        "max_context_chars",
        "max_context_items",
        "fallback_label",
        "allowed_labels",
    }
)
_SPECIALIST_KEYS = frozenset({"enabled", "kind", "model"})


class ConfigError(ValueError):
    """Configuration file is missing, malformed, or contains unsupported settings."""


@dataclass(frozen=True)
class SpecialistConfig:
    label: str
    kind: str
    enabled: bool = True
    model: Path | None = None


@dataclass(frozen=True)
class GateConfig:
    router_model: Path = DEFAULT_ROUTER_MODEL
    policy: Policy = field(default_factory=Policy)
    specialists: tuple[SpecialistConfig, ...] = ()

    def build_specialists(self) -> dict[str, LocalSpecialist]:
        built: dict[str, LocalSpecialist] = {}
        for spec in self.specialists:
            if not spec.enabled:
                continue
            if spec.kind == "windup_language":
                if spec.model is None:
                    raise ConfigError(
                        f"Specialist {spec.label!r} (kind='windup_language') requires 'model'"
                    )
                built[spec.label] = WindupLanguageSpecialist(spec.model)
            else:
                raise ConfigError(f"Unsupported specialist kind {spec.kind!r} for {spec.label!r}")
        return built


def _reject_unknown_keys(section: str, data: Mapping[str, Any], allowed: frozenset[str]) -> None:
    unknown = set(data) - allowed
    if unknown:
        raise ConfigError(f"Unknown keys in {section}: {sorted(unknown)}")


def _require_table(name: str, value: Any) -> Mapping[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"Section {name!r} must be a TOML table")
    return value


def _require_nonempty_str(field_name: str, value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{field_name} must be a nonempty string")
    return value


def _resolve_path(base_dir: Path, raw: str) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else (base_dir / path)


def _parse_policy(raw: Mapping[str, Any]) -> Policy:
    _reject_unknown_keys("[policy]", raw, _POLICY_KEYS)
    kwargs: dict[str, Any] = {}
    for key in ("min_score", "min_margin", "enrich_min_score", "enrich_min_margin"):
        if key in raw:
            value = raw[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ConfigError(f"[policy].{key} must be a number")
            kwargs[key] = float(value)
    for key in ("max_chars", "max_context_chars", "max_context_items"):
        if key in raw:
            value = raw[key]
            if isinstance(value, bool) or not isinstance(value, int):
                raise ConfigError(f"[policy].{key} must be an integer")
            kwargs[key] = value
    if "fallback_label" in raw:
        kwargs["fallback_label"] = _require_nonempty_str(
            "[policy].fallback_label", raw["fallback_label"]
        )
    if "allowed_labels" in raw:
        labels = raw["allowed_labels"]
        if not isinstance(labels, list) or not labels:
            raise ConfigError("[policy].allowed_labels must be a nonempty list of strings")
        kwargs["allowed_labels"] = frozenset(
            _require_nonempty_str("[policy].allowed_labels item", item) for item in labels
        )
    try:
        return Policy(**kwargs)
    except ValueError as exc:
        raise ConfigError(f"Invalid [policy] configuration: {exc}") from exc


def _parse_specialists(raw: Mapping[str, Any], base_dir: Path) -> tuple[SpecialistConfig, ...]:
    specs: list[SpecialistConfig] = []
    for label, item in raw.items():
        _require_nonempty_str("specialist label", label)
        table = _require_table(f"[specialists.{label}]", item)
        _reject_unknown_keys(f"[specialists.{label}]", table, _SPECIALIST_KEYS)
        enabled = table.get("enabled", True)
        if not isinstance(enabled, bool):
            raise ConfigError(f"[specialists.{label}].enabled must be a boolean")
        kind = _require_nonempty_str(f"[specialists.{label}].kind", table.get("kind"))
        if kind not in SUPPORTED_SPECIALIST_KINDS:
            raise ConfigError(
                f"Unsupported specialist kind {kind!r} in [specialists.{label}]; "
                f"supported: {sorted(SUPPORTED_SPECIALIST_KINDS)}"
            )
        model_path: Path | None = None
        if "model" in table:
            model_path = _resolve_path(
                base_dir, _require_nonempty_str(f"[specialists.{label}].model", table["model"])
            )
        elif kind == "windup_language" and enabled:
            raise ConfigError(f"[specialists.{label}] with kind='windup_language' requires 'model'")
        specs.append(SpecialistConfig(label=label, kind=kind, enabled=enabled, model=model_path))
    return tuple(specs)


def load_config(path: Path) -> GateConfig:
    """Parse and validate a local gate.toml file without loading model weights."""
    config_path = Path(path)
    try:
        text = config_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ConfigError(f"Cannot read config {config_path}: {exc}") from exc
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"Invalid TOML in {config_path}: {exc}") from exc

    _reject_unknown_keys("top-level config", data, _TOP_LEVEL_KEYS)
    base_dir = config_path.resolve().parent

    router_model = _resolve_path(base_dir, str(DEFAULT_ROUTER_MODEL))
    if "router" in data:
        router_table = _require_table("router", data["router"])
        _reject_unknown_keys("[router]", router_table, _ROUTER_KEYS)
        if "model" in router_table:
            router_model = _resolve_path(
                base_dir, _require_nonempty_str("[router].model", router_table["model"])
            )

    policy = (
        _parse_policy(_require_table("policy", data["policy"])) if "policy" in data else Policy()
    )
    specialists = (
        _parse_specialists(_require_table("specialists", data["specialists"]), base_dir)
        if "specialists" in data
        else ()
    )
    return GateConfig(router_model=router_model, policy=policy, specialists=specialists)


def build_gate(config: GateConfig) -> tuple[Gate, str | None]:
    """Build a Gate from GateConfig; router load errors become explicit fallback state."""
    router = None
    router_error: str | None = None
    try:
        router = IntentClassifier.load(config.router_model)
    except ModelError as exc:
        router_error = str(exc)
    specialists = config.build_specialists()
    return Gate(router, config.policy, specialists=specialists), router_error
