"use client";

import { useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { MarketQuote } from "@/types/financial";

interface RatioComparisonChartProps {
  primaryTicker: string;
  quotes: MarketQuote[];
  failedTickers: string[];
}

type MetricKey = "pe_ratio" | "roe" | "profit_margin" | "debt_to_equity";

const METRIC_OPTIONS: {
  key: MetricKey;
  label: string;
  unit: string;
  multiplier: number;
}[] = [
  { key: "pe_ratio", label: "P/E Ratio", unit: "x", multiplier: 1 },
  { key: "roe", label: "ROE (%)", unit: "%", multiplier: 100 },
  { key: "profit_margin", label: "Profit Margin (%)", unit: "%", multiplier: 100 },
  { key: "debt_to_equity", label: "Debt / Equity", unit: "x", multiplier: 1 },
];

export function RatioComparisonChart({
  primaryTicker,
  quotes,
  failedTickers,
}: RatioComparisonChartProps) {
  const [selectedMetric, setSelectedMetric] = useState<MetricKey>("pe_ratio");
  const activeOption =
    METRIC_OPTIONS.find((m) => m.key === selectedMetric) ?? METRIC_OPTIONS[0];

  const chartData = quotes.map((q) => {
    const raw = q[selectedMetric];
    const scaled =
      raw !== null && raw !== undefined
        ? Number((raw * activeOption.multiplier).toFixed(2))
        : 0;
    return {
      ticker: q.ticker,
      value: scaled,
      isPrimary: q.ticker.toUpperCase() === primaryTicker.toUpperCase(),
    };
  });

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 flex flex-col">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <h3 className="text-sm font-semibold text-white">
            Interactive Peer Ratio Comparison
          </h3>
          <p className="text-xs text-slate-400">
            Click a ratio below to compare {primaryTicker} against peers
          </p>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {METRIC_OPTIONS.map((opt) => (
            <button
              key={opt.key}
              type="button"
              onClick={() => setSelectedMetric(opt.key)}
              className={`px-2.5 py-1 rounded-md text-xs font-medium transition ${
                selectedMetric === opt.key
                  ? "bg-sky-500 text-slate-950 font-semibold"
                  : "bg-slate-800 text-slate-300 hover:bg-slate-700"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {failedTickers.length > 0 && (
        <p className="mb-3 text-xs text-amber-300 bg-amber-500/10 border border-amber-500/30 rounded-md px-3 py-1.5">
          Could not fetch peer data for: {failedTickers.join(", ")}
        </p>
      )}

      <div className="h-64 w-full">
        {chartData.length > 0 ? (
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis
                dataKey="ticker"
                tick={{ fill: "#cbd5e1", fontSize: 12 }}
              />
              <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} width={48} />
              <Tooltip
                formatter={(val) => [`${val ?? 0}${activeOption.unit}`, activeOption.label]}
                contentStyle={{
                  backgroundColor: "#0f172a",
                  borderColor: "#334155",
                  borderRadius: "8px",
                  fontSize: "12px",
                }}
              />
              <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                {chartData.map((entry) => (
                  <Cell
                    key={entry.ticker}
                    fill={entry.isPrimary ? "#38bdf8" : "#64748b"}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        ) : (
          <div className="h-full flex items-center justify-center text-sm text-slate-500">
            Add comma-separated peer tickers above to compare ratios.
          </div>
        )}
      </div>
    </div>
  );
}
