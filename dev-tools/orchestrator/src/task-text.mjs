export function buildTaskText({ job, skillName, endState }) {
  const lines = [];
  if (skillName != null) lines.push(`Skill: ${skillName}`);
  if (job.kind === "issue") lines.push(`Artefact: #${job.issue}`);
  if (job.kind === "task" && (job.skill == null || job.skill === skillName)) {
    lines.push(`Task: ${job.text}`);
  }
  lines.push(`Expected end state: ${endState}`);
  lines.push(
    `Reply with one rendered orchestration envelope. Use skill-msg render for the kind you send. Write long detail to a file. Send only the file path in the envelope. End the reply with this line on its own: END-OF-ENVELOPE`,
  );
  return lines.join("\n") + "\n";
}
