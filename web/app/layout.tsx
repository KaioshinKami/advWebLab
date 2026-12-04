import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";
import AuthLinks from "@/components/AuthLinks";
import "./globals.css";
export const dynamic = "force-dynamic";
export const metadata: Metadata = {
  title: { default: "Course Compass", template: "%s | Course Compass" },
  description: "Видеокурсы, личный прогресс и умный поиск по каталогу.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru">
      <body className="min-h-screen bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
        <header className="border-b border-slate-200 dark:border-slate-800">
          <nav
            aria-label="Основная навигация"
            className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-5 gap-y-3 px-5 py-5"
          >
            <Link href="/" className="mr-3 font-bold tracking-tight">
              ◈ Course Compass
            </Link>
            <Link href="/courses">Каталог</Link>
            <Link href="/my-courses">Мои курсы</Link>
            <Link href="/favorites">Избранное</Link>
            <Link href="/assistant">AI-помощник</Link>
            <div className="ml-auto flex flex-wrap items-center gap-4">
              <Suspense fallback={<span className="muted">Загрузка…</span>}>
                <AuthLinks />
              </Suspense>
            </div>
          </nav>
        </header>
        <main className="mx-auto min-h-[75vh] max-w-6xl px-5 py-12">
          {children}
        </main>
        <footer className="mx-auto max-w-6xl border-t border-slate-200 px-5 py-6 text-sm text-slate-600 dark:border-slate-800 dark:text-slate-400">
          Course Compass · Каталог видеокурсов · Учитесь в своём темпе
        </footer>
      </body>
    </html>
  );
}
