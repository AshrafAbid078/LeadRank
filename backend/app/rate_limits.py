from collections import OrderedDict, deque
from collections.abc import Callable
from threading import Lock
from time import monotonic

from fastapi import HTTPException


class RateLimits:
    def __init__(self, clock: Callable[[], float] = monotonic, capacity: int = 10000):
        self.clock = clock
        self.capacity = capacity
        self.entries: OrderedDict[str, tuple[float, deque[float]]] = OrderedDict()
        self.lock = Lock()

    def check(self, key: str, limit: int, window: int = 60) -> None:
        now = self.clock()
        with self.lock:
            while self.entries:
                first = next(iter(self.entries))
                if self.entries[first][0] > now:
                    break
                self.entries.pop(first)
            if key not in self.entries:
                if len(self.entries) >= self.capacity:
                    raise HTTPException(
                        429, "Please try again later.", headers={"Retry-After": "60"}
                    )
                self.entries[key] = (now + window, deque())
            _, times = self.entries[key]
            while times and times[0] <= now - window:
                times.popleft()
            if len(times) >= limit:
                raise HTTPException(
                    429, "Please try again later.", headers={"Retry-After": str(window)}
                )
            times.append(now)
