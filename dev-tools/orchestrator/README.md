# Orchestrator

## Start command

The loop terminal runs under `hc run` with the name `orchestrator-loop`.

```bash
hc run --name orchestrator-loop --cwd <repo-root> -- node dev-tools/orchestrator/src/main.mjs --store <store-path> --model <model-id> --thinking high
```

Pass `--store <store-path>` for the durable store.

Pass `--model <model-id>` for the worker model.

Pass `--thinking high` for the thinking level.

## Input

Type one job per line.
Type `issue <number>` for an issue job.
Type `task <text> skill <name>` for a task job.

Answer a question with the next line.
