#!/usr/bin/env python3
"""Read-only PAM profile consistency audit. Never fetches or prints evidence text."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

LABELS = ("喜欢", "无感", "不喜欢")
COUNT_KEYS = {"喜欢": "like", "无感": "neutral", "不喜欢": "dislike"}

def normalized(label):
    return "喜欢" if label == "非常喜欢" else label

def audit(manifest, evidence, predictions):
    if any(obj.get("schema") != 1 for obj in (manifest, evidence, predictions)):
        raise ValueError("unsupported schema")
    if manifest.get("distribution") is not False:
        raise ValueError("profile must be non-distributed")
    cases = {}
    for row in evidence["cases"]:
        ident, label = row["id"], normalized(row["rating"])
        if ident in cases or label not in LABELS + ("未评价",):
            raise ValueError("duplicate case or invalid rating")
        cases[ident] = label
    cvs = [r["id"] for r in evidence["controlled_experiments"]]
    if len(set(cvs)) != len(cvs):
        raise ValueError("duplicate controlled experiment")
    observed = Counter(cases.values())
    matrix = [[0] * len(LABELS) for _ in LABELS]
    seen = set()
    scored = correct = abstained = 0
    batches = set()
    for batch in predictions["batches"]:
        if batch["id"] in batches:
            raise ValueError("duplicate prediction batch")
        batches.add(batch["id"])
        if batch["status"] not in ("evaluated", "paused_unrated"):
            raise ValueError("unsupported batch status")
        for row in batch["items"]:
            ident = row["id"]
            key = (batch["id"], ident)
            if key in seen:
                raise ValueError("duplicate prediction")
            seen.add(key)
            label = normalized(row["prediction"])
            if label not in LABELS + ("弃权",):
                raise ValueError("invalid prediction")
            if batch["status"] != "evaluated":
                continue
            if ident not in cases or cases[ident] == "未评价":
                raise ValueError("evaluated prediction has no rated case")
            if label == "弃权":
                abstained += 1
                continue
            actual = cases[ident]
            matrix[LABELS.index(label)][LABELS.index(actual)] += 1
            scored += 1
            correct += int(label == actual)
    counts = {"cases": len(cases), "controlled_experiments": len(cvs),
              "scored_predictions": scored, "correct": correct}
    counts.update({key: observed[label] for label, key in COUNT_KEYS.items()})
    if any(manifest["counts"].get(k) != v for k, v in counts.items()):
        raise ValueError("manifest count mismatch")
    def ratio(n, d):
        return n / d if d else None
    columns = [sum(row[i] for row in matrix) for i in range(len(LABELS))]
    return {"counts": counts, "labels": LABELS, "matrix": matrix,
            "abstained": abstained, "coverage": ratio(scored, scored + abstained),
            "accuracy_scored": ratio(correct, scored),
            "accuracy_all": ratio(correct, scored + abstained),
            "positive_precision": ratio(matrix[0][0], sum(matrix[0])),
            "positive_recall_scored": ratio(matrix[0][0], columns[0]),
            "always_like_baseline_scored": ratio(columns[0], scored),
            "majority_baseline_scored": ratio(max(columns), scored)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile_dir", type=Path)
    args = parser.parse_args()
    try:
        objs = [json.loads((args.profile_dir / f).read_text(encoding="utf-8"))
                for f in ("manifest.json", "evidence.json", "predictions.json")]
        print(json.dumps(audit(*objs), ensure_ascii=True, sort_keys=True))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        # Do not print evidence, paths or malformed private input values.
        print("PAM audit failed: " + type(exc).__name__, file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    sys.exit(main())
