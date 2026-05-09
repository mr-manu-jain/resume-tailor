"use client";

import { useCallback, useState } from "react";
import { ALL_STATUSES, Application, ApplicationStatus } from "@/lib/types";
import { deleteApplication, updateApplication } from "@/lib/api";

type Props = {
  apps: Application[];
  onChanged: () => void | Promise<void>;
};

const statusPill = (s: ApplicationStatus) => {
  switch (s) {
    case "Offer":
      return "pill-success";
    case "Rejected":
    case "Withdrawn":
      return "pill-danger";
    case "Interview":
    case "Assessment":
      return "pill-accent";
    case "Screening":
      return "pill-warning";
    default:
      return "pill-default";
  }
};

export function ApplicationsTable({ apps, onChanged }: Props) {
  const [editing, setEditing] = useState<string | null>(null);
  const [draftNotes, setDraftNotes] = useState("");
  const [busy, setBusy] = useState(false);

  const handleStatus = useCallback(
    async (id: string, status: ApplicationStatus) => {
      setBusy(true);
      try {
        await updateApplication(id, { status });
        await onChanged();
      } finally {
        setBusy(false);
      }
    },
    [onChanged]
  );

  const handleSaveNotes = useCallback(
    async (id: string) => {
      setBusy(true);
      try {
        await updateApplication(id, { notes: draftNotes });
        setEditing(null);
        await onChanged();
      } finally {
        setBusy(false);
      }
    },
    [draftNotes, onChanged]
  );

  const handleDelete = useCallback(
    async (id: string) => {
      if (!confirm("Delete this application from the local tracker?")) return;
      setBusy(true);
      try {
        await deleteApplication(id);
        await onChanged();
      } finally {
        setBusy(false);
      }
    },
    [onChanged]
  );

  if (apps.length === 0) {
    return (
      <div className="card text-center text-ink-400 py-12">
        No applications yet. After tailoring a resume, click{" "}
        <span className="text-ink-100">"Yes, save application"</span> to track
        it here.
      </div>
    );
  }

  return (
    <div className="card overflow-x-auto p-0">
      <table className="min-w-full text-sm">
        <thead className="text-left text-xs uppercase tracking-wider text-ink-400 bg-ink-900/40">
          <tr>
            <Th>Applied</Th>
            <Th>Company</Th>
            <Th>Candidate</Th>
            <Th>Role</Th>
            <Th>Job ID</Th>
            <Th>Resume</Th>
            <Th>Status</Th>
            <Th>Notes</Th>
            <Th align="right">Actions</Th>
          </tr>
        </thead>
        <tbody className="divide-y divide-ink-800">
          {apps.map((a) => (
            <tr key={a.id} className="hover:bg-ink-900/40">
              <Td className="whitespace-nowrap">{a.appliedDate}</Td>
              <Td className="font-medium">{a.companyName}</Td>
              <Td>{a.candidateName}</Td>
              <Td>{a.roleName}</Td>
              <Td className="font-mono text-xs text-ink-300">
                {a.jobId ?? "—"}
              </Td>
              <Td className="font-mono text-xs text-ink-300 max-w-[260px] truncate">
                {a.resumeFilename}
                {a.syntheticTest && (
                  <span className="ml-2 pill-warning text-[10px]">
                    synthetic
                  </span>
                )}
              </Td>
              <Td>
                <select
                  className={`input py-1 px-2 text-xs ${statusPill(a.status)}`}
                  value={a.status}
                  disabled={busy}
                  onChange={(e) =>
                    handleStatus(a.id, e.target.value as ApplicationStatus)
                  }
                >
                  {ALL_STATUSES.map((s) => (
                    <option key={s} value={s} className="bg-ink-900">
                      {s}
                    </option>
                  ))}
                </select>
              </Td>
              <Td className="max-w-[260px]">
                {editing === a.id ? (
                  <textarea
                    autoFocus
                    className="textarea text-xs min-h-0 h-16"
                    value={draftNotes}
                    onChange={(e) => setDraftNotes(e.target.value)}
                  />
                ) : (
                  <button
                    type="button"
                    className="text-xs text-ink-200 text-left hover:underline w-full"
                    onClick={() => {
                      setEditing(a.id);
                      setDraftNotes(a.notes ?? "");
                    }}
                  >
                    {a.notes?.trim()
                      ? a.notes
                      : <span className="text-ink-500">add notes…</span>}
                  </button>
                )}
              </Td>
              <Td align="right">
                <div className="flex items-center gap-2 justify-end">
                  {editing === a.id ? (
                    <>
                      <button
                        className="btn-secondary py-1 px-2 text-xs"
                        onClick={() => handleSaveNotes(a.id)}
                        disabled={busy}
                      >
                        Save
                      </button>
                      <button
                        className="btn-ghost py-1 px-2 text-xs"
                        onClick={() => setEditing(null)}
                        disabled={busy}
                      >
                        Cancel
                      </button>
                    </>
                  ) : (
                    <button
                      className="btn-danger py-1 px-2 text-xs"
                      onClick={() => handleDelete(a.id)}
                      disabled={busy}
                    >
                      Delete
                    </button>
                  )}
                </div>
              </Td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Th({
  children,
  align,
}: {
  children: React.ReactNode;
  align?: "right";
}) {
  return (
    <th
      className={`px-4 py-3 ${align === "right" ? "text-right" : ""}`}
      scope="col"
    >
      {children}
    </th>
  );
}

function Td({
  children,
  className = "",
  align,
}: {
  children: React.ReactNode;
  className?: string;
  align?: "right";
}) {
  return (
    <td
      className={`px-4 py-3 align-top ${align === "right" ? "text-right" : ""} ${className}`}
    >
      {children}
    </td>
  );
}
