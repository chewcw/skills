// dev-tools/orchestrator/src/policy.mjs
const UNSAFE = /\b(discard|remove|removing|force|forcing|merge|merging|release|publish)\w*/i;
const BARE = /^([A-Za-z]|\d+)$/;

export function classifyDefault(defaultText) {
  if (defaultText == null || String(defaultText).trim() === "") {
    return { action: "stop", reason: "no-default" };
  }
  const text = String(defaultText);
  if (BARE.test(text.trim())) return { action: "stop", reason: "bare-option" };
  if (UNSAFE.test(text)) return { action: "stop", reason: "unsafe-default" };
  return { action: "send", text };
}
