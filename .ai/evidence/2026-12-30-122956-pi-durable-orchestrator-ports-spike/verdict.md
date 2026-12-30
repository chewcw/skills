# Pi Durable spike verdict

Backend: Node SQLite file storage (openNodeSqliteStorage)
Pi Durable version: 1.12.0
Pi AI version: 1.12.0
Chord version: 1.12.0
Pi Schema version: 1.12.0
Node version: v26.15.1
Stage 1 basic: pass
Stage 1 kill and resume: pass
Stage 2 four workers: pass
Kill point: SIGKILL after STORED worker=w1; stage 2 kill point: SIGKILL after STORED workers=w1,w2,w3,w4
Verdict: fits the Runtime and Store ports at the tested limits

Tested limits:
- The Pi Durable API is experimental. A version change voids this verdict until a rerun passes.
- SQLite storage uses WAL mode with synchronous NORMAL. The newest commit can be lost on a power or host failure.
- One process writes a storage at a time. This spike uses one writer child at a time and kills it before the next child opens the file.
- One wait per signal key. Each worker in this spike uses its own key.
- Node engine for the pinned packages is >=22.19.0.
- No model calls ran in this spike. No provider key was present or required.
