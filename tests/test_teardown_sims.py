"""
Regression and verification test suite for Teardown 3D Welding Simulators:
1. Hot-Tap In-Service Drilling Simulator (ASME B31.8 / API 1104 Annex B)
2. PQR Destructive Specimen Exploded Teardown (ASME IX QW-451 / API 1104 §5.6)
3. Multi-Pass Weld Bead & Heat Input Simulator (ASME IX QW-410/290 & EN 1011-2)
"""

import json
import subprocess
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / ".agents" / "skills" / "teardown"
SIMS_DIR = SKILL_DIR / "sims"
STATIC_SIMS_DIR = ROOT / "static" / "sims"
BUILD_OUT_DIR = ROOT / "teardown-out" / "dist"


def test_teardown_sims_source_structure():
    """Verify all machine directories and core files exist."""
    required_machines = ["hottap", "pqr-specimen", "multipass-weld"]
    required_shared_files = ["kin.js", "stage.js", "console.js", "live.js"]

    for m in required_machines:
        shared_dir = SIMS_DIR / f"{m}-shared"
        live_dir = SIMS_DIR / f"{m}-live"
        assert shared_dir.is_dir(), f"Missing {shared_dir}"
        assert live_dir.is_dir(), f"Missing {live_dir}"
        assert (live_dir / "main.js").is_file(), f"Missing main.js in {live_dir}"

        for f in required_shared_files:
            file_path = shared_dir / f
            assert file_path.is_file(), f"Missing {f} in {shared_dir}"


def test_hottap_kinematics_node_evaluation():
    """Verify Hot-Tap kinematic and PRCI thermal calculations via node."""
    kin_path = SIMS_DIR / "hottap-shared" / "kin.js"
    script = f"""
    import {{evaluateHotTap}} from '{kin_path.as_posix()}';
    const s0 = evaluateHotTap(0.0);
    const sCut = evaluateHotTap(0.50);
    const sEnd = evaluateHotTap(1.0);
    console.log(JSON.stringify({{s0, sCut, sEnd}}));
    """
    res = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    data = json.loads(res.stdout)

    s0 = data["s0"]
    sCut = data["sCut"]
    sEnd = data["sEnd"]

    assert s0["phase"] == "VALVE OPENING"
    assert s0["pressureBar"] == 40.0
    assert s0["burnThroughMargin"] >= 1.5

    assert sCut["phase"] == "SHELL CUTTING PIPE"
    assert sCut["cutterRpm"] > 100
    assert sCut["penetrationDepthMm"] > 0

    assert sEnd["phase"] == "ISOLATION SECURED"
    assert sEnd["couponDetached"] is True


def test_pqr_specimen_kinematics_node_evaluation():
    """Verify PQR destructive specimen layout and qualification counts."""
    kin_path = SIMS_DIR / "pqr-specimen-shared" / "kin.js"
    script = f"""
    import {{evaluatePqrSpecimens, SPECIMENS}} from '{kin_path.as_posix()}';
    const intact = evaluatePqrSpecimens(0.0);
    const exploded = evaluatePqrSpecimens(1.0);
    console.log(JSON.stringify({{intact, exploded, count: SPECIMENS.length}}));
    """
    res = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    data = json.loads(res.stdout)

    assert data["count"] == 7  # 2 Tensile, 2 Nick-Break, 1 Root, 1 Face, 1 Charpy Set
    assert data["intact"]["explosionDistanceMm"] == 0.0
    assert data["exploded"]["explosionDistanceMm"] == 140.0
    for sp in data["exploded"]["specimens"]:
        assert sp["result"]["pass"] is True


def test_multipass_weld_heat_input_node_evaluation():
    """Verify Heat Input and EN 1011-2 cooling calculations."""
    kin_path = SIMS_DIR / "multipass-weld-shared" / "kin.js"
    script = f"""
    import {{evaluateWeld, calculateHeatInput, calculateT85, PASSES}} from '{kin_path.as_posix()}';
    const hiPass1 = calculateHeatInput(95, 22, 9.0);
    const t85Pass1 = calculateT85(hiPass1);
    const weldEval = evaluateWeld(6, 0.5); // Pass 7 (Cap)
    console.log(JSON.stringify({{hiPass1, t85Pass1, weldEval, totalPasses: PASSES.length}}));
    """
    res = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    data = json.loads(res.stdout)

    # HI = (0.8 * 22 * 95) / ((9.0 * 10 / 60) * 1000) = 1672 / 1500 = 1.11 kJ/mm
    assert 1.05 <= data["hiPass1"] <= 1.15
    assert data["totalPasses"] == 8
    assert data["weldEval"]["isTemperBead"] is True
    assert data["weldEval"]["temperGrainRefinementPct"] > 80


def test_static_sims_standalone_bundles():
    """Verify built standalone HTML bundles exist, are under 1MB, and contain three.js & HUD."""
    bundles = [
        "hottap-live.html",
        "pqr-specimen-live.html",
        "multipass-weld-live.html",
    ]

    for b in bundles:
        f = STATIC_SIMS_DIR / b
        assert f.is_file(), f"Bundle {b} not found in {STATIC_SIMS_DIR}"
        size = f.stat().st_size
        # Must be non-empty and under 1MB (< 1048576 bytes)
        assert 100_000 < size < 1_048_576, f"Bundle {b} size {size} bytes violates under-1MB rule"

        content = f.read_text(encoding="utf-8")
        assert 'id="app"' in content
        assert "webgl" in content.lower() or "three" in content.lower()
        assert "hud" in content.lower()
