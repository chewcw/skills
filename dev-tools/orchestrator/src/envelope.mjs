export const SENTINEL = "END-OF-ENVELOPE";

const KINDS = new Set(["decision-required", "blocked", "done", "progress"]);

export function takeEnvelope(raw) {
  if (typeof raw !== "string") return null;
  const lines = raw.split("\n");
  const idx = lines.findIndex((line) => line.trim() === SENTINEL);
  if (idx === -1) return null;
  return { block: lines.slice(0, idx).join("\n"), rest: lines.slice(idx + 1).join("\n") };
}

function headerValue(lines, prefix) {
  const line = lines.find((l) => l.startsWith(prefix));
  return line === undefined ? "" : line.slice(prefix.length).trim();
}

function sectionValue(sectionLines) {
  return (sectionLines ?? []).join("\n").trim();
}

function splitSections(bodyLines, labels) {
  const preamble = [];
  const sections = new Map();
  let current = null;
  for (const line of bodyLines) {
    const label = labels.find((l) => line.startsWith(l));
    if (label !== undefined) {
      current = label;
      sections.set(label, [line.slice(label.length)]);
    } else if (current !== null) {
      sections.get(current).push(line);
    } else {
      preamble.push(line);
    }
  }
  return { preamble, sections };
}

export function parseEnvelope(block) {
  if (typeof block !== "string" || block.trim() === "") {
    return { ok: false, error: "missing Kind" };
  }
  const lines = block.split("\n").map((l) => (l.endsWith("\r") ? l.slice(0, -1) : l));
  const kindIdx = lines.findIndex((l) => l.startsWith("Kind:"));
  if (kindIdx === -1) return { ok: false, error: "missing Kind" };
  const kind = lines[kindIdx].slice("Kind:".length).trim();
  if (!KINDS.has(kind)) return { ok: false, error: `unknown kind: ${kind}` };

  const headers = lines.slice(0, kindIdx);
  const base = {
    kind,
    recipient: headerValue(headers, "To:"),
    subject: headerValue(headers, "Subject:"),
  };
  const body = lines.slice(kindIdx + 1);

  if (kind === "decision-required") {
    const { preamble, sections } = splitSections(body, ["Options:", "Default:", "Detail:"]);
    const options = sectionValue(sections.get("Options:"))
      ? (sections.get("Options:") ?? [])
          .map((l) => l.trim())
          .filter((l) => l.startsWith("- "))
          .map((l) => l.slice(2).trim())
      : [];
    const defaultRaw = sections.has("Default:") ? sectionValue(sections.get("Default:")) : null;
    const defaultText = defaultRaw === null || defaultRaw === "" || defaultRaw === "{{default}}" ? null : defaultRaw;
    return {
      ok: true,
      envelope: {
        ...base,
        decision: sectionValue(preamble),
        options,
        defaultText,
        detail: sectionValue(sections.get("Detail:")),
      },
    };
  }

  if (kind === "blocked") {
    const { sections } = splitSections(body, ["Blocker:", "Needed:", "Detail:"]);
    return {
      ok: true,
      envelope: {
        ...base,
        blocker: sectionValue(sections.get("Blocker:")),
        needed: sectionValue(sections.get("Needed:")),
        detail: sectionValue(sections.get("Detail:")),
      },
    };
  }

  if (kind === "done") {
    const { preamble, sections } = splitSections(body, ["Evidence:", "Detail:"]);
    return {
      ok: true,
      envelope: {
        ...base,
        outcome: sectionValue(preamble),
        evidence: sectionValue(sections.get("Evidence:")),
        detail: sectionValue(sections.get("Detail:")),
      },
    };
  }

  const { preamble, sections } = splitSections(body, ["Next step:", "Detail:"]);
  return {
    ok: true,
    envelope: {
      ...base,
      progress: sectionValue(preamble),
      nextStep: sectionValue(sections.get("Next step:")),
      detail: sectionValue(sections.get("Detail:")),
    },
  };
}
