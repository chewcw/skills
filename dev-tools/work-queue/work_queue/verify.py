"""The drift rules and their repairs.

`verify` names what is wrong; `reconcile` repairs what can be repaired without a
human deciding anything. A missing kind is deliberately not repairable: guessing what
the work is would be worse than reporting the gap.
"""

import os

from . import artefacts, commands, errors, gates, labels, tracker


def _issues():
    return tracker.get().list_issues(state="all")


def _snapshot():
    """One listing per run: every rule derives its rows from this."""
    all_issues = _issues()
    if all_issues is None:
        errors.envfail("could not list the issues")
    return all_issues


def _open_numbers(all_issues):
    return [i["number"] for i in all_issues if i["state"] == "open"]


def _at_label(all_issues, label):
    return [i["number"] for i in all_issues if i["state"] == "open" and label in _names(i)]


def _names(issue):
    return list(issue["labels"])


def findings():
    """(rule, issue or '-', detail) for every drift, in a stable order."""
    out = []
    vocab = tracker.get().label_names()
    if vocab is None:
        return [("V7", "-", "could not read the repo vocabulary")]
    present = set(vocab)
    for name in labels.vocab_names():
        if name not in present:
            out.append(("V7", "-", f"label '{name}' is missing from the repo"))

    all_issues = _snapshot()
    open_numbers = _open_numbers(all_issues)
    at_plan = _at_label(all_issues, "agent:plan")
    at_build = _at_label(all_issues, "agent:build")
    at_approve = _at_label(all_issues, "human:approve")

    for issue in all_issues:
        n = issue["number"]
        state = issue.get("state")
        names = _names(issue)
        label_text = " ".join(names)
        queue_count = sum(1 for x in names if labels.is_queue(x))
        kind_count = sum(1 for x in names if x.startswith("kind:"))
        priority_count = sum(1 for x in names if labels.is_priority(x))

        if state == "open":
            if labels.has_label(label_text, labels.CONTAINER_KIND):
                if queue_count:
                    out.append(("V1", n, f"epic carries a queue label ({label_text})"))
            elif queue_count != 1:
                out.append(("V1", n, f"open with {queue_count} queue labels ({label_text})"))
        else:
            if queue_count:
                out.append(("V2", n, f"closed but still queued ({label_text})"))

        if kind_count > 1:
            out.append(("V6", n, f"{kind_count} kind labels ({label_text})"))

        if state == "open" and labels.has_label(label_text, labels.OLD_CONTAINER_KIND):
            out.append(("V18", n, f"parent on the old kind {labels.OLD_CONTAINER_KIND}; a human retags it with: work-queue kind --issue {n} --to {labels.CONTAINER_KIND}"))

        if priority_count > 1:
            out.append(("V14", n, f"{priority_count} priority labels ({label_text})"))

        # Queued work needs a kind. A parked item waits for a human to decide what it is,
        # and an epic is a container rather than a queue item.
        if state == "open" and any(x.startswith("agent:") for x in names):
            if not labels.has_label(label_text, labels.CONTAINER_KIND) and not labels.kind_in(label_text):
                out.append(("V12", n, "queued with no kind label"))
            # Priority orders the frontier. It is reported rather than gated: a missing
            # value costs a wrong order, not a broken artefact.
            if not labels.has_label(label_text, labels.CONTAINER_KIND) and not labels.priority_in(label_text):
                out.append(("V14", n, "queued with no priority label"))

        for name in names:
            if labels.is_vocab(name):
                continue
            if not labels.is_allowed(name):
                out.append(("V8", n, f"label '{name}' is outside the vocabulary"))

        if state == "open" and labels.has_label(label_text, "agent:plan"):
            if not artefacts.spec_path_for(n):
                out.append(("V3", n, f"agent:plan but no spec file names issue {n}"))
        if state == "open" and labels.has_label(label_text, "agent:build"):
            directory = artefacts.plan_dir_for(n)
            if not directory:
                out.append(("V4", n, f"agent:build but no plan directory names issue {n}"))
            elif not artefacts.seal_ok(directory):
                out.append(("V4", n, f"agent:build but the seal does not verify in {directory}"))
        if state == "open" and labels.has_label(label_text, "agent:spec"):
            issue = tracker.get().get_issue(n)
            if issue is None:
                errors.envfail(f"could not read the body of #{n}")
            body = issue["body"]
            if not gates._has_heading_text(body, ["Outcome", "Boundary"]):
                if gates.comment_count(n, gates.TRIAGE_MARK) == 0:
                    out.append(("V9", n, "agent:spec but no Outcome/Boundary and no triage marker"))

    for issue in all_issues:
        n = issue["number"]
        state = issue.get("state")
        if state != "open" or not issue["assignees"]:
            continue
        bodies = tracker.get().comment_bodies(n)
        if bodies is None:
            errors.envfail(f"could not read the comments on #{n}")
        body = commands.newest_claim_body(bodies)
        if not body:
            continue
        started = labels.claim_started(body)
        age = labels.claim_age_hours(started)
        ttl = labels.claim_ttl_hours()
        if age is None or not age > ttl:
            continue
        first = body.split("\n")[0]
        login = first[len("claim: "):].strip() if first.startswith("claim: ") else ""
        rung = ""
        for line in body.split("\n"):
            if line.startswith("- work: "):
                rung = line[len("- work: "):].strip()
                break
        out.append(("V17", n, f"claim by {login} at {rung} started {started}, older than {ttl:g}h"))

    for issue, path, status in artefacts.spec_index():
        if status != "ready":
            continue
        if int(issue) not in open_numbers:
            continue
        if int(issue) in at_plan or int(issue) in at_build or int(issue) in at_approve:
            continue
        out.append(("V5", issue, f"spec {path} is ready but the issue is at neither human:approve, agent:plan nor agent:build"))

    for issue, path, status in artefacts.spec_index():
        if status != "ready":
            continue
        if int(issue) not in open_numbers:
            continue
        if int(issue) not in at_plan and int(issue) not in at_build:
            continue
        if not gates.gate_passed(path):
            continue
        if not commands.approval_state(path, int(issue))[0]:
            out.append(("V19", issue, f"spec {path} is ready at agent:plan or agent:build with no valid approval"))

    label_text_by_number = {i["number"]: " ".join(_names(i)) for i in all_issues}
    for issue, path, status in artefacts.spec_index():
        if status != "ready":
            continue
        if int(issue) not in open_numbers:
            continue
        if int(issue) not in at_plan and int(issue) not in at_build:
            continue
        if not gates.gate_passed(path):
            continue
        field = artefacts.frontmatter_field(path, "approved")
        if commands.approval_state(path, int(issue))[0]:
            marker_login = commands.approval_login(int(issue))
            if not field:
                out.append(("V20", issue, f"spec {path} has a valid approval by {marker_login} but no approved field; fix: work-queue approve-spec --issue {issue} --spec {artefacts.display_artefact(path)}"))
            elif marker_login and field != marker_login:
                out.append(("V20", issue, f"spec {path} approved field names {field} but the tracker approval names {marker_login}; fix: work-queue approve-spec --issue {issue} --spec {artefacts.display_artefact(path)}"))
        elif field:
            snapshot_labels = label_text_by_number.get(int(issue), "")
            can_reconcile = (
                int(issue) not in at_build
                and not gates.open_blockers(int(issue))
                and labels.kind_in(snapshot_labels)
                and labels.priority_in(snapshot_labels)
            )
            fix = "work-queue reconcile" if can_reconcile else f"remove the approved field from {artefacts.display_artefact(path)} by hand"
            out.append(("V20", issue, f"spec {path} approved field names {field} but tracker approval is missing or invalid; fix: {fix}"))

    for issue, path, status in artefacts.spec_index():
        if status != "ready":
            continue
        if int(issue) not in open_numbers:
            continue
        if not gates.gate_passed(path):
            recorded = artefacts.frontmatter_field(path, "gate")
            if recorded.startswith("failed"):
                message = f"spec says status: ready but records 'gate: {recorded}': {path}"
            else:
                message = f"spec says status: ready but has no gate verdict: {path}"
            out.append(("V11", issue, message))

    for path, status in artefacts.unpublished_specs():
        if status != "ready":
            continue
        out.append(("V13", "-", f"ready but unpublished ({path})"))

    inbox = artefacts.resolved("inbox", ".ai/inbox")
    if os.path.isdir(inbox):
        for name in sorted(os.listdir(inbox)):
            if not name.endswith(".md"):
                continue
            path = os.path.join(inbox, name)
            if artefacts.frontmatter_field(path, "issue"):
                continue
            out.append(("V10", "-", f"captured but not promoted: {path}"))

    target = tracker.get().default_branch()
    for issue, path, status in artefacts.spec_index():
        if status != "ready":
            continue
        if int(issue) not in open_numbers:
            continue
        base = artefacts.frontmatter_field(path, "base")
        touches = artefacts.frontmatter_list(path, "touches")
        if not base or not touches:
            continue
        if not target:
            continue
        state, count, moved = artefacts.drift_over(base, touches, target)
        if state == "diverged":
            out.append(("V15", issue, f"spec {artefacts.display_artefact(path)} base {base} is not an ancestor of {target}"))
        elif state == "moved":
            shown = ", ".join(moved[:3])
            out.append(("V15", issue, f"spec {artefacts.display_artefact(path)} base moved in {count} commit(s): {shown}"))

    for issue, directory in artefacts.plan_index():
        if int(issue) not in open_numbers:
            continue
        index = os.path.join(directory, artefacts.resolved("plan_index", "00-index.md"))
        recorded = artefacts.frontmatter_field(index, "spec")
        if "@" not in recorded:
            continue
        plan_rev = recorded.rsplit("@", 1)[1].strip()
        if not plan_rev.isdigit():
            continue
        spec_path = artefacts.spec_path_for(int(issue))
        if not spec_path:
            continue
        spec_rev = artefacts.frontmatter_field(spec_path, "revision")
        if not spec_rev.isdigit():
            continue
        if int(plan_rev) < int(spec_rev):
            out.append(("V16", issue, f"plan {artefacts.display_artefact(directory)} was written from spec revision {plan_rev}, spec is at revision {spec_rev}"))

    return out


def cmd_verify(args, dry):
    tracker.get().preflight()
    as_json = "--json" in args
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


def _repair_lost_artefact(n, label_text, dry):
    """Recover a lost spec and re-route the issue by rung.

    Returns the label the item lands on: the label applied, or the label left
    in place when the item already sits on it.
    """
    spec_path = artefacts.spec_path_for(n)
    if spec_path:
        # A spec file already names the issue: the artefact is not lost, only
        # its rung is broken. Use that file and skip recovery.
        path, status = spec_path, artefacts.frontmatter_field(spec_path, "status") or "unknown"
    else:
        path, status = commands.recover_to_file(n, dry=dry)
        if not path:
            message = f"Reconciled: no spec text on #{n} to recover. A human decides the next step."
            tracker.get().post_comment(n, message, dry)
            print(message)
            if not labels.has_label(label_text, "human:triage"):
                labels.apply_queue_label(n, "human:triage", dry)
            return "human:triage"

    # The kind and priority guard runs before any agent rung is applied, including
    # agent:spec. Reconcile never invents either value.
    if not labels.kind_in(label_text) or not labels.priority_in(label_text):
        message = f"Reconciled: #{n} needs a kind and a priority before it can hold an agent rung."
        tracker.get().post_comment(n, message, dry)
        print(message)
        if not labels.has_label(label_text, "human:triage"):
            labels.apply_queue_label(n, "human:triage", dry)
        return "human:triage"

    blockers = gates.open_blockers(int(n))
    if blockers:
        names = ", ".join(f"#{b}" for b in blockers)
        message = (
            f"Reconciled: #{n} is blocked by open work: {names}. "
            "The item cannot enter the agent rung while blocked; routed to human:triage."
        )
        tracker.get().post_comment(n, message, dry)
        print(message)
        if not labels.has_label(label_text, "human:triage"):
            labels.apply_queue_label(n, "human:triage", dry)
        return "human:triage"

    if status == "draft":
        message = (
            f"Reconciled: spec recovered as a draft at {artefacts.display_artefact(path)}. "
            "The rung returns to agent:spec."
        )
        tracker.get().post_comment(n, message, dry)
        print(message)
        if not labels.has_label(label_text, "agent:spec"):
            labels.apply_queue_label(n, "agent:spec", dry)
        return "agent:spec"

    if labels.has_label(label_text, "agent:plan"):
        message = f"Reconciled: spec file recovered at {artefacts.display_artefact(path)}."
        tracker.get().post_comment(n, message, dry)
        print(message)
        return "agent:plan"

    if status == "ready" and not commands.approval_state(path, int(n))[0]:
        message = (
            f"Reconciled: the plan for #{n} is gone or does not verify, and "
            f"{artefacts.display_artefact(path)} has no valid human approval. "
            "Routed to human:approve."
        )
        tracker.get().post_comment(n, message, dry)
        print(message)
        if not labels.has_label(label_text, "human:approve"):
            labels.apply_queue_label(n, "human:approve", dry)
        return "human:approve"

    message = (
        f"Reconciled: the plan for #{n} is gone or does not verify. "
        f"Re-plan from {artefacts.display_artefact(path)}."
    )
    tracker.get().post_comment(n, message, dry)
    print(message)
    if not labels.has_label(label_text, "agent:plan"):
        labels.apply_queue_label(n, "agent:plan", dry)
    return "agent:plan"


def cmd_reconcile(args, dry):
    tracker.get().preflight()
    labels.ensure_labels(dry)

    all_issues = _snapshot()

    for issue in all_issues:
        n = issue["number"]
        state = issue.get("state")
        names = _names(issue)
        label_text = " ".join(names)
        queue_count = sum(1 for x in names if labels.is_queue(x))
        kind_count = sum(1 for x in names if x.startswith("kind:"))

        if state != "open":
            if queue_count:
                for name in names:
                    if labels.is_queue(name):
                        labels.remove_label(n, name, dry)
                print(f"#{n} closed: queue label removed")
            continue

        if labels.has_label(label_text, labels.CONTAINER_KIND):
            if queue_count:
                for name in names:
                    if labels.is_queue(name):
                        labels.remove_label(n, name, dry)
                print(f"#{n} epic: queue label removed")
        elif queue_count == 0:
            tracker.get().post_comment(n, "Reconciled: no queue label found. Routed to human:triage.", dry)
            labels.apply_queue_label(n, "human:triage", dry)
        elif queue_count > 1:
            tracker.get().post_comment(n, f"Reconciled: {queue_count} queue labels ({label_text}). A human decides which one is true.", dry)
            labels.apply_queue_label(n, "human:triage", dry)
        elif labels.has_label(label_text, "agent:plan") and not artefacts.spec_path_for(n):
            _repair_lost_artefact(n, label_text, dry)
        elif labels.has_label(label_text, "agent:spec"):
            issue = tracker.get().get_issue(n)
            if issue is None:
                errors.envfail(f"could not read the body of #{n}")
            body = issue["body"]
            if not gates._has_heading_text(body, ["Outcome", "Boundary"]):
                if gates.comment_count(n, gates.TRIAGE_MARK) == 0:
                    tracker.get().post_comment(n, "Reconciled: agent:spec but no Outcome/Boundary section and no triage marker.", dry)
                    labels.apply_queue_label(n, "human:triage", dry)
        elif labels.has_label(label_text, "agent:build"):
            directory = artefacts.plan_dir_for(n)
            if not directory or not artefacts.seal_ok(directory):
                _repair_lost_artefact(n, label_text, dry)

        if kind_count > 1:
            for name in names:
                if name.startswith("kind:") and name != labels.CONTAINER_KIND:
                    labels.remove_label(n, name, dry)
            print(f"#{n}: extra kind label removed")

    open_numbers = set(_open_numbers(all_issues))
    at_plan = set(_at_label(all_issues, "agent:plan"))
    at_build = set(_at_label(all_issues, "agent:build"))
    at_approve = set(_at_label(all_issues, "human:approve"))
    label_text_by_number = {issue["number"]: " ".join(_names(issue)) for issue in all_issues}
    for issue, path, status in artefacts.spec_index():
        if status != "ready":
            continue
        if int(issue) not in open_numbers:
            continue
        if int(issue) in at_build:
            continue
        if not gates.gate_passed(path):
            recorded = artefacts.frontmatter_field(path, "gate")
            if recorded.startswith("failed"):
                print(f"#{issue}: spec records a failed gate, leaving it where it is ({path})")
            else:
                print(f"#{issue}: spec has no gate verdict, leaving it where it is ({path})")
            continue
        blockers = gates.open_blockers(int(issue))
        if blockers:
            names = ", ".join(f"#{b}" for b in blockers)
            message = (
                f"Reconciled: #{issue} is blocked by open work: {names}. "
                "The item cannot enter the agent rung while blocked; routed to human:triage."
            )
            tracker.get().post_comment(issue, message, dry)
            print(message)
            labels.apply_queue_label(issue, "human:triage", dry)
            continue
        if commands.approval_state(path, int(issue))[0]:
            if int(issue) not in at_plan:
                labels.apply_queue_label(issue, "agent:plan", dry)
            continue
        if int(issue) in at_approve:
            continue
        snapshot_labels = label_text_by_number.get(int(issue), "")
        if not labels.kind_in(snapshot_labels) or not labels.priority_in(snapshot_labels):
            continue
        if not dry and artefacts.frontmatter_field(path, "approved"):
            try:
                artefacts.set_frontmatter_fields(path, {"approved": None})
            except (OSError, ValueError) as e:
                errors.drift(f"could not clear the approved field in {path}: {e}; retry: work-queue reconcile")
            if artefacts.frontmatter_field(path, "approved"):
                errors.drift(f"approved field still in {path}; retry: work-queue reconcile")
        message = (
            f"Reconciled: #{issue} has a ready spec at {artefacts.display_artefact(path)} "
            "with no valid human approval. Routed to human:approve."
        )
        tracker.get().post_comment(issue, message, dry)
        print(message)
        labels.apply_queue_label(issue, "human:approve", dry)

    for path, status in artefacts.unpublished_specs():
        if status != "ready":
            continue
        print(f"ready but unpublished: {path}")
        print(f"  publish it: work-queue publish-spec --spec {path} --new --kind <kind>")

    print("reconcile done")
    return 0
