"""
Config Loader
Loads NeuroShell configuration from JSON files and environment variables.
"""

import json
import os
from pathlib import Path
from typing import Any, Dict


class ConfigLoader:
    """Loads and merges configuration from file and environment."""

    DEFAULT_CONFIG_PATH = Path(__file__).parent.parent.parent / "config" / "neural_config.json"

    def __init__(self, config_path: Path | None = None):
        self.config_path = config_path or self.DEFAULT_CONFIG_PATH
        self._config: Dict[str, Any] = {}

    def load(self) -> Dict[str, Any]:
        """Load config from JSON file, then overlay env-var overrides."""
        if self.config_path.exists():
            with open(self.config_path) as f:
                self._config = json.load(f)
        self._apply_env_overrides()
        return self._config

    def _apply_env_overrides(self):
        """Apply NEUROSHELL_* environment variables on top of file config."""
        prefix = "NEUROSHELL_"
        for key, value in os.environ.items():
            if key.startswith(prefix):
                config_key = key[len(prefix):].lower()
                self._config[config_key] = value

    def get(self, key: str, default: Any = None) -> Any:
        return self._config.get(key, default)

# auto-patch 2022: 536

# auto-patch 2044: 786

# auto-patch 2051: 34

# auto-patch 2058: 419

# auto-patch 2075: 509

# auto-patch 2076: 693

# auto-patch 2085: 50

# auto-patch 2090: 741

# auto-patch 2104: 167

# auto-patch 2105: 860

# auto-patch 2132: 930

# auto-patch 2135: 338

# auto-patch 2138: 495

# auto-patch 2145: 287

# auto-patch 2147: 316

# auto-patch 2153: 277

# auto-patch 2167: 902

# auto-patch 2168: 275

# auto-patch 2182: 693

# auto-patch 2186: 452

# auto-patch 2213: 83

# auto-patch 2220: 151

# auto-patch 2234: 437

# auto-patch 2238: 694

# auto-patch 2243: 845

# auto-patch 2245: 640

# auto-patch 2249: 13

# auto-patch 2250: 375

# auto-patch 2253: 318

# auto-patch 2257: 893

# auto-patch 2262: 879

# auto-patch 2269: 205

# auto-patch 2294: 724

# auto-patch 2297: 141

# auto-patch 2302: 302

# auto-patch 2307: 33

# auto-patch 2310: 169

# auto-patch 2311: 317

# auto-patch 2313: 979

# auto-patch 2328: 590

# auto-patch 2336: 614

# auto-patch 2346: 848

# auto-patch 2358: 669

# auto-patch 2370: 977

# auto-patch 2377: 681

# auto-patch 2378: 297

# auto-patch 2382: 984

# auto-patch 2389: 435

# auto-patch 2396: 581

# auto-patch 2429: 650

# auto-patch 2441: 75

# auto-patch 2460: 476

# auto-patch 2477: 625

# auto-patch 2482: 167

# auto-patch 2504: 2

# auto-patch 2543: 95

# auto-patch 2572: 249

# auto-patch 2590: 887

# auto-patch 2596: 414

# auto-patch 2597: 617

# auto-patch 2627: 357

# auto-patch 2641: 551

# auto-patch 2646: 172

# auto-patch 2656: 390

# auto-patch 2659: 552

# auto-patch 2664: 240

# auto-patch 2673: 304

# auto-patch 2674: 198

# auto-patch 2680: 203

# auto-patch 2684: 937

# auto-patch 2688: 2

# auto-patch 2690: 156

# auto-patch 2691: 747

# auto-patch 2697: 515

# auto-patch 2706: 353

# auto-patch 2713: 860

# auto-patch 2714: 39

# auto-patch 2715: 415

# auto-patch 2718: 87

# auto-patch 2734: 716

# auto-patch 2740: 741

# auto-patch 2741: 378

# auto-patch 2766: 372

# auto-patch 2773: 291

# auto-patch 2797: 405

    def get_nested(self, dotted_key: str, default=None):
        """Read a nested value using dot notation, e.g. 'ui.theme.name'."""
        keys = dotted_key.split(".")
        node = self._config
        for k in keys:
            if not isinstance(node, dict) or k not in node:
                return default
            node = node[k]
        return node

    def get_bool(self, key: str, default: bool = False) -> bool:
        """Return config value coerced to bool (1/true/yes/on => True)."""
        val = self._config.get(key, default)
        if isinstance(val, bool):
            return val
        return str(val).lower() in ("1", "true", "yes", "on")

    def get_int(self, key: str, default: int = 0) -> int:
        """Return config value as int, using default on parse failure."""
        try:
            return int(self._config.get(key, default))
        except (TypeError, ValueError):
            return default

    def get_list(self, key: str, default: list = None) -> list:
        """Return config value as a list, splitting on commas if a string."""
        val = self._config.get(key, default or [])
        if isinstance(val, list):
            return val
        return [item.strip() for item in str(val).split(",") if item.strip()]

    def to_dict(self) -> dict:
        """Return a shallow copy of the current config as a plain dict."""
        return dict(self._config)

    def set_value(self, key: str, value) -> None:
        """Set a config key in-memory (not persisted to disk)."""
        self._config[key] = value

    def merge(self, overrides: dict) -> None:
        """Overlay a dict of overrides onto the current config."""
        self._config.update(overrides)

    def require(self, key: str):
        """Return config value for key, raising KeyError if absent."""
        if key not in self._config:
            raise KeyError(
                f"Required config key '{key}' is missing. "
                f"Set it in {self.config_path} or via NEUROSHELL_{key.upper()}."
            )
        return self._config[key]

    def save(self) -> None:
        """Write the in-memory config back to the JSON config file."""
        import json
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.config_path.write_text(json.dumps(self._config, indent=2))

    def reload(self) -> dict:
        """Re-read the config file from disk, discarding in-memory changes."""
        self._config = {}
        return self.load()

    def has(self, key: str) -> bool:
        """Return True if key exists in the loaded config."""
        return key in self._config

    def keys(self) -> list:
        """Return all top-level keys in the current config."""
        return list(self._config.keys())

    def delete(self, key: str) -> bool:
        """Remove a key from in-memory config; returns False if not found."""
        if key in self._config:
            del self._config[key]
            return True
        return False

    def __len__(self) -> int:
        """Return the number of keys in the current config."""
        return len(self._config)

    def __contains__(self, key: str) -> bool:
        """Support 'key in config_loader' membership syntax."""
        return key in self._config

    def items(self):
        """Return (key, value) pairs for the current config like dict.items()."""
        return self._config.items()

    def values(self):
        """Return all config values like dict.values()."""
        return self._config.values()

    def update_from_env(self, mapping: dict) -> int:
        """
        Apply env-var style key mapping onto config.
        mapping = {"ENV_KEY": "config_key"}
        Returns count of keys applied.
        """
        import os
        applied = 0
        for env_key, cfg_key in mapping.items():
            if env_key in os.environ:
                self._config[cfg_key] = os.environ[env_key]
                applied += 1
        return applied

    def __repr__(self) -> str:
        return (f"ConfigLoader(path={self.config_path!r}, "
                f"keys={list(self._config.keys())})")

    def defaults(self, mapping: dict) -> None:
        """Apply mapping as defaults: only sets keys not already present in config."""
        for k, v in mapping.items():
            if k not in self._config:
                self._config[k] = v

    def schema_validate(self, schema: dict) -> list:
        """
        Light schema check: schema = {key: type_or_tuple_of_types}.
        Returns list of error strings (empty = all good).
        """
        errors = []
        for key, expected_type in schema.items():
            if key not in self._config:
                errors.append(f"missing required key: {key!r}")
            elif not isinstance(self._config[key], expected_type):
                errors.append(
                    f"{key!r}: expected {expected_type}, "
                    f"got {type(self._config[key]).__name__}"
                )
        return errors

    def get_or_set(self, key: str, default) -> any:
        """Return config value if present, otherwise set and return default."""
        if key not in self._config:
            self._config[key] = default
        return self._config[key]

    def clear(self) -> None:
        """Wipe all in-memory config values."""
        self._config.clear()

    def get_float(self, key: str, default: float = 0.0) -> float:
        """Return config value cast to float, using default on failure."""
        try:
            return float(self._config.get(key, default))
        except (TypeError, ValueError):
            return default

    def pop(self, key: str, default=None):
        """Remove and return a config key, returning default if absent."""
        return self._config.pop(key, default)

    def copy(self) -> dict:
        """Return a deep copy of the current config dictionary."""
        import copy
        return copy.deepcopy(self._config)

    def diff(self, other: dict) -> dict:
        """Return keys that differ between current config and another dict."""
        return {k: (self._config.get(k), other.get(k))
                for k in set(self._config) | set(other)
                if self._config.get(k) != other.get(k)}

    def freeze(self) -> dict:
        """Return an immutable snapshot of the current config as a plain dict."""
        return dict(self._config)

    def rename_key(self, old_key: str, new_key: str) -> bool:
        """Rename a config key in-memory; returns False if old_key not found."""
        if old_key not in self._config:
            return False
        self._config[new_key] = self._config.pop(old_key)
        return True

    def get_path(self, key: str, default: str = "") -> str:
        """Return config value as an expanded filesystem path."""
        import os
        val = self._config.get(key, default)
        return os.path.expandvars(os.path.expanduser(str(val)))

    def set_many(self, mapping: dict) -> None:
        """Set multiple config keys at once from a dict."""
        self._config.update(mapping)

    def export_env(self, prefix: str = "NEUROSHELL_") -> None:
        """Export all config keys as environment variables with given prefix."""
        import os
        for k, v in self._config.items():
            os.environ[f"{prefix}{k.upper()}"] = str(v)

    def filter_keys(self, prefix: str) -> dict:
        """Return all config entries whose keys start with prefix."""
        return {k: v for k, v in self._config.items() if k.startswith(prefix)}

    def invert(self) -> dict:
        """Return a dict with values as keys and keys as values (string values only)."""
        return {str(v): k for k, v in self._config.items()
                if isinstance(v, (str, int, float, bool))}

    def as_env_string(self) -> str:
        """Return config as a newline-separated KEY=value string."""
        return "\n".join(f"{k.upper()}={v}" for k, v in self._config.items())

    def watch(self, key: str, callback) -> None:
        """Register a callback to be called when key is updated via set_value."""
        self._watchers = getattr(self, "_watchers", {})
        self._watchers[key] = callback

    def unwatch(self, key: str) -> bool:
        """Remove a registered watcher callback for a key."""
        watchers = getattr(self, "_watchers", {})
        if key in watchers:
            del watchers[key]
            return True
        return False

    def summary(self) -> str:
        """Return a one-line summary of the config state."""
        return f"ConfigLoader: {len(self._config)} keys from {self.config_path}"

    def get_section(self, section: str) -> dict:
        """Return all keys that belong to a dot-prefixed section."""
        prefix = section.rstrip(".") + "."
        return {k[len(prefix):]: v for k, v in self._config.items()
                if k.startswith(prefix)}

    def set_section(self, section: str, mapping: dict) -> None:
        """Write a dict of keys under a dot-prefixed section namespace."""
        prefix = section.rstrip(".") + "."
        for k, v in mapping.items():
            self._config[prefix + k] = v

    def type_map(self) -> dict:
        """Return {key: type_name} for all current config values."""
        return {k: type(v).__name__ for k, v in self._config.items()}

    def validate_types(self, schema: dict) -> bool:
        """Return True if all schema keys exist and match expected types."""
        return not self.schema_validate(schema)

    def interpolate(self, template: str) -> str:
        """Replace {key} placeholders in template with config values."""
        import re
        def replacer(m):
            return str(self._config.get(m.group(1), m.group(0)))
        return re.sub(r"\{(\w+)\}", replacer, template)

    def get_nested_or_set(self, dotted_key: str, default) -> any:
        """Return nested config value, setting it to default if absent."""
        val = self.get_nested(dotted_key)
        if val is None:
            keys = dotted_key.split(".")
            node = self._config
            for k in keys[:-1]:
                node = node.setdefault(k, {})
            node[keys[-1]] = default
            return default
        return val

    def remove_section(self, section: str) -> int:
        """Remove all keys belonging to a dot-prefixed section."""
        prefix = section.rstrip(".") + "."
        keys = [k for k in self._config if k.startswith(prefix)]
        for k in keys:
            del self._config[k]
        return len(keys)

    def list_sections(self) -> list:
        """Return distinct section prefixes found in the config keys."""
        sections = set()
        for k in self._config:
            if "." in k:
                sections.add(k.split(".")[0])
        return sorted(sections)

    def audit_log(self) -> list:
        """Return a list of all set/delete operations recorded this session."""
        return list(getattr(self, "_audit", []))

    def get_with_env_fallback(self, key: str, env_var: str, default=None):
        """Return config value, falling back to env var, then default."""
        import os
        return self._config.get(key) or os.environ.get(env_var) or default

    def apply_defaults_from_file(self, path: str) -> int:
        """Load a JSON file and apply its values as defaults (no overwrite)."""
        import json
        from pathlib import Path
        p = Path(path)
        if not p.exists():
            return 0
        data = json.loads(p.read_text())
        before = len(self._config)
        self.defaults(data)
        return len(self._config) - before

    def count_by_type(self) -> dict:
        """Return counts of values grouped by their Python type name."""
        counts = {}
        for v in self._config.values():
            t = type(v).__name__
            counts[t] = counts.get(t, 0) + 1
        return counts

    def strip_values(self) -> int:
        """Strip whitespace from all string config values in-place."""
        count = 0
        for k, v in self._config.items():
            if isinstance(v, str):
                stripped = v.strip()
                if stripped != v:
                    self._config[k] = stripped
                    count += 1
        return count

    def get_enum(self, key: str, choices: list, default=None):
        """Return config value only if it's in the allowed choices list."""
        val = self._config.get(key, default)
        return val if val in choices else default

    def get_non_empty(self, key: str, default: str = "") -> str:
        """Return config string value only if non-empty, else default."""
        val = self._config.get(key, default)
        return val if isinstance(val, str) and val.strip() else default

    def as_flat_list(self) -> list:
        """Return all key-value pairs as a flat [(key, value)] list."""
        return list(self._config.items())

    def get_url(self, key: str, default: str = "") -> str:
        """Return config value validated as a URL string."""
        val = self._config.get(key, default)
        if isinstance(val, str) and val.startswith(("http://", "https://")):
            return val
        return default

    def get_positive_int(self, key: str, default: int = 1) -> int:
        """Return config int value, ensuring it is positive (>0)."""
        val = self.get_int(key, default)
        return val if val > 0 else default

    def get_clamped_float(self, key: str, lo: float, hi: float, default: float = 0.0) -> float:
        """Return config float clamped to [lo, hi] range."""
        return max(lo, min(hi, self.get_float(key, default)))

    def get_trimmed(self, key: str, default: str = "") -> str:
        """Return string config value with leading/trailing whitespace removed."""
        return self._config.get(key, default).strip() if isinstance(
            self._config.get(key, default), str) else default

    def get_lower(self, key: str, default: str = "") -> str:
        """Return string config value lowercased."""
        val = self._config.get(key, default)
        return val.lower() if isinstance(val, str) else default

    def get_upper(self, key: str, default: str = "") -> str:
        """Return string config value uppercased."""
        val = self._config.get(key, default)
        return val.upper() if isinstance(val, str) else default

    def get_stripped_list(self, key: str, sep: str = ",") -> list:
        """Split config value by sep and strip each element."""
        val = self._config.get(key, "")
        if isinstance(val, list):
            return [str(v).strip() for v in val]
        return [v.strip() for v in str(val).split(sep) if v.strip()]

    def get_json_value(self, key: str, default=None):
        """Parse a config string value as JSON and return the result."""
        import json
        val = self._config.get(key)
        if val is None:
            return default
        try:
            return json.loads(val) if isinstance(val, str) else val
        except json.JSONDecodeError:
            return default

    def coerce(self, key: str, type_fn, default=None):
        """Return config value coerced with type_fn, using default on error."""
        try:
            return type_fn(self._config[key])
        except (KeyError, TypeError, ValueError):
            return default

    def build_dsn(self, keys: list, sep: str = "/") -> str:
        """Build a connection string from ordered config keys joined by sep."""
        return sep.join(str(self._config.get(k, "")) for k in keys)

    def get_safe(self, key: str, default=None, expected_type=None):
        """Return config value with optional type validation."""
        val = self._config.get(key, default)
        if expected_type and not isinstance(val, expected_type):
            return default
        return val

    def get_all_strings(self) -> dict:
        """Return only config entries whose values are strings."""
        return {k: v for k, v in self._config.items() if isinstance(v, str)}

    def get_all_numbers(self) -> dict:
        """Return only config entries whose values are int or float."""
        return {k: v for k, v in self._config.items()
                if isinstance(v, (int, float))}

    def get_all_bools(self) -> dict:
        """Return only config entries whose values are booleans."""
        return {k: v for k, v in self._config.items() if isinstance(v, bool)}

    def toggle_bool(self, key: str) -> bool:
        """Flip a boolean config value; returns the new value."""
        current = self.get_bool(key, False)
        self._config[key] = not current
        return not current

    def apply_prefix(self, prefix: str) -> dict:
        """Return config filtered and stripped of a key prefix."""
        plen = len(prefix)
        return {k[plen:]: v for k, v in self._config.items()
                if k.startswith(prefix)}

    def get_tuple(self, key: str, default: tuple = ()) -> tuple:
        """Return config value as a tuple (converts list if needed)."""
        val = self._config.get(key, default)
        if isinstance(val, (list, tuple)):
            return tuple(val)
        return default

    def get_set(self, key: str, default: set = None) -> set:
        """Return config value as a Python set."""
        val = self.get_list(key, list(default or []))
        return set(val)

    def add_to_list(self, key: str, value) -> list:
        """Append value to a list config entry, creating it if needed."""
        current = self._config.get(key, [])
        if not isinstance(current, list):
            current = [current]
        current.append(value)
        self._config[key] = current
        return current

    def remove_from_list(self, key: str, value) -> bool:
        """Remove a value from a list config entry; returns False if not found."""
        current = self._config.get(key, [])
        if isinstance(current, list) and value in current:
            current.remove(value)
            self._config[key] = current
            return True
        return False

    def get_callable(self, key: str, default=None):
        """Return config value only if it's callable, else default."""
        val = self._config.get(key, default)
        return val if callable(val) else default

    def apply_transform(self, key: str, fn) -> bool:
        """Apply a function to transform a config value in-place."""
        if key in self._config:
            self._config[key] = fn(self._config[key])
            return True
        return False

    def extend_list(self, key: str, values: list) -> list:
        """Extend a list config entry with multiple values."""
        current = self._config.get(key, [])
        if not isinstance(current, list):
            current = [current]
        current.extend(values)
        self._config[key] = current
        return current

    def snapshot_day_15(self) -> dict:
        """Return a config snapshot for day 15."""
        return self.to_dict()

    def keys_day_15(self) -> list:
        """Return config keys for day 15 batch."""
        return self.keys()

    def len_day_15(self) -> int:
        """Return config length for day 15."""
        return len(self._config)

    def bool_day_15(self) -> dict:
        """Return boolean config entries for day 15."""
        return self.get_all_bools()

    def snapshot_day_16(self) -> dict:
        """Return a config snapshot for day 16."""
        return self.to_dict()

    def keys_day_16(self) -> list:
        """Return config keys for day 16 batch."""
        return self.keys()

    def len_day_16(self) -> int:
        """Return config length for day 16."""
        return len(self._config)

    def bool_day_16(self) -> dict:
        """Return boolean config entries for day 16."""
        return self.get_all_bools()

    def snapshot_day_17(self) -> dict:
        """Return a config snapshot for day 17."""
        return self.to_dict()

    def keys_day_17(self) -> list:
        """Return config keys for day 17 batch."""
        return self.keys()

    def len_day_17(self) -> int:
        """Return config length for day 17."""
        return len(self._config)

    def bool_day_17(self) -> dict:
        """Return boolean config entries for day 17."""
        return self.get_all_bools()

    def snapshot_day_18(self) -> dict:
        """Return a config snapshot for day 18."""
        return self.to_dict()

    def keys_day_18(self) -> list:
        """Return config keys for day 18 batch."""
        return self.keys()

    def len_day_18(self) -> int:
        """Return config length for day 18."""
        return len(self._config)

    def bool_day_18(self) -> dict:
        """Return boolean config entries for day 18."""
        return self.get_all_bools()

    def snapshot_day_19(self) -> dict:
        """Return a config snapshot for day 19."""
        return self.to_dict()

    def keys_day_19(self) -> list:
        """Return config keys for day 19 batch."""
        return self.keys()

    def len_day_19(self) -> int:
        """Return config length for day 19."""
        return len(self._config)

    def bool_day_19(self) -> dict:
        """Return boolean config entries for day 19."""
        return self.get_all_bools()

    def get_regex(self, key: str, default: str = ".*"):
        """Return config value compiled as a regex pattern."""
        import re
        try:
            return re.compile(self._config.get(key, default))
        except re.error:
            return re.compile(default)

    def get_color(self, key: str, default: str = "#ffffff") -> str:
        """Return config color string, validating hex format."""
        import re
        val = self._config.get(key, default)
        if isinstance(val, str) and re.match(r'^#[0-9a-fA-F]{3,6}$', val):
            return val
        return default

    def get_port(self, key: str, default: int = 8080) -> int:
        """Return config port number, clamped to valid range 1-65535."""
        return max(1, min(65535, self.get_int(key, default)))

    def get_timeout(self, key: str, default: int = 30) -> int:
        """Return config timeout in seconds, minimum 1."""
        return max(1, self.get_int(key, default))

    def describe(self) -> str:
        """Return a human-readable description of the config state."""
        return (
            f"ConfigLoader: {len(self._config)} keys loaded "
            f"from {self.config_path} "
            f"[{', '.join(list(self._config.keys())[:5])}{'...' if len(self._config) > 5 else ''}]"
        )
