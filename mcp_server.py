"""MCP Server (stdio) exposing strictly READ-ONLY tools for PPI."""

from __future__ import annotations

import logging
from typing import Any

from mcp.server.mcpserver import MCPServer

from ppi_readonly import PPIReadOnlyClient

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

mcp = MCPServer(
    name="ppi-readonly",
    instructions=(
        "Toolkit 100% SOLO LECTURA para consultar saldos, tenencias, movimientos, "
        "órdenes activas/históricas y cotizaciones/puntas de Portfolio Personal Inversiones (PPI). "
        "No puede emitir, modificar ni cancelar órdenes ni hacer transferencias."
    ),
)

_client: PPIReadOnlyClient | None = None


def _get_client() -> PPIReadOnlyClient:
    global _client
    if _client is None or not _client.api_key or not _client.api_secret:
        _client = PPIReadOnlyClient()
    return _client


@mcp.tool()
def ppi_get_accounts() -> list[dict[str, Any]]:
    """Lista las cuentas comitentes disponibles en PPI (solo lectura)."""
    return _get_client().get_accounts()


@mcp.tool()
def ppi_get_portfolio(account_number: str = "") -> dict[str, Any]:
    """Devuelve saldos disponibles y todas las posiciones/tenencias actuales en PPI (solo lectura)."""
    client = _get_client()
    acc = account_number.strip() or None
    return client.get_balances_and_positions(acc)


@mcp.tool()
def ppi_get_available_balance(account_number: str = "") -> list[dict[str, Any]]:
    """Devuelve el efectivo disponible por moneda y plazo de liquidación en PPI (solo lectura)."""
    client = _get_client()
    acc = account_number.strip() or None
    return client.get_available_balance(acc)


@mcp.tool()
def ppi_get_movements(
    date_from: str = "",
    date_to: str = "",
    ticker: str = "",
    account_number: str = "",
) -> list[dict[str, Any]]:
    """Consulta movimientos históricos de la cuenta PPI (fechas en formato YYYY-MM-DD, solo lectura)."""
    client = _get_client()
    return client.get_movements(
        date_from=date_from.strip() or None,
        date_to=date_to.strip() or None,
        ticker=ticker.strip() or None,
        account_number=account_number.strip() or None,
    )


@mcp.tool()
def ppi_get_active_orders(account_number: str = "") -> list[dict[str, Any]]:
    """Lista las órdenes actualmente abiertas/pendientes en PPI (solo lectura, no modifica órdenes)."""
    client = _get_client()
    acc = account_number.strip() or None
    return client.get_active_orders(acc)


@mcp.tool()
def ppi_get_orders_history(
    date_from: str = "",
    date_to: str = "",
    account_number: str = "",
) -> list[dict[str, Any]]:
    """Consulta historial de órdenes en PPI entre date_from y date_to (YYYY-MM-DD, solo lectura)."""
    client = _get_client()
    return client.get_orders_history(
        date_from=date_from.strip() or None,
        date_to=date_to.strip() or None,
        account_number=account_number.strip() or None,
    )


@mcp.tool()
def ppi_get_quote(
    ticker: str,
    instrument_type: str = "CEDEARS",
    settlement: str = "A-24HS",
) -> dict[str, Any]:
    """Consulta la cotización actual de un instrumento en BYMA/PPI (ej: QQQ, SMH, IBB, CEDEARS, A-24HS o INMEDIATA)."""
    return _get_client().get_current_market_data(
        ticker=ticker,
        instrument_type=instrument_type,
        settlement=settlement,
    )


@mcp.tool()
def ppi_get_book(
    ticker: str,
    instrument_type: str = "CEDEARS",
    settlement: str = "A-24HS",
) -> dict[str, Any]:
    """Consulta la caja de puntas (bid/ask y spread) en BYMA/PPI antes de cargar una orden límite."""
    raw = _get_client().get_book(
        ticker=ticker,
        instrument_type=instrument_type,
        settlement=settlement,
    )
    bids = raw.get("bids") or []
    offers = raw.get("offers") or []
    spread_pct = None
    if bids and offers:
        best_bid = bids[0].get("price")
        best_ask = offers[0].get("price")
        if best_bid and best_ask and best_bid > 0:
            spread_pct = round(((best_ask - best_bid) / best_bid) * 100.0, 3)
    return {
        "ticker": ticker.upper(),
        "type": instrument_type,
        "settlement": settlement,
        "spreadPct": spread_pct,
        "book": raw,
    }


@mcp.tool()
def ppi_search_instrument(
    ticker: str = "",
    name: str = "",
    market: str = "",
    instrument_type: str = "",
) -> list[dict[str, Any]]:
    """Busca instrumentos listados en PPI por ticker, nombre, mercado o tipo."""
    return _get_client().search_instrument(
        ticker=ticker,
        name=name,
        market=market,
        instrument_type=instrument_type,
    )


@mcp.tool()
def ppi_get_historical(
    ticker: str,
    instrument_type: str = "CEDEARS",
    settlement: str = "A-24HS",
    date_from: str = "",
    date_to: str = "",
) -> list[dict[str, Any]]:
    """Consulta serie histórica de precios en PPI (fechas YYYY-MM-DD, solo lectura)."""
    return _get_client().get_historical_market_data(
        ticker=ticker,
        instrument_type=instrument_type,
        settlement=settlement,
        date_from=date_from.strip() or None,
        date_to=date_to.strip() or None,
    )


@mcp.tool()
def ppi_check_holidays() -> dict[str, Any]:
    """Verifica si hoy es feriado bursátil en Argentina o EE. UU. según PPI."""
    return _get_client().get_holidays_status()


if __name__ == "__main__":
    mcp.run()
