#!/usr/bin/env python3
"""Bus diagnostics: compare commanded mode vs telemetry (spd/pos). Run from can_demo/."""
from __future__ import annotations

import argparse
import sys
import time

import can

from ak60_can import (
    build_init_frame,
    build_mit,
    build_set_duty,
    build_set_pos_spd,
    build_set_rpm,
    parse_motor_status_servo,
    status_extended_id,
)


def open_bus(interface: str, channel: str, bitrate: int) -> can.Bus:
    kwargs: dict = {"interface": interface, "channel": channel}
    if interface in ("socketcan", "socketcan_fd", "slcan"):
        kwargs["bitrate"] = bitrate
    return can.interface.Bus(**kwargs)


def drain_rx(bus: can.Bus, timeout_s: float) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if bus.recv(timeout=0.05) is None:
            break


def sample_motor(
    bus: can.Bus, motor_id: int, duration_s: float, send_cmd
) -> dict:
    """Call send_cmd() each period; collect max |spd|, pos min/max from 0x29 frames."""
    tid = status_extended_id(motor_id)
    spd_vals: list[float] = []
    pos_vals: list[float] = []
    cur_vals: list[float] = []
    err_vals: list[int] = []
    t_end = time.monotonic() + duration_s
    while time.monotonic() < t_end:
        send_cmd()
        msg = bus.recv(timeout=0.02)
        if msg is None or not msg.is_extended_id:
            continue
        if msg.arbitration_id != tid:
            continue
        st = parse_motor_status_servo(motor_id, msg)
        if st:
            spd_vals.append(st.spd)
            pos_vals.append(st.pos)
            cur_vals.append(st.current_a)
            err_vals.append(st.error_code)
    return {
        "spd_max_abs": max((abs(x) for x in spd_vals), default=0.0),
        "pos_span": (min(pos_vals), max(pos_vals)) if pos_vals else (0.0, 0.0),
        "cur_max_abs": max((abs(x) for x in cur_vals), default=0.0),
        "last_err": err_vals[-1] if err_vals else -1,
        "n": len(spd_vals),
    }


def main() -> int:
    p = argparse.ArgumentParser(description="AK60 CAN motion diagnostic")
    p.add_argument("--interface", default="socketcan")
    p.add_argument("--channel", default="can0")
    p.add_argument("--bitrate", type=int, default=1_000_000)
    p.add_argument("--motor", type=int, default=104, help="Primary motor controller_id (default 104)")
    args = p.parse_args()
    mid = args.motor & 0xFF

    try:
        bus = open_bus(args.interface, args.channel, args.bitrate)
    except Exception as e:
        print("Failed to open CAN:", e, file=sys.stderr)
        return 1

    print(f"Motor {mid} (#0x{mid:02x}), interface={args.interface} channel={args.channel}")
    bus.send(build_init_frame())
    time.sleep(0.1)
    drain_rx(bus, 0.3)

    # 1) SET_RPM: constant moderate command
    print("\n--- Test SET_RPM +200 @ ~100 Hz for 1.5s ---")
    r = sample_motor(
        bus,
        mid,
        1.5,
        lambda: bus.send(build_set_rpm(mid, 200)),
    )
    print(f"  telemetry samples={r['n']} spd_max_abs={r['spd_max_abs']:.1f} "
          f"pos_span=({r['pos_span'][0]:.2f},{r['pos_span'][1]:.2f}) "
          f"cur_max_abs={r['cur_max_abs']:.3f}A last_err=0x{r['last_err']:02x}")

    # 2) SET_DUTY small open-loop (doc: try 0.01–0.05)
    print("\n--- Test SET_DUTY 0.04 for 1.0s ---")
    drain_rx(bus, 0.05)
    r = sample_motor(
        bus,
        mid,
        1.0,
        lambda: bus.send(build_set_duty(mid, 0.04)),
    )
    print(f"  telemetry samples={r['n']} spd_max_abs={r['spd_max_abs']:.1f} "
          f"pos_span=({r['pos_span'][0]:.2f},{r['pos_span'][1]:.2f}) "
          f"cur_max_abs={r['cur_max_abs']:.3f}A last_err=0x{r['last_err']:02x}")
    bus.send(build_set_duty(mid, 0.0))

    # 3) MIT: velocity command with Kp=Kd=0 (pure v/t_ff path per doc matrix)
    print("\n--- Test MIT v_des=15 rad/s, kp=kd=0, t_ff=0 for 1.0s ---")
    drain_rx(bus, 0.05)
    r = sample_motor(
        bus,
        mid,
        1.0,
        lambda: bus.send(build_mit(mid, 0.0, 15.0, 0.0, 0.0, 0.0)),
    )
    print(f"  telemetry samples={r['n']} spd_max_abs={r['spd_max_abs']:.1f} "
          f"pos_span=({r['pos_span'][0]:.2f},{r['pos_span'][1]:.2f}) "
          f"cur_max_abs={r['cur_max_abs']:.3f}A last_err=0x{r['last_err']:02x}")

    # 4) SET_POS_SPD: same numbers as reference Arduino (fixed switch(6) branch)
    print("\n--- Test SET_POS_SPD pos=180 spd=2000 RPA=2000 for 1.0s ---")
    drain_rx(bus, 0.05)
    r = sample_motor(
        bus,
        mid,
        1.0,
        lambda: bus.send(build_set_pos_spd(mid, 180.0, 2000, 2000)),
    )
    print(f"  telemetry samples={r['n']} spd_max_abs={r['spd_max_abs']:.1f} "
          f"pos_span=({r['pos_span'][0]:.2f},{r['pos_span'][1]:.2f}) "
          f"cur_max_abs={r['cur_max_abs']:.3f}A last_err=0x{r['last_err']:02x}")

    bus.send(build_set_rpm(mid, 0))
    bus.shutdown()
    print("\nDone. If spd_max_abs stays ~0 and pos_span tiny for all tests, check:")
    print("  - CubeMars Tool: control mode / enable / CAN as command source")
    print("  - Power stage, e-stop, mechanical brake")
    print("  - Termination / GND (see docs/CAN_PROTOCOL_*.md §8)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
