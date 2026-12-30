"""League C: selling SPY put spreads at real quotes."""


def put_spread_return(short_k, short_bid, long_k, long_ask, spot_T, commission=0.65):
    """Sell the higher put at the bid, buy the lower one at the ask, hold to expiry. P&L / max loss."""
    credit = short_bid - long_ask - 2 * commission / 100
    owed = max(short_k - spot_T, 0) - max(long_k - spot_T, 0)
    max_loss = (short_k - long_k) - credit
    return (credit - owed) / max_loss
