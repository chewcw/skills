const SKILL_NAME = /^[A-Za-z0-9][A-Za-z0-9._-]*$/;

export function parseJobLine(line) {
  if (typeof line !== "string") return { ok: false, error: "unrecognized job line" };
  const trimmed = line.trim();
  if (trimmed === "") return { ok: false, error: "empty line" };

  const issueMatch = /^issue\s+(\d+)$/.exec(trimmed);
  if (issueMatch) {
    const issue = Number(issueMatch[1]);
    if (issue > 0) {
      return { ok: true, job: { kind: "issue", issue, text: null, skill: null, ledgerExecution: null } };
    }
    return { ok: false, error: "unrecognized job line" };
  }

  if (/^task\s/.test(trimmed)) {
    const afterTask = trimmed.slice("task".length);
    const idx = afterTask.lastIndexOf(" skill ");
    if (idx !== -1) {
      const candidate = afterTask.slice(idx + " skill ".length);
      if (candidate !== "" && !/\s/.test(candidate)) {
        if (!SKILL_NAME.test(candidate)) return { ok: false, error: "unrecognized job line" };
        const text = afterTask.slice(0, idx).trim();
        if (text === "") return { ok: false, error: "unrecognized job line" };
        return { ok: true, job: { kind: "task", issue: null, text, skill: candidate, ledgerExecution: null } };
      }
    }
    const text = afterTask.trim();
    if (text === "") return { ok: false, error: "unrecognized job line" };
    return { ok: true, job: { kind: "task", issue: null, text, skill: null, ledgerExecution: null } };
  }

  return { ok: false, error: "unrecognized job line" };
}
