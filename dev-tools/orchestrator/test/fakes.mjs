import { SENTINEL, takeEnvelope } from "../src/envelope.mjs";

function extractAt(text, cursor) {
  const start = Number.isFinite(cursor) ? cursor : 0;
  const unseen = text.slice(start);
  if (!takeEnvelope(unseen)) return null;
  const lines = unseen.split("\n");
  let offset = start;
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    offset += line.length + (i < lines.length - 1 ? 1 : 0);
    if (line.trim() === SENTINEL) {
      return { raw: unseen.slice(0, offset - start), cursor: offset };
    }
  }
  return null;
}

export class FakeRuntime {
  constructor() {
    this.starts = []; this.sends = []; this.counter = 0;
    this.outputs = new Map(); this.waiters = new Map();
    this.facts = new Map(); this.log = [];
  }
  async startWorker(spec) {
    this.starts.push(spec);
    this.log.push("start:" + (spec.folder ?? ""));
    const address = "t" + ++this.counter;
    return { machine: "local", address, folder: spec.folder ?? "/repo" };
  }
  async send(address, text) {
    this.sends.push({ address, text });
    this.log.push("send:" + address);
  }
  setFacts(address, fact) {
    if (!this.facts.has(address)) this.facts.set(address, []);
    this.facts.get(address).push(fact);
  }
  async workerFacts(address) {
    this.log.push("workerFacts:" + address);
    const queue = this.facts.get(address);
    if (queue && queue.length > 0) return queue.shift();
    return { live: true, state: "running", turn: 0 };
  }
  async unreadEnvelope(address, cursor) {
    this.log.push("unreadEnvelope:" + address);
    return extractAt(this.outputs.get(address) ?? "", cursor ?? 0);
  }
  pushEnvelope(address, text) {
    const previous = this.outputs.get(address) ?? "";
    const next = previous + (previous && !previous.endsWith("\n") ? "\n" : "") + text;
    this.outputs.set(address, next);
    const waiters = this.waiters.get(address) ?? [];
    const remaining = [];
    for (const waiter of waiters) {
      const found = extractAt(next, waiter.cursor);
      if (found) waiter.resolve(found);
      else remaining.push(waiter);
    }
    this.waiters.set(address, remaining);
  }
  waitForEnvelope(address, cursor) {
    this.log.push("waitForEnvelope:" + address);
    const found = extractAt(this.outputs.get(address) ?? "", cursor ?? 0);
    if (found) return Promise.resolve(found);
    return new Promise((resolve) => {
      if (!this.waiters.has(address)) this.waiters.set(address, []);
      this.waiters.get(address).push({ cursor: cursor ?? 0, resolve });
    });
  }
}

export class MemoryStore {
  constructor() {
    this.runs = new Map(); this.questions = new Map(); this.probes = new Map();
  }

  async createRun(record) {
    this.runs.set(record.id, structuredClone(record));
  }

  async saveRun(record) {
    this.runs.set(record.id, structuredClone(record));
  }

  async appendQuestion(question) {
    this.questions.set(question.id, structuredClone(question));
  }

  listQuestions() {
    return [...this.questions.values()]
      .sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0))
      .map((question) => structuredClone(question));
  }

  async appendProbe(probe) {
    this.probes.set(probe.id, structuredClone(probe));
  }

  listProbes() {
    const order = (a, b) => {
      if (a.runId !== b.runId) return a.runId < b.runId ? -1 : 1;
      const an = Number(/-p(\d+)$/.exec(a.id)?.[1] ?? 0);
      const bn = Number(/-p(\d+)$/.exec(b.id)?.[1] ?? 0);
      return an - bn;
    };
    return [...this.probes.values()].sort(order).map((probe) => structuredClone(probe));
  }

  async getRun(id) {
    const record = this.runs.get(id);
    return record ? structuredClone(record) : null;
  }

  async listRuns() {
    return [...this.runs.values()]
      .sort((a, b) => a.createdSeq - b.createdSeq)
      .map((record) => structuredClone(record));
  }

  async close() {}
}

export class FakeLabelReader {
  constructor(results = {}) {
    this.results = results;
    this.calls = [];
  }

  async labelsForIssue(issue) {
    this.calls.push(issue);
    const results = this.results[issue];
    if (!results || results.length === 0) return { labels: [], closed: false };
    const result = results.length > 1 ? results.shift() : results[0];
    return structuredClone(result);
  }
}

export class FakeHumanChannel {
  constructor(answers = []) {
    this.answers = [...answers];
    this.questions = [];
  }

  async ask(question) {
    this.questions.push(structuredClone(question));
    return this.answers.length > 0 ? this.answers.shift() : "";
  }
}
