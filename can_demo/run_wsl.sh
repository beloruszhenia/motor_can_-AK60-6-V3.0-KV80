#!/usr/bin/env bash
# Запуск демо з WSL. Шлях до проєкту на диску C: — змініть за потреби.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if ! python3 -c "import can" 2>/dev/null; then
  echo "Встановіть python-can: sudo apt update && sudo apt install -y python3-can"
  exit 1
fi

if ! ip link show can0 &>/dev/null; then
  echo "Інтерфейс can0 не знайдено."
  echo "1) Підключіть UCAN по USB і передайте пристрій у WSL (Windows: usbipd list / usbipd attach --wsl --busid ...)."
  echo "2) У WSL перевірте: ls /sys/bus/usb/drivers/gs_usb  або dmesg | tail"
  echo "3) Підніміть шину: sudo ip link set can0 up type can bitrate 1000000"
  exit 1
fi

exec python3 demo_two_motors.py "$@"
