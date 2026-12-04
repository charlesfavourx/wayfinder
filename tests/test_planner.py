import random
import unittest
from wayfinder import plan, CycleError, PlanError, render_html


class PlannerTests(unittest.TestCase):
    def test_diamond_critical_path(self):
        report = plan(
            {
                "tasks": [
                    {"id": "a", "duration": 2},
                    {"id": "b", "duration": 5, "depends_on": ["a"]},
                    {"id": "c", "duration": 2, "depends_on": ["a"]},
                    {"id": "d", "duration": 1, "depends_on": ["b", "c"]},
                ]
            }
        )
        self.assertEqual(report["makespan"], 8)
        rows = {t["id"]: t for t in report["tasks"]}
        self.assertEqual(rows["c"]["slack"], 3)
        self.assertEqual(
            {t["id"] for t in report["tasks"] if t["critical"]}, {"a", "b", "d"}
        )

    def test_resource_serialization(self):
        report = plan(
            {
                "resources": {"gpu": 1},
                "tasks": [
                    {"id": "a", "duration": 3, "resources": {"gpu": 1}},
                    {"id": "b", "duration": 4, "resources": {"gpu": 1}},
                ],
            }
        )
        self.assertEqual(report["makespan"], 7)
        self.assertEqual(report["dependency_lower_bound"], 4)
        self.assertEqual(report["utilization"]["gpu"], 1)

    def test_cycle_diagnostic(self):
        with self.assertRaises(CycleError) as raised:
            plan(
                {
                    "tasks": [
                        {"id": "a", "duration": 1, "depends_on": ["b"]},
                        {"id": "b", "duration": 1, "depends_on": ["a"]},
                    ]
                }
            )
        self.assertEqual(raised.exception.blocked, ["a", "b"])

    def test_impossible_capacity(self):
        with self.assertRaises(PlanError):
            plan(
                {
                    "resources": {"gpu": 1},
                    "tasks": [{"id": "a", "duration": 2, "resources": {"gpu": 2}}],
                }
            )

    def test_unknown_dependency(self):
        with self.assertRaises(PlanError):
            plan({"tasks": [{"id": "a", "duration": 1, "depends_on": ["missing"]}]})

    def test_order_invariance(self):
        tasks = [
            {"id": str(i), "duration": 2, "resources": {"cpu": 1}} for i in range(5)
        ]
        doc = {"resources": {"cpu": 2}, "tasks": tasks}
        first = plan(doc)
        random.Random(42).shuffle(tasks)
        self.assertEqual(first, plan(doc))

    def test_generated_dags_respect_dependencies_and_capacity(self):
        rng = random.Random(12)
        for trial in range(20):
            tasks = [
                {
                    "id": str(i),
                    "duration": rng.randint(1, 5),
                    "depends_on": [str(j) for j in range(i) if rng.random() < 0.15],
                    "resources": {"cpu": rng.randint(1, 2)},
                }
                for i in range(15)
            ]
            report = plan({"resources": {"cpu": 3}, "tasks": tasks})
            rows = {row["id"]: row for row in report["tasks"]}
            for task in tasks:
                for dep in task["depends_on"]:
                    self.assertGreaterEqual(rows[task["id"]]["start"], rows[dep]["end"])
            for tick in range(report["makespan"]):
                used = sum(
                    row["resources"]["cpu"]
                    for row in rows.values()
                    if row["start"] <= tick < row["end"]
                )
                self.assertLessEqual(used, 3)

    def test_empty(self):
        self.assertEqual(plan({"tasks": []})["makespan"], 0)

    def test_html_escapes_task_names(self):
        report = plan({"tasks": [{"id": "<script>alert(1)</script>", "duration": 2}]})
        rendered = render_html(report)
        self.assertNotIn("<script>", rendered)
        self.assertIn("&lt;script&gt;", rendered)

    def test_reject_boolean_duration(self):
        with self.assertRaises(PlanError):
            plan({"tasks": [{"id": "a", "duration": True}]})
