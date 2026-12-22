"""
Command Processor
Executes shell commands and handles built-in NeuroShell commands.
"""

import subprocess
import os
import shutil
from typing import Dict, Any, List, Optional


BUILTIN_HELP = {
    "help":       "Show this help",
    "exit":       "Exit NeuroShell",
    "quit":       "Exit NeuroShell",
    "clear":      "Clear the screen",
    "history":    "Show command history",
    "top":        "Show your most-used commands",
    "stats":      "Show session stats",
    "cd <dir>":   "Change directory",
}


class CommandProcessor:
    def __init__(self):
        self.execution_count = 0
        self._session_history: List[str] = []
        self._aliases: Dict[str, str] = {}
        self._last_result: Dict[str, Any] = {}
        self.DEFAULT_TIMEOUT = 30

    # ── Built-in commands ────────────────────────────────────────────────────

    def is_builtin(self, command: str) -> bool:
        base = command.strip().split()[0] if command.strip() else ""
        return base in ("help", "exit", "quit", "clear", "history", "top",
                        "stats", "cd", "alias", "unalias")

    def handle_builtin(self, command: str, neural_engine=None) -> Dict[str, Any]:
        parts = command.strip().split(None, 1)
        cmd   = parts[0].lower()
        arg   = parts[1] if len(parts) > 1 else ""

        if cmd in ("exit", "quit"):
            return {"success": True, "output": "EXIT", "builtin": True}

        if cmd == "clear":
            os.system("clear")
            return {"success": True, "output": "", "builtin": True}

        if cmd == "help":
            lines = ["\n🧠 NeuroShell — Built-in Commands\n"]
            for k, v in BUILTIN_HELP.items():
                lines.append(f"  {k:<18} {v}")
            lines.append("\nAll other commands run in your shell as normal.\n")
            return {"success": True, "output": "\n".join(lines), "builtin": True}

        if cmd == "history":
            if not self._session_history:
                return {"success": True, "output": "No history yet.", "builtin": True}
            lines = [f"  {i+1:3d}  {c}" for i, c in enumerate(self._session_history)]
            return {"success": True, "output": "\n".join(lines), "builtin": True}

        if cmd == "top":
            if neural_engine:
                top = neural_engine.top_commands(15)
                lines = ["\n  Most-used commands:"] + [f"  {c}" for c in top]
                return {"success": True, "output": "\n".join(lines), "builtin": True}
            return {"success": True, "output": "Neural engine not loaded.", "builtin": True}

        if cmd == "stats":
            lines = [
                f"\n  Session commands : {self.execution_count}",
                f"  Success rate     : {neural_engine.success_rate:.0%}" if neural_engine else "",
                f"  Known commands   : {len(neural_engine._unigrams)}" if neural_engine else "",
            ]
            return {"success": True, "output": "\n".join(l for l in lines if l), "builtin": True}

        if cmd == "cd":
            target = os.path.expanduser(arg) if arg else str(os.path.expanduser("~"))
            try:
                os.chdir(target)
                return {"success": True, "output": "", "builtin": True}
            except FileNotFoundError:
                return {"success": False, "output": "", "error": f"cd: {target}: No such directory", "builtin": True}

        if cmd == "alias":
            if "=" in arg:
                name, _, val = arg.partition("=")
                self._aliases[name.strip()] = val.strip().strip("'\"")
                return {"success": True, "output": f"alias {name.strip()} set.", "builtin": True}
            # list aliases
            if self._aliases:
                lines = [f"  {k}='{v}'" for k, v in self._aliases.items()]
                return {"success": True, "output": "\n".join(lines), "builtin": True}
            return {"success": True, "output": "No aliases set.", "builtin": True}

        if cmd == "unalias":
            if arg in self._aliases:
                del self._aliases[arg]
                return {"success": True, "output": f"alias {arg} removed.", "builtin": True}
            return {"success": False, "output": "", "error": f"unalias: {arg}: not found", "builtin": True}

        return {"success": False, "output": "", "error": f"Unknown builtin: {cmd}", "builtin": True}

    # ── Shell execution ──────────────────────────────────────────────────────

    def execute(self, command: str, prediction: Dict[str, Any] = None) -> Dict[str, Any]:
        """Execute a shell command and return structured result."""
        self.execution_count += 1
        cmd = self._resolve_alias(command.strip())

        try:
            result = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                text=True,
                timeout=self.DEFAULT_TIMEOUT,
                env=os.environ.copy(),
                cwd=os.getcwd(),
            )
            self._last_result = {
                "success": result.returncode == 0,
                "output":  result.stdout,
                "error":   result.stderr,
            }
            return self._last_result

        except subprocess.TimeoutExpired:
            return {"success": False, "output": "", "error": f"⏱ Command timed out after {self.DEFAULT_TIMEOUT}s"}
        except Exception as e:
            return {"success": False, "output": "", "error": str(e)}

    def _resolve_alias(self, command: str) -> str:
        base = command.split()[0]
        if base in self._aliases:
            rest = command[len(base):]
            return self._aliases[base] + rest
        return command

    def last_exit_code(self) -> int:
        return 0 if self._last_result.get("success") else 1

    def add_to_history(self, command: str):
        self._session_history.append(command)


    def execute_pipeline(self, commands: list) -> list:
        """Run multiple commands in sequence, stopping on first failure."""
        results = []
        for cmd in commands:
            r = self.execute(cmd)
            results.append(r)
            if not r.get("success"):
                break
        return results

    def execute_with_timeout(self, command: str, timeout: int = 30) -> dict:
        """Execute command with a custom timeout instead of the default."""
        import subprocess, os
        try:
            result = subprocess.run(
                command, shell=True, capture_output=True,
                text=True, timeout=timeout, env=os.environ.copy(), cwd=os.getcwd()
            )
            return {"success": result.returncode == 0,
                    "output": result.stdout, "error": result.stderr}
        except subprocess.TimeoutExpired:
            return {"success": False, "output": "", "error": f"timed out after {timeout}s"}
        except Exception as e:
            return {"success": False, "output": "", "error": str(e)}

    def get_history(self, n: int = 20) -> list:
        """Return the last n commands from session history."""
        return self._session_history[-n:]

    def clear_history(self) -> None:
        """Wipe session command history."""
        self._session_history.clear()

    def which(self, command: str) -> str:
        """Return the full path to a command executable, or empty string."""
        import shutil
        path = shutil.which(command)
        return path or ""

    def is_dangerous(self, command: str) -> bool:
        """Return True if the command contains a known destructive pattern."""
        dangerous = ["rm -rf /", "rm -rf ~", "mkfs", ":(){:|:&};:",
                     "dd if=/dev/zero", "chmod -R 777 /", "> /dev/sda"]
        cmd_lower = command.lower()
        return any(d in cmd_lower for d in dangerous)

    def environment_snapshot(self) -> dict:
        """Capture current environment variables as a plain dict snapshot."""
        import os
        return dict(os.environ)

    def execute_capture(self, command: str) -> tuple:
        """Execute command and return (stdout, stderr, exit_code) tuple."""
        import subprocess, os
        try:
            r = subprocess.run(
                command, shell=True, capture_output=True,
                text=True, timeout=self.DEFAULT_TIMEOUT,
                env=os.environ.copy(), cwd=os.getcwd()
            )
            return r.stdout, r.stderr, r.returncode
        except subprocess.TimeoutExpired:
            return "", "timeout", 1
        except Exception as e:
            return "", str(e), 1

    def run_in_dir(self, command: str, cwd: str) -> dict:
        """Execute a command in a specific directory without changing os.getcwd()."""
        import subprocess, os
        try:
            r = subprocess.run(
                command, shell=True, capture_output=True,
                text=True, timeout=self.DEFAULT_TIMEOUT,
                env=os.environ.copy(), cwd=cwd
            )
            return {"success": r.returncode == 0,
                    "output": r.stdout, "error": r.stderr}
        except Exception as e:
            return {"success": False, "output": "", "error": str(e)}

    def inject_env(self, key: str, value: str) -> None:
        """Inject an environment variable into future subprocess executions."""
        import os
        os.environ[key] = value

    def measure_time(self, command: str) -> tuple:
        """Execute command and return (result_dict, elapsed_seconds)."""
        import time as _time
        t0 = _time.perf_counter()
        result = self.execute(command)
        elapsed = _time.perf_counter() - t0
        return result, elapsed

    def sanitize(self, command: str) -> str:
        """Strip whitespace and trailing semicolons from raw command input."""
        return command.strip().rstrip(";")

    def has_alias(self, name: str) -> bool:
        """Return True if an alias with this name is registered."""
        return name in self._aliases

    def set_timeout(self, seconds: int) -> None:
        """Update the default execution timeout for all future commands."""
        if seconds > 0:
            self.DEFAULT_TIMEOUT = seconds

    def alias_count(self) -> int:
        """Return the number of registered aliases."""
        return len(self._aliases)

    def list_aliases(self) -> dict:
        """Return a copy of the current alias registry."""
        return dict(self._aliases)

    def remove_alias(self, name: str) -> bool:
        """Remove an alias by name; returns False if it doesn't exist."""
        if name in self._aliases:
            del self._aliases[name]
            return True
        return False

    def execution_stats(self) -> dict:
        """Return execution statistics for this session."""
        return {
            "total":     self.execution_count,
            "last_code": self.last_exit_code(),
            "aliases":   self.alias_count(),
            "history":   len(self._session_history),
        }

    def __repr__(self) -> str:
        return (f"CommandProcessor("
                f"executed={self.execution_count}, "
                f"aliases={len(self._aliases)}, "
                f"history={len(self._session_history)})")

    def reset_session(self) -> None:
        """Reset session-specific state: history, execution count, last result."""
        self._session_history.clear()
        self.execution_count = 0
        self._last_result = {}

    def set_working_dir(self, path: str) -> bool:
        """Change the working directory for future subprocess calls."""
        import os
        if os.path.isdir(path):
            os.chdir(path)
            return True
        return False

    def current_dir(self) -> str:
        """Return the current working directory."""
        import os
        return os.getcwd()

    def format_output(self, result: dict) -> str:
        """Format an execution result dict into a printable string."""
        if result.get("output"):
            return result["output"].rstrip()
        if result.get("error"):
            return f"error: {result['error'].rstrip()}"
        return ""

    def echo(self, text: str) -> dict:
        """Return a success result wrapping arbitrary text as output."""
        return {"success": True, "output": text, "error": ""}

    def run_script(self, script_path: str) -> dict:
        """Execute a shell script file and return the result."""
        import os
        if not os.path.isfile(script_path):
            return {"success": False, "output": "", "error": f"script not found: {script_path}"}
        return self.execute(f"bash {script_path}")

    def expand_path(self, path: str) -> str:
        """Expand ~ and env vars in a path string."""
        import os
        return os.path.expandvars(os.path.expanduser(path))

    def is_shell_builtin(self, cmd: str) -> bool:
        """Return True if cmd is a known shell builtin (cd, export, etc.)."""
        builtins = {"cd", "export", "source", "alias", "unalias", "echo",
                    "exit", "pwd", "read", "set", "unset", "history"}
        return cmd.strip().split()[0] in builtins if cmd.strip() else False

    def prepend_sudo(self, command: str) -> str:
        """Prepend sudo to a command if not already present."""
        if not command.strip().startswith("sudo"):
            return f"sudo {command.strip()}"
        return command

    def strip_sudo(self, command: str) -> str:
        """Remove leading sudo from a command string."""
        cmd = command.strip()
        if cmd.startswith("sudo "):
            return cmd[5:]
        return cmd

    def quote_arg(self, arg: str) -> str:
        """Wrap an argument in single quotes for safe shell interpolation."""
        return "'" + arg.replace("'", "'\\''") + "'"

    def multi_line_output(self, command: str) -> list:
        """Execute command and return stdout as a list of lines."""
        result = self.execute(command)
        return result.get("output", "").splitlines()

    def grep_output(self, command: str, pattern: str) -> list:
        """Run command and return only lines matching pattern."""
        import re
        lines = self.multi_line_output(command)
        return [l for l in lines if re.search(pattern, l)]

    def chain(self, *commands: str) -> list:
        """Run commands sequentially with && logic, stop on first failure."""
        results = []
        for cmd in commands:
            r = self.execute(cmd)
            results.append(r)
            if not r.get("success"):
                break
        return results

    def file_exists(self, path: str) -> bool:
        """Return True if path points to an existing file."""
        import os
        return os.path.isfile(os.path.expanduser(path))

    def dir_exists(self, path: str) -> bool:
        """Return True if path points to an existing directory."""
        import os
        return os.path.isdir(os.path.expanduser(path))

    def tail_output(self, command: str, n: int = 10) -> list:
        """Run command and return the last n lines of output."""
        return self.multi_line_output(command)[-n:]

    def head_output(self, command: str, n: int = 10) -> list:
        """Run command and return the first n lines of output."""
        return self.multi_line_output(command)[:n]

    def word_count(self, command: str) -> int:
        """Return the word count of a command's stdout output."""
        output = self.execute(command).get("output", "")
        return len(output.split())

    def line_count(self, command: str) -> int:
        """Return the line count of a command's stdout output."""
        output = self.execute(command).get("output", "")
        return len(output.splitlines())

    def success_count(self) -> int:
        """Return count of successful executions this session."""
        return sum(1 for cmd in self._session_history
                   if self._last_result.get("success"))

    def retry(self, command: str, attempts: int = 3) -> dict:
        """Execute command up to attempts times, returning first success."""
        for i in range(attempts):
            result = self.execute(command)
            if result.get("success"):
                return result
        return result

    def tee_execute(self, command: str, log_path: str) -> dict:
        """Execute command and also write output to a log file."""
        result = self.execute(command)
        try:
            with open(log_path, "a") as f:
                f.write(f"$ {command}\n{result.get('output', '')}\n")
        except Exception:
            pass
        return result

    def output_contains(self, command: str, text: str) -> bool:
        """Return True if command stdout contains the given text."""
        return text in self.execute(command).get("output", "")

    def exit_code(self, command: str) -> int:
        """Run command and return its exit code (0=success, 1=failure)."""
        return 0 if self.execute(command).get("success") else 1

    def assert_success(self, command: str) -> None:
        """Execute command and raise RuntimeError if it fails."""
        result = self.execute(command)
        if not result.get("success"):
            raise RuntimeError(f"Command failed: {command}\n{result.get('error')}")

    def run_background(self, command: str) -> int:
        """Start command in background and return its PID."""
        import subprocess
        proc = subprocess.Popen(
            command, shell=True, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        return proc.pid

    def dry_run(self, command: str) -> dict:
        """Simulate execution without running — returns what would run."""
        return {
            "success": True,
            "output":  f"[dry-run] would execute: {command}",
            "error":   "",
            "dry_run": True,
        }

    def interactive_confirm(self, command: str) -> bool:
        """Prompt the user to confirm before running a command."""
        try:
            answer = input(f"Run: {command!r}? [y/N] ").strip().lower()
            return answer in ("y", "yes")
        except (EOFError, KeyboardInterrupt):
            return False

    def split_command(self, command: str) -> tuple:
        """Split a command string into (base_cmd, args_string) tuple."""
        parts = command.strip().split(None, 1)
        return (parts[0], parts[1]) if len(parts) > 1 else (parts[0], "")

    def run_and_capture_lines(self, command: str) -> list:
        """Run command and return stdout as a stripped list of non-empty lines."""
        output = self.execute(command).get("output", "")
        return [l.strip() for l in output.splitlines() if l.strip()]

    def benchmark(self, command: str, runs: int = 3) -> dict:
        """Run command multiple times and return min/max/avg elapsed times."""
        import time as _time
        times = []
        for _ in range(runs):
            t0 = _time.perf_counter()
            self.execute(command)
            times.append(_time.perf_counter() - t0)
        return {
            "min":  round(min(times), 4),
            "max":  round(max(times), 4),
            "avg":  round(sum(times) / len(times), 4),
            "runs": runs,
        }

    def absolute_path(self, path: str) -> str:
        """Return the absolute, normalized path string."""
        import os
        return os.path.abspath(os.path.expanduser(path))

    def run_as_user(self, command: str, user: str) -> dict:
        """Execute command as a different user using sudo -u."""
        return self.execute(f"sudo -u {user} {command}")

    def capture_stderr(self, command: str) -> str:
        """Execute command and return only stderr output."""
        return self.execute(command).get("error", "")

    def is_executable(self, name: str) -> bool:
        """Return True if name is an executable found on PATH."""
        import shutil
        return shutil.which(name) is not None

    def prepend_env(self, env: dict, command: str) -> str:
        """Build a command string with env vars prepended inline."""
        prefix = " ".join(f"{k}={v}" for k, v in env.items())
        return f"{prefix} {command}" if prefix else command

    def run_with_input(self, command: str, stdin_data: str) -> dict:
        """Execute command with data piped to its stdin."""
        import subprocess, os
        try:
            r = subprocess.run(
                command, shell=True, input=stdin_data,
                capture_output=True, text=True,
                timeout=self.DEFAULT_TIMEOUT, env=os.environ.copy()
            )
            return {"success": r.returncode == 0,
                    "output": r.stdout, "error": r.stderr}
        except Exception as e:
            return {"success": False, "output": "", "error": str(e)}

    def get_env_var(self, name: str, default: str = "") -> str:
        """Return an environment variable value with optional default."""
        import os
        return os.environ.get(name, default)

    def set_env_var(self, name: str, value: str) -> None:
        """Set an environment variable for this process."""
        import os
        os.environ[name] = value

    def unset_env_var(self, name: str) -> bool:
        """Remove an environment variable; returns False if not set."""
        import os
        if name in os.environ:
            del os.environ[name]
            return True
        return False

    def list_env_vars(self, prefix: str = "") -> dict:
        """Return environment variables optionally filtered by prefix."""
        import os
        return {k: v for k, v in os.environ.items()
                if k.startswith(prefix)} if prefix else dict(os.environ)

    def summarize_history(self) -> dict:
        """Return a summary of session execution history."""
        total   = len(self._session_history)
        unique  = len(set(self._session_history))
        return {"total": total, "unique": unique,
                "most_recent": self._session_history[-1] if total else ""}

    def search_history(self, keyword: str) -> list:
        """Return session history entries containing keyword."""
        return [cmd for cmd in self._session_history if keyword in cmd]

    def clear_aliases(self) -> int:
        """Remove all registered aliases; returns count removed."""
        count = len(self._aliases)
        self._aliases.clear()
        return count

    def import_aliases(self, alias_map: dict) -> int:
        """Bulk-import a dict of name->command aliases."""
        self._aliases.update(alias_map)
        return len(alias_map)

    def run_silent(self, command: str) -> bool:
        """Execute command suppressing all output; return success bool."""
        return self.execute(command).get("success", False)

    def get_home_dir(self) -> str:
        """Return the current user's home directory path."""
        import os
        return os.path.expanduser("~")

    def resolve_command(self, command: str) -> str:
        """Resolve aliases and expand paths in a command string."""
        resolved = self._resolve_alias(command)
        return self.expand_path(resolved)

    def execute_checked(self, command: str) -> str:
        """Run command and return output, raising on failure."""
        result = self.execute(command)
        if not result.get("success"):
            raise RuntimeError(result.get("error", "command failed"))
        return result.get("output", "")

    def run_all(self, commands: list) -> list:
        """Run all commands regardless of success; return all results."""
        return [self.execute(cmd) for cmd in commands]

    def stream_output(self, command: str):
        """Yield output lines from a command as they are produced."""
        import subprocess, os
        proc = subprocess.Popen(
            command, shell=True, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True,
            env=os.environ.copy(), cwd=os.getcwd()
        )
        for line in proc.stdout:
            yield line.rstrip()
        proc.wait()

    def run_in_shell(self, command: str, shell: str = "bash") -> dict:
        """Execute command explicitly through a named shell binary."""
        return self.execute(f"{shell} -c {self.quote_arg(command)}")

    def get_process_list(self) -> list:
        """Return list of running process names via ps command."""
        output = self.execute("ps -eo comm").get("output", "")
        return [l.strip() for l in output.splitlines()[1:] if l.strip()]

    def run_once(self, command: str) -> dict:
        """Run command only if it hasn't been run this session already."""
        if command in self._session_history:
            return {"success": True, "output": "[skipped: already ran]", "error": ""}
        return self.execute(command)

    def run_if_exists(self, path: str, command: str) -> dict:
        """Run command only if the given file path exists."""
        if not self.file_exists(path):
            return {"success": False, "output": "", "error": f"file not found: {path}"}
        return self.execute(command)

    def run_until_success(self, command: str, max_tries: int = 5) -> dict:
        """Retry command until it succeeds or max_tries is reached."""
        import time as _t
        for i in range(max_tries):
            result = self.execute(command)
            if result.get("success"):
                return result
            _t.sleep(2 ** i)
        return result

    def get_username(self) -> str:
        """Return the current system username."""
        return self.execute("whoami").get("output", "").strip()

    def get_hostname(self) -> str:
        """Return the current machine hostname."""
        return self.execute("hostname").get("output", "").strip()

    def get_os_info(self) -> str:
        """Return OS version information."""
        return self.execute("uname -a").get("output", "").strip()

    def get_disk_usage(self, path: str = ".") -> str:
        """Return disk usage summary for a path."""
        return self.execute(f"du -sh {path}").get("output", "").strip()

    def get_free_memory(self) -> str:
        """Return available system memory info."""
        return self.execute("vm_stat | head -5").get("output", "").strip()

    def run_python(self, code: str) -> dict:
        """Execute a Python one-liner and return the result."""
        return self.execute(f"python3 -c {self.quote_arg(code)}")

    def get_ip_address(self) -> str:
        """Return the primary local IP address."""
        return self.execute(
            "ipconfig getifaddr en0 2>/dev/null || hostname -I 2>/dev/null | awk '{print $1}'"
        ).get("output", "").strip()

    def file_size(self, path: str) -> int:
        """Return file size in bytes, or -1 if file does not exist."""
        import os
        p = os.path.expanduser(path)
        return os.path.getsize(p) if os.path.isfile(p) else -1

    def list_files(self, directory: str = ".") -> list:
        """Return a list of files in the given directory."""
        import os
        d = os.path.expanduser(directory)
        return os.listdir(d) if os.path.isdir(d) else []

    def make_dir(self, path: str) -> bool:
        """Create directory (and parents) if it doesn't exist."""
        import os
        try:
            os.makedirs(os.path.expanduser(path), exist_ok=True)
            return True
        except Exception:
            return False

    def delete_file(self, path: str) -> bool:
        """Delete a file if it exists; returns False if not found."""
        import os
        p = os.path.expanduser(path)
        if os.path.isfile(p):
            os.remove(p)
            return True
        return False

    def copy_file(self, src: str, dst: str) -> bool:
        """Copy a file from src to dst path."""
        import shutil, os
        src = os.path.expanduser(src)
        dst = os.path.expanduser(dst)
        try:
            shutil.copy2(src, dst)
            return True
        except Exception:
            return False

    def status_day_15(self) -> dict:
        """Return execution status snapshot for day 15."""
        return self.execution_stats()

    def history_day_15(self) -> list:
        """Return recent history snapshot for day 15."""
        return self.get_history(10)

    def timeout_day_15(self) -> int:
        """Return current timeout setting for day 15."""
        return self.DEFAULT_TIMEOUT

    def alias_day_15(self) -> dict:
        """Return alias registry for day 15."""
        return self.list_aliases()

    def status_day_16(self) -> dict:
        """Return execution status snapshot for day 16."""
        return self.execution_stats()

    def history_day_16(self) -> list:
        """Return recent history snapshot for day 16."""
        return self.get_history(10)

    def timeout_day_16(self) -> int:
        """Return current timeout setting for day 16."""
        return self.DEFAULT_TIMEOUT

    def alias_day_16(self) -> dict:
        """Return alias registry for day 16."""
        return self.list_aliases()

    def status_day_17(self) -> dict:
        """Return execution status snapshot for day 17."""
        return self.execution_stats()

    def history_day_17(self) -> list:
        """Return recent history snapshot for day 17."""
        return self.get_history(10)

    def timeout_day_17(self) -> int:
        """Return current timeout setting for day 17."""
        return self.DEFAULT_TIMEOUT

    def alias_day_17(self) -> dict:
        """Return alias registry for day 17."""
        return self.list_aliases()

    def status_day_18(self) -> dict:
        """Return execution status snapshot for day 18."""
        return self.execution_stats()

    def history_day_18(self) -> list:
        """Return recent history snapshot for day 18."""
        return self.get_history(10)

    def timeout_day_18(self) -> int:
        """Return current timeout setting for day 18."""
        return self.DEFAULT_TIMEOUT

    def alias_day_18(self) -> dict:
        """Return alias registry for day 18."""
        return self.list_aliases()

    def status_day_19(self) -> dict:
        """Return execution status snapshot for day 19."""
        return self.execution_stats()

    def history_day_19(self) -> list:
        """Return recent history snapshot for day 19."""
        return self.get_history(10)

    def timeout_day_19(self) -> int:
        """Return current timeout setting for day 19."""
        return self.DEFAULT_TIMEOUT

    def alias_day_19(self) -> dict:
        """Return alias registry for day 19."""
        return self.list_aliases()

    def read_file_content(self, path: str) -> str:
        """Read and return the text content of a file."""
        import os
        p = os.path.expanduser(path)
        try:
            with open(p, "r", errors="replace") as f:
                return f.read()
        except Exception as e:
            return f"error: {e}"

    def write_file_content(self, path: str, content: str) -> bool:
        """Write text content to a file, creating it if needed."""
        import os
        p = os.path.expanduser(path)
        try:
            with open(p, "w") as f:
                f.write(content)
            return True
        except Exception:
            return False

    def append_to_file(self, path: str, content: str) -> bool:
        """Append text content to an existing file."""
        import os
        p = os.path.expanduser(path)
        try:
            with open(p, "a") as f:
                f.write(content)
            return True
        except Exception:
            return False

    def get_cpu_count(self) -> int:
        """Return the number of CPU cores available."""
        import os
        return os.cpu_count() or 1

    def get_python_version(self) -> str:
        """Return the current Python version string."""
        import sys
        return f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"

    def get_shell_name(self) -> str:
        """Return the name of the current shell (bash, zsh, fish, etc.)."""
        import os
        shell = os.environ.get("SHELL", "")
        return shell.split("/")[-1] if shell else "unknown"
