#!/usr/bin/env bash
# Швидка перевірка після кроків 1–3 (WSL). Запуск: bash wsl_check.sh
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== WSL check (кроки 1–3) ==="
echo ""

echo "[1] USB → WSL: інтерфейс can0"
if ip link show can0 &>/dev/null; then
  echo "    OK: can0 є"
  ip -brief link show can0 || true
else
  echo "    FAIL: немає can0 — у Windows: usbipd bind/attach (див. WSL_1_2_3.md крок 1)"
  echo "    Далі без can0 перевіряємо лише Python-тест протоколу (крок 3)..."
fi

echo ""
echo "[2] can0 UP @ 1 Mbps"
if ip link show can0 &>/dev/null; then
  if ip link show can0 | grep -q "state UP"; then
    echo "    OK: інтерфейс піднятий"
  else
    echo "    ЗРОБІТЬ: sudo ip link set can0 up type can bitrate 1000000"
  fi
else
  echo "    (пропущено — немає can0)"
fi

echo ""
echo "[3] python-can і test_ak60_protocol.py"
if ! python3 -c "import can" 2>/dev/null; then
  echo "    FAIL: sudo apt update && sudo apt install -y python3-can"
  exit 1
fi
echo "    OK: import can"
python3 test_ak60_protocol.py

echo ""
if ip link show can0 &>/dev/null && ip link show can0 | grep -q "state UP"; then
  echo "Шина готова. Демо: python3 demo_two_motors.py --channel can0 --mode init_only"
else
  echo "Протокол OK. Для демо на шині завершіть кроки 1–2, потім demo_two_motors.py"
fi
