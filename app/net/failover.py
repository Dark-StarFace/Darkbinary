"""Auto failover dengan hysteresis + cooldown."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta


@dataclass
class FailoverEngine:
    primary_index: int | None = None
    cooldown_sec: float = 20.0
    # Switch away if score below poor for N samples
    poor_threshold: float = 35.0
    good_threshold: float = 55.0
    samples_needed: int = 2
    _poor_streak: dict[int, int] = field(default_factory=dict)
    _last_switch: datetime | None = None

    def in_cooldown(self) -> bool:
        if self._last_switch is None:
            return False
        return datetime.now() - self._last_switch < timedelta(seconds=self.cooldown_sec)

    def note_switch(self, new_primary: int) -> None:
        self.primary_index = new_primary
        self._last_switch = datetime.now()
        self._poor_streak.clear()

    def suggest(
        self,
        scores: dict[int, float],
        current_primary: int | None,
    ) -> int | None:
        """Return interface_index to switch to, or None."""
        if not scores or self.in_cooldown():
            return None
        alive = {i: s for i, s in scores.items() if s > 0}
        if not alive:
            return None

        best_idx = max(alive, key=lambda i: alive[i])
        cur = current_primary if current_primary in scores else None

        if cur is None:
            return best_idx

        cur_score = scores.get(cur, 0.0)
        if cur_score < self.poor_threshold:
            self._poor_streak[cur] = self._poor_streak.get(cur, 0) + 1
        else:
            self._poor_streak[cur] = 0

        # Need sustained poor + clearly better alternative
        if (
            self._poor_streak.get(cur, 0) >= self.samples_needed
            and alive.get(best_idx, 0) >= self.good_threshold
            and best_idx != cur
            and alive[best_idx] >= cur_score + 10
        ):
            return best_idx
        return None
