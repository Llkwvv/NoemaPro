"""Host-neutral observation checks. Advisory only; never authenticate a caller,
grant authorization, verify signatures, or substitute for protected CI."""
import base64
import hashlib
import json
import re
import subprocess

from execution_continuity import require, nonblank, unique_pairs
from repository_gate import canonical, protected, within
from governance_observation import candidate

SHA = re.compile(r"[0-9a-f]{40}\Z")
RULES = re.compile(r"[0-9a-f]{64}\Z")
CAPS = {"authority_read", "github_read", "github_write", "git_objects",
        "workspace_read", "workspace_write", "artifact_materialize", "isolated_write",
        "script_execute", "generator", "build_test", "browser_visual",
        "database", "trusted_check_read", "dispatch"}
LOCATIONS = {"central_local", "project_local", "central_remote", "project_remote"}
STATES = {"verified", "unavailable", "unknown"}


def oid(value):
    return isinstance(value, str) and SHA.fullmatch(value) and value != "0" * 40


def git_hash(kind, data):
    return hashlib.sha1(kind.encode() + b" " + str(len(data)).encode() + b"\0" + data).hexdigest()


def path_parts(path):
    require(isinstance(path, str) and path and "\\" not in path and "\0" not in path,
            "invalid Git path")
    parts = path.split("/")
    require(all(p not in ("", ".", "..") for p in parts), "invalid Git path")
    return parts


def tree_hash(entries):
    # Git sorts directories as if a slash followed their name.
    ordered = sorted(entries, key=lambda row: row[0].encode() + (b"/" if row[1] == "40000" else b""))
    require(len({row[0] for row in ordered}) == len(ordered), "duplicate tree entry")
    return git_hash("tree", b"".join(mode.encode() + b" " + name.encode() + b"\0" + bytes.fromhex(sha)
                                    for name, mode, sha in ordered))


def observed_blob(row):
    require(isinstance(row, dict) and nonblank(row.get("read_ref")) and oid(row.get("sha")),
            "actual blob read reference required")
    raw = base64.b64decode(row["content_b64"], validate=True)
    require(git_hash("blob", raw) == row["sha"], "observed blob hash mismatch")
    return raw


def loaded_tree(files):
    require(isinstance(files, dict) and "SKILL.md" in files, "complete Skill inventory required")
    directories = {}
    for path, row in files.items():
        parts = path_parts(path)
        require(row.get("mode") in ("100644", "100755"), "unsupported Skill file mode")
        observed_blob(row)
        directories.setdefault(tuple(parts[:-1]), []).append((parts[-1], row["mode"], row["sha"]))
        for depth in range(len(parts) - 1):
            directories.setdefault(tuple(parts[:depth]), [])
    for directory in sorted(directories, key=len, reverse=True):
        digest = tree_hash(directories[directory])
        if directory:
            directories[directory[:-1]].append((directory[-1], "40000", digest))
    return tree_hash(directories[()])


def tree_entries(trees, sha):
    require(oid(sha) and sha in trees, "missing actual Git tree observation")
    rows = trees[sha]
    require(isinstance(rows, dict), "invalid Git tree observation")
    entries = []
    for name, row in rows.items():
        require(len(path_parts(name)) == 1 and oid(row.get("sha")), "invalid tree entry")
        mode = row.get("mode")
        require(mode in ("040000", "40000", "100644", "100755", "120000", "160000"), "invalid Git mode")
        entries.append((name, "40000" if mode == "040000" else mode, row["sha"]))
    require(tree_hash(entries) == sha, "Git tree observation hash mismatch")
    return rows


def walk(trees, root, parts):
    sha = root
    for part in parts:
        row = tree_entries(trees, sha).get(part)
        require(row and row["mode"] in ("040000", "40000"), "missing observed directory")
        sha = row["sha"]
    return sha


def instruction_chain(trees, root, directories):
    effective = {}
    for parts in directories:
        sha = root
        for depth in range(len(parts) + 1):
            rows = tree_entries(trees, sha)
            prefix = parts[:depth]
            name = next((n for n in ("AGENTS.override.md", "AGENTS.md") if n in rows), None)
            if name:
                row = rows[name]
                require(row["mode"] in ("100644", "100755"), "linked or non-file AGENTS")
                effective["/".join(prefix + [name])] = row["sha"]
            if depth == len(parts):
                break
            entry = rows.get(parts[depth])
            if entry is None:
                # Planned new directory: existing ancestors still apply.
                break
            require(entry["mode"] in ("040000", "40000"), "linked or non-directory output ancestor")
            sha = entry["sha"]
    return effective


def project_agents(context, outputs=()):
    p = context["project"]
    trees = p["trees"]
    parts = [] if p["artifact_root"] == "." else path_parts(canonical(p["artifact_root"]))
    directories = [parts]
    for path in outputs:
        split = path_parts(canonical(path))
        require(split[:len(parts)] == parts and len(split) > len(parts), "output outside actual artifact root")
        directories.append(split[:-1])
        # A proposed output itself cannot be a symlink, gitlink or directory.
        for root in (p["base_root_tree"], p["root_tree"]):
            sha = root
            for part in split[:-1]:
                entry = tree_entries(trees, sha).get(part)
                if entry is None:
                    sha = None
                    break
                require(entry["mode"] in ("040000", "40000"), "unsafe output ancestor")
                sha = entry["sha"]
            if sha:
                entry = tree_entries(trees, sha).get(split[-1])
                require(not entry or entry["mode"] in ("100644", "100755"), "unsafe output entry")
    effective = instruction_chain(trees, p["root_tree"], directories)
    base = instruction_chain(trees, p["base_root_tree"], directories)
    require(effective and effective == base, "effective AGENTS changed from protected base")
    require(set(effective) <= set(p["agents"]), "effective AGENTS chain incomplete")
    for path, sha in effective.items():
        row = p["agents"][path]
        require(row.get("sha") == sha, "AGENTS not bound to actual candidate")
        observed_blob(row).decode("utf-8")
    return effective


def compatible_snapshot(commit, tree, current, compatibility):
    """Policy comes from authenticated current main, not a project lock or candidate."""
    if compatibility is None:
        require(commit == current, "central snapshot stale; no current compatibility policy")
        return
    require(compatibility.get("schema") == 1, "invalid central compatibility policy")
    require(commit not in compatibility["revoked_commits"] and tree not in compatibility["revoked_trees"],
            "central snapshot revoked")
    if commit != current:
        require(compatibility["approved"].get(commit) == tree, "central snapshot not explicitly compatible")


def snapshot(context, authority=None):
    require(context.get("schema") == 1 and nonblank(context.get("session_ref")),
            "actual host session observation required")
    c, p = context["central"], context["project"]
    candidate(p)
    require(all(oid(c.get(k)) for k in ("commit", "current_commit", "skills_tree", "root_tree")) and
            all(oid(p.get(k)) for k in ("current_base", "root_tree", "base_root_tree")), "pinned full Git identities required")
    require(isinstance(p.get("ruleset"), str) and RULES.fullmatch(p["ruleset"]), "protected rules fingerprint required")
    require(nonblank(c.get("source_ref")) and nonblank(p.get("source_ref")),
            "authenticated source observations required")
    locations = context["locations"]
    require(set(locations) == LOCATIONS and all(v in ("CURRENT", "STALE", "UNKNOWN") for v in locations.values()),
            "four-location audit status required")
    compatible_snapshot(c["commit"], c["skills_tree"], c["current_commit"],
                        authority["compatibility"] if authority is not None else None)
    require(p["base"] == p["current_base"], "project base stale")
    ci = c["ci"]
    require(ci.get("head_sha") == c["commit"] and ci.get("event") == "push" and
            ci.get("conclusion") == "success" and nonblank(ci.get("source_ref")),
            "actual central main push CI required")
    require(walk(c["trees"], c["root_tree"], ["skills"]) == c["skills_tree"],
            "central Skill tree not bound to commit observation")
    base_tree = walk(p["trees"], p["base_root_tree"], [".agents", "skills"])
    head_tree = walk(p["trees"], p["root_tree"], [".agents", "skills"])
    # Independent extra assets are preserved, never implicitly loaded or authorized.
    # A candidate cannot modify even unrelated managed or independent Skill files.
    require(base_tree == head_tree, "candidate changed protected Skill tree")
    if base_tree == c["skills_tree"]:
        project_entries = tree_entries(c["trees"], c["skills_tree"])
    else:
        project_entries = tree_entries(p["trees"], base_tree)
    return tree_entries(c["trees"], c["skills_tree"]), project_entries


def gh_json(path):
    return json.loads(subprocess.check_output(["gh", "api", "--hostname", "github.com", path],
                                               encoding="utf-8", timeout=60))


def read_provider_json(fetch, repo, commit, path):
    row = fetch(f"repos/{repo}/contents/{path}?ref={commit}")
    require(row.get("type") == "file" and row.get("encoding") == "base64", "provider file unavailable")
    raw = base64.b64decode(row["content"])
    require(git_hash("blob", raw) == row["sha"], "provider blob hash mismatch")
    return json.loads(raw, object_pairs_hook=unique_pairs)


def collect_authority(context, fetch=gh_json):
    """Read live authenticated provider identities once, not from the task JSON.
    This checks observable facts, not model attention or permission to sign/merge.
    The caller must run trusted code and use its actual authenticated provider."""
    c, p = context["central"], context["project"]
    candidate(p)
    require(oid(c.get("commit")) and oid(c.get("current_commit")), "full central commit identities required")
    central = "Llkwvv/FDE-SKILLS"
    current = fetch(f"repos/{central}/branches/main")["commit"]["sha"]
    require(current == c["current_commit"], "central main observation changed")
    pin = fetch(f"repos/{central}/git/commits/{c['commit']}")
    require(pin["sha"] == c["commit"] and pin["tree"]["sha"] == c["root_tree"], "central commit/tree mismatch")
    for commit in {current, c["commit"]}:
        runs = fetch(f"repos/{central}/actions/workflows/validate.yml/runs?head_sha={commit}&event=push&per_page=100")["workflow_runs"]
        require(any(r.get("head_sha") == commit and r.get("event") == "push" and
                    r.get("head_branch") == "main" and r.get("status") == "completed" and
                    r.get("conclusion") == "success" for r in runs), "verified central main push CI missing")
    contract = read_provider_json(fetch, central, current, "skills/workflow-governance/references/execution-contract.json")
    compatibility = contract.get("snapshot_compatibility")
    # Before 2.2 rollout, only current main can be used; no fabricated compatibility.
    compatible_snapshot(c["commit"], c["skills_tree"], current, compatibility)
    if c["commit"] != current:
        history = fetch(f"repos/{central}/compare/{c['commit']}...{current}")
        require(history.get("status") == "ahead" and history["merge_base_commit"]["sha"] == c["commit"],
                "compatible snapshot is not in actual main ancestry")
    repo = p["project_id"]
    branch = fetch(f"repos/{repo}/branches/main")
    require(branch["commit"]["sha"] == p["base"] == p["current_base"] and branch.get("protected") is True,
            "protected project main changed or not verified")
    for commit, root in ((p["base"], p["base_root_tree"]), (p["head"], p["root_tree"])):
        actual = fetch(f"repos/{repo}/git/commits/{commit}")
        require(actual["sha"] == commit and actual["tree"]["sha"] == root, "project commit/tree mismatch")
    state = read_provider_json(fetch, repo, p["base"], ".github/fde-stage-state.json")
    require(state.get("project_id") == repo and state.get("ruleset") == p["ruleset"] and
            state["policy"]["project_id"] == repo and state["policy"]["protected_ref"] == "refs/heads/main",
            "actual protected policy mismatch")
    changed = []
    if p["base"] != p["head"]:
        diff = fetch(f"repos/{repo}/compare/{p['base']}...{p['head']}")
        require(diff.get("status") == "ahead" and diff["merge_base_commit"]["sha"] == p["base"] and
                isinstance(diff.get("files"), list) and len(diff["files"]) < 300,
                "candidate diff missing, diverged or truncated")
        changed = [x["filename"] for x in diff["files"]]
        changed += [x["previous_filename"] for x in diff["files"] if x.get("previous_filename")]
    return {"compatibility": compatibility, "state": state, "changed_paths": changed}


def check_scope(authority, node, outputs, draft):
    state = authority["state"]
    policy = state["policy"]
    require(outputs or not draft, "draft requires explicit isolated output paths")
    plan = state.get("plan") or {}
    frozen = {plan.get("scope", {}).get("path")}
    for obj in plan.get("objectives", []):
        if obj["id"] in state["completed"]:
            frozen.update(x["path"] for x in obj["sources"])
            frozen.update(x["evidence"]["path"] for x in obj["criteria"].values())
    for path in outputs:
        canonical(path)
        require(not protected(path) and not any(within(path.casefold(), q.casefold()) for q in policy["protected_paths"])
                and path.casefold() not in {q.casefold() for q in frozen if q}, "protected or frozen output path")
        matches = [r for r in policy["routes"] if any(within(path, q) for q in r["roots"])]
        require(len(matches) == 1 and matches[0]["kind"] != "deny", "output route denied or unknown")
        if draft:
            require(matches[0]["kind"] == "authorized-current" and not matches[0]["objectives"] and
                    all(q not in state["topology"] for q in matches[0]["roots"]),
                    "draft output is not an independently authorized isolated route")
            require(path.lower().endswith(".md"), "draft adapter only permits document preparation")


def assess_node(context, node, row, artifact_root, *, authority=None, draft=False, cache=None):
    """Check one task, not the fleet. Caller must authenticate all observations.
    A MATCH is byte/identity consistency, not evidence of model attention or
    host-enforced loading. Protected policies remain authoritative."""
    try:
        cache = {} if cache is None else cache
        if "snapshot" not in cache:
            cache["snapshot"] = snapshot(context, authority)
        trees, project_entries = cache["snapshot"]
        p = context["project"]
        require(p["artifact_root"] == artifact_root, "artifact root differs from observed AGENTS")
        outputs = row.get("output_paths", [])
        require(isinstance(outputs, list) and len(set(outputs)) == len(outputs), "invalid task output paths")
        if authority is not None:
            if "write" in node["capabilities"]:
                require(outputs, "actual task output paths required")
            check_scope(authority, node, outputs, draft)
        elif draft:
            raise ValueError("draft requires authenticated protected policy observation")
        project_agents(context, outputs)
        load = context["loads"]
        require(context.get("loading") == "active-read", "only active-read observations supported here")
        extra = row.get("skill_dependencies", [])
        require(isinstance(extra, list) and all(isinstance(s, str) for s in extra), "invalid Skill dependencies")
        required = {node["skill"], "workflow-governance", *node.get("skill_dependencies", []), *extra}
        for skill in sorted(required):
            entry = trees.get(skill)
            require(entry and entry["mode"] in ("040000", "40000"), "unknown Skill: " + skill)
            if authority is not None and authority["compatibility"] is not None:
                revoked = authority["compatibility"].get("revoked_skill_trees", {}).get(skill, [])
                require(entry["sha"] not in revoked, "required Skill tree revoked: " + skill)
            require(project_entries.get(skill) == entry, "project locked Skill content mismatch: " + skill)
            receipt = load.get(skill, {})
            require(receipt.get("commit") == context["central"]["commit"] and
                    receipt.get("session_ref") == context["session_ref"] and nonblank(receipt.get("usage_ref")),
                    "Skill actual session read unverified: " + skill)
            if skill not in cache:
                require(loaded_tree(receipt["files"]) == entry["sha"], "Skill tree stale or incomplete: " + skill)
                cache[skill] = entry["sha"]
        if not draft:
            access = context.get("stage_access", {}).get(node["id"])
            require(isinstance(access, dict) and candidate(access) == candidate(p) and
                    access.get("ruleset") == p["ruleset"] and nonblank(access.get("source_ref")),
                    "actual candidate-bound stage access observation required")
            require(access.get("status") in ("allowed", "denied", "unknown"), "invalid stage access")
            require(access["status"] == "allowed", "protected stage access not established")
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        return {"state": "unavailable", "reason": str(exc), "advisory_only": True}
    probes = context.get("capabilities", {})
    require(isinstance(probes, dict) and set(probes) <= CAPS, "unknown host capability")
    for name, probe in probes.items():
        require(isinstance(probe, dict) and probe.get("state") in STATES, "invalid capability probe")
        if probe["state"] != "unknown":
            require(nonblank(probe.get("source_ref")), "actual capability observation required: " + name)
    extra_caps = row.get("additional_capabilities", [])
    require(isinstance(extra_caps, list) and set(extra_caps) <= CAPS, "invalid task capabilities")
    routes = node["draft_routes"] if draft else node["host_routes"]
    options = []
    for route, required in routes.items():
        needed = set(required) | set(extra_caps)
        missing = sorted(c for c in needed if probes.get(c, {}).get("state") == "unavailable")
        unknown = sorted(c for c in needed if probes.get(c, {}).get("state", "unknown") == "unknown")
        if not missing and not unknown:
            return {"state": "verified", "route": route, "loading": "active-read", "draft_only": draft, "advisory_only": True}
        options.append({"route": route, "unavailable": missing, "unknown": unknown})
    return {"state": "unknown" if any(not option["unavailable"] for option in options) else "unavailable",
            "options": options, "reason": "actual task capability gap", "advisory_only": True}
