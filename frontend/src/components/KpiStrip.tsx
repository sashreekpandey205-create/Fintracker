"use client";

import type { MarketQuote } from "@/types/financial";

interface KpiStripProps {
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

function formatCap(cap: number | null, currency: string): string {
  if (!cap) return "—";
  const symbol = currency === "INR" ? "₹" : "$";
  if (cap >= 1e12) return `${symbol}${(cap / 1e12).toFixed(2)}T`;
  if (cap >= 1e9) return `${symbol}${(cap / 1e9).toFixed(2)}B`;
  if (cap >= 1e6) return `${symbol}${(cap / 1e6).toFixed(1)}M`;
  return `${symbol}${cap.toLocaleString()}`;
}

export function KpiStrip({ quote }: KpiStripProps) {
  const change = quote.change_percent;
  const isUp = (change ?? 0) >= 0;

  const high = quote.fifty_two_week_high;
  const low = quote.fifty_two_week_low;
  const price = quote.current_price;
  const rangePct =
    high && low && price && high > low
      ? Math.min(100, Math.max(0, ((price - low) / (high - low)) * 100))
      : 50;

  const dte = quote.debt_to_equity;
  const roePct = quote.roe !== null ? quote.roe * 100 : null;

  return (
    <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 border border-[#E5E7EB] rounded-lg bg-white divide-y sm:divide-y-0 sm:divide-x divide-[#E5E7EB]">
      {/* Cell 1: Share Price + 52W Position */}
      <div className="p-4">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-[#474647]/60">
          Share Price
        </p>
        <div className="mt-1.5 flex items-baseline gap-2.5">
          <span className="text-2xl font-semibold tabular-nums text-[#474647]">
            {formatMoney(quote.current_price, quote.currency)}
          </span>
          {change !== null && (
            <span
              className="text-[11px] font-mono font-medium px-1.5 py-0.5 rounded"
              style={{
                backgroundColor: isUp ? "rgba(151, 204, 4, 0.16)" : "rgba(244, 93, 1, 0.14)",
                color: isUp ? "#4d6b00" : "#c24100",
              }}
            >
              {isUp ? "↗ +" : "↘ "}
              {change.toFixed(2)}%
            </span>
          )}
        </div>
        <div className="mt-2.5">
          <div className="h-1.5 w-full rounded-full bg-[#F3F4F6] overflow-hidden relative">
            <div
              className="h-full rounded-full bg-[#2D7DD2]"
              style={{ width: `${rangePct}%` }}
            />
          </div>
          <p className="mt-1.5 text-[11px] text-[#474647]/65 tabular-nums">
            52W: {formatMoney(low, quote.currency)} – {formatMoney(high, quote.currency)}
          </p>
        </div>
      </div>

      {/* Cell 2: Market Cap & Valuation */}
      <div className="p-4">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-[#474647]/60">
          Valuation (P/E TTM)
        </p>
        <div className="mt-1.5 flex items-baseline gap-2.5">
          <span className="text-2xl font-semibold tabular-nums text-[#474647]">
            {quote.pe_ratio !== null ? `${quote.pe_ratio.toFixed(1)}x` : "—"}
          </span>
          {quote.forward_pe !== null && (
            <span className="text-xs font-mono text-[#474647]/60">
              Fwd {quote.forward_pe.toFixed(1)}x
            </span>
          )}
        </div>
        <p className="mt-3 text-[11px] text-[#474647]/70 tabular-nums">
          Market Cap:{" "}
          <span className="font-medium text-[#474647]">
            {formatCap(quote.market_cap, quote.currency)}
          </span>
        </p>
      </div>

      {/* Cell 3: Return on Equity */}
      <div className="p-4">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-[#474647]/60">
          Return on Equity
        </p>
        <div className="mt-1.5 flex items-baseline gap-2.5">
          <span className="text-2xl font-semibold tabular-nums text-[#474647]">
            {roePct !== null ? `${roePct.toFixed(1)}%` : "—"}
          </span>
          {roePct !== null && (
            <span
              className="text-[11px] font-mono font-medium px-1.5 py-0.5 rounded"
              style={{
                backgroundColor:
                  roePct >= 15 ? "rgba(151, 204, 4, 0.16)" : "rgba(238, 185, 2, 0.2)",
                color: roePct >= 15 ? "#4d6b00" : "#856400",
              }}
            >
              {roePct >= 15 ? "Above 15%" : "Moderate"}
            </span>
          )}
        </div>
        <p className="mt-3 text-[11px] text-[#474647]/70 tabular-nums">
          Profit Margin:{" "}
          <span className="font-medium text-[#474647]">
            {quote.profit_margin !== null
              ? `${(quote.profit_margin * 100).toFixed(1)}%`
              : "—"}
          </span>
        </p>
      </div>

      {/* Cell 4: Leverage (Debt / Equity) */}
      <div className="p-4">
        <p className="text-[11px] font-semibold uppercase tracking-wider text-[#474647]/60">
          Debt / Equity
        </p>
        <div className="mt-1.5 flex items-baseline gap-2.5">
          <span className="text-2xl font-semibold tabular-nums text-[#474647]">
            {dte !== null ? `${dte.toFixed(2)}x` : "—"}
          </span>
          {dte !== null && (
            <span
              className="text-[11px] font-mono font-medium px-1.5 py-0.5 rounded"
              style={{
                backgroundColor:
                  dte > 1.8
                    ? "rgba(244, 93, 1, 0.14)"
                    : dte > 1.0
                    ? "rgba(238, 185, 2, 0.2)"
                    : "rgba(151, 204, 4, 0.16)",
                color: dte > 1.8 ? "#c24100" : dte > 1.0 ? "#856400" : "#4d6b00",
              }}
            >
              {dte > 1.8 ? "High" : dte > 1.0 ? "Watch" : "Healthy"}
            </span>
          )}
        </div>
        <p className="mt-3 text-[11px] text-[#474647]/70 tabular-nums">
          Price / Book:{" "}
          <span className="font-medium text-[#474647]">
            {quote.price_to_book !== null ? `${quote.price_to_book.toFixed(2)}x` : "—"}
          </span>
        </p>
      </div>
    </section>
  );
}
