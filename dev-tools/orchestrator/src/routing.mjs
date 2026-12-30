export function skillForLabel(label, ledgerExecution) {
  if (label === "agent:spec") return "spec-from-issue";
  if (label === "agent:plan") return "writing-plans";
  if (label === "agent:build") {
    if (ledgerExecution === "executing-plans" || ledgerExecution === "subagent-driven-development") {
      return ledgerExecution;
    }
    return "executing-plans";
  }
  return null;
}
