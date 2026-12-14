"use client";

import { useEffect, useRef, useState } from "react";
import {
  Activity,
  Building2,
  FileUp,
  Loader2,
  Play,
  Sparkles,
  X,
} from "lucide-react";
import { AnomaliesAndMemo } from "@/components/AnomaliesAndMemo";
import { FilingRatiosTable } from "@/components/FilingRatiosTable";
import { MarketOverview } from "@/components/MarketOverview";
import { RatioComparisonChart } from "@/components/RatioComparisonChart";
import {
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

const PRESETS: Record<MarketType, { ticker: string; peers: string; chips: string[] }> = {
  SEC: {
    ticker: "AAPL",
    peers: "MSFT,GOOGL",
    chips: ["AAPL", "MSFT", "NVDA", "AMZN"],
  },
  NSE: {
    ticker: "TCS.NS",
    peers: "INFY.NS,WIPRO.NS",
    chips: ["TCS.NS", "RELIANCE.NS", "INFY.NS", "HDFCBANK.NS"],
  },
};

export default function DashboardPage() {
  const [market, setMarket] = useState<MarketType>("SEC");
  const [ticker, setTicker] = useState<string>(PRESETS.SEC.ticker);
  const [peersInput, setPeersInput] = useState<string>(PRESETS.SEC.peers);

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
      if (pollTimerRef.current) clearInterval(pollTimerRef.current);
    };
  }, []);

  function handleMarketSwitch(nextMarket: MarketType) {
    setMarket(nextMarket);
    setTicker(PRESETS[nextMarket].ticker);
    setPeersInput(PRESETS[nextMarket].peers);
    setUploadedFiling(null);
    setErrorMsg(null);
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

  async function handleRunAnalysis(e?: React.FormEvent) {
    if (e) e.preventDefault();
    const primary = ticker.trim().toUpperCase();
    if (!primary) {
      setErrorMsg("Enter a ticker symbol first.");
      return;
    }

    if (pollTimerRef.current) clearInterval(pollTimerRef.current);

    setIsRunning(true);
    setErrorMsg(null);
    setAnalysis(null);

    const peerList = peersInput
      .split(",")
      .map((s) => s.trim().toUpperCase())
      .filter((s) => s.length > 0 && s !== primary);
    const compareList = [primary, ...peerList];

    try {
      const [quoteRes, compareRes, startedJob] = await Promise.all([
        fetchQuote(primary, market),
        fetchComparison(compareList, market),
        startAnalysisJob({
          ticker: primary,
          market,
          filing_text: uploadedFiling?.text_with_pages,
          filing_period: uploadedFiling
            ? `${uploadedFiling.form_type} (${uploadedFiling.total_pages}p)`
            : undefined,
        }),
      ]);

      setQuote(quoteRes);
      setComparison(compareRes);
      setJob(startedJob);
      setBackendOffline(false);

      pollTimerRef.current = setInterval(async () => {
        try {
          const latest = await fetchAnalysisStatus(startedJob.job_id);
          setJob(latest);

          if (latest.status === "completed") {
            if (pollTimerRef.current) clearInterval(pollTimerRef.current);
            setAnalysis(latest.result);
            setIsRunning(false);
          } else if (latest.status === "failed") {
            if (pollTimerRef.current) clearInterval(pollTimerRef.current);
            setErrorMsg(latest.error || "Analysis job failed.");
            setIsRunning(false);
          }
        } catch (pollErr) {
          if (pollTimerRef.current) clearInterval(pollTimerRef.current);
          setErrorMsg(
            pollErr instanceof Error ? pollErr.message : "Lost connection while polling."
          );
          setIsRunning(false);
        }
      }, 900);
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? err.message
          : "Could not reach FastAPI backend. Check that uvicorn is running."
      );
      setIsRunning(false);
    }
  }

  return (
    <div className="min-h-screen flex flex-col">
      {/* Top Navbar */}
      <header className="border-b border-slate-800/80 bg-slate-950/80 backdrop-blur sticky top-0 z-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3.5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-sky-500/15 border border-sky-500/40 flex items-center justify-center text-sky-400">
              <Building2 className="w-4 h-4" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-white tracking-tight">
                FinDiligence AI
              </h1>
              <p className="text-[11px] text-slate-400">
                Multi-Agent Earnings & SEC/NSE Due Diligence
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {backendOffline ? (
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-mono bg-rose-500/15 text-rose-300 border border-rose-500/30">
                <span className="w-2 h-2 rounded-full bg-rose-400" />
                Backend Offline
              </span>
            ) : health ? (
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-mono bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                <Activity className="w-3.5 h-3.5" />
                API Connected · {health.ai_engine_mode}
              </span>
            ) : (
              <span className="text-xs font-mono text-slate-400">Checking API...</span>
            )}
          </div>
        </div>
      </header>

      <main className="max-w-7xl w-full mx-auto px-4 sm:px-6 py-6 space-y-6 flex-1">
        {/* Query & Control Bar */}
        <form
          onSubmit={handleRunAnalysis}
          className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 sm:p-5 space-y-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            {/* Market Switch */}
            <div className="inline-flex rounded-lg bg-slate-950 p-1 border border-slate-800">
              {(["SEC", "NSE"] as MarketType[]).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => handleMarketSwitch(m)}
                  className={`px-3.5 py-1.5 rounded-md text-xs font-semibold transition ${
                    market === m
                      ? "bg-sky-500 text-slate-950"
                      : "text-slate-400 hover:text-white"
                  }`}
                >
                  {m === "SEC" ? "US Equities (SEC)" : "India Equities (NSE)"}
                </button>
              ))}
            </div>

            {/* Preset Chips */}
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-xs text-slate-400 mr-1">Quick picks:</span>
              {PRESETS[market].chips.map((chip) => (
                <button
                  key={chip}
                  type="button"
                  onClick={() => setTicker(chip)}
                  className={`px-2.5 py-1 rounded-md text-xs font-mono border transition ${
                    ticker.toUpperCase() === chip
                      ? "bg-sky-500/20 border-sky-400 text-sky-200"
                      : "bg-slate-950 border-slate-800 text-slate-300 hover:border-slate-700"
                  }`}
                >
                  {chip}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
            <div className="md:col-span-3">
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Primary Ticker
              </label>
              <input
                type="text"
                value={ticker}
                onChange={(e) => setTicker(e.target.value)}
                placeholder={market === "SEC" ? "e.g. AAPL" : "e.g. TCS.NS"}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm font-mono text-white focus:border-sky-400 focus:outline-none"
              />
            </div>

            <div className="md:col-span-4">
              <label className="block text-xs font-medium text-slate-300 mb-1.5">
                Peer Tickers (for interactive comparison)
              </label>
              <input
                type="text"
                value={peersInput}
                onChange={(e) => setPeersInput(e.target.value)}
                placeholder={market === "SEC" ? "MSFT,GOOGL" : "INFY.NS,WIPRO.NS"}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm font-mono text-white focus:border-sky-400 focus:outline-none"
              />
            </div>

            <div className="md:col-span-2">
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
                className="w-full inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 hover:bg-slate-800 px-3 py-2 text-xs font-medium text-slate-200 transition disabled:opacity-50"
              >
                {uploadingPdf ? (
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                ) : (
                  <FileUp className="w-3.5 h-3.5" />
                )}
                {uploadedFiling ? "Replace PDF" : "Upload PDF"}
              </button>
            </div>

            <div className="md:col-span-3">
              <button
                type="submit"
                disabled={isRunning}
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-sky-500 hover:bg-sky-400 text-slate-950 font-semibold px-4 py-2 text-sm transition disabled:opacity-60"
              >
                {isRunning ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Play className="w-4 h-4 fill-current" />
                )}
                {isRunning ? "Analyzing..." : "Run Due Diligence"}
              </button>
            </div>
          </div>

          {uploadedFiling && (
            <div className="flex items-center justify-between gap-2 rounded-lg border border-sky-500/30 bg-sky-500/10 px-3 py-2 text-xs text-sky-200">
              <span>
                Using custom uploaded PDF for <strong>{uploadedFiling.ticker}</strong> (
                {uploadedFiling.total_pages} pages parsed with citation markers)
              </span>
              <button
                type="button"
                onClick={() => setUploadedFiling(null)}
                className="text-sky-300 hover:text-white"
                title="Remove uploaded PDF"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          )}
        </form>

        {/* Backend Offline Helper */}
        {backendOffline && (
          <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-xs text-amber-200 space-y-1">
            <p className="font-semibold">FastAPI backend is not reachable at the configured URL.</p>
            <p className="font-mono text-amber-300/90">
              Start it locally: backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload
            </p>
          </div>
        )}

        {/* Error Alert */}
        {errorMsg && (
          <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
            {errorMsg}
          </div>
        )}

        {/* Live Polling Progress Bar */}
        {isRunning && job && (
          <div className="rounded-xl border border-sky-500/30 bg-slate-900/90 p-4 space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-sky-300 flex items-center gap-2">
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
                {job.message}
              </span>
              <span className="font-mono text-slate-300">{job.progress}%</span>
            </div>
            <div className="w-full h-2 rounded-full bg-slate-800 overflow-hidden">
              <div
                className="h-full bg-sky-500 transition-all duration-300"
                style={{ width: `${job.progress}%` }}
              />
            </div>
          </div>
        )}

        {/* Initial Empty State */}
        {!quote && !isRunning && (
          <div className="rounded-xl border border-dashed border-slate-800 bg-slate-900/40 p-10 text-center space-y-3">
            <div className="w-10 h-10 rounded-full bg-sky-500/15 border border-sky-500/30 mx-auto flex items-center justify-center text-sky-400">
              <Sparkles className="w-5 h-5" />
            </div>
            <h2 className="text-base font-semibold text-white">
              Ready for Live Market & Filing Due Diligence
            </h2>
            <p className="text-sm text-slate-400 max-w-xl mx-auto">
              Choose <strong>US (SEC)</strong> or <strong>India (NSE)</strong>, enter a
              ticker + peers above, and click <strong>Run Due Diligence</strong> to stream
              live quotes, peer ratio comparisons, extracted filing ratios, anomaly alerts,
              and a cited investment memo.
            </p>
          </div>
        )}

        {/* Live Quote + 3-Month Price Chart */}
        {quote && <MarketOverview quote={quote} />}

        {/* Interactive Peer Comparison + Extracted Filing Ratios */}
        {(comparison || analysis) && (
          <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {comparison && (
              <RatioComparisonChart
                primaryTicker={quote?.ticker ?? ticker}
                quotes={comparison.quotes}
                failedTickers={comparison.failed_tickers}
              />
            )}
            {analysis && (
              <FilingRatiosTable
                ratios={analysis.ratios}
                filingPeriod={analysis.filing_period}
              />
            )}
          </section>
        )}

        {/* Anomalies + Investment Memo + Citation Verification */}
        {analysis && (
          <AnomaliesAndMemo
            anomalies={analysis.anomalies}
            memo={analysis.investment_memo}
            verification={analysis.verification}
            engineMode={analysis.engine_mode}
          />
        )}
      </main>
    </div>
  );
}
