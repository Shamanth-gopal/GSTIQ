"""Run settings and organisation profiles."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path


@dataclass
class Settings:
    """Tolerances and matching limits. Tolerance affects classification only, never source values."""

    tolerance_taxable: float = 1.0      # ₹ per document, taxable value
    tolerance_tax: float = 1.0          # ₹ per tax head
    date_window_days: int = 3           # M-03 value-assisted candidate window
    fuzzy_max_edits: int = 2            # M-05 candidate: max character edits in document number
    return_due_day: int = 20            # GSTR-3B due day of the following month (time-limit test)


@dataclass
class Organisation:
    """One organisation's isolated configuration. Nothing here is shared across organisations."""

    org_id: str
    name: str
    gstin: str
    settings: Settings = field(default_factory=Settings)
    vendor_master: str | None = None    # path relative to the org folder
    ledger_master: str | None = None
    root: Path | None = None

    @classmethod
    def load(cls, folder: str | Path) -> "Organisation":
        folder = Path(folder)
        raw = json.loads((folder / "org.json").read_text())
        settings = Settings(**raw.pop("settings", {}))
        return cls(settings=settings, root=folder, **raw)

    def path(self, name: str | None) -> Path | None:
        if not name or self.root is None:
            return None
        p = self.root / name
        return p if p.exists() else None

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("root", None)
        return d
