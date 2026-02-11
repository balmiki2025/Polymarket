from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field

from polymarket_bot.models import CandleState, CexTick


@dataclass
class _SymbolState:
    bucket_start: float = 0.0
    open_price: float = 0.0
    history: deque[tuple[float, float]] = field(default_factory=deque)


class CexStateTracker:
    def __init__(
        self,
        candle_bucket_s: int = 900,
        history_window_s: float = 30.0,
        momentum_window_s: float = 5.0,
    ) -> None:
        self._bucket_s = candle_bucket_s
        self._history_window_s = history_window_s
        self._momentum_window_s = momentum_window_s
        self._state: dict[str, _SymbolState] = {}

    def update(self, tick: CexTick) -> CandleState:
        bucket_start = float(int(tick.ts // self._bucket_s) * self._bucket_s)
        st = self._state.setdefault(tick.symbol, _SymbolState())

        if st.bucket_start != bucket_start:
            st.bucket_start = bucket_start
            st.open_price = tick.price
            st.history.clear()

        st.history.append((tick.ts, tick.price))
        cutoff = tick.ts - self._history_window_s
        while st.history and st.history[0][0] < cutoff:
            st.history.popleft()

        momentum_cutoff = tick.ts - self._momentum_window_s
        momentum_base_price = st.open_price
        for ts_i, px_i in st.history:
            if ts_i >= momentum_cutoff:
                momentum_base_price = px_i
                break

        returns = []
        prev = None
        for _, px_i in st.history:
            if prev is not None and prev > 0:
                returns.append(math.log(px_i / prev))
            prev = px_i

        vol = 0.0
        if returns:
            mean = sum(returns) / len(returns)
            var = sum((x - mean) ** 2 for x in returns) / len(returns)
            vol = math.sqrt(var)

        return CandleState(
            symbol=tick.symbol,
            open_ts=st.bucket_start,
            last_ts=tick.ts,
            open_price=st.open_price,
            last_price=tick.price,
            return_since_open=(tick.price - st.open_price) / st.open_price if st.open_price else 0.0,
            momentum_5s=(tick.price - momentum_base_price) / momentum_base_price if momentum_base_price else 0.0,
            realized_vol_30s=vol,
        )
