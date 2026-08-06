from detection.proximity_heuristic import ProximityVelocityTracker

def _fake_hand_at(x: float, y: float) -> list[tuple[float, float]]:

    return [(x + 0.001 * i, y + 0.001 * i) for i in range(21)]

def test_fast_approach_scores_higher_than_slow_passby():

    fast_tracker = ProximityVelocityTracker(lens_center=(0.5, 0.5))
    fast_positions = [(0.9, 0.5), (0.75, 0.5), (0.6, 0.5), (0.5, 0.5)]
    fast_scores = [fast_tracker.update(_fake_hand_at(x, y))["score"] for x, y in fast_positions]

    slow_tracker = ProximityVelocityTracker(lens_center=(0.5, 0.5))
    slow_positions = [(0.9, 0.5), (0.85, 0.5), (0.8, 0.5), (0.75, 0.5)]
    slow_scores = [slow_tracker.update(_fake_hand_at(x, y))["score"] for x, y in slow_positions]

    print("fast_scores:", fast_scores)
    print("slow_scores:", slow_scores)

    assert max(fast_scores) > max(slow_scores), (
        f"expected fast approach to score higher: fast={max(fast_scores)} slow={max(slow_scores)}"
    )

def test_receding_hand_has_zero_velocity_component():
    tracker = ProximityVelocityTracker(lens_center=(0.5, 0.5))
    tracker.update(_fake_hand_at(0.5, 0.5))
    result = tracker.update(_fake_hand_at(0.9, 0.5))
    assert result["velocity"] <= 0.0

if __name__ == "__main__":
    test_fast_approach_scores_higher_than_slow_passby()
    test_receding_hand_has_zero_velocity_component()
    print("ticket #29 checks passed")
