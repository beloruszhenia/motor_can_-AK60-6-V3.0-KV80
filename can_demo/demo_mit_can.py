#!/usr/bin/env python3
"""
Демо протоколу MIT (AK V3.0): кадри SET_MIT — тип 8 у EID, 8 байт (p_des, v_des, kp, kd, t_ff).
Телеметрія на шині зазвичай та сама 0x29, що й у Servo-демо (див. parse_motor_status_servo).
Servo-команди (типи 0–6) тут не шлються; див. demo_servo_can.py.
"""
from __future__ import annotations

import argparse
import math
import sys
import time

import can
from ak60_can import (
    P_MAX,
    P_MIN,
    build_init_frame,
    build_mit,
    parse_motor_status_servo,
    status_extended_id,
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


def mit_idle(bus: can.Bus, m1: int, m2: int) -> None:
    """Безпечна відправка: нульові зусилля/швидкість, без жорсткого утримання позиції."""
    bus.send(build_mit(m1, 0.0, 0.0, 0.0, 0.0, 0.0))
    bus.send(build_mit(m2, 0.0, 0.0, 0.0, 0.0, 0.0))


def run_hold_impedance(
    bus: can.Bus,
    m1: int,
    m2: int,
    p1: float,
    p2: float,
    kp: float,
    kd: float,
    duration_s: float,
) -> None:
    deadline = time.monotonic() + duration_s
    n = 0
    while time.monotonic() < deadline:
        bus.send(build_mit(m1, p1, 0.0, kp, kd, 0.0))
        bus.send(build_mit(m2, p2, 0.0, kp, kd, 0.0))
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


def run_sweep_position(
    bus: can.Bus, m1: int, m2: int, amp: float, period_s: float, kp: float, kd: float, loops: int
) -> None:
    t0 = time.monotonic()
    for loop in range(loops):
        t = time.monotonic() - t0
        w = 2 * math.pi * t / period_s
        o1 = max(P_MIN, min(P_MAX, amp * math.sin(w)))
        o2 = max(P_MIN, min(P_MAX, amp * math.sin(w + math.pi)))
        bus.send(build_mit(m1, o1, 0.0, kp, kd, 0.0))
        bus.send(build_mit(m2, o2, 0.0, kp, kd, 0.0))
        bus.recv(timeout=0.005)
        time.sleep(0.02)


def run_sweep_velocity_ff(
    bus: can.Bus, m1: int, m2: int, v_max: float, period_s: float, loops: int
) -> None:
    """Kp=Kd=0, лише v_des (імпеданс вимкнений — обережно з навантаженням)."""
    t0 = time.monotonic()
    for loop in range(loops):
        t = time.monotonic() - t0
        w = 2 * math.pi * t / period_s
        v1 = v_max * math.sin(w)
        v2 = v_max * math.sin(w + math.pi)
        bus.send(build_mit(m1, 0.0, v1, 0.0, 0.0, 0.0))
        bus.send(build_mit(m2, 0.0, v2, 0.0, 0.0, 0.0))
        bus.recv(timeout=0.005)
        time.sleep(0.02)


def run_t_ff_pulse(
    bus: can.Bus, m1: int, m2: int, t_ff: float, count: int, period_s: float
) -> None:
    for _ in range(count):
        bus.send(build_mit(m1, 0.0, 0.0, 0.0, 0.0, t_ff))
        bus.send(build_mit(m2, 0.0, 0.0, 0.0, 0.0, -t_ff))
        time.sleep(period_s)


def main() -> int:
    p = argparse.ArgumentParser(
        description="AK V3.0 CAN demo: MIT protocol (SET_MIT / packet type 8 only)."
    )
    p.add_argument("--interface", default="socketcan")
    p.add_argument("--channel", default="can0")
    p.add_argument("--bitrate", type=int, default=1_000_000)
    p.add_argument("--motor1", type=int, default=DEFAULT_MOTOR1)
    p.add_argument("--motor2", type=int, default=DEFAULT_MOTOR2)
    p.add_argument(
        "--mode",
        choices=("init_only", "listen", "hold", "sweep_p", "sweep_v", "t_ff"),
        default="sweep_p",
        help="hold: impedance to --p1/--p2; sweep_p: oscillate position; sweep_v: velocity cmd only; t_ff: torque pulses.",
    )
    p.add_argument("--listen-duration", type=float, default=5.0)
    p.add_argument("--hold-duration", type=float, default=4.0)
    p.add_argument("--kp", type=float, default=25.0)
    p.add_argument("--kd", type=float, default=0.8)
    p.add_argument("--p1", type=float, default=0.0, help="hold: desired position motor1 (MIT units, see ak60_can P_MIN/P_MAX)")
    p.add_argument("--p2", type=float, default=0.0)
    p.add_argument("--amp", type=float, default=0.4, help="sweep_p: sine amplitude (clamped to P_MIN/P_MAX)")
    p.add_argument("--period", type=float, default=4.0)
    p.add_argument("--loops", type=int, default=200)
    p.add_argument("--v-max", type=float, default=8.0, help="sweep_v: peak |v_des| (MIT scale, see V_MIN/V_MAX in ak60_can)")
    p.add_argument("--t-ff", type=float, default=0.15)
    p.add_argument("--mit-count", type=int, default=40)
    p.add_argument("--t-ff-period", type=float, default=0.05)
    args = p.parse_args()
    m1, m2 = args.motor1 & 0xFF, args.motor2 & 0xFF
    script = "demo_mit_can.py"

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
            print("MIT demo: sent init frame only; no MIT packets sent.")
            return 0
        if args.mode == "listen":
            print(f"MIT demo: listen {args.listen_duration}s (telemetry 0x29) …")
            run_listen(bus, [m1, m2], args.listen_duration)
            return 0
        if args.mode == "hold":
            print(
                f"MIT hold: motors {m1},{m2} p=({args.p1},{args.p2}) kp={args.kp} kd={args.kd} "
                f"{args.hold_duration}s"
            )
            run_hold_impedance(bus, m1, m2, args.p1, args.p2, args.kp, args.kd, args.hold_duration)
            mit_idle(bus, m1, m2)
            print("MIT idle (zeros).")
            return 0
        if args.mode == "t_ff":
            print(f"MIT t_ff pulse: motors {m1},{m2} ±{args.t_ff}, {args.mit_count} cycles")
            run_t_ff_pulse(bus, m1, m2, args.t_ff, args.mit_count, args.t_ff_period)
            mit_idle(bus, m1, m2)
            print("MIT idle (zeros).")
            return 0
        if args.mode == "sweep_v":
            print(
                f"MIT sweep_v: motors {m1},{m2}, |v_des|≤{args.v_max}, Kp=Kd=0, period={args.period}s — "
                "обережно, без жорсткого імпедансу."
            )
            run_sweep_velocity_ff(bus, m1, m2, args.v_max, args.period, args.loops)
            mit_idle(bus, m1, m2)
            print("MIT idle (zeros).")
            return 0
        print(
            f"MIT sweep_p: motors {m1},{m2}, amp={args.amp}, kp={args.kp} kd={args.kd}, "
            f"period={args.period}s"
        )
        run_sweep_position(bus, m1, m2, args.amp, args.period, args.kp, args.kd, args.loops)
        mit_idle(bus, m1, m2)
        print("MIT idle (zeros).")
        return 0
    finally:
        try:
            bus.shutdown()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
