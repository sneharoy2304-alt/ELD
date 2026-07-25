import { useState } from "react";

export default function AssumptionsPanel({ assumptions }: { assumptions: string[] }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="rounded-xl bg-white border border-slate-200 shadow-sm">
      <button
        onClick={() => setOpen((o) => !o)}
        className="w-full flex items-center justify-between px-4 py-3 text-sm font-medium text-navy"
      >
        <span>Assumptions &amp; HOS rules applied</span>
        <span className="text-slate-400">{open ? "−" : "+"}</span>
      </button>
      {open && (
        <ul className="px-4 pb-4 space-y-1.5">
          {assumptions.map((a, i) => (
            <li key={i} className="flex gap-2 text-xs text-slate-600">
              <span className="text-amber-accent">•</span>
              <span>{a}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
