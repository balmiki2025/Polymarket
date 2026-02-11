from __future__ import annotations

import csv
from pathlib import Path

from polymarket_bot.models import SignalSnapshot

FIELDNAMES = [
    "timestamp",
    "market_id",
    "market_slug",
    "symbol",
    "time_remaining_s",
    "cex_last_price",
    "cex_return_since_open",
    "cex_momentum_5s",
    "cex_realized_vol_30s",
    "pm_up_mid",
    "pm_down_mid",
    "model_p_up",
    "edge_up",
    "edge_down",
    "selected_edge",
    "selected_edge_bps",
    "suggested_side",
    "signal_latency_ms",
    "risk_allowed",
    "risk_reason",
]


class CsvSink:
    def __init__(self, path: str) -> None:
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        is_new = not self._path.exists() or self._path.stat().st_size == 0
        self._fp = self._path.open("a", newline="", encoding="utf-8")
        self._writer = csv.DictWriter(self._fp, fieldnames=FIELDNAMES)
        if is_new:
            self._writer.writeheader()
            self._fp.flush()

    def write(self, snapshot: SignalSnapshot) -> None:
        self._writer.writerow(snapshot.to_row())
        self._fp.flush()

    def close(self) -> None:
        self._fp.close()
