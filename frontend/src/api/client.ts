import type { ApiError, TripInput, TripPlan } from "../types/trip";

const BASE =
  (import.meta.env.VITE_API_BASE as string | undefined)?.replace(/\/$/, "") ||
  "http://127.0.0.1:8000";

export class TripError extends Error {
  field: string | null;
  code: string;
  constructor(code: string, message: string, field: string | null) {
    super(message);
    this.code = code;
    this.field = field;
  }
}

async function parse<T>(res: Response): Promise<T> {
  const text = await res.text();
  const data = text ? JSON.parse(text) : {};
  if (!res.ok) {
    const err = (data as ApiError).error;
    throw new TripError(
      err?.code ?? "error",
      err?.message ?? `Request failed (${res.status})`,
      err?.field ?? null
    );
  }
  return data as T;
}

export async function createTrip(input: TripInput): Promise<TripPlan> {
  const res = await fetch(`${BASE}/api/trips/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  return parse<TripPlan>(res);
}

export async function getTrip(id: string): Promise<TripPlan> {
  const res = await fetch(`${BASE}/api/trips/${id}/`);
  return parse<TripPlan>(res);
}

export interface GeoResult {
  lat: number;
  lng: number;
  label: string;
  query: string;
}

export async function geocode(q: string): Promise<GeoResult> {
  const res = await fetch(`${BASE}/api/geocode/?q=${encodeURIComponent(q)}`);
  return parse<GeoResult>(res);
}
