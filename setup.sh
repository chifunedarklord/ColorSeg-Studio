#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if command -v uv >/dev/null 2>&1; then
    if [ ! -x .venv/bin/python ]; then uv venv .venv; fi
    uv pip install --python .venv/bin/python -r requirements.txt
else
    if [ ! -x .venv/bin/python ]; then
        if ! python3 -m venv .venv; then
            printf '%s\n' 'Không tạo được môi trường Python. Hãy cài python3-venv hoặc uv rồi chạy lại.' >&2
            exit 1
        fi
    fi
    .venv/bin/python -m pip install -r requirements.txt
fi
printf '%s\n' 'Cài đặt hoàn tất. Chạy ./run.sh để mở ColorSeg Studio.'
