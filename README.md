# PPI Read-Only Toolkit (CLI + MCP Server)

Toolkit **100% solo lectura** para consultar tu cuenta de Portfolio Personal Inversiones (PPI) desde un agente de IA (vía MCP) o desde la consola.

> Proyecto personal, no oficial y sin relación con PPI. Usalo bajo tu propia responsabilidad.

## Garantía de solo lectura
- `ppi_readonly.py` bloquea a nivel de transporte (`ReadOnlyViolationError`) cualquier `PUT`, `PATCH`, `DELETE`, cualquier `POST` que no sea `LoginApi` o `RefreshToken`, y cualquier `GET` fuera de una lista explícita de endpoints de lectura.
- No existe ningún método ni herramienta para cargar, modificar o cancelar órdenes ni para realizar transferencias.
- Los tests (`tests/test_readonly_guard.py`) verifican ese bloqueo y que el servidor MCP solo registre herramientas de lectura.

## Instalación
Requiere Python 3.12+.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

## Configuración (1 sola vez)
1. Copiá `.env.example` a `.env` en esta misma carpeta.
2. Completá `PPI_API_KEY` (clave pública) y `PPI_API_SECRET` (clave privada) obtenidas en PPI (`Gestiones → Gestión de servicio API`).
3. Probá la conexión:
   ```powershell
   .\.venv\Scripts\python.exe cli.py test-auth
   .\.venv\Scripts\python.exe cli.py portfolio
   ```

El archivo `.env` está en `.gitignore`: nunca lo subas ni compartas tus claves.

## Conectarlo a un cliente MCP
El servidor corre por stdio. Ejemplo de configuración (Claude Code, Claude Desktop y otros clientes MCP usan un formato similar):

```json
{
  "mcpServers": {
    "ppi-readonly": {
      "command": "C:\\ruta\\a\\ppi-readonly-toolkit\\.venv\\Scripts\\python.exe",
      "args": ["C:\\ruta\\a\\ppi-readonly-toolkit\\mcp_server.py"]
    }
  }
}
```

## Herramientas MCP (`ppi-readonly`)
- `ppi_get_accounts`: lista cuentas comitentes
- `ppi_get_portfolio`: tenencias y saldos consolidados
- `ppi_get_available_balance`: efectivo disponible por moneda y plazo
- `ppi_get_movements`: movimientos históricos
- `ppi_get_active_orders` / `ppi_get_orders_history`: órdenes abiertas e históricas (solo lectura)
- `ppi_get_quote` / `ppi_get_book`: cotización actual y caja de puntas con spread (%)
- `ppi_search_instrument` / `ppi_get_historical` / `ppi_check_holidays`

## CLI
`cli.py --help` lista todos los comandos (`portfolio`, `cash`, `movements`, `orders`, `quote`, `book`, `search`, etc.).
