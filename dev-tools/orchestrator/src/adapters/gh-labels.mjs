import { execFile } from "node:child_process";
import { promisify } from "node:util";

const execFileAsync = promisify(execFile);

export function createGhLabelReader() {
  async function labelsForIssue(issue) {
    let stdout;
    try {
      ({ stdout } = await execFileAsync("gh", [
        "issue",
        "view",
        String(issue),
        "--json",
        "labels,state",
      ]));
    } catch (err) {
      const stderr = typeof err.stderr === "string" ? err.stderr.trim() : "";
      throw new Error(stderr || err.message);
    }
    const result = JSON.parse(stdout);
    const labels = Array.isArray(result.labels)
      ? result.labels.map((label) => label.name)
      : [];
    return { labels, closed: result.state === "CLOSED" };
  }

  return { labelsForIssue };
}
