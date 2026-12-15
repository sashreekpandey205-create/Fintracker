"use client";

import { useState } from "react";
import { BookOpen, CheckCircle2, AlertTriangle, XCircle } from "lucide-react";
import type { FinancialRatio } from "@/types/financial";

interface FilingRatiosTableProps {
  ratios: FinancialRatio[];
  filingPeriod: string;
}

function StatusPill({ status }: { status: FinancialRatio["status"] }) {
  if (status === "healthy") {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
        <CheckCircle2 className="w-3 h-3" /> Healthy
      </span>
    );
  }
  if (status === "watch") {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-amber-500/15 text-amber-300 border border-amber-500/30">
        <AlertTriangle className="w-3 h-3" /> Watch
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-medium bg-rose-500/15 text-rose-300 border border-rose-500/30">
      <XCircle className="w-3 h-3" /> Risk
    </span>
  );
}

export function FilingRatiosTable({
  ratios,
  filingPeriod,
}: FilingRatiosTableProps) {
  const [expandedIndex, setExpandedIndex] = useState<number | null>(0);

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 flex flex-col">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h3 className="text-sm font-semibold text-white">
            Agent 1 — Extracted Filing Ratios
          </h3>
          <p className="text-xs text-slate-400">
            Period: {filingPeriod} · Click any page badge to inspect source quote
          </p>
        </div>
      </div>

      <div className="space-y-2.5">
        {ratios.map((ratio, idx) => {
          const isOpen = expandedIndex === idx;
          return (
            <div
              key={`${ratio.name}-${idx}`}
              className="rounded-lg border border-slate-800 bg-slate-950/60 p-3"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="text-sm font-medium text-slate-100">
                    {ratio.name}
                  </p>
                  <p className="text-xs text-slate-400 font-mono">
                    Benchmark:{" "}
                    {ratio.benchmark_value !== null
                      ? `${ratio.benchmark_value}${ratio.unit}`
                      : "N/A"}
                  </p>
                </div>

                <div className="flex items-center gap-3">
                  <span className="text-base font-mono font-bold text-white">
                    {ratio.display_value}
                  </span>
                  <StatusPill status={ratio.status} />
                  <button
                    type="button"
                    onClick={() => setExpandedIndex(isOpen ? null : idx)}
                    className="inline-flex items-center gap-1 px-2 py-1 rounded text-xs font-mono bg-slate-800 hover:bg-slate-700 text-sky-300 transition"
                  >
                    <BookOpen className="w-3 h-3" />
                    p.{ratio.citation.page_number}
                  </button>
                </div>
              </div>

              {isOpen && (
                <div className="mt-2.5 pt-2.5 border-t border-slate-800/80 text-xs text-slate-300">
                  {ratio.citation.section && (
                    <p className="text-sky-300 font-medium mb-1">
                      Section: {ratio.citation.section}
                    </p>
                  )}
                  <p className="italic text-slate-400 font-mono leading-relaxed">
                    “{ratio.citation.quote}”
                  </p>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
