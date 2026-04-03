"""CubeMars AK V3.0 CAN helpers. Matches AK-V3.ino."""
from __future__ import annotations
import struct
from dataclasses import dataclass
import can

SET_DUTY, SET_CURRENT, SET_CURRENT_BRAKE = 0, 1, 2
SET_RPM, SET_POS, SET_ORIGIN_HERE, SET_POS_SPD, SET_MIT = 3, 4, 5, 6, 8
STATUS_PACKET_TYPE = 0x29
P_MIN, P_MAX = -12.5, 12.5
V_MIN, V_MAX = -45.0, 45.0
T_MIN, T_MAX = -18.0, 18.0
KP_MIN, KP_MAX = 0.0, 500.0
KD_MIN, KD_MAX = 0.0, 5.0

def extended_id(controller_id: int, packet_type: int) -> int:
    return (controller_id & 0xFF) | ((packet_type & 0xFF) << 8)

def status_extended_id(controller_id: int) -> int:
    return extended_id(controller_id, STATUS_PACKET_TYPE)

def _i32_be(x: int) -> bytes:
    return struct.pack(">i", int(x))

def build_init_frame() -> can.Message:
    return can.Message(arbitration_id=0, is_extended_id=True, is_fd=False, data=bytes([0xAA] * 8))

def build_set_duty(controller_id: int, duty: float) -> can.Message:
    val = int(round(duty * 100_000.0))
    return can.Message(arbitration_id=extended_id(controller_id, SET_DUTY), is_extended_id=True, data=_i32_be(val))

def build_set_current(controller_id: int, current_a: float) -> can.Message:
    val = int(round(current_a * 1000.0))
    return can.Message(arbitration_id=extended_id(controller_id, SET_CURRENT), is_extended_id=True, data=_i32_be(val))

def build_set_current_brake(controller_id: int, current_a: float) -> can.Message:
    val = int(round(current_a * 1000.0))
    return can.Message(arbitration_id=extended_id(controller_id, SET_CURRENT_BRAKE), is_extended_id=True, data=_i32_be(val))

def build_set_rpm(controller_id: int, rpm: float) -> can.Message:
    val = int(round(rpm))
    return can.Message(arbitration_id=extended_id(controller_id, SET_RPM), is_extended_id=True, data=_i32_be(val))

def build_set_pos(controller_id: int, pos_deg: float) -> can.Message:
    val = int(round(pos_deg * 10_000.0))
    return can.Message(arbitration_id=extended_id(controller_id, SET_POS), is_extended_id=True, data=_i32_be(val))

def build_set_origin(controller_id: int, mode: int) -> can.Message:
    return can.Message(arbitration_id=extended_id(controller_id, SET_ORIGIN_HERE), is_extended_id=True, data=bytes([mode & 0xFF]))

def build_set_pos_spd(controller_id: int, pos_deg: float, spd: int, rpa: int) -> can.Message:
    p = int(round(pos_deg * 10_000.0))
    s = int(round(spd / 10.0))
    r = int(round(rpa / 10.0))
    payload = struct.pack(">i", p) + struct.pack(">hh", s, r)
    return can.Message(arbitration_id=extended_id(controller_id, SET_POS_SPD), is_extended_id=True, data=payload)

def float_to_uint(x: float, x_min: float, x_max: float, bits: int) -> int:
    span = x_max - x_min
    if x < x_min:
        x = x_min
    elif x > x_max:
        x = x_max
    return int((x - x_min) * ((1 << bits) - 1) / span)

def build_mit(controller_id: int, p_des: float, v_des: float, kp: float, kd: float, t_ff: float) -> can.Message:
    p_int = float_to_uint(p_des, P_MIN, P_MAX, 16)
    v_int = float_to_uint(v_des, V_MIN, V_MAX, 12)
    kp_int = float_to_uint(kp, KP_MIN, KP_MAX, 12)
    kd_int = float_to_uint(kd, KD_MIN, KD_MAX, 12)
    t_int = float_to_uint(t_ff, T_MIN, T_MAX, 12)
    buf = bytearray(8)
    buf[0] = (kp_int >> 4) & 0xFF
    buf[1] = ((kp_int & 0xF) << 4) | ((kd_int >> 8) & 0xFF)
    buf[2] = kd_int & 0xFF
    buf[3] = (p_int >> 8) & 0xFF
    buf[4] = p_int & 0xFF
    buf[5] = (v_int >> 4) & 0xFF
    buf[6] = ((v_int & 0xF) << 4) | ((t_int >> 8) & 0xFF)
    buf[7] = t_int & 0xFF
    return can.Message(arbitration_id=extended_id(controller_id, SET_MIT), is_extended_id=True, data=bytes(buf))

@dataclass
class MotorStatus:
    controller_id: int
    pos: float
    spd: float
    current_a: float
    temp_c: int
    error_code: int

def parse_motor_status_servo(controller_id: int, msg: can.Message):
    if not msg.is_extended_id or msg.dlc < 8:
        return None
    if msg.arbitration_id != status_extended_id(controller_id):
        return None
    d = msg.data
    pos_i = int.from_bytes(d[0:2], "big", signed=True)
    spd_i = int.from_bytes(d[2:4], "big", signed=True)
    cur_i = int.from_bytes(d[4:6], "big", signed=True)
    return MotorStatus(
        controller_id=controller_id,
        pos=float(pos_i) * 0.1,
        spd=float(spd_i) * 10.0,
        current_a=float(cur_i) * 0.01,
        temp_c=int(d[6]) if len(d) > 6 else 0,
        error_code=int(d[7]) if len(d) > 7 else 0,
    )

def describe_id(arbitration_id: int, is_extended: bool) -> str:
    if not is_extended:
        return f"0x{arbitration_id:03X}"
    aid = arbitration_id & 0x1FFFFFFF
    low = aid & 0xFF
    ptype = (aid >> 8) & 0xFF
    return f"0x{aid:08X} motor=0x{low:02X} pkt=0x{ptype:02X}"
