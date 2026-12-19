from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class IngestReport:
    """What a reader found, used and left out (FR-01). Shown in the app and the Legend sheet."""

    file: str
    kind: str
    sheets: list[dict] = field(default_factory=list)
    excluded: list[dict] = field(default_factory=list)   # {sheet,row,reason}
    issues: list[str] = field(default_factory=list)
    documents: int = 0

    @property
    def rows_used(self) -> int:
        return sum(s["rows_used"] for s in self.sheets)

    @property
    def excluded_rows(self) -> list[dict]:
        return [e for e in self.excluded if e["reason"] != "'No records' marker"]

    @property
    def empty_tabs(self) -> int:
        return sum(1 for e in self.excluded if e["reason"] == "'No records' marker")

    def summary(self) -> str:
        tabs = len(self.sheets)
        return (f"{self.file}: {tabs} tab(s) read ({self.empty_tabs} empty), {self.rows_used} rows used, "
                f"{len(self.excluded_rows)} rows excluded, {self.documents} documents")
