"""Auditable identity mapping for the supported CoinLore/CoinPaprika/Binance assets.

Only these exact cross-provider identities are eligible for Binance Spot comparison.
Never derive a venue pair from a ticker alone.
"""

COIN_IDENTITY_MAP = {
    "90": {
        "coinlore_id": "90", "coinlore_name": "Bitcoin", "symbol": "BTC",
        "coinpaprika_id": "btc-bitcoin", "binance_pair": "BTCUSDT",
    },
    "80": {
        "coinlore_id": "80", "coinlore_name": "Ethereum", "symbol": "ETH",
        "coinpaprika_id": "eth-ethereum", "binance_pair": "ETHUSDT",
    },
    "2710": {
        "coinlore_id": "2710", "coinlore_name": "Binance Coin", "symbol": "BNB",
        "coinpaprika_id": "bnb-binance-coin", "binance_pair": "BNBUSDT",
    },
    "58": {
        "coinlore_id": "58", "coinlore_name": "XRP", "symbol": "XRP",
        "coinpaprika_id": "xrp-xrp", "binance_pair": "XRPUSDT",
    },
    "48543": {
        "coinlore_id": "48543", "coinlore_name": "Solana", "symbol": "SOL",
        "coinpaprika_id": "sol-solana", "binance_pair": "SOLUSDT",
    },
}
COIN_IDENTITY_BY_PAPRIKA_ID = {
    item["coinpaprika_id"]: item for item in COIN_IDENTITY_MAP.values()
}


def resolve_coin_identity(identifier: str) -> dict | None:
    """Resolve only an exact numeric CoinLore ID or exact CoinPaprika slug."""
    value = str(identifier or "").strip().lower()
    if value in COIN_IDENTITY_MAP:
        return dict(COIN_IDENTITY_MAP[value])
    if value in COIN_IDENTITY_BY_PAPRIKA_ID:
        return dict(COIN_IDENTITY_BY_PAPRIKA_ID[value])
    return None
