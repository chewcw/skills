# Orchestrator

## Start command

The loop terminal runs under `hc run` with the name `orchestrator-loop`.

```bash
hc run --name orchestrator-loop --cwd <repo-root> -- node dev-tools/orchestrator/src/main.mjs --store <store-path> --model <model-id> --thinking high
```

Pass `--store <store-path>` for the durable store.

Pass `--model <model-id>` for the worker model.

Pass `--thinking high` for the thinking level.

Pass `--probe-interval <seconds>` for the silence interval. Default 180.

## Input

Type one job per line.
Type `issue <number>` for an issue job.
Type `task <text> skill <name>` for a task job.

Answer a question with the next line.

## Restart and silence

On start the loop restores every stored run, question, and probe.
A live worker terminal is reattached. A lost worker resumes in its stored folder with its stored session id and session dir.
A stopped run prints its pending question again. Stored unsent answers are sent.
An unread worker reply at the stored cursor is handled on start.
A silent worker is probed after the interval through runtime facts only. An unchanged fact marks the run possibly stuck.
