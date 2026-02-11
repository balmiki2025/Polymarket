from polymarket_bot.models import CandleState, MarketMapping, OrderBookTop, SuggestedSide
from polymarket_bot.signal.edge import EdgeDetector
from polymarket_bot.signal.probability import UpProbabilityModel


def _mk_market() -> MarketMapping:
    return MarketMapping(
        market_id="m1",
        slug="btc-updown-15m-0",
        symbol="BTCUSDT",
        token_up="u",
        token_down="d",
        start_ts=0,
        end_ts=900,
        resolution_source="test",
    )


def test_edge_detector_prefers_buy_up_when_model_is_far_above_market() -> None:
    model = UpProbabilityModel(return_weight=0.8, momentum_weight=0.3)
    det = EdgeDetector(model, taker_fee_bps=5, slippage_bps=2, safety_buffer_bps=2, min_edge_bps=5)

    candle = CandleState(
        symbol="BTCUSDT",
        open_ts=0,
        last_ts=100,
        open_price=100,
        last_price=110,
        return_since_open=0.10,
        momentum_5s=0.02,
        realized_vol_30s=0.0001,
    )
    book = OrderBookTop(
        market_id="m1",
        slug="btc-updown-15m-0",
        token_up="u",
        token_down="d",
        up_bid=0.42,
        up_ask=0.44,
        down_bid=0.56,
        down_ask=0.58,
        ts=100,
    )

    snapshot = det.evaluate(_mk_market(), candle, book, now_ts=120)
    assert snapshot.side == SuggestedSide.BUY_UP
    assert snapshot.selected_edge_bps > 0


def test_edge_detector_holds_when_edge_below_threshold() -> None:
    model = UpProbabilityModel(return_weight=0.01, momentum_weight=0.01)
    det = EdgeDetector(model, taker_fee_bps=12, slippage_bps=4, safety_buffer_bps=4, min_edge_bps=20)

    candle = CandleState(
        symbol="BTCUSDT",
        open_ts=0,
        last_ts=100,
        open_price=100,
        last_price=100.1,
        return_since_open=0.001,
        momentum_5s=0.0001,
        realized_vol_30s=0.001,
    )
    book = OrderBookTop(
        market_id="m1",
        slug="btc-updown-15m-0",
        token_up="u",
        token_down="d",
        up_bid=0.50,
        up_ask=0.51,
        down_bid=0.49,
        down_ask=0.50,
        ts=100,
    )

    snapshot = det.evaluate(_mk_market(), candle, book, now_ts=101)
    assert snapshot.side == SuggestedSide.HOLD
