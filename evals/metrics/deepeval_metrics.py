"""LLM-judge metrics (S9, right column of the 2x2) on one finished run.

These three work on a plain LLMTestCase (no tracing):
- ToolCorrectness:   names + args of the last turn's tool calls vs expected_tools (code, no LLM)
- ArgumentCorrectness: were the args sensible for the input (LLM)
- Answer correctness: GEval, same conclusion as expected_output (LLM)

Task completion, Step efficiency, Plan quality and Plan adherence need a TRACE, so they
run through DeepEval's LangChain CallbackHandler instead: see trace_metrics.py (Step 7d).

Set JUDGE_MODEL in .env, e.g. JUDGE_MODEL=claude-sonnet-5-5 (stronger than the agent model).
"""
import os
from functools import lru_cache

from deepeval.metrics import ArgumentCorrectnessMetric, GEval, ToolCorrectnessMetric
from deepeval.models import AnthropicModel
from deepeval.test_case import LLMTestCase, SingleTurnParams, ToolCall, ToolCallParams


@lru_cache
def _judge():
    # No temperature: anthropic SDK 2.x Messages.create() no longer accepts it, and DeepEval
    # only forwards it when set. Judge variance is handled by re-running, not by sampling params.
    return AnthropicModel(model=os.environ["JUDGE_MODEL"])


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
                "Every amount and date that appears in the expected output must appear correctly in the "
                "actual output; a wrong amount or date is a failure.",
                "Extra details (other amounts, dates, day counts, ticket IDs) are fine unless they "
                "contradict the expected output.",
                "A date without the year matches if the day and month match the expected date.",
                "Do not recompute arithmetic: treat the amounts in the expected output as correct.",
                "Penalize any promise not in the expected output, such as a processing timeframe "
                "('within a few days', 'shortly', 'soon').",
                "Wording and tone may differ freely.",
            ],
            evaluation_params=[SingleTurnParams.INPUT, SingleTurnParams.ACTUAL_OUTPUT,
                               SingleTurnParams.EXPECTED_OUTPUT],
            threshold=0.8, model=j, async_mode=False),
    }


def compared_args(tool: str, args: dict, expected_tools: list[dict]) -> dict:
    """Keep only the args the golden specifies for this tool, so free text the golden can't
    predict (e.g. request_human_review's `reason`) doesn't fail an exact-match comparison.
    Tools the golden doesn't expect keep all their args."""
    keys = {k for t in expected_tools if t["name"] == tool for k in t["args"]}
    return {k: v for k, v in args.items() if k in keys} if keys else args


def to_test_case(g: dict, run: dict) -> LLMTestCase:
    last = run["results"][-1]
    return LLMTestCase(
        input=g["turns"][-1],
        actual_output=last.get("reply", last.get("error", "")),
        expected_output=g["expected_output"],
        tools_called=[ToolCall(name=s["tool"], output=s["result"],
                               input_parameters=compared_args(s["tool"], s["args"], g["expected_tools"]))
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
