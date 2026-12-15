"use client";

import type { InvestmentMemo, VerificationReport } from "@/types/financial";

interface MemoFeedProps {
  memo: InvestmentMemo;
  verification: VerificationReport;
  engineMode: "demo" | "mock" | "local_langgraph";
}

function verdictStyle(verdict: InvestmentMemo["verdict"]): {
  bg: string;
  text: string;
} {
  switch (verdict) {
    case "BUY":
      return { bg: "rgba(151, 204, 4, 0.2)", text: "#4d6b00" };
    case "HOLD":
      return { bg: "rgba(45, 125, 210, 0.14)", text: "#1d5fa3" };
    case "WATCH":
      return { bg: "rgba(238, 185, 2, 0.22)", text: "#856400" };
    case "AVOID":
      return { bg: "rgba(244, 93, 1, 0.14)", text: "#c24100" };
  }
}

export function MemoFeed({ memo, verification, engineMode }: MemoFeedProps) {
  const vStyle = verdictStyle(memo.verdict);

  return (
    <div className="rounded-lg border border-[#E5E7EB] bg-white p-5 flex flex-col justify-between gap-4">
      <div>
        <div className="flex items-center justify-between gap-2 mb-3">
          <h3 className="text-[11px] font-semibold uppercase tracking-wider text-[#474647]/70">
            Investment Memo (Agent 3)
          </h3>

          <div className="flex items-center gap-2">
            <span className="text-[11px] font-mono text-[#474647]/65 tabular-nums">
              {Math.round(memo.confidence_score * 100)}% conf
            </span>
            <span
              className="px-2 py-0.5 rounded text-[11px] font-mono font-semibold"
              style={{ backgroundColor: vStyle.bg, color: vStyle.text }}
            >
              {memo.verdict}
            </span>
          </div>
        </div>

        <p className="text-xs text-[#474647] leading-relaxed pb-3 border-b border-[#E5E7EB]">
          {memo.executive_summary}
        </p>

        {/* Structured Memo Feed Rows */}
        <div className="divide-y divide-[#E5E7EB] text-xs">
          <div className="py-3 flex gap-3">
            <span className="w-1.5 shrink-0 rounded-full bg-[#97CC04]" />
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[#474647]/70 mb-1">
                Bull Case
              </p>
              <ul className="space-y-1 text-[#474647]/90">
                {memo.bull_case.map((b, i) => (
                  <li key={i}>• {b}</li>
                ))}
              </ul>
            </div>
          </div>

          <div className="py-3 flex gap-3">
            <span className="w-1.5 shrink-0 rounded-full bg-[#F45D01]" />
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[#474647]/70 mb-1">
                Bear Case
              </p>
              <ul className="space-y-1 text-[#474647]/90">
                {memo.bear_case.map((b, i) => (
                  <li key={i}>• {b}</li>
                ))}
              </ul>
            </div>
          </div>

          {memo.key_risks.length > 0 && (
            <div className="py-3 flex gap-3">
              <span className="w-1.5 shrink-0 rounded-full bg-[#EEB902]" />
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[#474647]/70 mb-1">
                  Key Risks
                </p>
                <ul className="space-y-1 text-[#474647]/90">
                  {memo.key_risks.map((r, i) => (
                    <li key={i}>• {r}</li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Minimalist Citation Verification Strip */}
      <div className="rounded-md border border-[#E5E7EB] bg-[#F7F8FA] px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px] tabular-nums">
        <div className="flex items-center gap-4">
          <span>
            Verified:{" "}
            <strong className="font-mono text-[#474647]">
              {verification.verified_claims}/{verification.total_claims}
            </strong>
          </span>
          <span>
            Coverage:{" "}
            <strong className="font-mono text-[#474647]">
              {Math.round(verification.citation_coverage * 100)}%
            </strong>
          </span>
          <span>
            Hallucination:{" "}
            <strong className="font-mono text-[#474647]">
              {Math.round(verification.hallucination_rate * 100)}%
            </strong>
          </span>
        </div>
        <span className="font-mono text-[#474647]/60">{engineMode}</span>
      </div>
    </div>
  );
}
