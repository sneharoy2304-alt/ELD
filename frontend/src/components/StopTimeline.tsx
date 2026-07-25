import type { Stop } from "../types/trip";
import { STOP_COLOR, STOP_LABEL, fmtClock } from "../lib/duty";

interface Props {
  stops: Stop[];
  hovered: number | null;
  onHover: (seq: number | null) => void;
}

function durationLabel(a: string, b: string): string {
  const mins = (new Date(b).getTime() - new Date(a).getTime()) / 60000;
  if (mins <= 0) return "";
  const h = Math.floor(mins / 60);
  const m = Math.round(mins % 60);
  return h ? `${h}h ${m}m` : `${m}m`;
}

export default function StopTimeline({ stops, hovered, onHover }: Props) {
  return (
    <ol className="relative">
      {stops.map((s, i) => {
        const active = hovered === s.sequence;
        return (
          <li
            key={s.sequence}
            onMouseEnter={() => onHover(s.sequence)}
            onMouseLeave={() => onHover(null)}
            className={`relative flex gap-3 pb-4 cursor-default ${
              active ? "bg-slate-50 -mx-2 px-2 rounded-lg" : ""
            }`}
          >
            <div className="flex flex-col items-center">
              <span
                className="mt-1 h-3.5 w-3.5 rounded-full ring-2 ring-white shrink-0"
                style={{ backgroundColor: STOP_COLOR[s.kind] }}
              />
              {i < stops.length - 1 && (
                <span className="w-px flex-1 bg-slate-200" />
              )}
            </div>
            <div className="pb-1">
              <div className="text-sm font-medium text-navy">
                {STOP_LABEL[s.kind]}
                <span className="ml-2 text-xs font-normal text-slate-400 tnum">
                  mi {s.miles_from_start.toFixed(0)}
                </span>
              </div>
              <div className="text-xs text-slate-500">{s.label}</div>
              <div className="text-xs text-slate-400 tnum">
                {fmtClock(s.arrive_at)}
                {durationLabel(s.arrive_at, s.depart_at) &&
                  ` · ${durationLabel(s.arrive_at, s.depart_at)}`}
              </div>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
