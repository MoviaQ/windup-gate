"""Load local gate.toml configuration using Python's built-in tomllib.

Heavy ML dependencies (scikit-learn, joblib, torch) are imported lazily inside
``build_gate`` and specialist factories so ``import windup_gate.config`` stays fast.
"""

import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, assert_never, get_args

from windup_gate.gate import Gate
from windup_gate.policy import Policy
from windup_gate.router import HybridRouter, KeywordRuleRouter
from windup_gate.specialists.base import LocalSpecialist
from windup_gate.specialists.localize_error import LocalizeErrorSettings
from windup_gate.specialists.ollama_helper import OllamaHelperSettings
from windup_gate.specialists.repo_context import RepoContextSettings
from windup_gate.specialists.search_code import SearchCodeSettings
from windup_gate.specialists.select_tests import SelectTestsSettings
from windup_gate.tools import DEFAULT_SELECTOR_SETTINGS, SelectorSettings, read_catalog
from windup_gate.types import Router, RouterKind

DEFAULT_ROUTER_MODEL = Path("models/intent.joblib")
DEFAULT_ROUTER_KIND: RouterKind = "tfidf"

_TOP_LEVEL_KEYS = frozenset({"router", "policy", "specialists"})
_ROUTER_KEYS = frozenset({"kind", "model"})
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


class ConfigError(ValueError):
    """Configuration file is missing, malformed, or contains unsupported settings."""


@dataclass(frozen=True)
class LanguageSettings:
    # Optional so a disabled entry may omit it; building an enabled one requires it.
    model: Path | None = None

    def check_files(self) -> tuple[tuple[bool, str], ...]:
        """Check that the weights exist; loading them is left to the first request."""
        if self.model is None:
            return ()
        if self.model.is_file():
            return ((True, f"Weights found: {self.model}"),)
        return ((False, f"Weights not found: {self.model}"),)


@dataclass(frozen=True)
class ToolHintsSettings:
    catalog: Path
    selector: SelectorSettings = DEFAULT_SELECTOR_SETTINGS

    def check_files(self) -> tuple[tuple[bool, str], ...]:
        """Check that the catalog exists and parses, as the specialist will read it."""
        if not self.catalog.is_file():
            return ((False, f"Tool catalog not found: {self.catalog}"),)
        try:
            tools = read_catalog(self.catalog).tools
        except ValueError as exc:
            return ((False, f"Tool catalog invalid: {self.catalog}: {exc}"),)
        return ((True, f"Tool catalog valid: {self.catalog} ({len(tools)} tools)"),)


SpecialistSettings = (
    LanguageSettings
    | ToolHintsSettings
    | RepoContextSettings
    | SearchCodeSettings
    | LocalizeErrorSettings
    | OllamaHelperSettings
    | SelectTestsSettings
)


@dataclass(frozen=True)
class SpecialistConfig:
    label: str
    kind: str
    settings: SpecialistSettings
    enabled: bool = True


@dataclass(frozen=True)
class BuiltGate:
    gate: Gate
    router_error: str | None = None


@dataclass(frozen=True)
class SpecialistKind:
    """One specialist kind: its own TOML keys, how to parse them and how to build it."""

    keys: frozenset[str]
    parse: Callable[[str, Mapping[str, Any], Path], SpecialistSettings]
    build: Callable[[SpecialistConfig], LocalSpecialist]


def _optional_path(section: str, table: Mapping[str, Any], key: str, base_dir: Path) -> Path | None:
    if key not in table:
        return None
    return _resolve_path(base_dir, _require_nonempty_str(f"{section}.{key}", table[key]))


def _parse_windup_language(
    section: str, table: Mapping[str, Any], base_dir: Path
) -> LanguageSettings:
    return LanguageSettings(model=_optional_path(section, table, "model", base_dir))


def _build_windup_language(spec: SpecialistConfig) -> LocalSpecialist:
    settings = spec.settings
    if not isinstance(settings, LanguageSettings) or settings.model is None:
        raise ConfigError(
            f"[specialists.{spec.label}] with kind='windup_language' requires 'model'"
        )
    from windup_gate.specialists.language import WindupLanguageSpecialist

    return WindupLanguageSpecialist(settings.model)


def _parse_tool_hints(section: str, table: Mapping[str, Any], base_dir: Path) -> ToolHintsSettings:
    catalog = _optional_path(section, table, "catalog", base_dir)
    if catalog is None:
        raise ConfigError(f"{section} with kind='tool_hints' requires 'catalog'")
    try:
        selector = SelectorSettings(
            **{key: table[key] for key in ("threshold", "max_candidates") if key in table}
        )
    except ValueError as exc:
        raise ConfigError(f"{section}: {exc}") from exc
    return ToolHintsSettings(catalog=catalog, selector=selector)


def _build_tool_hints(spec: SpecialistConfig) -> LocalSpecialist:
    settings = spec.settings
    if not isinstance(settings, ToolHintsSettings):
        raise ConfigError(f"[specialists.{spec.label}] with kind='tool_hints' requires 'catalog'")
    from windup_gate.specialists.tool_hints import ToolHintsSpecialist

    return ToolHintsSpecialist(settings.catalog, settings.selector)


def _parse_repo_context(
    section: str, table: Mapping[str, Any], base_dir: Path
) -> RepoContextSettings:
    del base_dir
    try:
        return RepoContextSettings(
            **{
                key: table[key]
                for key in ("max_depth", "max_files", "include_git", "timeout_sec")
                if key in table
            }
        )
    except ValueError as exc:
        raise ConfigError(f"{section}: {exc}") from exc


def _build_repo_context(spec: SpecialistConfig) -> LocalSpecialist:
    settings = spec.settings
    if not isinstance(settings, RepoContextSettings):
        raise ConfigError(f"[specialists.{spec.label}] has invalid repo_context settings")
    from windup_gate.specialists.repo_context import RepoContextSpecialist

    return RepoContextSpecialist(settings)


def _parse_search_code(
    section: str, table: Mapping[str, Any], base_dir: Path
) -> SearchCodeSettings:
    del base_dir
    try:
        return SearchCodeSettings(
            **{
                key: table[key]
                for key in (
                    "max_results",
                    "max_chars_per_result",
                    "context_radius_lines",
                    "max_file_size_bytes",
                )
                if key in table
            }
        )
    except ValueError as exc:
        raise ConfigError(f"{section}: {exc}") from exc


def _build_search_code(spec: SpecialistConfig) -> LocalSpecialist:
    settings = spec.settings
    if not isinstance(settings, SearchCodeSettings):
        raise ConfigError(f"[specialists.{spec.label}] has invalid search_code settings")
    from windup_gate.specialists.search_code import SearchCodeSpecialist

    return SearchCodeSpecialist(settings)


def _parse_localize_error(
    section: str, table: Mapping[str, Any], base_dir: Path
) -> LocalizeErrorSettings:
    del base_dir
    try:
        return LocalizeErrorSettings(
            **{
                key: table[key]
                for key in ("max_results", "context_radius_lines", "max_file_size_bytes")
                if key in table
            }
        )
    except ValueError as exc:
        raise ConfigError(f"{section}: {exc}") from exc


def _build_localize_error(spec: SpecialistConfig) -> LocalSpecialist:
    settings = spec.settings
    if not isinstance(settings, LocalizeErrorSettings):
        raise ConfigError(f"[specialists.{spec.label}] has invalid localize_error settings")
    from windup_gate.specialists.localize_error import LocalizeErrorSpecialist

    return LocalizeErrorSpecialist(settings)


def _parse_ollama_helper(
    section: str, table: Mapping[str, Any], base_dir: Path
) -> OllamaHelperSettings:
    del base_dir
    try:
        return OllamaHelperSettings(
            **{
                key: table[key]
                for key in (
                    "model",
                    "url",
                    "timeout_seconds",
                    "max_input_chars",
                    "max_output_tokens",
                    "think",
                )
                if key in table
            }
        )
    except ValueError as exc:
        raise ConfigError(f"{section}: {exc}") from exc


def _parse_select_tests(
    section: str, table: Mapping[str, Any], base_dir: Path
) -> SelectTestsSettings:
    del base_dir
    try:
        return SelectTestsSettings(
            **{
                key: table[key]
                for key in ("max_results", "timeout_sec", "max_file_size_bytes")
                if key in table
            }
        )
    except ValueError as exc:
        raise ConfigError(f"{section}: {exc}") from exc


def _build_ollama_helper(spec: SpecialistConfig) -> LocalSpecialist:
    settings = spec.settings
    if not isinstance(settings, OllamaHelperSettings):
        raise ConfigError(f"[specialists.{spec.label}] has invalid ollama_helper settings")
    from windup_gate.specialists.ollama_helper import OllamaHelperSpecialist

    return OllamaHelperSpecialist(settings)


def _build_select_tests(spec: SpecialistConfig) -> LocalSpecialist:
    settings = spec.settings
    if not isinstance(settings, SelectTestsSettings):
        raise ConfigError(f"[specialists.{spec.label}] has invalid select_tests settings")
    from windup_gate.specialists.select_tests import SelectTestsSpecialist

    return SelectTestsSpecialist(settings)


SPECIALIST_KINDS: dict[str, SpecialistKind] = {
    "windup_language": SpecialistKind(
        frozenset({"model"}), _parse_windup_language, _build_windup_language
    ),
    "tool_hints": SpecialistKind(
        frozenset({"catalog", "threshold", "max_candidates"}), _parse_tool_hints, _build_tool_hints
    ),
    "repo_context": SpecialistKind(
        frozenset({"max_depth", "max_files", "include_git", "timeout_sec"}),
        _parse_repo_context,
        _build_repo_context,
    ),
    "search_code": SpecialistKind(
        frozenset(
            {"max_results", "max_chars_per_result", "context_radius_lines", "max_file_size_bytes"}
        ),
        _parse_search_code,
        _build_search_code,
    ),
    "ollama_helper": SpecialistKind(
        frozenset(
            {"model", "url", "timeout_seconds", "max_input_chars", "max_output_tokens", "think"}
        ),
        _parse_ollama_helper,
        _build_ollama_helper,
    ),
    "select_tests": SpecialistKind(
        frozenset({"max_results", "timeout_sec", "max_file_size_bytes"}),
        _parse_select_tests,
        _build_select_tests,
    ),
    "localize_error": SpecialistKind(
        frozenset({"max_results", "context_radius_lines", "max_file_size_bytes"}),
        _parse_localize_error,
        _build_localize_error,
    ),
}


@dataclass(frozen=True)
class GateConfig:
    router_model: Path = DEFAULT_ROUTER_MODEL
    policy_overrides: dict[str, Any] = field(default_factory=dict)
    specialists: tuple[SpecialistConfig, ...] = ()
    router_kind: RouterKind = DEFAULT_ROUTER_KIND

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
            kind = SPECIALIST_KINDS.get(spec.kind)
            if kind is None:
                raise ConfigError(
                    f"Unsupported specialist kind {spec.kind!r} for {spec.label!r}; "
                    f"supported: {sorted(SPECIALIST_KINDS)}"
                )
            built[spec.label] = kind.build(spec)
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


def _require_router_kind(value: Any) -> RouterKind:
    kinds: tuple[RouterKind, ...] = get_args(RouterKind)
    for kind in kinds:
        if value == kind:
            return kind
    raise ConfigError(f"[router].kind must be one of {list(kinds)}, got {value!r}")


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
        kind_name = _require_nonempty_str(f"{section}.kind", table.get("kind"))
        kind = SPECIALIST_KINDS.get(kind_name)
        if kind is None:
            raise ConfigError(
                f"Unsupported specialist kind {kind_name!r} in {section}; "
                f"supported: {sorted(SPECIALIST_KINDS)}"
            )
        _reject_unknown_keys(section, table, _COMMON_SPECIALIST_KEYS | kind.keys)
        enabled = table.get("enabled", True)
        if not isinstance(enabled, bool):
            raise ConfigError(f"{section}.enabled must be a boolean")
        specs.append(
            SpecialistConfig(
                label=label,
                kind=kind_name,
                enabled=enabled,
                settings=kind.parse(section, table, base_dir),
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
    router_kind = DEFAULT_ROUTER_KIND
    if "router" in data:
        router_table = _require_table("router", data["router"])
        _reject_unknown_keys("[router]", router_table, _ROUTER_KEYS)
        router_kind = _require_router_kind(router_table.get("kind", DEFAULT_ROUTER_KIND))
        if "model" in router_table:
            if router_kind == "rules":
                raise ConfigError("[router].model is not used with kind='rules'; remove it")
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
        router_kind=router_kind,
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


def _build_router(kind: RouterKind, model_path: Path) -> Router | str:
    """Return the router, or the reason its model could not be loaded."""
    if kind == "rules":
        return KeywordRuleRouter()
    from windup_gate.specialists.intent import IntentClassifier, ModelError

    try:
        model = IntentClassifier.load(model_path)
    except ModelError as exc:
        return str(exc)
    match kind:
        case "tfidf":
            return model
        case "hybrid":
            try:
                return HybridRouter(model)
            except ValueError as exc:
                raise ConfigError(str(exc)) from exc
        case _:
            assert_never(kind)


def build_gate(
    config: GateConfig, *, policy_overrides: Mapping[str, Any] | None = None
) -> BuiltGate:
    """Build a Gate from GateConfig; router load errors become explicit fallback state."""
    kind = _require_router_kind(config.router_kind)
    policy = config.build_policy(policy_overrides)
    specialists = config.build_specialists()
    built = _build_router(kind, config.router_model)
    router, router_error = (None, built) if isinstance(built, str) else (built, None)
    if router is not None:
        _validate_against_router_labels(frozenset(router.labels), policy, specialists)
    return BuiltGate(gate=Gate(router, policy, specialists=specialists), router_error=router_error)
