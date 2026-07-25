import { useEffect, useState } from "react";
import TripForm from "./components/TripForm";
import SummaryCards from "./components/SummaryCards";
import RouteMap from "./components/RouteMap";
import StopTimeline from "./components/StopTimeline";
import LogSheetPager from "./components/LogSheetPager";
import AssumptionsPanel from "./components/AssumptionsPanel";
import { useTripPlan } from "./hooks/useTripPlan";
import { STATUS_COLOR, STATUS_LABEL } from "./lib/duty";
import type { Status } from "./types/trip";

function Legend() {
  const order: Status[] = ["OFF_DUTY", "SLEEPER", "DRIVING", "ON_DUTY"];
  return (
    <div className="flex flex-wrap gap-3">
      {order.map((s) => (
        <span key={s} className="flex items-center gap-1.5 text-xs text-slate-600">
          <span className="h-3 w-3 rounded-sm" style={{ backgroundColor: STATUS_COLOR[s] }} />
          {STATUS_LABEL[s]}
        </span>
      ))}
    </div>
  );
}

function EmptyState() {
  return (
    <div className="rounded-xl border border-dashed border-slate-300 bg-white/60 p-8 text-center">
      <h2 className="text-lg font-semibold text-navy">Plan a compliant trip</h2>
      <p className="mt-2 text-sm text-slate-500 max-w-md mx-auto">
        Enter a current location, pickup, dropoff, and the hours already used in
        your 70-hour / 8-day cycle. The planner routes the trip and inserts every
        FMCSA-mandated stop — fuel, 30-minute breaks, and 10-hour rests — then
        draws the daily log sheets.
      </p>
    </div>
  );
}

function Skeleton() {
  return (
    <div className="space-y-4 animate-pulse">
      <div className="grid grid-cols-2 gap-3">
        {Array.from({ length: 4 }).map((_, i) => (
          <div key={i} className="h-20 rounded-xl bg-slate-200" />
        ))}
      </div>
      <div className="h-72 rounded-xl bg-slate-200" />
      <div className="h-48 rounded-xl bg-slate-200" />
    </div>
  );
}

export default function App() {
  const { plan, loading, error, submit, load } = useTripPlan();
  const [hovered, setHovered] = useState<number | null>(null);

  useEffect(() => {
    const m = window.location.hash.match(/#\/trips\/([\w-]+)/);
    if (m) load(m[1]);
  }, [load]);

  return (
    <div className="min-h-screen">
      <header className="bg-navy text-white">
        <div className="max-w-6xl mx-auto px-4 py-4 flex items-center justify-between">
          <div>
            <h1 className="text-lg font-semibold">ELD Trip Planner</h1>
            <p className="text-xs text-slate-300">
              Hours-of-Service routing &amp; daily logs · 70 hr / 8 day cycle
            </p>
          </div>
          <a
            href="/"
            onClick={(e) => {
              e.preventDefault();
              window.history.replaceState(null, "", "/");
              window.location.reload();
            }}
            className="text-xs text-slate-300 hover:text-white"
          >
            New trip
          </a>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 py-6 grid gap-6 lg:grid-cols-[360px_1fr]">
        {/* Left column */}
        <div className="space-y-4">
          <section className="rounded-xl bg-white border border-slate-200 p-4 shadow-sm">
            <h2 className="text-sm font-semibold text-navy mb-3">Trip inputs</h2>
            <TripForm onSubmit={submit} loading={loading} error={error} />
          </section>
          {plan && <SummaryCards summary={plan.summary} estimated={plan.route.estimated} />}
          {plan && <AssumptionsPanel assumptions={plan.assumptions} />}
        </div>

        {/* Right column */}
        <div className="space-y-6">
          {!plan && !loading && <EmptyState />}
          {loading && <Skeleton />}
          {plan && !loading && (
            <>
              <section className="rounded-xl bg-white border border-slate-200 p-3 shadow-sm">
                <div className="h-[360px]">
                  <RouteMap plan={plan} hovered={hovered} onHover={setHovered} />
                </div>
                <div className="mt-3 px-1">
                  <Legend />
                </div>
              </section>

              <div className="grid gap-6 md:grid-cols-[1fr_260px] md:grid-flow-col-dense">
                <section>
                  <h2 className="text-sm font-semibold text-navy mb-3">Daily log sheets</h2>
                  <LogSheetPager trip={plan} />
                </section>
                <section className="md:order-last">
                  <h2 className="text-sm font-semibold text-navy mb-3">Stops</h2>
                  <div className="rounded-xl bg-white border border-slate-200 p-4 shadow-sm">
                    <StopTimeline stops={plan.stops} hovered={hovered} onHover={setHovered} />
                  </div>
                </section>
              </div>
            </>
          )}
        </div>
      </main>

      <footer className="max-w-6xl mx-auto px-4 py-6 text-xs text-slate-400">
        Rule citations: FMCSA Interstate Truck Driver's Guide to Hours of Service
        (April 2022), 49 CFR Part 395. This is a planning tool, not legal advice.
      </footer>
    </div>
  );
}
