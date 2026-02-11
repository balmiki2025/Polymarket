from __future__ import annotations

import math

from polymarket_bot.models import CandleState


class UpProbabilityModel:
    def __init__(
        self,
        return_weight: float = 0.14,
        momentum_weight: float = 0.10,
        intercept: float = 0.0,
    ) -> None:
        self._return_weight = return_weight
        self._momentum_weight = momentum_weight
        self._intercept = intercept

    def predict(self, candle: CandleState, time_remaining_s: float) -> float:
        return_bps = candle.return_since_open * 10_000.0
        momentum_bps = candle.momentum_5s * 10_000.0
        vol_bps = candle.realized_vol_30s * 10_000.0

        # Confidence should decay when realized short-term volatility explodes.
        vol_dampen = 1.0 / (1.0 + max(0.0, vol_bps) / 30.0)
        time_frac = min(1.0, max(0.0, time_remaining_s / 900.0))
        urgency_gain = 1.0 + (1.0 - time_frac) * 0.35

        z = self._intercept
        z += self._return_weight * (return_bps / 15.0)
        z += self._momentum_weight * (momentum_bps / 8.0)
        z *= vol_dampen * urgency_gain

        p = 1.0 / (1.0 + math.exp(-z))
        return min(0.99, max(0.01, p))
