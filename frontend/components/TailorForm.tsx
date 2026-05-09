"use client";

import {
  ChangeEvent,
  FormEvent,
  useCallback,
  useState,
} from "react";
import {
  DEFAULT_PRESERVE,
  PreserveOptions,
  TailorRequest,
  TailoringMode,
  TransformationLevel,
} from "@/lib/types";

type Props = {
  submitting: boolean;
  onSubmit: (req: TailorRequest) => void | Promise<void>;
};

const MODE_OPTIONS: { value: TailoringMode; label: string; help: string }[] = [
  {
    value: "truthful",
    label: "Truthful Candidate",
    help: "Preserve all facts. Only mutable blocks (summary, bullets, projects, skills) are rewritten with supported evidence.",
  },
  {
    value: "synthetic_ats_test",
    label: "Synthetic ATS Test",
    help: "Authorized synthetic profile generation: role and content may be transformed across domains. Seniority inflation is still blocked.",
  },
];

const LEVEL_OPTIONS: {
  value: TransformationLevel;
  label: string;
  help: string;
}[] = [
  {
    value: "same_role",
    label: "Same-role optimization",
    help: "Tighten an existing-role resume against the JD. Title is unchanged.",
  },
  {
    value: "adjacent_role",
    label: "Adjacent-role transformation",
    help: "Pivot to a closely related role. Truthful mode allows minor title refinement.",
  },
  {
    value: "full_domain_shift",
    label: "Full domain transformation",
    help: "Most aggressive. Recommended only with the synthetic ATS test mode.",
  },
];

const PRESERVE_LABELS: Record<keyof PreserveOptions, string> = {
  personalDetails: "Personal details",
  education: "Education",
  employerNames: "Employer names",
  employmentDates: "Employment dates",
  latexStructure: "LaTeX structure",
};

export function TailorForm({ submitting, onSubmit }: Props) {
  const [latex, setLatex] = useState("");
  const [latexFilename, setLatexFilename] = useState<string | null>(null);
  const [jobDescription, setJobDescription] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [roleName, setRoleName] = useState("");
  const [jobId, setJobId] = useState("");
  const [mode, setMode] = useState<TailoringMode>("truthful");
  const [level, setLevel] = useState<TransformationLevel>("same_role");
  const [preserve, setPreserve] = useState<PreserveOptions>(DEFAULT_PRESERVE);
  const [error, setError] = useState<string | null>(null);

  const handleFile = useCallback((e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      const result = reader.result;
      if (typeof result === "string") {
        setLatex(result);
        setLatexFilename(file.name);
      }
    };
    reader.readAsText(file);
  }, []);

  const submit = useCallback(
    async (e: FormEvent) => {
      e.preventDefault();
      setError(null);
      if (!latex.trim()) {
        setError("Please upload a .tex file or paste your LaTeX source.");
        return;
      }
      if (!jobDescription.trim()) {
        setError("Please paste the target job description.");
        return;
      }
      const req: TailorRequest = {
        latex,
        jobDescription,
        companyName: companyName.trim() || null,
        roleName: roleName.trim() || null,
        jobId: jobId.trim() || null,
        mode,
        transformationLevel: level,
        preserve,
      };
      await onSubmit(req);
    },
    [
      latex,
      jobDescription,
      companyName,
      roleName,
      jobId,
      mode,
      level,
      preserve,
      onSubmit,
    ]
  );

  return (
    <form onSubmit={submit} className="space-y-6">
      {/* LaTeX input */}
      <section className="card space-y-4">
        <header className="flex items-center justify-between">
          <h2 className="text-base font-semibold">1. LaTeX resume</h2>
          {latexFilename && (
            <span className="pill-success" title={latexFilename}>
              {latexFilename}
            </span>
          )}
        </header>
        <div className="grid sm:grid-cols-[auto_1fr] gap-3 items-center">
          <label className="btn-secondary cursor-pointer">
            <input
              type="file"
              accept=".tex,text/plain,text/x-tex"
              className="hidden"
              onChange={handleFile}
            />
            Upload .tex file
          </label>
          <span className="text-xs text-ink-400">
            or paste the full LaTeX source below ({" "}
            <code className="font-mono">\documentclass</code> through{" "}
            <code className="font-mono">\end{"{document}"}</code>).
          </span>
        </div>
        <div>
          <label className="label" htmlFor="latex">
            LaTeX source
          </label>
          <textarea
            id="latex"
            className="textarea h-64"
            value={latex}
            onChange={(e) => setLatex(e.target.value)}
            placeholder={"\\documentclass[11pt]{article}\n..."}
          />
        </div>
      </section>

      {/* JD input */}
      <section className="card space-y-4">
        <h2 className="text-base font-semibold">2. Target job description</h2>
        <div>
          <label className="label" htmlFor="jd">
            Paste the full JD
          </label>
          <textarea
            id="jd"
            className="textarea h-48"
            value={jobDescription}
            onChange={(e) => setJobDescription(e.target.value)}
            placeholder={"Title: Supply Chain Analyst\nResponsibilities:\n..."}
          />
        </div>
        <div className="grid sm:grid-cols-3 gap-3">
          <div>
            <label className="label" htmlFor="company">
              Company (optional)
            </label>
            <input
              id="company"
              className="input"
              value={companyName}
              onChange={(e) => setCompanyName(e.target.value)}
            />
          </div>
          <div>
            <label className="label" htmlFor="role">
              Role (optional)
            </label>
            <input
              id="role"
              className="input"
              value={roleName}
              onChange={(e) => setRoleName(e.target.value)}
            />
          </div>
          <div>
            <label className="label" htmlFor="jobid">
              Job ID (optional)
            </label>
            <input
              id="jobid"
              className="input"
              value={jobId}
              onChange={(e) => setJobId(e.target.value)}
            />
          </div>
        </div>
      </section>

      {/* Mode + level */}
      <section className="card space-y-5">
        <h2 className="text-base font-semibold">3. Mode &amp; transformation</h2>
        <div className="grid md:grid-cols-2 gap-3">
          {MODE_OPTIONS.map((opt) => (
            <RadioCard
              key={opt.value}
              name="mode"
              checked={mode === opt.value}
              onChange={() => setMode(opt.value)}
              title={opt.label}
              description={opt.help}
              accent={opt.value === "synthetic_ats_test" ? "warning" : "accent"}
            />
          ))}
        </div>
        <div className="grid md:grid-cols-3 gap-3">
          {LEVEL_OPTIONS.map((opt) => (
            <RadioCard
              key={opt.value}
              name="level"
              checked={level === opt.value}
              onChange={() => setLevel(opt.value)}
              title={opt.label}
              description={opt.help}
              compact
            />
          ))}
        </div>
      </section>

      {/* Preserve options */}
      <section className="card space-y-3">
        <h2 className="text-base font-semibold">4. Preserve options</h2>
        <p className="text-xs text-ink-400">
          Locked fields are not rewritten by the LLM. Defaults are safe for
          truthful tailoring.
        </p>
        <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-2">
          {(Object.keys(preserve) as (keyof PreserveOptions)[]).map((key) => (
            <label
              key={key}
              className="flex items-center gap-2 px-3 py-2 rounded-lg border
                         border-ink-700 bg-ink-900 hover:border-ink-600 cursor-pointer text-sm"
            >
              <input
                type="checkbox"
                checked={preserve[key]}
                onChange={(e) =>
                  setPreserve({ ...preserve, [key]: e.target.checked })
                }
                className="accent-accent-500"
              />
              {PRESERVE_LABELS[key]}
            </label>
          ))}
        </div>
      </section>

      {error && (
        <div className="pill-danger w-full justify-start">
          <svg viewBox="0 0 16 16" className="h-3.5 w-3.5 fill-current">
            <path d="M7.002 12V10h2v2zm0-3V4h2v5z" />
            <path d="M8 1.5a6.5 6.5 0 1 0 0 13A6.5 6.5 0 0 0 8 1.5Z" />
          </svg>
          {error}
        </div>
      )}

      <div className="flex items-center justify-end gap-3">
        <button
          type="submit"
          className="btn-primary px-6 py-3 text-base"
          disabled={submitting}
        >
          {submitting ? "Tailoring…" : "Tailor Resume"}
        </button>
      </div>
    </form>
  );
}

function RadioCard({
  name,
  checked,
  onChange,
  title,
  description,
  accent = "accent",
  compact = false,
}: {
  name: string;
  checked: boolean;
  onChange: () => void;
  title: string;
  description: string;
  accent?: "accent" | "warning";
  compact?: boolean;
}) {
  const ringColor =
    accent === "warning"
      ? "ring-warning-500 border-warning-500/40"
      : "ring-accent-500 border-accent-500/40";
  return (
    <label
      className={`block rounded-xl border bg-ink-900 transition cursor-pointer ${
        checked
          ? `${ringColor} ring-1 shadow-glow`
          : "border-ink-700 hover:border-ink-600"
      } ${compact ? "p-3" : "p-4"}`}
    >
      <input
        type="radio"
        name={name}
        checked={checked}
        onChange={onChange}
        className="sr-only"
      />
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-ink-50">{title}</span>
        {checked && (
          <span
            className={`pill ${accent === "warning" ? "pill-warning" : "pill-accent"}`}
          >
            selected
          </span>
        )}
      </div>
      <p className="mt-1 text-xs text-ink-400 leading-relaxed">{description}</p>
    </label>
  );
}
