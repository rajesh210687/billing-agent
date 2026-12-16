"""Build the agent and run a terminal chat.

Usage:  uv run python -m agent.agent
"""
import os
import uuid

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer

from agent.prompts import SYSTEM_PROMPT
from agent.schemas import Answer
from agent.tools import ALL_TOOLS, today

load_dotenv()

RECURSION_LIMIT = 25  # max graph steps per turn (S5 / S17 safety)


def build_agent(model=None):
    model = model or init_chat_model(os.environ["AGENT_MODEL"], temperature=0)
    return create_agent(
        model=model,
        tools=ALL_TOOLS,
        system_prompt=SYSTEM_PROMPT.format(today=today().isoformat()),
        response_format=Answer,
        # Allow our Answer model to be stored in the checkpoint (avoids a LangGraph warning).
        checkpointer=InMemorySaver(serde=JsonPlusSerializer(
            allowed_msgpack_modules=[("agent.schemas", "Answer")])),
    )


def ask(agent, message: str, thread_id: str) -> tuple[Answer, list[dict]]:
    """Send one user message. Returns the structured answer and the tool calls made this turn."""
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": RECURSION_LIMIT}
    before = len(agent.get_state(config).values.get("messages", [])) if agent.get_state(config).values else 0
    result = agent.invoke({"messages": [{"role": "user", "content": message}]}, config)
    calls = [{"name": tc["name"], "args": tc["args"]}
             for m in result["messages"][before:] for tc in (getattr(m, "tool_calls", None) or [])
             if tc["name"] != "Answer"]
    return result["structured_response"], calls


def run_chat() -> None:
    agent = build_agent()
    thread = str(uuid.uuid4())
    print("Streamly billing agent. Type 'quit' to exit.\n")
    while (msg := input("You: ").strip()).lower() not in {"quit", "exit"}:
        answer, calls = ask(agent, msg, thread)
        for c in calls:
            print(f"  [tool] {c['name']}({c['args']})")
        print(f"Agent: {answer.reply}\n  [action={answer.action_taken} done={answer.conversation_done}]\n")
        if answer.conversation_done:
            break


if __name__ == "__main__":
    run_chat()

