"use client";

import { useState, useSyncExternalStore } from "react";
import {
  Area,
  AreaChart,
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

interface MarketAndPeersChartProps {
  primaryQuote: MarketQuote;
  peerQuotes: MarketQuote[];
  failedTickers: string[];
}

type ChartMode = "pe_ratio" | "roe" | "profit_margin" | "debt_to_equity" | "price_3m";

const MODES: {
  id: ChartMode;
  label: string;
  unit: string;
  multiplier: number;
}[] = [
  { id: "pe_ratio", label: "P/E", unit: "x", multiplier: 1 },
  { id: "roe", label: "ROE", unit: "%", multiplier: 100 },
  { id: "profit_margin", label: "Margin", unit: "%", multiplier: 100 },
  { id: "debt_to_equity", label: "Debt/Eq", unit: "x", multiplier: 1 },
  { id: "price_3m", label: "3M Price", unit: "", multiplier: 1 },
];

const emptySubscribe = () => () => {};

export function MarketAndPeersChart({
  primaryQuote,
  peerQuotes,
  failedTickers,
}: MarketAndPeersChartProps) {
  const [mode, setMode] = useState<ChartMode>("pe_ratio");
  const mounted = useSyncExternalStore(
    emptySubscribe,
    () => true,
    () => false
  );
  const activeMode = MODES.find((m) => m.id === mode) ?? MODES[0];

  const barData = peerQuotes.map((q) => {
    const raw = mode === "price_3m" ? null : q[mode];
    const scaled =
      raw !== null && raw !== undefined
        ? Number((raw * activeMode.multiplier).toFixed(2))
        : 0;
    return {
      ticker: q.ticker.replace(".NS", ""),
      fullTicker: q.ticker,
      value: scaled,
      isPrimary: q.ticker.toUpperCase() === primaryQuote.ticker.toUpperCase(),
    };
  });

  return (
    <div className="rounded-lg border border-[#E5E7EB] bg-white p-5 flex flex-col justify-between">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
        <div className="flex items-center gap-3">
          <h3 className="text-[11px] font-semibold uppercase tracking-wider text-[#474647]/70">
            {mode === "price_3m"
              ? `Price History · ${primaryQuote.ticker}`
              : "Peer Ratio Comparison"}
          </h3>
          {mode !== "price_3m" && (
            <div className="hidden sm:flex items-center gap-2.5 text-[11px] text-[#474647]/70">
              <span className="inline-flex items-center gap-1">
                <span className="w-2 h-2 rounded-[2px] bg-[#2D7DD2]" />
                {primaryQuote.ticker.replace(".NS", "")}
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="w-2 h-2 rounded-[2px] bg-[#CFE2F7]" />
                Peers
              </span>
            </div>
          )}
        </div>

        {/* Clean segmented tabs */}
        <div className="inline-flex rounded-md border border-[#E5E7EB] bg-[#F7F8FA] p-0.5">
          {MODES.map((m) => (
            <button
              key={m.id}
              type="button"
              onClick={() => setMode(m.id)}
              className={`px-2 py-1 rounded text-[11px] font-medium transition ${
                mode === m.id
                  ? "bg-white text-[#474647] shadow-[0_1px_2px_rgba(0,0,0,0.05)]"
                  : "text-[#474647]/65 hover:text-[#474647]"
              }`}
            >
              {m.label}
            </button>
          ))}
        </div>
      </div>

      {failedTickers.length > 0 && mode !== "price_3m" && (
        <p className="mb-2 text-[11px] text-[#c24100] bg-[#F45D01]/10 border border-[#F45D01]/25 rounded px-2.5 py-1">
          Skipped unavailable tickers: {failedTickers.join(", ")}
        </p>
      )}

      <div className="h-56 w-full min-w-0">
        {!mounted ? (
          <div className="h-full flex items-center justify-center text-xs text-[#474647]/45">
            Loading chart...
          </div>
        ) : mode === "price_3m" ? (
          primaryQuote.history.length > 0 ? (
            <ResponsiveContainer width="100%" height="100%" minWidth={0} minHeight={200}>
              <AreaChart data={primaryQuote.history}>
                <defs>
                  <linearGradient id="northstarArea" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#2D7DD2" stopOpacity={0.22} />
                    <stop offset="95%" stopColor="#2D7DD2" stopOpacity={0.01} />
                  </linearGradient>
                </defs>
                <CartesianGrid
                  strokeDasharray="2 3"
                  vertical={false}
                  stroke="#E5E7EB"
                />
                <XAxis
                  dataKey="date"
                  tick={{ fill: "#6B7280", fontSize: 11 }}
                  axisLine={{ stroke: "#E5E7EB" }}
                  tickLine={false}
                  tickFormatter={(v: string) => v.slice(5)}
                  minTickGap={26}
                />
                <YAxis
                  domain={["auto", "auto"]}
                  tick={{ fill: "#6B7280", fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                  width={48}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#FFFFFF",
                    borderColor: "#E5E7EB",
                    borderRadius: "6px",
                    fontSize: "12px",
                    color: "#474647",
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="close"
                  stroke="#2D7DD2"
                  strokeWidth={2}
                  fill="url(#northstarArea)"
                />
              </AreaChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-full flex items-center justify-center text-xs text-[#474647]/50">
              No historical price bars available.
            </div>
          )
        ) : (
          <ResponsiveContainer width="100%" height="100%" minWidth={0} minHeight={200}>
            <BarChart data={barData} barCategoryGap="24%">
              <CartesianGrid
                strokeDasharray="2 3"
                vertical={false}
                stroke="#E5E7EB"
              />
              <XAxis
                dataKey="ticker"
                tick={{ fill: "#474647", fontSize: 11 }}
                axisLine={{ stroke: "#E5E7EB" }}
                tickLine={false}
              />
              <YAxis
                tick={{ fill: "#6B7280", fontSize: 11 }}
                axisLine={false}
                tickLine={false}
                width={42}
              />
              <Tooltip
                formatter={(val) => [`${val ?? 0}${activeMode.unit}`, activeMode.label]}
                contentStyle={{
                  backgroundColor: "#FFFFFF",
                  borderColor: "#E5E7EB",
                  borderRadius: "6px",
                  fontSize: "12px",
                  color: "#474647",
                }}
              />
              <Bar dataKey="value" radius={[3, 3, 0, 0]}>
                {barData.map((entry) => (
                  <Cell
                    key={entry.fullTicker}
                    fill={entry.isPrimary ? "#2D7DD2" : "#CFE2F7"}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  );
}
