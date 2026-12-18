export type MarketType = "SEC" | "NSE";

export interface Citation {
  page_number: number;
  section: string | null;
  quote: string;
}

export interface FinancialRatio {
  name: string;
  value: number | null;
  display_value: string;
  unit: string;
  period: string;
  benchmark_value: number | null;
  status: "healthy" | "watch" | "risk";
  citation: Citation;
}

export interface BalanceSheetAnomaly {
  title: string;
  severity: "low" | "medium" | "high";
  category: string;
  explanation: string;
  metric_involved: string;
  citation: Citation;
}

export interface InvestmentMemo {
  executive_summary: string;
  bull_case: string[];
  bear_case: string[];
  key_risks: string[];
  verdict: "BUY" | "HOLD" | "WATCH" | "AVOID";
  confidence_score: number;
}

export interface VerificationReport {
  total_claims: number;
  verified_claims: number;
  unverified_claims: number;
  hallucination_rate: number;
  citation_coverage: number;
  notes: string[];
}

export interface AnalysisResult {
  ticker: string;
  company_name: string;
  market: MarketType;
  filing_period: string;
  engine_mode: "demo" | "mock" | "local_langgraph";
  generated_at: string;
  ratios: FinancialRatio[];
  anomalies: BalanceSheetAnomaly[];
  investment_memo: InvestmentMemo;
  verification: VerificationReport;
}

export interface PricePoint {
  date: string;
  close: number;
  volume: number | null;
}

export interface MarketQuote {
  ticker: string;
  company_name: string;
  market: MarketType;
  currency: string;
  current_price: number | null;
  previous_close: number | null;
  change_percent: number | null;
  market_cap: number | null;
  pe_ratio: number | null;
  forward_pe: number | null;
  price_to_book: number | null;
  debt_to_equity: number | null;
  roe: number | null;
  profit_margin: number | null;
  revenue_growth: number | null;
  fifty_two_week_high: number | null;
  fifty_two_week_low: number | null;
  sector: string | null;
  history: PricePoint[];
  source: string;
}

export interface ComparisonResponse {
  quotes: MarketQuote[];
  failed_tickers: string[];
}

export interface FilingDocument {
  ticker: string;
  company_name: string;
  market: MarketType;
  form_type: string;
  filing_date: string;
  source_url: string | null;
  total_pages: number;
  text_with_pages: string;
}

export type JobStage =
  | "queued"
  | "fetching_market"
  | "fetching_filing"
  | "running_agents"
  | "completed"
  | "cancelled"
  | "failed";

export interface AnalysisJobStatus {
  job_id: string;
  ticker: string;
  market: MarketType;
  status: JobStage;
  progress: number;
  message: string;
  result: AnalysisResult | null;
  error: string | null;
}

export interface HealthStatus {
  status: string;
  app: string;
  ai_engine_mode: string;
}
