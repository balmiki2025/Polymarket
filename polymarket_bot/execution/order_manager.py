from __future__ import annotations

import logging

from polymarket_bot.models import SignalSnapshot


logger = logging.getLogger(__name__)


class DryRunOrderManager:
    def submit(self, snapshot: SignalSnapshot) -> None:
        logger.debug(
            "DRY_RUN order intent side=%s market=%s edge_bps=%.2f",
            snapshot.side.value,
            snapshot.market_slug,
            snapshot.selected_edge_bps,
        )
