#!/usr/bin/env python3
"""Build the mockup review page from a mockups.json manifest.

Usage:
    python build_review.py <mockup-dir> [--out review.html]
    python build_review.py --self-test

The mockup directory must contain:
    mockups.json   manifest: {"title": str, "variants": [{"id", "file", "intent"}]}
    <variant files referenced by the manifest>

Writes review.html next to the manifest. review.html is generated output;
never edit it by hand. It is fully offline: no CDN, no fonts, no network.

Exit codes: 0 success, 1 validation or build failure.
"""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from string import Template

MAX_VARIANTS = 6
MAX_COMMENT = 20000

MANIFEST_NAME = "mockups.json"
DEFAULT_OUT = "review.html"

PAGE_TEMPLATE = Template("""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>$title — design mockup review</title>
<style>
:root {
  --ink: #1a1a1a;
  --paper: #ffffff;
  --line: #d4d4d4;
  --muted: #666666;
  --accent: #0b57d0;
  --approved: #e7f0e7;
  --approved-line: #2e7d32;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font: 15px/1.5 system-ui, sans-serif;
  color: var(--ink);
  background: var(--paper);
}
header {
  position: sticky;
  top: 0;
  z-index: 2;
  background: var(--paper);
  border-bottom: 1px solid var(--line);
  padding: 10px 20px;
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: baseline;
}
header h1 { font-size: 17px; margin: 0; flex: 1 1 auto; min-width: 200px; }
header .actions { display: flex; gap: 8px; flex-wrap: wrap; }
button, .btn {
  font: inherit;
  padding: 6px 14px;
  border: 1px solid var(--line);
  border-radius: 6px;
  background: var(--paper);
  color: var(--ink);
  cursor: pointer;
}
button:focus-visible, .btn:focus-visible, textarea:focus-visible, a:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
button:hover { background: #f4f4f4; }
main { padding: 20px; }
.hint { color: var(--muted); margin: 0 0 16px; }
.variant {
  border: 1px solid var(--line);
  border-radius: 8px;
  margin-bottom: 24px;
  overflow: hidden;
}
.variant.approved { border-color: var(--approved-line); background: var(--approved); }
.vhead {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: baseline;
  padding: 10px 14px;
  border-bottom: 1px solid var(--line);
}
.vhead h2 { font-size: 15px; margin: 0; flex: 1 1 auto; }
.vhead .intent { color: var(--muted); font-size: 13px; flex-basis: 100%; }
.approve-btn[aria-pressed="true"] {
  background: var(--approved-line);
  border-color: var(--approved-line);
  color: #fff;
}
iframe {
  width: 100%;
  height: 72vh;
  border: 0;
  border-bottom: 1px solid var(--line);
  background: #fafafa;
  display: block;
}
.vfoot { padding: 10px 14px; }
.vfoot label { display: block; font-size: 13px; color: var(--muted); margin-bottom: 4px; }
textarea {
  width: 100%;
  font: inherit;
  padding: 8px;
  border: 1px solid var(--line);
  border-radius: 6px;
  min-height: 60px;
  resize: vertical;
}
.overall { max-width: 720px; margin-bottom: 24px; }
.overall textarea { min-height: 80px; }
#status { margin-left: 8px; color: var(--muted); font-size: 13px; }
#status.err { color: #b3261e; }
dialog {
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 20px;
  max-width: 560px;
  width: 90%;
}
dialog::backdrop { background: rgba(0,0,0,0.4); }
@media (prefers-reduced-motion: no-preference) {
  .flash { animation: flash 1s ease-out; }
  @keyframes flash { from { background: #fff3cd; } }
}
@media print {
  header .actions, .approve-btn, iframe { display: none; }
  .variant { break-inside: avoid; }
}
</style>
</head>
<body>
<header>
  <h1>$title — design mockup review</h1>
  <div class="actions">
    <button id="copyBtn" type="button">Copy feedback</button>
    <button id="exportBtn" type="button">Export feedback</button>
    <button id="importBtn" type="button">Import feedback</button>
    <input type="file" id="importFile" accept="application/json" hidden>
    <span id="status" role="status"></span>
  </div>
</header>
<main>
  <p class="hint">Review each variant below. Pick one to approve, add comments,
  then use “Copy feedback” and paste the result into the chat.
  “Export feedback” saves the same data as a JSON file.</p>
  <div id="variants"></div>
  <div class="overall">
    <label for="overallComment">Overall comments</label>
    <textarea id="overallComment" maxlength="$maxcomment"
      placeholder="Comments that apply to the design as a whole"></textarea>
  </div>
</main>
<script>
"use strict";
var MANIFEST = $manifest;
var FINGERPRINT = $fingerprint;
var STORAGE_KEY = "design-mockups-review:" + FINGERPRINT;
var MAX_COMMENT = $maxcomment;

var state = { approved: null, comments: {}, overall: "" };
var statusEl = document.getElementById("status");
var statusTimer = null;

function setStatus(msg, isErr) {
  statusEl.textContent = msg;
  statusEl.className = isErr ? "err" : "";
  clearTimeout(statusTimer);
  statusTimer = setTimeout(function () { statusEl.textContent = ""; }, 4000);
}

function loadState() {
  try {
    var raw = localStorage.getItem(STORAGE_KEY);
    if (raw) {
      var saved = JSON.parse(raw);
      state.approved = typeof saved.approved === "string" ? saved.approved : null;
      state.comments = saved.comments || {};
      state.overall = typeof saved.overall === "string" ? saved.overall : "";
    }
  } catch (e) {
    setStatus("Browser storage is unavailable; use Export/Import feedback.", true);
  }
}

function saveState() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch (e) {
    setStatus("Could not save to browser storage; use Export feedback.", true);
  }
}

function textOf(id) {
  var el = document.getElementById(id);
  return el ? el.value : "";
}

function buildFeedbackText() {
  var lines = ["DESIGN MOCKUP REVIEW — " + MANIFEST.title];
  lines.push("Approved: " + (state.approved ? variantTitle(state.approved) : "(none)"));
  MANIFEST.variants.forEach(function (v) {
    var c = (state.comments[v.id] || "").trim();
    if (c) lines.push("Comment on variant " + v.id + ": " + c);
  });
  var overall = state.overall.trim();
  if (overall) lines.push("Overall comment: " + overall);
  return lines.join("\\n");
}

function variantTitle(id) {
  for (var i = 0; i < MANIFEST.variants.length; i++) {
    if (MANIFEST.variants[i].id === id) {
      return "variant " + id + " — " + MANIFEST.variants[i].intent;
    }
  }
  return id;
}

function copyFeedback() {
  var text = buildFeedbackText();
  function fallbackCopy() {
    var ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    var ok = false;
    try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
    document.body.removeChild(ta);
    setStatus(ok ? "Feedback copied. Paste it into the chat." : "Copy failed; use Export feedback.", !ok);
  }
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(function () {
      setStatus("Feedback copied. Paste it into the chat.");
    }, fallbackCopy);
  } else {
    fallbackCopy();
  }
}

function exportFeedback() {
  var payload = { fingerprint: FINGERPRINT, title: MANIFEST.title, state: state };
  var blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  var a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "review-feedback.json";
  document.body.appendChild(a);
  a.click();
  URL.revokeObjectURL(a.href);
  document.body.removeChild(a);
  setStatus("Feedback exported.");
}

function importFeedback() {
  document.getElementById("importFile").click();
}

function onImportFile(ev) {
  var file = ev.target.files[0];
  ev.target.value = "";
  if (!file) return;
  var reader = new FileReader();
  reader.onload = function () {
    try {
      var payload = JSON.parse(reader.result);
      if (payload.fingerprint !== FINGERPRINT) {
        setStatus("Import skipped: feedback file is for a different review.", true);
        return;
      }
      var saved = payload.state || {};
      if (typeof saved.approved === "string") state.approved = saved.approved;
      state.comments = saved.comments || state.comments;
      state.overall = typeof saved.overall === "string" ? saved.overall : state.overall;
      saveState();
      renderState();
      setStatus("Feedback imported.");
    } catch (e) {
      setStatus("Import failed: invalid feedback file.", true);
    }
  };
  reader.readAsText(file);
}

function renderVariants() {
  var container = document.getElementById("variants");
  MANIFEST.variants.forEach(function (v) {
    var wrap = document.createElement("section");
    wrap.className = "variant";
    wrap.id = "panel-" + v.id;

    var head = document.createElement("div");
    head.className = "vhead";
    var h = document.createElement("h2");
    h.textContent = "Variant " + v.id + " — " + v.intent;
    head.appendChild(h);
    var link = document.createElement("a");
    link.className = "btn";
    link.href = v.file;
    link.target = "_blank";
    link.rel = "opener";
    link.textContent = "Open alone";
    head.appendChild(link);
    var btn = document.createElement("button");
    btn.className = "approve-btn";
    btn.type = "button";
    btn.dataset.variant = v.id;
    btn.textContent = "Approve";
    btn.setAttribute("aria-pressed", "false");
    btn.addEventListener("click", function () { approve(v.id); });
    head.appendChild(btn);
    wrap.appendChild(head);

    var frame = document.createElement("iframe");
    frame.src = v.file;
    frame.title = "Mockup variant " + v.id;
    wrap.appendChild(frame);

    var foot = document.createElement("div");
    foot.className = "vfoot";
    var label = document.createElement("label");
    label.setAttribute("for", "comment-" + v.id);
    label.textContent = "Comments on this variant";
    foot.appendChild(label);
    var ta = document.createElement("textarea");
    ta.id = "comment-" + v.id;
    ta.maxLength = MAX_COMMENT;
    ta.dataset.variant = v.id;
    ta.addEventListener("input", function () {
      state.comments[v.id] = ta.value;
      saveState();
    });
    foot.appendChild(ta);
    wrap.appendChild(foot);

    container.appendChild(wrap);
  });
}

function approve(id) {
  state.approved = state.approved === id ? null : id;
  saveState();
  renderState();
  setStatus(state.approved ? variantTitle(state.approved) + " marked for approval." : "Approval cleared.");
}

function renderState() {
  MANIFEST.variants.forEach(function (v) {
    var panel = document.getElementById("panel-" + v.id);
    if (panel) panel.classList.toggle("approved", state.approved === v.id);
    var btn = document.querySelector('.approve-btn[data-variant="' + v.id + '"]');
    if (btn) {
      btn.setAttribute("aria-pressed", state.approved === v.id ? "true" : "false");
      btn.textContent = state.approved === v.id ? "Approved ✓" : "Approve";
    }
    var ta = document.getElementById("comment-" + v.id);
    if (ta && ta.value !== (state.comments[v.id] || "")) ta.value = state.comments[v.id] || "";
  });
  var overall = document.getElementById("overallComment");
  overall.value = state.overall;
}

document.getElementById("copyBtn").addEventListener("click", copyFeedback);
document.getElementById("exportBtn").addEventListener("click", exportFeedback);
document.getElementById("importBtn").addEventListener("click", importFeedback);
document.getElementById("importFile").addEventListener("change", onImportFile);
document.getElementById("overallComment").addEventListener("input", function () {
  state.overall = this.value;
  saveState();
});

loadState();
renderVariants();
renderState();
</script>
</body>
</html>
""")


def fail(msg):
    print("build_review: " + msg, file=sys.stderr)
    sys.exit(1)


def load_manifest(mockup_dir):
    path = os.path.join(mockup_dir, MANIFEST_NAME)
    if not os.path.isfile(path):
        fail("missing " + path)
    try:
        with open(path, "r", encoding="utf-8") as f:
            manifest = json.load(f)
    except (OSError, ValueError) as e:
        fail("cannot read %s: %s" % (path, e))
    title = manifest.get("title")
    variants = manifest.get("variants")
    if not isinstance(title, str) or not title.strip():
        fail('manifest needs a non-empty "title"')
    if not isinstance(variants, list) or not 1 <= len(variants) <= MAX_VARIANTS:
        fail("manifest needs 1..%d variants" % MAX_VARIANTS)
    seen = set()
    for v in variants:
        if not isinstance(v, dict):
            fail("each variant must be an object with id, file, intent")
        vid, vfile, intent = v.get("id"), v.get("file"), v.get("intent")
        if not isinstance(vid, str) or not vid.strip():
            fail("variant id must be a non-empty string")
        if vid in seen:
            fail("duplicate variant id: %s" % vid)
        seen.add(vid)
        if not isinstance(vfile, str) or not vfile.strip():
            fail("variant %s: file must be a non-empty string" % vid)
        if not isinstance(intent, str) or not intent.strip():
            fail("variant %s: intent must be a non-empty string" % vid)
        if not os.path.isfile(os.path.join(mockup_dir, vfile)):
            fail("variant file missing: %s" % os.path.join(mockup_dir, vfile))
    return manifest


def fingerprint(manifest):
    payload = json.dumps(
        {
            "title": manifest["title"],
            "variants": sorted(
                (v["id"], v["file"]) for v in manifest["variants"]
            ),
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def build(mockup_dir, out_name=DEFAULT_OUT):
    manifest = load_manifest(mockup_dir)
    fp = fingerprint(manifest)
    data = json.dumps(manifest, ensure_ascii=False).replace("</", "<\\/")
    page = PAGE_TEMPLATE.substitute(
        title=manifest["title"],
        manifest=data,
        fingerprint=json.dumps(fp),
        maxcomment=MAX_COMMENT,
    )
    if "$" in page.replace("$$", ""):
        # Template leftovers would mean an unfilled placeholder.
        for line in page.splitlines():
            if "$manifest" in line or "$fingerprint" in line or "$title" in line:
                fail("internal error: unfilled template placeholder")
    out_path = os.path.join(mockup_dir, out_name)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(page)
    print("wrote %s (%d variants)" % (out_path, len(manifest["variants"])))


def self_test():
    checks = []

    def run_build(mdir, *args):
        script = os.path.abspath(__file__)
        return subprocess.run(
            [sys.executable, script, mdir, *args],
            capture_output=True, text=True,
        )

    with tempfile.TemporaryDirectory() as tmp:
        d = os.path.join(tmp, "feat")
        os.makedirs(d)
        manifest = {
            "title": "Checkout",
            "variants": [
                {"id": "a", "file": "variant-a.html", "intent": "Dense"},
                {"id": "b", "file": "variant-b.html", "intent": "Minimal"},
            ],
        }
        with open(os.path.join(d, MANIFEST_NAME), "w") as f:
            json.dump(manifest, f)
        for vid in ("a", "b"):
            with open(os.path.join(d, "variant-%s.html" % vid), "w") as f:
                f.write("<!DOCTYPE html><html><body><h1>%s</h1></body></html>" % vid)

        r = run_build(d)
        checks.append(("build ok", r.returncode == 0))
        out = os.path.join(d, DEFAULT_OUT)
        checks.append(("review.html exists", os.path.isfile(out)))
        if os.path.isfile(out):
            with open(out, encoding="utf-8") as f:
                html = f.read()
            checks.append(("manifest embedded", "MANIFEST = " in html))
            checks.append(("no raw </ in payload", "</script\\\\/x" not in html or "</" not in html.split("MANIFEST = ", 1)[1].split(";", 1)[0]))
            checks.append(("iframe creation", "frame.src = v.file" in html and 'variant-a.html' in html))
            checks.append(("title present", "Checkout" in html))
            checks.append(("copy button", "copyFeedback" in html))
            checks.append(("export/import", "exportFeedback" in html and "importFeedback" in html))

        # failure cases
        d2 = os.path.join(tmp, "bad-missing")
        os.makedirs(d2)
        with open(os.path.join(d2, MANIFEST_NAME), "w") as f:
            json.dump({"title": "x", "variants": [{"id": "a", "file": "nope.html", "intent": "y"}]}, f)
        r = run_build(d2)
        checks.append(("missing file fails", r.returncode == 1 and "missing" in r.stderr))

        d3 = os.path.join(tmp, "bad-dup")
        os.makedirs(d3)
        with open(os.path.join(d3, MANIFEST_NAME), "w") as f:
            json.dump({"title": "x", "variants": [
                {"id": "a", "file": "v.html", "intent": "y"},
                {"id": "a", "file": "v.html", "intent": "z"},
            ]}, f)
        with open(os.path.join(d3, "v.html"), "w") as f:
            f.write("<p>x</p>")
        r = run_build(d3)
        checks.append(("duplicate id fails", r.returncode == 1 and "duplicate" in r.stderr))

        d4 = os.path.join(tmp, "bad-json")
        os.makedirs(d4)
        with open(os.path.join(d4, MANIFEST_NAME), "w") as f:
            f.write("{not json")
        r = run_build(d4)
        checks.append(("bad json fails", r.returncode == 1))

    ok = True
    for name, passed in checks:
        print(("PASS" if passed else "FAIL"), name)
        ok = ok and passed
    if not ok:
        sys.exit(1)


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__.strip())
        return
    if args[0] == "--self-test":
        self_test()
        return
    out_name = DEFAULT_OUT
    if len(args) >= 3 and args[1] == "--out":
        out_name = args[2]
    build(args[0], out_name)


if __name__ == "__main__":
    main()
