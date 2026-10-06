"""validate-param katman kalınlığı sınır kontrolü testleri."""

from backend.routes.pwps import validate_param


def _call(**overrides):
    base = dict(
        classification="E6010",
        diameter_mm=3.2,
        amperage=100.0,
        voltage=26.0,
        travel_speed_mm_min=190.0,
        welding_process="SMAW",
    )
    base.update(overrides)
    return validate_param(**base)


def test_layer_within_limit_no_warning():
    r = _call(layer_thickness_mm=2.2)
    assert r["layer_limits"]["effective_max_mm"] == 3.5
    assert not any("maksimumu" in w for w in r["warnings"])


def test_layer_exceeds_process_max_warns():
    r = _call(layer_thickness_mm=5.0, standard="ASME Section IX")
    assert any("maksimumu" in w for w in r["warnings"])


def test_api_without_config_does_not_warn_on_layer():
    r = _call(layer_thickness_mm=14.5)
    assert not any("maksimumu" in w for w in r["warnings"])


def test_layer_project_max_override():
    r = _call(layer_thickness_mm=5.0, max_layer_thickness_mm=6.0)
    assert r["layer_limits"]["effective_max_mm"] == 6.0
    assert not any("maksimumu" in w for w in r["warnings"])


def test_layer_below_min_warns():
    r = _call(layer_thickness_mm=1.0, min_layer_thickness_mm=1.5)
    assert any("minimumun" in w for w in r["warnings"])


def test_no_layer_thickness_no_limits():
    r = _call()
    assert r["layer_limits"] is None
