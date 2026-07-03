export const SERIAL_SETTINGS = Object.freeze({
  baudRate: 19200,
  dataBits: 8,
  stopBits: 1,
  parity: "none",
  flowControl: "none",
  bufferSize: 255,
});

export const LIMITS = Object.freeze({
  temperatureMin: -195,
  temperatureMax: 600,
  rateMin: 0.1,
  heatingRateMax: 150,
  coolingRateMax: 100,
  targetTolerance: 0.5,
  holdMinutesMax: 9999,
});

export function parseStatusPacket(raw) {
  const bytes = raw instanceof Uint8Array ? raw : new Uint8Array(raw ?? []);
  let temperatureC = null;

  if (bytes.length >= 10) {
    const temperatureHex = new TextDecoder("ascii").decode(bytes.slice(6, 10));
    if (/^[0-9a-fA-F]{4}$/.test(temperatureHex)) {
      let value = Number.parseInt(temperatureHex, 16);
      if (value & 0x8000) value -= 0x10000;
      temperatureC = value * 0.1;
    }
  }

  return {
    raw: bytes,
    status: bytes.length >= 1 ? bytes[0] : null,
    error: bytes.length >= 2 ? bytes[1] : null,
    pumpStatus: bytes.length >= 3 ? bytes[2] : null,
    generalStatus: bytes.length >= 4 ? bytes[3] : null,
    temperatureC,
  };
}

export function looksLikeT95(packet) {
  return packet.temperatureC !== null && packet.temperatureC >= -250 && packet.temperatureC <= 1600;
}

export function buildProgramCommands(target, rate) {
  return [`R1${Math.round(rate * 100)}`, `L1${Math.round(target * 10)}`, "S"];
}

export function validateProgram({ target, rate, holdMinutes, currentTemperature }) {
  if (![target, rate, holdMinutes].every(Number.isFinite)) {
    return { valid: false, message: "Target, rate, and hold time must be numbers." };
  }
  if (target < LIMITS.temperatureMin || target > LIMITS.temperatureMax) {
    return {
      valid: false,
      message: `Target temperature must be ${LIMITS.temperatureMin} to ${LIMITS.temperatureMax} °C.`,
    };
  }

  const cooling = Number.isFinite(currentTemperature) && target < currentTemperature;
  const maximumRate = cooling ? LIMITS.coolingRateMax : LIMITS.heatingRateMax;
  if (rate < LIMITS.rateMin || rate > maximumRate) {
    return {
      valid: false,
      message: `${cooling ? "Cooling" : "Heating"} rate must be ${LIMITS.rateMin} to ${maximumRate} °C/min.`,
    };
  }
  if (holdMinutes < 0 || holdMinutes > LIMITS.holdMinutesMax) {
    return { valid: false, message: `Hold time must be 0 to ${LIMITS.holdMinutesMax} minutes.` };
  }
  return { valid: true, cooling };
}

export function serializeCsv(rows) {
  const escape = (value) => `"${String(value).replaceAll('"', '""')}"`;
  const allRows = [["timestamp", "temperature_c", "target_c", "phase"], ...rows];
  return `${allRows.map((row) => row.map(escape).join(",")).join("\r\n")}\r\n`;
}
