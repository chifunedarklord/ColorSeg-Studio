#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if [ ! -x .venv/bin/python ]; then
    printf '%s\n' 'Chưa cài ColorSeg Studio. Chạy ./setup.sh trước.' >&2
    exit 1
fi
if ! .venv/bin/python -c 'import PySide6, cv2, numpy, openpyxl, reportlab' 2>/dev/null; then
    printf '%s\n' 'Thiếu thư viện. Chạy ./setup.sh để cài hoặc cập nhật.' >&2
    exit 1
fi
exec ./.venv/bin/python main.py "$@"
