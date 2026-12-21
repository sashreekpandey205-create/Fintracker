"use client";

import { useState } from "react";
import type { FinancialRatio } from "@/types/financial";

interface FilingRatiosPanelProps {
  ratios: FinancialRatio[];
  filingPeriod: string;
}

function statusColor(status: FinancialRatio["status"]): string {
  if (status === "healthy") return "#2D7DD2";
  if (status === "watch") return "#EEB902";
  return "#F45D01";
}

function extractNumericValue(ratio: FinancialRatio): number | null {
  if (ratio.value !== null && ratio.value !== undefined && Number.isFinite(ratio.value)) {
    return ratio.value;
  }
  const match = ratio.display_value.replace(/,/g, "").match(/-?\d+(?:\.\d+)?/);
  if (!match) return null;
  const parsed = Number(match[0]);
  return Number.isFinite(parsed) ? parsed : null;
}

function barPercent(ratio: FinancialRatio): number {
  const numeric = extractNumericValue(ratio);
  if (numeric === null) return 0;
  const val = Math.abs(numeric);
  const bench = Math.abs(ratio.benchmark_value ?? val);
  const maxRef = Math.max(val, bench * 1.4, 1);
  return Math.min(100, Math.max(10, (val / maxRef) * 100));
}

export function FilingRatiosPanel({
  ratios,
  filingPeriod,
}: FilingRatiosPanelProps) {
  const [openIndex, setOpenIndex] = useState<number | null>(0);

  return (
    <div className="rounded-lg border border-[#E5E7EB] bg-white p-5 flex flex-col justify-between">
      <div>
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-[11px] font-semibold uppercase tracking-wider text-[#474647]/70">
            Extracted Ratios vs. Benchmark
          </h3>
          <span className="text-xs font-mono text-[#474647]/65">
            {filingPeriod}
          </span>
        </div>

        <div className="space-y-3.5">
          {ratios.map((ratio, idx) => {
            const isOpen = openIndex === idx;
            const fillPct = barPercent(ratio);
            const color = statusColor(ratio.status);

            return (
              <div key={`${ratio.name}-${idx}`} className="space-y-1.5">
                <div className="grid grid-cols-12 items-center gap-3">
                  <div className="col-span-4 truncate text-xs font-medium text-[#474647]" title={ratio.name}>
                    {ratio.name}
                  </div>

                  <div className="col-span-4">
                    <div className="h-3.5 w-full rounded-[3px] bg-[#F3F4F6] overflow-hidden">
                      <div
                        className="h-full rounded-[3px] transition-all duration-300"
                        style={{
                          width: `${fillPct}%`,
                          backgroundColor: color,
                          opacity: 0.9,
                        }}
                      />
                    </div>
                  </div>

                  <div className="col-span-4 flex items-center justify-end gap-2 tabular-nums">
                    <span
                      className="text-xs font-semibold text-[#474647] truncate max-w-[96px]"
                      title={ratio.display_value}
                    >
                      {ratio.display_value}
                    </span>
                    <button
                      type="button"
                      onClick={() => setOpenIndex(isOpen ? null : idx)}
                      className={`shrink-0 text-[11px] font-mono px-1.5 py-0.5 rounded border transition ${
                        isOpen
                          ? "bg-[#2D7DD2] text-white border-[#2D7DD2]"
                          : "bg-[#F7F8FA] text-[#474647]/75 border-[#E5E7EB] hover:border-[#2D7DD2]"
                      }`}
                      title="View source citation"
                    >
                      p.{ratio.citation.page_number}
                    </button>
                  </div>
                </div>

                {isOpen && (
                  <div className="rounded border border-[#E5E7EB] bg-[#F7F8FA] px-3 py-2 text-[11px] text-[#474647]/85">
                    <div className="flex items-center justify-between text-[#474647]/65 mb-0.5 font-mono">
                      <span>{ratio.citation.section || "Filing Excerpt"}</span>
                      <span>
                        Benchmark:{" "}
                        {ratio.benchmark_value !== null
                          ? `${ratio.benchmark_value}${ratio.unit}`
                          : "N/A"}
                      </span>
                    </div>
                    <p className="font-mono text-[11px] text-[#474647]">
                      “{ratio.citation.quote}”
                    </p>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>

      <div className="mt-4 pt-3 border-t border-[#E5E7EB] flex items-center justify-between text-[11px] text-[#474647]/65">
        <div className="flex items-center gap-3">
          <span className="inline-flex items-center gap-1">
            <span className="w-2 h-2 rounded-sm bg-[#2D7DD2]" /> Healthy
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="w-2 h-2 rounded-sm bg-[#EEB902]" /> Watch
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="w-2 h-2 rounded-sm bg-[#F45D01]" /> Risk
          </span>
        </div>
        <span>Click p.# to inspect quote</span>
      </div>
    </div>
  );
}
