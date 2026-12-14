"""Experimental RS232 helper for Linkam T95 / FTIR600 controllers.

Default commands are read-only. Control commands require --send.
The command mapping is based on public third-party T95 integrations, not an
official Linkam protocol document.
"""

from __future__ import annotations

import argparse
import csv
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable

import serial
from serial.tools import list_ports


DEFAULT_BAUD = 19200
DEFAULT_TIMEOUT = 1.5
DEFAULT_SCAN_BAUDS = [19200, 9600, 38400, 57600, 115200]
SAFE_TEMP_MIN = -195.0
SAFE_TEMP_MAX = 600.0
SAFE_RATE_MIN = 0.1
SAFE_RATE_MAX = 150.0


@dataclass
class StatusPacket:
    raw: bytes
    status: int | None
    error: int | None
    pump_status: int | None
    general_status: int | None
    temperature_c: float | None

    @property
    def raw_hex(self) -> str:
        return " ".join(f"{b:02X}" for b in self.raw)

    @property
    def raw_ascii(self) -> str:
        return "".join(chr(b) if 32 <= b <= 126 else "." for b in self.raw)


@dataclass
class DetectionResult:
    port: str
    baudrate: int
    packet: StatusPacket


class T95Serial:
    def __init__(self, port: str, baudrate: int = DEFAULT_BAUD, timeout: float = DEFAULT_TIMEOUT):
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self._serial: serial.Serial | None = None

    def __enter__(self) -> "T95Serial":
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def open(self) -> None:
        self._serial = serial.Serial(
            port=self.port,
            baudrate=self.baudrate,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=0.05,
            write_timeout=1.0,
        )

    def close(self) -> None:
        if self._serial and self._serial.is_open:
            self._serial.close()
        self._serial = None

    @property
    def serial(self) -> serial.Serial:
        if not self._serial:
            raise RuntimeError("Serial port is not open")
        return self._serial

    def transact(self, command: str, read_response: bool = True) -> bytes:
        ser = self.serial
        ser.reset_input_buffer()
        time.sleep(0.05)
        ser.reset_input_buffer()
        ser.write(command.encode("ascii") + b"\r")
        ser.flush()
        if not read_response:
            return b""

        chunks: list[bytes] = []
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            waiting = ser.in_waiting
            data = ser.read(waiting or 1)
            if data:
                chunks.append(data)
                deadline = time.monotonic() + 0.12
            else:
                time.sleep(0.01)
        return b"".join(chunks)

    def read_status(self, attempts: int = 2) -> StatusPacket:
        packet = parse_status_packet(b"")
        for attempt in range(attempts):
            packet = parse_status_packet(self.transact("T"))
            if packet.temperature_c is not None or attempt == attempts - 1:
                return packet
            time.sleep(0.2)
        return packet

    def send_control(self, command: str) -> bytes:
        return self.transact(command, read_response=True)


def parse_status_packet(raw: bytes) -> StatusPacket:
    status = raw[0] if len(raw) >= 1 else None
    error = raw[1] if len(raw) >= 2 else None
    pump_status = raw[2] if len(raw) >= 3 else None
    general_status = raw[3] if len(raw) >= 4 else None
    temperature_c = None

    # Public T95 examples parse bytes 6..9 as a signed 16-bit hex temperature
    # value in tenths of a degree C.
    if len(raw) >= 10:
        try:
            temp_hex = raw[6:10].decode("ascii")
            temp_raw = int(temp_hex, 16)
            if temp_raw & 0x8000:
                temp_raw -= 0x10000
            temperature_c = temp_raw * 0.1
        except (UnicodeDecodeError, ValueError):
            temperature_c = None

    return StatusPacket(
        raw=raw,
        status=status,
        error=error,
        pump_status=pump_status,
        general_status=general_status,
        temperature_c=temperature_c,
    )


def available_ports() -> list[list_ports.ListPortInfo]:
    return list(list_ports.comports())


def prioritized_ports() -> list[str]:
    ports = available_ports()

    def score(port: list_ports.ListPortInfo) -> tuple[int, str]:
        text = f"{port.description} {port.hwid}".lower()
        if "usb" in text or "ftdi" in text or "vid:pid" in text:
            return (0, port.device)
        if "intel" in text or "active management" in text or "sol" in text:
            return (2, port.device)
        return (1, port.device)

    return [port.device for port in sorted(ports, key=score)]


def auto_candidate_ports() -> list[str]:
    candidates = []
    for port in available_ports():
        text = f"{port.description} {port.hwid}".lower()
        if "usb" in text or "ftdi" in text or "vid:pid" in text:
            candidates.append(port.device)
    return candidates or prioritized_ports()


def print_ports() -> int:
    ports = available_ports()
    if not ports:
        print("No serial ports found.")
        return 1
    for port in ports:
        print(f"{port.device:5}  {port.description}")
        print(f"       {port.hwid}")
    return 0


def print_status(packet: StatusPacket) -> None:
    print(f"raw hex:   {packet.raw_hex or '(no response)'}")
    print(f"raw ascii: {packet.raw_ascii or '(no response)'}")
    print(f"status:    {packet.status}")
    print(f"error:     {packet.error}")
    print(f"pump:      {packet.pump_status}")
    print(f"general:   {packet.general_status}")
    temp = None if packet.temperature_c is None else f"{packet.temperature_c:.1f}"
    print(f"temp C:    {temp}")


def probe(port: str, baudrate: int, timeout: float) -> StatusPacket:
    with T95Serial(port, baudrate=baudrate, timeout=timeout) as controller:
        return controller.read_status()


def looks_like_t95(packet: StatusPacket) -> bool:
    return packet.temperature_c is not None and -250.0 <= packet.temperature_c <= 1600.0


def find_t95(
    ports: Iterable[str] | None = None,
    baudrates: Iterable[int] | None = None,
    timeout: float = DEFAULT_TIMEOUT,
) -> DetectionResult | None:
    selected_ports = list(ports or auto_candidate_ports())
    selected_baudrates = list(baudrates or [DEFAULT_BAUD])
    for port in selected_ports:
        for baudrate in selected_baudrates:
            try:
                packet = probe(port, baudrate, timeout)
            except serial.SerialException:
                continue
            if looks_like_t95(packet):
                return DetectionResult(port=port, baudrate=baudrate, packet=packet)
    return None


def scan_ports(ports: Iterable[str] | None, baudrates: Iterable[int], timeout: float) -> int:
    selected_ports = list(ports or prioritized_ports())
    if not selected_ports:
        print("No serial ports found.")
        return 1

    found = False
    for port in selected_ports:
        for baudrate in baudrates:
            try:
                packet = probe(port, baudrate, timeout)
            except serial.SerialException as exc:
                print(f"{port:5} @ {baudrate:<6} serial error: {exc}")
                continue
            marker = "OK" if looks_like_t95(packet) else "--"
            temp = "" if packet.temperature_c is None else f" temp={packet.temperature_c:.1f} C"
            print(f"{marker} {port:5} @ {baudrate:<6} {packet.raw_hex or '(no response)'}{temp}")
            found = found or marker == "OK"
    return 0 if found else 2


def pump_speed_command(speed: int) -> str:
    if type(speed) is not int or not 0 <= speed <= 30:
        raise ValueError("speed must be from 0 to 30")
    return "P" + chr(speed + 48)


def build_control_command(args: argparse.Namespace) -> str:
    name = args.command_name
    if name == "set-rate":
        value = int(round(args.cmin * 100))
        return f"R1{value}"
    if name == "set-limit":
        value = int(round(args.celsius * 10))
        return f"L1{value}"
    if name == "speed":
        return pump_speed_command(args.value)

    fixed = {
        "start": "S",
        "stop": "E",
        "hold": "O",
        "heat": "H",
        "cool": "C",
        "auto": "Pa",
        "manual": "Pm",
    }
    return fixed[name]


def enforce_safety_limits(args: argparse.Namespace) -> None:
    if args.command_name == "set-rate" and not args.allow_out_of_range:
        if not SAFE_RATE_MIN <= args.cmin <= SAFE_RATE_MAX:
            raise ValueError(f"rate outside default safe range {SAFE_RATE_MIN:g}..{SAFE_RATE_MAX:g} C/min")
    if args.command_name == "set-limit" and not args.allow_out_of_range:
        if not SAFE_TEMP_MIN <= args.celsius <= SAFE_TEMP_MAX:
            raise ValueError(f"temperature limit outside default FTIR600 safe range {SAFE_TEMP_MIN:g}..{SAFE_TEMP_MAX:g} C")


def run_control(args: argparse.Namespace) -> int:
    enforce_safety_limits(args)
    command = build_control_command(args)
    print(f"command: {command!r}")
    if not args.send:
        print("dry run only. Add --send to write this command to the controller.")
        return 0

    with T95Serial(args.port, baudrate=args.baud, timeout=args.timeout) as controller:
        response = controller.send_control(command)
    packet = parse_status_packet(response)
    if response:
        print_status(packet)
    else:
        print("command sent; no response received.")
    return 0


def monitor(args: argparse.Namespace) -> int:
    csv_file = None
    writer = None
    if args.csv:
        csv_path = Path(args.csv)
        csv_file = csv_path.open("a", newline="", encoding="utf-8")
        writer = csv.writer(csv_file)
        if csv_path.stat().st_size == 0:
            writer.writerow(["timestamp", "temperature_c", "status", "error", "pump", "general", "raw_hex"])

    try:
        with T95Serial(args.port, baudrate=args.baud, timeout=args.timeout) as controller:
            count = 0
            while args.count is None or count < args.count:
                now = datetime.now().isoformat(timespec="seconds")
                packet = controller.read_status()
                temp = "None" if packet.temperature_c is None else f"{packet.temperature_c:.1f}"
                print(
                    f"{now}  temp={temp} C  status={packet.status} "
                    f"error={packet.error} pump={packet.pump_status} raw={packet.raw_hex}"
                )
                if writer:
                    writer.writerow(
                        [
                            now,
                            packet.temperature_c,
                            packet.status,
                            packet.error,
                            packet.pump_status,
                            packet.general_status,
                            packet.raw_hex,
                        ]
                    )
                    csv_file.flush()
                count += 1
                time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nmonitor stopped.")
        return 0
    finally:
        if csv_file:
            csv_file.close()


def raw_command(args: argparse.Namespace) -> int:
    if not args.send and args.cmd != "T":
        print("dry run only. Add --send to write this command.")
        print(f"command: {args.cmd!r}")
        return 0

    with T95Serial(args.port, baudrate=args.baud, timeout=args.timeout) as controller:
        response = controller.transact(args.cmd, read_response=True)
    print_status(parse_status_packet(response))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Experimental Linkam T95/FTIR600 RS232 helper")
    sub = parser.add_subparsers(dest="command_name", required=True)

    sub.add_parser("ports", help="list serial ports").set_defaults(func=lambda args: print_ports())

    find = sub.add_parser("find", help="find the first port that looks like a T95")
    find.add_argument("--timeout", type=float, default=0.8)
    find.add_argument("--all-bauds", action="store_true", help="also try common non-default baudrates")
    find.set_defaults(func=run_find)

    scan = sub.add_parser("scan", help="read-only scan using the T status command")
    scan.add_argument("--port", action="append", help="COM port to scan; repeatable")
    scan.add_argument("--baud", action="append", type=int, help="baudrate to scan; repeatable")
    scan.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    scan.set_defaults(func=lambda args: scan_ports(args.port, args.baud or DEFAULT_SCAN_BAUDS, args.timeout))

    probe_parser = sub.add_parser("probe", help="read one status packet")
    add_connection_args(probe_parser)
    probe_parser.set_defaults(func=lambda args: (print_status(probe(args.port, args.baud, args.timeout)) or 0))

    mon = sub.add_parser("monitor", help="read status repeatedly")
    add_connection_args(mon)
    mon.add_argument("--interval", type=float, default=1.0)
    mon.add_argument("--count", type=int, help="number of readings before exiting")
    mon.add_argument("--csv", help="append readings to a CSV file")
    mon.set_defaults(func=monitor)

    raw = sub.add_parser("raw", help="send a raw command; only T is sent without --send")
    add_connection_args(raw)
    raw.add_argument("cmd")
    raw.add_argument("--send", action="store_true")
    raw.set_defaults(func=raw_command)

    for name in ["start", "stop", "hold", "heat", "cool", "auto", "manual"]:
        ctl = sub.add_parser(name, help=f"experimental {name} command")
        add_control_args(ctl)
        ctl.set_defaults(func=run_control)

    rate = sub.add_parser("set-rate", help="set ramp rate in C/min; experimental")
    add_control_args(rate)
    rate.add_argument("cmin", type=float)
    rate.add_argument("--allow-out-of-range", action="store_true")
    rate.set_defaults(func=run_control)

    limit = sub.add_parser("set-limit", help="set target/limit temperature in C; experimental")
    add_control_args(limit)
    limit.add_argument("celsius", type=float)
    limit.add_argument("--allow-out-of-range", action="store_true")
    limit.set_defaults(func=run_control)

    speed = sub.add_parser("speed", help="set pump speed 0..30; experimental")
    add_control_args(speed)
    speed.add_argument("value", type=int)
    speed.set_defaults(func=run_control)

    return parser


def run_find(args: argparse.Namespace) -> int:
    baudrates = DEFAULT_SCAN_BAUDS if args.all_bauds else [DEFAULT_BAUD]
    result = find_t95(timeout=args.timeout, baudrates=baudrates)
    if not result:
        print("No T95-like response found.")
        return 2
    print(f"{result.port} @ {result.baudrate}")
    print_status(result.packet)
    return 0


def add_connection_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--port", required=True, help="COM port, for example COM4")
    parser.add_argument("--baud", type=int, default=DEFAULT_BAUD)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)


def add_control_args(parser: argparse.ArgumentParser) -> None:
    add_connection_args(parser)
    parser.add_argument("--send", action="store_true", help="actually send the command")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args) or 0)
    except (ValueError, serial.SerialException, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
