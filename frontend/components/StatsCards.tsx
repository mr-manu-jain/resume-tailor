"use client";

import {
  ACTIVE_STATUSES,
  Application,
  CLOSED_STATUSES,
} from "@/lib/types";

export function StatsCards({ apps }: { apps: Application[] }) {
  const total = apps.length;
  const active = apps.filter((a) =>
    ACTIVE_STATUSES.includes(a.status)
  ).length;
  const offers = apps.filter((a) => a.status === "Offer").length;
  const closed = apps.filter((a) =>
    CLOSED_STATUSES.includes(a.status)
  ).length;

  const cards = [
    { label: "Total", value: total, tone: "default" as const },
    { label: "Active", value: active, tone: "accent" as const },
    { label: "Offers", value: offers, tone: "success" as const },
    { label: "Rejected / Withdrawn", value: closed, tone: "danger" as const },
  ];

  return (
    <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3">
      {cards.map((c) => (
        <div
          key={c.label}
          className="card flex flex-col gap-1"
        >
          <div className="text-xs uppercase tracking-wider text-ink-400">
            {c.label}
          </div>
          <div
            className={
              c.tone === "accent"
                ? "text-3xl font-semibold text-accent-400"
                : c.tone === "success"
                  ? "text-3xl font-semibold text-success-400"
                  : c.tone === "danger"
                    ? "text-3xl font-semibold text-danger-400"
                    : "text-3xl font-semibold"
            }
          >
            {c.value}
          </div>
        </div>
      ))}
    </div>
  );
}
