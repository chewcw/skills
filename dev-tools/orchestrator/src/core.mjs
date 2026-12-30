import { parseEnvelope, takeEnvelope } from "./envelope.mjs";
import { buildTaskText } from "./task-text.mjs";

const LIVE = new Set(["running", "stopped"]);

export function createCore(options) {
  const {
    runtime,
    store,
    labelReader,
    log,
    cap = 4,
    model,
    thinking = "high",
    parentAddress,
    createId,
    sessionDirFor,
  } = options;

  const runs = new Map();
  const starts = new Set();
  const processing = new Set();
  let nextSeq = 0;

  const clone = (record) => structuredClone(record);
  const liveCount = () => [...runs.values()].filter((r) => LIVE.has(r.status)).length;

  async function save(record) {
    runs.set(record.id, record);
    await store.saveRun(clone(record));
  }

  function trackStart(promise) {
    starts.add(promise);
    const done = () => starts.delete(promise);
    promise.then(done, done);
    return promise;
  }

  async function startRun(record) {
    const job = {
      kind: record.kind,
      issue: record.issue,
      text: record.text,
      skill: record.skill,
      ledgerExecution: null,
    };
    const skillName = record.kind === "issue" ? null : record.skill;
    const endState = record.kind === "issue" ? record.label : "done";
    const sessionDir = sessionDirFor(record.id);
    const spec = {
      taskText: buildTaskText({ job, skillName, endState }),
      model,
      thinking,
      sessionId: record.id,
      sessionDir,
      parentAddress,
      runLabel: record.id,
    };
    record.status = "running";
    let started;
    try {
      started = await trackStart(runtime.startWorker(spec));
    } catch (err) {
      log(`${record.id} start failed: ${err.message}`);
      record.status = "awaiting-human";
      await save(record);
      return;
    }
    const worker = {
      runId: record.id,
      machine: started.machine,
      address: started.address,
      folder: started.folder,
      sessionDir,
      sessionId: record.id,
    };
    record.worker = worker;
    record.workerHistory.push(clone(worker));
    await save(record);
    void envelopeLoop(record.id);
  }

  async function pump() {
    while (liveCount() < cap) {
      const waiting = [...runs.values()]
        .filter((r) => r.status === "waiting")
        .sort((a, b) => a.createdSeq - b.createdSeq)[0];
      if (!waiting) return;
      await startRun(waiting);
    }
  }

  async function markAwaitingHuman(record, line) {
    log(line);
    record.status = "awaiting-human";
    await save(record);
    await pump();
  }

  async function handleEnvelope(record, envelope) {
    if (envelope.kind === "progress") {
      log(`${record.id} progress: ${envelope.progress}`);
      return true;
    }
    if (envelope.kind === "done" && record.kind === "task") {
      record.status = "terminal";
      await save(record);
      await pump();
      return false;
    }
    log(`${record.id} ${envelope.kind}`);
    return true;
  }

  async function envelopeLoop(id) {
    while (true) {
      const record = runs.get(id);
      let raw;
      try {
        raw = await runtime.waitForEnvelope(record.worker.address);
      } catch (err) {
        await markAwaitingHuman(record, `${id} wait failed: ${err.message}`);
        return;
      }
      const task = (async () => {
        const took = takeEnvelope(raw);
        if (!took) {
          await markAwaitingHuman(record, `${id} parse failed: missing END-OF-ENVELOPE`);
          return false;
        }
        const parsed = parseEnvelope(took.block);
        if (!parsed.ok) {
          await markAwaitingHuman(record, `${id} parse failed: ${parsed.error}`);
          return false;
        }
        return handleEnvelope(record, parsed.envelope);
      })();
      processing.add(task);
      let cont;
      try {
        cont = await task;
      } catch (err) {
        await markAwaitingHuman(record, `${id} envelope failed: ${err.message}`);
        return;
      } finally {
        processing.delete(task);
      }
      if (!cont) return;
    }
  }

  async function submit(job) {
    let label = null;
    if (job.kind === "issue") {
      const read = await labelReader.labelsForIssue(job.issue);
      const agentLabels = read.labels.filter((l) => l.startsWith("agent:"));
      if (agentLabels.length !== 1) {
        log(`refused issue ${job.issue}: expected exactly one agent label, found ${agentLabels.length}`);
        return null;
      }
      label = agentLabels[0];
    }
    const record = {
      id: createId(),
      kind: job.kind,
      issue: job.issue ?? null,
      text: job.text ?? null,
      skill: job.skill ?? null,
      label,
      status: "waiting",
      worker: null,
      workerHistory: [],
      createdSeq: ++nextSeq,
    };
    runs.set(record.id, record);
    await store.createRun(clone(record));
    await pump();
    return clone(runs.get(record.id));
  }

  async function settle() {
    while (true) {
      await new Promise((resolve) => setImmediate(resolve));
      const pending = [...starts, ...processing];
      if (pending.length === 0) return;
      await Promise.allSettled(pending);
    }
  }

  function getRun(id) {
    const record = runs.get(id);
    return record ? clone(record) : null;
  }

  function listRuns() {
    return [...runs.values()]
      .sort((a, b) => a.createdSeq - b.createdSeq)
      .map((record) => clone(record));
  }

  return { submit, settle, getRun, listRuns };
}
