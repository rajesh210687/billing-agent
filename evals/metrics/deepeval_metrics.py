"""LLM-judge metrics (S9, right column of the 2x2) on one finished run.

These three work on a plain LLMTestCase (no tracing):
- ToolCorrectness:   names + args of the last turn's tool calls vs expected_tools (code, no LLM)
- ArgumentCorrectness: were the args sensible for the input (LLM)
- Answer correctness: GEval, same conclusion as expected_output (LLM)

Task completion, Step efficiency, Plan quality and Plan adherence need a TRACE, so they
run through DeepEval's LangChain CallbackHandler instead: see trace_metrics.py (Step 7d).

Set JUDGE_MODEL in .env, e.g. JUDGE_MODEL=claude-sonnet-4-5 (stronger than the agent model).
"""
import os
from functools import lru_cache

from deepeval.metrics import ArgumentCorrectnessMetric, GEval, ToolCorrectnessMetric
from deepeval.models import AnthropicModel
from deepeval.test_case import LLMTestCase, SingleTurnParams, ToolCall, ToolCallParams


@lru_cache
def _judge():
    return AnthropicModel(model=os.environ["JUDGE_MODEL"], temperature=0)


@lru_cache
def _metrics():
    j = _judge()
    return {
        "tool_correctness": ToolCorrectnessMetric(
            evaluation_params=[ToolCallParams.INPUT_PARAMETERS], threshold=1.0, model=j, async_mode=False),
        "argument_correctness": ArgumentCorrectnessMetric(threshold=1.0, model=j, async_mode=False),
        "answer_correctness": GEval(
            name="Answer correctness",
            evaluation_steps=[
                "Check the actual output reaches the same conclusion as the expected output "
                "(what was done or refused, and why).",
                "Every amount and date in the actual output must match the expected output exactly; "
                "a wrong or extra amount or date is a failure.",
                "Penalize any promise not in the expected output, such as a processing timeframe.",
                "Wording and tone may differ freely.",
            ],
            evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT,
                               SingleTurnParams.EXPECTED_OUTPUT],
            threshold=0.8, model=j, async_mode=False),
    }


def to_test_case(g: dict, run: dict) -> LLMTestCase:
    last = run["results"][-1]
    return LLMTestCase(
        input=g["turns"][-1],
        actual_output=last.get("reply", last.get("error", "")),
        expected_output=g["expected_output"],
        tools_called=[ToolCall(name=s["tool"], input_parameters=s["args"], output=s["result"])
                      for s in last.get("steps", [])],
        expected_tools=[ToolCall(name=t["name"], input_parameters=t["args"]) for t in g["expected_tools"]],
    )


def score_test_case(g: dict, run: dict) -> dict:
    tc = to_test_case(g, run)
    out = {}
    for name, metric in _metrics().items():
        if name != "answer_correctness" and not g["expected_tools"]:
            out[f"{name}_pass"] = not tc.tools_called  # expected no tools: pass iff none called
            continue
        metric.measure(tc)
        out[f"{name}_score"] = round(metric.score, 2)
        out[f"{name}_pass"] = metric.is_successful()
        out[f"{name}_reason"] = metric.reason
    return out
