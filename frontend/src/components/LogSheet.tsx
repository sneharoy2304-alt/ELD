import type { LogDay, Status, TripPlan } from "../types/trip";

const ROW: Record<Status, number> = {
  OFF_DUTY: 0,
  SLEEPER: 1,
  DRIVING: 2,
  ON_DUTY: 3,
};
const ROW_LABEL = ["Off Duty", "Sleeper Berth", "Driving", "On Duty"];
const TOTAL_KEY = ["off_duty", "sleeper", "driving", "on_duty"] as const;

const GX = 120; // grid origin x
const GW = 800; // grid width (24 h)
const GY = 40; // grid origin y
const BAND = 36;
const GH = BAND * 4;

const x = (min: number) => GX + (min / 1440) * GW;
const yCenter = (s: Status) => GY + ROW[s] * BAND + BAND / 2;

interface Props {
  day: LogDay;
  trip: TripPlan;
}

export default function LogSheet({ day, trip }: Props) {
  // Duty polyline: consecutive segments share an x at the boundary, so the
  // connecting vertical stroke is produced automatically.
  const points = day.segments
    .flatMap((seg) => [
      `${x(seg.start_min)},${yCenter(seg.status)}`,
      `${x(seg.end_min)},${yCenter(seg.status)}`,
    ])
    .join(" ");

  const hourLines = Array.from({ length: 25 }, (_, h) => h);
  const remarks = day.segments.filter(
    (s, i) => i === 0 || s.status !== day.segments[i - 1].status
  );

  return (
    <div className="rounded-xl bg-white border border-slate-200 p-3 shadow-sm overflow-x-auto">
      <Header day={day} trip={trip} />
      <svg
        viewBox="0 0 1000 300"
        preserveAspectRatio="xMidYMid meet"
        className="w-full min-w-[680px]"
      >
        {/* row bands + labels */}
        {ROW_LABEL.map((label, r) => (
          <g key={label}>
            <rect
              x={GX}
              y={GY + r * BAND}
              width={GW}
              height={BAND}
              fill={r % 2 === 0 ? "#f8fafc" : "#ffffff"}
              stroke="#cbd5e1"
            />
            <text
              x={GX - 8}
              y={GY + r * BAND + BAND / 2 + 4}
              textAnchor="end"
              fontSize="11"
              fill="#334155"
            >
              {label}
            </text>
          </g>
        ))}

        {/* hour grid lines + quarter-hour ticks + hour numbers */}
        {hourLines.map((h) => {
          const hx = x(h * 60);
          const numeral = h === 0 || h === 24 ? "M" : h === 12 ? "N" : String(h % 12);
          return (
            <g key={h}>
              <line x1={hx} y1={GY} x2={hx} y2={GY + GH} stroke="#94a3b8" strokeWidth={h % 6 === 0 ? 1.1 : 0.6} />
              <text x={hx} y={GY - 5} textAnchor="middle" fontSize="9" fill="#64748b">
                {numeral}
              </text>
              {h < 24 &&
                [15, 30, 45].map((q) => {
                  const qx = x(h * 60 + q);
                  return ROW_LABEL.map((_, r) => (
                    <line
                      key={`${h}-${q}-${r}`}
                      x1={qx}
                      y1={GY + r * BAND}
                      x2={qx}
                      y2={GY + r * BAND + (q === 30 ? BAND * 0.28 : BAND * 0.16)}
                      stroke="#cbd5e1"
                      strokeWidth={0.5}
                    />
                  ));
                })}
            </g>
          );
        })}

        {/* duty status line */}
        <polyline
          points={points}
          fill="none"
          stroke="#0f2540"
          strokeWidth={2.5}
          strokeLinejoin="round"
          strokeLinecap="round"
        />

        {/* remarks: tick + rotated location at each duty change */}
        {remarks.map((seg, i) =>
          seg.location ? (
            <g key={i}>
              <line
                x1={x(seg.start_min)}
                y1={GY + GH}
                x2={x(seg.start_min)}
                y2={GY + GH + 8}
                stroke="#94a3b8"
                strokeWidth={0.7}
              />
              <text
                x={x(seg.start_min)}
                y={GY + GH + 12}
                fontSize="8"
                fill="#475569"
                transform={`rotate(-60 ${x(seg.start_min)} ${GY + GH + 12})`}
              >
                {seg.location.length > 26 ? seg.location.slice(0, 26) + "…" : seg.location}
              </text>
            </g>
          ) : null
        )}

        {/* totals column */}
        <text x={940} y={GY - 5} textAnchor="middle" fontSize="9" fill="#64748b">
          Total
        </text>
        {ROW_LABEL.map((_, r) => (
          <text
            key={r}
            x={940}
            y={GY + r * BAND + BAND / 2 + 4}
            textAnchor="middle"
            fontSize="12"
            fill="#0f2540"
            style={{ fontVariantNumeric: "tabular-nums" }}
          >
            {day.totals[TOTAL_KEY[r]].toFixed(2)}
          </text>
        ))}
        <line x1={905} y1={GY + GH + 2} x2={975} y2={GY + GH + 2} stroke="#94a3b8" />
        <text
          x={940}
          y={GY + GH + 16}
          textAnchor="middle"
          fontSize="12"
          fontWeight="600"
          fill="#0f2540"
          style={{ fontVariantNumeric: "tabular-nums" }}
        >
          {Object.values(day.totals).reduce((a, b) => a + b, 0).toFixed(2)}
        </text>
      </svg>
    </div>
  );
}

function Header({ day, trip }: { day: LogDay; trip: TripPlan }) {
  const dateStr = new Date(day.date + "T00:00:00").toLocaleDateString(undefined, {
    weekday: "short",
    year: "numeric",
    month: "short",
    day: "numeric",
  });
  return (
    <div className="flex flex-wrap items-end justify-between gap-2 mb-2 px-1">
      <div>
        <div className="text-xs uppercase tracking-wide text-slate-500">
          Driver's Daily Log — Day {day.day_index + 1} of {trip.log_days.length}
        </div>
        <div className="text-sm font-semibold text-navy">{dateStr}</div>
      </div>
      <div className="text-right text-xs text-slate-500">
        <div className="tnum">{day.total_miles.toFixed(0)} miles driving</div>
        <div className="max-w-[240px] truncate">
          {trip.geo.current.label.split(",")[0]} → {trip.geo.dropoff.label.split(",")[0]}
        </div>
      </div>
    </div>
  );
}
