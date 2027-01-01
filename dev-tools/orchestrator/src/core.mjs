import { parseEnvelope, takeEnvelope } from "./envelope.mjs";
import { buildTaskText } from "./task-text.mjs";
import { classifyDefault } from "./policy.mjs";
import { skillForLabel } from "./routing.mjs";

const LIVE = new Set(["running", "stopped"]);

function factKey(fact) {
  const state = fact && typeof fact.state === "string" ? fact.state : "";
  const turn = fact && Number.isFinite(fact.turn) ? fact.turn : "";
  return `${fact && fact.live ? "live" : "gone"}|${state}|${turn}`;
}

function suffixOf(id, marker) {
  const match = new RegExp(`${marker}(\\d+)$`).exec(id);
  return match ? Number(match[1]) : 0;
}

export function createCore(options) {
  const {
    runtime,
    store,
    labelReader,
    humanChannel,
    log,
    cap = 4,
    model,
    thinking = "high",
    parentAddress,
    createId,
    sessionDirFor,
    probeIntervalMs = 180000,
    now = () => Date.now(),
    setTimer = (fn, ms) => {
      const handle = setTimeout(fn, ms);
      if (typeof handle.unref === "function") handle.unref();
      return handle;
    },
    clearTimer = (handle) => clearTimeout(handle),
  } = options;

  const runs = new Map();
  const starts = new Set();
  const processing = new Set();
  const questionCounts = new Map();
  const probeCounts = new Map();
  const timers = new Map();
  let questionChain = Promise.resolve();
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

  function clearProbeTimer(id) {
    const handle = timers.get(id);
    if (handle !== undefined) { clearTimer(handle); timers.delete(id); }
  }
  function scheduleProbe(id, delay = probeIntervalMs) {
    clearProbeTimer(id);
    if (!(probeIntervalMs > 0) || delay <= 0) return;
    let handle;
    handle = setTimer(() => {
      if (timers.get(id) === handle) timers.delete(id);
      const probeTask = runProbe(id).catch((err) => {
        log(`${id} probe failed: ${err.message}`);
      });
      trackTask(probeTask);
      probeTask.then(() => {
        const current = runs.get(id);
        if (current && current.status === "running" && current.worker && !timers.has(id)) scheduleProbe(id);
      });
    }, delay);
    timers.set(id, handle);
  }
  async function runProbe(id) {
    const record = runs.get(id);
    if (!record || record.status !== "running" || !record.worker) return;
    const fact = await runtime.workerFacts(record.worker.address);
    const current = runs.get(id);
    if (!current || current.status !== "running" || !current.worker) return;
    const key = factKey(fact);
    const before = { probeFact: current.probeFact ?? null, lastFactAt: current.lastFactAt ?? null, possiblyStuck: current.possiblyStuck === true };
    let changed;
    let nextFact = before.probeFact;
    let nextLastFactAt = before.lastFactAt;
    let nextStuck = before.possiblyStuck;
    if (before.probeFact === null) {
      changed = true; nextFact = key; nextLastFactAt = now(); nextStuck = false;
    } else if (key === before.probeFact) {
      changed = false; nextStuck = true;
    } else {
      changed = true; nextFact = key; nextLastFactAt = now(); nextStuck = false;
    }
    const n = (probeCounts.get(id) ?? 0) + 1;
    await store.appendProbe({ id: `${id}-p${n}`, runId: id, workerAddress: current.worker.address, fact: key, changed, possiblyStuck: nextStuck, at: now() });
    probeCounts.set(id, n);
    const after = runs.get(id);
    const unchanged = after && after.probeFact === before.probeFact && (after.lastFactAt ?? null) === before.lastFactAt && (after.possiblyStuck === before.possiblyStuck);
    if (!unchanged) return;
    if (nextStuck && !before.possiblyStuck) log(`${id} possibly stuck: ${current.worker.address}`);
    current.probeFact = nextFact; current.lastFactAt = nextLastFactAt; current.possiblyStuck = nextStuck;
    if (before.probeFact !== current.probeFact || before.lastFactAt !== current.lastFactAt || before.possiblyStuck !== current.possiblyStuck) await save(current);
    if (current.status === "running") scheduleProbe(id);
  }

  function trackTask(promise) {
    processing.add(promise);
    const done = () => processing.delete(promise);
    promise.then(done, done);
    return promise;
  }

  async function startRun(record, startOptions = {}) {
    const resumed = Boolean(startOptions.folder);
    const ledgerExecution = record.ledgerExecution ?? null;
    const job = { kind: record.kind, issue: record.issue, text: record.text, skill: record.skill, ledgerExecution };
    const skillName = record.kind === "issue" ? skillForLabel(record.label, ledgerExecution) : record.skill;
    const endState = record.kind === "issue" ? record.label : "done";
    const previous = record.worker;
    const sessionDir = resumed && previous ? previous.sessionDir : sessionDirFor(record.id);
    const sessionId = resumed && previous ? previous.sessionId : record.id;
    const spec = { taskText: buildTaskText({ job, skillName, endState }), model, thinking, sessionId, sessionDir, parentAddress, runLabel: record.id };
    if (resumed) spec.folder = startOptions.folder;
    record.status = "running";
    record.cursor = 0;
    record.probeFact = null;
    record.possiblyStuck = false;
    record.lastFactAt = now();
    let started;
    try {
      started = await trackStart(runtime.startWorker(spec));
    } catch (err) {
      log(`${record.id} start failed: ${err.message}`);
      record.status = "awaiting-human";
      await save(record);
      return;
    }
    const worker = { runId: record.id, machine: started.machine, address: started.address, folder: started.folder, sessionDir, sessionId };
    if (previous) {
      record.workerHistory = record.workerHistory ?? [];
      record.workerHistory.push(clone(previous));
    }
    record.worker = worker;
    await save(record);
    scheduleProbe(record.id);
    if (!startOptions.deferLoop) void envelopeLoop(record.id);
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
    clearProbeTimer(record.id);
    await save(record);
    await pump();
  }

  async function handleQuestion(record, envelope) {
    const blocked = envelope.kind === "blocked";
    const defaultText = blocked ? null : (envelope.defaultText ?? null);
    const classified = blocked ? { action: "stop" } : classifyDefault(defaultText);
    if (classified.action === "send") {
      await handleSafeDefault(record, envelope, classified.text);
      return;
    }
    const run = questionChain.then(() => handleQuestionNow(record, envelope));
    questionChain = run.then(
      () => {},
      () => {},
    );
    return run;
  }

  async function sendAnswer(record, question, answer, source) {
    const stored = {
      id: question.id,
      runId: question.runId ?? record.id,
      kind: question.kind,
      question: question.question,
      defaultText: question.defaultText ?? null,
      source,
      answer,
      sent: false,
    };
    await store.appendQuestion(clone(stored));
    await runtime.send(record.worker.address, answer);
    await store.appendQuestion({ ...clone(stored), sent: true });
    log(`${record.id} send ${source} answer: ${answer}`);
    if (record.status === "stopped") {
      record.status = "running";
      record.lastFactAt = now();
      await save(record);
      scheduleProbe(record.id);
    }
  }

  async function handleSafeDefault(record, envelope, text) {
    const n = (questionCounts.get(record.id) ?? 0) + 1;
    questionCounts.set(record.id, n);
    const question = {
      id: `${record.id}-q${n}`, runId: record.id, kind: envelope.kind,
      question: envelope.decision, defaultText: envelope.defaultText ?? null,
      source: "default", answer: text, sent: false,
    };
    await sendAnswer(record, question, text, "default");
  }

  async function handleQuestionNow(record, envelope) {
    const blocked = envelope.kind === "blocked";
    const questionText = blocked
      ? `Blocker: ${envelope.blocker}\nNeeded: ${envelope.needed}`
      : envelope.decision;
    const defaultText = blocked ? null : (envelope.defaultText ?? null);
    const n = (questionCounts.get(record.id) ?? 0) + 1;
    questionCounts.set(record.id, n);
    const base = {
      id: `${record.id}-q${n}`,
      runId: record.id,
      kind: envelope.kind,
      question: questionText,
      defaultText,
      source: null,
      answer: null,
      sent: false,
    };
    record.status = "stopped";
    clearProbeTimer(record.id);
    await store.appendQuestion(clone(base));
    await save(record);
    const answer = await humanChannel.ask(questionText);
    await sendAnswer(record, base, answer, "human");
  }

  async function handleDone(record) {
    const read = await labelReader.labelsForIssue(record.issue);
    if (read.closed || record.label === "agent:build") {
      log(`${record.id} done: ${read.closed ? "issue closed, terminal" : "agent:build finished, terminal"}`);
      record.status = "terminal";
      clearProbeTimer(record.id);
      await save(record);
      await pump();
      return;
    }
    const agentLabels = read.labels.filter((l) => l.startsWith("agent:"));
    if (agentLabels.length !== 1) {
      await markAwaitingHuman(record, `${record.id} done: expected exactly one agent label, found ${agentLabels.length}`);
      return;
    }
    const newLabel = agentLabels[0];
    if (newLabel === record.label) {
      await markAwaitingHuman(record, `${record.id} done: label unchanged (${newLabel})`);
      return;
    }
    const freshSkill = skillForLabel(newLabel, record.ledgerExecution ?? null);
    if (freshSkill === null) {
      await markAwaitingHuman(record, `${record.id} done: no skill for label ${newLabel}`);
      return;
    }
    log(`${record.id} done: label ${record.label} -> ${newLabel}, starting fresh worker (${freshSkill})`);
    record.label = newLabel;
    await startRun(record);
  }

  function markFresh(record) {
    record.lastFactAt = now();
    record.possiblyStuck = false;
    record.probeFact = null;
    if (record.status === "running") scheduleProbe(record.id);
  }

  async function handleEnvelope(record, envelope) {
    if (envelope.kind === "decision-required" || envelope.kind === "blocked") {
      await handleQuestion(record, envelope);
      return true;
    }
    if (envelope.kind === "progress") {
      log(`${record.id} progress: ${envelope.progress}`);
      await save(record);
      return true;
    }
    if (envelope.kind === "done" && record.kind === "issue") {
      await handleDone(record);
      return false;
    }
    if (envelope.kind === "done" && record.kind === "task") {
      record.status = "terminal";
      clearProbeTimer(record.id);
      await save(record);
      await pump();
      return false;
    }
    log(`${record.id} ${envelope.kind}`);
    return true;
  }

  async function handleRaw(record, raw) {
    const took = takeEnvelope(raw);
    if (!took) {
      await markAwaitingHuman(record, `${record.id} parse failed: missing END-OF-ENVELOPE`);
      return false;
    }
    const parsed = parseEnvelope(took.block);
    if (!parsed.ok) {
      await markAwaitingHuman(record, `${record.id} parse failed: ${parsed.error}`);
      return false;
    }
    log(`${record.id} envelope: ${parsed.envelope.kind}`);
    markFresh(record);
    return handleEnvelope(record, parsed.envelope);
  }

  async function envelopeLoop(id) {
    while (true) {
      const record = runs.get(id);
      let read;
      try {
        read = await runtime.waitForEnvelope(record.worker.address, record.cursor ?? 0);
      } catch (err) {
        await markAwaitingHuman(record, `${id} wait failed: ${err.message}`);
        return;
      }
      record.cursor = read.cursor;
      await save(record);
      const raw = read.raw;
      const task = handleRaw(record, raw);
      processing.add(task);
      const done = () => processing.delete(task);
      task.then(done, done);
      let cont;
      try {
        cont = await task;
      } catch (err) {
        await markAwaitingHuman(record, `${id} envelope failed: ${err.message}`);
        return;
      }
      if (!cont) return;
    }
  }

  async function replayUnsent(record, questions) {
    for (const question of questions) {
      if (question.answer == null || question.source == null || question.sent || !record.worker) continue;
      try {
        await sendAnswer(record, question, question.answer, question.source);
      } catch (err) {
        log(`${record.id} send failed: ${err.message}`);
        if (record.status !== "terminal" && record.status !== "awaiting-human") {
          record.status = "awaiting-human";
          clearProbeTimer(record.id);
          await save(record);
        }
      }
    }
  }

  function reaskQuestion(record, question) {
    record.status = "stopped";
    const task = (async () => {
      const answer = await humanChannel.ask(question.question);
      await sendAnswer(record, question, answer, "human");
    })();
    trackTask(task);
    task.catch((err) => markAwaitingHuman(record, `${record.id} question failed: ${err.message}`));
  }

  async function resumeRun(record) {
    const folder = record.worker ? record.worker.folder : null;
    await startRun(record, { folder, deferLoop: true });
  }

  async function reconcile() {
    const storedRuns = await store.listRuns();
    const storedQuestions = await store.listQuestions();
    const storedProbes = await store.listProbes();
    runs.clear();
    nextSeq = 0;
    for (const stored of storedRuns) {
      const record = {
        ...clone(stored),
        worker: stored.worker ? { ...stored.worker } : null,
        workerHistory: Array.isArray(stored.workerHistory) ? clone(stored.workerHistory) : [],
        ledgerExecution: stored.ledgerExecution ?? null,
        cursor: stored.cursor ?? 0,
        lastFactAt: stored.lastFactAt ?? null,
        probeFact: stored.probeFact ?? null,
        possiblyStuck: stored.possiblyStuck === true,
      };
      runs.set(record.id, record);
      if (record.createdSeq > nextSeq) nextSeq = record.createdSeq;
    }
    const questionsByRun = new Map();
    for (const stored of storedQuestions) {
      const question = { ...clone(stored), sent: stored.sent === true };
      const prev = questionCounts.get(question.runId) ?? 0;
      questionCounts.set(question.runId, Math.max(prev, suffixOf(question.id, "-q")));
      if (!questionsByRun.has(question.runId)) questionsByRun.set(question.runId, []);
      questionsByRun.get(question.runId).push(question);
    }
    probeCounts.clear();
    for (const stored of storedProbes) {
      const prev = probeCounts.get(stored.runId) ?? 0;
      probeCounts.set(stored.runId, Math.max(prev, suffixOf(stored.id, "-p")));
    }
    const ordered = [...runs.values()].sort((a, b) => a.createdSeq - b.createdSeq);
    for (const record of ordered) {
      if (record.status === "terminal" || record.status === "awaiting-human") {
        log(`${record.id} recovered: ${record.status}`);
        await replayUnsent(record, questionsByRun.get(record.id) ?? []);
        continue;
      }
      if (record.status === "waiting") {
        log(`${record.id} recovered: waiting`);
        continue;
      }
      const facts = record.worker
        ? await runtime.workerFacts(record.worker.address)
        : { live: false, state: null, turn: null };
      if (record.worker && facts.live) {
        log(`${record.id} recovered: ${record.status} reattached ${record.worker.address}`);
        if (record.status === "running") scheduleProbe(record.id);
      } else if (record.worker) {
        await resumeRun(record);
        log(`${record.id} recovered: ${record.status} resumed ${record.worker?.address ?? "none"}`);
      } else {
        log(`${record.id} recovered: ${record.status} no worker`);
      }
      const questions = questionsByRun.get(record.id) ?? [];
      await replayUnsent(record, questions);
      const pending = questions
        .filter((q) => q.source == null && q.answer == null)
        .sort((a, b) => suffixOf(a.id, "-q") - suffixOf(b.id, "-q"))
        .at(-1);
      if (pending && record.status !== "awaiting-human") reaskQuestion(record, pending);
      if (record.worker && (record.status === "running" || record.status === "stopped")) {
        const read = await runtime.unreadEnvelope(record.worker.address, record.cursor ?? 0);
        if (read) {
          record.cursor = read.cursor;
          await save(record);
          const unreadTask = handleRaw(record, read.raw).catch((err) =>
            markAwaitingHuman(record, `${record.id} envelope failed: ${err.message}`),
          );
          trackTask(unreadTask);
          unreadTask.then((cont) => {
            if (cont && record.worker && (record.status === "running" || record.status === "stopped")) void envelopeLoop(record.id);
          });
        } else {
          void envelopeLoop(record.id);
        }
      }
    }
    await pump();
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
      ledgerExecution: job.ledgerExecution ?? null,
      cursor: 0,
      lastFactAt: null,
      probeFact: null,
      possiblyStuck: false,
    };
    runs.set(record.id, record);
    await store.createRun(clone(record));
    log(job.kind === "issue" ? `${record.id} submitted: issue ${record.issue} (${label})` : `${record.id} submitted: task`);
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

  return { submit, reconcile, settle, getRun, listRuns };
}
