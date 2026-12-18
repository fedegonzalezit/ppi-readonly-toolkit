"""Unit tests verifying strict READ-ONLY enforcement and MCP tool registration."""

from __future__ import annotations

import asyncio

import pytest

import mcp_server
from ppi_readonly import PPIReadOnlyClient, ReadOnlyViolationError


@pytest.mark.parametrize(
    "method,path",
    [
        ("POST", "1.0/Order/Confirm"),
        ("POST", "1.0/Order/Budget"),
        ("POST", "1.0/Order/Cancel"),
        ("POST", "1.0/Order/MassCancel"),
        ("POST", "1.0/Order/ConfirmTransfer"),
        ("POST", "1.0/Order/BudgetTransfer"),
        ("POST", "1.0/Account/BankAccount"),
        ("POST", "1.0/Account/ForeignBankAccount"),
        ("POST", "1.0/Account/CancelBankAccount"),
        ("POST", "1.0/Account/InvestingProfile"),
        ("DELETE", "1.0/Order/Cancel"),
        ("PUT", "1.0/Account/InvestingProfile"),
        ("PATCH", "1.0/Account/Accounts"),
        ("GET", "1.0/Unknown/Endpoint"),
    ],
)
def test_readonly_guard_blocks_mutations(method: str, path: str) -> None:
    with pytest.raises(ReadOnlyViolationError):
        PPIReadOnlyClient._enforce_readonly(method, path)


@pytest.mark.parametrize(
    "method,path",
    [
        ("POST", "1.0/Account/LoginApi"),
        ("POST", "1.0/Account/RefreshToken"),
        ("GET", "1.0/Account/Accounts"),
        ("GET", "1.0/Account/AvailableBalance"),
        ("GET", "1.0/Account/BalancesAndPositions"),
        ("GET", "1.0/Account/Movements"),
        ("GET", "1.0/Order/ActiveOrders"),
        ("GET", "1.0/Order/Orders"),
        ("GET", "1.0/MarketData/Current"),
        ("GET", "1.0/MarketData/Book"),
        ("GET", "1.0/MarketData/SearchInstrument"),
        ("GET", "1.0/MarketData/Search"),
        ("GET", "1.0/Configuration/IsLocalHoliday"),
    ],
)
def test_readonly_guard_allows_read_endpoints(method: str, path: str) -> None:
    PPIReadOnlyClient._enforce_readonly(method, path)


def test_mcp_server_registers_only_readonly_tools() -> None:
    tools = asyncio.run(mcp_server.mcp.list_tools())
    names = {t.name for t in tools}
    expected = {
        "ppi_get_accounts",
        "ppi_get_portfolio",
        "ppi_get_available_balance",
        "ppi_get_movements",
        "ppi_get_active_orders",
        "ppi_get_orders_history",
        "ppi_get_quote",
        "ppi_get_book",
        "ppi_search_instrument",
        "ppi_get_historical",
        "ppi_check_holidays",
    }
    assert names == expected
    forbidden_words = ("confirm", "cancel", "create", "place", "buy", "sell", "transfer", "withdraw")
    for name in names:
        assert not any(w in name.lower() for w in forbidden_words)
