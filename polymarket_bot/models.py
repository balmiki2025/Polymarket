from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class SuggestedSide(str, Enum):
    HOLD = "HOLD"
    BUY_UP = "BUY_UP"
    BUY_DOWN = "BUY_DOWN"


@dataclass(frozen=True)
class MarketMapping:
    market_id: str
    slug: str
    symbol: str
    token_up: str
    token_down: str
    start_ts: float
    end_ts: float
    resolution_source: str


@dataclass(frozen=True)
class CexTick:
    symbol: str
    price: float
    ts: float


@dataclass(frozen=True)
class CandleState:
    symbol: str
    open_ts: float
    last_ts: float
    open_price: float
    last_price: float
    return_since_open: float
    momentum_5s: float
    realized_vol_30s: float


@dataclass(frozen=True)
class OrderBookTop:
    market_id: str
    slug: str
    token_up: str
    token_down: str
    up_bid: float
    up_ask: float
    down_bid: float
    down_ask: float
    ts: float

    @property
    def up_mid(self) -> float:
        return (self.up_bid + self.up_ask) / 2.0

    @property
    def down_mid(self) -> float:
        return (self.down_bid + self.down_ask) / 2.0


@dataclass
class SignalSnapshot:
    ts: float
    market_id: str
    market_slug: str
    symbol: str
    time_remaining_s: float

    cex_last_price: float
    cex_return_since_open: float
    cex_momentum_5s: float
    cex_realized_vol_30s: float

    pm_up_mid: float
    pm_down_mid: float
    model_p_up: float

    edge_up: float
    edge_down: float
    selected_edge: float
    selected_edge_bps: float
    side: SuggestedSide

    signal_latency_ms: float
    risk_allowed: bool
    risk_reason: str

    def to_row(self) -> dict[str, object]:
        return {
            "timestamp": self.ts,
            "market_id": self.market_id,
            "market_slug": self.market_slug,
            "symbol": self.symbol,
            "time_remaining_s": self.time_remaining_s,
            "cex_last_price": self.cex_last_price,
            "cex_return_since_open": self.cex_return_since_open,
            "cex_momentum_5s": self.cex_momentum_5s,
            "cex_realized_vol_30s": self.cex_realized_vol_30s,
            "pm_up_mid": self.pm_up_mid,
            "pm_down_mid": self.pm_down_mid,
            "model_p_up": self.model_p_up,
            "edge_up": self.edge_up,
            "edge_down": self.edge_down,
            "selected_edge": self.selected_edge,
            "selected_edge_bps": self.selected_edge_bps,
            "suggested_side": self.side.value,
            "signal_latency_ms": self.signal_latency_ms,
            "risk_allowed": int(self.risk_allowed),
            "risk_reason": self.risk_reason,
        }
