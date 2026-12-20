"""Load local gate.toml configuration using Python's built-in tomllib.

Heavy ML dependencies (scikit-learn, joblib, torch) are imported lazily inside
``build_gate`` and specialist factories so ``import windup_gate.config`` stays fast.
"""

import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from windup_gate.gate import Gate
from windup_gate.policy import Policy
from windup_gate.specialists.base import LocalSpecialist

DEFAULT_ROUTER_MODEL = Path("models/intent.joblib")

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
_COMMON_SPECIALIST_KEYS = frozenset({"enabled", "kind"})
# Keys each specialist kind accepts on top of the common ones.
_SPECIALIST_KIND_KEYS: dict[str, frozenset[str]] = {
    "windup_language": frozenset({"model"}),
    "tool_hints": frozenset({"catalog", "threshold", "max_candidates"}),
}


class ConfigError(ValueError):
    """Configuration file is missing, malformed, or contains unsupported settings."""


@dataclass(frozen=True)
class SpecialistConfig:
    label: str
    kind: str
    enabled: bool = True
    model: Path | None = None
    catalog: Path | None = None
    threshold: float | None = None
    max_candidates: int | None = None


@dataclass(frozen=True)
class BuiltGate:
    gate: Gate
    router_error: str | None = None


SpecialistFactory = Callable[[SpecialistConfig], LocalSpecialist]


def _build_windup_language(spec: SpecialistConfig) -> LocalSpecialist:
    if spec.model is None:
        raise ConfigError(
            f"[specialists.{spec.label}] with kind='windup_language' requires 'model'"
        )
    from windup_gate.specialists.language import WindupLanguageSpecialist

    return WindupLanguageSpecialist(spec.model)


def _build_tool_hints(spec: SpecialistConfig) -> LocalSpecialist:
    if spec.catalog is None:
        raise ConfigError(f"[specialists.{spec.label}] with kind='tool_hints' requires 'catalog'")
    from windup_gate.specialists.tool_hints import (
        DEFAULT_MAX_CANDIDATES,
        DEFAULT_THRESHOLD,
        ToolHintsSpecialist,
    )

    try:
        return ToolHintsSpecialist(
            spec.catalog,
            threshold=DEFAULT_THRESHOLD if spec.threshold is None else spec.threshold,
            max_candidates=(
                DEFAULT_MAX_CANDIDATES if spec.max_candidates is None else spec.max_candidates
            ),
        )
    except ValueError as exc:
        raise ConfigError(f"[specialists.{spec.label}]: {exc}") from exc


SPECIALIST_FACTORIES: dict[str, SpecialistFactory] = {
    "windup_language": _build_windup_language,
    "tool_hints": _build_tool_hints,
}


@dataclass(frozen=True)
class GateConfig:
    router_model: Path = DEFAULT_ROUTER_MODEL
    policy_overrides: dict[str, Any] = field(default_factory=dict)
    specialists: tuple[SpecialistConfig, ...] = ()

    @property
    def policy(self) -> Policy:
        return self.build_policy()

    def build_policy(self, extra_overrides: Mapping[str, Any] | None = None) -> Policy:
        merged = dict(self.policy_overrides)
        if extra_overrides:
            merged.update(extra_overrides)
        try:
            return Policy(**merged)
        except ValueError as exc:
            raise ConfigError(f"Invalid [policy] configuration: {exc}") from exc

    def build_specialists(self) -> dict[str, LocalSpecialist]:
        built: dict[str, LocalSpecialist] = {}
        for spec in self.specialists:
            if not spec.enabled:
                continue
            factory = SPECIALIST_FACTORIES.get(spec.kind)
            if factory is None:
                raise ConfigError(
                    f"Unsupported specialist kind {spec.kind!r} for {spec.label!r}; "
                    f"supported: {sorted(SPECIALIST_FACTORIES)}"
                )
            built[spec.label] = factory(spec)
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


def _resolve_path(base_dir: Path, raw: str | Path) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else (base_dir / path)


def _parse_policy_overrides(raw: Mapping[str, Any]) -> dict[str, Any]:
    _reject_unknown_keys("[policy]", raw, _POLICY_KEYS)
    overrides: dict[str, Any] = {}
    for key in ("min_score", "min_margin", "enrich_min_score", "enrich_min_margin"):
        if key in raw:
            value = raw[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ConfigError(f"[policy].{key} must be a number")
            overrides[key] = float(value)
    for key in ("max_chars", "max_context_chars", "max_context_items"):
        if key in raw:
            value = raw[key]
            if isinstance(value, bool) or not isinstance(value, int):
                raise ConfigError(f"[policy].{key} must be an integer")
            overrides[key] = value
    if "fallback_label" in raw:
        overrides["fallback_label"] = _require_nonempty_str(
            "[policy].fallback_label", raw["fallback_label"]
        )
    if "allowed_labels" in raw:
        labels = raw["allowed_labels"]
        if not isinstance(labels, list) or not labels:
            raise ConfigError("[policy].allowed_labels must be a nonempty list of strings")
        overrides["allowed_labels"] = frozenset(
            _require_nonempty_str("[policy].allowed_labels item", item) for item in labels
        )
    return overrides


def _parse_specialists(raw: Mapping[str, Any], base_dir: Path) -> tuple[SpecialistConfig, ...]:
    specs: list[SpecialistConfig] = []
    for label, item in raw.items():
        _require_nonempty_str("specialist label", label)
        section = f"[specialists.{label}]"
        table = _require_table(section, item)
        kind = _require_nonempty_str(f"{section}.kind", table.get("kind"))
        if kind not in SPECIALIST_FACTORIES:
            raise ConfigError(
                f"Unsupported specialist kind {kind!r} in {section}; "
                f"supported: {sorted(SPECIALIST_FACTORIES)}"
            )
        kind_keys = _SPECIALIST_KIND_KEYS.get(kind, frozenset())
        _reject_unknown_keys(section, table, _COMMON_SPECIALIST_KEYS | kind_keys)
        enabled = table.get("enabled", True)
        if not isinstance(enabled, bool):
            raise ConfigError(f"{section}.enabled must be a boolean")
        paths: dict[str, Path] = {}
        for key in ("model", "catalog"):
            if key in table:
                value = _require_nonempty_str(f"{section}.{key}", table[key])
                paths[key] = _resolve_path(base_dir, value)
        threshold: float | None = None
        if "threshold" in table:
            value = table["threshold"]
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ConfigError(f"{section}.threshold must be a number")
            threshold = float(value)
        max_candidates: int | None = None
        if "max_candidates" in table:
            value = table["max_candidates"]
            if isinstance(value, bool) or not isinstance(value, int):
                raise ConfigError(f"{section}.max_candidates must be an integer")
            max_candidates = value
        specs.append(
            SpecialistConfig(
                label=label,
                kind=kind,
                enabled=enabled,
                model=paths.get("model"),
                catalog=paths.get("catalog"),
                threshold=threshold,
                max_candidates=max_candidates,
            )
        )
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

    router_model = _resolve_path(base_dir, DEFAULT_ROUTER_MODEL)
    if "router" in data:
        router_table = _require_table("router", data["router"])
        _reject_unknown_keys("[router]", router_table, _ROUTER_KEYS)
        if "model" in router_table:
            router_model = _resolve_path(
                base_dir, _require_nonempty_str("[router].model", router_table["model"])
            )

    policy_overrides = (
        _parse_policy_overrides(_require_table("policy", data["policy"]))
        if "policy" in data
        else {}
    )
    specialists = (
        _parse_specialists(_require_table("specialists", data["specialists"]), base_dir)
        if "specialists" in data
        else ()
    )
    config = GateConfig(
        router_model=router_model,
        policy_overrides=policy_overrides,
        specialists=specialists,
    )
    # Validate policy and enabled specialist requirements eagerly without loading weights.
    config.build_policy()
    config.build_specialists()
    return config


def _validate_against_router_labels(
    router_labels: frozenset[str],
    policy: Policy,
    specialists: Mapping[str, LocalSpecialist],
) -> None:
    unknown_specialists = sorted(set(specialists) - router_labels)
    if unknown_specialists:
        raise ConfigError(
            f"Specialist label(s) {unknown_specialists} not in router labels "
            f"{sorted(router_labels)}"
        )
    if policy.fallback_label not in router_labels:
        raise ConfigError(
            f"Policy fallback_label {policy.fallback_label!r} not in router labels "
            f"{sorted(router_labels)}"
        )
    if policy.allowed_labels is not None:
        unknown_allowed = sorted(set(policy.allowed_labels) - router_labels)
        if unknown_allowed:
            raise ConfigError(
                f"Policy allowed_labels {unknown_allowed} not in router labels "
                f"{sorted(router_labels)}"
            )


def build_gate(
    config: GateConfig, *, policy_overrides: Mapping[str, Any] | None = None
) -> BuiltGate:
    """Build a Gate from GateConfig; router load errors become explicit fallback state."""
    from windup_gate.specialists.intent import IntentClassifier, ModelError

    policy = config.build_policy(policy_overrides)
    specialists = config.build_specialists()
    router = None
    router_error: str | None = None
    try:
        router = IntentClassifier.load(config.router_model)
    except ModelError as exc:
        router_error = str(exc)
    if router is not None:
        _validate_against_router_labels(frozenset(router.labels), policy, specialists)
    return BuiltGate(gate=Gate(router, policy, specialists=specialists), router_error=router_error)
