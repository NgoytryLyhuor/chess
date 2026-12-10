"""Tiny animation helpers: easing curves and a frame scheduler for Tk."""

from __future__ import annotations

import time


def linear(t: float) -> float:
    return t


def ease_out_cubic(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return 1.0 - pow(1.0 - t, 3)


def ease_in_out(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return 4 * t * t * t if t < 0.5 else 1 - pow(-2 * t + 2, 3) / 2


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


class Tween:
    """Run a callback on every ~60 fps frame until `duration_ms` has elapsed.

    `on_frame(eased_t, raw_t)` gets values in 0..1.  Starting a new tween on the
    same object cancels the previous one, which is exactly what we want when a
    move is replayed quickly.
    """

    def __init__(self, widget):
        self.widget = widget
        self._job = None
        self._token = None

    @property
    def running(self) -> bool:
        return self._token is not None

    def cancel(self) -> None:
        self._token = None
        if self._job is not None:
            try:
                self.widget.after_cancel(self._job)
            except Exception:
                pass
            self._job = None

    def run(self, duration_ms: int, on_frame, on_done=None,
            easing=ease_out_cubic) -> None:
        self.cancel()
        if duration_ms <= 0:
            on_frame(1.0, 1.0)
            if on_done is not None:
                on_done()
            return

        token = object()
        self._token = token
        started = time.perf_counter()

        def tick():
            if self._token is not token:
                return
            elapsed = (time.perf_counter() - started) * 1000.0
            raw = min(1.0, elapsed / duration_ms)
            on_frame(easing(raw), raw)
            if raw >= 1.0:
                self._token = None
                self._job = None
                if on_done is not None:
                    on_done()
                return
            self._job = self.widget.after(16, tick)

        self._job = self.widget.after(0, tick)
