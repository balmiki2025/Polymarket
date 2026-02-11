from __future__ import annotations

import time

from polymarket_bot.models import CandleState, MarketMapping, OrderBookTop, SignalSnapshot, SuggestedSide
from polymarket_bot.signal.probability import UpProbabilityModel


class EdgeDetector:
    def __init__(
        self,
        model: UpProbabilityModel,
        taker_fee_bps: float,
        slippage_bps: float,
        safety_buffer_bps: float,
        min_edge_bps: float,
    ) -> None:
        self._model = model
        self._cost_prob = (taker_fee_bps + slippage_bps + safety_buffer_bps) / 10_000.0
        self._min_edge = min_edge_bps / 10_000.0

    def evaluate(
        self,
        market: MarketMapping,
        candle: CandleState,
        book: OrderBookTop,
        now_ts: float | None = None,
    ) -> SignalSnapshot:
        now = now_ts if now_ts is not None else time.time()
        time_remaining = max(0.0, market.end_ts - now)
        model_p_up = self._model.predict(candle, time_remaining)

        edge_up = model_p_up - book.up_mid - self._cost_prob
        edge_down = (1.0 - model_p_up) - book.down_mid - self._cost_prob

        selected_edge = 0.0
        side = SuggestedSide.HOLD
        if edge_up >= edge_down and edge_up >= self._min_edge:
            selected_edge = edge_up
            side = SuggestedSide.BUY_UP
        elif edge_down > edge_up and edge_down >= self._min_edge:
            selected_edge = edge_down
            side = SuggestedSide.BUY_DOWN

        latest_input_ts = max(candle.last_ts, book.ts)
        latency_ms = max(0.0, (now - latest_input_ts) * 1000.0)

        return SignalSnapshot(
            ts=now,
            market_id=market.market_id,
            market_slug=market.slug,
            symbol=market.symbol,
            time_remaining_s=time_remaining,
            cex_last_price=candle.last_price,
            cex_return_since_open=candle.return_since_open,
            cex_momentum_5s=candle.momentum_5s,
            cex_realized_vol_30s=candle.realized_vol_30s,
            pm_up_mid=book.up_mid,
            pm_down_mid=book.down_mid,
            model_p_up=model_p_up,
            edge_up=edge_up,
            edge_down=edge_down,
            selected_edge=selected_edge,
            selected_edge_bps=selected_edge * 10_000.0,
            side=side,
            signal_latency_ms=latency_ms,
            risk_allowed=False,
            risk_reason="UNASSESSED",
        )
