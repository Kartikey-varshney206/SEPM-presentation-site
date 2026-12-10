import type { Metadata } from "next";
import { Plus_Jakarta_Sans, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const plusJakarta = Plus_Jakarta_Sans({
  subsets: ["latin"],
  variable: "--font-plus-jakarta",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-jetbrains-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: "NammaRelay — Bengaluru Multi-Modal Transit Coordination AI",
  description:
    "AI transport coordination agent powered by NVIDIA NIM, LangGraph, MCP, Google Maps Platform, and OpenStreetMap to keep Bengaluru buses, trains, and metro synchronized.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${plusJakarta.variable} ${jetbrainsMono.variable}`}>
      <body className="font-sans antialiased bg-canvas text-ink selection:bg-steel selection:text-white">
        {children}
      </body>
    </html>
  );
}
