"use client";

import { useCallback, useState } from "react";
import { TailorForm } from "@/components/TailorForm";
import {
  DEFAULT_STEPS,
  PipelineStep,
  ProgressTimeline,
} from "@/components/ProgressTimeline";
import { ResultPanel } from "@/components/ResultPanel";
import { ApiError, tailor } from "@/lib/api";
import type { TailorRequest, TailorResponse } from "@/lib/types";

const buildPendingSteps = (): PipelineStep[] =>
  DEFAULT_STEPS.map((s) => ({ ...s, state: "pending" as const }));

const STEP_TIMING = [
  { id: "parse", delay: 250 },
  { id: "jd", delay: 700 },
  { id: "evidence", delay: 700 },
  { id: "rag", delay: 500 },
  { id: "variants", delay: 1500 },
  { id: "judge", delay: 1100 },
  { id: "validate", delay: 600 },
  { id: "compile", delay: 900 },
  { id: "score", delay: 600 },
  { id: "save", delay: 400 },
];

export default function HomePage() {
  const [steps, setSteps] = useState<PipelineStep[]>(buildPendingSteps);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<TailorResponse | null>(null);
  const [errorEnvelope, setErrorEnvelope] = useState<{
    code: string;
    message: string;
  } | null>(null);

  const onSubmit = useCallback(async (req: TailorRequest) => {
    setRunning(true);
    setResult(null);
    setErrorEnvelope(null);

    const fresh = buildPendingSteps();
    setSteps(fresh);

    // Drive the indicator on a soft timeline. The real backend runs the full
    // pipeline as a single request; this is a UX progressive disclosure.
    let cancelled = false;
    const tick = async () => {
      for (let i = 0; i < STEP_TIMING.length; i++) {
        if (cancelled) return;
        setSteps((prev) =>
          prev.map((s, idx) => {
            if (idx === i) return { ...s, state: "running" };
            if (idx < i) return { ...s, state: "done" };
            return s;
          })
        );
        await new Promise((r) => setTimeout(r, STEP_TIMING[i].delay));
      }
    };

    const tickPromise = tick();

    try {
      const data = await tailor(req);
      // Mark all done
      setSteps((prev) => prev.map((s) => ({ ...s, state: "done" })));
      setResult(data);
    } catch (err) {
      cancelled = true;
      if (err instanceof ApiError) {
        setErrorEnvelope({
          code: err.envelope.code,
          message: err.envelope.message,
        });
      } else {
        setErrorEnvelope({
          code: "NETWORK_ERROR",
          message:
            err instanceof Error ? err.message : "Could not reach the backend.",
        });
      }
      setSteps((prev) =>
        prev.map((s) =>
          s.state === "running" ? { ...s, state: "error" } : s
        )
      );
    } finally {
      cancelled = true;
      await tickPromise.catch(() => undefined);
      setRunning(false);
    }
  }, []);

  return (
    <div className="grid lg:grid-cols-[1fr_360px] gap-6 items-start">
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Resume Tailor
          </h1>
          <p className="text-sm text-ink-300 mt-1 max-w-2xl">
            Paste a LaTeX resume and a target job description. The pipeline
            extracts JD requirements, identifies supporting evidence, generates
            three tailored variants, judges them, validates the LaTeX, compiles
            a PDF, and produces an ATS quality report — all locally.
          </p>
        </div>

        {result ? (
          <div className="space-y-4">
            <ResultPanel result={result} />
            <button
              type="button"
              className="btn-ghost"
              onClick={() => {
                setResult(null);
                setSteps(buildPendingSteps());
              }}
            >
              Tailor another
            </button>
          </div>
        ) : (
          <TailorForm submitting={running} onSubmit={onSubmit} />
        )}
      </div>

      <aside className="card sticky top-20">
        <h3 className="text-sm font-semibold mb-3">Pipeline</h3>
        <ProgressTimeline steps={steps} />
        {errorEnvelope && (
          <div className="mt-4 border border-danger-500/40 bg-danger-500/10 rounded-lg p-3 text-sm">
            <div className="font-medium text-danger-400">
              {errorEnvelope.code}
            </div>
            <div className="text-ink-100 mt-1">{errorEnvelope.message}</div>
          </div>
        )}
        {result?.compileWarning && (
          <div className="mt-4 border border-warning-500/40 bg-warning-500/10 rounded-lg p-3 text-xs text-warning-400">
            <div className="font-medium">{result.compileWarning.code}</div>
            <div className="text-ink-100 mt-1 whitespace-pre-line">
              {result.compileWarning.message}
            </div>
          </div>
        )}
      </aside>
    </div>
  );
}
