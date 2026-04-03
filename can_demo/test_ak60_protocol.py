#!/usr/bin/env python3
"""Unit checks for AK60 CAN framing (no hardware). Run: python test_ak60_protocol.py"""
from __future__ import annotations

import sys

from ak60_can import (
    SET_MIT,
    SET_RPM,
    STATUS_PACKET_TYPE,
    build_init_frame,
    build_mit,
    build_set_rpm,
    extended_id,
    parse_motor_status_servo,
    status_extended_id,
)


def test_extended_id() -> None:
    assert extended_id(104, 0) == 0x68
    assert extended_id(104, SET_RPM) == (0x68 | (3 << 8)) == 0x368
    assert extended_id(104, SET_MIT) == (0x68 | (8 << 8)) == 0x868
    assert status_extended_id(104) == (0x68 | (STATUS_PACKET_TYPE << 8)) == 0x2968


def test_set_rpm_payload() -> None:
    m = build_set_rpm(104, 100)
    assert m.is_extended_id
    assert m.arbitration_id == 0x368
    assert m.data == b"\x00\x00\x00\x64"  # 100 BE int32


def test_init_frame() -> None:
    m = build_init_frame()
    assert m.arbitration_id == 0
    assert m.is_extended_id
    assert m.data == bytes([0xAA] * 8)


def test_mit_frame() -> None:
    m = build_mit(104, 0.0, 0.0, 0.0, 0.0, 1.0)
    assert m.arbitration_id == 0x868
    assert len(m.data) == 8


def test_parse_status() -> None:
    # Synthetic 8-byte telemetry for motor 104
    msg = __import__("can").Message(
        arbitration_id=status_extended_id(104),
        is_extended_id=True,
        data=bytes([0x00, 0x64, 0x00, 0x00, 0x00, 0x00, 0x1A, 0x00]),
    )
    st = parse_motor_status_servo(104, msg)
    assert st is not None
    assert abs(st.pos - 10.0) < 0.01  # pos_int=100 -> *0.1


def main() -> int:
    test_extended_id()
    test_set_rpm_payload()
    test_init_frame()
    test_mit_frame()
    test_parse_status()
    print("test_ak60_protocol: all checks OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
