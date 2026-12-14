"""In-memory bounded undo/redo stack for single and batch folder operations."""

from __future__ import annotations

from pale.core.models import UndoAction


class UndoManager:
    """Tracks atomic ``UndoAction`` items for undo and redo."""

    def __init__(self, max_history: int = 50) -> None:
        self._max_history = max(1, max_history)
        self._undo_stack: list[UndoAction] = []
        self._redo_stack: list[UndoAction] = []

    def push(self, action: UndoAction) -> None:
        """Record a new undoable action and clear the redo stack."""
        if not action.transitions:
            return
        self._undo_stack.append(action)
        if len(self._undo_stack) > self._max_history:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def can_undo(self) -> bool:
        return bool(self._undo_stack)

    def can_redo(self) -> bool:
        return bool(self._redo_stack)

    def undo_description(self) -> str:
        return self._undo_stack[-1].description if self._undo_stack else ""

    def redo_description(self) -> str:
        return self._redo_stack[-1].description if self._redo_stack else ""

    def pop_undo(self) -> UndoAction | None:
        if not self._undo_stack:
            return None
        action = self._undo_stack.pop()
        self._redo_stack.append(action)
        return action

    def pop_redo(self) -> UndoAction | None:
        if not self._redo_stack:
            return None
        action = self._redo_stack.pop()
        self._undo_stack.append(action)
        return action

    def referenced_ico_paths(self) -> set[str]:
        """Return all ``.ico`` paths needed if the user undoes or redoes."""
        paths: set[str] = set()
        for stack in (self._undo_stack, self._redo_stack):
            for action in stack:
                for tr in action.transitions:
                    if tr.before_ico_path:
                        paths.add(tr.before_ico_path)
                    if tr.after_ico_path:
                        paths.add(tr.after_ico_path)
        return paths

    def clear(self) -> None:
        self._undo_stack.clear()
        self._redo_stack.clear()
