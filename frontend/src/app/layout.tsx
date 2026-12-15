import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "FinDiligence — Financial Due Diligence & Earnings Analyzer",
  description:
    "SEC EDGAR & NSE market ingestion, peer ratio comparisons, and multi-agent filing analysis.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full bg-[#FFFFFF] text-[#474647] flex flex-col">
        {children}
      </body>
    </html>
  );
}
