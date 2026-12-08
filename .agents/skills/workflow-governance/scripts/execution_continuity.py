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


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def main():
    try:
        result = assess(json.load(sys.stdin, object_pairs_hook=unique_pairs))
    except (ValueError, TypeError, UnicodeError, RecursionError) as exc:
        print(json.dumps({"status": "INVALID", "error": str(exc),
                          "advisory_only": True}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
