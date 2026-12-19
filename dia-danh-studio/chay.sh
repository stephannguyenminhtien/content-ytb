#!/bin/bash
# Gọi bộ máy bằng Python riêng của thư mục này. Ví dụ: ./chay.sh make bi-an --markets vi
cd "$(dirname "$0")"
export PYTHONIOENCODING=utf-8
exec .venv/bin/python -m studio "$@"
