import { useState } from "react";
import type { TripPlan } from "../types/trip";
import LogSheet from "./LogSheet";

export default function LogSheetPager({ trip }: { trip: TripPlan }) {
  const [idx, setIdx] = useState(0);
  const days = trip.log_days;
  const day = days[idx];

  return (
    <div>
      <div className="flex items-center gap-1 mb-3 flex-wrap">
        {days.map((d) => (
          <button
            key={d.day_index}
            onClick={() => setIdx(d.day_index)}
            className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
              d.day_index === idx
                ? "bg-navy text-white"
                : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-50"
            }`}
          >
            Day {d.day_index + 1}
          </button>
        ))}
        <div className="ml-auto flex gap-1">
          <button
            onClick={() => setIdx((i) => Math.max(0, i - 1))}
            disabled={idx === 0}
            className="px-2.5 py-1.5 rounded-lg text-sm bg-white border border-slate-200 disabled:opacity-40"
          >
            ‹
          </button>
          <button
            onClick={() => setIdx((i) => Math.min(days.length - 1, i + 1))}
            disabled={idx === days.length - 1}
            className="px-2.5 py-1.5 rounded-lg text-sm bg-white border border-slate-200 disabled:opacity-40"
          >
            ›
          </button>
        </div>
      </div>
      {day && <LogSheet day={day} trip={trip} />}
    </div>
  );
}
