from polymarket_bot.models import SignalSnapshot, SuggestedSide
from polymarket_bot.risk.manager import RiskConfig, RiskManager


def _snapshot(side: SuggestedSide = SuggestedSide.BUY_UP, **overrides: object) -> SignalSnapshot:
    snap = SignalSnapshot(
        ts=1,
        market_id="m1",
        market_slug="btc-updown-15m-0",
        symbol="BTCUSDT",
        time_remaining_s=200,
        cex_last_price=100,
        cex_return_since_open=0.01,
        cex_momentum_5s=0.002,
        cex_realized_vol_30s=0.0002,
        pm_up_mid=0.4,
        pm_down_mid=0.6,
        model_p_up=0.7,
        edge_up=0.1,
        edge_down=-0.1,
        selected_edge=0.1,
        selected_edge_bps=1000,
        side=side,
        signal_latency_ms=100,
        risk_allowed=False,
        risk_reason="",
    )
    for key, value in overrides.items():
        setattr(snap, key, value)
    return snap


def test_risk_rejects_stale_signal() -> None:
    manager = RiskManager(
        RiskConfig(min_time_remaining_s=20, max_signal_latency_ms=500, max_simultaneous_markets=2)
    )
    allowed, reason = manager.assess(_snapshot(signal_latency_ms=900))
    assert not allowed
    assert reason == "STALE_SIGNAL"


def test_risk_rejects_near_expiry() -> None:
    manager = RiskManager(
        RiskConfig(min_time_remaining_s=30, max_signal_latency_ms=500, max_simultaneous_markets=2)
    )
    allowed, reason = manager.assess(_snapshot(time_remaining_s=10))
    assert not allowed
    assert reason == "NEAR_EXPIRY"


def test_risk_allows_first_and_blocks_third_market() -> None:
    manager = RiskManager(
        RiskConfig(min_time_remaining_s=20, max_signal_latency_ms=500, max_simultaneous_markets=2)
    )

    s1 = _snapshot(market_id="m1")
    s2 = _snapshot(market_id="m2")
    s3 = _snapshot(market_id="m3")

    assert manager.assess(s1) == (True, "ALLOWED")
    assert manager.assess(s2) == (True, "ALLOWED")
    assert manager.assess(s3) == (False, "MAX_MARKETS")
