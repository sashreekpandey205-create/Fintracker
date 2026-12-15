"use client";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { TrendingDown, TrendingUp } from "lucide-react";
import type { MarketQuote } from "@/types/financial";

interface MarketOverviewProps {
  quote: MarketQuote;
}

function formatMoney(value: number | null, currency: string): string {
  if (value === null || value === undefined) return "—";
  const symbol = currency === "INR" ? "₹" : "$";
  return `${symbol}${value.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

function formatMarketCap(cap: number | null, currency: string): string {
  if (!cap) return "—";
  const symbol = currency === "INR" ? "₹" : "$";
  if (cap >= 1e12) return `${symbol}${(cap / 1e12).toFixed(2)}T`;
  if (cap >= 1e9) return `${symbol}${(cap / 1e9).toFixed(2)}B`;
  if (cap >= 1e6) return `${symbol}${(cap / 1e6).toFixed(1)}M`;
  return `${symbol}${cap.toLocaleString()}`;
}

export function MarketOverview({ quote }: MarketOverviewProps) {
  const isPositive = (quote.change_percent ?? 0) >= 0;

  return (
    <section className="grid grid-cols-1 lg:grid-cols-3 gap-5">
      {/* Left: Live Valuation Snapshot */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 flex flex-col justify-between">
        <div>
          <div className="flex items-start justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-mono uppercase tracking-wider px-2 py-0.5 rounded bg-sky-500/15 text-sky-300 border border-sky-500/30">
                  {quote.market}
                </span>
                <span className="text-xs font-mono text-slate-400">
                  {quote.sector || "Equities"}
                </span>
              </div>
              <h2 className="mt-2 text-xl font-semibold text-white">
                {quote.company_name}
              </h2>
              <p className="text-xs font-mono text-slate-400">{quote.ticker}</p>
            </div>

            {quote.change_percent !== null && (
              <span
                className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-mono font-medium ${
                  isPositive
                    ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                    : "bg-rose-500/15 text-rose-300 border border-rose-500/30"
                }`}
              >
                {isPositive ? (
                  <TrendingUp className="w-3.5 h-3.5" />
                ) : (
                  <TrendingDown className="w-3.5 h-3.5" />
                )}
                {isPositive ? "+" : ""}
                {quote.change_percent.toFixed(2)}%
              </span>
            )}
          </div>

          <div className="mt-5">
            <div className="text-3xl font-bold font-mono tracking-tight text-white">
              {formatMoney(quote.current_price, quote.currency)}
            </div>
            <p className="text-xs text-slate-400 mt-1 font-mono">
              52W Range: {formatMoney(quote.fifty_two_week_low, quote.currency)} –{" "}
              {formatMoney(quote.fifty_two_week_high, quote.currency)}
            </p>
          </div>
        </div>

        <div className="mt-6 grid grid-cols-2 gap-3 pt-4 border-t border-slate-800/80">
          <div>
            <p className="text-[11px] uppercase tracking-wider text-slate-400">
              Market Cap
            </p>
            <p className="text-sm font-mono font-semibold text-slate-100 mt-0.5">
              {formatMarketCap(quote.market_cap, quote.currency)}
            </p>
          </div>
          <div>
            <p className="text-[11px] uppercase tracking-wider text-slate-400">
              P/E (TTM)
            </p>
            <p className="text-sm font-mono font-semibold text-slate-100 mt-0.5">
              {quote.pe_ratio !== null ? `${quote.pe_ratio.toFixed(2)}x` : "—"}
            </p>
          </div>
          <div>
            <p className="text-[11px] uppercase tracking-wider text-slate-400">
              ROE
            </p>
            <p className="text-sm font-mono font-semibold text-slate-100 mt-0.5">
              {quote.roe !== null ? `${(quote.roe * 100).toFixed(1)}%` : "—"}
            </p>
          </div>
          <div>
            <p className="text-[11px] uppercase tracking-wider text-slate-400">
              Debt / Equity
            </p>
            <p className="text-sm font-mono font-semibold text-slate-100 mt-0.5">
              {quote.debt_to_equity !== null
                ? `${quote.debt_to_equity.toFixed(2)}x`
                : "—"}
            </p>
          </div>
        </div>
      </div>

      {/* Right: 3-Month Price Action Chart */}
      <div className="lg:col-span-2 rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-sm font-semibold text-white">
              3-Month Price Trend ({quote.ticker})
            </h3>
            <p className="text-xs text-slate-400">
              Live daily closing series ingested via yfinance
            </p>
          </div>
          <span className="text-xs font-mono text-slate-400">
            {quote.history.length} trading days
          </span>
        </div>

        <div className="h-60 w-full">
          {quote.history.length > 0 ? (
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={quote.history}>
                <defs>
                  <linearGradient id="priceGradient" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#38bdf8" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis
                  dataKey="date"
                  tick={{ fill: "#94a3b8", fontSize: 11 }}
                  tickFormatter={(v: string) => v.slice(5)}
                  minTickGap={24}
                />
                <YAxis
                  domain={["auto", "auto"]}
                  tick={{ fill: "#94a3b8", fontSize: 11 }}
                  width={56}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "#334155",
                    borderRadius: "8px",
                    fontSize: "12px",
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="close"
                  stroke="#38bdf8"
                  strokeWidth={2}
                  fill="url(#priceGradient)"
                />
              </AreaChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-full flex items-center justify-center text-sm text-slate-500">
              No historical price bars returned.
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
