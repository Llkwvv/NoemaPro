import unittest
from audit_profile import audit

def synthetic():
    cases = [{"id": str(i), "rating": v} for i, v in enumerate(
        ["喜欢", "喜欢", "不喜欢", "无感", "未评价"])]
    evidence = {"schema": 1, "cases": cases, "controlled_experiments": [{"id": "cv"}]}
    predictions = {"schema": 1, "batches": [
        {"id": "p", "status": "evaluated", "items": [
            {"id": str(i), "prediction": v} for i, v in enumerate(
                ["喜欢", "无感", "喜欢", "无感"])]},
        {"id": "pending", "status": "paused_unrated", "items": [
            {"id": "4", "prediction": "无感"}]}]}
    manifest = {"schema": 1, "distribution": False, "counts": {
        "cases": 5, "like": 2, "neutral": 1, "dislike": 1,
        "controlled_experiments": 1, "scored_predictions": 4, "correct": 2}}
    return manifest, evidence, predictions

class ProfileAudit(unittest.TestCase):
    def test_actual_metrics(self):
        result = audit(*synthetic())
        self.assertEqual(result["matrix"], [[1, 0, 1], [1, 1, 0], [0, 0, 0]])
        self.assertEqual(result["accuracy_scored"], .5)
        self.assertEqual(result["positive_precision"], .5)
        self.assertEqual(result["positive_recall_scored"], .5)
        self.assertEqual(result["majority_baseline_scored"], .5)
        self.assertEqual(result["coverage"], 1)

    def test_duplicate_and_counts_fail(self):
        m, e, p = synthetic()
        e["cases"].append(e["cases"][0])
        with self.assertRaises(ValueError):
            audit(m, e, p)
        m, e, p = synthetic()
        m["counts"]["correct"] = 3
        with self.assertRaises(ValueError):
            audit(m, e, p)

    def test_pending_cannot_be_claimed_evaluated(self):
        m, e, p = synthetic()
        p["batches"][1]["status"] = "evaluated"
        with self.assertRaises(ValueError):
            audit(m, e, p)

    def test_abstention_does_not_inflate_all_accuracy(self):
        m, e, p = synthetic()
        p["batches"][0]["items"][2]["prediction"] = "弃权"
        m["counts"]["scored_predictions"] = 3
        r = audit(m, e, p)
        self.assertAlmostEqual(r["accuracy_scored"], 2/3)
        self.assertEqual(r["accuracy_all"], .5)
        self.assertEqual(r["coverage"], .75)

    def test_distribution_not_authorized(self):
        m, e, p = synthetic()
        m["distribution"] = True
        with self.assertRaises(ValueError):
            audit(m, e, p)

if __name__ == "__main__":
    unittest.main()
