#!/usr/bin/env bash
# Діагностика: чому немає can0 у WSL (CANable / gs_usb). Запуск: bash wsl_diagnose_can0.sh
set +e

echo "=== 1) Ядро WSL ==="
uname -r
echo ""

echo "=== 2) Модуль gs_usb (потрібен для CANable 1d50:606f у режимі candleLight) ==="
if modinfo gs_usb &>/dev/null; then
  modinfo gs_usb | head -5
  echo "    -> модуль Є у дереві модулів"
else
  echo "    -> modinfo gs_usb: НЕ ЗНАЙДЕНО"
  echo "    Без цього драйвера ядро не створює інтерфейс can* для цього USB-пристрою."
fi
echo ""

echo "=== 3) Файли gs_usb у /lib/modules (якщо є) ==="
find "/lib/modules/$(uname -r)" -name '*gs_usb*' 2>/dev/null || echo "    (нічого)"
echo ""

echo "=== 4) USB: чи видно CANable ==="
if command -v lsusb &>/dev/null; then
  lsusb | grep -i 1d50 || lsusb
else
  echo "    Встановіть: sudo apt install usbutils"
fi
echo ""

echo "=== 5) Мережеві інтерфейси CAN ==="
ip link show 2>/dev/null | grep -E '^[0-9]+: can' || echo "    (немає can0, can1, ...)"
echo ""

echo "=== 6) Останні релевантні рядки dmesg (usb / vhci) ==="
dmesg 2>/dev/null | tail -25 | grep -iE 'gs_usb|can |can0|vhci|usb 1-1|1d50' || dmesg 2>/dev/null | tail -12
echo ""

echo "=== Висновок (типова причина у WSL2) ==="
echo "can0 з'являється, коли:"
echo "  - USB-пристрій підключений І"
echo "  - ядро завантажує драйвер gs_usb І"
echo "  - підсистема CAN (socketcan) реєструє netdev."
echo ""
echo "Якщо usbipd attach успішний і lsusb показує 1d50:606f, але modinfo gs_usb відсутній —"
echo "стандартне ядро microsoft-standard-WSL2 часто НЕ містить модуля gs_usb."
echo "Тоді USB видно на шині USB, але драйвер CAN не прив'язується -> can0 НЕ створюється."
echo ""
echo "Що робити: Linux з повним ядром (gs_usb), власне ядро WSL з CONFIG_CAN_GS_USB,"
echo "або інший адаптер/режим (SLCAN/COM), якщо доступний."
echo ""
echo "Перевірка вручну: sudo modprobe gs_usb"
echo "    Якщо знову FATAL: Module gs_usb not found — підтверджено відсутність драйвера в цьому ядрі."
