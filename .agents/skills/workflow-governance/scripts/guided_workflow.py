"""Guided-development contract router and actual artifact checks (not authorization)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit

from execution_continuity import assess, assess_exit, require, nonblank, unique_pairs
from governance_observation import action as admission_action, candidate
from blocker_resolution import interventions, provider_review, approval_binding, gh_threads
from host_admission import CAPS as HOST_CAPS, assess_node, collect_authority, check_scope, project_agents, gh_json

GOV = Path(__file__).resolve().parents[1]
SKILLS = GOV.parent
REF = GOV / "references"
CONTRACT = REF / "execution-contract.json"
# Reuse the same structural checker as the standalone professional generator.
BOARD_SCRIPTS = SKILLS / "review-project-requirements/scripts"
sys.path.insert(0, str(BOARD_SCRIPTS))
try:
    from requirement_body import verify_document
finally:
    sys.path.remove(str(BOARD_SCRIPTS))
START = "<!-- FDE-GUIDED-ENTRY:2 -->"
END = "<!-- /FDE-GUIDED-ENTRY -->"
LEGACY = "每项验收只使用一个最窄且充分的验证方法；通过后记录证据并停止。"
CURRENT = "每项验收使用最窄且充分的验证方法；通过后记录证据并停止该项重复检查，继续当前授权目标中其他必要事项。"
INTENTS = {"guide", "resume", "confirm", "review", "feedback", "explore", "status", "advice", "pause"}
CAPABILITIES = {"read", "write", "runtime", "browser"}
STATES = {"pending", "done", "blocked", "not-applicable"}
AUTHORITIES = {"authorized", "unknown", "denied"}
NORMALIZATION_CATEGORIES = ("客户需求", "业务约定", "沟通记录")


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.PIPE)


def safe_relative(root, relative):
    """Require actual in-repo paths; reject symlink/reparse ancestors and traversal."""
    p = Path(relative)
    require(not p.is_absolute() and ".." not in p.parts, "path must be relative to actual Git root")
    target = root / p
    for component in (target, *target.parents):
        if component == root:
            break
        require(not component.is_symlink(), "linked project path")
        try:
            attrs = getattr(component.lstat(), "st_file_attributes", 0)
            require(not attrs & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0), "reparse project path")
        except FileNotFoundError:
            pass
    require(target.resolve().is_relative_to(root), "path escaped project")
    return target


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_pairs)


def load_contract():
    raw = read_json(CONTRACT)
    require(raw.get("schema") == 1 and raw.get("contract_version") == "2.0.0", "unsupported execution contract")
    nodes = raw["nodes"]
    by_id = {n["id"]: n for n in nodes}
    require(len(nodes) == len(by_id), "duplicate contract nodes")
    require({n["stage"] for n in nodes} == {f"D{i:02}" for i in range(1, 10)}, "missing stage")
    for n in nodes:
        require(n["id"].startswith(n["stage"] + ".") and (SKILLS / n["skill"] / "SKILL.md").is_file(), "invalid professional Skill")
        require(all(d in by_id and by_id[d]["stage"] == n["stage"] for d in n["after"]), "invalid contract dependency")
        require(type(n["required"]) is bool and n["owner"] in ("AI", "FDE") and
                set(n["capabilities"]) <= CAPABILITIES and all(nonblank(n[k]) for k in ("outputs", "verification", "boundary")), "invalid contract node")
        require(isinstance(n.get("host_routes"), dict) and n["host_routes"] and
                all(isinstance(c, list) and c and set(c) <= HOST_CAPS for c in n["host_routes"].values()), "invalid host routes")
    for stage in {n["stage"] for n in nodes}:
        assess({"schema": 1, "objective": stage, "tasks": [{"id": n["id"], "depends_on": n["after"], "state":"pending"} for n in nodes if n["stage"] == stage]})
    return nodes


def board_paths(root, artifact_root, data=None, page=None):
    artifact = safe_relative(root, artifact_root)
    require(artifact.is_dir(), "artifact root not found")
    default = artifact.relative_to(root) / "docs/02_requirement-playground"
    canonical_data = safe_relative(root, default / "board-data.json")
    canonical_page = safe_relative(root, default / "index.html")
    selected_data = safe_relative(root, data) if data is not None else canonical_data
    selected_page = safe_relative(root, page) if page is not None else canonical_page
    # A custom existing entrance is legitimate for nonstandard projects, but
    # never let an alternate page replace an existing standard board by default.
    if canonical_data.exists() or canonical_page.exists():
        require((selected_data, selected_page) == (canonical_data, canonical_page),
                "existing standard board must be used; do not substitute another page")
    return selected_data, selected_page


def verify_board(root, artifact_root, data=None, page=None):
    data, page = board_paths(root, artifact_root, data, page)
    require(data.is_file() and page.is_file(), "actual board data/page missing")
    payload = read_json(data)
    require(isinstance(payload.get("sources"), list), "board sources missing")
    source_digests = {}
    initial_data = hashlib.sha256(data.read_bytes()).hexdigest()
    for src in payload["sources"]:
        p = Path(src["path"])
        require(not p.is_absolute(), "absolute source path not allowed in this verifier")
        # Existing board paths may contain ../ within the actual Git root.
        candidate = Path(os.path.abspath(data.parent / p))
        require(candidate.is_relative_to(root), "board source outside actual Git root")
        actual = safe_relative(root, candidate.relative_to(root))
        require(actual.is_file() and (data.parent / p).resolve() == actual.resolve(), "missing or linked source")
        source_digests[actual] = hashlib.sha256(actual.read_bytes()).hexdigest()
    require(data != page, "board data and page overlap")
    generator = SKILLS / "review-project-requirements/scripts/build_board.py"
    with tempfile.TemporaryDirectory(prefix="fde-board-verify-") as temp:
        generated = Path(temp) / "index.html"
        p = subprocess.run([sys.executable, "-B", str(generator), "--input", str(data), "--output", str(generated)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=60)
        require(p.returncode == 0 and generated.is_file(), "official build_board.py failed: " + p.stderr.strip())
        # Universal newline reading permits only platform checkout newline representation.
        require(generated.read_text(encoding="utf-8") == page.read_text(encoding="utf-8"),
                "actual page differs from official generator output; regenerate the existing board")
        require(hashlib.sha256(data.read_bytes()).hexdigest() == initial_data and all(hashlib.sha256(p.read_bytes()).hexdigest() == h for p, h in source_digests.items()), "board inputs changed during verification; retry")
        return {"status": "MATCH", "generator": str(generator), "data": str(data), "page": str(page),
                "data_sha256": hashlib.sha256(data.read_bytes()).hexdigest(),
                "page_sha256": hashlib.sha256(page.read_bytes()).hexdigest(),
                "rows": len(payload["rows"]), "semantic_or_approval_verified": False}


def indexed_normalization_documents(index_text):
    """Read ordinary relative Markdown links and reference definitions.

    The existing index is human-readable, not a mandatory machine inventory.
    Only local category Markdown targets are interpreted here; source selection,
    unsupported link syntax and semantic coverage remain professional checks.
    """
    patterns = (
        r"\]\(\s*(?:<([^>\n]+)>|((?:\\[()]|[^()\n])+?))\s*\)",
        r"(?m)^[ \t]{0,3}\[[^\]\n]+\]:[ \t]*(?:<([^>\n]+)>|([^\s\n]+))",
    )
    found = set()
    for pattern in patterns:
        for match in re.finditer(pattern, index_text):
            destination = match.group(1) or match.group(2)
            if match.group(1) is None:
                destination = re.sub(r'''\s+(?:"[^"]*"|'[^']*')$''', "", destination.strip())
            destination = destination.replace(r"\(", "(").replace(r"\)", ")")
            if not destination or destination.startswith("#"):
                continue
            try:
                url = urlsplit(destination)
            except ValueError:
                # Not an ordinary local category path; semantic review owns it.
                continue
            if url.scheme or url.netloc:
                continue
            p = Path(unquote(url.path))
            if not p.is_absolute() and p.parts and p.parts[0] in NORMALIZATION_CATEGORIES and p.suffix.lower() == ".md":
                found.add(p)
    return found


def verify_normalization_categories(root, index, expected_categories=()):
    """Validate actual category documents, not a mandatory three-folder template."""
    norm = index.parent
    require(isinstance(expected_categories, (list, tuple, set)) and all(isinstance(n, str) for n in expected_categories), "expected categories must be a list of category names")
    expected = set(expected_categories)
    require(expected <= set(NORMALIZATION_CATEGORIES), "unknown expected normalization category")
    indexed = indexed_normalization_documents(index.read_text(encoding="utf-8"))
    expected |= {p.parts[0] for p in indexed}
    for relative in sorted(indexed):
        doc = safe_relative(root, (norm / relative).relative_to(root))
        require(doc.is_file() and bool(doc.read_text(encoding="utf-8").strip()),
                f"indexed normalization Markdown missing or empty: {relative.as_posix()}")
    present = []
    for name in NORMALIZATION_CATEGORIES:
        folder = safe_relative(root, (norm / name).relative_to(root))
        if not folder.exists():
            require(name not in expected, f"expected normalization category missing: {name}")
            continue
        require(folder.is_dir(), f"normalization category is not a directory: {name}")
        documents = []
        for f in sorted(folder.rglob("*.md")):
            doc = safe_relative(root, f.relative_to(root))
            require(doc.is_file(), f"normalization Markdown is not a file: {doc}")
            verify_document(doc)
            documents.append(doc)
        if documents:
            present.append(name)
        else:
            require(name not in expected, f"expected normalization category has no Markdown: {name}")
    require(bool(present), "normalization has no nonempty category Markdown")
    return {"present": present,
            "expected_from_index_or_inventory": [n for n in NORMALIZATION_CATEGORIES if n in expected],
            "unrepresented": [n for n in NORMALIZATION_CATEGORIES if n not in present],
            "body_structure_checked": True,
            "source_inventory_semantically_verified": False}


def verify_normalization(root, artifact_root, index=None, expected_categories=()):
    artifact = safe_relative(root, artifact_root)
    index = safe_relative(root, index if index is not None else artifact.relative_to(root) / "docs/01_normalize-project-requirements/index.md")
    require(index.name == "index.md" and index.is_file() and index.read_text(encoding="utf-8").strip(), "actual normalization index missing")
    return {"status": "MATCH", "normalization_index": str(index),
            "normalization_categories": verify_normalization_categories(root, index, expected_categories),
            "semantic_or_approval_verified": False}


def verify_d02(root, artifact_root, base, data=None, page=None, index=None, allow_agents=(), expected_categories=()):
    require(re.fullmatch(r"[0-9a-f]{40}", base) is not None, "explicit full baseline SHA required")
    require(git(root, "rev-parse", "--verify", base + "^{commit}").decode().strip() == base, "baseline not a commit")
    normalized = verify_normalization(root, artifact_root, index, expected_categories)
    index = Path(normalized["normalization_index"])
    norm = index.parent
    categories = normalized["normalization_categories"]
    data_path, page_path = board_paths(root, artifact_root, data, page)
    allowed_agents = set()
    for relative in allow_agents:
        path = safe_relative(root, relative)
        require(path.name in ("AGENTS.md", "AGENTS.override.md"), "only explicit project AGENTS allowed")
        allowed_agents.add(path)
    changed = set(git(root, "diff", "--name-only", "-z", "--no-renames", base, "--").decode("utf-8").split("\0"))
    changed |= set(git(root, "ls-files", "--others", "--exclude-standard", "-z").decode("utf-8").split("\0"))
    bad = []
    for rel in sorted(changed - {""}):
        p = safe_relative(root, rel)
        if p in (data_path, page_path) or p in allowed_agents or (p.is_relative_to(norm) and p.suffix.lower() == ".md"):
            continue
        bad.append(rel)
    require(not bad, "D02-only scope has extra/unrelated artifacts: " + ", ".join(bad))
    result = verify_board(root, artifact_root, data, page)
    return {**result, "normalization_index": str(index), "normalization_categories": categories,
            "changed_paths": sorted(changed - {""}),
            "scope": "D02-only; actual semantic coverage and Guard still required"}


def route(root, artifact_root, envelope, data=None, page=None, *, authority=None, review_fetch=None, review_threads_fetch=None):
    require(isinstance(envelope, dict) and type(envelope.get("schema")) is int and envelope["schema"] == 1, "unsupported projection")
    stage, mode, intent = envelope.get("stage"), envelope.get("mode"), envelope.get("intent")
    require(mode in ("stage", "local", "draft") and intent in INTENTS and nonblank(envelope.get("objective"))
            and nonblank(envelope.get("scope_evidence")), "actual scope/intent required")
    if intent == "confirm":
        require(nonblank(envelope.get("confirmation_ref")), "confirm needs precise actual referent; not new authority")
    contract = {n["id"]: n for n in load_contract() if n["stage"] == stage}
    require(bool(contract), "unknown stage")
    states = envelope.get("nodes")
    require(isinstance(states, dict) and set(states) == set(contract), "complete stage inventory required, including explicit non-applicability")
    caps = envelope.get("capabilities")
    require(isinstance(caps, dict) and set(caps) <= CAPABILITIES and
            all(v in ("verified", "unavailable", "unknown") for v in caps.values()), "invalid capability projection")
    host = envelope.get("host_context")
    require(host is None or isinstance(host, dict), "invalid host observation")
    require(root is not None or host is not None, "remote route requires host context")
    draft = mode == "draft"
    require(not draft or (stage == "D04" and host is not None and authority is not None),
            "isolated D04 draft requires authenticated protected policy")
    observations = envelope.get("admission_observations", {})
    require(isinstance(observations, dict), "invalid admission observations")
    tasks, selected = [], {}
    for key, n in contract.items():
        row = states[key]
        require(isinstance(row, dict) and row.get("state") in STATES and row.get("authority") in AUTHORITIES
                and nonblank(row.get("basis")), "invalid state/authority/basis: " + key)
        if row["state"] == "not-applicable":
            require(not (mode == "stage" and n["required"]), "core stage node cannot be omitted: " + key)
            require("evidence" not in row and "blocker" not in row, "non-applicability is not completion")
        else:
            selected[key] = n
    require(bool(selected), "no selected work")
    if draft:
        require(all("draft_routes" in n for n in selected.values()), "unsupported draft node")
        planned = {p for k in selected for p in states[k].get("output_paths", [])}
        changed = authority.get("changed_paths", [])
        require(set(changed) <= planned,
                "candidate contains changes outside isolated draft task inventory")
        if changed:
            # Actual candidate contamination is not a task-local capability gap.
            # A clean isolated candidate may continue; a forbidden write cannot.
            check_scope(authority, None, changed, True)
            project_agents(host, changed)
    if stage == "D02":
        # Existing canonical board and explicit review intent are observable
        # applicability signals. Do not let a projection omit this work.
        if root is None:
            # Without actual artifact inspection, never infer board non-applicability.
            has_board = True
        else:
            actual_data, actual_page = board_paths(root, artifact_root, data, page)
            has_board = actual_data.exists() or actual_page.exists()
        if (mode == "stage" and has_board) or (intent == "review" and mode == "stage"):
            require("D02.board" in selected, "existing/required D02 board cannot be omitted from a complete stage")
        if mode == "stage" and intent == "review":
            require("D02.review" in selected, "requested formal review cannot be omitted")
    if mode == "stage" and stage == "D01":
        require(bool(set(selected) & {"D01.init", "D01.takeover"}), "D01 needs a real entry route")
    if "D02.review" in selected:
        require("D02.board" in selected, "formal review needs actual board node")
    board_result = None
    for key, n in selected.items():
        row = states[key]
        task = {"id": key, "depends_on": [d for d in n["after"] if d in selected], "state": row["state"]}
        if row["state"] == "done":
            require(nonblank(row.get("evidence")) and "blocker" not in row, "completion evidence required: " + key)
            task["evidence"] = row["evidence"]
            if draft:
                check_scope(authority, n, row.get("output_paths", []), True)
                project_agents(host, row.get("output_paths", []))
            if key == "D02.board":
                require(root is not None, "actual board verification needs materialized project inputs")
                board_result = verify_board(root, artifact_root, data, page)
            if key == "D02.normalize":
                require(root is not None, "actual normalization verification needs materialized project inputs")
                norm_index = safe_relative(root, Path(artifact_root) / "docs/01_normalize-project-requirements/index.md")
                # Existing custom index is explicitly identified by the projection.
                if envelope.get("normalization_index"):
                    norm_index = safe_relative(root, envelope["normalization_index"])
                require(norm_index.is_file() and norm_index.read_text(encoding="utf-8").strip(), "actual normalization index required; do not mark draft as complete")
                verify_normalization_categories(root, norm_index, envelope.get("expected_categories", ()))
        elif row["state"] == "blocked":
            require("evidence" not in row, "blocked is not completion")
            task["blocker"] = row.get("blocker")
            # Resume only on fresh exact PASS; normal authority and capability checks still run.
            if (intent == "resume" and not draft and row["authority"] == "authorized"
                    and key in observations and isinstance(task["blocker"], dict)
                    and task["blocker"].get("kind") == "approval"):
                obs = observations[key]
                require(nonblank(obs.get("source_ref")), "actual admission report reference required")
                outcome = admission_action(obs["report"], obs["expected"])
                if host is not None:
                    require(candidate(obs["expected"]) == candidate(host["project"]), "host admission candidate mismatch")
                if (outcome["status"] == "PASS"
                        and task["blocker"].get("evidence", "").endswith(" " + approval_binding(outcome["candidate"]))):
                    task["state"] = "pending"
                    del task["blocker"]
        else:
            require("evidence" not in row and "blocker" not in row, "pending is not completion")
        tasks.append(task)
    projection = {"schema": 1, "objective": ("[DRAFT] " if draft else "") + envelope["objective"], "tasks": tasks}
    result = assess(projection)
    if "baseline" in envelope:
        # Reuse the existing continuity invariant, not a second task ledger.
        assess_exit({"baseline": envelope["baseline"], "current": projection, "requested": "review"})
    execute, probe, authority_checks, human, unavailable, admission_wait, remediate = [], [], [], [], [], [], []
    require(isinstance(observations,dict) and set(observations)<=set(selected),"unknown admission observation target")
    host_results = {}
    host_cache = {}
    for key in result["ready"]:
        n, row = selected[key], states[key]
        if host is not None:
            host_results[key] = assess_node(host, n, row, artifact_root, authority=authority, draft=draft, cache=host_cache)
        unknown_caps = [c for c in n["capabilities"] if caps.get(c, "unknown") == "unknown"]
        failed_caps = [c for c in n["capabilities"] if caps.get(c) == "unavailable"]
        # Observe exact independent review before capability failure can hide it.
        if key in observations and not draft:
            obs = observations[key]
            require(nonblank(obs.get("source_ref")), "actual admission report reference required")
            if host is not None:
                require(candidate(obs["expected"]) == candidate(host["project"]), "host admission candidate mismatch")
            outcome = admission_action(obs["report"], obs["expected"])
            if outcome["status"] == "REVIEW_REQUIRED" and row["authority"] == "authorized":
                admission_wait.append({"id":key,"source_ref":obs["source_ref"],**outcome})
                task = next(t for t in tasks if t["id"] == key)
                task.update(state="blocked", blocker={"kind":"approval","evidence":obs["source_ref"]+" "+approval_binding(outcome["candidate"]),"resume":"revalidate exact candidate after independent approval"})
                continue
        if row["authority"] != "authorized":
            authority_checks.append({"id": key, "authority": row["authority"]})
        elif host is not None and host_results[key]["state"] != "verified":
            observation = host_results[key]
            if observation["state"] == "unknown":
                probe.append({"id": key, "host": observation})
            else:
                unavailable.append({"id": key, "host": observation})
                task = next(t for t in tasks if t["id"] == key)
                task.update(state="blocked", blocker={"kind": "external",
                    "evidence": observation["reason"],
                    "resume": "obtain actual current Skill, project, stage and task capability observations; retry only this task"})
        elif host is None and failed_caps:
            unavailable.append({"id": key, "capabilities": failed_caps})
        elif host is None and unknown_caps:
            probe.append({"id": key, "capabilities": unknown_caps})
        elif key in observations and not draft:
            obs=observations[key]
            require(nonblank(obs.get("source_ref")), "actual admission report reference required")
            if host is not None:
                require(candidate(obs["expected"]) == candidate(host["project"]), "host admission candidate mismatch")
            outcome=admission_action(obs["report"],obs["expected"])
            if outcome["status"]=="BLOCKED":
                remediate.append({"id":key,"source_ref":obs["source_ref"],**outcome})
            elif n["owner"]=="FDE":
                human.append(key)
            else:
                execute.append(key)
        elif n["owner"] == "FDE":
            human.append(key)
        else:
            execute.append(key)
    result=assess(projection)
    status = ("PAUSED" if intent == "pause" else "ADVICE" if intent in ("status", "advice")
              else "CONTINUE" if execute or remediate else "PROBE" if probe else "AUTHORITY_CHECK" if authority_checks
              else "USER_ACTION" if human else "WAIT" if unavailable or result["blocked"] or admission_wait
              else ("CHECK_DRAFT" if draft else "CHECK_EXIT") if result["status"] == "CHECK_EXIT" else "WAIT")
    # A read-only question or pause cannot be interpreted as permission to execute.
    actions = execute if status == "CONTINUE" else []
    response = {"status": status, "intent": intent, "objective": envelope["objective"], "stage": stage,
            "next_ai": [{"id": k, "skill": selected[k]["skill"], "outputs": selected[k]["outputs"],
                         "verification": selected[k]["verification"], "boundary": selected[k]["boundary"],
                         "work_kind": "draft" if draft else "formal", "output_paths": states[k].get("output_paths", [])} for k in actions],
            "probe": probe, "authority_check": authority_checks, "user_review": human if intent not in ("pause", "status", "advice") else [],
            "admission_wait": admission_wait, "next_remediation": remediate if status=="CONTINUE" else [], "unavailable": unavailable, "blocked": result["blocked"], "waiting": result["waiting"],
            "projection": projection, "board_check": board_result, "host_observations": host_results, "advisory_only": True,
            "draft_only": draft, "provider_observed": authority is not None,
            "host_enforced": False, "grants_authority": False}
    response["interventions"] = interventions(response, human)
    # A blocking control PR may have a different head than the professional task.
    # Its relevance must be established by the caller; only provider data locates its approval.
    blocking = envelope.get("blocking_review_candidates", {})
    require(isinstance(blocking, dict) and set(blocking) <= set(selected), "unknown blocking review target")
    if blocking and not draft and intent not in ("pause", "status", "advice"):
        require(authority is not None and host is not None and review_fetch is not None,
                "blocking review lookup requires authenticated project/provider observations")
        review_cache, action_items = {}, {}
        for item in response["interventions"]:
            spec = blocking.get(item["id"])
            if spec is None or states[item["id"]]["authority"] != "authorized" or item["kind"] not in ("approval", "blocked", "external"):
                continue
            require(isinstance(spec, dict) and nonblank(spec.get("scope_ref")), "actual blocker relationship evidence required")
            try:
                review_key = (spec["pr"], spec["app_id"], spec["workflow_id"])
                if review_key not in review_cache:
                    review_cache[review_key] = provider_review(host["project"]["project_id"], *review_key, review_fetch, review_threads_fetch)
                actual = review_cache[review_key]
                item["provider_review"] = actual
                item["scope_ref"] = spec["scope_ref"]
                if actual["status"] == "USER_ACTION":
                    if review_key not in action_items:
                        item.update(owner="user", entry=actual["entry"], instruction=actual["instruction"], resume=actual["resume"], affected_tasks=[item["id"]])
                        action_items[review_key] = item
                    else:
                        shared = action_items[review_key]
                        shared["affected_tasks"].append(item["id"])
                        item.update(owner="agent", entry=None, shared_action=shared["id"],
                                    instruction="Resume this task after the same independent review; do not request duplicate user approval.")
            except (ValueError, KeyError, TypeError, AttributeError, OSError, subprocess.SubprocessError) as exc:
                item["provider_error"] = str(exc)
                item["entry"] = None
    response["formal_completion"] = False  # routing never certifies formal completion
    return response


def entry_text():
    return (REF / "guided-entry.md").read_text(encoding="utf-8").rstrip("\n")


def plan_agents(root, agents):
    path = safe_relative(root, agents)
    require(path.name in ("AGENTS.md", "AGENTS.override.md") and path.is_file(), "select an existing effective AGENTS file")
    original = path.read_bytes()
    text = original.decode("utf-8")
    normalized = text.replace("\r\n", "\n")
    block = entry_text()
    if START in normalized or END in normalized or "<!-- FDE-GUIDED-ENTRY:" in normalized:
        require(normalized.count(START) == 1 and normalized.count(END) == 1 and block in normalized,
                "existing guided block modified or older; review without overwrite")
        if LEGACY not in text:
            return path, original, original
        require(text.count(LEGACY) == 1, "ambiguous legacy stop rule")
        return path, original, text.replace(LEGACY, CURRENT).encode("utf-8")
    require(text.count(LEGACY) <= 1, "ambiguous legacy stop rule")
    changed = text.replace(LEGACY, CURRENT)
    nl = "\r\n" if "\r\n" in text else "\n"
    separator = "" if not changed else (nl if changed.endswith(nl) else nl + nl)
    new = changed + separator + block.replace("\n", nl) + nl
    return path, original, new.encode("utf-8")


def migrate_agents(root, agents, apply=False, check=False):
    path, old, new = plan_agents(root, agents)
    if old == new:
        return {"status": "CURRENT", "path": str(path), "changed": False}
    if check:
        return {"status": "BLOCKED", "path": str(path), "changed": False,
                "action": "review and authorize migrate-agents --apply, then recheck"}
    if apply:
        mode = stat.S_IMODE(path.stat().st_mode)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
            temp = Path(out.name)
            out.write(new)
        try:
            temp.chmod(mode)
            require(safe_relative(root, agents) == path and path.read_bytes() == old, "AGENTS changed concurrently")
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)
    return {"status": "APPLIED" if apply else "WOULD-UPDATE", "path": str(path), "changed": apply,
            "before_sha256": hashlib.sha256(old).hexdigest(), "after_sha256": hashlib.sha256(new).hexdigest()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("route", "remote-route", "verify-board", "verify-d02", "verify-normalization"):
        p = commands.add_parser(name)
        p.add_argument("--artifact-root", default=".")
        p.add_argument("--data", help="actual existing board data, relative to Git root")
        p.add_argument("--page", help="actual existing page, relative to Git root")
        if name == "verify-d02":
            p.add_argument("--base", required=True)
            p.add_argument("--allow-agents", action="append", default=[])
        if name in ("verify-d02", "verify-normalization"):
            p.add_argument("--index", help="actual existing normalization index")
            p.add_argument("--expected-category", choices=NORMALIZATION_CATEGORIES, action="append", default=[],
                           help="Repeat for categories actually represented in the selected source inventory")
    for name in ("migrate-agents", "check-agents"):
        p = commands.add_parser(name)
        p.add_argument("--agents", required=True)
        if name == "migrate-agents":
            p.add_argument("--apply", action="store_true")
    a = parser.parse_args(argv)
    if a.command == "remote-route":
        require(a.project is None, "remote-route does not accept a simulated checkout")
        root = None
    else:
        require(a.project is not None, "--project must be actual Git root")
        root = Path(a.project).expanduser().resolve(strict=True)
        require(Path(git(root, "rev-parse", "--show-toplevel").decode().strip()).resolve() == root, "--project must be actual Git root")
    if a.command in ("route", "remote-route"):
        envelope = json.load(sys.stdin, object_pairs_hook=unique_pairs)
        host = envelope.get("host_context")
        authority = collect_authority(host) if host is not None else None
        result = route(root, a.artifact_root, envelope, a.data, a.page, authority=authority, review_fetch=gh_json, review_threads_fetch=gh_threads)
    elif a.command == "verify-board":
        result = verify_board(root, a.artifact_root, a.data, a.page)
    elif a.command == "verify-normalization":
        result = verify_normalization(root, a.artifact_root, a.index, a.expected_category)
    elif a.command == "verify-d02":
        result = verify_d02(root, a.artifact_root, a.base, a.data, a.page, a.index, a.allow_agents, a.expected_category)
    else:
        result = migrate_agents(root, a.agents, getattr(a, "apply", False), a.command == "check-agents")
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 1 if result["status"] == "BLOCKED" else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "BLOCKED", "reason": str(exc)}, ensure_ascii=True), file=sys.stderr)
        sys.exit(1)
