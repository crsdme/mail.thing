import type { ReactNode } from "react";
import {
  BookUser,
  FileSpreadsheet,
  Filter,
  Globe,
  LayoutDashboard,
  Mail,
  Send,
  Users,
} from "lucide-react";

export type NavTab =
  | "dashboard"
  | "files"
  | "customers"
  | "segments"
  | "address-books"
  | "domains"
  | "sendpulse";

interface LayoutProps {
  activeTab: NavTab;
  onSelectTab: (tab: NavTab) => void;
  children: ReactNode;
}

const NAV_ITEMS: { id: NavTab; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "dashboard", label: "Обзор", icon: LayoutDashboard },
  { id: "files", label: "Файлы и импорт", icon: FileSpreadsheet },
  { id: "customers", label: "База клиентов", icon: Users },
  { id: "segments", label: "Сегменты", icon: Filter },
  { id: "address-books", label: "Адресные книги", icon: BookUser },
  { id: "domains", label: "Домены email", icon: Globe },
  { id: "sendpulse", label: "SendPulse API", icon: Send },
];

export function Layout({ activeTab, onSelectTab, children }: LayoutProps) {
  return (
    <div className="flex min-h-screen bg-slate-50">
      <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col border-r border-slate-200 bg-white">
        <div className="flex items-center gap-2.5 border-b border-slate-100 px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
            <Mail className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-tight text-slate-900">
              CustomerFilter
            </div>
            <div className="text-[11px] text-slate-500">
              Сегментация для рассылок
            </div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => onSelectTab(item.id)}
                className={`flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                  active
                    ? "bg-indigo-50 text-indigo-700"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                <Icon
                  className={`h-4 w-4 ${
                    active ? "text-indigo-600" : "text-slate-400"
                  }`}
                />
                {item.label}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-slate-100 px-5 py-3 text-[11px] text-slate-400">
          FastAPI + SQLite WAL · 100k+ ready
        </div>
      </aside>

      <main className="min-w-0 flex-1 px-8 py-6">{children}</main>
    </div>
  );
}
