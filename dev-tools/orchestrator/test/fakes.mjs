export class FakeRuntime {
  constructor() {
    this.starts = [];
    this.sends = [];
    this.counter = 0;
    this.queues = new Map();
    this.waiters = new Map();
  }

  async startWorker(spec) {
    this.starts.push(spec);
    const address = "t" + ++this.counter;
    return { machine: "local", address, folder: "/repo" };
  }

  async send(address, text) {
    this.sends.push({ address, text });
  }

  pushEnvelope(address, text) {
    const waiters = this.waiters.get(address);
    if (waiters && waiters.length > 0) {
      waiters.shift()(text);
      return;
    }
    if (!this.queues.has(address)) this.queues.set(address, []);
    this.queues.get(address).push(text);
  }

  waitForEnvelope(address) {
    const queue = this.queues.get(address);
    if (queue && queue.length > 0) return Promise.resolve(queue.shift());
    return new Promise((resolve) => {
      if (!this.waiters.has(address)) this.waiters.set(address, []);
      this.waiters.get(address).push(resolve);
    });
  }
}

export class MemoryStore {
  constructor() {
    this.runs = new Map();
    this.questions = new Map();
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
