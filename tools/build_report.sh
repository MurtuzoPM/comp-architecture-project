#!/bin/sh
# Build report/REPORT.pdf from report/REPORT.md (needs pandoc and Google Chrome/Chromium).
set -e
cd "$(dirname "$0")/../report"
pandoc REPORT.md -s --embed-resources --css style.css -o REPORT.html
CHROME=$(command -v google-chrome || command -v chromium || command -v chromium-browser)
"$CHROME" --headless --disable-gpu --no-pdf-header-footer --print-to-pdf=REPORT.pdf REPORT.html 2>/dev/null
echo "wrote report/REPORT.pdf"
