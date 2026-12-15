"use client";

import {
  AlertTriangle,
  BarChart3,
  BookOpen,
  FileText,
  LayoutGrid,
  Search,
} from "lucide-react";
import type { HealthStatus, MarketType } from "@/types/financial";

export type NavSection = "overview" | "ratios" | "anomalies" | "memo";

interface SidebarProps {
  market: MarketType;
  activeTicker: string;
  activeSection: NavSection;
  onSelectSection: (section: NavSection) => void;
  onSelectMarket: (market: MarketType) => void;
  onQuickSelectTicker: (ticker: string, market: MarketType) => void;
  searchQuery: string;
  onSearchChange: (value: string) => void;
  onSearchSubmit: () => void;
  health: HealthStatus | null;
  backendOffline: boolean;
}

const WATCHLIST: { ticker: string; name: string; market: MarketType; tag: string }[] = [
  { ticker: "AAPL", name: "Apple Inc.", market: "SEC", tag: "10-K" },
  { ticker: "MSFT", name: "Microsoft", market: "SEC", tag: "10-Q" },
  { ticker: "NVDA", name: "NVIDIA", market: "SEC", tag: "10-Q" },
  { ticker: "TCS.NS", name: "TCS Ltd", market: "NSE", tag: "NSE" },
  { ticker: "RELIANCE.NS", name: "Reliance Ind.", market: "NSE", tag: "NSE" },
  { ticker: "INFY.NS", name: "Infosys", market: "NSE", tag: "NSE" },
];

const NAV_ITEMS: { id: NavSection; label: string; icon: typeof LayoutGrid }[] = [
  { id: "overview", label: "Overview", icon: LayoutGrid },
  { id: "ratios", label: "Peer & Ratios", icon: BarChart3 },
  { id: "anomalies", label: "Anomalies", icon: AlertTriangle },
  { id: "memo", label: "Investment Memo", icon: FileText },
];

export function Sidebar({
  market,
  activeTicker,
  activeSection,
  onSelectSection,
  onSelectMarket,
  onQuickSelectTicker,
  searchQuery,
  onSearchChange,
  onSearchSubmit,
  health,
  backendOffline,
}: SidebarProps) {
  return (
    <aside className="w-full lg:w-60 shrink-0 bg-[#F7F8FA] border-b lg:border-b-0 lg:border-r border-[#E5E7EB] flex flex-col justify-between">
      <div className="p-3.5 space-y-5">
        {/* Workspace Title */}
        <div className="flex items-center justify-between px-1.5 pt-0.5">
          <div className="flex items-center gap-2">
            <span className="w-6 h-6 rounded bg-[#2D7DD2] text-white text-xs font-bold flex items-center justify-center">
              F
            </span>
            <span className="text-sm font-semibold text-[#474647] tracking-tight">
              FinDiligence
            </span>
          </div>
          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded border border-[#E5E7EB] bg-white text-[#474647]/70">
            v0.1
          </span>
        </div>

        {/* Search Ticker */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            onSearchSubmit();
          }}
          className="relative"
        >
          <Search className="w-3.5 h-3.5 text-[#474647]/50 absolute left-2.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Jump to ticker..."
            className="w-full pl-8 pr-3 py-1.5 text-xs bg-white border border-[#E5E7EB] rounded-md text-[#474647] placeholder:text-[#474647]/45 focus:outline-none focus:border-[#2D7DD2]"
          />
        </form>

        {/* Primary Nav */}
        <nav className="space-y-0.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectSection(item.id)}
                className={`w-full flex items-center gap-2.5 px-2.5 py-1.5 rounded-md text-xs font-medium transition ${
                  isActive
                    ? "bg-white text-[#474647] shadow-[0_1px_2px_rgba(0,0,0,0.04)] border border-[#E5E7EB]"
                    : "text-[#474647]/75 hover:bg-white/60 hover:text-[#474647]"
                }`}
              >
                <Icon
                  className={`w-3.5 h-3.5 ${
                    isActive ? "text-[#2D7DD2]" : "text-[#474647]/55"
                  }`}
                />
                {item.label}
              </button>
            );
          })}
        </nav>

        {/* Exchanges / Markets */}
        <div className="pt-1">
          <p className="px-2.5 text-[10px] font-semibold uppercase tracking-wider text-[#474647]/50 mb-1.5">
            Markets
          </p>
          <div className="space-y-0.5">
            <button
              type="button"
              onClick={() => onSelectMarket("SEC")}
              className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-md text-xs transition ${
                market === "SEC"
                  ? "bg-white font-medium text-[#474647] border border-[#E5E7EB]"
                  : "text-[#474647]/75 hover:bg-white/60"
              }`}
            >
              <span className="flex items-center gap-2">
                <span className="w-2 h-2 rounded-[2px] bg-[#2D7DD2]" />
                US Equities (SEC)
              </span>
              <span className="text-[10px] font-mono text-[#474647]/50">USD</span>
            </button>

            <button
              type="button"
              onClick={() => onSelectMarket("NSE")}
              className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-md text-xs transition ${
                market === "NSE"
                  ? "bg-white font-medium text-[#474647] border border-[#E5E7EB]"
                  : "text-[#474647]/75 hover:bg-white/60"
              }`}
            >
              <span className="flex items-center gap-2">
                <span className="w-2 h-2 rounded-[2px] bg-[#97CC04]" />
                India Equities (NSE)
              </span>
              <span className="text-[10px] font-mono text-[#474647]/50">INR</span>
            </button>
          </div>
        </div>

        {/* Watchlist */}
        <div className="pt-1 hidden lg:block">
          <p className="px-2.5 text-[10px] font-semibold uppercase tracking-wider text-[#474647]/50 mb-1.5">
            Watchlist
          </p>
          <div className="space-y-0.5">
            {WATCHLIST.map((item) => {
              const selected =
                activeTicker.toUpperCase() === item.ticker.toUpperCase();
              return (
                <button
                  key={item.ticker}
                  type="button"
                  onClick={() => onQuickSelectTicker(item.ticker, item.market)}
                  className={`w-full flex items-center justify-between px-2.5 py-1.5 rounded-md text-xs transition ${
                    selected
                      ? "bg-white font-medium text-[#474647] border border-[#E5E7EB]"
                      : "text-[#474647]/80 hover:bg-white/60"
                  }`}
                >
                  <span className="flex items-center gap-2 truncate">
                    <span
                      className="w-1.5 h-1.5 rounded-full shrink-0"
                      style={{
                        backgroundColor:
                          item.market === "SEC" ? "#2D7DD2" : "#97CC04",
                      }}
                    />
                    <span className="truncate">{item.name}</span>
                  </span>
                  <span className="text-[10px] font-mono text-[#474647]/55 ml-2">
                    {item.ticker.replace(".NS", "")}
                  </span>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Footer Status */}
      <div className="px-4 py-3 border-t border-[#E5E7EB] flex items-center justify-between text-[11px]">
        <span className="flex items-center gap-1.5 text-[#474647]/75">
          <BookOpen className="w-3 h-3 text-[#474647]/50" />
          Engine
        </span>
        {backendOffline ? (
          <span className="font-mono text-[#F45D01] font-medium">Offline</span>
        ) : health ? (
          <span className="font-mono text-[#474647] flex items-center gap-1.5">
            <span className="w-1.5 h-1.5 rounded-full bg-[#97CC04]" />
            {health.ai_engine_mode}
          </span>
        ) : (
          <span className="font-mono text-[#474647]/50">...</span>
        )}
      </div>
    </aside>
  );
}
