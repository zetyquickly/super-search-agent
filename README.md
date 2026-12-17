

## Run on a query

`uv run python src/agent.py "who was the first emperor in star wars"`

## Quick Demo (automated)
`uv run python src/agent.py --demo`

## Model used for the Agent
Agent: Claude Opus 5.5
Judge: Claude Opus 5.5 (single judge; a 3-model panel is available with `--judges opus,sonnet,haiku`)