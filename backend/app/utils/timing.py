from __future__ import annotations

import time


class Stopwatch:
    def __init__(self) -> None:
        self._t = time.perf_counter()

    def ms(self) -> int:
        return int((time.perf_counter() - self._t) * 1000)

    def reset(self) -> None:
        self._t = time.perf_counter()
