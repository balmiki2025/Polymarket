from __future__ import annotations

from dataclasses import dataclass

from polymarket_bot.models import SignalSnapshot, SuggestedSide


@dataclass(frozen=True)
class RiskConfig:
    min_time_remaining_s: float
    max_signal_latency_ms: float
    max_simultaneous_markets: int


class RiskManager:
    def __init__(self, cfg: RiskConfig) -> None:
        self._cfg = cfg
        self._active_markets: set[str] = set()

    def assess(self, snapshot: SignalSnapshot) -> tuple[bool, str]:
        if snapshot.side == SuggestedSide.HOLD:
            return False, "NO_EDGE"

        if snapshot.time_remaining_s < self._cfg.min_time_remaining_s:
            return False, "NEAR_EXPIRY"

        if snapshot.signal_latency_ms > self._cfg.max_signal_latency_ms:
            return False, "STALE_SIGNAL"

        if (
            snapshot.market_id not in self._active_markets
            and len(self._active_markets) >= self._cfg.max_simultaneous_markets
        ):
            return False, "MAX_MARKETS"

        self._active_markets.add(snapshot.market_id)
        return True, "ALLOWED"
