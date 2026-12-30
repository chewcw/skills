#!/usr/bin/env node
import { appendFileSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";

const [stateFile, address, taskTextFile] = process.argv.slice(2);
const stateDir = dirname(stateFile);
const inFile = join(stateDir, `${address}.in`);
const outFile = stateFile;

const SENTINEL = "END-OF-ENVELOPE";
const SAFE_DEFAULT = "Keep going with the current approach.";

function appendOut(text) {
  appendFileSync(outFile, text);
}

function envelope(lines) {
  appendOut(lines.join("\n") + "\n" + SENTINEL + "\n");
}

function decisionEnvelope() {
  envelope([
    "To: orchestrator",
    "Subject: Spec for issue 400",
    "Kind: decision-required",
    "",
    "Which approach should we take?",
    "",
    "Options:",
    "- Keep going with the current approach.",
    "- Stop and reassess.",
    "",
    `Default: ${SAFE_DEFAULT}`,
    "Detail: fake-worker",
  ]);
}

function doneEnvelope(outcome) {
  envelope([
    "To: orchestrator",
    "Subject: Work finished",
    "Kind: done",
    "",
    outcome,
    "",
    "Evidence: fake worker output",
    "Detail: fake-worker",
  ]);
}

function progressEnvelope() {
  envelope([
    "To: orchestrator",
    "Subject: Work update",
    "Kind: progress",
    "",
    "Work is under way.",
    "",
    "Next step: Finish the work.",
    "Detail: fake-worker",
  ]);
}

function waitForInputLine() {
  return new Promise((resolve) => {
    let seen = 0;
    const timer = setInterval(() => {
      let content = "";
      try {
        content = readFileSync(inFile, "utf8");
      } catch {
        content = "";
      }
      if (content.length > seen) {
        clearInterval(timer);
        resolve(content.slice(seen));
      }
    }, 25);
  });
}

const taskText = readFileSync(taskTextFile, "utf8");
const skillLine = taskText.split("\n").find((line) => line.startsWith("Skill:"));
const skill = skillLine ? skillLine.slice("Skill:".length).trim() : null;

if (skill === "spec-from-issue") {
  decisionEnvelope();
  await waitForInputLine();
  doneEnvelope("Spec work finished after the answer arrived.");
} else if (skill === "writing-plans") {
  doneEnvelope("Plan work finished.");
} else {
  progressEnvelope();
  doneEnvelope("Task work finished.");
}
