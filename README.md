# Streamly billing support agent (with evals)

A tool-using LangChain agent that handles subscription billing chats end to end
(identify -> look up -> cancel / refund / change plan -> reply), plus a DeepEval
evaluation system and an error-analysis loop to measure and improve it.

## Quick start
```bash
uv sync
cp .env.example .env   # add your API key
uv run pytest          # policy + guard unit tests
uv run python -m agent.agent   # chat in the terminal
```

## Brief (S1)
_TODO: business story, policy rules 1-8, success criteria._

## Is an agent worth it? (D1)
_TODO: one line._

## Step table (S2/D2)
_TODO._

## Results
_TODO: baseline and after-fix scores from LOG.md._
