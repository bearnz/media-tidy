"""Where everything lives under the library root."""

import os
from dataclasses import dataclass
from pathlib import Path

# Set MEDIA_TIDY_ROOT to the library's new name after renaming the folder; --root still overrides it.
DEFAULT_ROOT = Path(os.environ.get("MEDIA_TIDY_ROOT", r"N:\.plex"))


@dataclass(frozen=True)
class Library:
    root: Path

    @property
    def tv(self) -> Path:
        return self.root / "TV"

    @property
    def movies(self) -> Path:
        return self.root / "Movies"

    @property
    def standups(self) -> Path:
        """Stand-up specials, grouped by comedian; a Movies-type library."""
        return self.root / "Standups"

    @property
    def incoming(self) -> Path:
        """Drop folder for new downloads; sorted into TV or Movies."""
        return self.root / "_incoming"

    @property
    def quarantine(self) -> Path:
        """Junk and losing duplicates go here. Nothing is ever deleted."""
        return self.root / "_quarantine"

    @property
    def state(self) -> Path:
        """Plans and undo logs."""
        return self.root / "_media-tidy"

    @property
    def plan_file(self) -> Path:
        return self.state / "plan.csv"
