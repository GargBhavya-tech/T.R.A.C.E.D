import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from detection.sensitivity_config import SensitivityConfig

def test_threshold_change_is_immediately_visible_next_read():
    config = SensitivityConfig()
    original = config.edr_threshold

    readings = [config.edr_threshold for _ in range(3)]
    assert all(r == original for r in readings)

    config.set_edr_threshold(0.55)

    assert config.edr_threshold == 0.55
    assert config.edr_threshold != original

def test_all_three_thresholds_are_independently_settable():
    config = SensitivityConfig()
    config.set_edr_threshold(0.1)
    config.set_laplacian_threshold(500.0)
    config.set_histogram_confirm_threshold(0.9)

    snap = config.snapshot()
    assert snap["edr_threshold"] == 0.1
    assert snap["laplacian_threshold"] == 500.0
    assert snap["histogram_confirm_threshold"] == 0.9

def test_image_settings_thresholds_are_independently_settable():

    config = SensitivityConfig()
    config.set_image_settings_dev_threshold(0.45)
    config.set_image_settings_confirm_seconds(6.0)

    snap = config.snapshot()
    assert snap["image_settings_dev_threshold"] == 0.45
    assert snap["image_settings_confirm_seconds"] == 6.0

    assert snap["edr_threshold"] == config.edr_threshold

def test_concurrent_writes_do_not_corrupt_state():

    config = SensitivityConfig()
    errors = []

    def hammer(value):
        try:
            for _ in range(200):
                config.set_edr_threshold(value)
                _ = config.edr_threshold
        except Exception as e:
            errors.append(e)

    threads = [threading.Thread(target=hammer, args=(i / 10,)) for i in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=5)

    assert not errors

    assert config.edr_threshold in {0.0, 0.1, 0.2, 0.3, 0.4}
