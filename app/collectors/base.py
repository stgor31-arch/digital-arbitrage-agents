from typing import Protocol


class Collector(Protocol):
    def collect(self) -> list[dict]:
        """Collect raw items from an external source."""
        ...

