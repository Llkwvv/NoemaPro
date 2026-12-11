"""Read-only advisory scheduling projection, never an admission gate."""
import json
import sys


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def fields(obj, required, optional=()):
    require(isinstance(obj, dict), "expected object")
    require(set(required) <= set(obj) <= set(required) | set(optional),
            "missing or unknown fields")


def assess(snapshot):
    """Validate projection and suggest next work; never authenticate evidence."""
    fields(snapshot, ("schema", "objective", "tasks"), ("stop",))
    require(type(snapshot["schema"]) is int and snapshot["schema"] == 1,
            "unsupported schema")
    require(nonblank(snapshot["objective"]), "objective required")
    rows = snapshot["tasks"]
    require(isinstance(rows, list) and bool(rows), "nonempty tasks required")
    by_id = {}
    for row in rows:
        fields(row, ("id", "depends_on", "state"), ("evidence", "blocker"))
        key = row["id"]
        require(nonblank(key) and key == key.strip() and key not in by_id,
                "blank, noncanonical or duplicate task id")
        deps = row["depends_on"]
        require(isinstance(deps, list) and all(nonblank(d) for d in deps)
                and len(set(deps)) == len(deps), "invalid dependency list")
        state = row["state"]
        require(isinstance(state, str) and state in ("pending", "done", "blocked"),
                "invalid task state")
        if state == "done":
            require(nonblank(row.get("evidence")) and "blocker" not in row,
                    "done task needs evidence and no blocker")
        elif state == "blocked":
            block = row.get("blocker")
            fields(block, ("kind", "evidence", "resume"))
            require(block["kind"] in ("decision", "approval", "external")
                    and nonblank(block["evidence"]) and nonblank(block["resume"]),
                    "blocker requires legal kind, evidence and resume condition")
            require("evidence" not in row, "completion evidence on blocked task")
        else:
            require("blocker" not in row and "evidence" not in row,
                    "pending task cannot assert blocker/completion")
        by_id[key] = row
    for key, row in by_id.items():
        require(all(d in by_id and d != key for d in row["depends_on"]),
                "unknown or self dependency")
        if row["state"] == "done":
            require(all(by_id[d]["state"] == "done" for d in row["depends_on"]),
                    "done task has incomplete dependency")
    # Iterative topological validation: handles long chains.
    remaining = {key: len(row["depends_on"]) for key, row in by_id.items()}
    followers = {key: [] for key in by_id}
    for key, row in by_id.items():
        for dep in row["depends_on"]:
            followers[dep].append(key)
    queue = [key for key, count in remaining.items() if not count]
    seen = 0
    while queue:
        key = queue.pop()
        seen += 1
        for follower in followers[key]:
            remaining[follower] -= 1
            if not remaining[follower]:
                queue.append(follower)
    require(seen == len(by_id), "cyclic dependencies")
    ready, waiting, blocked, done = [], [], [], []
    for key, row in by_id.items():
        deps = [d for d in row["depends_on"] if by_id[d]["state"] != "done"]
        if row["state"] == "done":
            done.append(key)
        elif row["state"] == "blocked":
            blocked.append({"id": key, **row["blocker"]})
        elif deps:
            waiting.append({"id": key, "depends_on": deps})
        else:
            ready.append(key)
    if "stop" in snapshot:
        stop = snapshot["stop"]
        fields(stop, ("kind", "evidence", "handoff"))
        require(stop["kind"] in ("pause", "interrupted")
                and nonblank(stop["evidence"]) and nonblank(stop["handoff"]),
                "stop requires explicit pause/interruption and handoff")
        status = "PAUSED" if stop["kind"] == "pause" else "INTERRUPTED"
    elif ready:
        status = "CONTINUE"
    elif blocked:
        status = "WAIT"
    else:
        status = "CHECK_EXIT"
    result = {"status": status, "objective": snapshot["objective"],
              "ready": ready, "waiting": waiting, "blocked": blocked,
              "done": done, "advisory_only": True}
    if "stop" in snapshot:
        result["stop"] = snapshot["stop"]
    return result


def assess_exit(envelope):
    """Compare a current projection to a previously recorded goal baseline.

    This is a procedural exit check, not authentication or host enforcement.
    New necessary tasks may be added; old task identities and their original
    dependencies must remain. Invalidated completion may return to pending.
    """
    fields(envelope, ("baseline", "current", "requested"))
    baseline, current = envelope["baseline"], envelope["current"]
    requested = envelope["requested"]
    require(requested in ("review", "wait", "pause", "interrupted"),
            "unknown exit request")
    before, result = assess(baseline), assess(current)
    require("stop" not in baseline, "baseline must describe the goal, not a stop")
    require(before["objective"] == result["objective"], "objective changed")
    old = {row["id"]: row for row in baseline["tasks"]}
    now = {row["id"]: row for row in current["tasks"]}
    require(set(old) <= set(now), "baseline task removed")
    for key, row in old.items():
        require(set(row["depends_on"]) <= set(now[key]["depends_on"]),
                "baseline dependency removed: " + key)
    expected = {"review": "CHECK_EXIT", "wait": "WAIT", "pause": "PAUSED",
                "interrupted": "INTERRUPTED"}[requested]
    accepted = result["status"] == expected
    result.update({"requested": requested, "exit_check": "MATCH" if accepted else "DENIED",
                   "baseline_task_count": len(old), "current_task_count": len(now),
                   "added_tasks": sorted(set(now) - set(old)),
                   "invalidated_tasks": sorted(key for key, row in old.items()
                       if row["state"] == "done" and now[key]["state"] != "done"),
                   "host_enforced": False})
    return result


def assess_report(envelope, *, final=False):
    """Check report/projection consistency, not real execution or permission."""
    fields(envelope, ("baseline", "current", "report"))
    report = envelope["report"]
    fields(report, ("state", "user_action", "next", "reason"),
           ("run_ref", "blocker_id", "delivery", "run_kind", "run_tasks"))
    delivery = report.get("delivery")
    require(delivery is None or delivery in ("progress", "final"), "unknown report delivery")
    if final:
        require(delivery == "final", "final-report-check requires final delivery")
    state, action = report["state"], report["user_action"]
    require(state in ("running", "interrupted", "waiting", "paused", "candidate"),
            "unknown report state")
    require(action in ("none", "resume", "switch", "decision", "approval", "resolve", "review"),
            "unknown user action")
    step = report["next"]
    fields(step, ("owner", "instruction", "entry"))
    require(step["owner"] in ("agent", "user", "external", "none")
            and nonblank(step["instruction"]) and nonblank(step["entry"])
            and nonblank(report["reason"]), "next action and actual reason required")
    require((action == "none") == (step["owner"] != "user"),
            "user action and next owner conflict")
    require(("run_ref" in report) == (state == "running"),
            "only running report needs run reference")
    if state == "running":
        require(nonblank(report["run_ref"]), "running needs actual run reference")
    run_kind = report.get("run_kind")
    require(run_kind is None or (state == "running" and run_kind in ("current_turn", "external_task")),
            "run kind requires running state")
    if state == "running" and delivery is not None:
        require(run_kind is not None, "explicit running report requires run kind")
    if "run_tasks" in report:
        tasks = report["run_tasks"]
        require(state == "running" and run_kind == "external_task" and
                isinstance(tasks, list) and bool(tasks) and all(nonblank(t) for t in tasks) and
                len(tasks) == len(set(tasks)), "run_tasks needs unique task ids and external running state")
    require("blocker_id" not in report or state == "waiting",
            "blocker reference only for waiting")
    requested = {"running": "review", "interrupted": "interrupted",
                 "waiting": "wait", "paused": "pause", "candidate": "review"}[state]
    result = assess_exit({"baseline": envelope["baseline"],
                          "current": envelope["current"], "requested": requested})
    issues = []
    if state == "running":
        # The current execution is not exiting; assess_exit still checks baseline integrity.
        if result["status"] not in ("CONTINUE", "WAIT", "CHECK_EXIT"):
            issues.append("stopped projection cannot be reported as running")
        if action != "none" or step["owner"] not in ("agent", "external"):
            issues.append("active execution must not require duplicate user start")
    elif result["exit_check"] != "MATCH":
        issues.append("report conflicts with complete goal exit projection")
    if delivery == "final" and state == "running":
        if run_kind != "external_task":
            issues.append("final reply cannot end a running current-turn task; continue or report actual interruption")
        if result["status"] != "CONTINUE":
            issues.append("external handoff requires ready work; waiting/completed projection needs its real status")
        if set(report.get("run_tasks", [])) != set(result["ready"]):
            issues.append("external final handoff must cover every ready task; continue independent unassigned work")
    if state == "interrupted":
        if result["ready"] and (action not in ("resume", "switch") or step["owner"] != "user"):
            issues.append("interrupted ready work needs executable user resume or switch")
        if action == "none" and (step["owner"] != "external" or not result["blocked"]):
            issues.append("idle interrupted execution needs an explicit restart or real external trigger")
    elif state == "waiting":
        blockers = {b["id"]: b for b in result["blocked"]}
        key = report.get("blocker_id")
        require(nonblank(key) and key in blockers, "waiting needs actual blocker reference")
        kind = blockers[key]["kind"]
        if action != "none" and action != {"decision": "decision", "approval": "approval", "external": "resolve"}[kind]:
            issues.append("action does not match actual blocker")
        if action == "none" and step["owner"] != "external":
            issues.append("waiting without user action needs an actual external owner")
    elif state == "paused":
        if action != "none" or step["owner"] != "none":
            issues.append("explicit pause must not demand immediate restart")
    elif state == "candidate":
        if action not in ("none", "review", "approval") or (action == "none" and step["owner"] != "none"):
            issues.append("candidate report needs actual review or handoff action")
    # Do not expose the internal review exit request as an actual exit decision for running.
    return {"status": result["status"], "report_state": state,
            "report_check": "DENIED" if issues else "MATCH", "issues": issues,
            "ready": result["ready"], "blocked": result["blocked"],
            "advisory_only": True, "host_enforced": False}


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def main():
    try:
        args = sys.argv[1:]
        require(args in ([], ["--exit-check"], ["--report-check"], ["--final-report-check"]), "unknown arguments")
        payload = json.load(sys.stdin, object_pairs_hook=unique_pairs)
        result = (assess_report(payload, final=args == ["--final-report-check"])
                  if args in (["--report-check"], ["--final-report-check"]) else
                  assess_exit(payload) if args else assess(payload))
    except (ValueError, TypeError, UnicodeError, RecursionError) as exc:
        print(json.dumps({"status": "INVALID", "error": str(exc),
                          "advisory_only": True}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 3 if "DENIED" in (result.get("exit_check"), result.get("report_check")) else 0


if __name__ == "__main__":
    sys.exit(main())
