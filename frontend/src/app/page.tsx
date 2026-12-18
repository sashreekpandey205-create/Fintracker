"use client";

import { useEffect, useRef, useState } from "react";
import { FileUp, Loader2, Play, RotateCw, X } from "lucide-react";
import { AnomaliesTable } from "@/components/AnomaliesTable";
import { FilingRatiosPanel } from "@/components/FilingRatiosPanel";
import { KpiStrip } from "@/components/KpiStrip";
import { MarketAndPeersChart } from "@/components/MarketAndPeersChart";
import { MemoFeed } from "@/components/MemoFeed";
import { Sidebar, type NavSection } from "@/components/Sidebar";
import {
  cancelAnalysisJob,
  fetchAnalysisStatus,
  fetchComparison,
  fetchHealth,
  fetchQuote,
  startAnalysisJob,
  uploadFilingPdf,
} from "@/lib/api";
import type {
  AnalysisJobStatus,
  AnalysisResult,
  ComparisonResponse,
  FilingDocument,
  HealthStatus,
  MarketQuote,
  MarketType,
} from "@/types/financial";

const DEFAULTS: Record<MarketType, { ticker: string; peers: string }> = {
  SEC: { ticker: "AAPL", peers: "MSFT,GOOGL" },
  NSE: { ticker: "TCS.NS", peers: "INFY.NS,WIPRO.NS" },
};

export default function DashboardPage() {
  const [market, setMarket] = useState<MarketType>("SEC");
  const [ticker, setTicker] = useState<string>(DEFAULTS.SEC.ticker);
  const [peersInput, setPeersInput] = useState<string>(DEFAULTS.SEC.peers);
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [activeSection, setActiveSection] = useState<NavSection>("overview");

  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [backendOffline, setBackendOffline] = useState<boolean>(false);

  const [quote, setQuote] = useState<MarketQuote | null>(null);
  const [comparison, setComparison] = useState<ComparisonResponse | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null);

  const [uploadedFiling, setUploadedFiling] = useState<FilingDocument | null>(null);
  const [uploadingPdf, setUploadingPdf] = useState<boolean>(false);

  const [job, setJob] = useState<AnalysisJobStatus | null>(null);
  const [isRunning, setIsRunning] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const pollTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);
  const activeJobIdRef = useRef<string | null>(null);
  const requestSeqRef = useRef<number>(0);

  const ratiosRef = useRef<HTMLDivElement | null>(null);
  const anomaliesRef = useRef<HTMLDivElement | null>(null);

  function cancelActiveRequests() {
    requestSeqRef.current += 1;
    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    if (activeJobIdRef.current) {
      void cancelAnalysisJob(activeJobIdRef.current);
      activeJobIdRef.current = null;
    }
  }

  useEffect(() => {
    fetchHealth()
      .then((h) => {
        setHealth(h);
        setBackendOffline(false);
      })
      .catch(() => {
        setBackendOffline(true);
      });

    return () => {
      cancelActiveRequests();
    };
  }, []);

  function handleSelectSection(section: NavSection) {
    setActiveSection(section);
    if (section === "ratios") {
      ratiosRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    } else if (section === "anomalies" || section === "memo") {
      anomaliesRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  function handleMarketSwitch(nextMarket: MarketType) {
    cancelActiveRequests();
    setMarket(nextMarket);
    setTicker(DEFAULTS[nextMarket].ticker);
    setPeersInput(DEFAULTS[nextMarket].peers);
    setUploadedFiling(null);
    setQuote(null);
    setComparison(null);
    setAnalysis(null);
    setJob(null);
    setErrorMsg(null);
    setIsRunning(false);
  }

  async function runForTicker(
    targetTicker: string,
    targetMarket: MarketType,
    targetPeers: string,
    overrideUploadedFiling?: FilingDocument | null
  ) {
    const primary = targetTicker.trim().toUpperCase();
    if (!primary) {
      setErrorMsg("Enter a ticker symbol first.");
      return;
    }

    cancelActiveRequests();
    const reqId = requestSeqRef.current;
    const controller = new AbortController();
    abortControllerRef.current = controller;

    const filingToUse =
      overrideUploadedFiling !== undefined ? overrideUploadedFiling : uploadedFiling;

    setIsRunning(true);
    setErrorMsg(null);
    setQuote(null);
    setComparison(null);
    setAnalysis(null);
    setJob(null);

    const peerList = targetPeers
      .split(",")
      .map((s) => s.trim().toUpperCase())
      .filter((s) => s.length > 0 && s !== primary);
    const compareList = [primary, ...peerList];

    try {
      const [quoteRes, compareRes, startedJob] = await Promise.all([
        fetchQuote(primary, targetMarket, controller.signal),
        fetchComparison(compareList, targetMarket, controller.signal),
        startAnalysisJob(
          {
            ticker: primary,
            market: targetMarket,
            filing_text: filingToUse?.text_with_pages,
            filing_period: filingToUse
              ? `${filingToUse.form_type} (${filingToUse.total_pages}p)`
              : undefined,
          },
          controller.signal
        ),
      ]);

      if (requestSeqRef.current !== reqId) {
        void cancelAnalysisJob(startedJob.job_id);
        return;
      }

      activeJobIdRef.current = startedJob.job_id;
      setQuote(quoteRes);
      setComparison(compareRes);
      setJob(startedJob);
      setBackendOffline(false);

      pollTimerRef.current = setInterval(async () => {
        if (requestSeqRef.current !== reqId) return;
        try {
          const latest = await fetchAnalysisStatus(startedJob.job_id, controller.signal);
          if (requestSeqRef.current !== reqId) return;
          setJob(latest);

          if (latest.status === "completed") {
            if (pollTimerRef.current) {
              clearInterval(pollTimerRef.current);
              pollTimerRef.current = null;
            }
            activeJobIdRef.current = null;
            setAnalysis(latest.result);
            setIsRunning(false);
          } else if (latest.status === "cancelled") {
            if (pollTimerRef.current) {
              clearInterval(pollTimerRef.current);
              pollTimerRef.current = null;
            }
            activeJobIdRef.current = null;
            setIsRunning(false);
          } else if (latest.status === "failed") {
            if (pollTimerRef.current) {
              clearInterval(pollTimerRef.current);
              pollTimerRef.current = null;
            }
            activeJobIdRef.current = null;
            setErrorMsg(latest.error || "Analysis job failed.");
            setIsRunning(false);
          }
        } catch (pollErr) {
          if (pollErr instanceof DOMException && pollErr.name === "AbortError") return;
          if (requestSeqRef.current !== reqId) return;
          if (pollTimerRef.current) {
            clearInterval(pollTimerRef.current);
            pollTimerRef.current = null;
          }
          activeJobIdRef.current = null;
          setErrorMsg(
            pollErr instanceof Error ? pollErr.message : "Lost connection while polling."
          );
          setIsRunning(false);
        }
      }, 900);
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") return;
      if (requestSeqRef.current !== reqId) return;
      setErrorMsg(
        err instanceof Error
          ? err.message
          : "Could not reach FastAPI backend. Start uvicorn on port 8000."
      );
      setIsRunning(false);
    }
  }

  function handleQuickSelectTicker(nextTicker: string, nextMarket: MarketType) {
    setMarket(nextMarket);
    setTicker(nextTicker);
    const nextPeers = DEFAULTS[nextMarket].peers;
    setPeersInput(nextPeers);
    setUploadedFiling(null);
    void runForTicker(nextTicker, nextMarket, nextPeers, null);
  }

  function handleSidebarSearch() {
    const cleaned = searchQuery.trim().toUpperCase();
    if (!cleaned) return;
    const inferredMarket: MarketType =
      cleaned.endsWith(".NS") || cleaned.endsWith(".BO") ? "NSE" : market;
    setMarket(inferredMarket);
    setTicker(cleaned);
    setSearchQuery("");
    setUploadedFiling(null);
    void runForTicker(cleaned, inferredMarket, peersInput, null);
  }

  async function handlePdfUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;

    setUploadingPdf(true);
    setErrorMsg(null);
    try {
      const doc = await uploadFilingPdf(file, ticker.trim() || "CUSTOM", market);
      setUploadedFiling(doc);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "PDF upload failed.");
    } finally {
      setUploadingPdf(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-[#FFFFFF]">
      <Sidebar
        market={market}
        activeTicker={ticker}
        activeSection={activeSection}
        onSelectSection={handleSelectSection}
        onSelectMarket={handleMarketSwitch}
        onQuickSelectTicker={handleQuickSelectTicker}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        onSearchSubmit={handleSidebarSearch}
        health={health}
        backendOffline={backendOffline}
      />

      <div className="flex-1 min-w-0 flex flex-col">
        {/* Top Breadcrumb Bar (Northstar style) */}
        <header className="h-13 border-b border-[#E5E7EB] px-5 sm:px-7 flex flex-wrap items-center justify-between gap-3 bg-white">
          <div className="flex items-center gap-2 text-xs">
            <span className="text-[#474647]/60">
              {market === "SEC" ? "SEC Equities" : "NSE Equities"}
            </span>
            <span className="text-[#474647]/35">/</span>
            <span className="font-medium text-[#474647]">
              {quote ? quote.ticker : ticker || "Overview"}
            </span>
          </div>

          <div className="flex items-center gap-2">
            {/* Compact Market Toggle */}
            <div className="inline-flex rounded-md border border-[#E5E7EB] bg-[#F7F8FA] p-0.5 text-xs">
              {(["SEC", "NSE"] as MarketType[]).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => handleMarketSwitch(m)}
                  className={`px-2.5 py-1 rounded text-[11px] font-medium transition ${
                    market === m
                      ? "bg-white text-[#474647] shadow-[0_1px_2px_rgba(0,0,0,0.05)]"
                      : "text-[#474647]/65 hover:text-[#474647]"
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>

            <input
              ref={fileInputRef}
              type="file"
              accept="application/pdf,.pdf"
              onChange={handlePdfUpload}
              className="hidden"
            />
            <button
              type="button"
              disabled={uploadingPdf}
              onClick={() => fileInputRef.current?.click()}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#E5E7EB] bg-white hover:bg-[#F7F8FA] px-2.5 py-1.5 text-xs font-medium text-[#474647] transition disabled:opacity-50"
            >
              {uploadingPdf ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <FileUp className="w-3.5 h-3.5 text-[#474647]/70" />
              )}
              {uploadedFiling ? "Replace PDF" : "Upload PDF"}
            </button>

            <button
              type="button"
              disabled={isRunning}
              onClick={() => void runForTicker(ticker, market, peersInput)}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#2D7DD2] hover:bg-[#246bb7] px-3 py-1.5 text-xs font-medium text-white transition disabled:opacity-60"
            >
              {isRunning ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Play className="w-3 h-3 fill-current" />
              )}
              {isRunning ? "Running" : "Run Analysis"}
            </button>
          </div>
        </header>

        {/* Main Workspace Canvas */}
        <main className="flex-1 px-5 sm:px-7 py-5 space-y-5 max-w-[1400px] w-full">
          {/* Title & Inline Controls Row */}
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-xs text-[#474647]/65">
                {quote ? `${quote.sector || "Equity Research"} · ${quote.company_name}` : "Financial Due Diligence"}
              </p>
              <div className="mt-0.5 flex flex-wrap items-center gap-3">
                <h1 className="text-xl font-semibold text-[#474647] tracking-tight">
                  {analysis
                    ? `${analysis.ticker} · ${analysis.filing_period}`
                    : `${ticker.toUpperCase() || "Select Ticker"} · ${market} Research`}
                </h1>
                {job && (
                  <span className="inline-flex items-center gap-1.5 text-xs text-[#474647]/65">
                    <RotateCw
                      className={`w-3 h-3 ${isRunning ? "animate-spin text-[#2D7DD2]" : ""}`}
                    />
                    {job.message}
                  </span>
                )}
              </div>
            </div>

            {/* Inline Ticker & Peers Form */}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void runForTicker(ticker, market, peersInput);
              }}
              className="flex flex-wrap items-center gap-2"
            >
              <input
                type="text"
                value={ticker}
                onChange={(e) => setTicker(e.target.value)}
                aria-label="Primary ticker"
                placeholder={market === "SEC" ? "AAPL" : "TCS.NS"}
                className="w-28 rounded-md border border-[#E5E7EB] bg-[#F7F8FA] px-2.5 py-1.5 text-xs font-mono text-[#474647] focus:bg-white focus:border-[#2D7DD2] focus:outline-none"
              />
              <input
                type="text"
                value={peersInput}
                onChange={(e) => setPeersInput(e.target.value)}
                aria-label="Peer tickers"
                placeholder="Peers: MSFT,GOOGL"
                className="w-44 rounded-md border border-[#E5E7EB] bg-[#F7F8FA] px-2.5 py-1.5 text-xs font-mono text-[#474647] focus:bg-white focus:border-[#2D7DD2] focus:outline-none"
              />
              <button
                type="submit"
                disabled={isRunning}
                className="rounded-md border border-[#E5E7EB] bg-white hover:bg-[#F7F8FA] px-2.5 py-1.5 text-xs font-medium text-[#474647] transition"
              >
                Compare
              </button>
            </form>
          </div>

          {/* Subtle Uploaded PDF Pill */}
          {uploadedFiling && (
            <div className="flex items-center justify-between rounded-md border border-[#2D7DD2]/30 bg-[#2D7DD2]/5 px-3 py-2 text-xs text-[#474647]">
              <span>
                Attached PDF: <strong className="font-mono">{uploadedFiling.ticker}</strong> (
                {uploadedFiling.total_pages} pages tagged for citation)
              </span>
              <button
                type="button"
                onClick={() => setUploadedFiling(null)}
                className="text-[#474647]/60 hover:text-[#474647]"
                aria-label="Remove uploaded PDF"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          )}

          {/* Slim Progress Track while Running */}
          {isRunning && job && (
            <div className="h-1 w-full rounded-full bg-[#F3F4F6] overflow-hidden">
              <div
                className="h-full bg-[#2D7DD2] transition-all duration-300"
                style={{ width: `${job.progress}%` }}
              />
            </div>
          )}

          {/* Backend Offline Notice */}
          {backendOffline && (
            <div className="rounded-md border border-[#EEB902]/50 bg-[#EEB902]/10 px-4 py-3 text-xs text-[#474647] flex flex-wrap items-center justify-between gap-2">
              <span>FastAPI backend is offline. Start it locally to fetch live quotes and run filings:</span>
              <code className="font-mono text-[11px] bg-white px-2 py-1 rounded border border-[#E5E7EB]">
                backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload
              </code>
            </div>
          )}

          {/* Error Notice */}
          {errorMsg && (
            <div className="rounded-md border border-[#F45D01]/35 bg-[#F45D01]/8 px-4 py-3 text-xs text-[#c24100]">
              {errorMsg}
            </div>
          )}

          {/* Empty State before First Run */}
          {!quote && !isRunning && (
            <div className="rounded-lg border border-dashed border-[#E5E7EB] bg-[#F7F8FA] p-10 text-center space-y-2">
              <p className="text-sm font-medium text-[#474647]">
                Select a company from the watchlist or click Run Analysis
              </p>
              <p className="text-xs text-[#474647]/65 max-w-lg mx-auto">
                Fetches live market metrics via yfinance, parses SEC EDGAR or NSE filings with page
                citations, compares peer valuation multiples, and runs the 3-agent due diligence flow.
              </p>
            </div>
          )}

          {/* Row 1: 4-Column Hairline KPI Strip */}
          {quote && <KpiStrip quote={quote} />}

          {/* Row 2: Extracted Ratios (Left) + Peer Comparison & Price Chart (Right) */}
          {(analysis || (quote && comparison)) && (
            <div ref={ratiosRef} className="grid grid-cols-1 lg:grid-cols-12 gap-5">
              <div className="lg:col-span-5">
                {analysis ? (
                  <FilingRatiosPanel
                    ratios={analysis.ratios}
                    filingPeriod={analysis.filing_period}
                  />
                ) : (
                  <div className="h-full rounded-lg border border-[#E5E7EB] bg-white p-5 flex items-center justify-center text-xs text-[#474647]/60">
                    Waiting for Agent 1 ratio extraction...
                  </div>
                )}
              </div>

              <div className="lg:col-span-7">
                {quote && comparison && (
                  <MarketAndPeersChart
                    primaryQuote={quote}
                    peerQuotes={comparison.quotes}
                    failedTickers={comparison.failed_tickers}
                  />
                )}
              </div>
            </div>
          )}

          {/* Row 3: Anomalies / Peers Table (Left) + Investment Memo Feed (Right) */}
          {analysis && (
            <div ref={anomaliesRef} className="grid grid-cols-1 lg:grid-cols-12 gap-5">
              <div className="lg:col-span-7">
                <AnomaliesTable
                  anomalies={analysis.anomalies}
                  peerQuotes={comparison?.quotes ?? (quote ? [quote] : [])}
                />
              </div>
              <div className="lg:col-span-5">
                <MemoFeed
                  memo={analysis.investment_memo}
                  verification={analysis.verification}
                  engineMode={analysis.engine_mode}
                />
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
