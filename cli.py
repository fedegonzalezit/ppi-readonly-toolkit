"""CLI 100% SOLO LECTURA para consultar tu cuenta de PPI desde consola o agente."""

from __future__ import annotations

import argparse
import json
import sys

from ppi_readonly import PPIReadOnlyClient


def _print_json(data: object) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False, default=str))


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="ppi-readonly",
        description="CLI SOLO LECTURA para Portfolio Personal Inversiones (PPI)",
    )
    parser.add_argument("--account", default=None, help="Número de cuenta comitente (opcional)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("test-auth", help="Verifica login y muestra cuentas disponibles")
    sub.add_parser("accounts", help="Lista cuentas comitentes")
    sub.add_parser("portfolio", help="Muestra saldos y tenencias actuales")
    sub.add_parser("cash", help="Muestra efectivo disponible por moneda y plazo")
    sub.add_parser("active-orders", help="Lista órdenes abiertas/pendientes")
    sub.add_parser("holidays", help="Chequea si hoy es feriado local o en EE. UU.")

    p_mov = sub.add_parser("movements", help="Consulta movimientos históricos")
    p_mov.add_argument("--from", dest="date_from", default=None, help="YYYY-MM-DD")
    p_mov.add_argument("--to", dest="date_to", default=None, help="YYYY-MM-DD")
    p_mov.add_argument("--ticker", default=None)

    p_ord = sub.add_parser("orders", help="Consulta historial de órdenes")
    p_ord.add_argument("--from", dest="date_from", default=None, help="YYYY-MM-DD")
    p_ord.add_argument("--to", dest="date_to", default=None, help="YYYY-MM-DD")

    p_q = sub.add_parser("quote", help="Cotización actual de un ticker")
    p_q.add_argument("ticker")
    p_q.add_argument("--type", dest="inst_type", default="CEDEARS")
    p_q.add_argument("--settlement", default="A-24HS")

    p_b = sub.add_parser("book", help="Caja de puntas (bid/ask + spread)")
    p_b.add_argument("ticker")
    p_b.add_argument("--type", dest="inst_type", default="CEDEARS")
    p_b.add_argument("--settlement", default="A-24HS")

    p_s = sub.add_parser("search", help="Buscar instrumento por ticker/nombre")
    p_s.add_argument("--ticker", default="")
    p_s.add_argument("--name", default="")
    p_s.add_argument("--market", default="")
    p_s.add_argument("--type", dest="inst_type", default="")

    args = parser.parse_args()
    client = PPIReadOnlyClient(account_number=args.account)

    if args.cmd == "test-auth":
        auth = client.login()
        accounts = client.get_accounts()
        _print_json({"auth": auth, "accounts": accounts})
    elif args.cmd == "accounts":
        _print_json(client.get_accounts())
    elif args.cmd == "portfolio":
        _print_json(client.get_balances_and_positions())
    elif args.cmd == "cash":
        _print_json(client.get_available_balance())
    elif args.cmd == "active-orders":
        _print_json(client.get_active_orders())
    elif args.cmd == "holidays":
        _print_json(client.get_holidays_status())
    elif args.cmd == "movements":
        _print_json(
            client.get_movements(
                date_from=args.date_from,
                date_to=args.date_to,
                ticker=args.ticker,
            )
        )
    elif args.cmd == "orders":
        _print_json(client.get_orders_history(date_from=args.date_from, date_to=args.date_to))
    elif args.cmd == "quote":
        _print_json(client.get_current_market_data(args.ticker, args.inst_type, args.settlement))
    elif args.cmd == "book":
        raw = client.get_book(args.ticker, args.inst_type, args.settlement)
        bids = raw.get("bids") or []
        offers = raw.get("offers") or []
        spread_pct = None
        if bids and offers:
            b0, a0 = bids[0].get("price"), offers[0].get("price")
            if b0 and a0 and b0 > 0:
                spread_pct = round(((a0 - b0) / b0) * 100.0, 3)
        _print_json({"ticker": args.ticker.upper(), "spreadPct": spread_pct, "book": raw})
    elif args.cmd == "search":
        _print_json(
            client.search_instrument(
                ticker=args.ticker,
                name=args.name,
                market=args.market,
                instrument_type=args.inst_type,
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
