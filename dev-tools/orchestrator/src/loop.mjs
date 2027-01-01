import { parseJobLine } from "./work-source.mjs";
import { ledgerExecutionFor } from "./adapters/ledger-skill.mjs";

export class StdinHumanChannel {
  constructor(writeLine) {
    this.writeLine = writeLine;
    this.pending = [];
    this.ended = false;
  }

  ask(question) {
    if (this.ended) return Promise.reject(new Error("input ended while a question was pending"));
    this.writeLine(question);
    return new Promise((resolve, reject) => {
      this.pending.push({ resolve, reject });
    });
  }

  handleLine(line) {
    const next = this.pending.shift();
    if (!next) return false;
    next.resolve(line);
    return true;
  }

  hasPendingAsk() {
    return this.pending.length > 0;
  }

  end() {
    this.ended = true;
    const pending = this.pending.splice(0);
    for (const ask of pending) {
      ask.reject(new Error("input ended while a question was pending"));
    }
  }
}

export function createLoop({ core, humanChannel, readLine, writeLine, plansDir, sddDir }) {
  async function start() {
    if (typeof core.reconcile === "function") await core.reconcile();
    try {
      for await (const line of readLine) {
        if (typeof line !== "string" || line.trim() === "") continue;
        if (typeof humanChannel.handleLine === "function" && humanChannel.handleLine(line)) {
          continue;
        }
        const parsed = parseJobLine(line);
        if (!parsed.ok) {
          writeLine(`error: ${parsed.error}`);
          continue;
        }
        const job = parsed.job.kind === "issue"
          ? { ...parsed.job, ledgerExecution: ledgerExecutionFor(plansDir, sddDir, parsed.job.issue) }
          : parsed.job;
        await core.submit(job);
      }
    } finally {
      if (typeof humanChannel.end === "function") humanChannel.end();
    }
  }

  return { start };
}
