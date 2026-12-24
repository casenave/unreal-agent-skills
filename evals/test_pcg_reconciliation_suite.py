"""Offline PCG reconciliation tests, collected by existing portable-catalog CI."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
# Also run the reconciliation regression suite under existing CI discovery.
from test_pcg_reconciliation import ReconciliationTests  # noqa: F401
