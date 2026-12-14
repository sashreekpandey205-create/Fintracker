import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "FinDiligence AI | Multi-Agent Financial Due Diligence",
  description:
    "Live SEC EDGAR & NSE market ingestion, interactive peer ratio comparison, and 3-agent LangGraph earnings analyzer.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark h-full antialiased">
      <body className="min-h-full bg-[#070b14] text-slate-100 flex flex-col">
        {children}
      </body>
    </html>
  );
}
