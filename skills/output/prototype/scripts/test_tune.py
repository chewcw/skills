#!/usr/bin/env python3
"""test_tune.py - self-test for tune.py. Run it after any change to the tool.

    python3 test_tune.py            # all checks, exit 0 when they all pass
    python3 test_tune.py -v         # print each command's output

The last check is the one that matters most: it pulls the reload script the
server injects, runs those exact bytes under node with a stubbed fetch, and
asserts the revision really is recorded and the page really does reload.
Reading the source is not a test - a previous version looked correct and threw
`ReferenceError: v is not defined` every tick.
"""

import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

import tune

HERE = os.path.dirname(os.path.abspath(__file__))
TUNE = os.path.join(HERE, "tune.py")
VERBOSE = "-v" in sys.argv

FIXTURE = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>t</title>
<style>
/* tune:begin */
:root{
  --c-accent:      #1f7ae0;  /* button \u2014 fill */
  --c-accent-tint: #e8f1fc;  /* button \u2014 tint | @from accent 10% */
  --radius-btn:    8px;      /* button \u2014 shape */
  --pad-btn:       9px 16px; /* button \u2014 size */
  --opacity-scrim: 0.45;     /* dialog \u2014 backdrop */
}
/* tune:end */
body{background:#fff;color:#123d6b}
.btn{background:var(--c-accent);border-radius:var(--radius-btn);padding:var(--pad-btn)}
@media (max-width: 640px){ .btn{width:100%} }
</style></head><body><p class="btn">go</p></body></html>
"""

RELOAD_HARNESS = """
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
let reloads = 0;
global.window = {};
global.location = { reload: function () { reloads++; } };
let n = 0;
global.fetch = function () {
  return Promise.resolve({ text: function () { return Promise.resolve('rev' + (++n)); } });
};
eval(src);
setTimeout(function () {
  console.log(JSON.stringify({ rev: window.__tuneRev || null, reloads: reloads }));
  process.exit(0);
}, 2400);
"""


class Case:
    def __init__(self):
        self.passed = 0
        self.failed = []

    def check(self, name, condition, detail=""):
        if condition:
            self.passed += 1
            print("  ok    %s" % name)
        else:
            self.failed.append(name)
            print("  FAIL  %s%s" % (name, ("  <- " + detail) if detail else ""))


def run(cwd, *args):
    proc = subprocess.run([sys.executable, TUNE] + list(args), cwd=cwd,
                          capture_output=True, text=True)
    if VERBOSE:
        print("    $ tune.py %s\n      %s" % (" ".join(args),
              (proc.stdout + proc.stderr).strip().replace("\n", "\n      ")))
    return proc


def digest(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def block_of(path):
    text = open(path, encoding="utf-8").read()
    m = re.search(r"/\* tune:begin \*/(.*?)/\* tune:end \*/", text, re.S)
    return m.group(1) if m else ""


def value_of(path, name):
    m = re.search(r"--%s:\s*([^;]+);" % re.escape(name), block_of(path))
    return m.group(1).strip() if m else None


def http_get(port, path):
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d%s" % (port, path), timeout=5) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode()


def http_post(port, path, body):
    data = json.dumps(body).encode()
    req = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=data,
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode()


def start_server(work, *args):
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    proc = subprocess.Popen([sys.executable, TUNE, "serve", str(port)] + list(args), cwd=work,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            urllib.request.urlopen("http://127.0.0.1:%d/" % port, timeout=1).read()
            return port, proc
        except Exception:
            time.sleep(0.1)
    proc.terminate()
    raise RuntimeError("server did not start")


UI_FIXTURE = FIXTURE.replace(
    "/* tune:end */",
    "/* tune:end */\n/* tune:scope:begin */\n.btn-ghost { --radius-btn: 999px; }\n"
    "/* tune:scope:end */")


def suite_tuner(case):
    work = tempfile.mkdtemp(prefix="tune-ui-")
    open(os.path.join(work, "index.html"), "w", encoding="utf-8").write(UI_FIXTURE)
    port, server = start_server(work)
    try:
        status, body = http_get(port, "/__tune/tokens")
        case.check("the token payload answers with 200", status == 200, str(status))
        payload = json.loads(body)
        case.check("the payload lists every token", len(payload["tokens"]) == 5,
                   str([t["name"] for t in payload["tokens"]]))
        by_name = {t["name"]: t for t in payload["tokens"]}
        case.check("a hex value is a colour", by_name["c-accent"]["kind"] == "colour")
        case.check("a px value is a length with a unit",
                   (by_name["radius-btn"]["kind"], by_name["radius-btn"]["unit"]) == ("length", "px"))
        case.check("two px values are two lengths",
                   (by_name["pad-btn"]["kind"], by_name["pad-btn"]["count"]) == ("lengths", 2))
        case.check("a bare 0-1 number is a ratio", by_name["opacity-scrim"]["kind"] == "ratio")
        case.check("a derived token carries its source and mix",
                   (by_name["c-accent-tint"]["from"], by_name["c-accent-tint"]["mix"]) == ("accent", 10))
        case.check("the scope rule is listed",
                   payload["scopes"] == [{"selector": ".btn-ghost", "tokens": {"radius-btn": "999px"}}],
                   json.dumps(payload["scopes"]))
        case.check("no baseline is reported before the first write", payload["has_baseline"] is False)

        html = os.path.join(work, "index.html")
        before = digest(html)
        status, body = http_post(port, "/__tune/set", {"name": "accent", "value": "#7a1fa0"})
        case.check("a write answers with 200", status == 200, body[:200])
        case.check("a write changes the file", value_of(html, "c-accent") == "#7a1fa0",
                   value_of(html, "c-accent"))
        case.check("a write updates the derived tint",
                   value_of(html, "c-accent-tint") not in (None, "#e8f1fc"),
                   value_of(html, "c-accent-tint"))

        before = digest(html)
        status, body = http_post(port, "/__tune/set", {"name": "accent", "value": "red; } body{x:y"})
        case.check("a refused value answers with 400", status == 400, body[:200])
        case.check("the refusal carries the tool's own sentence", "refusing to write" in body, body[:200])
        case.check("a refused value leaves the file byte-identical", digest(html) == before)

        status, body = http_post(port, "/__tune/set", {"name": "purple", "value": "#000"})
        case.check("an unknown token answers with 400", status == 400, body[:200])

        status, _ = http_post(port, "/__tune/action", {"action": "undo"})
        case.check("undo answers with 200", status == 200)
        case.check("undo returns the previous value", value_of(html, "c-accent") == "#1f7ae0",
                   value_of(html, "c-accent"))

        status, body = http_post(port, "/__tune/action", {"action": "finalize"})
        case.check("finalize answers with 200", status == 200)
        case.check("finalize records a baseline", json.loads(body)["has_baseline"] is True)
        folder = work
        case.check("the baseline keeps the token file's extension",
                   os.path.exists(os.path.join(folder, ".tune-baseline.html")),
                   "token file here is html, so the html name is right")
        case.check("finalize leaves no history to undo",
                   json.loads(body).get("has_history") is False, body[:200])

        status, _ = http_post(port, "/__tune/action", {"action": "levitate"})
        case.check("an unknown action answers with 400", status == 400)

        codes = []

        def fire(value):
            codes.append(http_post(port, "/__tune/set", {"name": "radius-btn", "value": value})[0])

        threads = [threading.Thread(target=fire, args=(v,)) for v in ("4px", "6px")]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        case.check("two writes at once both succeed", sorted(codes) == [200, 200], str(codes))
        case.check("the block still parses after two writes",
                   value_of(html, "radius-btn") in ("4px", "6px"), value_of(html, "radius-btn"))

        before = digest(html)
        status, body = http_post(port, "/__tune/set", {"name": "radius-btn", "value": 6})
        case.check("a numeric value answers with 400", status == 400, body[:200])
        case.check("a numeric value leaves the file byte-identical", digest(html) == before)

        status, body = http_post(port, "/__tune/set", {"name": 6, "value": "4px"})
        case.check("a numeric name answers with 400", status == 400, body[:200])
        case.check("a numeric name leaves the file byte-identical", digest(html) == before)

        http_post(port, "/__tune/set", {"name": "accent", "value": "#17518f"})
        status, body = http_post(port, "/__tune/amend",
                                 {"note": "Move the total.\nKeep this line.",
                                  "screen": "/index.html#/detail/7"})
        case.check("amend answers with 200", status == 200, body[:200])
        payload = json.loads(body)
        text = payload.get("prompt", "")
        case.check("amend returns a prompt",
                   text.startswith("Amend the prototype in"))
        case.check("amend keeps the note",
                   "Move the total.\nKeep this line." in text)
        case.check("amend names the screen",
                   "/index.html#/detail/7" in text)
        case.check("amend names the file", "index.html" in text)
        case.check("amend carries the token row",
                   "--c-accent" in text and "#17518f" in text)

        status, body = http_post(port, "/__tune/amend", {"note": "  ", "screen": "/"})
        case.check("amend refuses a blank note",
                   status == 400 and "write what should change first" in body, body[:200])
        status, body = http_post(port, "/__tune/amend", {"note": "", "screen": "/"})
        case.check("amend refuses an empty note",
                   status == 400 and "write what should change first" in body, body[:200])
        status, body = http_post(port, "/__tune/amend", {"note": 7, "screen": "/"})
        case.check("amend refuses a non-string note", status == 400, body[:200])
        status, body = http_post(port, "/__tune/amend",
                                 {"note": "Move it.", "screen": "  /a\n/b  "})
        case.check("amend keeps the screen on one line",
                   "/a /b" in json.loads(body).get("prompt", ""))
        status, body = http_post(port, "/__tune/amend", {"note": "Move it."})
        case.check("a missing screen becomes unknown",
                   "unknown" in json.loads(body).get("prompt", ""))

        status, page = http_get(port, "/__tune")
        case.check("the tuner page answers with 200", status == 200, str(status))
        case.check("the page has a control column", 'id="controls"' in page)
        case.check("the page has a filter box", 'id="filter"' in page)
        case.check("the page has a preview frame", 'id="preview"' in page)
        case.check("the page loads no outside resource",
                   not re.search(r'(src|href)="https?://', page))
        script = re.search(r"<script>(.*?)</script>", page, re.S)
        case.check("the page carries one script", bool(script))
        js_path = os.path.join(work, "_tuner.js")
        open(js_path, "w", encoding="utf-8").write(script.group(1) if script else "")
        node = shutil.which("node")
        if not node:
            print("  skip  the page script parses (node not installed)")
            print("  skip  the page maps kinds to widgets (node not installed)")
        else:
            check = subprocess.run([node, "--check", js_path], capture_output=True, text=True)
            case.check("the page script parses", check.returncode == 0, check.stderr[:300])
            harness = os.path.join(work, "_widgets.js")
            open(harness, "w", encoding="utf-8").write("""
global.window = {};
eval(require("fs").readFileSync(process.argv[2], "utf8"));
const f = window.__tuner.controlsFor;
const kinds = (t) => f(t).map((c) => c.control);
const lengthToken = {kind: "length", value: "8px", unit: "px"};
const lengthNumber = f(lengthToken).filter((c) => c.control === "number")[0];
const lengthsToken = {kind: "lengths", value: "9px 16px", count: 2};
const partValues = f(lengthsToken).filter((c) => c.control === "number").map((c) => c.value);
console.log(JSON.stringify([
  kinds({kind: "colour", value: "#1f7ae0"}),
  kinds({kind: "length", value: "8px", unit: "px"}),
  f({kind: "lengths", value: "9px 16px", count: 2}).length,
  kinds({kind: "ratio", value: "0.45"}),
  kinds({kind: "keyword", value: "none"}),
  f({kind: "colour", value: "#e8f1fc", from: "accent", mix: 10}).length,
  lengthNumber ? lengthNumber.value : null,
  partValues
]));
""")
            out = subprocess.run([node, harness, js_path], capture_output=True, text=True, timeout=30)
            try:
                result = json.loads(out.stdout.strip().splitlines()[-1])
            except (ValueError, IndexError):
                result = None
            case.check("a colour gets a swatch and two sliders",
                       result and result[0] == ["color", "range", "range"], str(result))
            case.check("a length gets a slider and a number box",
                       result and result[1] == ["range", "number"], str(result))
            case.check("two lengths get two number boxes", result and result[2] == 2, str(result))
            case.check("a ratio gets one slider", result and result[3] == ["range"], str(result))
            case.check("a keyword gets a text box", result and result[4] == ["text"], str(result))
            case.check("a derived token gets no control", result and result[5] == 0, str(result))
            harness2 = os.path.join(work, "_colour.js")
            open(harness2, "w", encoding="utf-8").write("""
global.window = {};
eval(require("fs").readFileSync(process.argv[2], "utf8"));
const f = window.__tuner.controlsFor;
const descriptorFor = (t, role) => f(t).find((d) => d.role === role);
console.log(JSON.stringify([
  descriptorFor({kind: "colour", value: "#DD1C24"}, "lightness").value,
  descriptorFor({kind: "colour", value: "rgba(1, 2, 3, 0.4)"}, "alpha").value,
  f({kind: "colour", value: "rgba(1, 2, 3, 0.4)"}).find((d) => d.control === "color").value
]));
""")
            out2 = subprocess.run([node, harness2, js_path], capture_output=True, text=True, timeout=30)
            try:
                light, alpha, swatch = json.loads(out2.stdout.strip().splitlines()[-1])
            except (ValueError, IndexError):
                light = alpha = swatch = "unparsed"
            case.check("the lightness slider starts at the colour's lightness", light == "49", str(light))
            case.check("the alpha slider starts at the colour's alpha", alpha == "0.4", str(alpha))
            case.check("the swatch shows rgba as hex", swatch == "#010203", str(swatch))
            case.check("number boxes are numeric", result and result[6] == "8", str(result))
            case.check("length parts are numeric", result and result[7] == ["9", "16"], str(result))

            harness = os.path.join(work, "_currentValue.js")
            open(harness, "w", encoding="utf-8").write("""
global.window = {};
eval(require("fs").readFileSync(process.argv[2], "utf8"));
const cv = window.__tuner.currentValue;
const h2h = window.__tuner.hexToHsl;
const base = "#1f7ae0";
const lightVal = cv({kind: "colour", value: base, name: "c-red"}, {value: "60", dataset: {role: "lightness"}});
const alphaVal = cv({kind: "colour", value: base, name: "c-red"}, {value: "0.4", dataset: {role: "alpha"}});
const swatchVal = cv({kind: "colour", value: base, name: "c-red"}, {value: base, dataset: {role: "swatch"}});
let lightL = null;
try { lightL = h2h(lightVal).l; } catch (e) { lightL = null; }
console.log(JSON.stringify({ lightVal: lightVal, alphaVal: alphaVal, swatchVal: swatchVal, lightL: lightL }));
""")
            out = subprocess.run([node, harness, js_path], capture_output=True, text=True, timeout=30)
            try:
                result2 = json.loads(out.stdout.strip().splitlines()[-1])
            except (ValueError, IndexError):
                result2 = None
            case.check("a colour token with the lightness box at 60 yields a value that starts with # and whose lightness is within 0.02 of 0.6",
                       result2 and isinstance(result2.get("lightVal"), str)
                       and result2["lightVal"].startswith("#")
                       and result2.get("lightL") is not None
                       and abs(result2["lightL"] - 0.6) <= 0.02,
                       str(result2))
            case.check("a colour token with the alpha box at 0.4 yields a value that starts with rgba( and ends with 0.4)",
                       result2 and isinstance(result2.get("alphaVal"), str)
                       and result2["alphaVal"].startswith("rgba(")
                       and result2["alphaVal"].endswith("0.4)"),
                       str(result2))
            case.check("the swatch path returns the input value unchanged",
                       result2 and result2.get("swatchVal") == "#1f7ae0",
                       str(result2))
        case.check("widgets are real inputs", 'createElement("input")' in page)

        bare = tempfile.mkdtemp(prefix="tune-bare-")
        open(os.path.join(bare, "index.html"), "w", encoding="utf-8").write(
            FIXTURE.split("/* tune:begin */")[0])
        bare_port, bare_server = start_server(bare)
        try:
            status, body = http_get(bare_port, "/__tune")
            case.check("a file without a tune block explains itself",
                       status == 200 and "no tune block" in body, body[:120])
        finally:
            bare_server.terminate()
            bare_server.wait(timeout=10)
            shutil.rmtree(bare, ignore_errors=True)

        css_dir = tempfile.mkdtemp(prefix="tune-css-")
        open(os.path.join(css_dir, "index.html"), "w", encoding="utf-8").write(
            "<html><head><link rel='stylesheet' href='app.css'></head><body></body></html>")
        open(os.path.join(css_dir, "app.css"), "w", encoding="utf-8").write(
            "/* tune:begin */\n:root{\n  --c-a: #112233;  /* page - fill */\n}\n/* tune:end */\n")
        css_proc = subprocess.run([sys.executable, TUNE, "--file", "app.css", "finalize"],
                                  cwd=css_dir, capture_output=True, text=True)
        case.check("a css token file gets a css baseline",
                   os.path.exists(os.path.join(css_dir, ".tune-baseline.css")),
                   css_proc.stdout + css_proc.stderr)
        os.remove(os.path.join(css_dir, ".tune-baseline.css"))
        open(os.path.join(css_dir, ".tune-baseline.html"), "w", encoding="utf-8").write("legacy")
        legacy = subprocess.run([sys.executable, TUNE, "--file", "app.css", "reset"],
                                cwd=css_dir, capture_output=True, text=True)
        case.check("an older html baseline is still used",
                   "restored the baseline" in legacy.stdout, legacy.stdout + legacy.stderr)
        open(os.path.join(css_dir, "app.css"), "w", encoding="utf-8").write(
            "/* tune:begin */\n:root{\n  --c-a: #445566;  /* page - fill */\n}\n/* tune:end */\n")
        open(os.path.join(css_dir, ".tune-baseline.html"), "w", encoding="utf-8").write("legacy")
        again = subprocess.run([sys.executable, TUNE, "--file", "app.css", "finalize"],
                               cwd=css_dir, capture_output=True, text=True)
        case.check("finalize migrates the old baseline name",
                   os.path.exists(os.path.join(css_dir, ".tune-baseline.css"))
                   and not os.path.exists(os.path.join(css_dir, ".tune-baseline.html")),
                   again.stdout + again.stderr)
        shutil.rmtree(css_dir, ignore_errors=True)

        marked = tempfile.mkdtemp(prefix="tune-amend-marked-")
        open(os.path.join(marked, "index.html"), "w", encoding="utf-8").write(
            FIXTURE.replace("</body>", "<!-- __tune_amend --></body>"))
        marked_port, marked_server = start_server(marked)
        try:
            status, body = http_get(marked_port, "/")
            case.check("a page that already has the Amend block gets no second one",
                       body.count("__tune_amend") == 1, str(body.count("__tune_amend")))
        finally:
            marked_server.terminate()
            marked_server.wait(timeout=10)
            shutil.rmtree(marked, ignore_errors=True)

        status, prototype = http_get(port, "/")
        guard = re.search(r"<script>(setInterval.*?)</script>", prototype, re.S)
        case.check("the prototype carries a poller", bool(guard))
        case.check("the poller steps aside inside a frame",
                   bool(guard) and "window.top" in guard.group(1), guard.group(1)[:120] if guard else "")
        if guard and node:
            guard_js = os.path.join(work, "_guard.js")
            open(guard_js, "w", encoding="utf-8").write(guard.group(1))
            harness = os.path.join(work, "_guard_harness.js")
            open(harness, "w", encoding="utf-8").write("""
const framed = process.argv[3] === "framed";
let fetched = 0;
global.fetch = () => { fetched++; return Promise.resolve({ text: () => Promise.resolve("x") }); };
global.location = { reload() {} };
global.window = {};
if (framed) { global.window.top = { framed: true }; }
eval(require("fs").readFileSync(process.argv[2], "utf8"));
setTimeout(() => { console.log(JSON.stringify({ fetched })); process.exit(0); }, 900);
""")
            framed = subprocess.run([node, harness, guard_js, "framed"], capture_output=True, text=True, timeout=30)
            plain = subprocess.run([node, harness, guard_js, "plain"], capture_output=True, text=True, timeout=30)
            case.check("a framed prototype asks the server for nothing",
                       '"fetched":0' in framed.stdout.replace(" ", ""), framed.stdout.strip()[:120])
            case.check("an unframed prototype still polls",
                       '"fetched":1' in plain.stdout.replace(" ", ""), plain.stdout.strip()[:120])
        else:
            print("  skip  the poller behaviour (node not installed)")

        case.check("the prototype carries the Amend pill",
                   "data-tune-amend" in prototype and ">Amend<" in prototype)
        case.check("the Amend panel has a note field",
                   'id="tune-amend-note"' in prototype)
        case.check("the Amend panel has a copy button",
                   "data-tune-amend-copy" in prototype)
        case.check("the Amend marker appears once",
                   prototype.count("__tune_amend") == 1,
                   str(prototype.count("__tune_amend")))
        scripts = re.findall(r"<script>(.*?)</script>", prototype, re.S)
        case.check("the Amend script and the poller are separate",
                   len(scripts) >= 2, str(len(scripts)))
        amend_js = next((s for s in scripts if "tune-amend" in s), "")
        case.check("the Amend script is on the page", bool(amend_js))
        case.check("the Amend script has no poller", "setInterval" not in amend_js)
        case.check("the Amend script stores no note",
                   "localStorage" not in amend_js and "sessionStorage" not in amend_js)
        if not node or not amend_js:
            print("  skip  the Amend script parses (node missing or no Amend script)")
        else:
            amend_path = os.path.join(work, "_amend.js")
            open(amend_path, "w", encoding="utf-8").write(amend_js)
            check = subprocess.run([node, "--check", amend_path], capture_output=True, text=True)
            case.check("the Amend script parses", check.returncode == 0, check.stderr[:300])

        if node and amend_js:
            harness = os.path.join(work, "_amend_harness.js")
            open(harness, "w", encoding="utf-8").write(r"""
function el() {
  return {
    textContent: '', value: '', hidden: false, disabled: false,
    dataset: {}, style: {}, listeners: {},
    addEventListener(type, fn) { (this.listeners[type] = this.listeners[type] || []).push(fn); },
    setAttribute() {}, focus() {}, select() {}, remove() {},
  };
}
const parts = { pill: el(), panel: el(), note: el(), copy: el(), close: el(),
                status: el(), screen: el(), fallback: el() };
const bySel = {
  '.tune-amend-pill': parts.pill, '.tune-amend-panel': parts.panel,
  '#tune-amend-note': parts.note, '[data-tune-amend-copy]': parts.copy,
  '[data-tune-amend-close]': parts.close, '.tune-amend-status': parts.status,
  '[data-tune-amend-screen]': parts.screen, '.tune-amend-fallback': parts.fallback,
};
const root = el();
root.querySelector = (sel) => bySel[sel] || null;
parts.copy.disabled = true;
parts.fallback.hidden = true;
let copied = null;
let lastArea = null;
let execOk = true;
let fetchReply = { ok: true, json: () => Promise.resolve({ prompt: 'PROMPT' }) };
global.document = {
  querySelector: (sel) => sel === '[data-tune-amend]' ? root : null,
  createElement: () => { lastArea = el(); return lastArea; },
  body: { appendChild() {} },
  execCommand: () => { if (execOk) copied = lastArea ? lastArea.value : null; return execOk; },
};
global.location = { pathname: '/index.html', hash: '#/detail/7' };
Object.defineProperty(global, 'navigator', {
  value: { clipboard: { writeText: (text) => { copied = text; return Promise.resolve(); } } },
  configurable: true, writable: true,
});
global.window = { addEventListener() {} };
global.fetch = () => Promise.resolve(fetchReply);
eval(require('fs').readFileSync(process.argv[2], 'utf8'));
async function fire(target, type, event) {
  for (const fn of (target.listeners[type] || [])) await fn(event || {});
}
(async function () {
  parts.note.value = '  Move it.  ';
  await fire(parts.note, 'input');
  const enabled = parts.copy.disabled === false;
  await fire(parts.copy, 'click');
  const first = { copied, status: parts.status.textContent };
  parts.note.value = '   ';
  await fire(parts.note, 'input');
  const blankDisabled = parts.copy.disabled === true;
  copied = null;
  await fire(parts.copy, 'click');
  const blankCopied = copied;
  parts.note.value = 'Move it.';
  await fire(parts.note, 'input');
  fetchReply = { ok: false, status: 400, json: () => Promise.resolve({ error: 'write what should change first' }) };
  await fire(parts.copy, 'click');
  const refused = { copied, status: parts.status.textContent };
  fetchReply = { ok: true, json: () => Promise.resolve({ prompt: 'PROMPT' }) };
  navigator.clipboard.writeText = () => Promise.reject(new Error('denied'));
  copied = null;
  await fire(parts.copy, 'click');
  const legacyCopied = copied;
  const legacyStatus = parts.status.textContent;
  execOk = false;
  copied = null;
  await fire(parts.copy, 'click');
  const failed = { copied, fallback: parts.fallback.value, hidden: parts.fallback.hidden,
                   status: parts.status.textContent };
  console.log(JSON.stringify({ enabled, copied: first.copied, status: first.status,
    blankDisabled, blankCopied, refusedCopied: refused.copied, refusedStatus: refused.status,
    legacyCopied, legacyStatus, failedCopied: failed.copied, fallback: failed.fallback,
    fallbackHidden: failed.hidden, failedStatus: failed.status }));
})();
""")
            out = subprocess.run([node, harness, amend_path], capture_output=True, text=True, timeout=30)
            line = out.stdout.strip().splitlines()[-1] if out.stdout.strip() else ""
            try:
                state = json.loads(line)
            except ValueError:
                state = {}
            case.check("the note enables Copy prompt", state.get("enabled") is True, line)
            case.check("a click copies the prompt",
                       state.get("copied") == "PROMPT" and "Copied" in state.get("status", ""), line)
            case.check("a blank note keeps Copy prompt disabled",
                       state.get("blankDisabled") is True and state.get("blankCopied") is None, line)
            case.check("a refused request copies nothing",
                       state.get("refusedCopied") is None
                       and "write what should change first" in state.get("refusedStatus", ""), line)
            case.check("a clipboard refusal uses the legacy copy",
                       state.get("legacyCopied") == "PROMPT"
                       and "Copied" in state.get("legacyStatus", ""), line)
            case.check("a failed copy shows the prompt by hand",
                       state.get("failedCopied") is None
                       and state.get("fallback") == "PROMPT"
                       and state.get("fallbackHidden") is False
                       and "Copy failed" in state.get("failedStatus", ""), line)
        else:
            print("  skip  the Amend copy behaviour (node missing or no Amend script)")

        case.check("the page writes through the set route", '"/__tune/set"' in page)
        case.check("the preview can take the whole window", 'id="focus"' in page and "body.focus #controls" in page)
        case.check("the control column cannot overflow sideways", "minmax(0" in page)
        case.check("the page has a place for the pick hint", 'id="pickHint"' in page)
        case.check("a write does not rebuild the controls", "syncDerived" in page)
        case.check("the page waits before a write", "250" in page)
        case.check("the page offers to take an outside change", "file changed" in page.lower())
        case.check("the page keeps the last known revision", "__tune_rev" in page)

        global_value = value_of(html, "radius-btn")
        status, _ = http_post(port, "/__tune/set",
                              {"selector": ".btn-ghost", "name": "radius-btn", "value": "3"})
        case.check("a scoped write answers with 200", status == 200, str(status))
        text = open(html, encoding="utf-8").read()
        case.check("a scoped write replaces that selector's rule",
                   ".btn-ghost { --radius-btn: 3px; }" in text)
        case.check("a scoped write leaves the token block alone",
                   value_of(html, "radius-btn") == global_value, value_of(html, "radius-btn"))

        status, _ = http_post(port, "/__tune/action", {"action": "unscope", "selector": ".btn-ghost"})
        case.check("unscope answers with 200", status == 200)
        case.check("unscope removes the rule",
                   "btn-ghost" not in open(html, encoding="utf-8").read())
        status, _ = http_post(port, "/__tune/action", {"action": "unscope", "selector": ".nowhere"})
        case.check("unscope on a missing rule answers with 400", status == 400)
        case.check("the page offers pick mode", 'id="pick"' in page)
        case.check("the selector rule uses the element's own document", "ownerDocument" in page)
        if not node:
            print("  skip  the selector rule (node not installed)")
        else:
            harness = os.path.join(work, "_selectors.js")
            open(harness, "w", encoding="utf-8").write("""
global.window = {};
let counts = {};
global.document = { querySelectorAll: (sel) => new Array(counts[sel] || 0).fill(null) };
function el(tag, classes, id) {
  return { tagName: tag, classList: classes, id: id || "", parentElement: null, children: [] };
}
const parent = el("DIV", ["card"], "");
const a = el("P", ["btn"], "");
const b = el("P", ["btn"], "");
parent.children = [a, b];
a.parentElement = parent;
eval(require("fs").readFileSync(process.argv[2], "utf8"));
const f = window.__tuner.selectorFor;
counts = { ".btn": 2, ".card": 1, ".btn-ghost": 1, ".a": 5, ".b": 5, "#solo": 1 };
console.log(JSON.stringify([
  f(el("P", ["btn-ghost"], "")),
  f(el("P", ["a", "b"], "solo")),
  f(a),
  f(el("P", ["a", "b"], ""))
]));
""")
            out = subprocess.run([node, harness, js_path], capture_output=True, text=True, timeout=30)
            try:
                unique, by_id, by_path, refused = json.loads(out.stdout.strip().splitlines()[-1])
            except (ValueError, IndexError):
                unique = by_id = by_path = refused = "unparsed"
            case.check("one unique class is the selector", unique == ".btn-ghost", str(unique))
            case.check("an id wins when the classes are shared", by_id == "#solo", str(by_id))
            case.check("a shared class falls back to an ancestor anchor",
                       by_path == ".card p:nth-of-type(1)", str(by_path))
            case.check("an element with no unique anchor is refused", refused is None, str(refused))
    finally:
        server.terminate()
        server.wait(timeout=10)
        shutil.rmtree(work, ignore_errors=True)


def suite_split_token_file(case):
    print("split token file")
    work = tempfile.mkdtemp(prefix="tune-split-")
    css = os.path.join(work, "app.css")
    html = os.path.join(work, "index.html")
    open(css, "w", encoding="utf-8").write(
        "/* tune:begin */\n"
        ":root{\n"
        "  --c-accent: #1f7ae0;  /* button \u2014 fill */\n"
        "  --radius-btn: 8px;    /* button \u2014 shape */\n"
        "  --pad-btn: 9px 16px;  /* button \u2014 size */\n"
        "}\n"
        "/* tune:end */\n"
        "body{background:#fff}\n")
    open(html, "w", encoding="utf-8").write(
        "<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
        "<link rel=\"stylesheet\" href=\"app.css\"><title>t</title></head>"
        "<body><p class=\"btn\">go</p></body></html>")
    port, server = start_server(work)
    try:
        status, body = http_get(port, "/")
        case.check("split: GET / answers 200", status == 200, str(status))
        case.check("split: GET / carries the poller script",
                   "setInterval" in body and "__tune_rev" in body, body[:120])

        status, body = http_get(port, "/__tune")
        case.check("split: GET /__tune answers 200", status == 200, str(status))
        case.check("split: GET /__tune carries controls", 'id="controls"' in body)

        status, body = http_get(port, "/__tune/tokens")
        case.check("split: GET /__tune/tokens answers 200", status == 200, str(status))
        payload = json.loads(body)
        names = [t["name"] for t in payload.get("tokens", [])]
        case.check("split: /__tune/tokens lists exactly the three tokens from app.css",
                   names == ["c-accent", "radius-btn", "pad-btn"], str(names))

        status, rev_before = http_get(port, "/__tune_rev")
        case.check("split: /__tune_rev answers 200", status == 200, str(status))

        html_before = open(html, "rb").read()
        status, body = http_post(port, "/__tune/set", {"name": "accent", "value": "#ff0000"})
        case.check("split: POST /__tune/set answers 200", status == 200, body[:200])
        css_text = open(css, encoding="utf-8").read()
        case.check("split: POST /__tune/set changes app.css",
                   "#ff0000" in css_text and "--c-accent: #ff0000;" in css_text, css_text[:200])
        case.check("split: POST /__tune/set leaves index.html byte-identical",
                   html_before == open(html, "rb").read())

        status, rev_after = http_get(port, "/__tune_rev")
        case.check("split: GET /__tune_rev changes after that write",
                   rev_after != rev_before, "before=%r after=%r" % (rev_before, rev_after))
    finally:
        server.terminate()
        server.wait(timeout=10)
        shutil.rmtree(work, ignore_errors=True)

    # no block anywhere
    work2 = tempfile.mkdtemp(prefix="tune-noblock-")
    open(os.path.join(work2, "index.html"), "w", encoding="utf-8").write(
        "<!DOCTYPE html><html><head><meta charset=\"utf-8\"><title>t</title></head>"
        "<body><p>plain</p></body></html>")
    port2, server2 = start_server(work2)
    try:
        status, body = http_get(port2, "/__tune")
        case.check("noblock: GET /__tune answers 200", status == 200, str(status))
        case.check("noblock: GET /__tune body contains pass --tokens",
                   "pass --tokens" in body, body[:300])

        status, body = http_get(port2, "/__tune/tokens")
        case.check("noblock: GET /__tune/tokens answers 409", status == 409, str(status))
        payload = json.loads(body)
        err = payload.get("error", "")
        case.check("noblock: /__tune/tokens body contains a sentence",
                   isinstance(err, str) and "." in err and len(err) > 20,
                   repr(err)[:200])
    finally:
        server2.terminate()
        server2.wait(timeout=10)
        shutil.rmtree(work2, ignore_errors=True)

    # explicit --tokens
    work3 = tempfile.mkdtemp(prefix="tune-explicit-")
    css3 = os.path.join(work3, "app.css")
    html3 = os.path.join(work3, "index.html")
    open(css3, "w", encoding="utf-8").write(
        "/* tune:begin */\n"
        ":root{\n"
        "  --c-accent: #1f7ae0;  /* button \u2014 fill */\n"
        "  --radius-btn: 8px;    /* button \u2014 shape */\n"
        "  --pad-btn: 9px 16px;  /* button \u2014 size */\n"
        "}\n"
        "/* tune:end */\n")
    open(html3, "w", encoding="utf-8").write(
        "<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
        "<link rel=\"stylesheet\" href=\"app.css\"></head>"
        "<body><p>hi</p></body></html>")
    port3, server3 = start_server(work3, "--tokens", "app.css")
    try:
        status, body = http_get(port3, "/__tune/tokens")
        case.check("explicit: GET /__tune/tokens answers 200", status == 200, str(status))
        payload = json.loads(body)
        names = [t["name"] for t in payload.get("tokens", [])]
        case.check("explicit: /__tune/tokens lists the three tokens",
                   names == ["c-accent", "radius-btn", "pad-btn"], str(names))
    finally:
        server3.terminate()
        server3.wait(timeout=10)
        shutil.rmtree(work3, ignore_errors=True)


def suite_diff_rows(case):
    work = tempfile.mkdtemp(prefix="tune-diff-rows-")
    try:
        page = os.path.join(work, "index.html")
        open(page, "w", encoding="utf-8").write(FIXTURE)

        case.check("no baseline means no rows", tune.diff_rows(page) == [])

        run(work, "set", "accent", "#7a1fa0")
        rows = tune.diff_rows(page)
        by_name = {name: (was, now) for name, was, now in rows}
        case.check("a changed token yields one row",
                   by_name.get("c-accent") == ("#1f7ae0", "#7a1fa0"), str(rows))
        case.check("a derived token yields a row too",
                   "c-accent-tint" in by_name, str(rows))
        case.check("an unchanged token yields no row",
                   "radius-btn" not in by_name, str(rows))

        out = run(work, "diff").stdout
        case.check("diff lists the changed token",
                   "--c-accent" in out and "#7a1fa0" in out, out)

        run(work, "reset")
        case.check("a reset leaves no row", tune.diff_rows(page) == [], str(tune.diff_rows(page)))
        case.check("diff says nothing is pending after a reset",
                   "no pending changes" in run(work, "diff").stdout)

        case.check("a screen with a line break is one line",
                   tune.clean_screen("  /a\n/b  ") == "/a /b")
        case.check("a non-string screen is unknown", tune.clean_screen(12) == "unknown")
        case.check("an empty screen is unknown", tune.clean_screen("   ") == "unknown")
        case.check("a long screen is capped",
                   len(tune.clean_screen("/" + "x" * 300)) == 200)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def suite_amend_prompt(case):
    work = tempfile.mkdtemp(prefix="tune-amend-prompt-")
    try:
        page = os.path.join(work, "index.html")
        open(page, "w", encoding="utf-8").write(FIXTURE)
        run(work, "set", "accent", "#7a1fa0")
        prompt = tune.amend_prompt(
            page, page, "Move the total.\nKeep this line.", "/index.html#/detail/7")
        case.check("the prompt names the folder", work in prompt, prompt[:160])
        case.check("the prompt names the page",
                   "Files: index.html (the token block is in index.html)." in prompt)
        case.check("the note keeps its line break",
                   "Move the total.\nKeep this line." in prompt)
        case.check("the prompt names the screen",
                   "Screen I was looking at: /index.html#/detail/7" in prompt)
        case.check("the prompt carries the changed token",
                   "--c-accent" in prompt and "#7a1fa0" in prompt)
        case.check("the prompt says the values are already written",
                   "now written to index.html" in prompt)
        case.check("the prompt says not to revert",
                   "Do not revert them:" in prompt)
        case.check("the prompt names the next checks",
                   "BRIEF.md" in prompt and "tune.py gaps" in prompt)

        diff_names = [line.split()[0] for line in run(work, "diff").stdout.splitlines()
                      if line.strip().startswith("--")]
        case.check("the prompt carries every diff row",
                   bool(diff_names) and all(name in prompt for name in diff_names),
                   str(diff_names))

        try:
            tune.amend_prompt(page, page, "   ", "/")
            blank = ""
        except tune.TuneError as exc:
            blank = str(exc)
        case.check("a blank note is refused with one sentence",
                   blank == "write what should change first", blank)

        plain_dir = os.path.join(work, "plain")
        os.mkdir(plain_dir)
        plain = os.path.join(plain_dir, "plain.html")
        open(plain, "w", encoding="utf-8").write(FIXTURE)
        quiet = tune.amend_prompt(plain, plain, "Move the total.", "/plain.html")
        case.check("no baseline says none",
                   "Token values I already changed in the tuner: none." in quiet)

        messy = tune.amend_prompt(plain, plain, "Move it.", "  /a\n/b  ")
        case.check("a screen is one line",
                   "Screen I was looking at: /a /b" in messy)
        unknown = tune.amend_prompt(plain, plain, "Move it.", 12)
        case.check("a bad screen becomes unknown",
                   "Screen I was looking at: unknown" in unknown)
        long_screen = tune.amend_prompt(plain, plain, "Move it.", "/" + "x" * 300)
        case.check("a long screen is capped", "x" * 201 not in long_screen)
        trimmed = tune.amend_prompt(plain, plain, "  Move it.  ", "/")
        case.check("the note is trimmed",
                   "What I want changed:\nMove it.\n" in trimmed)

        css = os.path.join(work, "app.css")
        open(css, "w", encoding="utf-8").write(
            FIXTURE.split("<style>")[1].split("</style>")[0])
        run(work, "--file", "app.css", "set", "accent", "#123456")
        two = tune.amend_prompt(page, css, "Move it.", "/")
        case.check("a css token file is named",
                   "Files: index.html, app.css (BRIEF.md sits beside them)." in two)
        case.check("a css diff is carried",
                   "--c-accent" in two and "#123456" in two)
    finally:
        shutil.rmtree(work, ignore_errors=True)


COPY_CLEAN = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Meridian</title></head>
<body><main><h1>Approval queue</h1>
<p>18 invoices waiting &middot; oldest 3 days</p>
<table><tr><td>INV-2291</td><td>Northwind Freight</td><td>&pound;12,480.00</td></tr></table>
<p>No invoices awaiting approval</p>
<p>Freight, Rotterdam &rarr; Leeds</p>
<button>Approve</button>
</main></body></html>
"""

COPY_LEAKY = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Meridian</title>
<style>.stamp::after { content: "Sample data"; }</style></head>
<body><main>
<p>This is a prototype</p>
<p>Screen 1 of 3</p>
<p>Queue &rarr; Detail &rarr; Confirmation</p>
<p>**Approve** to release the invoice</p>
<p>Let me know if the reject step should change</p>
<p>TODO: wire the approve button</p>
<button aria-label="Prototype approve button">Approve</button>
<p data-copy>Kept on purpose, real product copy</p>
<section data-copy><h3>Screen 2 of 3</h3></section>
</main></body></html>
"""

COPY_REVIEW_ONLY = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Meridian</title></head>
<body><main><h1>Approval queue</h1>
<p class="hint">Click a row to open the invoice detail</p>
<p>Select an invoice to view its details</p>
</main></body></html>
"""


def suite_visible_copy(case):
    work = tempfile.mkdtemp(prefix="tune-copy-")
    try:
        clean = os.path.join(work, "clean")
        os.makedirs(clean)
        open(os.path.join(clean, "index.html"), "w", encoding="utf-8").write(COPY_CLEAN)
        proc = run(clean, "copy")
        case.check("clean copy exits 0", proc.returncode == 0, proc.stdout.strip())
        case.check("clean copy reports nothing to fix",
                   "no visible line talks about the build" in proc.stdout, proc.stdout.strip())
        case.check("real product copy is not review noise",
                   "review" not in proc.stdout, proc.stdout.strip())

        leaky = os.path.join(work, "leaky")
        os.makedirs(leaky)
        open(os.path.join(leaky, "index.html"), "w", encoding="utf-8").write(COPY_LEAKY)
        proc = run(leaky, "copy")
        case.check("leaky copy exits 1", proc.returncode == 1, str(proc.returncode))
        for planted, kind in [("This is a prototype", "artefact"),
                              ("Screen 1 of 3", "artefact"),
                              ("Queue", "flow chain"),
                              ("**Approve**", "markdown"),
                              ("Let me know", "chat"),
                              ("TODO", "placeholder"),
                              ("Prototype approve button", "artefact"),
                              ("Sample data", "artefact")]:
            case.check("caught: %s" % planted, planted in proc.stdout, proc.stdout.strip())
        case.check("the css content string is caught", "css line" in proc.stdout, proc.stdout.strip())
        case.check("data-copy silences the element and its children",
                   "Kept on purpose" not in proc.stdout
                   and "Screen 2 of 3" not in proc.stdout, proc.stdout.strip())

        brief = os.path.join(work, "brief")
        os.makedirs(brief)
        open(os.path.join(brief, "index.html"), "w", encoding="utf-8").write(
            COPY_CLEAN.replace("<h1>Approval queue</h1>",
                               "<h1>Approval queue</h1>\n<p>Draft for internal review</p>\n"
                               "<p>Acme Corp vendor list</p>"))
        open(os.path.join(brief, "BRIEF.md"), "w", encoding="utf-8").write(
            "# Brief\nScreens: queue (1)\nAssumed: Draft for internal review\n"
            "Assumed: rows sort oldest first\n")
        proc = run(brief, "copy")
        case.check("an Assumed line on screen fails", proc.returncode == 1, proc.stdout.strip())
        case.check("the brief rule names the assumed line",
                   "brief" in proc.stdout and "Draft for internal review" in proc.stdout,
                   proc.stdout.strip())
        case.check("an Assumed line that is not on screen stays quiet",
                   "rows sort oldest first" not in proc.stdout, proc.stdout.strip())

        review = os.path.join(work, "review")
        os.makedirs(review)
        open(os.path.join(review, "index.html"), "w", encoding="utf-8").write(COPY_REVIEW_ONLY)
        proc = run(review, "copy")
        case.check("helper copy is only a review line", proc.returncode == 0, proc.stdout.strip())
        case.check("the review line is printed",
                   "instruction" in proc.stdout and "note box" in proc.stdout, proc.stdout.strip())
        proc = run(review, "copy", "--strict")
        case.check("--strict fails on a review line", proc.returncode == 1, proc.stdout.strip())

        style = os.path.join(work, "style")
        os.makedirs(style)
        open(os.path.join(style, "index.html"), "w", encoding="utf-8").write(
            COPY_CLEAN.replace("18 invoices waiting", "18 invoices waiting \u2014")
            .replace("Northwind Freight", "Northwind Freight, seamlessly synced"))
        proc = run(style, "copy")
        case.check("prose tells stay out of the default run",
                   "style" not in proc.stdout and proc.returncode == 0, proc.stdout.strip())
        proc = run(style, "copy", "--style")
        case.check("--style surfaces the em dash and the AI word",
                   proc.stdout.count("style") == 2, proc.stdout.strip())

        two = os.path.join(work, "two-file")
        os.makedirs(two)
        open(os.path.join(two, "index.html"), "w", encoding="utf-8").write(
            "<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
            "<link rel=\"stylesheet\" href=\"index.css\"><title>Meridian</title></head>"
            "<body><h1>Approval queue</h1><p class=\"stamp\"></p></body></html>")
        open(os.path.join(two, "index.css"), "w", encoding="utf-8").write(
            "/* tune:begin */\n:root{ --c-accent: #1f7ae0; /* button \u2014 fill */ }\n"
            "/* tune:end */\n.stamp::after { content: \"Sample data\"; }\n")
        proc = run(two, "copy")
        case.check("the css beside the page is read",
                   "index.css line" in proc.stdout and "Sample data" in proc.stdout,
                   proc.stdout.strip())
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main():
    case = Case()
    work = tempfile.mkdtemp(prefix="tune-selftest-")
    page = os.path.join(work, "index.html")
    try:
        open(page, "w", encoding="utf-8").write(FIXTURE)

        print("resolution and rewriting")
        proc = run(work, "list")
        case.check("list names the tokens", "--c-accent" in proc.stdout and "button" in proc.stdout)

        proc = run(work, "set", "accent", "#7a1fa0")
        case.check("set writes the exact value", value_of(page, "c-accent") == "#7a1fa0", proc.stderr)
        tint = value_of(page, "c-accent-tint")
        case.check("derived tint follows the accent", tint != "#e8f1fc" and tint.startswith("#"), tint)

        run(work, "shade", "accent", "-12")
        case.check("shade darkens", value_of(page, "c-accent") == "#53156d", value_of(page, "c-accent"))

        proc = run(work, "alpha", "scrim", "0.6")
        case.check("alpha on a number token", value_of(page, "opacity-scrim") == "0.6", proc.stderr)

        proc = run(work, "comp", "button", "radius=2", "pad=10x14")
        case.check("bare number inherits the unit", value_of(page, "radius-btn") == "2px", value_of(page, "radius-btn"))
        case.check("10x14 expands to two lengths", value_of(page, "pad-btn") == "10px 14px", value_of(page, "pad-btn"))

        print("scope overrides")
        run(work, "scope", ".btn-ghost", "radius=999")
        text = open(page, encoding="utf-8").read()
        case.check("scope rule inserted", ".btn-ghost { --radius-btn: 999px; }" in text)
        case.check("html after the block survives", "</style></head><body>" in text, "markup was cut")

        run(work, "undo")
        text = open(page, encoding="utf-8").read()
        case.check("undo removes the scope rule", "tune:scope:begin" not in text)
        case.check("undo keeps the tuner's own edits", value_of(page, "radius-btn") == "2px", value_of(page, "radius-btn"))

        print("refusals change nothing")
        before = digest(page)
        proc = run(work, "set", "accent", "red; } body{x:y")
        case.check("injection refused", proc.returncode == 1, proc.stdout.strip())
        proc = run(work, "set", "accent", "#nope")
        case.check("invalid colour refused", proc.returncode == 1)
        proc = run(work, "set", "purple", "#000")
        case.check("unknown token refused", proc.returncode == 1)
        case.check("file byte-identical after refusals", digest(page) == before)

        print("coverage report")
        proc = run(work, "gaps")
        case.check("gaps finds the stray hex", "#123d6b" in proc.stdout, proc.stdout.strip())
        case.check("gaps finds the stray background", "#fff" in proc.stdout)
        case.check("gaps reports the breakpoint as advisory", "advisory" in proc.stdout and "640px" in proc.stdout)
        case.check("gaps exits 1 when the file has stray values", proc.returncode == 1, str(proc.returncode))
        sub = os.path.join(work, "clean-case")
        os.makedirs(sub, exist_ok=True)
        clean = os.path.join(sub, "clean.html")
        open(clean, "w", encoding="utf-8").write(
            re.sub(r"#[0-9a-fA-F]{3,8}\b", "var(--c-accent)", FIXTURE.split("<style>")[0] + "<style>"
                   + FIXTURE.split("<style>")[1].split("/* tune:end */")[0]
                   + "/* tune:end */\n</style></head><body></body></html>"))
        proc = run(sub, "gaps")
        case.check("gaps is quiet on a clean file", "no hardcoded colour or size value" in proc.stdout, proc.stdout.strip())
        case.check("gaps exits 0 when clean", proc.returncode == 0, str(proc.returncode))

        print("history")
        proc = run(work, "diff")
        case.check("diff lists pending changes", "--c-accent" in proc.stdout, proc.stdout.strip())
        run(work, "reset")
        case.check("reset restores the baseline", value_of(page, "c-accent") == "#1f7ae0", value_of(page, "c-accent"))
        run(work, "set", "radius-btn", "4")
        run(work, "finalize")
        proc = run(work, "diff")
        case.check("finalize makes the change the baseline", "no pending changes" in proc.stdout, proc.stdout.strip())

        print("live reload (the check that was missing)")
        probe = socket.socket()
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
        probe.close()
        server = subprocess.Popen([sys.executable, TUNE, "serve", str(port)], cwd=work,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            html = None
            for _ in range(40):
                try:
                    html = urllib.request.urlopen("http://127.0.0.1:%d/" % port, timeout=1).read().decode()
                    break
                except Exception:
                    time.sleep(0.1)
            case.check("server serves the page", bool(html and "<html" in html))

            def rev():
                return urllib.request.urlopen("http://127.0.0.1:%d/__tune_rev" % port,
                                              timeout=2).read().decode().strip()

            before = rev()
            run(work, "set", "radius-btn", "6")
            case.check("stamp changes on an edit", rev() != before)
            before = rev()
            run(work, "reset")
            case.check("stamp changes on reset, so an open tab reloads", rev() != before,
                       "reset restored the same bytes and the stamp did not move")
            if html:
                snippet = re.search(r"<script>(setInterval.*?)</script>", html, re.S)
                case.check("page carries the reload script", bool(snippet))
                if snippet:
                    path = os.path.join(work, "_reload.js")
                    open(path, "w", encoding="utf-8").write(snippet.group(1))
                    harness = os.path.join(work, "_harness.js")
                    open(harness, "w", encoding="utf-8").write(RELOAD_HARNESS)
                    node = shutil.which("node")
                    if not node:
                        print("  skip  reload script behaviour (node not installed)")
                    else:
                        out = subprocess.run([node, harness, path], capture_output=True, text=True, timeout=30)
                        body = out.stdout.strip().splitlines()[-1] if out.stdout.strip() else ""
                        try:
                            state = json.loads(body)
                        except ValueError:
                            state = {}
                        case.check("reload script records the revision with no error",
                                   bool(state.get("rev")), (out.stdout + out.stderr).strip()[:300])
                        case.check("reload fires when the revision changes",
                                   state.get("reloads", 0) >= 1, body)
        finally:
            server.terminate()
            server.wait(timeout=10)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    print("diff rows suite")
    suite_diff_rows(case)

    print("amend prompt suite")
    suite_amend_prompt(case)

    print("visible copy suite")
    suite_visible_copy(case)

    print("tuner UI suite")
    suite_tuner(case)

    suite_split_token_file(case)

    print("\n%d passed, %d failed" % (case.passed, len(case.failed)))
    if case.failed:
        for name in case.failed:
            print("  - %s" % name)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
