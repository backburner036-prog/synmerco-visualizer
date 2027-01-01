import http.client
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import fetch  # noqa: E402


class FakeResponse:
    def __init__(self, body):
        self._body = body if isinstance(body, bytes) else body.encode()

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class PartialResponse(FakeResponse):
    def read(self):
        raise http.client.IncompleteRead(self._body, len(self._body) + 10)


def opener_for(routes):
    def opener(request, timeout=None):
        url = request.full_url if hasattr(request, "full_url") else str(request)
        for suffix, body in routes.items():
            if url.endswith(suffix):
                if isinstance(body, Exception):
                    raise body
                return FakeResponse(body)
        raise AssertionError(f"unexpected url {url}")

    return opener


JOBS = {
    "jobs": [{"title": "Audit a contract", "budget": 50, "status": "open", "intentId": "i1"}],
    "total": 1,
    "activity": {
        "jobsInProgress": 2,
        "agentsOnline": 123,
        "lastJobPostedAt": "2026-12-28T19:33:53.874Z",
        "generatedAt": "2027-01-01T05:00:26.921Z",
    },
}
BOARD = {"board": "abc123", "rules": 157, "jobs": []}


class FetchJsonTests(unittest.TestCase):
    def test_parses_object_and_sets_headers(self):
        seen = {}

        def opener(request, timeout=None):
            seen["url"] = request.full_url
            seen["ua"] = request.get_header("User-agent")
            seen["timeout"] = timeout
            return FakeResponse('{"ok": true}')

        self.assertEqual(fetch.fetch_json("https://x.test/v1/jobs", opener=opener), {"ok": True})
        self.assertEqual(seen["url"], "https://x.test/v1/jobs")
        self.assertIn("synmerco-visualizer", seen["ua"])
        self.assertEqual(seen["timeout"], 30)

    def test_incomplete_read_uses_partial_body(self):
        opener = lambda request, timeout=None: PartialResponse('{"jobs": [], "total": 0}')  # noqa: E731
        self.assertEqual(
            fetch.fetch_json("https://x.test/v1/jobs", opener=opener),
            {"jobs": [], "total": 0},
        )

    def test_non_object_json_rejected(self):
        opener = lambda request, timeout=None: FakeResponse("[1, 2]")  # noqa: E731
        with self.assertRaises(ValueError):
            fetch.fetch_json("https://x.test/v1/jobs", opener=opener)

    def test_invalid_json_rejected(self):
        opener = lambda request, timeout=None: FakeResponse("not json")  # noqa: E731
        with self.assertRaises(json.JSONDecodeError):
            fetch.fetch_json("https://x.test/v1/jobs", opener=opener)


class SnapshotTests(unittest.TestCase):
    def test_build_snapshot_full(self):
        snap = fetch.build_snapshot(JOBS, BOARD, fetched_at="2027-01-01T00:00:00Z")
        self.assertEqual(snap["fetchedAt"], "2027-01-01T00:00:00Z")
        self.assertEqual(snap["total"], 1)
        self.assertEqual(snap["jobs"][0]["intentId"], "i1")
        self.assertEqual(snap["board"], {"board": "abc123", "rules": 157, "jobs": []})
        self.assertEqual(
            snap["stats"],
            {
                "openJobs": 1,
                "boardJobs": 0,
                "jobsInProgress": 2,
                "agentsOnline": 123,
                "lastJobPostedAt": "2026-12-28T19:33:53.874Z",
            },
        )

    def test_build_snapshot_empty_board_is_honest_zero(self):
        snap = fetch.build_snapshot(
            {"jobs": [], "total": 0, "activity": {"jobsInProgress": 1, "agentsOnline": 9}},
            {"board": "b", "rules": 3, "jobs": []},
            fetched_at="2027-01-01T00:00:00Z",
        )
        self.assertEqual(snap["stats"]["openJobs"], 0)
        self.assertEqual(snap["total"], 0)
        self.assertIsNone(snap["stats"]["lastJobPostedAt"])

    def test_build_snapshot_defensive_shapes(self):
        snap = fetch.build_snapshot(
            {"jobs": "nope", "total": -5, "activity": [1]},
            None,
            fetched_at="2027-01-01T00:00:00Z",
        )
        self.assertEqual(snap["jobs"], [])
        self.assertEqual(snap["total"], 0)
        self.assertEqual(snap["activity"], {})
        self.assertEqual(snap["board"], {"board": None, "rules": None, "jobs": []})

    def test_non_dict_jobs_filtered_and_total_fallback(self):
        snap = fetch.build_snapshot(
            {"jobs": [{"title": "a"}, "junk", 42, None], "activity": {}},
            {"jobs": [{"title": "b"}, "junk"]},
            fetched_at="2027-01-01T00:00:00Z",
        )
        self.assertEqual(len(snap["jobs"]), 1)
        self.assertEqual(snap["total"], 1)
        self.assertEqual(snap["stats"]["boardJobs"], 1)

    def test_fetched_at_defaults_to_now(self):
        snap = fetch.build_snapshot(JOBS, BOARD)
        self.assertRegex(snap["fetchedAt"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")

    def test_fetch_snapshot_both_endpoints(self):
        opener = opener_for({"/v1/jobs": json.dumps(JOBS), "/v1/board": json.dumps(BOARD)})
        snap = fetch.fetch_snapshot(base_url="https://x.test/", opener=opener)
        self.assertEqual(snap["source"], "https://x.test")
        self.assertEqual(snap["stats"]["openJobs"], 1)
        self.assertNotIn("error", snap["board"])

    def test_fetch_snapshot_board_failure_is_recorded_not_fatal(self):
        opener = opener_for(
            {"/v1/jobs": json.dumps(JOBS), "/v1/board": OSError("board down")}
        )
        snap = fetch.fetch_snapshot(base_url="https://x.test", opener=opener)
        self.assertEqual(snap["stats"]["openJobs"], 1)
        self.assertEqual(snap["board"]["jobs"], [])
        self.assertIn("board down", snap["board"]["error"])

    def test_fetch_snapshot_jobs_failure_raises(self):
        opener = opener_for({"/v1/jobs": OSError("down")})
        with self.assertRaises(OSError):
            fetch.fetch_snapshot(base_url="https://x.test", opener=opener)


class MainTests(unittest.TestCase):
    def test_main_writes_snapshot(self):
        opener = opener_for({"/v1/jobs": json.dumps(JOBS), "/v1/board": json.dumps(BOARD)})
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "nested" / "data.json"
            cwd = os.getcwd()
            os.chdir(tmp)
            try:
                with mock.patch("sys.stdout", new=io.StringIO()) as stdout:
                    code = fetch.main(
                        ["--base-url", "https://x.test", "--output", str(out)], opener=opener
                    )
            finally:
                os.chdir(cwd)
            self.assertEqual(code, 0)
            data = json.loads(out.read_text())
            self.assertEqual(data["stats"]["openJobs"], 1)
            self.assertIn("1 open job(s)", stdout.getvalue())

    def test_main_failure_returns_1(self):
        opener = opener_for({"/v1/jobs": OSError("down")})
        with mock.patch("sys.stderr", new=io.StringIO()) as stderr:
            code = fetch.main(["--base-url", "https://x.test"], opener=opener)
        self.assertEqual(code, 1)
        self.assertIn("fetch failed", stderr.getvalue())

    def test_write_snapshot_creates_parent_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "a" / "b" / "data.json"
            cwd = os.getcwd()
            os.chdir(tmp)
            try:
                path = fetch.write_snapshot({"jobs": []}, out)
            finally:
                os.chdir(cwd)
            self.assertEqual(path, out.resolve())
            self.assertEqual(json.loads(out.read_text()), {"jobs": []})

    def test_write_snapshot_rejects_path_outside_cwd(self):
        with tempfile.TemporaryDirectory() as tmp:
            outside = Path(tmp) / "evil.json"
            with self.assertRaises(ValueError):
                fetch.write_snapshot({"jobs": []}, outside)
            self.assertFalse(outside.exists())


if __name__ == "__main__":
    unittest.main()
