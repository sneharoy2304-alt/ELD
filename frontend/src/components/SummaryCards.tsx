import type { Summary } from "../types/trip";

interface Props {
  summary: Summary;
  estimated?: boolean;
}

function Card({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="rounded-xl bg-white border border-slate-200 px-4 py-3 shadow-sm">
      <div className="text-xs uppercase tracking-wide text-slate-500">{label}</div>
      <div className="mt-1 text-2xl font-semibold text-navy tnum">{value}</div>
      {sub && <div className="text-xs text-slate-400 tnum">{sub}</div>}
    </div>
  );
}

export default function SummaryCards({ summary, estimated }: Props) {
  const cycleRemaining = Math.max(0, 70 - summary.cycle_used_at_end);
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3">
        <Card label="Total miles" value={summary.total_miles.toLocaleString()} />
        <Card label="Driving hours" value={summary.total_driving_hours.toFixed(1)} />
        <Card
          label="Days required"
          value={String(summary.days_required)}
          sub={`${summary.total_duration_hours.toFixed(1)} h door-to-door`}
        />
        <Card
          label="Cycle remaining"
          value={cycleRemaining.toFixed(1)}
          sub={`${summary.cycle_used_at_end.toFixed(1)} / 70 used`}
        />
      </div>
      {summary.restarts > 0 && (
        <p className="text-xs text-violet-700 bg-violet-50 rounded-lg px-3 py-2">
          {summary.restarts} × 34-hour restart inserted — the 70-hour cycle bound
          mid-trip.
        </p>
      )}
      {estimated && (
        <p className="text-xs text-amber-700 bg-amber-50 rounded-lg px-3 py-2">
          Distances are geodesic estimates (routing provider unavailable).
        </p>
      )}
    </div>
  );
}
