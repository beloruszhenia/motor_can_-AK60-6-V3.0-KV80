#!/usr/bin/env python3
"""
Демо протоколу Servo (AK V3.0): кадри з типами 0–6 у EID — duty/current/rpm/pos/pos_spd тощо.
Телеметрія в прикладі — кадри типу 0x29 (parse_motor_status_servo).
MIT (тип 8) тут не використовується; див. demo_mit_can.py.
"""
from __future__ import annotations

import argparse
import math
import sys
import time

import can
from ak60_can import (
    build_init_frame,
    build_set_pos_spd,
    build_set_rpm,
    parse_motor_status_servo,
    status_extended_id,
    describe_id,
)
from bus_common import open_bus, print_windows_socketcan_help

DEFAULT_MOTOR1 = 104
DEFAULT_MOTOR2 = 105


def run_listen(bus: can.Bus, motors: list[int], duration: float) -> None:
    deadline = time.monotonic() + duration
    targets = {status_extended_id(m) for m in motors}
    while time.monotonic() < deadline:
        msg = bus.recv(timeout=0.2)
        if msg is None or not msg.is_extended_id or msg.arbitration_id not in targets:
            continue
        mid = msg.arbitration_id & 0xFF
        st = parse_motor_status_servo(mid, msg)
        if st:
            print(
                f"motor {mid}: pos={st.pos:.3f} spd={st.spd:.3f} I={st.current_a:.3f}A "
                f"T={st.temp_c} err=0x{st.error_code:02X}"
            )


def run_sweep_rpm(
    bus: can.Bus, m1: int, m2: int, period_s: float, rpm_max: float, loops: int
) -> None:
    t0 = time.monotonic()
    for loop in range(loops):
        t = time.monotonic() - t0
        w = 2 * math.pi * t / period_s
        bus.send(build_set_rpm(m1, rpm_max * math.sin(w)))
        bus.send(build_set_rpm(m2, rpm_max * math.sin(w + math.pi)))
        msg = bus.recv(timeout=0.01)
        if msg:
            print(describe_id(msg.arbitration_id, msg.is_extended_id), msg.dlc, msg.data.hex())
        time.sleep(0.02)


def run_hold_rpm(
    bus: can.Bus, m1: int, m2: int, rpm1: float, rpm2: float, duration_s: float
) -> None:
    deadline = time.monotonic() + duration_s
    n = 0
    while time.monotonic() < deadline:
        bus.send(build_set_rpm(m1, rpm1))
        bus.send(build_set_rpm(m2, rpm2))
        msg = bus.recv(timeout=0.01)
        if msg and msg.is_extended_id and n % 25 == 0:
            for mid in (m1, m2):
                if msg.arbitration_id != status_extended_id(mid):
                    continue
                st = parse_motor_status_servo(mid, msg)
                if st:
                    print(
                        f"motor {mid}: pos={st.pos:.2f} spd={st.spd:.1f} "
                        f"I={st.current_a:.2f}A err=0x{st.error_code:02X}"
                    )
                break
        time.sleep(0.02)
        n += 1


def run_pos_spd_fixed(
    bus: can.Bus, m1: int, m2: int, pos_deg: float, spd: int, rpa: int, duration_s: float
) -> None:
    """Як референсний Arduino після виправлення: SET_POS_SPD з фіксованими цілями."""
    deadline = time.monotonic() + duration_s
    n = 0
    while time.monotonic() < deadline:
        bus.send(build_set_pos_spd(m1, pos_deg, spd, rpa))
        bus.send(build_set_pos_spd(m2, pos_deg, spd, rpa))
        msg = bus.recv(timeout=0.01)
        if msg and msg.is_extended_id and n % 25 == 0:
            for mid in (m1, m2):
                if msg.arbitration_id != status_extended_id(mid):
                    continue
                st = parse_motor_status_servo(mid, msg)
                if st:
                    print(
                        f"motor {mid}: pos={st.pos:.2f} spd={st.spd:.1f} "
                        f"I={st.current_a:.2f}A err=0x{st.error_code:02X}"
                    )
                break
        time.sleep(0.02)
        n += 1


def main() -> int:
    p = argparse.ArgumentParser(
        description="AK V3.0 CAN demo: Servo protocol (packet types 0–6), not MIT."
    )
    p.add_argument("--interface", default="socketcan")
    p.add_argument("--channel", default="can0")
    p.add_argument("--bitrate", type=int, default=1_000_000)
    p.add_argument("--motor1", type=int, default=DEFAULT_MOTOR1)
    p.add_argument("--motor2", type=int, default=DEFAULT_MOTOR2)
    p.add_argument(
        "--mode",
        choices=("init_only", "listen", "sweep_rpm", "hold_rpm", "pos_spd"),
        default="hold_rpm",
        help="pos_spd: fixed target like Arduino down() intent (see --pos --spd --rpa).",
    )
    p.add_argument("--period", type=float, default=4.0)
    p.add_argument("--rpm-max", type=float, default=30.0)
    p.add_argument("--hold-rpm", type=float, default=120.0)
    p.add_argument("--hold-duration", type=float, default=4.0)
    p.add_argument("--loops", type=int, default=200)
    p.add_argument("--listen-duration", type=float, default=5.0)
    p.add_argument("--pos", type=float, default=180.0, help="pos_spd: target degrees")
    p.add_argument("--spd", type=int, default=2000, help="pos_spd: speed parameter (Arduino demo)")
    p.add_argument("--rpa", type=int, default=2000, help="pos_spd: RPA parameter (Arduino demo)")
    p.add_argument("--pos-spd-duration", type=float, default=4.0)
    args = p.parse_args()
    m1, m2 = args.motor1 & 0xFF, args.motor2 & 0xFF
    script = "demo_servo_can.py"

    if sys.platform == "win32" and args.interface == "socketcan":
        print_windows_socketcan_help(script)
        return 1

    try:
        bus = open_bus(args.interface, args.channel, args.bitrate)
    except Exception as e:
        print("Failed to open CAN bus:", e, file=sys.stderr)
        if sys.platform == "win32":
            print_windows_socketcan_help(script)
        else:
            print(
                "Linux: sudo ip link set",
                args.channel,
                "up type can bitrate",
                args.bitrate,
                file=sys.stderr,
            )
        return 1

    try:
        bus.send(build_init_frame())
        time.sleep(0.05)
        if args.mode == "init_only":
            print("Servo demo: sent init frame (0x00, AA×8) only.")
            return 0
        if args.mode == "listen":
            print(f"Servo demo: listen {args.listen_duration}s (telemetry 0x29) …")
            run_listen(bus, [m1, m2], args.listen_duration)
            return 0
        if args.mode == "pos_spd":
            print(
                f"Servo SET_POS_SPD: motors {m1},{m2} pos={args.pos}° spd={args.spd} rpa={args.rpa} "
                f"{args.pos_spd_duration}s"
            )
            run_pos_spd_fixed(bus, m1, m2, args.pos, args.spd, args.rpa, args.pos_spd_duration)
            bus.send(build_set_rpm(m1, 0))
            bus.send(build_set_rpm(m2, 0))
            print("Stopped (SET_RPM 0 as safe idle).")
            return 0
        if args.mode == "hold_rpm":
            r = args.hold_rpm
            print(f"Servo SET_RPM hold: {m1}=+{r:.1f} {m2}=-{r:.1f} RPM, {args.hold_duration}s")
            run_hold_rpm(bus, m1, m2, r, -r, args.hold_duration)
            bus.send(build_set_rpm(m1, 0))
            bus.send(build_set_rpm(m2, 0))
            print("Stopped (RPM=0).")
            return 0
        print(f"Servo SET_RPM sweep: motors {m1},{m2}, peak={args.rpm_max} RPM")
        run_sweep_rpm(bus, m1, m2, args.period, args.rpm_max, args.loops)
        bus.send(build_set_rpm(m1, 0))
        bus.send(build_set_rpm(m2, 0))
        print("Stopped (RPM=0).")
        return 0
    finally:
        try:
            bus.shutdown()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
