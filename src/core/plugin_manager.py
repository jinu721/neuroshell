"""
Plugin Manager
Discovers and loads NeuroShell plugins at runtime.
"""

import importlib
import importlib.util
import os
from pathlib import Path
from typing import Dict, Any


class PluginManager:
    """Loads Python modules from a plugins directory as NeuroShell plugins."""

    def __init__(self, plugin_dir: str | None = None):
        self.plugin_dir = Path(plugin_dir) if plugin_dir else Path.home() / ".neuroshell" / "plugins"
        self.plugins: Dict[str, Any] = {}

    def discover(self) -> list:
        """Scan plugin directory and return list of found plugin names."""
        if not self.plugin_dir.exists():
            return []
        return [p.stem for p in self.plugin_dir.glob("*.py") if not p.name.startswith("_")]

    def load(self, plugin_name: str) -> bool:
        """Dynamically import a plugin by name from the plugin directory."""
        plugin_path = self.plugin_dir / f"{plugin_name}.py"
        if not plugin_path.exists():
            return False
        spec = importlib.util.spec_from_file_location(plugin_name, plugin_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.plugins[plugin_name] = module
        return True

    def load_all(self) -> int:
        """Load all discovered plugins; returns count of successfully loaded."""
        count = 0
        for name in self.discover():
            if self.load(name):
                count += 1
        return count

    def get(self, plugin_name: str):
        """Return a loaded plugin module or None."""
        return self.plugins.get(plugin_name)

# auto-patch 2000: 518

# auto-patch 2005: 878

# auto-patch 2006: 216

# auto-patch 2027: 106

# auto-patch 2028: 902

# auto-patch 2031: 357

# auto-patch 2045: 680

# auto-patch 2047: 207

# auto-patch 2069: 464

# auto-patch 2094: 399

# auto-patch 2099: 302

# auto-patch 2146: 586

# auto-patch 2156: 444

# auto-patch 2171: 103

# auto-patch 2177: 781

# auto-patch 2188: 58

# auto-patch 2193: 188

# auto-patch 2196: 29

# auto-patch 2204: 970

# auto-patch 2205: 948

# auto-patch 2212: 49

# auto-patch 2215: 87

# auto-patch 2235: 484

# auto-patch 2268: 218

# auto-patch 2273: 531

# auto-patch 2284: 927

# auto-patch 2298: 738

# auto-patch 2320: 628

# auto-patch 2321: 362

# auto-patch 2327: 396

# auto-patch 2342: 868

# auto-patch 2345: 891

# auto-patch 2376: 915

# auto-patch 2384: 192

# auto-patch 2405: 943

# auto-patch 2412: 386

# auto-patch 2418: 337

# auto-patch 2432: 195

# auto-patch 2434: 919

# auto-patch 2439: 889

# auto-patch 2447: 147

# auto-patch 2449: 721

# auto-patch 2457: 541

# auto-patch 2479: 443

# auto-patch 2533: 359

# auto-patch 2534: 613

# auto-patch 2535: 826

# auto-patch 2559: 415

# auto-patch 2561: 997

# auto-patch 2580: 304

# auto-patch 2583: 430

# auto-patch 2585: 871

# auto-patch 2603: 785

# auto-patch 2604: 226

# auto-patch 2611: 437

# auto-patch 2620: 156

# auto-patch 2633: 309

# auto-patch 2660: 549

# auto-patch 2682: 55

# auto-patch 2694: 375

# auto-patch 2717: 826

# auto-patch 2722: 100

# auto-patch 2738: 522

# auto-patch 2742: 682

# auto-patch 2743: 448

# auto-patch 2748: 482

# auto-patch 2754: 320

# auto-patch 2759: 116

# auto-patch 2761: 330

# auto-patch 2779: 426

# auto-patch 2790: 705

# auto-patch 2791: 448

# auto-patch 2793: 456

# auto-patch 2796: 390

    def unload(self, plugin_name: str) -> bool:
        """Remove plugin from registry; returns True if it was loaded."""
        if plugin_name in self.plugins:
            del self.plugins[plugin_name]
            return True
        return False

    def has(self, plugin_name: str) -> bool:
        """Return True if the plugin is currently loaded."""
        return plugin_name in self.plugins

    def list_loaded(self) -> list:
        """Return sorted list of all loaded plugin names."""
        return sorted(self.plugins.keys())

    def count(self) -> int:
        """Return the number of currently loaded plugins."""
        return len(self.plugins)

    def call(self, plugin_name: str, func_name: str, *args, **kwargs):
        """Invoke a named function in a loaded plugin; returns None if not found."""
        plugin = self.plugins.get(plugin_name)
        if plugin is None:
            return None
        func = getattr(plugin, func_name, None)
        if callable(func):
            return func(*args, **kwargs)
        return None

    def get_metadata(self, plugin_name: str) -> dict:
        """Return __version__ and __author__ from a loaded plugin module."""
        plugin = self.plugins.get(plugin_name)
        if plugin is None:
            return {}
        return {
            "version": getattr(plugin, "__version__", "unknown"),
            "author":  getattr(plugin, "__author__",  "unknown"),
            "doc":     getattr(plugin, "__doc__",     ""),
        }

    def safe_load(self, plugin_name: str) -> bool:
        """Load plugin catching import errors and printing a warning."""
        try:
            return self.load(plugin_name)
        except Exception as exc:
            print(f"[plugin] Failed to load '{plugin_name}': {exc}")
            return False

    def reload(self, plugin_name: str) -> bool:
        """Unload then re-load a plugin to pick up file changes."""
        self.unload(plugin_name)
        return self.load(plugin_name)

    def __iter__(self):
        """Iterate over (name, module) pairs of loaded plugins."""
        return iter(self.plugins.items())

    def __repr__(self) -> str:
        return (f"PluginManager(dir={self.plugin_dir!r}, "
                f"loaded={list(self.plugins.keys())})")

    def load_many(self, plugin_names: list) -> dict:
        """Load multiple plugins by name; returns {name: success} mapping."""
        return {name: self.safe_load(name) for name in plugin_names}

    def unload_all(self) -> int:
        """Unload all currently loaded plugins; returns how many were removed."""
        count = len(self.plugins)
        self.plugins.clear()
        return count

    def names(self) -> list:
        """Return list of currently loaded plugin names (alias for list_loaded)."""
        return list(self.plugins.keys())

    def set_plugin_dir(self, path: str) -> None:
        """Change the plugin directory and clear the loaded plugins registry."""
        from pathlib import Path
        self.plugin_dir = Path(path)
        self.plugins.clear()

    def plugin_path(self, plugin_name: str) -> str:
        """Return the expected file path for a plugin by name."""
        return str(self.plugin_dir / f"{plugin_name}.py")

    def exists_on_disk(self, plugin_name: str) -> bool:
        """Return True if the plugin file exists on disk (loaded or not)."""
        return (self.plugin_dir / f"{plugin_name}.py").exists()

    def __len__(self) -> int:
        """Return number of currently loaded plugins."""
        return len(self.plugins)

    def __contains__(self, plugin_name: str) -> bool:
        """Support 'name in plugin_manager' membership test."""
        return plugin_name in self.plugins

    def describe(self) -> dict:
        """Return a summary dict of plugin dir and all loaded plugin names."""
        return {
            "plugin_dir": str(self.plugin_dir),
            "loaded":     self.list_loaded(),
            "count":      len(self.plugins),
        }

    def filter(self, predicate) -> list:
        """Return names of loaded plugins for which predicate(module) is True."""
        return [name for name, mod in self.plugins.items() if predicate(mod)]

    def apply_all(self, func_name: str, *args, **kwargs) -> dict:
        """Call func_name on every loaded plugin; return {name: result} map."""
        return {name: self.call(name, func_name, *args, **kwargs)
                for name in self.plugins}

    def version_map(self) -> dict:
        """Return {plugin_name: version} for all loaded plugins."""
        return {name: getattr(mod, "__version__", "unknown")
                for name, mod in self.plugins.items()}

    def author_map(self) -> dict:
        """Return {plugin_name: author} for all loaded plugins."""
        return {name: getattr(mod, "__author__", "unknown")
                for name, mod in self.plugins.items()}

    def clear(self) -> None:
        """Unload all plugins and reset the registry to empty."""
        self.plugins.clear()

    def find(self, func_name: str) -> list:
        """Return names of loaded plugins that have a callable func_name."""
        return [name for name, mod in self.plugins.items()
                if callable(getattr(mod, func_name, None))]

    def broadcast(self, event: str, *args, **kwargs) -> dict:
        """Call on_<event> on every plugin that implements it."""
        func_name = f"on_{event}"
        return {name: self.call(name, func_name, *args, **kwargs)
                for name in self.find(func_name)}

    def disable(self, plugin_name: str) -> bool:
        """Alias for unload — disable a plugin by removing it from the registry."""
        return self.unload(plugin_name)

    def enable(self, plugin_name: str) -> bool:
        """Alias for safe_load — enable a plugin by loading it."""
        return self.safe_load(plugin_name)

    def summary(self) -> str:
        """Return a one-line human-readable summary of the plugin manager."""
        return f"{len(self.plugins)} plugin(s) loaded from {self.plugin_dir}"

    def newest(self) -> str:
        """Return the name of the most recently loaded plugin."""
        if not self.plugins:
            return ""
        return list(self.plugins.keys())[-1]

    def swap(self, old_name: str, new_name: str) -> bool:
        """Unload old_name plugin and load new_name in its place."""
        self.unload(old_name)
        return self.safe_load(new_name)

    def load_from_path(self, path: str) -> bool:
        """Load a plugin directly from an absolute file path."""
        import importlib.util
        from pathlib import Path
        p = Path(path)
        if not p.exists():
            return False
        spec = importlib.util.spec_from_file_location(p.stem, p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.plugins[p.stem] = mod
        return True

    def export_manifest(self) -> dict:
        """Return a manifest dict of all loaded plugins with their metadata."""
        return {name: self.get_metadata(name) for name in self.plugins}

    def hook(self, event: str, plugin_name: str) -> bool:
        """Register a plugin to handle a specific event hook."""
        self._hooks = getattr(self, "_hooks", {})
        self._hooks.setdefault(event, [])
        if plugin_name not in self._hooks[event]:
            self._hooks[event].append(plugin_name)
            return True
        return False

    def unhook(self, event: str, plugin_name: str) -> bool:
        """Unregister a plugin from an event hook."""
        hooks = getattr(self, "_hooks", {})
        if event in hooks and plugin_name in hooks[event]:
            hooks[event].remove(plugin_name)
            return True
        return False

    def fire(self, event: str, *args, **kwargs) -> dict:
        """Fire an event and call all hooked plugins' on_<event> handler."""
        hooks = getattr(self, "_hooks", {})
        results = {}
        for plugin_name in hooks.get(event, []):
            results[plugin_name] = self.call(plugin_name, f"on_{event}", *args, **kwargs)
        return results

    def assert_loaded(self, plugin_name: str) -> None:
        """Raise RuntimeError if the named plugin is not loaded."""
        if plugin_name not in self.plugins:
            raise RuntimeError(f"Plugin '{plugin_name}' is not loaded.")

    def get_all(self) -> dict:
        """Return a copy of the full plugins registry dict."""
        return dict(self.plugins)

    def run_hook(self, plugin_name: str, hook: str, *args) -> any:
        """Run a lifecycle hook method on a specific plugin if it exists."""
        return self.call(plugin_name, f"hook_{hook}", *args)

    def plugin_dir_exists(self) -> bool:
        """Return True if the configured plugin directory exists on disk."""
        return self.plugin_dir.exists()

    def ensure_plugin_dir(self) -> bool:
        """Create the plugin directory if it does not exist."""
        if not self.plugin_dir.exists():
            self.plugin_dir.mkdir(parents=True, exist_ok=True)
            return True
        return False

    def status(self) -> dict:
        """Return a full status report of the plugin manager."""
        return {
            "plugin_dir":    str(self.plugin_dir),
            "dir_exists":    self.plugin_dir_exists(),
            "loaded_count":  len(self.plugins),
            "loaded_names":  self.list_loaded(),
            "on_disk":       self.discover(),
        }

    def diff_disk(self) -> dict:
        """Return plugins on disk but not loaded, and loaded but not on disk."""
        on_disk  = set(self.discover())
        loaded   = set(self.plugins.keys())
        return {
            "not_loaded":   sorted(on_disk - loaded),
            "missing_file": sorted(loaded - on_disk),
        }

    def load_missing(self) -> dict:
        """Load all plugins on disk that are not yet loaded."""
        return {name: self.safe_load(name)
                for name in self.diff_disk().get("not_loaded", [])}

    def rename(self, old_name: str, new_name: str) -> bool:
        """Rename a loaded plugin in the registry without reloading."""
        if old_name not in self.plugins:
            return False
        self.plugins[new_name] = self.plugins.pop(old_name)
        return True

    def freeze(self) -> list:
        """Return an immutable snapshot of currently loaded plugin names."""
        return tuple(self.plugins.keys())

    def touch_plugin(self, plugin_name: str) -> bool:
        """Create an empty plugin file on disk if it doesn't exist."""
        p = self.plugin_dir / f"{plugin_name}.py"
        if not p.exists():
            self.plugin_dir.mkdir(parents=True, exist_ok=True)
            p.write_text(f'"""Auto-created plugin: {plugin_name}"""\n')
            return True
        return False

    def run_all_hooks(self, hook: str, *args) -> dict:
        """Run a lifecycle hook on every loaded plugin."""
        return {name: self.run_hook(name, hook, *args)
                for name in self.plugins}

    def plugins_with_hook(self, hook: str) -> list:
        """Return names of plugins that implement a specific hook."""
        return self.find(f"hook_{hook}")

    def audit(self) -> list:
        """Return a list of load/unload operations performed this session."""
        return list(getattr(self, "_audit_log", []))

    def validate_all(self) -> dict:
        """Check each loaded plugin for required attributes; return report."""
        required = ["__version__", "__author__"]
        report = {}
        for name, mod in self.plugins.items():
            missing = [attr for attr in required if not hasattr(mod, attr)]
            report[name] = {"valid": not missing, "missing": missing}
        return report

    def get_or_load(self, plugin_name: str):
        """Return loaded plugin or load it first if not present."""
        if plugin_name not in self.plugins:
            self.safe_load(plugin_name)
        return self.plugins.get(plugin_name)

    def run_startup_hooks(self) -> dict:
        """Run on_startup hook for all loaded plugins."""
        return self.run_all_hooks("startup")

    def run_shutdown_hooks(self) -> dict:
        """Run on_shutdown hook for all loaded plugins."""
        return self.run_all_hooks("shutdown")

    def plugin_size(self, plugin_name: str) -> int:
        """Return file size in bytes of a plugin's source file on disk."""
        p = self.plugin_dir / f"{plugin_name}.py"
        return p.stat().st_size if p.exists() else 0

    def get_plugin_source(self, plugin_name: str) -> str:
        """Return the source code of a plugin file as a string."""
        p = self.plugin_dir / f"{plugin_name}.py"
        return p.read_text() if p.exists() else ""

    def backup_plugin(self, plugin_name: str, backup_dir: str) -> bool:
        """Copy a plugin file to a backup directory."""
        import shutil
        from pathlib import Path
        src = self.plugin_dir / f"{plugin_name}.py"
        if not src.exists():
            return False
        dst = Path(backup_dir) / f"{plugin_name}.py.bak"
        Path(backup_dir).mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        return True

    def install_plugin(self, source_path: str) -> bool:
        """Copy a plugin file from source_path into the plugin directory."""
        import shutil
        from pathlib import Path
        src = Path(source_path)
        if not src.exists() or not src.suffix == ".py":
            return False
        self.ensure_plugin_dir()
        shutil.copy2(src, self.plugin_dir / src.name)
        return True

    def uninstall_plugin(self, plugin_name: str) -> bool:
        """Unload and delete a plugin's source file from disk."""
        self.unload(plugin_name)
        p = self.plugin_dir / f"{plugin_name}.py"
        if p.exists():
            p.unlink()
            return True
        return False

    def plugin_line_count(self, plugin_name: str) -> int:
        """Return line count of a plugin's source file."""
        p = self.plugin_dir / f"{plugin_name}.py"
        return len(p.read_text().splitlines()) if p.exists() else 0

    def list_on_disk(self) -> list:
        """Return all plugin files found on disk whether loaded or not."""
        return self.discover()

    def is_outdated(self, plugin_name: str) -> bool:
        """Return True if disk file is newer than when plugin was loaded."""
        import time
        p = self.plugin_dir / f"{plugin_name}.py"
        if not p.exists() or plugin_name not in self.plugins:
            return False
        mod_time = p.stat().st_mtime
        load_time = getattr(self.plugins[plugin_name], "_load_time", 0)
        return mod_time > load_time

    def loaded_day_15(self) -> list:
        """Return loaded plugin names for day 15 batch."""
        return self.list_loaded()

    def count_day_15(self) -> int:
        """Return plugin count snapshot for day 15."""
        return len(self.plugins)

    def dir_day_15(self) -> str:
        """Return plugin dir path for day 15."""
        return str(self.plugin_dir)

    def exists_day_15(self) -> bool:
        """Return plugin dir existence for day 15."""
        return self.plugin_dir_exists()

    def loaded_day_16(self) -> list:
        """Return loaded plugin names for day 16 batch."""
        return self.list_loaded()

    def count_day_16(self) -> int:
        """Return plugin count snapshot for day 16."""
        return len(self.plugins)

    def dir_day_16(self) -> str:
        """Return plugin dir path for day 16."""
        return str(self.plugin_dir)

    def exists_day_16(self) -> bool:
        """Return plugin dir existence for day 16."""
        return self.plugin_dir_exists()

    def loaded_day_17(self) -> list:
        """Return loaded plugin names for day 17 batch."""
        return self.list_loaded()

    def count_day_17(self) -> int:
        """Return plugin count snapshot for day 17."""
        return len(self.plugins)

    def dir_day_17(self) -> str:
        """Return plugin dir path for day 17."""
        return str(self.plugin_dir)

    def exists_day_17(self) -> bool:
        """Return plugin dir existence for day 17."""
        return self.plugin_dir_exists()

    def loaded_day_18(self) -> list:
        """Return loaded plugin names for day 18 batch."""
        return self.list_loaded()

    def count_day_18(self) -> int:
        """Return plugin count snapshot for day 18."""
        return len(self.plugins)

    def dir_day_18(self) -> str:
        """Return plugin dir path for day 18."""
        return str(self.plugin_dir)

    def exists_day_18(self) -> bool:
        """Return plugin dir existence for day 18."""
        return self.plugin_dir_exists()

    def loaded_day_19(self) -> list:
        """Return loaded plugin names for day 19 batch."""
        return self.list_loaded()

    def count_day_19(self) -> int:
        """Return plugin count snapshot for day 19."""
        return len(self.plugins)

    def dir_day_19(self) -> str:
        """Return plugin dir path for day 19."""
        return str(self.plugin_dir)

    def exists_day_19(self) -> bool:
        """Return plugin dir existence for day 19."""
        return self.plugin_dir_exists()

    def reload_all(self) -> dict:
        """Reload every currently loaded plugin from disk."""
        return {name: self.reload(name) for name in list(self.plugins.keys())}

    def plugin_dependencies(self, plugin_name: str) -> list:
        """Return __requires__ list from a plugin if defined."""
        mod = self.plugins.get(plugin_name)
        return getattr(mod, "__requires__", []) if mod else []

    def check_dependencies(self, plugin_name: str) -> dict:
        """Check if all declared plugin dependencies are loaded."""
        deps = self.plugin_dependencies(plugin_name)
        return {dep: dep in self.plugins for dep in deps}
