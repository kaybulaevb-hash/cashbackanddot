from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass
class RateLimiter:
    min_interval: float
    last_seen: dict[int, float]

    def __init__(self, min_interval: float) -> None:
        self.min_interval = min_interval
        self.last_seen = {}

    def allow(self, user_id: int) -> bool:
        now = time.monotonic()
        last = self.last_seen.get(user_id, 0)
        if now - last < self.min_interval:
            return False
        self.last_seen[user_id] = now
        return True
