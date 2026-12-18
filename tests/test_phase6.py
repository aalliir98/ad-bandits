import json
import threading
import unittest
from http.client import HTTPConnection

from adlab.dashboard.__main__ import DETAILS, OUTPUT, page, server
from adlab.dashboard.data import DEFAULT, NAMES, archive, compare, validate
from adlab.evaluation.benchmark import measure
from adlab.experiment import simulate
from adlab.policies import LinUCB
from adlab.world import WINDOW


class DashboardModelTests(unittest.TestCase):
    def test_dashboard_matches_existing_simulator(self):
        config = dict(DEFAULT, days=4, per_day=100, policies=["LinUCB", "Random"])
        answer = compare(config)
        self.assertEqual(answer, compare(config))
        run = simulate(LinUCB(), days=4, per_day=100, seed=42)
        final, curve = measure(run, 4)
        self.assertEqual(answer["results"][0]["final"], final)
        self.assertEqual(answer["results"][0]["curve"], curve)
        reverse = compare(dict(config, policies=["Random", "LinUCB"]))
        self.assertEqual(answer["results"], reverse["results"][::-1])

    def test_every_policy_and_feedback_mode(self):
        for mode in ("immediate", "same_day", "delayed"):
            config = dict(DEFAULT, policies=list(NAMES), mode=mode, days=3, per_day=60)
            for row in compare(config)["results"]:
                final = row["final"]
                self.assertEqual(len(row["history"]), 3 + (WINDOW if mode == "delayed" else 0))
                self.assertEqual(row["history"][-1]["pending"], 0)
                self.assertEqual(row["history"][-1]["known"], final["installs"])
                self.assertEqual(row["history"][2]["known"], final["known_at_stop"])
                self.assertAlmostEqual(sum(v for k, v in final.items() if k.startswith("share_")), 100)
                if row["policy"] == "Oracle":
                    self.assertEqual(final["regret"], 0)

    def test_correction_is_local_to_contextual_policies(self):
        config = dict(DEFAULT, policies=["ContextualTS", "LinUCB", "Random"],
                      days=2, per_day=30, alpha=0, scale=.01)
        baseline = compare(config)["results"][-1]
        for method in ("joint", "survival", "weighted", "mature", "naive"):
            with self.subTest(method=method):
                results = compare(dict(config, correction=method))["results"]
                self.assertEqual(results[-1], baseline)
                json.dumps(results, allow_nan=False)

    def test_invalid_settings(self):
        for change in (dict(days=0), dict(seed=True), dict(per_day=1.5),
                       dict(alpha=float("nan")), dict(epsilon=1.1), dict(scale=0),
                       dict(extra=1), dict(mode="unknown"), dict(policies=[]),
                       dict(policies=["Random"]*2), dict(policies=["new"]),
                       dict(policies=["Greedy"], correction="weighted"),
                       dict(mode="immediate", correction="joint"),
                       dict(days=30, per_day=3000)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate({**DEFAULT, **change})
        for config in (None, {}, []):
            with self.assertRaises(ValueError):
                validate(config)

    def test_bundled_results_and_links(self):
        self.assertTrue(all(path.is_file() for path in DETAILS.values()))
        html = OUTPUT.read_text(encoding="utf-8")
        raw = html.split('<script id="data" type="application/json">')[1].split("</script>")[0]
        saved = json.loads(raw)
        self.assertFalse(saved["live"])
        self.assertEqual(saved["archive"], archive())
        self.assertEqual(saved["defaults"], DEFAULT)
        self.assertEqual(len(saved["scenarios"]), 5)
        for scenario in saved["scenarios"]:
            validate(scenario["config"])
            self.assertEqual([r["policy"] for r in scenario["results"]], list(NAMES))
        self.assertNotIn("__SCRIPT__", html)
        self.assertNotIn("__CSS__", html)


class LocalServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server(0, page({"message": "</script>"}, True))
        cls.worker = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.worker.join()

    def request(self, path, body=None, **headers):
        client = HTTPConnection("127.0.0.1", self.httpd.server_port, timeout=10)
        try:
            headers.setdefault("Content-Type", "application/json")
            client.request("GET" if body is None else "POST", path, body, headers)
            response = client.getresponse()
            return response.status, response.read()
        finally:
            client.close()

    def test_local_routes(self):
        status, html = self.request("/")
        self.assertEqual(status, 200)
        self.assertIn(b"\\u003c/script>", html)
        self.assertEqual(self.request("/../README.md")[0], 404)
        for path in DETAILS:
            self.assertEqual(self.request(path)[0], 200)

    def test_simulation_and_bad_requests(self):
        endpoint = "/api/simulate"
        config = dict(DEFAULT, days=1, per_day=10, policies=["EpsilonGreedy"], epsilon=.5)
        body = json.dumps(config)
        status, answer = self.request(endpoint, body)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(answer), compare(config))
        self.assertEqual(self.request(endpoint, "{")[0], 400)
        self.assertEqual(self.request(endpoint, "[]")[0], 400)
        self.assertEqual(self.request(endpoint, "x"*5000)[0], 413)
        self.assertEqual(self.request(endpoint, body, Origin="https://example.com")[0], 403)
        self.assertEqual(self.request(endpoint, body, **{"Content-Type": "text/plain"})[0], 415)
        with self.httpd.slot:
            self.assertEqual(self.request(endpoint, body)[0], 429)
