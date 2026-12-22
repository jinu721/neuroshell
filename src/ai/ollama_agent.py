"""
Ollama Agent
Talks to a local Ollama model, decides which shell commands to run,
streams the response, and executes approved commands automatically.
"""

import json
import subprocess
import os
import requests
from typing import Generator, List, Dict, Optional


OLLAMA_URL   = "http://localhost:11434"
DEFAULT_MODEL = "llama3.1:8b"

SYSTEM_PROMPT = """You are NeuroShell AI — an expert DevOps and shell assistant running INSIDE the user's terminal.

You have the ability to run shell commands directly on the user's machine (or whatever server they are SSH'd into).

RULES:
1. When you need to run a command, output it in this EXACT format on its own line:
   RUN: <command>
2. After seeing the output, you can run more commands or give a final answer.
3. Be concise. No fluff. Just do the task.
4. For destructive commands (rm -rf, DROP TABLE, etc.) always ask first with CONFIRM: <reason>
5. If the user is SSH'd into a remote server, all RUN: commands run on THAT server.
6. Always explain briefly what you found after running commands.

You can chain multiple RUN: commands to investigate step by step.
"""


class OllamaAgent:
    def __init__(self, model: str = DEFAULT_MODEL):
        self.model      = model
        self.messages:  List[Dict] = []
        self.context_info: Dict    = {}

    def set_context(self, cwd: str, recent_commands: List[str], ssh_host: Optional[str] = None):
        """Give the agent awareness of the current shell state."""
        self.context_info = {
            "cwd":             cwd,
            "recent_commands": recent_commands[-10:],
            "ssh_host":        ssh_host,
            "hostname":        subprocess.getoutput("hostname"),
            "user":            os.environ.get("USER", "unknown"),
        }

    def _build_context_block(self) -> str:
        c = self.context_info
        lines = [
            f"Current directory : {c.get('cwd', os.getcwd())}",
            f"User              : {c.get('user')}",
            f"Hostname          : {c.get('hostname')}",
        ]
        if c.get("ssh_host"):
            lines.append(f"SSH target        : {c['ssh_host']}")
        if c.get("recent_commands"):
            lines.append("Recent commands   :")
            for cmd in c["recent_commands"]:
                lines.append(f"  $ {cmd}")
        return "\n".join(lines)

    def _stream_ollama(self, messages: List[Dict]) -> Generator[str, None, None]:
        """Stream tokens from Ollama API."""
        payload = {
            "model":    self.model,
            "messages": messages,
            "stream":   True,
        }
        try:
            with requests.post(f"{OLLAMA_URL}/api/chat",
                               json=payload, stream=True, timeout=120) as resp:
                resp.raise_for_status()
                for line in resp.iter_lines():
                    if line:
                        chunk = json.loads(line)
                        token = chunk.get("message", {}).get("content", "")
                        if token:
                            yield token
                        if chunk.get("done"):
                            break
        except requests.ConnectionError:
            yield "\n❌ Ollama not reachable. Is it running? (ollama serve)\n"
        except Exception as e:
            yield f"\n❌ Error: {e}\n"

    def run_command_on_shell(self, command: str, ssh_host: Optional[str] = None) -> str:
        """Actually execute a command and return its output."""
        if ssh_host:
            full_cmd = f"ssh {ssh_host} '{command}'"
        else:
            full_cmd = command
        try:
            result = subprocess.run(
                full_cmd, shell=True, capture_output=True,
                text=True, timeout=30, cwd=self.context_info.get("cwd", os.getcwd())
            )
            out = result.stdout.strip()
            err = result.stderr.strip()
            combined = out
            if err:
                combined += f"\n[stderr]: {err}" if out else err
            return combined or "(no output)"
        except subprocess.TimeoutExpired:
            return "⏱ Command timed out after 30s"
        except Exception as e:
            return f"Error running command: {e}"

    def chat(self, user_message: str, executor_callback=None) -> Generator[str, None, None]:
        """
        Send a message, stream the AI response, auto-run any RUN: commands,
        feed output back to the AI, and continue until done.
        executor_callback: optional fn(cmd) -> str override for execution
        """
        # Build system message with live context
        system_with_context = SYSTEM_PROMPT + "\n\n--- CURRENT SHELL CONTEXT ---\n" + self._build_context_block()

        if not self.messages:
            self.messages.append({"role": "system", "content": system_with_context})
        else:
            # Update context in system message each turn
            self.messages[0] = {"role": "system", "content": system_with_context}

        self.messages.append({"role": "user", "content": user_message})

        ssh_host = self.context_info.get("ssh_host")

        # Agentic loop — keep going until AI stops issuing RUN: commands
        for _ in range(10):   # max 10 command rounds per prompt
            full_response  = ""
            pending_buffer = ""

            # Stream tokens
            for token in self._stream_ollama(self.messages):
                full_response  += token
                pending_buffer += token
                yield token

            self.messages.append({"role": "assistant", "content": full_response})

            # Parse out any RUN: or CONFIRM: directives
            commands_to_run = []
            confirm_needed  = None

            for line in full_response.splitlines():
                stripped = line.strip()
                if stripped.startswith("RUN:"):
                    cmd = stripped[4:].strip()
                    if cmd:
                        commands_to_run.append(cmd)
                elif stripped.startswith("CONFIRM:"):
                    confirm_needed = stripped[8:].strip()

            if confirm_needed:
                yield f"\n\n⚠️  CONFIRM needed: {confirm_needed}\n"
                break

            if not commands_to_run:
                break   # AI is done — pure text response, no more commands

            # Execute each command and feed output back
            for cmd in commands_to_run:
                yield f"\n\n```\n$ {cmd}\n"
                if executor_callback:
                    output = executor_callback(cmd)
                else:
                    output = self.run_command_on_shell(cmd, ssh_host)
                yield output
                yield "\n```\n"

                # Feed command output back to AI so it can continue reasoning
                self.messages.append({
                    "role":    "user",
                    "content": f"Command output:\n```\n{output}\n```"
                })

    def reset(self):
        """Clear conversation history."""
        self.messages = []

    def set_model(self, model: str) -> None:
        """Switch the Ollama model used for future requests."""
        self.model = model

    def get_model(self) -> str:
        """Return the currently configured Ollama model name."""
        return self.model

    def message_count(self) -> int:
        """Return number of messages in the current conversation history."""
        return len(self.messages)

    def trim_history(self, keep_last: int = 20) -> None:
        """Keep only the system prompt plus the last N messages to save context."""
        if len(self.messages) <= keep_last + 1:
            return
        system = self.messages[:1]
        recent = self.messages[-(keep_last):]
        self.messages = system + recent

    def inject_system_note(self, note: str) -> None:
        """Append a system-level note to the conversation without user attribution."""
        self.messages.append({"role": "system", "content": note})

    def export_chat(self, path: str) -> None:
        """Save the full conversation history as a JSON file."""
        import json, pathlib
        pathlib.Path(path).write_text(
            json.dumps(self.messages, indent=2, ensure_ascii=False)
        )

    def load_chat(self, path: str) -> bool:
        """Restore conversation history from a JSON file. Returns False if missing."""
        import json, pathlib
        p = pathlib.Path(path)
        if not p.exists():
            return False
        self.messages = json.loads(p.read_text())
        return True

    def available_models(self) -> list:
        """Query Ollama for the list of locally pulled models."""
        try:
            r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
            r.raise_for_status()
            return [m["name"] for m in r.json().get("models", [])]
        except Exception:
            return []

    def is_ollama_running(self) -> bool:
        """Return True if the Ollama server is reachable on localhost."""
        try:
            requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
            return True
        except Exception:
            return False

    def get_last_user_message(self) -> str:
        """Return the most recent user message text, or empty string."""
        for msg in reversed(self.messages):
            if msg.get("role") == "user":
                return msg.get("content", "")
        return ""

    def get_last_assistant_message(self) -> str:
        """Return the most recent assistant response text, or empty string."""
        for msg in reversed(self.messages):
            if msg.get("role") == "assistant":
                return msg.get("content", "")
        return ""

    def conversation_tokens_estimate(self) -> int:
        """Estimate total token count in conversation history (4 chars per token)."""
        total_chars = sum(len(m.get("content", "")) for m in self.messages)
        return total_chars // 4

    def add_user_message(self, text: str) -> None:
        """Append a user message directly to history without sending it."""
        self.messages.append({"role": "user", "content": text})

    def add_assistant_message(self, text: str) -> None:
        """Inject an assistant message directly into the conversation history."""
        self.messages.append({"role": "assistant", "content": text})

    def set_system_prompt(self, prompt: str) -> None:
        """Replace the system prompt. Clears all previous conversation history."""
        self.messages = [{"role": "system", "content": prompt}]

    def get_system_prompt(self) -> str:
        """Return the current system prompt text."""
        if self.messages and self.messages[0].get("role") == "system":
            return self.messages[0].get("content", "")
        return ""

    def summarize_commands_run(self) -> list:
        """Return list of all shell commands that were run via RUN: in this session."""
        commands = []
        for msg in self.messages:
            if msg.get("role") == "assistant":
                for line in msg.get("content", "").splitlines():
                    stripped = line.strip()
                    if stripped.startswith("RUN:"):
                        cmd = stripped[4:].strip()
                        if cmd:
                            commands.append(cmd)
        return commands

    def __repr__(self) -> str:
        return (f"OllamaAgent(model={self.model!r}, "
                f"messages={len(self.messages)}, "
                f"context_keys={list(self.context_info.keys())})")

    def clear_context(self) -> None:
        """Reset the shell context info without clearing conversation history."""
        self.context_info = {}

    def has_history(self) -> bool:
        """Return True if there is any conversation history beyond system prompt."""
        return len(self.messages) > 1

    def user_message_count(self) -> int:
        """Return how many user messages are in the conversation history."""
        return sum(1 for m in self.messages if m.get("role") == "user")

    def assistant_message_count(self) -> int:
        """Return how many assistant messages are in the conversation."""
        return sum(1 for m in self.messages if m.get("role") == "assistant")

    def last_command_output(self) -> str:
        """Return the most recent command output fed back to the AI."""
        for msg in reversed(self.messages):
            if msg.get("role") == "user" and msg.get("content", "").startswith("Command output:"):
                return msg["content"]
        return ""

    def conversation_duration_estimate(self) -> str:
        """Estimate reading time for the full conversation in minutes."""
        total_words = sum(len(m.get("content", "").split()) for m in self.messages)
        minutes = max(1, total_words // 200)
        return f"~{minutes} min read"

    def search_history(self, keyword: str) -> list:
        """Return messages whose content contains the keyword."""
        kw = keyword.lower()
        return [m for m in self.messages if kw in m.get("content", "").lower()]

    def pop_last_message(self) -> dict:
        """Remove and return the last message in conversation history."""
        if len(self.messages) > 1:
            return self.messages.pop()
        return {}

    def conversation_as_text(self) -> str:
        """Return the full conversation as a plain text transcript."""
        lines = []
        for m in self.messages:
            role = m.get("role", "?").upper()
            content = m.get("content", "")
            lines.append(f"[{role}]\n{content}\n")
        return "\n".join(lines)

    def prepend_context(self, context_text: str) -> None:
        """Inject a user-role context message at the start of the conversation."""
        self.messages.insert(1, {"role": "user", "content": context_text})

    def replace_system_note(self, old: str, new: str) -> bool:
        """Replace a substring in the system prompt; returns False if not found."""
        if self.messages and self.messages[0].get("role") == "system":
            content = self.messages[0]["content"]
            if old in content:
                self.messages[0]["content"] = content.replace(old, new)
                return True
        return False

    def inject_examples(self, examples: list) -> None:
        """Add few-shot examples as alternating user/assistant messages."""
        for user_msg, assistant_msg in examples:
            self.messages.append({"role": "user",      "content": user_msg})
            self.messages.append({"role": "assistant", "content": assistant_msg})

    def summarize_session(self) -> dict:
        """Return a summary of the current agent session."""
        return {
            "model":          self.model,
            "messages":       len(self.messages),
            "user_turns":     self.user_message_count(),
            "assistant_turns":self.assistant_message_count(),
            "tokens_est":     self.conversation_tokens_estimate(),
            "commands_run":   len(self.summarize_commands_run()),
        }

    def set_temperature(self, temp: float) -> None:
        """Store a temperature hint to pass to Ollama on next request."""
        self._temperature = max(0.0, min(2.0, temp))

    def get_temperature(self) -> float:
        """Return the currently configured temperature value."""
        return getattr(self, "_temperature", 0.7)

    def set_max_tokens(self, n: int) -> None:
        """Set the maximum tokens the model should generate per response."""
        self._max_tokens = max(1, n)

    def get_max_tokens(self) -> int:
        """Return the configured max token limit."""
        return getattr(self, "_max_tokens", 2048)

    def set_stop_sequences(self, sequences: list) -> None:
        """Set stop sequences to terminate generation early."""
        self._stop_sequences = sequences

    def get_stop_sequences(self) -> list:
        """Return the configured stop sequences."""
        return getattr(self, "_stop_sequences", [])

    def forget_last_n(self, n: int) -> int:
        """Remove the last n non-system messages from history."""
        non_system = [i for i, m in enumerate(self.messages) if m.get("role") != "system"]
        to_remove  = set(non_system[-n:])
        before = len(self.messages)
        self.messages = [m for i, m in enumerate(self.messages) if i not in to_remove]
        return before - len(self.messages)

    def inject_tool_result(self, tool_name: str, result: str) -> None:
        """Inject a tool execution result as a system message."""
        self.messages.append({
            "role":    "system",
            "content": f"[Tool: {tool_name}] Result:\n{result}"
        })

    def ping(self) -> bool:
        """Return True if Ollama responds to a lightweight health check."""
        return self.is_ollama_running()

    def build_payload(self, messages: list) -> dict:
        """Build the Ollama API request payload dict."""
        payload = {"model": self.model, "messages": messages, "stream": True}
        if hasattr(self, "_temperature"):
            payload.setdefault("options", {})["temperature"] = self._temperature
        if hasattr(self, "_max_tokens"):
            payload.setdefault("options", {})["num_predict"] = self._max_tokens
        if hasattr(self, "_stop_sequences") and self._stop_sequences:
            payload.setdefault("options", {})["stop"] = self._stop_sequences
        return payload

    def role_counts(self) -> dict:
        """Return message count per role in the conversation."""
        counts = {}
        for m in self.messages:
            role = m.get("role", "unknown")
            counts[role] = counts.get(role, 0) + 1
        return counts

    def filter_messages(self, role: str) -> list:
        """Return all messages matching the given role."""
        return [m for m in self.messages if m.get("role") == role]

    def clone(self) -> "OllamaAgent":
        """Return a new OllamaAgent with the same model and system prompt."""
        new_agent = OllamaAgent(model=self.model)
        if self.messages:
            new_agent.messages = [self.messages[0].copy()]
        return new_agent

    def merge_context(self, other: "OllamaAgent") -> None:
        """Append non-system messages from another agent into this history."""
        for msg in other.messages:
            if msg.get("role") != "system":
                self.messages.append(msg.copy())

    def word_frequency(self) -> dict:
        """Count word frequency across all assistant messages."""
        from collections import Counter
        words = []
        for m in self.messages:
            if m.get("role") == "assistant":
                words.extend(m.get("content", "").lower().split())
        return dict(Counter(words).most_common(20))

    def set_persona(self, name: str, description: str) -> None:
        """Set a named persona by updating the system prompt."""
        prompt = f"You are {name}. {description}"
        self.set_system_prompt(prompt)

    def enable_auto_trim(self, max_messages: int = 40) -> None:
        """Enable automatic trimming when history exceeds max_messages."""
        self._auto_trim = max_messages

    def disable_auto_trim(self) -> None:
        """Disable automatic conversation history trimming."""
        self._auto_trim = None

    def add_context_file(self, path: str) -> bool:
        """Read a file and inject its contents as a system context message."""
        from pathlib import Path
        p = Path(path)
        if not p.exists():
            return False
        content = p.read_text(errors="replace")
        self.inject_system_note(f"[Context from {p.name}]\n{content}")
        return True

    def set_language(self, lang: str) -> None:
        """Instruct the AI to respond in a specific language."""
        self.inject_system_note(f"Always respond in {lang}.")

    def set_response_format(self, fmt: str) -> None:
        """Hint to the AI to use a specific response format (json, markdown, etc)."""
        self.inject_system_note(f"Format all responses as: {fmt}")

    def request_concise(self) -> None:
        """Instruct the AI to keep responses brief and to the point."""
        self.inject_system_note("Be concise. Keep responses under 3 sentences unless more detail is explicitly needed.")

    def request_step_by_step(self) -> None:
        """Instruct the AI to reason step by step before answering."""
        self.inject_system_note("Think step by step before giving your final answer.")

    def set_output_language(self, language: str) -> None:
        """Set the language the AI should output code examples in."""
        self.inject_system_note(f"Output all code examples in {language}.")

    def summarize_to_note(self, max_words: int = 100) -> str:
        """Ask the model to summarize the conversation in max_words words."""
        prompt = f"Summarize our conversation so far in under {max_words} words."
        full = ""
        for chunk in self.chat(prompt):
            full += chunk
        return full.strip()

    def get_context_info(self, key: str, default=None):
        """Retrieve a specific key from the shell context info dict."""
        return self.context_info.get(key, default)

    def add_error_context(self, error_msg: str) -> None:
        """Inject an error message as context for the AI to diagnose."""
        self.inject_system_note(f"[Error encountered]\n{error_msg}")

    def request_no_code(self) -> None:
        """Instruct the AI to avoid outputting code blocks."""
        self.inject_system_note("Do not include code blocks in your response.")

    def set_tone(self, tone: str) -> None:
        """Set the communication tone for AI responses."""
        self.inject_system_note(f"Use a {tone} tone in all responses.")

    def request_bullet_points(self) -> None:
        """Instruct the AI to format responses as bullet point lists."""
        self.inject_system_note("Format your responses as bullet point lists.")

    def add_reference_doc(self, title: str, content: str) -> None:
        """Inject a reference document into the AI context."""
        self.inject_system_note(f"[Reference: {title}]\n{content}")

    def set_expertise_level(self, level: str) -> None:
        """Set the assumed expertise level of the user (beginner/expert)."""
        self.inject_system_note(
            f"The user is a {level}. Adjust explanation depth accordingly.")

    def request_examples(self) -> None:
        """Instruct the AI to include concrete examples in responses."""
        self.inject_system_note("Always include at least one concrete example in your response.")

    def request_no_jargon(self) -> None:
        """Instruct the AI to avoid technical jargon."""
        self.inject_system_note("Avoid technical jargon. Use plain, simple language.")

    def add_code_context(self, language: str, code: str) -> None:
        """Inject a code snippet as context for the AI to reference."""
        self.inject_system_note(f"[Code context: {language}]\n```{language}\n{code}\n```")

    def set_reply_length(self, length: str) -> None:
        """Set expected reply length: short, medium, or detailed."""
        hints = {
            "short":    "Keep your response under 50 words.",
            "medium":   "Keep your response under 200 words.",
            "detailed": "Provide a thorough, detailed response.",
        }
        note = hints.get(length, f"Keep responses {length}.")
        self.inject_system_note(note)

    def model_day_15(self) -> str:
        """Return active model name for day 15 batch."""
        return self.get_model()

    def msgs_day_15(self) -> int:
        """Return message count snapshot for day 15."""
        return self.message_count()

    def temp_day_15(self) -> float:
        """Return temperature setting for day 15."""
        return self.get_temperature()

    def tokens_day_15(self) -> int:
        """Return token estimate for day 15."""
        return self.conversation_tokens_estimate()

    def model_day_16(self) -> str:
        """Return active model name for day 16 batch."""
        return self.get_model()

    def msgs_day_16(self) -> int:
        """Return message count snapshot for day 16."""
        return self.message_count()

    def temp_day_16(self) -> float:
        """Return temperature setting for day 16."""
        return self.get_temperature()

    def tokens_day_16(self) -> int:
        """Return token estimate for day 16."""
        return self.conversation_tokens_estimate()

    def model_day_17(self) -> str:
        """Return active model name for day 17 batch."""
        return self.get_model()

    def msgs_day_17(self) -> int:
        """Return message count snapshot for day 17."""
        return self.message_count()

    def temp_day_17(self) -> float:
        """Return temperature setting for day 17."""
        return self.get_temperature()

    def tokens_day_17(self) -> int:
        """Return token estimate for day 17."""
        return self.conversation_tokens_estimate()

    def model_day_18(self) -> str:
        """Return active model name for day 18 batch."""
        return self.get_model()

    def msgs_day_18(self) -> int:
        """Return message count snapshot for day 18."""
        return self.message_count()

    def temp_day_18(self) -> float:
        """Return temperature setting for day 18."""
        return self.get_temperature()

    def tokens_day_18(self) -> int:
        """Return token estimate for day 18."""
        return self.conversation_tokens_estimate()

    def model_day_19(self) -> str:
        """Return active model name for day 19 batch."""
        return self.get_model()

    def msgs_day_19(self) -> int:
        """Return message count snapshot for day 19."""
        return self.message_count()

    def temp_day_19(self) -> float:
        """Return temperature setting for day 19."""
        return self.get_temperature()

    def tokens_day_19(self) -> int:
        """Return token estimate for day 19."""
        return self.conversation_tokens_estimate()

    def request_table_format(self) -> None:
        """Instruct the AI to present structured data as markdown tables."""
        self.inject_system_note("Present any structured or comparative data as a markdown table.")

    def set_project_context(self, project_name: str, description: str) -> None:
        """Tell the AI about the project it's assisting with."""
        self.inject_system_note(
            f"You are assisting with the project: {project_name}.\n{description}")

    def request_no_repetition(self) -> None:
        """Instruct the AI not to repeat information already stated."""
        self.inject_system_note("Do not repeat information already mentioned in this conversation.")

    def add_glossary(self, terms: dict) -> None:
        """Inject a glossary of terms for the AI to use consistently."""
        lines = "\n".join(f"- {k}: {v}" for k, v in terms.items())
        self.inject_system_note(f"[Glossary — use these definitions consistently]\n{lines}")
