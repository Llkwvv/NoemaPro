#!/usr/bin/env python3
"""Read-only FDE workflow admission checks. Never execute project commands or grant authority."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

SKILLS = Path(__file__).resolve().parents[2]
PRD = "docs/PRD.md"
PSC = "docs/specs/product-spec.md"
MAP = "docs/specs/feature-map.md"
ARCH = "docs/architecture/architecture.md"
FEATURE = re.compile(r"F\d{3}\Z")
NAMESPACE = "fde-workflow-v1"
PRINCIPAL = "fde-governance-reviewer"
FORMAL = ("confirm-prd", "confirm-product-spec", "confirm-architecture", "confirm-feature-map",
          "prepare-feature", "start-feature", "accept-feature", "deliver")
ACTIONS = ("explore", "draft", *FORMAL)
EXIT = {"PASS": 0, "BLOCKED": 1, "REVIEW_REQUIRED": 2}

def load(skill, filename):
    path = SKILLS / skill / "scripts" / filename
    spec = importlib.util.spec_from_file_location("fde_guard_" + skill.replace("-", "_"), path)
    if not spec or not spec.loader:
        raise ValueError("missing trusted validator: " + str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def safe_path(root, name, allow_directory=False):
    if not isinstance(name, str) or not name or "\\" in name or ":" in name:
        raise ValueError("invalid relative input path")
    rel = PurePosixPath(name)
    if rel.is_absolute() or ".." in rel.parts or "." in rel.parts or name != rel.as_posix():
        raise ValueError("noncanonical project path: " + name)
    path = root
    for part in rel.parts:
        path = path / part
        if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
            raise ValueError("linked input is not accepted: " + name)
    if not path.resolve().is_relative_to(root) or not (path.is_file() or (allow_directory and path.is_dir())):
        raise ValueError("missing or outside project file: " + name)
    return path

def fingerprint(root, name):
    path = safe_path(root, name, allow_directory=True)
    if path.is_file():
        return hashlib.sha256(path.read_bytes()).hexdigest()
    # Deterministic input tree digest, including names and empty directories.
    entries = []
    def fail_walk(error):
        raise error
    for current, dirs, names in os.walk(path, followlinks=False, onerror=fail_walk):
        for child in sorted(dirs + names):
            item = Path(current) / child
            relative = item.relative_to(root).as_posix()
            safe_path(root, relative, allow_directory=True)
            entries.append((item.relative_to(path).as_posix(), "dir" if item.is_dir()
                            else hashlib.sha256(item.read_bytes()).hexdigest()))
    return hashlib.sha256(json.dumps(sorted(entries), ensure_ascii=False,
                          separators=(",", ":")).encode("utf-8")).hexdigest()

def scoped_fingerprint(root, name, report):
    if name == report.get("stage_plan"):
        return stage_plan_fingerprint(root, name, report["stage_scope"])
    if name != MAP or not report.get("map_scope"):
        return fingerprint(root, name)
    # Preserve all Map content except the status cell of unrelated valid Feature rows.
    # Global mapping and graph are still checked in full by the existing validator.
    raw = safe_path(root, MAP).read_text(encoding="utf-8")
    out = []
    for line in raw.splitlines(keepends=True):
        trimmed = line.strip()
        if trimmed.startswith("|"):
            cells = re.split(r"(?<!\\)\|", trimmed[1:].removesuffix("|"))
            if len(cells) == 8 and FEATURE.fullmatch(cells[0].strip()) and cells[0].strip() not in report["map_scope"]:
                # Replace only the last cell; retain other values and exact line endings.
                line = re.sub(r"(\|\s*)(planned|in-progress|completed|deferred)(\s*\|?\s*)$",
                              r"\1<unrelated-status>\3", line)
        out.append(line)
    return hashlib.sha256("".join(out).encode("utf-8")).hexdigest()

def ruleset_fingerprint():
    paths = [Path(__file__),
             SKILLS / "workflow-governance/references/governance.md",
             SKILLS / "workflow-governance/references/stage-admission.md",
             SKILLS / "product-prd/scripts/validate_prd.py",
             SKILLS / "product-spec/scripts/validate_product_spec.py",
             SKILLS / "feature-spec-planning/scripts/validate_feature_specs.py",
             SKILLS / "project-evals/scripts/validate_evals.py"]
    entries = [(p.relative_to(SKILLS).as_posix(), hashlib.sha256(p.read_bytes()).hexdigest()
                if p.is_file() else "missing") for p in paths]
    return hashlib.sha256(json.dumps(entries, separators=(",", ":")).encode("utf-8")).hexdigest()

def read_json(path):
    def no_duplicates(pairs):
        result = {}
        for key, val in pairs:
            if key in result:
                raise ValueError("duplicate JSON key: " + key)
            result[key] = val
        return result
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=no_duplicates)

def read_map(root, validator):
    raw = safe_path(root, MAP).read_text(encoding="utf-8")
    errors = []
    rows = validator.feature_rows(raw, errors)
    by_id = {r["id"]: r for r in rows}
    graph = {}
    if len(by_id) != len(rows) or not rows:
        errors.append("empty or duplicate Feature Map")
    for row in rows:
        deps = re.findall(r"\bF\d{3}\b", row["dependencies"])
        if (len(deps) != len(set(deps)) or set(deps) - by_id.keys()
                or row["id"] in deps
                or (not deps and row["dependencies"].lower() not in {"无", "none"})):
            errors.append("invalid necessary dependencies: " + row["id"])
        graph[row["id"]] = set(deps)
    if validator.find_cycle(graph):
        errors.append("Feature dependency cycle")
    if errors:
        raise ValueError("; ".join(errors))
    return by_id, graph

def closure(graph, nodes):
    seen, pending = set(), list(nodes)
    while pending:
        node = pending.pop()
        if node not in seen:
            if node not in graph:
                raise ValueError("unknown Feature: " + node)
            seen.add(node)
            pending.extend(graph[node] - seen)
    return seen

def trace_check(root, name):
    """Optional adapter for an explicit inventory; completeness of the inventory is semantic."""
    data = read_json(safe_path(root, name))
    if data.get("schema") != 1:
        raise ValueError("trace schema must be 1")
    inventory = data.get("inventory")
    relations = data.get("relations")
    if not isinstance(inventory, list) or not inventory or not isinstance(relations, list):
        raise ValueError("trace needs an explicit nonempty inventory and relations")
    inputs = {name}
    def reference(ref):
        path = ref["path"]
        anchor = ref["anchor"]
        actual = fingerprint(root, path)
        if not isinstance(anchor, str) or not anchor.strip():
            raise ValueError("trace reference needs a stable anchor")
        if ref["sha256"] != actual or anchor not in safe_path(root, path).read_text(encoding="utf-8"):
            raise ValueError("stale trace reference: " + path)
        inputs.add(path)
    ids = set()
    for item in inventory:
        identity = item["id"]
        if not isinstance(identity, str) or not identity.strip() or identity in ids:
            raise ValueError("invalid/duplicate source identity")
        ids.add(identity)
        reference(item["source"])
    seen, supersedes, dispositions = set(), {}, {}
    for item in relations:
        identity, kind = item["id"], item["disposition"]
        if identity not in ids or identity in seen:
            raise ValueError("unknown/duplicate trace disposition")
        seen.add(identity)
        dispositions[identity] = kind
        if kind not in {"inherit", "modify", "supersede", "merge", "exclude", "defer", "non_requirement", "unresolved"}:
            raise ValueError("unknown trace disposition")
        reference(item["basis"])
        targets = item.get("targets", [])
        if not isinstance(targets, list):
            raise ValueError("trace targets must be a list")
        if kind in {"inherit", "modify", "merge", "supersede"} and not targets:
            raise ValueError("missing effective target: " + identity)
        for target in targets:
            reference(target)
        if kind in {"supersede", "merge"}:
            replacement = item.get("replacement_ids", [])
            if (not isinstance(replacement, list) or not replacement or
                    set(replacement) - ids or identity in replacement):
                raise ValueError("invalid replacement: " + identity)
            supersedes[identity] = set(replacement)
        if kind == "unresolved":
            raise ValueError("unresolved source item: " + identity)
    if seen != ids:
        raise ValueError("unhandled source IDs: " + ", ".join(sorted(ids - seen)))
    # A cycle cannot be an effective supersession chain.
    for origin in supersedes:
        pending = list(supersedes[origin])
        visited = set()
        while pending:
            node = pending.pop()
            if node == origin:
                raise ValueError("supersession cycle: " + origin)
            if node not in visited:
                visited.add(node)
                if node not in supersedes and dispositions[node] not in {"inherit", "modify"}:
                    raise ValueError("replacement does not resolve to an effective target: " + node)
                pending.extend(supersedes.get(node, ()))
    return inputs

def verify_review(root, report, receipt, signature, allowed_signers, project_id):
    """Only an externally provisioned signer can attest authority and semantic/behavior evidence."""
    if not all((receipt, signature, allowed_signers, project_id)):
        return False, "no independently authenticated review; verify actual authority/evidence"
    trust = Path(allowed_signers).resolve(strict=True)
    if trust.is_relative_to(root) or not trust.is_file():
        raise ValueError("trust root must be provisioned outside the project by its authority")
    raw = Path(receipt).read_bytes()
    proof = read_json(Path(receipt))
    # Verify original bytes, not a normalized self-assertion.
    proc = subprocess.run(
        ["ssh-keygen", "-Y", "verify", "-f", str(trust), "-I", PRINCIPAL,
         "-n", NAMESPACE, "-s", str(Path(signature).resolve(strict=True))],
        input=raw, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15, check=False,
    )
    if proc.returncode:
        raise ValueError("review signature not trusted")
    expected = {"schema": 1, "project_id": project_id, "ruleset": report["ruleset"], "action": report["action"],
                "features": report["features"], "artifact_kind": "formal",
                "inputs": report["inputs"], "map_scope": report.get("map_scope", [])}
    for key, value in expected.items():
        if proof.get(key) != value:
            raise ValueError("review scope or input mismatch: " + key)
    evidence = proof.get("evidence")
    if not isinstance(evidence, dict) or set(evidence) != set(report["review_required"]):
        raise ValueError("review must cover exactly the required subjects")
    for subject, record in evidence.items():
        if not isinstance(record, dict) or record.get("result") != "pass":
            raise ValueError("review not passed: " + subject)
        for key in ("actor", "anchor", "path", "sha256"):
            if not isinstance(record.get(key), str) or not record[key].strip():
                raise ValueError("incomplete review evidence: " + subject)
        path = safe_path(root, record["path"])
        if fingerprint(root, record["path"]) != record["sha256"]:
            raise ValueError("review evidence stale: " + subject)
        if record["anchor"] not in path.read_text(encoding="utf-8"):
            raise ValueError("review evidence anchor missing: " + subject)
    if raw != Path(receipt).read_bytes() or any(scoped_fingerprint(root, path, report) != digest for path, digest in report["inputs"].items()):
        raise ValueError("input or receipt changed during check")
    return True, "signature and scoped evidence references verified; reviewer attests semantic/behavior checks"

def check(root, action, features=(), trace=None, receipt=None, signature=None,
          allowed_signers=None, project_id=None):
    root = Path(root).resolve()
    features = sorted(set(features))
    report = {"schema": 1, "action": action, "features": features, "status": "BLOCKED",
              "inputs": {}, "review_required": [], "checks": [], "errors": [],
              "behavior": "not_executed_by_guard", "authorization": "not_granted_by_guard"}
    inputs, subjects = set(), set()
    report["ruleset"] = ruleset_fingerprint()
    report["map_scope"] = []
    case_ids = set()
    def record(name, result):
        report["checks"].append({"name": name, "ok": bool(result["ok"]),
                                 "errors": result.get("errors", []),
                                 "warnings": result.get("warnings", [])})
        if not result["ok"]:
            report["errors"].append(name + ": " + "; ".join(result.get("errors", [])))
    try:
        if not root.is_dir() or action not in ACTIONS:
            raise ValueError("unknown action or project directory missing")
        if any(not FEATURE.fullmatch(f) for f in features):
            raise ValueError("invalid Feature ID")
        if action in {"explore", "draft"}:
            report.update(status="PASS", authorization="exploration_or_draft_only_subject_to_actual_authority")
            return report
        if action in {"prepare-feature", "start-feature", "accept-feature", "deliver"} and not features:
            raise ValueError("explicit Feature scope is required")
        if action.startswith("confirm-") and features:
            raise ValueError("product confirmation does not accept Feature scope")
        subjects.update(("authority", "effective-scope", "source-coverage", "semantic-consistency"))
        prd = load("product-prd", "validate_prd.py")
        inputs.add(PRD)
        safe_path(root, PRD)
        record("PRD", prd.validate_prd(root, require_confirmed=True))
        if action != "confirm-prd":
            inputs.add(PSC)
            safe_path(root, PSC)
            psc = load("product-spec", "validate_product_spec.py")
            record("Product Spec", psc.validate_product_spec(root, require_confirmed=True))
        if action not in {"confirm-prd", "confirm-product-spec", "confirm-feature-map"}:
            inputs.add(ARCH)
            arch = safe_path(root, ARCH).read_text(encoding="utf-8")
            meta = prd.parse_frontmatter(arch)
            ok = meta.get("document") == "architecture" and meta.get("status") == "confirmed" and "【待填写" not in arch and "{{" not in arch
            record("Architecture", {"ok": ok, "errors": [] if ok else ["confirmed architecture without placeholders required"]})
            subjects.add("architecture-evidence")
        if action in {"confirm-feature-map", "prepare-feature", "start-feature", "accept-feature", "deliver"}:
            inputs.add(MAP)
            fv = load("feature-spec-planning", "validate_feature_specs.py")
            rows, graph = read_map(root, fv)
            record("Feature Map", fv.validate_project(root, require_ready=True, map_only=True))
            if set(features) - rows.keys():
                raise ValueError("Feature not present in current Map")
            if any(rows[f]["status"] == "deferred" for f in features):
                raise ValueError("deferred Feature must not be implemented or accepted")
            upstream = closure(graph, features) - set(features)
            # For start/prepare/accept, even selected upstream cannot be skipped.
            if action != "deliver":
                upstream |= set().union(*(graph[f] for f in features)) if features else set()
                upstream = closure(graph, upstream)
            if action != "confirm-feature-map":
                report["map_scope"] = sorted(set(features) | upstream)
            for f in sorted(upstream):
                if rows[f]["status"] != "completed":
                    report["errors"].append("necessary upstream not completed: " + f)
                subjects.add("independent-acceptance:" + f)
            if upstream:
                for f in upstream:
                    for name in ("spec.md", "plan.md", "tasks.md"):
                        inputs.add("docs/specs/" + rows[f]["directory"] + "/" + name)
                for name in inputs:
                    safe_path(root, name)
                record("Upstream completion structure", fv.validate_project(root, require_complete=True, selected_features=upstream))
            if action in {"start-feature", "accept-feature", "deliver"}:
                for f in features:
                    for name in ("spec.md", "plan.md", "tasks.md"):
                        inputs.add("docs/specs/" + rows[f]["directory"] + "/" + name)
                for name in inputs:
                    safe_path(root, name)
                complete = action in {"accept-feature", "deliver"}
                record("Feature specification", fv.validate_project(root, require_ready=not complete,
                       require_complete=complete, selected_features=set(features)))
                subjects.add("formal-implementation-and-promotion")
                subjects.add("technical-evidence")
            if action in {"accept-feature", "deliver"} or upstream:
                ev = load("project-evals", "validate_evals.py")
                evaluated = (set(features) if action in {"accept-feature", "deliver"} else set()) | upstream
                suites = ["evals/" + f + ".json" for f in sorted(evaluated)]
                if action == "deliver" and (root / "evals/product.json").exists():
                    suites.append("evals/product.json")
                for suite in suites:
                    suite_data = read_json(safe_path(root, suite))
                    expected_scope = PurePosixPath(suite).stem
                    required_sources = {PRD, PSC}
                    if expected_scope != "product":
                        required_sources.add("docs/specs/" + rows[expected_scope]["directory"] + "/spec.md")
                    sources = suite_data.get("sources", [])
                    if suite_data.get("scope") != expected_scope or not isinstance(sources, list) or not required_sources.issubset(sources):
                        raise ValueError("Evals scope or authoritative source mismatch: " + suite)
                    for source in sources:
                        safe_path(root, source)
                    inputs.add(suite)
                result = ev.validate_project(root, suites, require_bound=True)
                record("Evals bindings", result)
                for suite in result["suites"]:
                    for identity in suite["case_ids"]:
                        case_ids.add(identity)
                        subjects.add("eval:" + identity)
                    for item in suite["checks"]:
                        inputs.update(item["effective_inputs"])
                subjects.add("actual-acceptance-evidence")
            if action in {"accept-feature", "deliver"}:
                subjects.add("applicable-quality-gates")
            if action == "deliver":
                subjects.update(("integration-acceptance", "delivery-readiness"))
        if trace:
            inputs.update(trace_check(root, trace))
            record("Source trace adapter", {"ok": True})
        for name in sorted(inputs):
            report["inputs"][name] = scoped_fingerprint(root, name, report)
        report["review_required"] = sorted(subjects)
        if case_ids and not report["errors"]:
            report["coverage"] = {"applicable_eval_ids": sorted(case_ids), "bound_eval_ids": sorted(case_ids),
                                  "independently_attested_pass_ids": [], "execution": "unknown"}
        if not report["errors"]:
            passed, reason = verify_review(root, report, receipt, signature, allowed_signers, project_id)
            report.update(status="PASS" if passed else "REVIEW_REQUIRED",
                          review=reason, authorization="externally_attested" if passed else "unverified")
            if passed and case_ids:
                report["coverage"].update(independently_attested_pass_ids=sorted(case_ids),
                                          execution="externally_attested_not_executed_by_guard")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ImportError, subprocess.SubprocessError) as exc:
        report["errors"].append(str(exc))
    return report

def impact(root, features):
    root = Path(root).resolve()
    validator = load("feature-spec-planning", "validate_feature_specs.py")
    rows, graph = read_map(root, validator)
    affected = set(features)
    if not affected or affected - rows.keys():
        raise ValueError("impact needs known Feature IDs")
    reverse = {f: {n for n, deps in graph.items() if f in deps} for f in graph}
    impacted = closure(reverse, affected)
    return {"changed": sorted(affected), "dependency_impact": sorted(impacted - affected),
            "unrelated_candidates": sorted(rows.keys() - impacted),
            "note": "dependency reachability only; review shared contracts, scope and actual evidence before invalidating"}

def status(root, features=(), receipt_dir=None, allowed_signers=None, project_id=None, trace=None):
    """Read-only adoption preview and recovery snapshot; no state is inferred from chat."""
    root = Path(root).resolve()
    snapshot = {"project": str(root), "version": "unknown", "gates": {},
                "features": {}, "errors": [], "read_only": True}
    try:
        gitroot = subprocess.check_output(["git", "-C", str(root), "rev-parse", "--show-toplevel"],
                                          text=True, stderr=subprocess.DEVNULL, timeout=10).strip()
        if Path(gitroot).resolve() == root:
            snapshot["version"] = subprocess.check_output(
                ["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=10).strip()
            snapshot["branch"] = subprocess.check_output(
                ["git", "-C", str(root), "rev-parse", "--abbrev-ref", "HEAD"], text=True, timeout=10).strip()
            snapshot["working_tree"] = "modified" if subprocess.check_output(
                ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=normal"],
                text=True, timeout=10, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"}).strip() else "clean"
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        lock = read_json(safe_path(root, ".agents/fde-skills.lock.json"))
        snapshot["installed_skill_commits"] = {
            name: entry.get("commit") for name, entry in lock.get("skills", {}).items()
            if isinstance(entry, dict)}
    except (OSError, ValueError, AttributeError):
        snapshot["installed_skill_commits"] = "unknown"
    def gate(action, selected=()):
        name = action + ("-" + "-".join(selected) if selected else "")
        proof = Path(receipt_dir) / (name + ".json") if receipt_dir else None
        sig = Path(str(proof) + ".sig") if proof else None
        r = check(root, action, selected, trace,
                  proof if proof and proof.is_file() else None,
                  sig if sig and sig.is_file() else None, allowed_signers, project_id)
        return {"status": r["status"], "errors": r["errors"], "review_required": r["review_required"],
                "review": r.get("review"), "inputs": r["inputs"]}
    for action in ("confirm-prd", "confirm-product-spec", "confirm-architecture", "confirm-feature-map"):
        snapshot["gates"][action] = gate(action)
    try:
        fv = load("feature-spec-planning", "validate_feature_specs.py")
        rows, graph = read_map(root, fv)
        if set(features) - rows.keys():
            raise ValueError("unknown Feature in requested snapshot")
        for f in sorted(features or rows):
            item = {"map_label": rows[f]["status"], "necessary_dependencies": sorted(graph[f])}
            if rows[f]["status"] == "completed":
                item["independent_acceptance"] = gate("accept-feature", (f,))
                item["verified_complete"] = item["independent_acceptance"]["status"] == "PASS"
            elif rows[f]["status"] == "deferred":
                item["note"] = "deferred: not current implementation scope"
                item["verified_complete"] = False
            else:
                item["formal_preparation"] = gate("prepare-feature", (f,))
                item["formal_start"] = gate("start-feature", (f,))
                item["verified_complete"] = False
            snapshot["features"][f] = item
    except (OSError, ValueError, KeyError, TypeError, ImportError) as exc:
        snapshot["errors"].append(str(exc))
    snapshot["note"] = "Map labels and review requirements are not actual acceptance; only authenticated scoped evidence passes a formal gate."
    return snapshot

def coverage(root, features, receipt_dir=None, allowed_signers=None, project_id=None, trace=None):
    """Definition/trace coverage, never inferred execution from a test count."""
    root = Path(root).resolve()
    fv = load("feature-spec-planning", "validate_feature_specs.py")
    ev = load("project-evals", "validate_evals.py")
    rows, graph = read_map(root, fv)
    selected = set(features)
    if not selected or selected - rows.keys() or any(rows[f]["status"] == "deferred" for f in selected):
        raise ValueError("coverage needs explicit, known, applicable Feature scope")
    reqs = fv.prd_definitions(safe_path(root, PRD).read_text(encoding="utf-8"))
    pscs = fv.product_contract_definitions(safe_path(root, PSC).read_text(encoding="utf-8"))
    contract_ids = reqs | pscs
    def sources(row):
        return set(re.findall(r"\b(?:REQ|NFR|PSC)-\d{3}\b", row["sources"]))
    scope = set().union(*(sources(rows[f]) for f in selected))
    global_mapped = set().union(*(sources(row) for row in rows.values()))
    report = {"features": sorted(selected), "errors": [], "scope_complete": True,
              "global_unmapped": sorted(contract_ids - global_mapped),
              "outside_selected": sorted(contract_ids - scope),
              "scope_unknown_ids": sorted(scope - contract_ids), "semantic_review": "required"}
    if report["global_unmapped"] or report["scope_unknown_ids"]:
        report["errors"].append("Map source coverage or reference gap")
    applicable, ac_to_sources, req_feature_ac = set(), {}, {}
    defined_ac, bound_ac, all_cases, bound_cases, accepted_cases, accepted_ac = (set() for _ in range(6))
    missing_spec, invalid_suites, missing_suites, unknown_execution = [], [], [], []
    for f in sorted(selected):
        path = "docs/specs/" + rows[f]["directory"] + "/spec.md"
        try:
            spec = safe_path(root, path).read_text(encoding="utf-8")
            meta = fv.parse_frontmatter(spec)
            if meta.get("document") != "feature-spec" or meta.get("feature") != f:
                raise ValueError("not the mapped Feature Spec")
            blocks = fv.acceptance_blocks(spec, f)
            ids = [identity for identity, _ in blocks]
            if not ids or len(set(ids)) != len(ids):
                raise ValueError("missing or duplicate Feature AC")
            for identity, block in blocks:
                applicable.add(identity)
                match = re.search(r"(?m)^\s*-\s*来源[：:]\s*(.+)$", block)
                ids = set(re.findall(r"\b(?:REQ|NFR|PSC)-\d{3}\b", match.group(1))) if match else set()
                ac_to_sources[identity] = ids & sources(rows[f]) & contract_ids
                for rid in ac_to_sources[identity]:
                    req_feature_ac.setdefault((rid, f), set()).add(identity)
                if not ids or ids - sources(rows[f]) or ids - contract_ids:
                    report["errors"].append("unresolved AC source: " + identity)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            missing_spec.append(f)
            report["errors"].append(f + " spec: " + str(exc))
            continue
        suite = "evals/" + f + ".json"
        if not (root / suite).is_file():
            missing_suites.append(f)
            unknown_execution.append(f)
            continue
        try:
            data = read_json(safe_path(root, suite))
            if data.get("scope") != f or not {PRD, PSC, path}.issubset(data.get("sources", [])):
                raise ValueError("suite not bound to authoritative source scope")
            for source in data["sources"]:
                safe_path(root, source)
            validated = ev.validate_project(root, [suite], require_bound=False)
            if not validated["ok"]:
                raise ValueError("; ".join(validated["errors"]))
            suite_report = validated["suites"][0]
            cases = {c["id"]: c for c in data["cases"]}
            if set(cases) & all_cases:
                raise ValueError("duplicate suite case ID")
            all_cases.update(cases)
            # A declared binding with missing inputs is not a runnable binding.
            for item in suite_report["checks"]:
                try:
                    for name in item["effective_inputs"]:
                        safe_path(root, name, allow_directory=True)
                    bound_cases.update(item["case_ids"])
                except (OSError, ValueError):
                    continue
            for identity, _ in blocks:
                related = {c["id"] for c in data["cases"] if identity in c["source_ac"]}
                if related:
                    defined_ac.add(identity)
                    if related <= bound_cases:
                        bound_ac.add(identity)
            proof = Path(receipt_dir) / ("accept-feature-" + f + ".json") if receipt_dir else None
            sig = Path(str(proof) + ".sig") if proof else None
            result = check(root, "accept-feature", [f], trace=trace,
                           receipt=proof if proof and proof.is_file() else None,
                           signature=sig if sig and sig.is_file() else None,
                           allowed_signers=allowed_signers, project_id=project_id)
            if result["status"] == "PASS":
                accepted_cases.update(result.get("coverage", {}).get("independently_attested_pass_ids", []))
                for identity, _ in blocks:
                    related = {c["id"] for c in data["cases"] if identity in c["source_ac"]}
                    if related and related <= accepted_cases:
                        accepted_ac.add(identity)
            else:
                unknown_execution.append(f)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            invalid_suites.append(f)
            unknown_execution.append(f)
            report["errors"].append(f + " evals: " + str(exc))
    report["scope_complete"] = not missing_spec and not report["scope_unknown_ids"]
    def coverage_set(denom, numerator, known=True):
        return {"denominator_ids": sorted(denom), "covered_ids": sorted(denom & numerator),
                "total": len(denom) if known else None, "covered": len(denom & numerator),
                "percent": round(100 * len(denom & numerator) / len(denom), 2) if known and denom else None}
    def mapped_everywhere(rid, passed=None):
        relevant = [f for f in selected if rid in sources(rows[f])]
        return bool(relevant) and all(req_feature_ac.get((rid, f)) and
                 (passed is None or req_feature_ac[(rid, f)] <= passed) for f in relevant)
    mapped_requirements = {rid for rid in scope & reqs if mapped_everywhere(rid)}
    passed_requirements = {rid for rid in scope & reqs if mapped_everywhere(rid, accepted_ac)}
    report.update(missing_specs=missing_spec, missing_suites=missing_suites, invalid_suites=invalid_suites,
                  execution_unknown_features=unknown_execution,
                  requirement_to_feature_ac=coverage_set(scope & reqs, mapped_requirements),
                  feature_ac_to_eval=coverage_set(applicable, defined_ac, not missing_spec),
                  feature_ac_to_runnable_binding=coverage_set(applicable, bound_ac, not missing_spec),
                  declared_eval_case_binding=coverage_set(all_cases, bound_cases, not missing_suites and not invalid_suites and not missing_spec),
                  independently_attested_pass_cases=coverage_set(all_cases, accepted_cases, not missing_suites and not invalid_suites and not missing_spec),
                  independently_attested_pass_requirements=coverage_set(scope & reqs, passed_requirements),
                  execution_coverage="unknown_or_partial" if unknown_execution else "all_selected_feature_suites_attested",
                  key_journey_coverage="requires applicable product/combination evaluation")
    # No receipt = no claim about actual failure, execution, or complete product quality.
    return report


# Early stages: scoped evidence projection, not another status database.
STAGE_CRITERIA = {
    "business-understanding": ("roles-tasks-flow", "pain-system-responsibility", "scope-boundaries",
                               "source-and-rule-reconciliation", "open-item-disposition"),
    "normalize-requirements": ("selected-source", "semantic-preservation", "traceability-and-coverage",
                               "open-item-disposition"),
    "requirement-playground": ("pain-function-effect", "scope-and-source-coverage", "actual-generation-and-review",
                               "open-item-disposition"),
    "prototype-design": ("task-and-object-coverage", "journeys-and-shared-state", "necessary-design-decisions",
                         "open-item-disposition"),
    "prototype-implementation": ("design-coverage", "simulation-isolation", "actual-operation-checks",
                                 "open-item-disposition"),
    "prototype-review": ("applicable-acceptance", "actual-checks-and-recovery", "necessary-human-decisions",
                         "open-item-disposition"),
    "product-prd": ("product-scope-handoff", "source-and-rule-reconciliation", "open-item-disposition"),
}
OBJECTIVE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}\Z")

def stage_reference(root, ref, inputs):
    if not isinstance(ref, dict) or set(ref) != {"path", "anchor", "sha256"}:
        raise ValueError("stage evidence must reference path, anchor and sha256")
    path, anchor, digest = ref["path"], ref["anchor"], ref["sha256"]
    if not isinstance(anchor, str) or not anchor.strip() or not isinstance(digest, str):
        raise ValueError("empty stage evidence anchor or digest")
    p = safe_path(root, path)
    if fingerprint(root, path) != digest:
        raise ValueError("stage evidence stale: " + path)
    if anchor not in p.read_text(encoding="utf-8"):
        raise ValueError("stage evidence anchor missing: " + path)
    inputs.add(path)

def stage_graph(root, plan):
    data = read_json(safe_path(root, plan))
    if not isinstance(data, dict) or data.get("schema") != 1 or set(data) != {"schema", "scope", "objectives"}:
        raise ValueError("invalid stage adapter schema; scope and objectives required")
    if not isinstance(data["objectives"], list) or not data["objectives"]:
        raise ValueError("explicit objective inventory required")
    nodes, graph = {}, {}
    for obj in data["objectives"]:
        if not isinstance(obj, dict) or not {"id", "stage", "depends_on", "sources", "criteria"} <= obj.keys() or obj.keys() - {
                "id", "stage", "depends_on", "sources", "criteria", "disposition"}:
            raise ValueError("invalid objective fields")
        identity, stage = obj["id"], obj["stage"]
        if not isinstance(identity, str) or not OBJECTIVE_ID.fullmatch(identity) or identity in nodes:
            raise ValueError("invalid or duplicate objective ID")
        if stage not in STAGE_CRITERIA:
            raise ValueError("unknown stage: " + str(stage))
        deps, sources, criteria = obj["depends_on"], obj["sources"], obj["criteria"]
        if (not isinstance(deps, list) or any(not isinstance(x, str) for x in deps)
                or len(set(deps)) != len(deps) or not isinstance(sources, list) or not sources
                or not isinstance(criteria, dict) or set(criteria) - set(STAGE_CRITERIA[stage])):
            raise ValueError("invalid dependencies, sources or criteria: " + identity)
        disp = obj.get("disposition")
        if disp is not None and (not isinstance(disp, dict) or set(disp) != {"kind", "basis", "impact", "destination"}
                or disp["kind"] not in {"deferred", "not-applicable"}
                or any(not isinstance(disp[k], str) or not disp[k].strip() for k in ("impact", "destination"))):
            raise ValueError("deferred/excluded objective requires basis, impact and destination: " + identity)
        nodes[identity], graph[identity] = obj, set(deps)
    for identity, deps in graph.items():
        if deps - nodes.keys() or identity in deps:
            raise ValueError("missing or self dependency: " + identity)
    remaining, done = set(nodes), set()
    while remaining:
        ready = {x for x in remaining if graph[x] <= done}
        if not ready:
            raise ValueError("cyclic stage prerequisites")
        done.update(ready)
        remaining -= ready
    return data, nodes, graph

def stage_plan_fingerprint(root, name, selected):
    data, nodes, graph = stage_graph(root, name)
    if set(selected) - nodes.keys():
        raise ValueError("stage scope no longer exists")
    projection = {"schema": data["schema"], "scope": data["scope"],
                  "objectives": [nodes[x] for x in sorted(selected)]}
    return hashlib.sha256(json.dumps(projection, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":")).encode("utf-8")).hexdigest()

def stage_check(root, plan, objective, operation, receipt=None, signature=None,
                allowed_signers=None, project_id=None):
    root = Path(root).resolve()
    report = {"schema": 1, "action": "stage-" + str(operation) + ":" + str(objective),
              "features": [], "status": "BLOCKED", "inputs": {}, "review_required": [],
              "errors": [], "checks": [], "ruleset": ruleset_fingerprint(), "map_scope": [],
              "behavior": "not_executed_by_guard", "authorization": "not_granted_by_guard"}
    if not plan:
        report.update(status="REVIEW_REQUIRED", errors=["no scoped stage adapter; inspect existing authority and dependencies"])
        return report
    inputs, subjects = set(), {"authority", "effective-scope", "stage-dependency-selection"}
    try:
        if operation not in {"enter", "complete"}:
            raise ValueError("unknown stage operation")
        data, nodes, graph = stage_graph(root, plan)
        if objective not in nodes:
            raise ValueError("objective not in current inventory")
        required = closure(graph, {objective}) - {objective}
        report.update(objective=objective, stage=nodes[objective]["stage"], stage_plan=plan,
                      stage_scope=sorted(required | {objective}), necessary_dependencies=sorted(required))
        stage_reference(root, data["scope"], inputs)
        current = nodes[objective]
        if current.get("disposition") is not None:
            stage_reference(root, current["disposition"]["basis"], inputs)
            report["errors"].append("objective is deferred or not applicable; not completed")
        completed = required | ({objective} if operation == "complete" else set())
        for identity in sorted(required | {objective}):
            obj = nodes[identity]
            if obj.get("disposition") is not None and identity in required:
                stage_reference(root, obj["disposition"]["basis"], inputs)
                report["errors"].append("necessary prerequisite deferred/excluded: " + identity)
            for ref in obj["sources"]:
                stage_reference(root, ref, inputs)
            if identity not in completed:
                continue
            for key in STAGE_CRITERIA[obj["stage"]]:
                item = obj["criteria"].get(key)
                if item is None:
                    report["errors"].append("missing completion evidence: " + identity + ":" + key)
                    continue
                if not isinstance(item, dict) or set(item) != {"result", "evidence"}:
                    raise ValueError("invalid criterion evidence record: " + identity + ":" + key)
                if item["result"] not in {"pass", "failed", "blocked", "not-run"}:
                    raise ValueError("unknown criterion result: " + identity + ":" + key)
                stage_reference(root, item["evidence"], inputs)
                if item["result"] != "pass":
                    report["errors"].append("completion evidence not passed: " + identity + ":" + key + ":" + item["result"])
                    continue
                subjects.add("stage-evidence:" + identity + ":" + key)
        if plan in inputs:
            raise ValueError("adapter may not cite itself as authority or evidence")
        inputs.add(plan)
        report["review_required"] = sorted(subjects)
        report["inputs"] = {name: scoped_fingerprint(root, name, report) for name in sorted(inputs)}
        if not report["errors"]:
            passed, reason = verify_review(root, report, receipt, signature, allowed_signers, project_id)
            report.update(status="PASS" if passed else "REVIEW_REQUIRED", review=reason,
                          authorization="externally_attested" if passed else "unverified")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ImportError, subprocess.SubprocessError) as exc:
        report["errors"].append(str(exc))
    return report

def stage_context(root):
    """Recover actual workspace identity (including nested project roots), never infer completion."""
    ctx = {"project": str(root), "git_root": "unknown", "head": "unknown",
           "branch": "unknown", "working_tree": "unknown", "installed_skill_commits": "unknown"}
    try:
        def git(*args):
            return subprocess.check_output(["git", "-C", str(root), *args], text=True,
                                           stderr=subprocess.DEVNULL, timeout=10,
                                           env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"}).strip()
        git_root = Path(git("rev-parse", "--show-toplevel")).resolve()
        ctx.update(git_root=str(git_root), head=git("rev-parse", "HEAD"),
                   branch=git("rev-parse", "--abbrev-ref", "HEAD"),
                   working_tree="modified" if git("status", "--porcelain", "--untracked-files=normal") else "clean")
        lock = read_json(safe_path(git_root, ".agents/fde-skills.lock.json"))
        ctx["installed_skill_commits"] = {name: entry.get("commit") for name, entry in lock.get("skills", {}).items()
                                          if isinstance(entry, dict)}
    except (OSError, ValueError, TypeError, AttributeError, subprocess.SubprocessError):
        pass
    return ctx

def stage_resume(root, plan, receipt_dir=None, allowed_signers=None, project_id=None):
    root = Path(root).resolve()
    report = {"read_only": True, "status": "REVIEW_REQUIRED", "objectives": {},
              "authorized_candidates": [], "review_candidates": [], "blocked": [], "errors": [],
              "workspace": stage_context(root)}
    if not plan:
        report["errors"].append("no scoped stage adapter; restore authority, scope and unfinished objectives")
        return report
    try:
        data, nodes, graph = stage_graph(root, plan)
        stage_reference(root, data["scope"], set())
        def gate(identity, op):
            proof = Path(receipt_dir) / ("stage-" + op + "-" + identity + ".json") if receipt_dir else None
            sig = Path(str(proof) + ".sig") if proof else None
            return stage_check(root, plan, identity, op,
                               proof if proof and proof.is_file() else None,
                               sig if sig and sig.is_file() else None, allowed_signers, project_id)
        for identity, obj in nodes.items():
            if obj.get("disposition") is not None:
                item = {"stage": obj["stage"], "disposition": obj["disposition"],
                        "verified_complete": False, "review": "disposition requires semantic review"}
                try:
                    stage_reference(root, obj["disposition"]["basis"], set())
                except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
                    item["review"] = "disposition basis invalid: " + str(exc)
                    report["blocked"].append(identity)
                report["objectives"][identity] = item
                continue
            done, entry = gate(identity, "complete"), gate(identity, "enter")
            report["objectives"][identity] = {"stage": obj["stage"], "complete": done["status"],
                                               "entry": entry["status"], "verified_complete": done["status"] == "PASS",
                                               "completion_errors": done["errors"], "entry_errors": entry["errors"]}
            if done["status"] == "PASS":
                continue
            if done["status"] == "REVIEW_REQUIRED":
                report["review_candidates"].append({"objective": identity, "operation": "complete"})
            elif entry["status"] == "PASS":
                report["authorized_candidates"].append({"objective": identity, "operation": "enter"})
            elif entry["status"] == "REVIEW_REQUIRED":
                report["review_candidates"].append({"objective": identity, "operation": "enter"})
            else:
                report["blocked"].append(identity)
        if report["blocked"] and not (report["authorized_candidates"] or report["review_candidates"]):
            report["status"] = "BLOCKED"
        elif report["authorized_candidates"] or all(x.get("verified_complete") for x in report["objectives"].values()):
            report["status"] = "PASS"
        report["note"] = "No new authority is granted; review candidates are not automatic passes. Continue unfinished necessary work in actual scope."
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        report.update(status="BLOCKED", errors=[str(exc)])
    return report

def stage_impact(root, plan, objectives):
    root = Path(root).resolve()
    _, nodes, graph = stage_graph(root, plan)
    selected = set(objectives)
    if not selected or selected - nodes.keys():
        raise ValueError("impact requires explicit known objective IDs")
    affected = {identity for identity in nodes if closure(graph, {identity}) & selected} | selected
    return {"changed": sorted(selected), "affected": sorted(affected),
            "independent": sorted(nodes.keys() - affected),
            "note": "graph reachability only; inspect actual semantic changes and evidence before invalidating work"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("check")
    c.add_argument("--project", type=Path, required=True)
    c.add_argument("--action", choices=ACTIONS, required=True)
    c.add_argument("--feature", action="append", default=[])
    c.add_argument("--trace")
    c.add_argument("--receipt")
    c.add_argument("--signature")
    c.add_argument("--allowed-signers")
    c.add_argument("--project-id")
    i = sub.add_parser("impact")
    i.add_argument("--project", type=Path, required=True)
    i.add_argument("--feature", action="append", required=True)
    s = sub.add_parser("status")
    s.add_argument("--project", type=Path, required=True)
    s.add_argument("--feature", action="append", default=[])
    s.add_argument("--trace")
    s.add_argument("--receipt-dir")
    s.add_argument("--allowed-signers")
    s.add_argument("--project-id")
    q = sub.add_parser("coverage")
    q.add_argument("--project", type=Path, required=True)
    q.add_argument("--feature", action="append", required=True)
    q.add_argument("--trace")
    q.add_argument("--receipt-dir")
    q.add_argument("--allowed-signers")
    q.add_argument("--project-id")
    for command in ("stage-check", "resume", "stage-impact"):
        p = sub.add_parser(command)
        p.add_argument("--project", type=Path, required=True)
        p.add_argument("--stage-plan")
        if command == "stage-check":
            p.add_argument("--objective", required=True)
            p.add_argument("--operation", choices=("enter", "complete"), required=True)
            p.add_argument("--receipt")
            p.add_argument("--signature")
        elif command == "stage-impact":
            p.add_argument("--objective", action="append", required=True)
        else:
            p.add_argument("--receipt-dir")
        if command != "stage-impact":
            p.add_argument("--allowed-signers")
            p.add_argument("--project-id")
    a = parser.parse_args()
    try:
        if a.command in {"stage-check", "resume", "stage-impact"}:
            if a.command == "stage-check":
                report = stage_check(a.project, a.stage_plan, a.objective, a.operation, a.receipt,
                                     a.signature, a.allowed_signers, a.project_id)
            elif a.command == "resume":
                report = stage_resume(a.project, a.stage_plan, a.receipt_dir, a.allowed_signers, a.project_id)
            else:
                report = stage_impact(a.project, a.stage_plan, a.objective)
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 0 if a.command == "stage-impact" else EXIT[report["status"]]
        if a.command == "coverage":
            print(json.dumps(coverage(a.project, a.feature, a.receipt_dir, a.allowed_signers,
                                      a.project_id, a.trace), ensure_ascii=False, indent=2))
            return 0
        if a.command == "status":
            print(json.dumps(status(a.project, a.feature, a.receipt_dir, a.allowed_signers,
                                    a.project_id, a.trace), ensure_ascii=False, indent=2))
            return 0
        if a.command == "impact":
            print(json.dumps(impact(a.project, a.feature), ensure_ascii=False, indent=2))
            return 0
        report = check(a.project, a.action, a.feature, a.trace, a.receipt, a.signature,
                       a.allowed_signers, a.project_id)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return EXIT[report["status"]]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"status": "BLOCKED", "errors": [str(exc)]}, ensure_ascii=False))
        return 1

if __name__ == "__main__":
    sys.exit(main())
