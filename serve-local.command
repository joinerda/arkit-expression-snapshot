#!/bin/bash
# Double-click (macOS) or run in Terminal to preview the site at http://localhost:8000
# localhost counts as a secure origin, so the webcam works without HTTPS.
cd "$(dirname "$0")" && echo "Open http://localhost:8000 in Chrome or Safari (Ctrl-C to stop)" && python3 -m http.server 8000
