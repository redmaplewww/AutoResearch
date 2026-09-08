import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "AutoResearch · 研究工作台",
  description: "Evidence-aware research workbench for AutoResearch",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="zh-CN">
      <body>{children}</body>
    </html>
  );
}
