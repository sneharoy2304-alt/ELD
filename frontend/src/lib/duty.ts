import type { Status, StopKind } from "../types/trip";

export const STATUS_COLOR: Record<Status, string> = {
  OFF_DUTY: "#94a3b8",
  SLEEPER: "#6366f1",
  DRIVING: "#0ea5e9",
  ON_DUTY: "#e8a33d",
};

export const STATUS_LABEL: Record<Status, string> = {
  OFF_DUTY: "Off Duty",
  SLEEPER: "Sleeper Berth",
  DRIVING: "Driving",
  ON_DUTY: "On Duty (Not Driving)",
};

export const STOP_COLOR: Record<StopKind, string> = {
  PICKUP: "#16a34a",
  DROPOFF: "#dc2626",
  FUEL: "#e8a33d",
  BREAK_30: "#0ea5e9",
  REST_10: "#6366f1",
  RESTART_34: "#7c3aed",
};

export const STOP_LABEL: Record<StopKind, string> = {
  PICKUP: "Pickup",
  DROPOFF: "Dropoff",
  FUEL: "Fuel",
  BREAK_30: "30-min break",
  REST_10: "10-hour rest",
  RESTART_34: "34-hour restart",
};

export function fmtHours(h: number): string {
  return h.toFixed(1);
}

export function fmtClock(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function minToClock(min: number): string {
  const h = Math.floor(min / 60);
  const m = Math.round(min % 60);
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
}
