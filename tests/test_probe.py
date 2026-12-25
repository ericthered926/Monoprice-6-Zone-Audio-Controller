"""Test of the probe tool."""
import subprocess
import sys

from conftest import ROOT


def test_probe_only_sends_queries(amp):
    result = subprocess.run(
        [sys.executable, ROOT / "tools/probe.py", str(amp.port), "--timeout", "0.3"],
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    for code in ("PA", "PR", "MU", "DT", "VO", "TR", "BS", "BL", "CH", "LS"):
        assert f"?11{code}" in result.stdout
    assert "10 codes answered, 0 of them undocumented" in result.stdout
    assert all(request.startswith("?") for request in amp.requests)
