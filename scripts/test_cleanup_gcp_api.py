"""Offline Mock API unit tests for scripts/cleanup_gcp_api.py (T01 safety gate)."""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cleanup_gcp_api as C  # noqa: E402


class MockGCP:
    def __init__(self, state: dict | None = None, on_before_delete=None):
        self.state = copy.deepcopy(state or {})
        self.writes: list[tuple[str, str]] = []
        self.on_before_delete = on_before_delete

    def __call__(self, method: str, url: str, body: dict | None = None) -> tuple[int, dict]:
        if method in ("POST", "DELETE", "PATCH", "PUT"):
            self.writes.append((method, url))
        if method == "GET":
            if "/clusters" in url:
                return 200, {"items": copy.deepcopy(self.state.get("clusters", []))}
            if url.endswith("/instances"):
                return 200, {"items": copy.deepcopy(self.state.get("instances", []))}
            if url.endswith("/disks"):
                return 200, {"items": copy.deepcopy(self.state.get("disks", []))}
            for k, suffix in (
                ("global_forwardingRules", "/global/forwardingRules"),
                ("regional_forwardingRules", "/forwardingRules"),
                ("global_targetHttpProxies", "/targetHttpProxies"),
                ("global_targetHttpsProxies", "/targetHttpsProxies"),
                ("global_urlMaps", "/urlMaps"),
                ("global_backendServices", "/global/backendServices"),
                ("regional_backendServices", "/backendServices"),
                ("global_healthChecks", "/healthChecks"),
                ("zonal_NEGs", "/networkEndpointGroups"),
                ("regional_addresses", "/regions/us-central1/addresses"),
                ("global_addresses", "/global/addresses"),
            ):
                if url.endswith(suffix):
                    return 200, {"items": copy.deepcopy(self.state.get(k, []))}
            # Direct selfLink GET
            for col in ("disks", "regional_addresses", "global_addresses", "global_forwardingRules", "regional_forwardingRules"):
                for item in self.state.get(col, []):
                    if item.get("selfLink") == url:
                        if self.on_before_delete:
                            self.on_before_delete(item, self.state)
                        return 200, copy.deepcopy(item)
            return 404, {}
        if method == "DELETE":
            if "/clusters/" in url:
                cname = url.rsplit("/", 1)[-1]
                before = len(self.state.get("clusters", []))
                self.state["clusters"] = [x for x in self.state.get("clusters", []) if x["name"] != cname]
                return (200, {}) if len(self.state["clusters"]) < before else (404, {})
            for col in list(self.state.keys()):
                if isinstance(self.state[col], list):
                    for i, it in enumerate(self.state[col]):
                        if it.get("selfLink") == url:
                            self.state[col].pop(i)
                            return 200, {}
            return 404, {}
        if method == "POST":
            if "/stop" in url:
                return 200, {}
            if "detachDisk" in url:
                return 200, {}
        return 404, {}


def sample_state() -> dict:
    base = "https://compute.googleapis.com/compute/v1/projects/k8s-learn-shy"
    return {
        "clusters": [{"name": "k8s-learn-gke", "id": "cl-1"}],
        "instances": [{"name": "k8s-mgr", "id": "vm-1", "status": "RUNNING", "selfLink": f"{base}/zones/us-central1-a/instances/k8s-mgr"}],
        "disks": [
            {"name": "k8s-mgr", "id": "dk-mgr", "sizeGb": "30", "users": [f"{base}/zones/us-central1-a/instances/k8s-mgr"], "selfLink": f"{base}/zones/us-central1-a/disks/k8s-mgr"},
            {"name": "my-personal-backup-disk", "id": "dk-bak", "sizeGb": "50", "users": [], "selfLink": f"{base}/zones/us-central1-a/disks/my-personal-backup-disk"},
            {"name": "rook-osd-1", "id": "dk-osd1", "sizeGb": "20", "users": [], "selfLink": f"{base}/zones/us-central1-a/disks/rook-osd-1"},
        ],
        "regional_addresses": [
            {"name": "shared-team-ip", "id": "ip-team", "selfLink": f"{base}/regions/us-central1/addresses/shared-team-ip"},
            {"name": "kubeforge-temp-ip", "id": "ip-lab", "selfLink": f"{base}/regions/us-central1/addresses/kubeforge-temp-ip"},
        ],
    }


class CleanupSafetyTest(unittest.TestCase):
    def test_default_is_read_only_zero_writes(self):
        mock = MockGCP(sample_state())
        rc = C.run_cli(["--project", "k8s-learn-shy"], api_fn=mock, sleep_fn=lambda _: None)
        self.assertEqual(rc, 0)
        self.assertEqual(mock.writes, [])

    def test_apply_requires_yes_and_explicit_project(self):
        mock = MockGCP(sample_state())
        rc_no_yes = C.run_cli(["--apply", "--project", "k8s-learn-shy"], api_fn=mock, sleep_fn=lambda _: None)
        self.assertEqual(rc_no_yes, 2)
        self.assertEqual(mock.writes, [])

        rc_no_proj = C.run_cli(["--apply", "--yes"], api_fn=mock, sleep_fn=lambda _: None)
        self.assertEqual(rc_no_proj, 2)
        self.assertEqual(mock.writes, [])

    def test_protects_unknown_backup_disk_and_unrelated_static_ip(self):
        mock = MockGCP(sample_state())
        rc = C.run_cli(["--apply", "--project", "k8s-learn-shy", "--yes"], api_fn=mock, sleep_fn=lambda _: None)
        self.assertEqual(rc, 0)
        written_urls = "\n".join(u for _, u in mock.writes)
        self.assertNotIn("my-personal-backup-disk", written_urls)
        self.assertNotIn("shared-team-ip", written_urls)
        self.assertNotIn("/disks/k8s-mgr", written_urls)
        self.assertIn("rook-osd-1", written_urls)
        self.assertIn("kubeforge-temp-ip", written_urls)
        self.assertIn("k8s-learn-gke", written_urls)

        # Idempotent re-run on already-cleaned state -> 0 writes (cluster/disk/ip gone, vm stopped)
        mock.state["instances"][0]["status"] = "TERMINATED"
        mock.writes.clear()
        rc2 = C.run_cli(["--apply", "--project", "k8s-learn-shy", "--yes"], api_fn=mock, sleep_fn=lambda _: None)
        self.assertEqual(rc2, 0)
        self.assertEqual(mock.writes, [])

    def test_reattached_or_replaced_disk_is_skipped(self):
        def mutate(item, _state):
            if item["name"] == "rook-osd-1":
                item["id"] = "dk-osd1-replaced"

        mock = MockGCP(sample_state(), on_before_delete=mutate)
        rc = C.run_cli(["--apply", "--project", "k8s-learn-shy", "--yes"], api_fn=mock, sleep_fn=lambda _: None)
        self.assertEqual(rc, 1)
        self.assertFalse(any(m == "DELETE" and "rook-osd-1" in u for m, u in mock.writes))

    def test_expired_and_cross_project_plan_rejected(self):
        mock = MockGCP(sample_state())
        with tempfile.TemporaryDirectory() as td:
            plan_path = Path(td) / "plan.json"
            expired = {
                "schemaVersion": 1,
                "generatedAt": (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat(),
                "project": "k8s-learn-shy",
                "zone": "us-central1-a",
                "cluster": "k8s-learn-gke",
                "vm": "k8s-mgr",
                "actions": [],
                "protected": [],
                "listErrors": [],
            }
            plan_path.write_text(json.dumps(expired), encoding="utf-8")
            self.assertEqual(C.run_cli(["--apply", "--project", "k8s-learn-shy", "--yes", "--plan", str(plan_path)], api_fn=mock), 2)
            self.assertEqual(C.run_cli(["--apply", "--project", "other-project", "--yes", "--plan", str(plan_path)], api_fn=mock), 2)
            self.assertEqual(mock.writes, [])


if __name__ == "__main__":
    unittest.main()
