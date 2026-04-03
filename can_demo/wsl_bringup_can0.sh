#!/usr/bin/env bash
# Підняти can0 після usbipd attach (WSL). Потрібен sudo.
set -euo pipefail
IFACE="${CAN_IFACE:-can0}"
BITRATE="${CAN_BITRATE:-1000000}"
if ! ip link show "$IFACE" &>/dev/null; then
  echo "Інтерфейс $IFACE не знайдено. Перевірте usbipd attach і dmesg." >&2
  exit 1
fi
sudo ip link set "$IFACE" up type can bitrate "$BITRATE"
ip -details link show "$IFACE"
echo "OK: $IFACE @ ${BITRATE} bps"
