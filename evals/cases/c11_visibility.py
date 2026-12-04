from collections.abc import Iterable


class ReportBuilder:
    def __init__(self, title: str) -> None:
        self.title = title
        self._rows: list[tuple[str, float]] = []

    def add(self, label: str, value: float) -> "ReportBuilder":
        self._rows.append((label, value))
        return self

    def extend(self, rows: Iterable[tuple[str, float]]) -> "ReportBuilder":
        for label, value in rows:
            self.add(label, value)
        return self

    def build(self) -> str:
        width = self._label_width()
        lines = [self.title, "=" * len(self.title)]
        lines += [f"{label:<{width}}  {value:>10.2f}" for label, value in self._sorted()]
        return "\n".join(lines)

    def _sorted(self) -> list[tuple[str, float]]:
        return sorted(self._rows, key=lambda r: r[1], reverse=True)

    def _label_width(self) -> int:
        return max((len(label) for label, _ in self._rows), default=0)

    def __len__(self) -> int:
        return len(self._rows)
