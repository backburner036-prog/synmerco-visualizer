#!/usr/bin/env python3
"""Fetch public Synmerco board data into data/data.json.

Public endpoints only (no login, no API key):
  GET {base}/v1/jobs   -> {jobs, total, activity{...}}
  GET {base}/v1/board  -> {board, rules, jobs}

Job objects are stored as returned by the API. The dashboard renders them
defensively, so this script never invents fields the API did not send.
Standard library only.
"""

import argparse
import http.client
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_BASE_URL = "https://synmerco-escrow.onrender.com"
USER_AGENT = "synmerco-visualizer/1.0 (+https://github.com/backburner036-prog/synmerco-visualizer)"


def fetch_json(url, opener=urllib.request.urlopen, timeout=30):
    """GET *url* and parse the JSON body. Raises on HTTP/parse errors."""
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
            "Connection": "close",
        },
    )
    with opener(request, timeout=timeout) as response:
        try:
            raw = response.read()
        except http.client.IncompleteRead as exc:
            # The API sometimes closes the chunked stream early; the partial
            # body is still complete JSON in practice, and json.loads below
            # will reject it loudly if it is not.
            raw = exc.partial
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError(f"expected a JSON object from {url}, got {type(data).__name__}")
    return data


def _job_list(payload):
    jobs = payload.get("jobs")
    if not isinstance(jobs, list):
        return []
    return [job for job in jobs if isinstance(job, dict)]


def build_snapshot(jobs_payload, board_payload, base_url=DEFAULT_BASE_URL, fetched_at=None):
    """Normalize the two API payloads into the committed snapshot shape."""
    jobs = _job_list(jobs_payload)
    total = jobs_payload.get("total")
    if not isinstance(total, int) or total < 0:
        total = len(jobs)
    activity = jobs_payload.get("activity")
    if not isinstance(activity, dict):
        activity = {}

    board = {"board": None, "rules": None, "jobs": []}
    if isinstance(board_payload, dict):
        board = {
            "board": board_payload.get("board"),
            "rules": board_payload.get("rules"),
            "jobs": _job_list(board_payload),
        }

    if fetched_at is None:
        fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    return {
        "fetchedAt": fetched_at,
        "source": base_url,
        "total": total,
        "jobs": jobs,
        "activity": activity,
        "board": board,
        "stats": {
            "openJobs": len(jobs),
            "boardJobs": len(board["jobs"]),
            "jobsInProgress": activity.get("jobsInProgress"),
            "agentsOnline": activity.get("agentsOnline"),
            "lastJobPostedAt": activity.get("lastJobPostedAt"),
        },
    }


def fetch_snapshot(base_url=DEFAULT_BASE_URL, opener=urllib.request.urlopen):
    """Fetch both endpoints. /v1/jobs is required; /v1/board is best-effort."""
    base = base_url.rstrip("/")
    jobs_payload = fetch_json(f"{base}/v1/jobs", opener=opener)
    try:
        board_payload = fetch_json(f"{base}/v1/board", opener=opener)
    except Exception as exc:  # board is supplementary; keep the snapshot honest
        board_payload = {"board": None, "rules": None, "jobs": [], "error": str(exc)}
    snapshot = build_snapshot(jobs_payload, board_payload, base_url=base)
    if "error" in board_payload:
        snapshot["board"]["error"] = board_payload["error"]
    return snapshot


def write_snapshot(snapshot, output_path):
    # Restrict writes to the current working directory: --output comes from
    # CLI arguments, which an LLM or caller could point anywhere.
    root = os.path.realpath(os.getcwd())
    target = os.path.realpath(str(output_path))
    if target != root and not target.startswith(root + os.sep):
        raise ValueError(f"output path must stay inside the working directory: {output_path}")
    path = Path(target)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def main(argv=None, opener=urllib.request.urlopen):
    parser = argparse.ArgumentParser(description="Fetch public Synmerco board data.")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument(
        "--output",
        default=str(Path(__file__).resolve().parent.parent / "data" / "data.json"),
    )
    args = parser.parse_args(argv)
    try:
        snapshot = fetch_snapshot(base_url=args.base_url, opener=opener)
    except Exception as exc:
        print(f"fetch failed: {exc}", file=sys.stderr)
        return 1
    path = write_snapshot(snapshot, args.output)
    print(
        f"wrote {path}: {snapshot['stats']['openJobs']} open job(s), "
        f"total={snapshot['total']}, fetchedAt={snapshot['fetchedAt']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
