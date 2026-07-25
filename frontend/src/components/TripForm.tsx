import { useState } from "react";
import type { TripError } from "../api/client";
import type { TripInput } from "../types/trip";

interface Props {
  onSubmit: (input: TripInput) => void;
  loading: boolean;
  error: TripError | null;
}

const FIELDS: { key: keyof TripInput; label: string; placeholder: string }[] = [
  { key: "current_location", label: "Current location", placeholder: "Chicago, IL" },
  { key: "pickup_location", label: "Pickup location", placeholder: "St. Louis, MO" },
  { key: "dropoff_location", label: "Dropoff location", placeholder: "Dallas, TX" },
];

export default function TripForm({ onSubmit, loading, error }: Props) {
  const [values, setValues] = useState<Record<string, string>>({
    current_location: "Chicago, IL",
    pickup_location: "St. Louis, MO",
    dropoff_location: "Dallas, TX",
  });
  const [cycle, setCycle] = useState("14.5");
  const [start, setStart] = useState("");

  const fieldError = (key: string) =>
    error && error.field === key ? error.message : null;

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const input: TripInput = {
      current_location: values.current_location,
      pickup_location: values.pickup_location,
      dropoff_location: values.dropoff_location,
      current_cycle_used: parseFloat(cycle) || 0,
    };
    if (start) input.start_datetime = new Date(start).toISOString();
    onSubmit(input);
  };

  return (
    <form onSubmit={submit} className="space-y-4">
      {FIELDS.map((f) => (
        <div key={f.key}>
          <label className="block text-sm font-medium text-slate-600 mb-1">
            {f.label}
          </label>
          <input
            type="text"
            value={values[f.key] ?? ""}
            placeholder={f.placeholder}
            onChange={(e) =>
              setValues((v) => ({ ...v, [f.key]: e.target.value }))
            }
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm
              focus:border-navy focus:ring-1 focus:ring-navy outline-none"
          />
          {fieldError(f.key) && (
            <p className="mt-1 text-xs text-red-600">{fieldError(f.key)}</p>
          )}
        </div>
      ))}

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="block text-sm font-medium text-slate-600 mb-1">
            Cycle used (hrs)
          </label>
          <input
            type="number"
            min={0}
            max={70}
            step={0.25}
            value={cycle}
            onChange={(e) => setCycle(e.target.value)}
            className="w-full tnum rounded-lg border border-slate-300 px-3 py-2 text-sm
              focus:border-navy focus:ring-1 focus:ring-navy outline-none"
          />
          {fieldError("current_cycle_used") && (
            <p className="mt-1 text-xs text-red-600">
              {fieldError("current_cycle_used")}
            </p>
          )}
        </div>
        <div>
          <label className="block text-sm font-medium text-slate-600 mb-1">
            Start (optional)
          </label>
          <input
            type="datetime-local"
            value={start}
            onChange={(e) => setStart(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm
              focus:border-navy focus:ring-1 focus:ring-navy outline-none"
          />
        </div>
      </div>

      {error && !error.field && (
        <p className="text-sm text-red-600 bg-red-50 rounded-lg px-3 py-2">
          {error.message}
        </p>
      )}

      <button
        type="submit"
        disabled={loading}
        className="w-full rounded-lg bg-navy px-4 py-2.5 text-sm font-semibold text-white
          hover:bg-navy-light disabled:opacity-60 transition-colors"
      >
        {loading ? "Planning trip…" : "Plan trip"}
      </button>
    </form>
  );
}
