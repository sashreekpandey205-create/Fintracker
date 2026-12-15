"use client";

import { AlertOctagon, CheckCircle, FileText, ShieldCheck } from "lucide-react";
import type {
  BalanceSheetAnomaly,
  InvestmentMemo,
  VerificationReport,
} from "@/types/financial";

interface AnomaliesAndMemoProps {
  anomalies: BalanceSheetAnomaly[];
  memo: InvestmentMemo;
  verification: VerificationReport;
  engineMode: "mock" | "local_langgraph";
}

function severityClasses(severity: BalanceSheetAnomaly["severity"]): string {
  if (severity === "high") {
    return "bg-rose-500/15 text-rose-300 border-rose-500/30";
  }
  if (severity === "medium") {
    return "bg-amber-500/15 text-amber-300 border-amber-500/30";
  }
  return "bg-sky-500/15 text-sky-300 border-sky-500/30";
}

function verdictClasses(verdict: InvestmentMemo["verdict"]): string {
  switch (verdict) {
    case "BUY":
      return "bg-emerald-500/20 text-emerald-300 border-emerald-500/40";
    case "HOLD":
      return "bg-sky-500/20 text-sky-300 border-sky-500/40";
    case "WATCH":
      return "bg-amber-500/20 text-amber-300 border-amber-500/40";
    case "AVOID":
      return "bg-rose-500/20 text-rose-300 border-rose-500/40";
  }
}

export function AnomaliesAndMemo({
  anomalies,
  memo,
  verification,
  engineMode,
}: AnomaliesAndMemoProps) {
  return (
    <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
      {/* Left: Agent 2 Balance-Sheet Anomalies */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 flex flex-col">
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <AlertOctagon className="w-4 h-4 text-amber-400" />
            <h3 className="text-sm font-semibold text-white">
              Agent 2 — Balance-Sheet Anomaly Flags
            </h3>
          </div>
          <span className="text-xs font-mono text-slate-400">
            {anomalies.length} detected
          </span>
        </div>

        <div className="space-y-3">
          {anomalies.length === 0 ? (
            <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-4 text-xs text-emerald-200 flex items-center gap-2">
              <CheckCircle className="w-4 h-4" />
              No major balance-sheet anomalies flagged in this filing.
            </div>
          ) : (
            anomalies.map((item, idx) => (
              <div
                key={`${item.title}-${idx}`}
                className="rounded-lg border border-slate-800 bg-slate-950/60 p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h4 className="text-sm font-semibold text-slate-100">
                    {item.title}
                  </h4>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[11px] font-mono uppercase border ${severityClasses(
                      item.severity
                    )}`}
                  >
                    {item.severity}
                  </span>
                </div>

                <p className="text-xs text-slate-400 mt-1 font-mono">
                  {item.category} · Metric: {item.metric_involved}
                </p>
                <p className="text-xs text-slate-300 mt-2 leading-relaxed">
                  {item.explanation}
                </p>
                <div className="mt-3 pt-2.5 border-t border-slate-800/80 text-[11px] font-mono text-slate-400">
                  <span className="text-sky-300">
                    Source p.{item.citation.page_number}:
                  </span>{" "}
                  “{item.citation.quote}”
                </div>
              </div>
            ))
          )}
        </div>
      </div>

      {/* Right: Agent 3 Investment Memo + Verification */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 flex flex-col justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div className="flex items-center gap-2">
              <FileText className="w-4 h-4 text-sky-400" />
              <h3 className="text-sm font-semibold text-white">
                Agent 3 — Investment Memo
              </h3>
            </div>

            <div className="flex items-center gap-2">
              <span className="text-xs font-mono text-slate-400">
                Confidence: {Math.round(memo.confidence_score * 100)}%
              </span>
              <span
                className={`px-3 py-1 rounded-md text-xs font-mono font-bold border ${verdictClasses(
                  memo.verdict
                )}`}
              >
                {memo.verdict}
              </span>
            </div>
          </div>

          <p className="text-sm text-slate-200 leading-relaxed bg-slate-950/60 border border-slate-800 rounded-lg p-3.5">
            {memo.executive_summary}
          </p>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mt-4">
            <div className="rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-3">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-emerald-300 mb-2">
                Bull Case
              </h4>
              <ul className="space-y-1.5 text-xs text-slate-300 list-disc list-inside">
                {memo.bull_case.map((point, i) => (
                  <li key={i}>{point}</li>
                ))}
              </ul>
            </div>

            <div className="rounded-lg border border-rose-500/20 bg-rose-500/5 p-3">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-rose-300 mb-2">
                Bear Case
              </h4>
              <ul className="space-y-1.5 text-xs text-slate-300 list-disc list-inside">
                {memo.bear_case.map((point, i) => (
                  <li key={i}>{point}</li>
                ))}
              </ul>
            </div>
          </div>

          {memo.key_risks.length > 0 && (
            <div className="mt-3 rounded-lg border border-slate-800 bg-slate-950/60 p-3">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1.5">
                Key Risks
              </h4>
              <ul className="space-y-1 text-xs text-slate-300 list-disc list-inside">
                {memo.key_risks.map((risk, i) => (
                  <li key={i}>{risk}</li>
                ))}
              </ul>
            </div>
          )}
        </div>

        {/* Citation & Hallucination Audit Bar */}
        <div className="rounded-lg border border-slate-800 bg-slate-950 p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-200">
              <ShieldCheck className="w-4 h-4 text-emerald-400" />
              Citation & Hallucination Audit
            </div>
            <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300">
              Engine: {engineMode}
            </span>
          </div>

          <div className="grid grid-cols-3 gap-3 mt-2.5 text-xs font-mono">
            <div>
              <p className="text-slate-400 text-[11px]">Verified Claims</p>
              <p className="text-slate-100 font-semibold">
                {verification.verified_claims}/{verification.total_claims}
              </p>
            </div>
            <div>
              <p className="text-slate-400 text-[11px]">Citation Coverage</p>
              <p className="text-emerald-300 font-semibold">
                {Math.round(verification.citation_coverage * 100)}%
              </p>
            </div>
            <div>
              <p className="text-slate-400 text-[11px]">Hallucination Rate</p>
              <p className="text-sky-300 font-semibold">
                {Math.round(verification.hallucination_rate * 100)}%
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
