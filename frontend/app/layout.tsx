import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "reZOOMe — Local Resume Tailor & ATS Test",
  description:
    "Local-first authorized ATS testing + LaTeX resume tailoring. No cloud accounts. No external uploads. Your inputs stay on this machine.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen flex flex-col">
        <header className="border-b border-ink-800 bg-ink-900/80 backdrop-blur sticky top-0 z-30">
          <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
            <Link
              href="/"
              className="flex items-center gap-3 group"
              aria-label="reZOOMe home"
            >
              <span
                className="h-8 w-8 rounded-lg bg-gradient-to-br from-accent-400 to-accent-600
                           flex items-center justify-center text-white font-bold shadow-glow"
              >
                rZ
              </span>
              <span className="text-lg font-semibold tracking-tight">
                reZOOMe
              </span>
              <span className="hidden sm:inline pill-default text-[10px] uppercase tracking-wider">
                local-first
              </span>
            </Link>
            <nav className="flex items-center gap-2 text-sm">
              <Link
                href="/"
                className="px-3 py-2 rounded-md text-ink-100 hover:bg-ink-800"
              >
                Resume Tailor
              </Link>
              <Link
                href="/applications"
                className="px-3 py-2 rounded-md text-ink-100 hover:bg-ink-800"
              >
                Application Tracker
              </Link>
            </nav>
          </div>
        </header>
        <main className="flex-1 max-w-7xl mx-auto w-full px-6 py-8">
          {children}
        </main>
        <footer className="border-t border-ink-800 py-4 text-center text-xs text-ink-400">
          Authorized ATS testing & truthful candidate tailoring · Runs entirely
          on your machine.
        </footer>
      </body>
    </html>
  );
}
