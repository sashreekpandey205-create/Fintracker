import type {
  AnalysisJobStatus,
  ComparisonResponse,
  FilingDocument,
  HealthStatus,
  MarketQuote,
  MarketType,
} from "@/types/financial";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (errBody?.detail) detail = String(errBody.detail);
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export async function fetchHealth(): Promise<HealthStatus> {
  return requestJson<HealthStatus>("/api/health");
}

export async function fetchQuote(
  ticker: string,
  market: MarketType,
  signal?: AbortSignal
): Promise<MarketQuote> {
  const params = new URLSearchParams({ ticker, market, period: "3mo" });
  return requestJson<MarketQuote>(`/api/market/quote?${params.toString()}`, { signal });
}

export async function fetchComparison(
  tickers: string[],
  market: MarketType,
  signal?: AbortSignal
): Promise<ComparisonResponse> {
  const params = new URLSearchParams({
    tickers: tickers.join(","),
    market,
  });
  return requestJson<ComparisonResponse>(`/api/market/compare?${params.toString()}`, {
    signal,
  });
}

export async function uploadFilingPdf(
  file: File,
  ticker: string,
  market: MarketType
): Promise<FilingDocument> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("ticker", ticker);
  formData.append("market", market);
  formData.append("filing_date", "Uploaded PDF");

  return requestJson<FilingDocument>("/api/filings/upload", {
    method: "POST",
    body: formData,
  });
}

export async function startAnalysisJob(
  payload: {
    ticker: string;
    market: MarketType;
    filing_text?: string;
    filing_period?: string;
  },
  signal?: AbortSignal
): Promise<AnalysisJobStatus> {
  return requestJson<AnalysisJobStatus>("/api/analyze/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    signal,
  });
}

export async function fetchAnalysisStatus(
  jobId: string,
  signal?: AbortSignal
): Promise<AnalysisJobStatus> {
  return requestJson<AnalysisJobStatus>(`/api/analyze/status/${jobId}`, { signal });
}

export async function cancelAnalysisJob(jobId: string): Promise<void> {
  try {
    await fetch(`${API_BASE}/api/analyze/cancel/${jobId}`, {
      method: "POST",
      keepalive: true,
    });
  } catch {
    // Best-effort cancellation; ignore network errors
  }
}
