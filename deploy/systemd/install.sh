#!/usr/bin/env bash
set -euo pipefail

mode=${1:-}
case "$mode" in
  cpu) unit=embedder-cpu.service ;;
  gpu) unit=embedder-gpu.service ;;
  *)
    echo "Usage: $0 <cpu|gpu>" >&2
    exit 2
    ;;
esac

root_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
sudo systemctl disable --now dzen-embedder.service 2>/dev/null || true
sudo install -D -m 644 "$root_dir/$unit" /etc/systemd/system/embedder.service
sudo systemctl daemon-reload
sudo systemctl enable --now embedder.service
