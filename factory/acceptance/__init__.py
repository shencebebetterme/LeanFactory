"""Offline sign-off for weight releases, Iceberg upgrades and CCTP credits."""

from pathlib import Path

from ..projects import HERE

BASE = Path(__file__).resolve().parent
INTEGRATIONS = HERE / "integrations"
PROJECTS = {
    "rollout": ("lean-weight-sync", "lean-kv-cache"),
    "iceberg": ("lean-iceberg",),
    "credit": ("lean-cctp", "lean-stablecoin-ledger"),
}
CODES = {"accepted": 0, "refuted": 1, "pending": 3}
FIELDS = {"rollout": "releases", "iceberg": "snapshots", "credit": "credits"}
MAX_CASES = 128
MAX_FACTS = 1024
