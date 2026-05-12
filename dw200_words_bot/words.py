from __future__ import annotations

from pathlib import Path


class WordsRepository:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._words: list[str] = []
        self.reload()

    def reload(self) -> int:
        if not self.path.exists():
            raise FileNotFoundError(f"Words file not found: {self.path}")
        words: list[str] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            word = line.replace("\xa0", " ").strip()
            if word:
                words.append(word)
        self._words = words
        return len(self._words)

    @property
    def total(self) -> int:
        return len(self._words)

    def remaining_from(self, index: int) -> int:
        return max(self.total - index, 0)

    def word_at(self, index: int) -> str | None:
        if not self._words:
            return None
        if index < 0:
            return self._words[0]
        if index >= self.total:
            return self._words[-1]
        return self._words[index]

    def is_last_index(self, index: int) -> bool:
        return self.total > 0 and index >= self.total - 1
