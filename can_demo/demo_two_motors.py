#!/usr/bin/env python3
"""Demo: two CubeMars AK V3.0 actuators on one CAN bus (python-can)."""
from __future__ import annotations

import argparse
import math
import sys
import time

import can
from ak60_can import (
    build_init_frame,
    build_mit,
    build_set_rpm,
    parse_motor_status_servo,
    status_extended_id,
    describe_id,
)
from bus_common import open_bus, print_windows_socketcan_help

# За замовчуванням: перший привод CAN_ID=104, другий CAN_ID=105 (CubeMars controller_id).
DEFAULT_MOTOR1_CAN_ID = 104
DEFAULT_MOTOR2_CAN_ID = 105


def run_listen(bus: can.Bus, motors: list[int], duration: float) -> None:
    deadline = time.monotonic() + duration
    targets = {status_extended_id(m) for m in motors}
    while time.monotonic() < deadline:
        msg = bus.recv(timeout=0.2)
        if msg is None:
            continue
        if not msg.is_extended_id:
            continue
        if msg.arbitration_id not in targets:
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
    loop = 0
    while loop < loops:
        t = time.monotonic() - t0
        w = 2 * math.pi * t / period_s
        r1 = rpm_max * math.sin(w)
        r2 = rpm_max * math.sin(w + math.pi)
        bus.send(build_set_rpm(m1, r1))
        bus.send(build_set_rpm(m2, r2))
        msg = bus.recv(timeout=0.01)
        if msg:
            print(describe_id(msg.arbitration_id, msg.is_extended_id), msg.dlc, msg.data.hex())
        time.sleep(0.02)
        loop += 1


def run_mit_ff(bus: can.Bus, m1: int, m2: int, t_ff: float, count: int) -> None:
    for _ in range(count):
        bus.send(build_mit(m1, 0, 0, 0, 0, t_ff))
        bus.send(build_mit(m2, 0, 0, 0, 0, -t_ff))
        time.sleep(0.05)


def run_hold_rpm(
    bus: can.Bus, m1: int, m2: int, rpm1: float, rpm2: float, duration_s: float
) -> None:
    """Constant speed (no sine); easier to see rotation than sweep_rpm near zero-crossings."""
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


def main() -> int:
    p = argparse.ArgumentParser(description="AK60 dual-motor CAN demo (extended frames)")
    p.add_argument(
        "--interface",
        default="socketcan",
        help="python-can backend: socketcan (Linux), slcan (COM), pcan, ... Див. python-can docs.",
    )
    p.add_argument(
        "--channel",
        default="can0",
        help="Linux SocketCAN: can0. Windows SLCAN: COM3 тощо.",
    )
    p.add_argument("--bitrate", type=int, default=1_000_000)
    p.add_argument(
        "--motor1",
        type=int,
        default=DEFAULT_MOTOR1_CAN_ID,
        help="CAN controller ID мотора 1 (за замовчуванням 104)",
    )
    p.add_argument(
        "--motor2",
        type=int,
        default=DEFAULT_MOTOR2_CAN_ID,
        help="CAN controller ID мотора 2 (за замовчуванням 105)",
    )
    p.add_argument(
        "--mode",
        choices=("init_only", "sweep_rpm", "hold_rpm", "mit_ff", "listen"),
        default="sweep_rpm",
    )
    p.add_argument("--period", type=float, default=4.0)
    p.add_argument("--rpm-max", type=float, default=30.0)
    p.add_argument(
        "--hold-rpm",
        type=float,
        default=120.0,
        help="hold_rpm: target |RPM| for motor1; motor2 gets the opposite sign (antiphase).",
    )
    p.add_argument("--hold-duration", type=float, default=4.0)
    p.add_argument("--loops", type=int, default=200)
    p.add_argument("--t-ff", type=float, default=0.2)
    p.add_argument("--mit-count", type=int, default=40)
    p.add_argument("--listen-duration", type=float, default=5.0)
    args = p.parse_args()
    m1, m2 = args.motor1 & 0xFF, args.motor2 & 0xFF

    if sys.platform == "win32" and args.interface == "socketcan":
        print_windows_socketcan_help("demo_two_motors.py")
        return 1

    bus = None
    try:
        bus = open_bus(args.interface, args.channel, args.bitrate)
    except Exception as e:
        print("Failed to open CAN bus:", e, file=sys.stderr)
        if sys.platform == "win32":
            print_windows_socketcan_help("demo_two_motors.py")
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
            print("Sent init frame only.")
            return 0
        if args.mode == "listen":
            print(
                f"Listening {args.listen_duration}s for {status_extended_id(m1):#x}, "
                f"{status_extended_id(m2):#x} ..."
            )
            run_listen(bus, [m1, m2], args.listen_duration)
            return 0
        if args.mode == "mit_ff":
            print(f"MIT feedforward: motors {m1},{m2}, t_ff=±{args.t_ff}")
            run_mit_ff(bus, m1, m2, args.t_ff, args.mit_count)
            return 0
        if args.mode == "hold_rpm":
            r = args.hold_rpm
            print(
                f"hold_rpm: motors {m1},{m2}, rpm1={r:+.1f} rpm2={-r:+.1f}, "
                f"{args.hold_duration}s (decoded status ~every 0.5s)"
            )
            run_hold_rpm(bus, m1, m2, r, -r, args.hold_duration)
            bus.send(build_set_rpm(m1, 0))
            bus.send(build_set_rpm(m2, 0))
            print("Stopped (RPM=0).")
            return 0
        print(f"sweep_rpm: motors {m1},{m2}, peak={args.rpm_max} RPM, period={args.period}s")
        run_sweep_rpm(bus, m1, m2, args.period, args.rpm_max, args.loops)
        bus.send(build_set_rpm(m1, 0))
        bus.send(build_set_rpm(m2, 0))
        print("Stopped (RPM=0).")
        return 0
    finally:
        if bus is not None:
            try:
                bus.shutdown()
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
