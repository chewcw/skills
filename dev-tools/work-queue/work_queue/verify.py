"""The drift rules and their repairs.

`verify` names what is wrong; `reconcile` repairs what can be repaired without a
human deciding anything. A missing kind is deliberately not repairable: guessing what
the work is would be worse than reporting the gap.
"""

import os

from . import artefacts, gates, gh, labels


def _issues():
    return gh.list_json(state="all", fields="number,state,labels")


def _names(issue):
    return [l["name"] for l in issue.get("labels", [])]


def findings():
    """(rule, issue or '-', detail) for every drift, in a stable order."""
    out = []
    repo_labels = gh.out(["label", "list", "--limit", "500", "--json", "name", "--jq", "[.[].name] | .[]"])
    if repo_labels is None:
        return [("V7", "-", "could not read the repo vocabulary")]
    present = set(repo_labels.split("\n")) if repo_labels else set()
    for name in labels.vocab_names():
        if name not in present:
            out.append(("V7", "-", f"label '{name}' is missing from the repo"))

    listed_open = gh.list_json(state="open", fields="number")
    listed_plan = gh.list_json(labels="agent:plan", fields="number")
    listed_build = gh.list_json(labels="agent:build", fields="number")
    if listed_open is None or listed_plan is None or listed_build is None:
        gh.envfail("could not list the issues")
    open_numbers = [i["number"] for i in listed_open]
    at_plan = [i["number"] for i in listed_plan]
    at_build = [i["number"] for i in listed_build]
    all_issues = _issues()
    if all_issues is None:
        gh.envfail("could not list the issues")

    for issue in all_issues:
        n = issue["number"]
        state = issue.get("state")
        names = _names(issue)
        label_text = " ".join(names)
        queue_count = sum(1 for x in names if labels.is_queue(x))
        kind_count = sum(1 for x in names if x.startswith("kind:"))
        priority_count = sum(1 for x in names if labels.is_priority(x))

        if state == "OPEN":
            if labels.has_label(label_text, "kind:intent"):
                if queue_count:
                    out.append(("V1", n, f"epic carries a queue label ({label_text})"))
            elif queue_count != 1:
                out.append(("V1", n, f"open with {queue_count} queue labels ({label_text})"))
        else:
            if queue_count:
                out.append(("V2", n, f"closed but still queued ({label_text})"))

        if kind_count > 1:
            out.append(("V6", n, f"{kind_count} kind labels ({label_text})"))

        if priority_count > 1:
            out.append(("V14", n, f"{priority_count} priority labels ({label_text})"))

        # Queued work needs a kind. A parked item waits for a human to decide what it is,
        # and an epic is a container rather than a queue item.
        if state == "OPEN" and any(x.startswith("agent:") for x in names):
            if not labels.has_label(label_text, "kind:intent") and not labels.kind_in(label_text):
                out.append(("V12", n, "queued with no kind label"))
            # Priority orders the frontier. It is reported rather than gated: a missing
            # value costs a wrong order, not a broken artefact.
            if not labels.has_label(label_text, "kind:intent") and not labels.priority_in(label_text):
                out.append(("V14", n, "queued with no priority label"))

        for name in names:
            if labels.is_vocab(name):
                continue
            if not labels.is_allowed(name):
                out.append(("V8", n, f"label '{name}' is outside the vocabulary"))

        if state == "OPEN" and labels.has_label(label_text, "agent:plan"):
            if not artefacts.spec_path_for(n):
                out.append(("V3", n, f"agent:plan but no spec file names issue {n}"))
        if state == "OPEN" and labels.has_label(label_text, "agent:build"):
            directory = artefacts.plan_dir_for(n)
            if not directory:
                out.append(("V4", n, f"agent:build but no plan directory names issue {n}"))
            elif not artefacts.seal_ok(directory):
                out.append(("V4", n, f"agent:build but the seal does not verify in {directory}"))
        if state == "OPEN" and labels.has_label(label_text, "agent:spec"):
            body = gh.out(["issue", "view", str(n), "--json", "body", "--jq", ".body"])
            if body is None:
                gh.envfail(f"could not read the body of #{n}")
            if not gates._has_heading_text(body, ["Outcome", "Boundary"]):
                if gates.comment_count(n, gates.TRIAGE_MARK) == 0:
                    out.append(("V9", n, "agent:spec but no Outcome/Boundary and no triage marker"))

    for issue, path, status in artefacts.spec_index():
        if status != "ready":
            continue
        if int(issue) not in open_numbers:
            continue
        if int(issue) in at_plan or int(issue) in at_build:
            continue
        out.append(("V5", issue, f"spec {path} is ready but the issue is at neither agent:plan nor agent:build"))

    for issue, path, status in artefacts.spec_index():
        if status != "ready":
            continue
        if int(issue) not in open_numbers:
            continue
        if gates.gate_failed(path):
            out.append(
                (
                    "V11",
                    issue,
                    f"spec says status: ready but records 'gate: {artefacts.frontmatter_field(path, 'gate')}': {path}",
                )
            )

    for path, status in artefacts.unpublished_specs():
        if status != "ready":
            continue
        out.append(("V13", "-", f"ready but unpublished ({path})"))

    inbox = artefacts.inbox_dir()
    if os.path.isdir(inbox):
        for name in sorted(os.listdir(inbox)):
            if not name.endswith(".md"):
                continue
            path = os.path.join(inbox, name)
            if artefacts.frontmatter_field(path, "issue"):
                continue
            out.append(("V10", "-", f"captured but not promoted: {path}"))

    return out


def cmd_verify(args, dry):
    as_json = "--json" in args
    gh.need_gh()
    found = findings()
    finding_count = len(found)
    for rule, issue, detail in found:
        if as_json:
            print(
                '{{"rule":"{}","issue":"{}","detail":"{}"}}'.format(rule, issue, detail)
            )
        else:
            print(f"{rule} #{issue} {detail}")
    if not finding_count:
        if not as_json:
            print("clean: no drift")
        return 0
    if not as_json:
        print(f"\n{finding_count} finding(s). Run: work-queue reconcile")
    return 3


def cmd_reconcile(args, dry):
    gh.need_gh()
    labels.ensure_labels(dry)

    all_issues = _issues()
    if all_issues is None:
        gh.envfail("could not list the issues")

    for issue in all_issues:
        n = issue["number"]
        state = issue.get("state")
        names = _names(issue)
        label_text = " ".join(names)
        queue_count = sum(1 for x in names if labels.is_queue(x))
        kind_count = sum(1 for x in names if x.startswith("kind:"))

        if state != "OPEN":
            if queue_count:
                for name in names:
                    if labels.is_queue(name):
                        labels.remove_label(n, name, dry)
                print(f"#{n} closed: queue label removed")
            continue

        if labels.has_label(label_text, "kind:intent"):
            if queue_count:
                for name in names:
                    if labels.is_queue(name):
                        labels.remove_label(n, name, dry)
                print(f"#{n} epic: queue label removed")
        elif queue_count == 0:
            gh.ghm(
                ["issue", "comment", str(n), "--body", "Reconciled: no queue label found. Routed to human:triage."],
                dry,
            )
            labels.apply_queue_label(n, "human:triage", dry)
        elif queue_count > 1:
            gh.ghm(
                [
                    "issue",
                    "comment",
                    str(n),
                    "--body",
                    f"Reconciled: {queue_count} queue labels ({label_text}). A human decides which one is true.",
                ],
                dry,
            )
            labels.apply_queue_label(n, "human:triage", dry)
        elif labels.has_label(label_text, "agent:plan") and not artefacts.spec_path_for(n):
            gh.ghm(
                ["issue", "comment", str(n), "--body", f"Reconciled: agent:plan but no spec file names issue {n}."],
                dry,
            )
            labels.apply_queue_label(n, "human:triage", dry)
        elif labels.has_label(label_text, "agent:spec"):
            body = gh.out(["issue", "view", str(n), "--json", "body", "--jq", ".body"])
            if body is None:
                gh.envfail(f"could not read the body of #{n}")
            if not gates._has_heading_text(body, ["Outcome", "Boundary"]):
                if gates.comment_count(n, gates.TRIAGE_MARK) == 0:
                    gh.ghm(
                        [
                            "issue",
                            "comment",
                            str(n),
                            "--body",
                            "Reconciled: agent:spec but no Outcome/Boundary section and no triage marker.",
                        ],
                        dry,
                    )
                    labels.apply_queue_label(n, "human:triage", dry)
        elif labels.has_label(label_text, "agent:build"):
            directory = artefacts.plan_dir_for(n)
            if not directory or not artefacts.seal_ok(directory):
                gh.ghm(
                    [
                        "issue",
                        "comment",
                        str(n),
                        "--body",
                        f"Reconciled: agent:build but no verified plan for issue {n}.",
                    ],
                    dry,
                )
                labels.apply_queue_label(n, "human:triage", dry)

        if kind_count > 1:
            for name in names:
                if name.startswith("kind:") and name != "kind:intent":
                    labels.remove_label(n, name, dry)
            print(f"#{n}: extra kind label removed")

    listed_open = gh.list_json(state="open", fields="number")
    listed_plan = gh.list_json(labels="agent:plan", fields="number")
    listed_build = gh.list_json(labels="agent:build", fields="number")
    if listed_open is None or listed_plan is None or listed_build is None:
        gh.envfail("could not list the issues")
    open_numbers = {i["number"] for i in listed_open}
    at_plan = {i["number"] for i in listed_plan}
    at_build = {i["number"] for i in listed_build}
    for issue, path, status in artefacts.spec_index():
        if status != "ready":
            continue
        if int(issue) not in open_numbers:
            continue
        if int(issue) in at_plan or int(issue) in at_build:
            continue
        if gates.gate_failed(path):
            print(f"#{issue}: spec records a failed gate, leaving it where it is ({path})")
            continue
        print(f"#{issue}: spec is ready, moving it to agent:plan")
        labels.apply_queue_label(issue, "agent:plan", dry)

    for path, status in artefacts.unpublished_specs():
        if status != "ready":
            continue
        print(f"ready but unpublished: {path}")
        print(f"  publish it: work-queue publish-spec --spec {path} --new --kind <kind>")

    print("reconcile done")
    return 0
