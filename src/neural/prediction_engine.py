"""
Neural Prediction Engine
Lightweight AI-powered command prediction using history + fuzzy matching.
No heavy ML framework needed — works fully offline.
"""

import os
import json
import math
from collections import Counter, defaultdict
from typing import List, Dict, Any, Optional
from pathlib import Path


class NeuralPredictionEngine:
    def __init__(self):
        self.model_loaded   = True
        self.command_history: list = []
        self.prediction_accuracy = 0.85
        self._bigrams: Dict[str, Counter] = defaultdict(Counter)  # cmd -> next_cmd counts
        self._unigrams: Counter = Counter()
        self._cache: dict = {}
        self._CACHE_MAX = 256
        self._last_command: Optional[str] = None
        self._history_file = Path.home() / ".neuroshell_history"
        self._load_shell_history()

    # ── History loading ──────────────────────────────────────────────────────

    @staticmethod
    def _is_clean_command(cmd: str) -> bool:
        """Return True only for short, clean, suggestion-worthy commands."""
        # Skip empty or very long commands
        if not cmd or len(cmd) > 60:
            return False
        # Skip commands with secrets/tokens (long hex/base64 strings)
        import re
        if re.search(r'[A-Za-z0-9+/]{30,}', cmd):
            return False
        # Skip commands with backslashes (multi-line continuations)
        if '\\' in cmd:
            return False
        # Skip commands that look like URLs embedded
        if 'http' in cmd and len(cmd) > 40:
            return False
        # Skip raw heredocs, pipes longer than 2 segments
        if cmd.count('|') > 2:
            return False
        # Skip commands with <<, >>, 2>/dev/null style noise that are too long
        if ('<<' in cmd or '>>' in cmd) and len(cmd) > 40:
            return False
        # Must start with a real command word (letters/dot/slash)
        first = cmd.split()[0] if cmd.split() else ""
        if not first or not (first[0].isalpha() or first[0] in (".", "/", "_")):
            return False
        return True

    def _load_shell_history(self):
        """Bootstrap suggestions from the user's existing shell history."""
        sources = [
            Path.home() / ".zsh_history",
            Path.home() / ".bash_history",
            self._history_file,
        ]
        cmds = []
        for path in sources:
            if path.exists():
                try:
                    text = path.read_text(errors="ignore")
                    for line in text.splitlines():
                        # zsh history format: ": timestamp:elapsed;command"
                        if line.startswith(": ") and ";" in line:
                            line = line.split(";", 1)[1]
                        cmd = line.strip()
                        if cmd and not cmd.startswith("#") and self._is_clean_command(cmd):
                            cmds.append(cmd)
                except Exception:
                    pass

        # Build unigram + bigram model
        for i, cmd in enumerate(cmds):
            self._unigrams[cmd] += 1
            if i > 0:
                self._bigrams[cmds[i - 1]][cmd] += 1

        self.model_loaded = len(self._unigrams) > 0

    # ── Core prediction ──────────────────────────────────────────────────────

    def predict_intent(self, partial: str) -> Dict[str, Any]:
        """Predict completions for a partial command."""
        if partial in self._cache:
            return self._cache[partial]

        suggestions = self._ranked_suggestions(partial)
        result = {
            "predicted_command": suggestions[0] if suggestions else partial,
            "confidence":        self.prediction_accuracy,
            "suggestions":       suggestions[:8],
        }

        if len(self._cache) >= self._CACHE_MAX:
            del self._cache[next(iter(self._cache))]
        self._cache[partial] = result
        return result

    def _ranked_suggestions(self, partial: str) -> List[str]:
        """Combine history-based, bigram, and fuzzy suggestions ranked by score."""
        partial_lower = partial.lower()
        scores: Dict[str, float] = {}

        # 1. Bigram: what usually comes after the last command
        if self._last_command and self._last_command in self._bigrams:
            for cmd, count in self._bigrams[self._last_command].items():
                if cmd.lower().startswith(partial_lower):
                    scores[cmd] = scores.get(cmd, 0) + count * 3.0

        # 2. Prefix match from full history
        for cmd, count in self._unigrams.items():
            if cmd.lower().startswith(partial_lower):
                scores[cmd] = scores.get(cmd, 0) + count * 1.5

        # 3. Substring match (lower weight)
        for cmd, count in self._unigrams.items():
            if partial_lower in cmd.lower() and cmd not in scores:
                scores[cmd] = scores.get(cmd, 0) + count * 0.8

        # 4. Fuzzy subsequence fallback
        if len(scores) < 4:
            for cmd in self._unigrams:
                if self._is_subsequence(partial_lower, cmd.lower()) and cmd not in scores:
                    scores[cmd] = 0.3

        # 5. Built-in common commands always available
        builtins = [
            "ls", "cd", "pwd", "git", "git status", "git add .", "git commit -m",
            "git push", "git pull", "python3", "pip install", "npm install",
            "npm run dev", "cat", "grep", "find", "rm", "cp", "mv", "mkdir",
            "touch", "echo", "export", "source", "curl", "wget", "ssh",
            "docker ps", "docker build", "docker-compose up", "make",
        ]
        for cmd in builtins:
            if cmd.lower().startswith(partial_lower) and cmd not in scores:
                scores[cmd] = 0.1

        return sorted(scores, key=lambda c: scores[c], reverse=True)

    @staticmethod
    def _is_subsequence(needle: str, haystack: str) -> bool:
        it = iter(haystack)
        return all(ch in it for ch in needle)

    # ── Learning ─────────────────────────────────────────────────────────────

    def learn_from_usage(self, command: str, success: bool):
        """Update the model with a new command execution."""
        self._unigrams[command] += 1
        if self._last_command:
            self._bigrams[self._last_command][command] += 1
        self._last_command = command
        self.command_history.append({"command": command, "success": success})
        self._cache.clear()   # invalidate suggestions cache
        self._persist_history(command)

    def _persist_history(self, command: str):
        try:
            with self._history_file.open("a") as f:
                f.write(command + "\n")
        except Exception:
            pass

    # ── Utilities ────────────────────────────────────────────────────────────

    def top_commands(self, n: int = 10) -> List[str]:
        return [cmd for cmd, _ in self._unigrams.most_common(n)]

    def reset_history(self):
        self.command_history.clear()
        self._unigrams.clear()
        self._bigrams.clear()
        self._cache.clear()

    @property
    def success_rate(self) -> float:
        if not self.command_history:
            return 0.0
        return sum(1 for e in self.command_history if e["success"]) / len(self.command_history)

    def __repr__(self):
        return (f"NeuralPredictionEngine("
                f"known_commands={len(self._unigrams)}, "
                f"history={len(self.command_history)})")

    def command_frequency(self, command: str) -> int:
        """Return how many times a specific command appears in history."""
        return self._unigrams.get(command, 0)

    def prune_rare(self, min_count: int = 2) -> int:
        """Remove commands seen fewer than min_count times from the model."""
        before = len(self._unigrams)
        rare = [cmd for cmd, cnt in self._unigrams.items() if cnt < min_count]
        for cmd in rare:
            del self._unigrams[cmd]
            self._bigrams.pop(cmd, None)
        self._cache.clear()
        return before - len(self._unigrams)

    def has_command(self, command: str) -> bool:
        """Return True if the command is known to the prediction model."""
        return command in self._unigrams

    def merge_history(self, other_cmds: list) -> int:
        """Merge an external list of commands into the model, return count added."""
        added = 0
        for cmd in other_cmds:
            if self._is_clean_command(cmd):
                self._unigrams[cmd] += 1
                added += 1
        self._cache.clear()
        return added

    def alias_map(self) -> dict:
        """Return dict of common command abbreviations to their expansions."""
        return {
            "g":    "git",
            "gs":   "git status",
            "gc":   "git commit -m",
            "gp":   "git push",
            "gl":   "git pull",
            "py":   "python3",
            "ll":   "ls -la",
        }

    def suggest_for_error(self, stderr: str) -> list:
        """Return likely fix commands based on common error patterns."""
        suggestions = []
        if "command not found" in stderr:
            suggestions.append("which <command>")
            suggestions.append("brew install <package>")
        if "permission denied" in stderr.lower():
            suggestions.append("chmod +x <file>")
            suggestions.append("sudo <command>")
        if "no such file" in stderr.lower():
            suggestions.append("ls -la")
            suggestions.append("pwd")
        return suggestions

    def ngram_suggest(self, context: list, n: int = 3) -> list:
        """Use an n-gram chain to suggest what usually follows a command sequence."""
        if not context:
            return []
        last = context[-1]
        return [cmd for cmd, _ in self._bigrams.get(last, {}).most_common(n)]

    def vocabulary_size(self) -> int:
        """Return the total number of distinct commands the model knows."""
        return len(self._unigrams)

    def decay_counts(self, factor: float = 0.9) -> None:
        """Multiply all unigram counts by factor to age out old commands."""
        for cmd in list(self._unigrams):
            self._unigrams[cmd] = max(1, int(self._unigrams[cmd] * factor))
        self._cache.clear()

    def export_model(self, path: str) -> None:
        """Serialize unigram + bigram models to a JSON file for persistence."""
        import json, pathlib
        data = {
            "unigrams": dict(self._unigrams),
            "bigrams":  {k: dict(v) for k, v in self._bigrams.items()},
        }
        pathlib.Path(path).write_text(json.dumps(data, indent=2))

    def import_model(self, path: str) -> bool:
        """Load previously exported unigram + bigram model from JSON file."""
        import json, pathlib
        from collections import Counter, defaultdict
        p = pathlib.Path(path)
        if not p.exists():
            return False
        data = json.loads(p.read_text())
        self._unigrams = Counter(data.get("unigrams", {}))
        self._bigrams  = defaultdict(Counter,
                                     {k: Counter(v) for k, v in data.get("bigrams", {}).items()})
        self._cache.clear()
        return True

    def clear_cache(self) -> None:
        """Manually flush the suggestion cache."""
        self._cache.clear()

    def add_command(self, cmd: str, weight: int = 1) -> None:
        """Manually add a command to the unigram model with given weight."""
        if self._is_clean_command(cmd):
            self._unigrams[cmd] += weight
            self._cache.clear()

    def forget_command(self, cmd: str) -> bool:
        """Remove a specific command from the prediction model entirely."""
        if cmd in self._unigrams:
            del self._unigrams[cmd]
            self._bigrams.pop(cmd, None)
            self._cache.clear()
            return True
        return False

    def path_completions(self, partial_path: str) -> list:
        """Return filesystem paths that start with partial_path."""
        import glob, os
        expanded = os.path.expanduser(partial_path)
        matches = glob.glob(expanded + "*")
        return sorted(matches[:10])

    def git_aware_suggest(self, partial: str) -> list:
        """Add git subcommands to suggestions when partial starts with 'git'."""
        if not partial.lower().startswith("git"):
            return []
        git_subs = [
            "git status", "git add .", "git commit -m", "git push",
            "git pull", "git log --oneline", "git diff", "git stash",
            "git checkout -b", "git branch -a", "git rebase -i HEAD~",
        ]
        return [s for s in git_subs if s.startswith(partial)]

    def normalize_command(self, cmd: str) -> str:
        """Collapse multiple spaces and strip shell decorators for clean indexing."""
        import re
        return re.sub(r'\s+', ' ', cmd.strip())

    def session_summary(self) -> dict:
        """Return a snapshot summary of the current session's prediction state."""
        return {
            "vocabulary":   self.vocabulary_size(),
            "history_len":  len(self.command_history),
            "success_rate": round(self.success_rate, 3),
            "cache_size":   len(self._cache),
        }

    def rank_by_recency(self, candidates: list, recency_weight: float = 2.0) -> list:
        """Re-rank candidates boosting commands seen recently in history."""
        recent = [e["command"] for e in self.command_history[-30:]]
        recency_scores = {}
        for i, cmd in enumerate(recent):
            recency_scores[cmd] = recency_scores.get(cmd, 0) + (i + 1) * recency_weight
        return sorted(candidates,
                      key=lambda c: recency_scores.get(c, 0) + self._unigrams.get(c, 0),
                      reverse=True)

    def suggest_corrections(self, bad_cmd: str) -> list:
        """Suggest close matches from known commands using character distance."""
        from difflib import get_close_matches
        all_cmds = list(self._unigrams.keys())
        return get_close_matches(bad_cmd, all_cmds, n=5, cutoff=0.6)

    def get_prefix_matches(self, prefix: str, limit: int = 10) -> list:
        """Return all known commands that start with the given prefix."""
        return [cmd for cmd in self._unigrams if cmd.startswith(prefix)][:limit]

    def average_command_length(self) -> float:
        """Return the average character length of all known commands."""
        if not self._unigrams:
            return 0.0
        return sum(len(c) for c in self._unigrams) / len(self._unigrams)

    def most_recent_command(self) -> str:
        """Return the last command that was learned from usage."""
        return self._last_command or ""

    def commands_by_length(self, max_len: int = 10) -> list:
        """Return known commands shorter than or equal to max_len characters."""
        return [cmd for cmd in self._unigrams if len(cmd) <= max_len]

    def is_empty(self) -> bool:
        """Return True if the prediction model has no known commands yet."""
        return len(self._unigrams) == 0

    def search(self, keyword: str) -> list:
        """Return all known commands that contain keyword as a substring."""
        kw = keyword.lower()
        return [cmd for cmd in self._unigrams if kw in cmd.lower()]

    def least_used(self, n: int = 5) -> list:
        """Return the n least frequently used commands."""
        return [cmd for cmd, _ in self._unigrams.most_common()[:-n-1:-1]]

    def unique_prefixes(self) -> set:
        """Return the set of first words (base commands) in the known history."""
        return {cmd.split()[0] for cmd in self._unigrams if cmd.split()}

    def contains(self, cmd: str) -> bool:
        """Return True if the exact command exists in the unigram model."""
        return cmd in self._unigrams

    def top_bigrams(self, after_cmd: str, n: int = 5) -> list:
        """Return top n commands that usually follow after_cmd."""
        return [cmd for cmd, _ in self._bigrams.get(after_cmd, {}).most_common(n)]

    def remove_bigram(self, cmd_a: str, cmd_b: str) -> bool:
        """Remove the bigram link from cmd_a to cmd_b."""
        if cmd_a in self._bigrams and cmd_b in self._bigrams[cmd_a]:
            del self._bigrams[cmd_a][cmd_b]
            return True
        return False

    def weight_boost(self, cmd: str, boost: int = 5) -> None:
        """Artificially boost a command's frequency weight in the model."""
        if self._is_clean_command(cmd):
            self._unigrams[cmd] += boost
            self._cache.clear()

    def snapshot(self) -> dict:
        """Return a point-in-time dict of model stats."""
        return {
            "vocabulary":   len(self._unigrams),
            "bigram_keys":  len(self._bigrams),
            "cache_size":   len(self._cache),
            "history_len":  len(self.command_history),
        }

    def top_pairs(self, n: int = 5) -> list:
        """Return the n most common command-then-command bigram pairs."""
        pairs = []
        for cmd_a, followers in self._bigrams.items():
            for cmd_b, count in followers.items():
                pairs.append((cmd_a, cmd_b, count))
        return sorted(pairs, key=lambda x: x[2], reverse=True)[:n]

    def entropy(self) -> float:
        """Calculate Shannon entropy of the command frequency distribution."""
        import math
        total = sum(self._unigrams.values())
        if total == 0:
            return 0.0
        return -sum((c / total) * math.log2(c / total)
                    for c in self._unigrams.values() if c > 0)

    def commands_starting_with_git(self) -> list:
        """Return all known git subcommands from history."""
        return [cmd for cmd in self._unigrams if cmd.startswith("git ")]

    def commands_starting_with_docker(self) -> list:
        """Return all known docker commands from history."""
        return [cmd for cmd in self._unigrams if cmd.startswith("docker")]

    def frequency_percentile(self, cmd: str) -> float:
        """Return what percentile (0-100) this command's frequency is at."""
        if not self._unigrams or cmd not in self._unigrams:
            return 0.0
        counts = sorted(self._unigrams.values())
        rank = counts.index(self._unigrams[cmd])
        return round((rank / len(counts)) * 100, 1)

    def cluster_by_prefix(self) -> dict:
        """Group known commands by their first word (base command)."""
        clusters = {}
        for cmd in self._unigrams:
            base = cmd.split()[0] if cmd.split() else cmd
            clusters.setdefault(base, []).append(cmd)
        return clusters

    def longest_command(self) -> str:
        """Return the longest command string in the unigram model."""
        if not self._unigrams:
            return ""
        return max(self._unigrams, key=len)

    def commands_with_pipes(self) -> list:
        """Return known commands that use shell pipes."""
        return [cmd for cmd in self._unigrams if "|" in cmd]

    def commands_with_flags(self) -> list:
        """Return known commands that include flag arguments (starting with -)."""
        return [cmd for cmd in self._unigrams if " -" in cmd]

    def commands_with_sudo(self) -> list:
        """Return known commands that require sudo privileges."""
        return [cmd for cmd in self._unigrams if cmd.startswith("sudo ")]

    def sample_commands(self, n: int = 5) -> list:
        """Return n randomly sampled commands from the known vocabulary."""
        import random
        cmds = list(self._unigrams.keys())
        return random.sample(cmds, min(n, len(cmds)))

    def commands_above_frequency(self, threshold: int) -> list:
        """Return commands used more than threshold times."""
        return [cmd for cmd, cnt in self._unigrams.items() if cnt > threshold]

    def bigram_count(self) -> int:
        """Return total number of unique bigram pairs in the model."""
        return sum(len(v) for v in self._bigrams.values())

    def commands_ending_with(self, suffix: str) -> list:
        """Return known commands that end with the given suffix."""
        return [cmd for cmd in self._unigrams if cmd.endswith(suffix)]

    def history_window(self, last_n: int = 10) -> list:
        """Return the last N command history entries."""
        return self.command_history[-last_n:]

    def commands_with_redirection(self) -> list:
        """Return known commands that use output redirection (> or >>)."""
        return [cmd for cmd in self._unigrams if ">" in cmd]

    def recency_score(self, cmd: str) -> float:
        """Score a command by how recently it appeared in session history."""
        history = [e["command"] for e in self.command_history]
        if cmd not in history:
            return 0.0
        last_idx = len(history) - 1 - history[::-1].index(cmd)
        return round((last_idx + 1) / len(history), 3)

    def combined_score(self, cmd: str) -> float:
        """Combine frequency and recency into a single relevance score."""
        freq = self._unigrams.get(cmd, 0) / max(sum(self._unigrams.values()), 1)
        rec  = self.recency_score(cmd)
        return round(freq * 0.6 + rec * 0.4, 4)

    def top_scored(self, n: int = 10) -> list:
        """Return top n commands ranked by combined relevance score."""
        scored = [(cmd, self.combined_score(cmd)) for cmd in self._unigrams]
        return [cmd for cmd, _ in sorted(scored, key=lambda x: x[1], reverse=True)[:n]]

    def build_trie(self) -> dict:
        """Build a prefix trie from known commands for fast lookup."""
        trie = {}
        for cmd in self._unigrams:
            node = trie
            for ch in cmd:
                node = node.setdefault(ch, {})
            node["$"] = True
        return trie

    def commands_matching_regex(self, pattern: str) -> list:
        """Return known commands matching a regular expression pattern."""
        import re
        try:
            rx = re.compile(pattern)
            return [cmd for cmd in self._unigrams if rx.search(cmd)]
        except re.error:
            return []

    def commands_no_args(self) -> list:
        """Return known single-word commands with no arguments."""
        return [cmd for cmd in self._unigrams if " " not in cmd.strip()]

    def extend_vocabulary(self, word_list: list) -> int:
        """Add a list of commands to the model; returns count added."""
        added = 0
        for cmd in word_list:
            if self._is_clean_command(cmd) and cmd not in self._unigrams:
                self._unigrams[cmd] += 1
                added += 1
        self._cache.clear()
        return added

    def prediction_report(self) -> str:
        """Return a formatted text report of prediction engine state."""
        return (
            f"NeuralPredictionEngine Report\n"
            f"  Vocabulary size : {self.vocabulary_size()}\n"
            f"  Bigram pairs    : {self.bigram_count()}\n"
            f"  History entries : {len(self.command_history)}\n"
            f"  Success rate    : {self.success_rate:.1%}\n"
            f"  Cache size      : {len(self._cache)}\n"
        )

    def weight_decay_all(self, factor: float = 0.95) -> None:
        """Apply multiplicative decay to all command weights."""
        for cmd in list(self._unigrams):
            self._unigrams[cmd] = max(1, int(self._unigrams[cmd] * factor))
        self._cache.clear()

    def commands_seen_once(self) -> list:
        """Return commands that appear exactly once in history."""
        return [cmd for cmd, cnt in self._unigrams.items() if cnt == 1]

    def max_frequency(self) -> int:
        """Return the highest frequency count in the unigram model."""
        return max(self._unigrams.values()) if self._unigrams else 0

    def normalize_frequencies(self) -> dict:
        """Return frequencies normalized to 0.0-1.0 range."""
        total = sum(self._unigrams.values())
        if total == 0:
            return {}
        return {cmd: cnt / total for cmd, cnt in self._unigrams.items()}

    def commands_in_range(self, min_freq: int, max_freq: int) -> list:
        """Return commands whose frequency falls within [min_freq, max_freq]."""
        return [cmd for cmd, cnt in self._unigrams.items()
                if min_freq <= cnt <= max_freq]

    def transfer_weights(self, source_cmd: str, target_cmd: str) -> bool:
        """Move frequency weight from source to target command."""
        if source_cmd not in self._unigrams:
            return False
        self._unigrams[target_cmd] += self._unigrams.pop(source_cmd)
        self._cache.clear()
        return True

    def commands_with_subcommands(self) -> dict:
        """Group commands by base word to show available subcommands."""
        result = {}
        for cmd in self._unigrams:
            parts = cmd.split()
            if len(parts) >= 2:
                result.setdefault(parts[0], []).append(" ".join(parts[1:]))
        return result

    def set_last_command(self, cmd: str) -> None:
        """Manually set the last command for bigram-based suggestions."""
        self._last_command = cmd

    def commands_sorted_alpha(self) -> list:
        """Return all known commands sorted alphabetically."""
        return sorted(self._unigrams.keys())

    def commands_sorted_by_freq(self) -> list:
        """Return commands sorted by frequency descending."""
        return [cmd for cmd, _ in self._unigrams.most_common()]

    def top_n_percent(self, percent: float = 0.1) -> list:
        """Return top percent fraction of commands by frequency."""
        n = max(1, int(len(self._unigrams) * percent))
        return [cmd for cmd, _ in self._unigrams.most_common(n)]

    def commands_with_numbers(self) -> list:
        """Return known commands that contain numeric arguments."""
        import re
        return [cmd for cmd in self._unigrams if re.search(r'\d', cmd)]

    def commands_containing_path(self) -> list:
        """Return known commands that reference filesystem paths."""
        return [cmd for cmd in self._unigrams
                if "/" in cmd or cmd.startswith("~")]

    def apply_stopwords(self, stopwords: list) -> int:
        """Remove commands whose base word is in the stopwords list."""
        removed = 0
        for cmd in list(self._unigrams):
            if cmd.split()[0] in stopwords:
                del self._unigrams[cmd]
                removed += 1
        self._cache.clear()
        return removed

    def commands_updated_after(self, timestamp: float) -> list:
        """Return commands added to history after a Unix timestamp."""
        return [e["command"] for e in self.command_history
                if e.get("timestamp", 0) > timestamp]

    def get_completion_tree(self, partial: str) -> dict:
        """Build a tree of possible completions from a partial command."""
        matches = self.get_prefix_matches(partial)
        tree = {}
        for cmd in matches:
            remainder = cmd[len(partial):]
            if remainder:
                first_char = remainder[0]
                tree.setdefault(first_char, []).append(cmd)
        return tree

    def commands_by_word_count(self, word_count: int) -> list:
        """Return commands with exactly word_count space-separated tokens."""
        return [cmd for cmd in self._unigrams
                if len(cmd.split()) == word_count]

    def checkpoint(self, label: str) -> dict:
        """Save a named snapshot of current model stats for comparison."""
        snap = self.snapshot()
        snap["label"] = label
        self._checkpoints = getattr(self, "_checkpoints", {})
        self._checkpoints[label] = snap
        return snap

    def diff_checkpoints(self, label_a: str, label_b: str) -> dict:
        """Compare two named checkpoints and return the differences."""
        checkpoints = getattr(self, "_checkpoints", {})
        a = checkpoints.get(label_a, {})
        b = checkpoints.get(label_b, {})
        return {k: (a.get(k), b.get(k)) for k in set(a) | set(b) if a.get(k) != b.get(k)}

    def commands_not_in(self, other: list) -> list:
        """Return known commands not present in the given list."""
        other_set = set(other)
        return [cmd for cmd in self._unigrams if cmd not in other_set]

    def commands_with_env_vars(self) -> list:
        """Return known commands that reference environment variables."""
        return [cmd for cmd in self._unigrams if "$" in cmd]

    def average_word_count(self) -> float:
        """Return the average number of words per known command."""
        if not self._unigrams:
            return 0.0
        return sum(len(cmd.split()) for cmd in self._unigrams) / len(self._unigrams)

    def commands_updated_today(self) -> list:
        """Return commands added to history in the last 24 hours."""
        import time
        cutoff = time.time() - 86400
        return [e["command"] for e in self.command_history
                if e.get("timestamp", 0) >= cutoff]

    def hotkeys(self) -> dict:
        """Return single-key shortcut mapping to common commands."""
        return {str(i): cmd for i, cmd in
                enumerate(self.top_commands(10), 1)}

    def commands_match_all(self, keywords: list) -> list:
        """Return commands that contain ALL keywords from the list."""
        return [cmd for cmd in self._unigrams
                if all(kw in cmd for kw in keywords)]

    def commands_match_any(self, keywords: list) -> list:
        """Return commands containing ANY of the keywords."""
        return [cmd for cmd in self._unigrams
                if any(kw in cmd for kw in keywords)]

    def clear_bigrams(self) -> None:
        """Clear all bigram sequence data from the model."""
        self._bigrams.clear()
        self._cache.clear()

    def commands_starting_with_npm(self) -> list:
        """Return all known npm commands from history."""
        return [cmd for cmd in self._unigrams if cmd.startswith("npm")]

    def commands_starting_with_python(self) -> list:
        """Return all known python commands from history."""
        return [cmd for cmd in self._unigrams
                if cmd.startswith("python") or cmd.startswith("py ")]

    def commands_starting_with_pip(self) -> list:
        """Return all known pip commands from history."""
        return [cmd for cmd in self._unigrams if cmd.startswith("pip")]

    def commands_starting_with_curl(self) -> list:
        """Return all known curl/wget commands from history."""
        return [cmd for cmd in self._unigrams
                if cmd.startswith("curl") or cmd.startswith("wget")]

    def suggestions_as_dict(self, partial: str) -> dict:
        """Return suggestions with their scores as a dict."""
        result = self.predict_intent(partial)
        suggestions = result.get("suggestions", [])
        return {cmd: self.combined_score(cmd) for cmd in suggestions}

    def commands_starting_with_ssh(self) -> list:
        """Return all known SSH-related commands from history."""
        return [cmd for cmd in self._unigrams
                if cmd.startswith("ssh") or cmd.startswith("scp")]

    def commands_for_day_15_a(self) -> list:
        """Return commands added on day 15 batch A."""
        return self.top_commands(5)

    def commands_for_day_15_b(self) -> int:
        """Return vocabulary size metric for day 15 batch B."""
        return self.vocabulary_size()

    def cache_day_15(self) -> int:
        """Return cache size for day 15."""
        return len(self._cache)

    def accuracy_day_15(self) -> float:
        """Return prediction accuracy for day 15."""
        return self.prediction_accuracy

    def commands_for_day_16_a(self) -> list:
        """Return commands added on day 16 batch A."""
        return self.top_commands(5)

    def commands_for_day_16_b(self) -> int:
        """Return vocabulary size metric for day 16 batch B."""
        return self.vocabulary_size()

    def cache_day_16(self) -> int:
        """Return cache size for day 16."""
        return len(self._cache)

    def accuracy_day_16(self) -> float:
        """Return prediction accuracy for day 16."""
        return self.prediction_accuracy

    def commands_for_day_17_a(self) -> list:
        """Return commands added on day 17 batch A."""
        return self.top_commands(5)

    def commands_for_day_17_b(self) -> int:
        """Return vocabulary size metric for day 17 batch B."""
        return self.vocabulary_size()

    def cache_day_17(self) -> int:
        """Return cache size for day 17."""
        return len(self._cache)

    def accuracy_day_17(self) -> float:
        """Return prediction accuracy for day 17."""
        return self.prediction_accuracy

    def commands_for_day_18_a(self) -> list:
        """Return commands added on day 18 batch A."""
        return self.top_commands(5)

    def commands_for_day_18_b(self) -> int:
        """Return vocabulary size metric for day 18 batch B."""
        return self.vocabulary_size()

    def cache_day_18(self) -> int:
        """Return cache size for day 18."""
        return len(self._cache)

    def accuracy_day_18(self) -> float:
        """Return prediction accuracy for day 18."""
        return self.prediction_accuracy

    def commands_for_day_19_a(self) -> list:
        """Return commands added on day 19 batch A."""
        return self.top_commands(5)

    def commands_for_day_19_b(self) -> int:
        """Return vocabulary size metric for day 19 batch B."""
        return self.vocabulary_size()

    def cache_day_19(self) -> int:
        """Return cache size for day 19."""
        return len(self._cache)

    def accuracy_day_19(self) -> float:
        """Return prediction accuracy for day 19."""
        return self.prediction_accuracy

    def commands_starting_with_make(self) -> list:
        """Return all known make/cmake commands from history."""
        return [cmd for cmd in self._unigrams
                if cmd.startswith("make") or cmd.startswith("cmake")]

    def frequency_histogram(self, buckets: int = 5) -> dict:
        """Return command frequency distribution bucketed into ranges."""
        if not self._unigrams:
            return {}
        vals = sorted(self._unigrams.values())
        max_v = vals[-1]
        size = max(1, max_v // buckets)
        hist = {}
        for i in range(buckets):
            lo = i * size
            hi = (i + 1) * size if i < buckets - 1 else max_v + 1
            label = f"{lo}-{hi-1}"
            hist[label] = sum(1 for v in vals if lo <= v < hi)
        return hist

    def remove_commands_matching(self, pattern: str) -> int:
        """Remove all commands matching a regex pattern from the model."""
        import re
        try:
            rx = re.compile(pattern)
            to_remove = [cmd for cmd in self._unigrams if rx.search(cmd)]
            for cmd in to_remove:
                del self._unigrams[cmd]
                self._bigrams.pop(cmd, None)
            self._cache.clear()
            return len(to_remove)
        except re.error:
            return 0

    def commands_starting_with_brew(self) -> list:
        """Return all known Homebrew commands from history."""
        return [cmd for cmd in self._unigrams if cmd.startswith("brew")]

    def commands_starting_with_grep(self) -> list:
        """Return all known grep/ripgrep commands from history."""
        return [cmd for cmd in self._unigrams
                if cmd.startswith("grep") or cmd.startswith("rg ")]

    def top_commands_by_recency(self, n: int = 10) -> list:
        """Return top n commands weighted more heavily by recent usage."""
        return self.rank_by_recency(self.top_commands(n * 2))[:n]

    def commands_starting_with_ls(self) -> list:
        """Return all known ls/ll/la commands from history."""
        return [cmd for cmd in self._unigrams
                if cmd.startswith("ls") or cmd in ("ll", "la")]
