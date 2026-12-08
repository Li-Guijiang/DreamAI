"""DreamAIAgent: the core that ties provider, memory, conversation, and tools."""

from __future__ import annotations

from typing import Any

from ..autonomy import (
    AutonomyEngine,
    ConfirmationCallback,
    EventCallback,
    ExecutionResult,
    PlanStep,
)
from ..exceptions import ConfigurationError, ToolConfirmationRequired
from ..identity import (
    limit_emoji,
    mask_contacts,
    parse_owner_command,
    render_profile_block,
    strip_filler,
)
from ..insight import (
    classify_intent,
    detect_language,
    intent_prompt,
    is_repeat,
    language_prompt,
    trim_long_input,
)
from ..memory import InMemorySessionMemory, PreferenceMemory
from ..memory.base import Memory
from ..providers.base import LLMProvider
from ..quality import (
    classify_tier,
    close_fences,
    compress_history,
    dedupe_messages,
    dedupe_sentences,
    looks_empty,
    needs_context,
    reply_budget,
    tier_hint,
)
from ..tools import ToolCall, ToolRegistry, parse_tool_calls
from ..usage import SessionUsage
from .conversation import Conversation

#: Names bound by ``execute_tool`` itself; never forward them as tool arguments.
_RESERVED_TOOL_ARGUMENTS = frozenset({"name", "confirmed"})


class DreamAIAgent:
    """The assistant: a provider wrapped with session memory and a tool slot."""

    def __init__(
        self,
        provider: LLMProvider,
        system_prompt: str | None = None,
        tools: ToolRegistry | None = None,
        memory: Memory | None = None,
        preferences: PreferenceMemory | None = None,
        public_surface: bool = True,
        autonomy_enabled: bool = True,
        autonomy_max_steps: int = 10,
        autonomy_max_retries: int = 2,
        max_tokens: int = 4096,
        max_history_chars: int = 12000,
    ) -> None:
        self._provider = provider
        self._preferences = preferences or PreferenceMemory()
        # A public surface (the web service) cannot tell who is typing, so model
        # output is masked there. The CLI and the desktop shell are the owner's
        # own machine and pass False.
        self._public_surface = public_surface
        self._base_system_prompt = system_prompt or ""
        self._memory = memory or InMemorySessionMemory()
        # The effective prompt (base + remembered preferences) is pushed into the
        # memory backend, so it is the first message the provider receives no
        # matter which backend was injected.
        self._sync_system_prompt()
        self._conversation = Conversation(self._memory)
        self.tools = tools or ToolRegistry()
        self._autonomy_enabled = autonomy_enabled
        self._autonomy_max_steps = max(1, int(autonomy_max_steps))
        self._autonomy_max_retries = max(0, int(autonomy_max_retries))
        self._max_tokens = max(1, int(max_tokens))
        self._max_history_chars = max(200, int(max_history_chars))
        self._last_tier = ""
        # Every model call lands here: turns, tokens, and what could not be
        # measured. Owner commands and captured preferences never do.
        self._usage = SessionUsage()
        self._last_execution: ExecutionResult | None = None

    @property
    def provider_name(self) -> str:
        """Name of the active backend provider."""
        return self._provider.name

    @property
    def history(self) -> list[dict[str, str]]:
        """Current conversation history."""
        return self._conversation.history()

    @property
    def system_prompt(self) -> str:
        """Effective system prompt, including remembered preferences."""
        return self._compose_system_prompt(self._base_system_prompt)

    @property
    def preference_notes(self) -> list[str]:
        """Preferences remembered for later sessions."""
        return self._preferences.list()

    @property
    def tool_names(self) -> list[str]:
        """Names of the currently registered tools."""
        return self.tools.names()

    @property
    def turn_count(self) -> int:
        """How many model calls this session has made."""
        return self._usage.turns

    @property
    def session_usage(self) -> SessionUsage:
        """What this session has spent: turns, tokens, and cost where known."""
        return self._usage

    @property
    def last_tier(self) -> str:
        """How the most recent question was rated: light, standard or deep."""
        return self._last_tier

    @property
    def autonomy_enabled(self) -> bool:
        """Whether autonomous multi-step execution is enabled."""
        return self._autonomy_enabled

    @property
    def last_execution(self) -> ExecutionResult | None:
        """Result of the most recent autonomous task, if one ran."""
        return self._last_execution

    def remember(self, text: str) -> None:
        """Record a long-term preference and apply it to the live conversation."""
        self._preferences.remember(text)
        self._sync_system_prompt()

    def forget_preferences(self) -> None:
        """Clear all remembered preferences and restore the base prompt."""
        self._preferences.forget()
        self._sync_system_prompt()

    # --- Owner commands ----------------------------------------------------

    def handle_owner_command(self, user_text: str) -> str | None:
        """Answer 【查看我的全部档案】 / 【更新档案】… / 【清空档案】 locally.

        Returns ``None`` for anything else. These never reach the provider: a
        command that depends on a completion can be refused, paraphrased, or
        answered with the wrong dossier, and clearing memory must not.
        """
        command = parse_owner_command(user_text)
        if command is None:
            return None

        if command.kind == "show":
            notes = self._preferences.list()
            block = render_profile_block()
            if notes:
                appended = "\n".join(f"- {note}" for note in notes)
                block = f"{block}\n\n## 追加记忆（{len(notes)} 条）\n{appended}"
            return block

        if command.kind == "update":
            if not command.payload:
                return "用法：【更新档案】要记住的内容"
            self.remember(command.payload)
            return f"已追加：{command.payload}"

        self.forget_preferences()
        return "已清空追加记忆。内置身份记录不可通过对话删除。"

    #: Facts prefixed like this are captured without a command, so the owner can
    #: drop a preference mid-conversation the way they would in the web client.
    CAPTURE_PREFIXES = ("记住：", "记住:")

    def capture_preference(self, user_text: str) -> str | None:
        """Remember a '记住：…' message and confirm it, without a model call."""
        text = (user_text or "").strip()
        for prefix in self.CAPTURE_PREFIXES:
            if text.startswith(prefix):
                fact = text[len(prefix) :].strip()
                if not fact:
                    return "用法：记住：要记住的内容"
                self.remember(fact)
                return f"已记住：{fact}"
        return None

    def chat(self, user_text: str) -> str:
        """Send one user message and return the assistant's reply."""
        captured = self.capture_preference(user_text)
        if captured is not None:
            self._conversation.add_user(user_text)
            self._conversation.add_assistant(captured)
            return captured

        local = self.handle_owner_command(user_text)
        if local is not None:
            self._conversation.add_user(user_text)
            self._conversation.add_assistant(local)
            return local

        self._conversation.add_user(trim_long_input(user_text))
        # The same turn twice is one turn: pressing enter twice, or replaying a
        # shell history line, used to spend the budget on an identical question
        # and make the model answer it as if asked twice. The web already
        # deduped; the SDK did not.
        history, digest = compress_history(
            dedupe_messages(list(self._conversation.history())), self._max_history_chars
        )
        if digest:
            # The folded turns are gone from this request; without the note, a
            # follow-up loses its subject.
            note = {
                "role": "system",
                "content": "以下是本轮之前的对话摘要（更早的轮次已折叠）：\n" + digest,
            }
            if history and history[0].get("role") == "system":
                history.insert(1, note)
            else:
                history.insert(0, note)

        tier = classify_tier(user_text)
        self._last_tier = tier
        hints = [tier_hint(tier), intent_prompt(classify_intent(user_text))]
        if detect_language(user_text) == "en":
            hints.append(language_prompt("en"))
        user_turns = [m["content"] for m in history if m.get("role") == "user"]
        if len(user_turns) >= 2 and is_repeat(user_turns[-1], user_turns[-2]):
            hints.append(
                "用户重复问了同一件事：换一个角度或给出更具体的一步，不要原样复述上次的答案。"
            )
        if digest and needs_context(user_text):
            hints.append("这句话是追问，指代对象在上面的摘要里；先确认对象，再回答。")
        hints = [hint for hint in hints if hint]
        if hints and history and history[0].get("role") == "system":
            joined = "\n".join(hints)
            history[0] = {**history[0], "content": history[0]["content"] + "\n\n" + joined}

        budget = reply_budget(tier, self._max_tokens)
        reply = self._generate(history, budget)
        reply = strip_filler(reply)
        reply = dedupe_sentences(close_fences(limit_emoji(strip_filler(reply))))
        if looks_empty(reply):
            # One retry with an explicit nudge beats showing an empty bubble.
            nudge = [
                {"role": "system", "content": "上一次没有产出可用的回答，请直接回答用户的问题。"}
            ]
            reply = strip_filler(self._generate([*self._conversation.history(), *nudge], budget))
        if looks_empty(reply):
            reply = "这次没有生成有效内容，请重试或把问题说得更具体一些。"
        if self._public_surface:
            reply = mask_contacts(reply)
        self._conversation.add_assistant(reply)
        return reply

    def reset(self) -> None:
        """Clear the conversation, keeping the system prompt."""
        self._conversation.clear()

    # --- Tools -------------------------------------------------------------

    def list_tools(self) -> list[dict[str, Any]]:
        """Serializable metadata for every registered tool."""
        return self.tools.schemas()

    @staticmethod
    def safe_tool_arguments(arguments: dict[str, Any] | None) -> dict[str, Any]:
        """Drop every reserved name before expanding arguments with ``**``.

        ``confirmed`` and ``name`` are parameters of :meth:`execute_tool`. A
        model-generated argument dict containing either raises ``TypeError``
        at the call site, before the method body can normalise it, and an
        autonomous run would abort with an unhandled exception instead of a
        recorded step failure. Reserved names are removed rather than honoured:
        the caller owns both the tool selection and the confirmation decision.
        """
        if not arguments:
            return {}
        return {
            key: value for key, value in arguments.items() if key not in _RESERVED_TOOL_ARGUMENTS
        }

    def execute_tool(self, name: str, confirmed: bool = False, **kwargs: Any) -> str:
        """Run a registered tool, enforcing the confirmation gate for state changes.

        Callers must strip reserved names such as ``confirmed`` from the
        argument dictionary before expanding it with ``**``; Python binds
        keyword arguments before this function is entered, so a duplicate
        raises ``TypeError`` here and cannot be defended inside the body.
        Use :meth:`safe_tool_arguments` to prepare such dictionaries.
        """
        tool = self.tools.get(name)
        if tool.requires_confirmation and not confirmed:
            raise ToolConfirmationRequired(
                tool_name=name,
                message=f"Tool '{name}' changes state and needs explicit confirmation.",
                arguments=kwargs,
            )
        return self.tools.execute(name, **kwargs)

    def tool_calls_from_text(self, text: str) -> list[ToolCall]:
        """Parse structured tool-call blocks embedded in a model reply."""
        return parse_tool_calls(text)

    def run_tool_calls(self, text: str, confirmed: bool = False) -> list[tuple[ToolCall, str]]:
        """Parse and execute every tool call found in ``text``."""
        results: list[tuple[ToolCall, str]] = []
        for call in self.tool_calls_from_text(text):
            safe_args = self.safe_tool_arguments(call.arguments)
            result = self.execute_tool(call.name, confirmed=confirmed, **safe_args)
            results.append((call, result))
        return results

    def provider_tools_schema(self) -> list[dict[str, Any]]:
        """OpenAI function-calling schema for registered tools (future integration)."""
        schema: list[dict[str, Any]] = []
        for tool in self.tools.schemas():
            schema.append(
                {
                    "type": "function",
                    "function": {
                        "name": tool["name"],
                        "description": tool["description"],
                        "parameters": tool["parameters"],
                    },
                }
            )
        return schema

    # --- Autonomy ---------------------------------------------------------

    def autonomous_task(
        self,
        objective: str,
        plan: list[PlanStep] | None = None,
        *,
        max_steps: int | None = None,
        max_retries: int | None = None,
        confirmation_callback: ConfirmationCallback | None = None,
        on_event: EventCallback | None = None,
    ) -> ExecutionResult:
        """Run an autonomous multi-step task and return an explainable result.

        The objective is recorded in session memory, the plan executes through a
        think → act → observe → reflect loop, and the final summary is recorded
        back into the conversation.
        """
        if not self._autonomy_enabled:
            raise ConfigurationError(
                "Autonomous mode is disabled (DREAMAI_AUTONOMY_ENABLED=false)."
            )

        self._conversation.add_user(objective)
        engine = AutonomyEngine(
            self,
            max_steps=max_steps if max_steps is not None else self._autonomy_max_steps,
            max_retries=max_retries if max_retries is not None else self._autonomy_max_retries,
            confirmation_callback=confirmation_callback,
            on_event=on_event,
        )
        result = engine.run(objective, plan)
        self._conversation.add_assistant(result.final_summary)
        self._last_execution = result
        return result

    # --- Internals ---------------------------------------------------------

    def _generate(self, messages: list[dict[str, str]], budget: int) -> str:
        """Ask the provider for a reply of at most ``budget`` tokens.

        A provider written against the older one-argument signature is still
        usable: only the TypeError that names the new keyword is swallowed, so a
        genuine failure inside generate() is not mistaken for an API mismatch.

        The call is recorded here rather than at the call sites, so the retry
        after an empty answer is counted and priced like any other call.
        """
        try:
            reply = self._provider.generate(messages, max_tokens=budget)
        except TypeError as exc:
            if "max_tokens" not in str(exc):
                raise
            reply = self._provider.generate(messages)
        self._record_call()
        return reply

    def _record_call(self) -> None:
        """File one provider call in the session ledger.

        A provider only has to implement ``name`` and ``generate``; the optional
        members are read defensively so a minimal or third-party implementation
        is still usable, just unmeasured.
        """
        model = getattr(self._provider, "model", None) or getattr(self._provider, "name", "")
        usage = getattr(self._provider, "last_usage", None)
        finish = getattr(self._provider, "last_finish", "")
        self._usage.record(
            model or "unknown",
            usage if isinstance(usage, dict) else None,
            finish if isinstance(finish, str) else "",
        )

    def _sync_system_prompt(self) -> None:
        """Push the effective system prompt into the memory backend."""
        self._memory.set_system_prompt(self._compose_system_prompt(self._base_system_prompt))

    def _compose_system_prompt(self, base: str | None) -> str:
        """Append remembered preferences to the base system prompt."""
        context = self._preferences.system_context()
        if not context:
            return base or ""
        return f"{base}\n\n{context}" if base else context
