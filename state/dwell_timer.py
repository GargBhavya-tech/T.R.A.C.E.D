from typing import Optional

class DwellTimer:

    def __init__(self, confirm_seconds: float = 5.0):
        if not (3.0 <= confirm_seconds <= 10.0):
            raise ValueError(
                f"confirm_seconds={confirm_seconds} outside the Bible/build "
                "map's 3-10s dwell window"
            )
        self.confirm_seconds = confirm_seconds
        self._candidate_since: Optional[float] = None
        self.confirmed = False

    def update(self, triggered: bool, now: float) -> bool:
        if triggered:
            if self._candidate_since is None:
                self._candidate_since = now
            elapsed = now - self._candidate_since
            if elapsed >= self.confirm_seconds:
                self.confirmed = True
        else:

            self._candidate_since = None
            self.confirmed = False
        return self.confirmed

    def elapsed_candidate_seconds(self, now: float) -> float:

        if self._candidate_since is None:
            return 0.0
        return now - self._candidate_since

    def reset(self) -> None:
        self._candidate_since = None
        self.confirmed = False
