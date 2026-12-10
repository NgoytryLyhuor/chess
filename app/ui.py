"""Compatibility layer for the original UI helpers.

Older modules imported `BoardView`, `blend` and `flat_button` from here, so the
names stay available while the real implementations live in their own modules.
"""

from __future__ import annotations

from app.board import BoardView
from app.colours import blend
from app.widgets import flat_button

__all__ = ["BoardView", "blend", "flat_button"]
