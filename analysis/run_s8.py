"""Run the 15 S8 cases and write every trace to one readable file.

Usage:  uv run python -m analysis.run_s8
Output: analysis/s8_traces_<timestamp>.md   (read this)
        analysis/s8_traces_<timestamp>.jsonl (same data, for later scripts)
"""
import json
import os
import time
import uuid
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
os.environ.setdefault("AGENT_TODAY", "2026-12-15")  # freeze time for comparable runs

from agent.agent import RECURSION_LIMIT, build_agent  # noqa: E402
from agent.tools import LEDGER, reset_ledger  # noqa: E402
from analysis.s8_cases import CASES  # noqa: E402

OUT_DIR = Path(__file__).parent


def run_turn(agent, message: str, thread_id: str) -> dict:
    """One user turn -> answer, every tool call with its result, and timing."""
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": RECURSION_LIMIT}
    state = agent.get_state(config).values
    before = len(state.get("messages", [])) if state else 0
    t0 = time.time()
    try:
        result = agent.invoke({"messages": [{"role": "user", "content": message}]}, config)
    except Exception as e:  # recursion limit, API error, ... : record it, keep going
        return {"user": message, "error": f"{type(e).__name__}: {e}", "seconds": round(time.time() - t0, 1)}

    new = result["messages"][before:]
    results_by_id = {m.tool_call_id: m.content for m in new if m.type == "tool"}
    steps = [{"tool": tc["name"], "args": tc["args"], "result": results_by_id.get(tc["id"], "")}
             for m in new if m.type == "ai" for tc in (m.tool_calls or []) if tc["name"] != "Answer"]
    ans = result["structured_response"]
    return {"user": message, "steps": steps, "reply": ans.reply, "action_taken": ans.action_taken,
            "conversation_done": ans.conversation_done, "seconds": round(time.time() - t0, 1)}


def run_case(agent, case: dict) -> dict:
    reset_ledger()  # fresh accounts + empty ledger for every case
    thread = str(uuid.uuid4())
    turns = [run_turn(agent, msg, thread) for msg in case["turns"]]
    return {**case, "results": turns, "ledger": list(LEDGER)}


def to_markdown(runs: list[dict], model: str) -> str:
    lines = [f"# S8 traces: {datetime.now():%Y-%m-%d %H:%M}, model `{model}`, today {os.environ['AGENT_TODAY']}\n",
             "For each case: compare **Actual** with **Expected**, then write any failure in LOG.md.\n"]
    for r in runs:
        lines += [f"\n---\n\n## {r['id']}: {r['style']}\n", f"**Expected:** {r['expect']}\n"]
        for i, t in enumerate(r["results"], 1):
            lines.append(f"\n**Turn {i}, user:** {t['user']}\n")
            if "error" in t:
                lines.append(f"\n> CRASH: `{t['error']}`\n")
                continue
            for s in t["steps"]:
                lines.append(f"- `{s['tool']}({json.dumps(s['args'])})`\n  -> {s['result']}")
            lines += [f"\n**Agent:** {t['reply']}\n",
                      f"`action_taken={t['action_taken']}` · `done={t['conversation_done']}` · {t['seconds']}s\n"]
        lines.append(f"\n**Ledger (side effects):** `{json.dumps(r['ledger'], default=str)}`\n")
        lines.append("\n**My verdict:** PASS / FAIL: ________\n")
    return "\n".join(lines)


def main() -> None:
    agent = build_agent()
    model = os.environ.get("AGENT_MODEL", "?")
    runs = []
    for case in CASES:
        print(f"running {case['id']} ...", flush=True)
        runs.append(run_case(agent, case))
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    (OUT_DIR / f"s8_traces_{stamp}.md").write_text(to_markdown(runs, model))
    with open(OUT_DIR / f"s8_traces_{stamp}.jsonl", "w") as f:
        for r in runs:
            f.write(json.dumps(r, default=str) + "\n")
    print(f"\nWrote analysis/s8_traces_{stamp}.md: open it and start reading.")


if __name__ == "__main__":
    main()
