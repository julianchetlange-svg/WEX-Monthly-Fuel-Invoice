# WEX Monthly Fuel Invoice

Monthly breakdown of McCoy's WEX fuel card bill. Spend is coded to GL accounts and rolled up Company → Region → Location. Each report has CSV downloads for accounting.

- **Latest report:** `index.html` (served at the GitHub Pages root)
- **By month:** `reports/YYYY-MM/index.html`

## GL coding rules
| Rule | GL |
|---|---|
| Roster asset class **Truck** | 6604 Truck Fuel |
| Roster asset class **LD Vehicle** | 6644 Car Fuel |
| Maintenance (service-vendor tickets: oil, parts, wipers, repairs, tires, and their tax/discount lines) | 6645 Car Repair & Tires |
| DEF | 6604 Truck Fuel |
| WEX overnight delivery fee, billed to 735 Fleet | 6711 Overnight Shipping |
| Small items (additive, merchandise, discounts) | Same code as the unit's fuel |
| Fallback (generic cards, units not on roster): diesel/DEF / gasoline | 6604 / 6644 |

**Location:** roster units bill to the current roster's Billing Location.

**Unit moves:** `scripts/unit_moves.csv` lists units that changed location (unit, effective date, new location code). Fuel bought before a unit's first effective date bills to its WEX card account. Fuel bought on or after each effective date bills to that move's location. Units not on the roster (leaving the fleet) and generic cards bill to the WEX card account.

## Running a new month
You need two files: the WEX breakdown export (`WEX_<acct>_Breakdown.xls`) and the Daily Fleet Asset Report (`.xlsx`).

```bash
pip install pandas xlrd openpyxl   # plus LibreOffice for the invoice PDF
scripts/run_month.sh path/to/WEX_0116823122_Breakdown.xls path/to/Daily_Fleet_Asset_Report.xlsx 2026-12 --no-drivers
```

The report includes a download of WEX's own invoice page as a PDF, rendered from the file's "Remit Retail 1" tab. It writes `reports/2026-12/index.html` and copies it to the root `index.html`. Drop `--no-drivers` to keep driver names in the transaction detail. The raw `.xls` and `.xlsx` files are git-ignored and never committed.

**Reconciliation check:** the page's Reconciliation panel should show a $0.00 difference against the WEX file trailer total.
