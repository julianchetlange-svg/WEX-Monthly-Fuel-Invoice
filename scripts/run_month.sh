#!/usr/bin/env bash
# Usage: scripts/run_month.sh <WEX_breakdown.xls> <Daily_Fleet_Asset_Report.xlsx> <YYYY-MM> [--no-drivers]
set -euo pipefail
WEX="$1"; ROSTER="$2"; MONTH="$3"; shift 3
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(dirname "$HERE")"
OUT="$ROOT/reports/$MONTH"; mkdir -p "$OUT"
ACCT="$(basename "$WEX" | sed -E 's/^WEX_([0-9]+).*/\1/')"
TAG="${ACCT}_$(date -d "$MONTH-01" +%b%Y)"
python3 "$HERE/code_wex.py" "$WEX" "$ROSTER" "$OUT/data.json" > /dev/null
# Render WEX's printed invoice tab to PDF (needs LibreOffice); skipped if unavailable
PDF="$OUT/invoice.pdf"
if command -v soffice >/dev/null; then
  timeout 300 python3 "$HERE/sheet_to_pdf.py" "$WEX" "Remit Retail 1" "$PDF" > /dev/null || echo "Invoice PDF skipped"
else echo "LibreOffice not found; invoice PDF skipped"; fi
python3 "$HERE/build.py" "$OUT/data.json" "$HERE/template.html" "$OUT/index.html" \
  --tag "$TAG" --src-wex "$WEX" --src-roster "$ROSTER" --invoice-pdf "$PDF" "$@"
rm -f "$OUT/data.json" "$PDF"
cp "$OUT/index.html" "$ROOT/index.html"
echo "Built reports/$MONTH/index.html and updated index.html (latest)."
