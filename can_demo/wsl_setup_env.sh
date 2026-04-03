#!/usr/bin/env bash
# Налаштування середовища у WSL: python-can, can0 @ 1 Mbps, перевірка.
# Виклик з Windows: scripts/open_wsl_can_demo.ps1 або: bash wsl_setup_env.sh
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
export MOTOR_CAN_DEMO_DIR="$SCRIPT_DIR"
export CAN_IFACE="${CAN_IFACE:-can0}"

echo "=== Налаштування середовища CAN demo (WSL) ==="
echo ""

if ! python3 -c "import can" 2>/dev/null; then
  echo "Встановлення python3-can (потрібен sudo)..."
  sudo apt-get update -qq
  sudo apt-get install -y python3-can
else
  echo "OK: python-can уже встановлено"
fi

if ip link show "$CAN_IFACE" &>/dev/null; then
  echo "Піднімаємо $CAN_IFACE @ 1 Mbps (sudo)..."
  sudo ip link set "$CAN_IFACE" up type can bitrate "${CAN_BITRATE:-1000000}"
  ip -brief link show "$CAN_IFACE" || true
else
  echo "Інтерфейс $CAN_IFACE не знайдено — спочатку usbipd attach у Windows (див. WSL_1_2_3.md)."
fi

echo ""
bash wsl_check.sh

echo ""
echo "Каталог: $SCRIPT_DIR"
echo "Демо: python3 demo_two_motors.py --channel $CAN_IFACE --mode init_only"
