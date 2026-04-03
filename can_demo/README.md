# CAN demo: два мотори AK V3.0

Залежності: Python 3.10+, `python-can`.

```bash
cd can_demo
pip install -r requirements.txt
```

### Перевірка без заліза (CAN не потрібен)

```bash
python3 test_ak60_protocol.py
```

Очікується: `test_ak60_protocol: all checks OK` (перевірка EID, payload, MIT, розбір телеметрії).

### Два демо: Servo (типи 0–6) і MIT (тип 8)

Один CAN-транспорт; різні **формати команд** (див. [../docs/CAN_PROTOCOL_AK60-6_V3_KV80.md](../docs/CAN_PROTOCOL_AK60-6_V3_KV80.md)):

| Скрипт | Протокол у сенсі демо |
|--------|------------------------|
| `demo_servo_can.py` | Servo: `SET_RPM`, `SET_POS_SPD`, … **без** `SET_MIT` |
| `demo_mit_can.py` | MIT: лише `SET_MIT` (імпеданс / v_des / t_ff) |

Приклади:

```bash
python3 demo_servo_can.py --channel can0 --mode hold_rpm --hold-rpm 100
python3 demo_servo_can.py --channel can0 --mode pos_spd --pos 180 --spd 2000 --rpa 2000
python3 demo_mit_can.py --channel can0 --mode sweep_p --amp 0.3 --kp 20 --kd 0.5
```

`demo_two_motors.py` лишається комбінованим (кілька режимів у одному файлі).

## WSL2 (Windows)

Повна інструкція кроками **1 → 2 → 3**: **[WSL_1_2_3.md](WSL_1_2_3.md)** (Windows usbipd → підняти `can0` → Python / демо).

**З Windows однією командою** (відкриває WSL, ставить `python-can`, піднімає `can0` якщо є, запускає `wsl_check.sh`, залишає інтерактивний bash у `can_demo`):

- `scripts\open_wsl_can_demo.cmd` (подвійний клік або з `cmd`)
- або PowerShell: `powershell -ExecutionPolicy Bypass -File "..\scripts\open_wsl_can_demo.ps1"` з каталогу `can_demo`

Інший дистрибутив WSL: `open_wsl_can_demo.ps1 -WslDistro Ubuntu`. Лише налаштування без нової оболонки: `-SetupOnly`.

Коротко:

1. **Windows (адмін):** `scripts\usbipd_canable.ps1` або вручну `usbipd bind` / `usbipd attach --wsl` (див. [WSL_1_2_3.md](WSL_1_2_3.md)).
2. **WSL:** `sudo ip link set can0 up type can bitrate 1000000` (після появи `can0`).
3. **WSL:** `sudo apt install -y python3-can`, потім `python3 test_ak60_protocol.py`, `python3 demo_two_motors.py --channel can0 --mode init_only`.

Перевірка стану: `bash wsl_check.sh` (у каталозі `can_demo`).

**Якщо в WSL `modprobe gs_usb` пише `Module ... not found`:** у стандартному ядрі WSL2 часто **немає `gs_usb`** — `can0` через CANable у WSL може бути недоступний; варіанти: **SLCAN/COM на Windows** (див. нижче), Linux з повним ядром, або **збірка власного ядра WSL з `CONFIG_CAN_GS_USB`**: [../docs/WSL_KERNEL_BUILD_GS_USB.md](../docs/WSL_KERNEL_BUILD_GS_USB.md). Коротко також: [WSL_1_2_3.md](WSL_1_2_3.md).

Якщо вікно PowerShell з **usbipd_canable.ps1** зникає — див. [WSL_1_2_3.md](WSL_1_2_3.md) крок 1 і лог `%TEMP%\usbipd_canable_last.log`.

### Вручну (usbipd)

- [usbipd-win](https://github.com/dorssel/usbipd-win/wiki/WSL-support) — `usbipd list`, `bind`, `attach --wsl`.

## Linux + UCAN (gs_usb / SocketCAN)

```bash
sudo ip link set can0 up type can bitrate 1000000
# За замовчуванням уже motor1=104, motor2=105 — прапорці можна не вказувати:
python demo_two_motors.py --channel can0 --mode sweep_rpm --rpm-max 20
# Явно:
python demo_two_motors.py --channel can0 --motor1 104 --motor2 105 --mode sweep_rpm --rpm-max 20
```

Режими `--mode`:

- `init_only` — лише кадр ініціалізації (`ID 0`, дані `AA…`), як у Arduino-демо.
- `sweep_rpm` — синусоїда по швидкості для двох моторів у протифазі (перевірка обох ID).
- `mit_ff` — коротка серія MIT з малим `t_ff` (узгодьте `--t-ff` з мануалом).
- `listen` — читання телеметрії з ID `0x29` у старшому байті типу (див. протокол).

Адреси `--motor1` / `--motor2` — десяткові **controller_id**. У цьому проєкті за замовчуванням: **104** (`0x68`) і **105** (`0x69`). Два приводи повинні мати **різні** ID, узгоджені з CubeMars Tool / прошивкою.

## Windows

**`--interface socketcan` і `--channel can0` не працюють у нативному Windows** (помилка на кшталт `WinError 10047`). SocketCAN є лише в Linux.

Повідомлення `socket.CMSG_SPACE not available on this platform` від `python-can` на Windows зазвичай **не критичне**; проблема саме в спробі відкрити `can0`.

Що робити:

1. **WSL2 (рекомендовано для UCAN / gs_usb)**  
   Підключіть адаптер USB, передайте його в WSL (`usbipd`), у дистрибутиві Linux встановіть драйвер `gs_usb`, підніміть інтерфейс:
   `sudo ip link set can0 up type can bitrate 1000000`  
   Запускайте скрипт **з Python у WSL**, не з `python.exe` у Windows.

2. **SLCAN (якщо адаптер з’являється як COM-порт)**  
   Підставте свій порт:
   `python demo_two_motors.py --interface slcan --channel COM3 --bitrate 1000000`

3. **Інший адаптер** з підтримкою [python-can на Windows](https://python-can.readthedocs.io/en/stable/interfaces.html) (PCAN, IXXAT тощо).

Протокол і локальні PDF: [../docs/CAN_PROTOCOL_AK60-6_V3_KV80.md](../docs/CAN_PROTOCOL_AK60-6_V3_KV80.md), [../docs/vendor/cubemars/](../docs/vendor/cubemars/).
