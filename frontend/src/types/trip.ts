export type Status = "OFF_DUTY" | "SLEEPER" | "DRIVING" | "ON_DUTY";

export type StopKind =
  | "PICKUP"
  | "DROPOFF"
  | "FUEL"
  | "BREAK_30"
  | "REST_10"
  | "RESTART_34";

export interface LatLngLabel {
  lat: number;
  lng: number;
  label: string;
}

export interface Summary {
  total_miles: number;
  total_driving_hours: number;
  total_duration_hours: number;
  days_required: number;
  cycle_used_at_start: number;
  cycle_used_at_end: number;
  restarts: number;
  violations: string[];
}

export interface Leg {
  from: string;
  to: string;
  miles: number;
  hours: number;
}

export interface Stop {
  sequence: number;
  kind: StopKind;
  coords: [number, number];
  label: string;
  arrive_at: string;
  depart_at: string;
  miles_from_start: number;
}

export interface Segment {
  start_min: number;
  end_min: number;
  status: Status;
  location: string;
  note: string;
}

export interface LogDay {
  day_index: number;
  date: string;
  segments: Segment[];
  totals: Record<"off_duty" | "sleeper" | "driving" | "on_duty", number>;
  total_miles: number;
}

export interface TripPlan {
  id: string;
  inputs?: Record<string, unknown>;
  geo: { current: LatLngLabel; pickup: LatLngLabel; dropoff: LatLngLabel };
  summary: Summary;
  route: { geometry: [number, number][]; legs: Leg[]; estimated?: boolean };
  stops: Stop[];
  log_days: LogDay[];
  assumptions: string[];
}

export interface TripInput {
  current_location: string;
  pickup_location: string;
  dropoff_location: string;
  current_cycle_used: number;
  start_datetime?: string;
}

export interface ApiError {
  error: { code: string; message: string; field: string | null };
}
