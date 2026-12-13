"""Trace and plan serialisation is what the report and the log both read."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dream_ai.autonomy.models import (  # noqa: E402
    ExecutionResult,
    Phase,
    PlanStep,
    RunStatus,
    StepStatus,
    TraceEntry,
)


def test_a_trace_entry_serialises_every_field():
    entry = TraceEntry(
        step_index=1,
        phase=Phase.ACT,
        content="调用 clock",
        tool_name="clock",
        arguments={"timezone": "UTC"},
    )

    payload = entry.to_dict()

    assert payload == {
        "step": 1,
        "phase": "act",
        "content": "调用 clock",
        "tool": "clock",
        "arguments": {"timezone": "UTC"},
    }


def test_a_trace_entry_without_a_tool_keeps_the_keys():
    payload = TraceEntry(step_index=None, phase=Phase.PLAN, content="规划").to_dict()

    assert payload["tool"] is None
    assert payload["arguments"] is None
    assert payload["step"] is None


def test_arguments_are_copied_not_shared():
    arguments = {"a": 1}
    entry = TraceEntry(step_index=0, phase=Phase.ACT, content="x", arguments=arguments)

    payload = entry.to_dict()
    arguments["a"] = 2

    assert payload["arguments"] == {"a": 1}


def test_a_plan_step_reports_its_status_by_value():
    step = PlanStep(title="读取配置", status=StepStatus.SUCCEEDED)

    payload = step.to_dict()

    assert payload["status"] == "succeeded"


def test_a_whole_result_serialises_to_json():
    result = ExecutionResult(
        objective="整理目录",
        status=RunStatus.COMPLETED,
        total_steps=1,
        final_summary="完成",
        steps=[PlanStep(title="列出文件", status=StepStatus.SUCCEEDED)],
        trace=[TraceEntry(step_index=0, phase=Phase.DONE, content="完成")],
    )

    text = json.dumps(result.to_dict(), ensure_ascii=False)

    assert "整理目录" in text
    assert json.loads(text)["trace"][0]["phase"] == "done"
