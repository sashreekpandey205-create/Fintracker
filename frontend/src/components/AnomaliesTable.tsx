"use client";

import { useState } from "react";
import type { BalanceSheetAnomaly, MarketQuote } from "@/types/financial";

interface AnomaliesTableProps {
  anomalies: BalanceSheetAnomaly[];
  peerQuotes: MarketQuote[];
}

function severityDot(severity: BalanceSheetAnomaly["severity"]): string {
  if (severity === "high") return "#F45D01";
  if (severity === "medium") return "#EEB902";
  return "#2D7DD2";
}

export function AnomaliesTable({ anomalies, peerQuotes }: AnomaliesTableProps) {
  const [tab, setTab] = useState<"anomalies" | "peers">("anomalies");

  return (
    <div className="rounded-lg border border-[#E5E7EB] bg-white p-5 flex flex-col">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-3">
          <h3 className="text-[11px] font-semibold uppercase tracking-wider text-[#474647]/70">
            {tab === "anomalies"
              ? "Balance-Sheet Anomalies (Agent 2)"
              : "Peer Fundamentals Matrix"}
          </h3>
        </div>

        <div className="inline-flex rounded-md border border-[#E5E7EB] bg-[#F7F8FA] p-0.5">
          <button
            type="button"
            onClick={() => setTab("anomalies")}
            className={`px-2.5 py-1 rounded text-[11px] font-medium transition ${
              tab === "anomalies"
                ? "bg-white text-[#474647] shadow-[0_1px_2px_rgba(0,0,0,0.05)]"
                : "text-[#474647]/65 hover:text-[#474647]"
            }`}
          >
            Anomalies ({anomalies.length})
          </button>
          <button
            type="button"
            onClick={() => setTab("peers")}
            className={`px-2.5 py-1 rounded text-[11px] font-medium transition ${
              tab === "peers"
                ? "bg-white text-[#474647] shadow-[0_1px_2px_rgba(0,0,0,0.05)]"
                : "text-[#474647]/65 hover:text-[#474647]"
            }`}
          >
            Peers ({peerQuotes.length})
          </button>
        </div>
      </div>

      {tab === "anomalies" ? (
        anomalies.length === 0 ? (
          <div className="py-8 text-center text-xs text-[#474647]/65">
            No balance-sheet anomalies flagged in this filing.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-[#E5E7EB] text-[11px] font-medium text-[#474647]/60">
                  <th className="py-2 pr-3 font-medium">Finding</th>
                  <th className="py-2 px-3 font-medium">Category</th>
                  <th className="py-2 px-3 font-medium">Severity</th>
                  <th className="py-2 pl-3 font-medium text-right">Cite</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E5E7EB] text-xs">
                {anomalies.map((item, idx) => (
                  <tr key={`${item.title}-${idx}`} className="align-top">
                    <td className="py-3 pr-3">
                      <p className="font-medium text-[#474647] flex items-center gap-2">
                        <span
                          className="w-2 h-2 rounded-full shrink-0"
                          style={{ backgroundColor: severityDot(item.severity) }}
                        />
                        {item.title}
                      </p>
                      <p className="mt-1 text-[11px] text-[#474647]/70 leading-relaxed pl-4">
                        {item.explanation}
                      </p>
                      <p className="mt-1 text-[11px] font-mono text-[#474647]/55 pl-4">
                        “{item.citation.quote}”
                      </p>
                    </td>
                    <td className="py-3 px-3 text-[11px] text-[#474647]/75 whitespace-nowrap">
                      {item.category}
                    </td>
                    <td className="py-3 px-3 whitespace-nowrap">
                      <span
                        className="inline-block px-2 py-0.5 rounded text-[11px] font-mono uppercase"
                        style={{
                          backgroundColor:
                            item.severity === "high"
                              ? "rgba(244, 93, 1, 0.14)"
                              : item.severity === "medium"
                              ? "rgba(238, 185, 2, 0.2)"
                              : "rgba(45, 125, 210, 0.12)",
                          color:
                            item.severity === "high"
                              ? "#c24100"
                              : item.severity === "medium"
                              ? "#856400"
                              : "#1d5fa3",
                        }}
                      >
                        {item.severity}
                      </span>
                    </td>
                    <td className="py-3 pl-3 text-right font-mono text-[11px] text-[#2D7DD2] whitespace-nowrap">
                      p.{item.citation.page_number}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-[#E5E7EB] text-[11px] font-medium text-[#474647]/60">
                <th className="py-2 pr-3 font-medium">Company</th>
                <th className="py-2 px-3 font-medium text-right">Price</th>
                <th className="py-2 px-3 font-medium text-right">P/E</th>
                <th className="py-2 px-3 font-medium text-right">ROE</th>
                <th className="py-2 pl-3 font-medium text-right">Debt/Eq</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E5E7EB] text-xs tabular-nums">
              {peerQuotes.map((q) => {
                const sym = q.currency === "INR" ? "₹" : "$";
                return (
                  <tr key={q.ticker}>
                    <td className="py-2.5 pr-3">
                      <span className="font-medium text-[#474647]">
                        {q.ticker}
                      </span>
                      <span className="ml-2 text-[11px] text-[#474647]/60">
                        {q.company_name}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-right font-mono">
                      {q.current_price !== null ? `${sym}${q.current_price.toFixed(2)}` : "—"}
                    </td>
                    <td className="py-2.5 px-3 text-right font-mono">
                      {q.pe_ratio !== null ? `${q.pe_ratio.toFixed(1)}x` : "—"}
                    </td>
                    <td className="py-2.5 px-3 text-right font-mono">
                      {q.roe !== null ? `${(q.roe * 100).toFixed(1)}%` : "—"}
                    </td>
                    <td className="py-2.5 pl-3 text-right font-mono">
                      {q.debt_to_equity !== null ? `${q.debt_to_equity.toFixed(2)}x` : "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
