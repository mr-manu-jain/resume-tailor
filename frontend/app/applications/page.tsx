"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { ApplicationsTable } from "@/components/ApplicationsTable";
import { StatsCards } from "@/components/StatsCards";
import {
  ALL_STATUSES,
  Application,
  ApplicationStatus,
} from "@/lib/types";
import { exportApplicationsCsvUrl, listApplications } from "@/lib/api";

export default function ApplicationsPage() {
  const [apps, setApps] = useState<Application[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [companyFilter, setCompanyFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState<ApplicationStatus | "all">(
    "all"
  );

  const reload = useCallback(async () => {
    setError(null);
    setLoading(true);
    try {
      const data = await listApplications();
      setApps(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not load applications."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  const filtered = useMemo(() => {
    const cf = companyFilter.trim().toLowerCase();
    return apps.filter((a) => {
      if (statusFilter !== "all" && a.status !== statusFilter) return false;
      if (cf && !a.companyName.toLowerCase().includes(cf)) return false;
      return true;
    });
  }, [apps, companyFilter, statusFilter]);

  return (
    <div className="space-y-6">
      <header className="flex items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Application Tracker
          </h1>
          <p className="text-sm text-ink-300 mt-1">
            Saved locally on this machine. Edit status and notes inline.
          </p>
        </div>
        <a
          className="btn-secondary"
          href={exportApplicationsCsvUrl()}
          target="_blank"
          rel="noreferrer"
        >
          Export CSV
        </a>
      </header>

      <StatsCards apps={apps} />

      <section className="card flex flex-wrap items-end gap-3">
        <div className="flex-1 min-w-[180px]">
          <label className="label" htmlFor="company-filter">
            Company contains
          </label>
          <input
            id="company-filter"
            className="input"
            placeholder="e.g. NorthRiver"
            value={companyFilter}
            onChange={(e) => setCompanyFilter(e.target.value)}
          />
        </div>
        <div className="min-w-[180px]">
          <label className="label" htmlFor="status-filter">
            Status
          </label>
          <select
            id="status-filter"
            className="input"
            value={statusFilter}
            onChange={(e) =>
              setStatusFilter(e.target.value as ApplicationStatus | "all")
            }
          >
            <option value="all">All</option>
            {ALL_STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>
        {(companyFilter || statusFilter !== "all") && (
          <button
            type="button"
            className="btn-ghost"
            onClick={() => {
              setCompanyFilter("");
              setStatusFilter("all");
            }}
          >
            Clear filters
          </button>
        )}
        <div className="text-xs text-ink-400 self-center">
          Showing {filtered.length} of {apps.length}
        </div>
      </section>

      {error && (
        <div className="pill-danger w-full justify-start">{error}</div>
      )}

      {loading ? (
        <div className="card text-ink-400">Loading applications…</div>
      ) : (
        <ApplicationsTable apps={filtered} onChanged={reload} />
      )}
    </div>
  );
}
