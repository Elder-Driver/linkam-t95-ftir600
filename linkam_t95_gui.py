from __future__ import annotations

import csv
import queue
import sys
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import serial
from linkam_t95_rs232 import pump_speed_command

from linkam_t95_rs232 import DEFAULT_BAUD, T95Serial, StatusPacket, auto_candidate_ports, find_t95, parse_status_packet


APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent


def _resource_candidates() -> list[Path]:
    candidates = [Path(getattr(sys, "_MEIPASS", APP_DIR))]
    if sys.platform == "darwin" and getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent.parent / "Resources")
    candidates.append(APP_DIR)

    unique: list[Path] = []
    for candidate in candidates:
        if candidate not in unique:
            unique.append(candidate)
    return unique


def resource_path(name: str) -> Path:
    for base in _resource_candidates():
        path = base / name
        if path.exists():
            return path
    return _resource_candidates()[0] / name


def default_log_dir() -> Path:
    if sys.platform == "darwin":
        documents = Path.home() / "Documents"
        return documents if documents.exists() else Path.home()
    return APP_DIR


LOGO_PATH = resource_path("Flush-ETC-Lab-Logo-Transparent-Background-1024x242.png")
DISPLAY_LOGO_PATH = resource_path("etc_lab_logo_display.png")
ICON_PATH = resource_path("etc_lab_icon.ico")

SAFE_TEMP_MIN = -195.0
SAFE_TEMP_MAX = 600.0
SAFE_RATE_MIN = 0.1
SAFE_HEATING_RATE_MAX = 150.0
SAFE_COOLING_RATE_MAX = 100.0
TARGET_TOLERANCE_C = 0.5
PLOT_WINDOW_SECONDS = 15 * 60
MAX_HISTORY_POINTS = 3600


class LinkamApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("ETC Lab Linkam T95 / FTIR600")
        self.root.minsize(960, 680)
        self.window_icon_image: tk.PhotoImage | None = None
        self._set_window_icon()

        self.controller: T95Serial | None = None
        self.serial_lock = threading.Lock()
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()

        self.connected = False
        self.connecting = False
        self.poll_busy = False
        self.command_busy = False

        self.program_active = False
        self.program_target: float | None = None
        self.program_hold_seconds = 0
        self.hold_started_at: datetime | None = None
        self.auto_stop_sent = False

        self.history: list[tuple[datetime, float]] = []
        self.logo_image: tk.PhotoImage | None = None

        self.target_var = tk.StringVar(value="25.0")
        self.rate_var = tk.StringVar(value="1.0")
        self.hold_minutes_var = tk.StringVar(value="1.0")
        self.log_enabled_var = tk.BooleanVar(value=False)
        self.log_path_var = tk.StringVar(
            value=str(default_log_dir() / f"linkam_readings_{datetime.now():%Y%m%d_%H%M%S}.csv")
        )

        self.temp_var = tk.StringVar(value="--.- C")
        self.connection_var = tk.StringVar(value="Searching for Linkam T95 / FTIR600...")
        self.phase_var = tk.StringVar(value="Waiting for connection")
        self.hold_var = tk.StringVar(value="")

        self._build_ui()
        self.root.after(100, self._drain_events)
        self.root.after(250, self.auto_connect)

    def _set_window_icon(self) -> None:
        try:
            if sys.platform.startswith("win") and ICON_PATH.exists():
                self.root.iconbitmap(str(ICON_PATH))
                return
            icon_image_path = DISPLAY_LOGO_PATH if DISPLAY_LOGO_PATH.exists() else LOGO_PATH
            if icon_image_path.exists():
                self.window_icon_image = tk.PhotoImage(file=str(icon_image_path))
                self.root.iconphoto(True, self.window_icon_image)
        except tk.TclError:
            pass

    def _build_ui(self) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        header = ttk.Frame(self.root)
        header.grid(row=0, column=0, padx=16, pady=(14, 8), sticky="ew")
        header.columnconfigure(1, weight=1)

        logo_widget = self._make_logo_widget(header)
        logo_widget.grid(row=0, column=0, rowspan=2, padx=(0, 22), pady=(0, 4), sticky="w")

        ttk.Label(header, textvariable=self.temp_var, font=("Segoe UI", 34, "bold")).grid(
            row=0, column=1, padx=(0, 20), sticky="w"
        )
        ttk.Label(header, textvariable=self.connection_var, font=("Segoe UI", 12)).grid(
            row=0, column=2, sticky="w"
        )
        ttk.Label(header, textvariable=self.phase_var, font=("Segoe UI", 11)).grid(row=1, column=2, sticky="w")
        ttk.Label(header, textvariable=self.hold_var, font=("Segoe UI", 11)).grid(row=1, column=3, padx=12, sticky="e")

        self.scan_button = ttk.Button(header, text="Rescan", command=self.auto_connect)
        self.scan_button.grid(row=0, column=3, padx=6, sticky="e")
        self.disconnect_button = ttk.Button(header, text="Disconnect", command=self.disconnect, state="disabled")
        self.disconnect_button.grid(row=0, column=4, padx=(6, 0), sticky="e")

        plot_frame = ttk.LabelFrame(self.root, text="Live Temperature")
        plot_frame.grid(row=1, column=0, padx=16, pady=8, sticky="nsew")
        plot_frame.columnconfigure(0, weight=1)
        plot_frame.rowconfigure(0, weight=1)

        self.plot = tk.Canvas(plot_frame, background="white", highlightthickness=0, height=300)
        self.plot.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")
        self.plot.bind("<Configure>", lambda _event: self.draw_plot())

        bottom = ttk.Frame(self.root)
        bottom.grid(row=2, column=0, padx=16, pady=(8, 16), sticky="ew")
        bottom.columnconfigure(0, weight=1)
        bottom.columnconfigure(1, weight=1)

        controls = ttk.LabelFrame(bottom, text="Temperature Program")
        controls.grid(row=0, column=0, padx=(0, 8), sticky="nsew")
        controls.columnconfigure(1, weight=1)

        ttk.Label(controls, text="Target temperature (C)").grid(row=0, column=0, padx=12, pady=(14, 8), sticky="w")
        ttk.Entry(controls, textvariable=self.target_var, width=12).grid(row=0, column=1, padx=8, pady=(14, 8), sticky="ew")

        ttk.Label(controls, text="Rate (C/min)").grid(row=1, column=0, padx=12, pady=8, sticky="w")
        ttk.Entry(controls, textvariable=self.rate_var, width=12).grid(row=1, column=1, padx=8, pady=8, sticky="ew")

        ttk.Label(controls, text="Hold time (min)").grid(row=2, column=0, padx=12, pady=8, sticky="w")
        ttk.Entry(controls, textvariable=self.hold_minutes_var, width=12).grid(
            row=2, column=1, padx=8, pady=8, sticky="ew"
        )

        buttons = ttk.Frame(controls)
        buttons.grid(row=3, column=0, columnspan=2, padx=12, pady=(12, 14), sticky="ew")
        buttons.columnconfigure(0, weight=1)
        buttons.columnconfigure(1, weight=1)

        self.start_button = ttk.Button(buttons, text="Start", command=self.start_program, state="disabled")
        self.start_button.grid(row=0, column=0, padx=(0, 6), sticky="ew")
        self.stop_button = ttk.Button(buttons, text="Stop", command=self.stop_program, state="disabled")
        self.stop_button.grid(row=0, column=1, padx=(6, 0), sticky="ew")

        self.pump_busy = False
        self.pump_open = tk.BooleanVar()
        self.pump_reading = tk.StringVar(value="Advanced · LN₂ pump  —")
        self.pump_panel = ttk.Frame(controls)
        self.pump_panel.grid(row=5, column=0, columnspan=2, padx=12, sticky="ew")
        self.pump_panel.grid_remove()
        ttk.Checkbutton(controls, textvariable=self.pump_reading, variable=self.pump_open,
                        command=self._toggle_pump).grid(row=4, column=0, columnspan=2, padx=12, sticky="w")
        self.pump_choice = ttk.Combobox(self.pump_panel, state="readonly", width=15,
                                        values=["Auto"] + [f"Manual · {i}" for i in range(31)])
        self.pump_choice.grid(row=0, column=0)
        self.pump_apply = ttk.Button(self.pump_panel, text="Apply", command=self._apply_pump, state="disabled")
        self.pump_apply.grid(row=0, column=1)
        self.pump_note = tk.StringVar(value="Experimental · Stop does not reset pump mode.")
        ttk.Label(self.pump_panel, textvariable=self.pump_note, wraplength=300).grid(row=1, columnspan=2)

        logging = ttk.LabelFrame(bottom, text="Logging")
        logging.grid(row=0, column=1, padx=(8, 0), sticky="nsew")
        logging.columnconfigure(0, weight=1)

        ttk.Checkbutton(logging, text="Log temperature to CSV", variable=self.log_enabled_var).grid(
            row=0, column=0, columnspan=2, padx=12, pady=(14, 8), sticky="w"
        )
        ttk.Entry(logging, textvariable=self.log_path_var).grid(row=1, column=0, padx=(12, 6), pady=8, sticky="ew")
        ttk.Button(logging, text="Choose...", command=self.choose_log_path).grid(
            row=1, column=1, padx=(6, 12), pady=8, sticky="e"
        )
        ttk.Label(
            logging,
            text="Logging is off by default. Choose a CSV path and enable logging when you want to save data.",
            foreground="#555",
            wraplength=390,
        ).grid(row=2, column=0, columnspan=2, padx=12, pady=(8, 14), sticky="w")

    def _make_logo_widget(self, parent: ttk.Frame) -> tk.Widget:
        if DISPLAY_LOGO_PATH.exists():
            self.logo_image = tk.PhotoImage(file=str(DISPLAY_LOGO_PATH))
            return ttk.Label(parent, image=self.logo_image)
        if LOGO_PATH.exists():
            self.logo_image = tk.PhotoImage(file=str(LOGO_PATH)).subsample(6, 6)
            return ttk.Label(parent, image=self.logo_image)
        return ttk.Label(parent, text="ETC Lab", font=("Segoe UI", 22, "bold"))

    def choose_log_path(self) -> None:
        current_path = Path(self.log_path_var.get())
        initialdir = str(current_path.parent if str(current_path.parent) != "." else APP_DIR)
        filename = filedialog.asksaveasfilename(
            title="Choose CSV log file",
            initialdir=initialdir,
            initialfile=current_path.name,
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if filename:
            self.log_path_var.set(filename)
            self.log_enabled_var.set(True)

    def auto_connect(self) -> None:
        if self.connecting:
            return
        if self.connected:
            self.disconnect()
        self.connecting = True
        self._set_controls_enabled(False)
        self.scan_button.configure(state="disabled")
        self.connection_var.set("Scanning serial ports...")
        self.phase_var.set("Sending read-only status queries")
        threading.Thread(target=self._auto_connect_worker, daemon=True).start()

    def _auto_connect_worker(self) -> None:
        ports = auto_candidate_ports()
        result = find_t95(ports=ports, baudrates=[DEFAULT_BAUD], timeout=1.5)
        if result is None:
            time.sleep(0.25)
            result = find_t95(ports=ports, baudrates=[DEFAULT_BAUD], timeout=1.5)
        if result is None:
            result = find_t95(ports=ports, baudrates=[9600, 38400, 57600, 115200], timeout=1.0)
        if result is None:
            self.events.put(("connect_failed", "No Linkam controller found. Check power, RS232 cabling, and the adapter."))
            return

        try:
            controller = T95Serial(result.port, baudrate=result.baudrate)
            controller.open()
        except serial.SerialException as exc:
            self.events.put(("connect_failed", f"Found {result.port}, but connection failed: {exc}"))
            return

        self.events.put(("connected", (controller, result.port, result.baudrate, result.packet)))

    def _finish_connect(self, payload: tuple[T95Serial, str, int, StatusPacket]) -> None:
        controller, port, baudrate, packet = payload
        self.controller = controller
        self.connected = True
        self.connecting = False
        self.connection_var.set(f"Connected to {port} / {baudrate}")
        self.phase_var.set("Ready")
        self.scan_button.configure(state="normal")
        self.disconnect_button.configure(state="normal")
        self._set_controls_enabled(True)
        self.update_status(packet)
        self._schedule_poll(soon=True)

    def disconnect(self) -> None:
        self.pump_open.set(False)
        self._toggle_pump()
        self.pump_choice.set("")
        self.pump_reading.set("Advanced · LN₂ pump  —")
        self.pump_note.set("Experimental · Stop does not reset pump mode.")
        self.connected = False
        self.program_active = False
        self.hold_started_at = None
        self.auto_stop_sent = False
        with self.serial_lock:
            if self.controller:
                self.controller.close()
                self.controller = None
        self.connection_var.set("Disconnected")
        self.phase_var.set("Waiting for connection")
        self.hold_var.set("")
        self.disconnect_button.configure(state="disabled")
        self._set_controls_enabled(False)

    def _toggle_pump(self) -> None:
        if self.pump_open.get():
            self.pump_panel.grid()
        else:
            self.pump_panel.grid_remove()

    def _apply_pump(self) -> None:
        index = self.pump_choice.current()
        if index < 0 or not self.connected or self.command_busy or self.pump_busy:
            return
        commands = ["Pa"] if index == 0 else ["Pm", pump_speed_command(index - 1)]
        self.pump_busy = True
        self.pump_note.set("Sending…")
        for widget in (self.start_button, self.scan_button, self.disconnect_button, self.pump_apply, self.pump_choice):
            widget.configure(state="disabled")
        threading.Thread(target=self._pump_worker, args=(self.controller, commands), daemon=True).start()

    def _pump_worker(self, controller: T95Serial, commands: list[str]) -> None:
        try:
            with self.serial_lock:
                for command in commands:
                    if self.command_busy or controller is not self.controller or not controller.send_control(command):
                        raise RuntimeError("Pump command interrupted or unanswered")
                    time.sleep(0.18)
            note = "Sent · Verify on controller. Stop does not reset pump mode."
        except Exception:
            note = "Pump state unknown. Check mode and speed on controller."
        self.events.put(("pump_done", note))

    def _set_controls_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        self.start_button.configure(state="disabled" if self.pump_busy else state)
        self.pump_apply.configure(state="disabled" if self.pump_busy else state)
        self.stop_button.configure(state=state)

    def _schedule_poll(self, soon: bool = False) -> None:
        delay = 80 if soon else 1000
        self.root.after(delay, self._poll_once)

    def _poll_once(self) -> None:
        if not self.connected:
            return
        if not self.poll_busy:
            self.poll_busy = True
            threading.Thread(target=self._read_worker, daemon=True).start()
        self._schedule_poll()

    def _read_worker(self) -> None:
        try:
            with self.serial_lock:
                if not self.controller:
                    return
                packet = self.controller.read_status()
            self.events.put(("status", packet))
        except Exception as exc:  # noqa: BLE001
            self.events.put(("error", exc))
        finally:
            self.poll_busy = False

    def start_program(self) -> None:
        if not self.require_connected():
            return
        try:
            target = float(self.target_var.get())
            rate = float(self.rate_var.get())
            hold_minutes = float(self.hold_minutes_var.get())
        except ValueError:
            messagebox.showerror("Invalid parameters", "Target temperature, rate, and hold time must be numbers.")
            return

        if not SAFE_TEMP_MIN <= target <= SAFE_TEMP_MAX:
            messagebox.showerror("Invalid parameters", f"Target temperature is limited to {SAFE_TEMP_MIN:g} to {SAFE_TEMP_MAX:g} C.")
            return
        current_temp = self.history[-1][1] if self.history else None
        max_rate = SAFE_HEATING_RATE_MAX
        rate_context = "Heating"
        if current_temp is not None and target < current_temp:
            max_rate = SAFE_COOLING_RATE_MAX
            rate_context = "Cooling"

        if not SAFE_RATE_MIN <= rate <= max_rate:
            messagebox.showerror(
                "Invalid parameters",
                f"{rate_context} rate is limited to {SAFE_RATE_MIN:g} to {max_rate:g} C/min for the FTIR600.",
            )
            return
        if not 0 <= hold_minutes <= 9999:
            messagebox.showerror("Invalid parameters", "Hold time must be greater than or equal to 0.")
            return

        commands = [
            f"R1{int(round(rate * 100))}",
            f"L1{int(round(target * 10))}",
            "S",
        ]
        self.command_busy = True
        self._set_controls_enabled(False)
        self.phase_var.set("Sending program...")
        payload = {"target": target, "hold_seconds": int(round(hold_minutes * 60))}
        threading.Thread(target=self._send_sequence_worker, args=(commands, "program_started", payload), daemon=True).start()

    def stop_program(self) -> None:
        if not self.require_connected():
            return
        self.program_active = False
        self.hold_started_at = None
        self.auto_stop_sent = False
        self.hold_var.set("")
        self.phase_var.set("Stopping...")
        self.command_busy = True
        self._set_controls_enabled(False)
        threading.Thread(target=self._send_sequence_worker, args=(["E"], "program_stopped", None), daemon=True).start()

    def _send_sequence_worker(self, commands: list[str], done_kind: str, payload: object) -> None:
        try:
            with self.serial_lock:
                if not self.controller:
                    return
                last_response = b""
                for command in commands:
                    last_response = self.controller.send_control(command)
                    time.sleep(0.18)
            if last_response:
                self.events.put(("status", parse_status_packet(last_response)))
            self.events.put((done_kind, payload))
        except Exception as exc:  # noqa: BLE001
            self.events.put(("error", exc))

    def _program_started(self, payload: dict[str, object]) -> None:
        self.program_target = float(payload["target"])
        self.program_hold_seconds = int(payload["hold_seconds"])
        self.hold_started_at = None
        self.auto_stop_sent = False
        self.program_active = True
        self.command_busy = False
        self._set_controls_enabled(True)
        self.phase_var.set("Moving toward target temperature")
        self.hold_var.set("")
        self.draw_plot()

    def _program_stopped(self) -> None:
        self.program_active = False
        self.hold_started_at = None
        self.auto_stop_sent = False
        self.command_busy = False
        self._set_controls_enabled(True)
        self.phase_var.set("Stopped")
        self.hold_var.set("")

    def require_connected(self) -> bool:
        if self.connected and self.controller:
            return True
        messagebox.showerror("Not connected", "The app is not connected to a Linkam controller.")
        return False

    def update_status(self, packet: StatusPacket) -> None:
        raw = packet.pump_status
        speed = f"{raw - 128} / 30" if raw is not None and 128 <= raw <= 158 and packet.temperature_c is not None else "—"
        if self.connected:
            self.pump_reading.set(f"Advanced · LN₂ pump  {speed}")
        now = datetime.now()
        temp = packet.temperature_c
        if temp is None:
            self.temp_var.set("--.- C")
            return

        self.temp_var.set(f"{temp:.1f} C")
        self.history.append((now, temp))
        if len(self.history) > MAX_HISTORY_POINTS:
            del self.history[: len(self.history) - MAX_HISTORY_POINTS]

        self._update_program_state(now, temp)
        self._append_log(now, temp)
        self.draw_plot()

    def _update_program_state(self, now: datetime, temp: float) -> None:
        if not self.program_active or self.program_target is None:
            return

        delta = self.program_target - temp
        if self.hold_started_at is None:
            if abs(delta) <= TARGET_TOLERANCE_C:
                self.hold_started_at = now
                self.phase_var.set("Holding at target")
            else:
                direction = "Heating" if delta > 0 else "Cooling"
                self.phase_var.set(f"{direction} to {self.program_target:.1f} C")
            return

        elapsed = (now - self.hold_started_at).total_seconds()
        remaining = max(0, self.program_hold_seconds - int(elapsed))
        minutes, seconds = divmod(remaining, 60)
        self.hold_var.set(f"Remaining {minutes:02d}:{seconds:02d}")
        if remaining <= 0 and not self.auto_stop_sent:
            self.auto_stop_sent = True
            self.phase_var.set("Hold complete, stopping")
            threading.Thread(target=self._send_sequence_worker, args=(["E"], "program_stopped", None), daemon=True).start()

    def _append_log(self, timestamp: datetime, temp: float) -> None:
        if not self.log_enabled_var.get():
            return
        path = Path(self.log_path_var.get())
        exists = path.exists()
        with path.open("a", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            if not exists:
                writer.writerow(["timestamp", "temperature_c", "target_c", "phase"])
            writer.writerow(
                [
                    timestamp.isoformat(timespec="seconds"),
                    f"{temp:.3f}",
                    "" if self.program_target is None else f"{self.program_target:.3f}",
                    self.phase_var.get(),
                ]
            )

    def draw_plot(self) -> None:
        canvas = self.plot
        width = max(canvas.winfo_width(), 400)
        height = max(canvas.winfo_height(), 220)
        canvas.delete("all")

        margin_left = 54
        margin_right = 18
        margin_top = 18
        margin_bottom = 34
        x0 = margin_left
        y0 = margin_top
        x1 = width - margin_right
        y1 = height - margin_bottom

        canvas.create_rectangle(x0, y0, x1, y1, outline="#d6d6d6", fill="#fbfbfb")
        if not self.history:
            canvas.create_text(width / 2, height / 2, text="Waiting for temperature data", fill="#777", font=("Segoe UI", 12))
            return

        now = self.history[-1][0]
        recent = [(ts, temp) for ts, temp in self.history if (now - ts).total_seconds() <= PLOT_WINDOW_SECONDS]
        if len(recent) < 2:
            recent = self.history[-2:]

        temps = [temp for _ts, temp in recent]
        if self.program_target is not None:
            temps.append(self.program_target)
        ymin = min(temps)
        ymax = max(temps)
        if ymax - ymin < 2.0:
            mid = (ymax + ymin) / 2
            ymin = mid - 1.0
            ymax = mid + 1.0
        padding = (ymax - ymin) * 0.15
        ymin -= padding
        ymax += padding

        start = recent[0][0]
        span = max((recent[-1][0] - start).total_seconds(), 60.0)

        def x_at(ts: datetime) -> float:
            return x0 + ((ts - start).total_seconds() / span) * (x1 - x0)

        def y_at(temp: float) -> float:
            return y1 - ((temp - ymin) / (ymax - ymin)) * (y1 - y0)

        for idx in range(5):
            frac = idx / 4
            y = y1 - frac * (y1 - y0)
            label = ymin + frac * (ymax - ymin)
            canvas.create_line(x0, y, x1, y, fill="#ececec")
            canvas.create_text(x0 - 8, y, text=f"{label:.1f}", anchor="e", fill="#666", font=("Segoe UI", 9))

        if self.program_target is not None:
            y_target = y_at(self.program_target)
            canvas.create_line(x0, y_target, x1, y_target, fill="#c44949", dash=(6, 4), width=1)
            canvas.create_text(x1 - 8, y_target - 10, text=f"Target {self.program_target:.1f} C", anchor="e", fill="#a33")

        points: list[float] = []
        for ts, temp in recent:
            points.extend([x_at(ts), y_at(temp)])
        if len(points) >= 4:
            canvas.create_line(*points, fill="#1266b3", width=2, smooth=True)
        latest_x = x_at(recent[-1][0])
        latest_y = y_at(recent[-1][1])
        canvas.create_oval(latest_x - 4, latest_y - 4, latest_x + 4, latest_y + 4, fill="#1266b3", outline="")

        canvas.create_text(x0, height - 14, text=start.strftime("%H:%M:%S"), anchor="w", fill="#666", font=("Segoe UI", 9))
        canvas.create_text(x1, height - 14, text=recent[-1][0].strftime("%H:%M:%S"), anchor="e", fill="#666", font=("Segoe UI", 9))

    def _drain_events(self) -> None:
        while True:
            try:
                kind, payload = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "connected":
                self._finish_connect(payload)
            elif kind == "connect_failed":
                self.connecting = False
                self.scan_button.configure(state="normal")
                self.connection_var.set(str(payload))
                self.phase_var.set("Waiting for rescan")
            elif kind == "status":
                self.update_status(payload)
            elif kind == "pump_done":
                self.pump_busy = False
                self.pump_note.set(payload)
                self.pump_choice.configure(state="readonly")
                self.scan_button.configure(state="normal")
                self.disconnect_button.configure(state="normal" if self.connected else "disabled")
                self._set_controls_enabled(self.connected and not self.command_busy)
            elif kind == "program_started":
                self._program_started(payload)
            elif kind == "program_stopped":
                self._program_stopped()
            elif kind == "error":
                self.command_busy = False
                self.connecting = False
                self.scan_button.configure(state="normal")
                self._set_controls_enabled(self.connected)
                self.phase_var.set(f"Error: {payload}")
        self.root.after(100, self._drain_events)

    def close(self) -> None:
        if self.program_active and self.connected:
            if messagebox.askyesno("Exit", "A temperature program is still running. Stop the controller before exiting?"):
                try:
                    with self.serial_lock:
                        if self.controller:
                            self.controller.send_control("E")
                except Exception:
                    pass
        self.disconnect()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    app = LinkamApp(root)
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()


if __name__ == "__main__":
    main()
