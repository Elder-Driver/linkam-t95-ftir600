import {
  LIMITS,
  SERIAL_SETTINGS,
  buildProgramCommands,
  looksLikeT95,
  parseStatusPacket,
  serializeCsv,
  validateProgram,
} from "./protocol.js";

const POLL_INTERVAL_MS = 1000;
const PLOT_WINDOW_MS = 15 * 60 * 1000;
const MAX_HISTORY_POINTS = 3600;

const elements = {
  browserNotice: document.querySelector("#browserNotice"),
  chart: document.querySelector("#temperatureChart"),
  chartEmpty: document.querySelector("#chartEmpty"),
  clearButton: document.querySelector("#clearButton"),
  connectButton: document.querySelector("#connectButton"),
  connectionStatus: document.querySelector("#connectionStatus"),
  currentTemperature: document.querySelector("#currentTemperature"),
  demoButton: document.querySelector("#demoButton"),
  disconnectButton: document.querySelector("#disconnectButton"),
  dismissMessage: document.querySelector("#dismissMessage"),
  downloadButton: document.querySelector("#downloadButton"),
  holdInput: document.querySelector("#holdInput"),
  holdRemaining: document.querySelector("#holdRemaining"),
  loggingToggle: document.querySelector("#loggingToggle"),
  messageBar: document.querySelector("#messageBar"),
  messageText: document.querySelector("#messageText"),
  noticeDemoButton: document.querySelector("#noticeDemoButton"),
  phaseText: document.querySelector("#phaseText"),
  programForm: document.querySelector("#programForm"),
  rateInput: document.querySelector("#rateInput"),
  readingCount: document.querySelector("#readingCount"),
  startButton: document.querySelector("#startButton"),
  stopButton: document.querySelector("#stopButton"),
  targetInput: document.querySelector("#targetInput"),
  validationMessage: document.querySelector("#validationMessage"),
};

class BrowserSerialController {
  constructor() {
    this.port = null;
    this.reader = null;
    this.writer = null;
    this.connected = false;
    this.receiveBuffer = [];
    this.lastByteAt = 0;
    this.queue = Promise.resolve();
  }

  async connect() {
    this.port = await navigator.serial.requestPort();
    await this.port.open(SERIAL_SETTINGS);
    this.writer = this.port.writable.getWriter();
    this.connected = true;
    this.readLoop().catch((error) => {
      if (this.connected) handleConnectionFailure(error);
    });
  }

  async disconnect() {
    this.connected = false;
    if (this.reader) {
      try {
        await this.reader.cancel();
      } catch {
        // The reader may already be released after a device removal.
      }
    }
    if (this.writer) {
      this.writer.releaseLock();
      this.writer = null;
    }
    if (this.port) {
      try {
        await this.port.close();
      } catch {
        // A physically disconnected port may already be closed.
      }
      this.port = null;
    }
  }

  async readLoop() {
    while (this.connected && this.port?.readable) {
      this.reader = this.port.readable.getReader();
      try {
        while (this.connected) {
          const { value, done } = await this.reader.read();
          if (done) break;
          if (value?.length) {
            this.receiveBuffer.push(...value);
            this.lastByteAt = performance.now();
          }
        }
      } finally {
        this.reader.releaseLock();
        this.reader = null;
      }
    }
  }

  transact(command, options = {}) {
    const task = () => this.performTransaction(command, options);
    const result = this.queue.then(task, task);
    this.queue = result.catch(() => undefined);
    return result;
  }

  async performTransaction(command, { timeoutMs = 1500, idleMs = 140 } = {}) {
    if (!this.connected || !this.writer) throw new Error("Serial device is not connected.");
    this.receiveBuffer = [];
    this.lastByteAt = 0;
    await this.writer.write(new TextEncoder().encode(`${command}\r`));

    const deadline = performance.now() + timeoutMs;
    while (performance.now() < deadline) {
      await delay(25);
      if (this.receiveBuffer.length && performance.now() - this.lastByteAt >= idleMs) {
        return new Uint8Array(this.receiveBuffer);
      }
    }
    return new Uint8Array(this.receiveBuffer);
  }
}

const serialController = new BrowserSerialController();
const state = {
  mode: "disconnected",
  busy: false,
  history: [],
  csvRows: [],
  currentTemperature: null,
  programActive: false,
  programTarget: null,
  programHoldSeconds: 0,
  holdStartedAt: null,
  autoStopSent: false,
  pollTimer: null,
  demoTimer: null,
  demoTemperature: 21.8,
  demoStartedAt: performance.now(),
};

function delay(milliseconds) {
  return new Promise((resolve) => window.setTimeout(resolve, milliseconds));
}

function setMessage(message, kind = "error") {
  elements.messageText.textContent = message;
  elements.messageBar.classList.toggle("notice-error", kind === "error");
  elements.messageBar.hidden = false;
}

function clearMessage() {
  elements.messageBar.hidden = true;
  elements.messageText.textContent = "";
}

const pumpChoice = document.querySelector("#pumpChoice");
const pumpButton = document.querySelector("#applyPump");
const pumpNote = document.querySelector("#pumpNote");
const pumpReading = document.querySelector("#pumpReading");
for (let i = 0; i <= 30; i++) pumpChoice.add(new Option(`Manual · ${i}`, String(i)));
let pumpPending = false;
function updatePumpControls() {
  pumpChoice.disabled = state.mode === "disconnected" || state.busy || pumpPending;
  pumpButton.disabled = pumpChoice.disabled || !pumpChoice.value;
}
function showPump(raw) {
  pumpReading.textContent = raw >= 128 && raw <= 158 ? `${raw - 128} / 30` : "—";
}
pumpChoice.addEventListener("change", updatePumpControls);
pumpButton.addEventListener("click", async () => {
  if (pumpButton.disabled) return;
  const value = pumpChoice.value;
  const auto = value === "auto";
  const speed = Number(value);
  if (!auto && (!value || !Number.isInteger(speed) || speed < 0 || speed > 30)) return;
  if (state.mode === "demo") {
    showPump(auto ? null : speed + 128);
    pumpNote.textContent = "Simulated · " + pumpChoice.selectedOptions[0].text;
    return;
  }
  if (state.mode !== "hardware") return;
  const port = serialController.port;
  pumpPending = true;
  updatePumpControls();
  elements.disconnectButton.disabled = elements.startButton.disabled = true;
  pumpNote.textContent = "Sending…";
  try {
    for (const command of auto ? ["Pa"] : ["Pm", "P" + String.fromCharCode(speed + 48)]) {
      if (state.mode !== "hardware" || serialController.port !== port || state.busy) throw new Error();
      const reply = await serialController.transact(command);
      if (!reply.length) throw new Error();
    }
    pumpNote.textContent = "Sent · " + pumpChoice.selectedOptions[0].text + " — verify on controller.";
  } catch {
    pumpNote.textContent = "Pump state unknown. Check mode and speed on controller.";
  } finally {
    pumpPending = false;
    setBusy(state.busy);
  }
});

function setConnectionState(mode, detail = "") {
  state.mode = mode;
  if (mode === "disconnected") state.busy = false;
  document.querySelector("#pumpPanel").open = false;
  pumpChoice.value = "";
  pumpNote.textContent = "";
  showPump(null);
  updatePumpControls();
  const connected = mode === "hardware" || mode === "demo";
  elements.connectionStatus.className = "status-badge";

  if (mode === "hardware") {
    elements.connectionStatus.classList.add("status-online");
    elements.connectionStatus.textContent = detail || "Device connected · 19200 baud";
    elements.phaseText.textContent = "Ready";
  } else if (mode === "demo") {
    elements.connectionStatus.classList.add("status-demo");
    elements.connectionStatus.textContent = "Demo mode · no commands sent";
    elements.phaseText.textContent = "Simulated controller ready";
  } else {
    elements.connectionStatus.classList.add("status-offline");
    elements.connectionStatus.textContent = "Disconnected";
    elements.phaseText.textContent = "Connect a controller to begin";
    elements.currentTemperature.innerHTML = "--.-<span>°C</span>";
    state.currentTemperature = null;
  }

  elements.connectButton.disabled = connected;
  elements.disconnectButton.disabled = !connected;
  elements.startButton.disabled = !connected || state.busy;
  elements.stopButton.disabled = !connected || state.busy;
  elements.demoButton.textContent = mode === "demo" ? "Demo mode active" : "Preview with demo data";
  elements.demoButton.disabled = mode === "demo";
}

async function connectDevice() {
  if (!("serial" in navigator)) {
    elements.browserNotice.hidden = false;
    return;
  }
  clearMessage();
  elements.connectButton.disabled = true;
  elements.connectButton.textContent = "Connecting…";
  try {
    await serialController.connect();
    const raw = await serialController.transact("T");
    const packet = parseStatusPacket(raw);
    if (!looksLikeT95(packet)) {
      await serialController.disconnect();
      throw new Error("The selected port did not return a valid Linkam temperature packet.");
    }
    state.history = [];
    state.programActive = false;
    state.programTarget = null;
    state.programHoldSeconds = 0;
    state.holdStartedAt = null;
    state.autoStopSent = false;
    setConnectionState("hardware", "Device connected · 19200 baud");
    showPump(packet.pumpStatus);
    handleTemperature(packet.temperatureC);
    startPolling();
  } catch (error) {
    if (serialController.connected) await serialController.disconnect();
    setConnectionState("disconnected");
    if (error?.name !== "NotFoundError") setMessage(error?.message || "Could not connect to the serial device.");
  } finally {
    elements.connectButton.textContent = "Connect device";
    if (state.mode === "disconnected") elements.connectButton.disabled = false;
  }
}

async function disconnectDevice() {
  stopTimers();
  if (state.mode === "hardware" && state.programActive) {
    setBusy(true);
    elements.phaseText.textContent = "Stopping before disconnect…";
    try {
      await serialController.transact("E");
    } catch (error) {
      setBusy(false);
      startPolling();
      elements.phaseText.textContent = "Stop failed · controller remains connected";
      setMessage(`${error?.message || "The stop command failed."} The controller is still connected; retry Stop.`);
      return;
    }
  }
  state.programActive = false;
  state.programTarget = null;
  state.programHoldSeconds = 0;
  state.holdStartedAt = null;
  state.autoStopSent = false;
  elements.holdRemaining.textContent = "";
  if (state.mode === "hardware") await serialController.disconnect();
  setConnectionState("disconnected");
  drawChart();
}

function startPolling() {
  window.clearInterval(state.pollTimer);
  state.pollTimer = window.setInterval(async () => {
    if (state.mode !== "hardware" || state.busy || pumpPending) return;
    try {
      const packet = parseStatusPacket(await serialController.transact("T"));
      if (state.mode !== "hardware") return;
      showPump(looksLikeT95(packet) ? packet.pumpStatus : null);
      if (looksLikeT95(packet)) handleTemperature(packet.temperatureC);
    } catch (error) {
      handleConnectionFailure(error);
    }
  }, POLL_INTERVAL_MS);
}

async function handleConnectionFailure(error) {
  const programMayBeRunning = state.programActive;
  stopTimers();
  await serialController.disconnect();
  state.programActive = false;
  state.programTarget = null;
  state.programHoldSeconds = 0;
  state.holdStartedAt = null;
  state.autoStopSent = false;
  elements.holdRemaining.textContent = "";
  setConnectionState("disconnected");
  const detail = error?.message || "The serial device was disconnected.";
  setMessage(
    programMayBeRunning
      ? `${detail} The controller may still be running; verify it directly before reconnecting.`
      : detail,
  );
  drawChart();
}

function startDemo() {
  if (state.mode === "hardware") return;
  clearMessage();
  stopTimers();
  state.history = [];
  state.programActive = false;
  state.programTarget = null;
  state.programHoldSeconds = 0;
  state.holdStartedAt = null;
  state.autoStopSent = false;
  elements.holdRemaining.textContent = "";
  state.demoTemperature = 21.8;
  state.demoStartedAt = performance.now();
  setConnectionState("demo");
  handleTemperature(state.demoTemperature);
  state.demoTimer = window.setInterval(() => {
    const target = state.programActive && Number.isFinite(state.programTarget) ? state.programTarget : 22.4;
    const rate = Number(elements.rateInput.value) || 1;
    const maximumStep = Math.max(0.025, rate / 60);
    const delta = target - state.demoTemperature;
    state.demoTemperature += Math.sign(delta) * Math.min(Math.abs(delta), maximumStep);
    state.demoTemperature += Math.sin((performance.now() - state.demoStartedAt) / 8000) * 0.008;
    handleTemperature(state.demoTemperature);
  }, POLL_INTERVAL_MS);
}

function stopTimers() {
  window.clearInterval(state.pollTimer);
  window.clearInterval(state.demoTimer);
  state.pollTimer = null;
  state.demoTimer = null;
}

async function startProgram(event) {
  if (pumpPending) return event.preventDefault();
  event.preventDefault();
  clearMessage();
  elements.validationMessage.textContent = "";

  const program = {
    target: elements.targetInput.valueAsNumber,
    rate: elements.rateInput.valueAsNumber,
    holdMinutes: elements.holdInput.valueAsNumber,
    currentTemperature: state.currentTemperature,
  };
  const validation = validateProgram(program);
  if (!validation.valid) {
    elements.validationMessage.textContent = validation.message;
    return;
  }
  if (state.mode === "disconnected") {
    setMessage("Connect a Linkam controller before starting a program.");
    return;
  }

  setBusy(true);
  elements.phaseText.textContent = "Sending program…";
  try {
    if (state.mode === "hardware") {
      for (const command of buildProgramCommands(program.target, program.rate)) {
        await serialController.transact(command);
        await delay(180);
      }
    }
    state.programTarget = program.target;
    state.programHoldSeconds = Math.round(program.holdMinutes * 60);
    state.holdStartedAt = null;
    state.autoStopSent = false;
    state.programActive = true;
    elements.phaseText.textContent = "Moving toward target temperature";
    drawChart();
  } catch (error) {
    elements.phaseText.textContent = "Program command failed · controller state unknown";
    setMessage(error?.message || "The program could not be started.");
  } finally {
    setBusy(false);
  }
}

async function stopProgram({ automatic = false } = {}) {
  if (state.mode === "disconnected") return;
  const wasActive = state.programActive;
  setBusy(true);
  elements.phaseText.textContent = automatic ? "Hold complete, stopping…" : "Stopping…";
  try {
    if (state.mode === "hardware") await serialController.transact("E");
    state.programActive = false;
    state.holdStartedAt = null;
    elements.holdRemaining.textContent = "";
    elements.phaseText.textContent = "Stopped";
  } catch (error) {
    state.programActive = wasActive;
    elements.phaseText.textContent = "Stop failed · program state unknown";
    setMessage(error?.message || "The stop command could not be sent.");
  } finally {
    state.autoStopSent = false;
    setBusy(false);
  }
}

function setBusy(busy) {
  state.busy = busy;
  const connected = state.mode !== "disconnected";
  updatePumpControls();
  elements.startButton.disabled = !connected || busy || pumpPending;
  elements.stopButton.disabled = !connected || busy;
  elements.connectButton.disabled = connected || busy;
  elements.disconnectButton.disabled = !connected || busy || pumpPending;
}

function handleTemperature(temperature) {
  const now = new Date();
  state.currentTemperature = temperature;
  elements.currentTemperature.innerHTML = `${temperature.toFixed(1)}<span>°C</span>`;
  state.history.push({ timestamp: now, temperature });
  if (state.history.length > MAX_HISTORY_POINTS) {
    state.history.splice(0, state.history.length - MAX_HISTORY_POINTS);
  }
  updateProgramState(now, temperature);
  appendLog(now, temperature);
  drawChart();
}

function updateProgramState(now, temperature) {
  if (!state.programActive || !Number.isFinite(state.programTarget)) return;
  const delta = state.programTarget - temperature;

  if (!state.holdStartedAt) {
    if (Math.abs(delta) <= LIMITS.targetTolerance) {
      state.holdStartedAt = now;
      elements.phaseText.textContent = "Holding at target";
    } else {
      elements.phaseText.textContent = `${delta > 0 ? "Heating" : "Cooling"} to ${state.programTarget.toFixed(1)} °C`;
    }
    return;
  }

  const elapsedSeconds = Math.floor((now - state.holdStartedAt) / 1000);
  const remaining = Math.max(0, state.programHoldSeconds - elapsedSeconds);
  const minutes = Math.floor(remaining / 60);
  const seconds = remaining % 60;
  elements.holdRemaining.textContent = `Remaining ${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;

  if (remaining <= 0 && !state.autoStopSent) {
    state.autoStopSent = true;
    stopProgram({ automatic: true });
  }
}

function appendLog(timestamp, temperature) {
  if (!elements.loggingToggle.checked) return;
  state.csvRows.push([
    timestamp.toISOString(),
    temperature.toFixed(3),
    Number.isFinite(state.programTarget) ? state.programTarget.toFixed(3) : "",
    elements.phaseText.textContent,
  ]);
  updateLoggingControls();
}

function updateLoggingControls() {
  const count = state.csvRows.length;
  elements.readingCount.textContent = `${count} ${count === 1 ? "reading" : "readings"}`;
  elements.downloadButton.disabled = count === 0;
  elements.clearButton.disabled = count === 0;
}

function downloadCsv() {
  const csv = serializeCsv(state.csvRows);
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  const date = new Date().toISOString().replaceAll(":", "-").slice(0, 19);
  link.href = url;
  link.download = `linkam_readings_${date}.csv`;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function clearReadings() {
  state.csvRows = [];
  updateLoggingControls();
}

function drawChart() {
  const canvas = elements.chart;
  const bounds = canvas.getBoundingClientRect();
  if (!bounds.width || !bounds.height) return;

  const scale = window.devicePixelRatio || 1;
  const targetWidth = Math.round(bounds.width * scale);
  const targetHeight = Math.round(bounds.height * scale);
  if (canvas.width !== targetWidth || canvas.height !== targetHeight) {
    canvas.width = targetWidth;
    canvas.height = targetHeight;
  }

  const context = canvas.getContext("2d");
  context.setTransform(scale, 0, 0, scale, 0, 0);
  context.clearRect(0, 0, bounds.width, bounds.height);

  const margin = { left: 54, right: 18, top: 14, bottom: 30 };
  const x0 = margin.left;
  const y0 = margin.top;
  const x1 = bounds.width - margin.right;
  const y1 = bounds.height - margin.bottom;

  context.fillStyle = "#fbfdfd";
  context.strokeStyle = "#d8e3e4";
  context.lineWidth = 1;
  context.fillRect(x0, y0, x1 - x0, y1 - y0);
  context.strokeRect(x0, y0, x1 - x0, y1 - y0);

  if (!state.history.length) {
    elements.chartEmpty.hidden = false;
    return;
  }
  elements.chartEmpty.hidden = true;

  const latestTime = state.history.at(-1).timestamp;
  let recent = state.history.filter(({ timestamp }) => latestTime - timestamp <= PLOT_WINDOW_MS);
  if (recent.length < 2) recent = state.history.slice(-2);

  const temperatures = recent.map(({ temperature }) => temperature);
  if (Number.isFinite(state.programTarget)) temperatures.push(state.programTarget);
  let minimum = Math.min(...temperatures);
  let maximum = Math.max(...temperatures);
  if (maximum - minimum < 2) {
    const midpoint = (maximum + minimum) / 2;
    minimum = midpoint - 1;
    maximum = midpoint + 1;
  }
  const padding = (maximum - minimum) * 0.15;
  minimum -= padding;
  maximum += padding;

  const firstTime = recent[0].timestamp;
  const span = Math.max(latestTime - firstTime, 60_000);
  const xAt = (timestamp) => x0 + ((timestamp - firstTime) / span) * (x1 - x0);
  const yAt = (temperature) => y1 - ((temperature - minimum) / (maximum - minimum)) * (y1 - y0);

  context.font = "11px ui-sans-serif, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif";
  context.textBaseline = "middle";
  for (let index = 0; index < 5; index += 1) {
    const fraction = index / 4;
    const y = y1 - fraction * (y1 - y0);
    context.strokeStyle = "#e8eeee";
    context.beginPath();
    context.moveTo(x0, y);
    context.lineTo(x1, y);
    context.stroke();
    context.fillStyle = "#587078";
    context.textAlign = "right";
    context.fillText((minimum + fraction * (maximum - minimum)).toFixed(1), x0 - 8, y);
  }

  if (Number.isFinite(state.programTarget)) {
    const targetY = yAt(state.programTarget);
    context.save();
    context.setLineDash([7, 5]);
    context.strokeStyle = "#b83d4b";
    context.beginPath();
    context.moveTo(x0, targetY);
    context.lineTo(x1, targetY);
    context.stroke();
    context.restore();
    context.fillStyle = "#962f3b";
    context.textAlign = "right";
    context.fillText(`Target ${state.programTarget.toFixed(1)} °C`, x1 - 7, targetY - 11);
  }

  if (recent.length >= 2) {
    context.strokeStyle = "#1677a8";
    context.lineWidth = 2.4;
    context.lineJoin = "round";
    context.beginPath();
    recent.forEach(({ timestamp, temperature }, index) => {
      const x = xAt(timestamp);
      const y = yAt(temperature);
      if (index === 0) context.moveTo(x, y);
      else context.lineTo(x, y);
    });
    context.stroke();
  }

  const latest = recent.at(-1);
  context.fillStyle = "#1677a8";
  context.beginPath();
  context.arc(xAt(latest.timestamp), yAt(latest.temperature), 4, 0, Math.PI * 2);
  context.fill();

  context.fillStyle = "#587078";
  context.textBaseline = "alphabetic";
  context.textAlign = "left";
  context.fillText(formatTime(firstTime), x0, bounds.height - 8);
  context.textAlign = "right";
  context.fillText(formatTime(latestTime), x1, bounds.height - 8);
}

function formatTime(date) {
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

elements.connectButton.addEventListener("click", connectDevice);
elements.disconnectButton.addEventListener("click", disconnectDevice);
elements.demoButton.addEventListener("click", startDemo);
elements.noticeDemoButton.addEventListener("click", startDemo);
elements.programForm.addEventListener("submit", startProgram);
elements.stopButton.addEventListener("click", () => stopProgram());
elements.downloadButton.addEventListener("click", downloadCsv);
elements.clearButton.addEventListener("click", clearReadings);
elements.dismissMessage.addEventListener("click", clearMessage);
window.addEventListener("resize", drawChart);
window.addEventListener("beforeunload", (event) => {
  if (state.mode === "hardware" && state.programActive) {
    event.preventDefault();
    event.returnValue = "";
    return;
  }
  stopTimers();
});
window.addEventListener("pagehide", () => {
  stopTimers();
  if (state.mode === "hardware") serialController.disconnect();
});

if ("serial" in navigator) {
  navigator.serial.addEventListener("disconnect", (event) => {
    if (event.port === serialController.port) handleConnectionFailure(new Error("The USB‑RS232 adapter was disconnected."));
  });
} else {
  elements.browserNotice.hidden = false;
}

setConnectionState("disconnected");
updateLoggingControls();
drawChart();

if (new URLSearchParams(window.location.search).get("demo") === "1") startDemo();
