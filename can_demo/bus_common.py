"""Shared python-can bus open + Windows SocketCAN hint for can_demo scripts."""
from __future__ import annotations

import sys

import can


def open_bus(interface: str, channel: str, bitrate: int) -> can.Bus:
    kwargs: dict = {"interface": interface, "channel": channel}
    if interface in ("socketcan", "socketcan_fd", "slcan"):
        kwargs["bitrate"] = bitrate
    return can.interface.Bus(**kwargs)


def print_windows_socketcan_help(script_filename: str) -> None:
    print(
        "SocketCAN (--interface socketcan, --channel can0) працює лише в Linux.\n"
        "У нативному Windows цей режим недоступний (WinError 10047 / incompatible protocol).\n\n"
        "Варіанти:\n"
        "  1) WSL2 + Ubuntu: підключіть UCAN USB, у WSL2 увімкніть usbipd і драйвер gs_usb, "
        "потім: sudo ip link set can0 up type can bitrate 1000000\n"
        "  2) Якщо адаптер видно як COM-порт (прошивка SLCAN): "
        f"python {script_filename} --interface slcan --channel COM3 --bitrate 1000000\n"
        "  3) Інший адаптер з підтримкою python-can на Windows (PCAN, IXXAT тощо) — див. "
        "https://python-can.readthedocs.io/en/stable/interfaces.html\n",
        file=sys.stderr,
    )
