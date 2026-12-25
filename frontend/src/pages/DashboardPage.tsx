import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  BookUser,
  Database,
  Download,
  FileSpreadsheet,
  Filter,
  Loader2,
  Phone,
  Upload,
  Users,
} from "lucide-react";
import { api } from "@/api/client";
import type { NavTab } from "@/components/Layout";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { DashboardStats } from "@/types";

interface DashboardPageProps {
  onNavigate: (tab: NavTab) => void;
}

export function DashboardPage({ onNavigate }: DashboardPageProps) {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [restoring, setRestoring] = useState(false);
  const [backupMsg, setBackupMsg] = useState<string | null>(null);
  const [backupErr, setBackupErr] = useState<string | null>(null);
  const restoreInputRef = useRef<HTMLInputElement>(null);

  const loadStats = () => {
    api
      .getStats()
      .then(setStats)
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadStats();
  }, []);

  const handleRestore = async (file: File) => {
    if (
      !confirm(
        "Восстановить базу из выбранного .db бэкапа? Текущие клиенты, сегменты и адресные книги будут заменены данными из бэкапа (API-ключи SendPulse сохранятся)."
      )
    )
      return;
    setBackupErr(null);
    setBackupMsg(null);
    setRestoring(true);
    try {
      const res = await api.restoreBackup(file);
      setBackupMsg(
        `База восстановлена! Клиентов: ${res.customers.toLocaleString("ru-RU")}, сегментов: ${res.segments}, книг: ${res.address_books}, доменов: ${res.domain_rules}.`
      );
      loadStats();
    } catch (e) {
      setBackupErr((e as Error).message);
    } finally {
      setRestoring(false);
    }
  };

  if (loading || !stats) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-muted-foreground">
        Загрузка статистики...
      </div>
    );
  }

  const cards = [
    {
      label: "Всего клиентов",
      value: stats.total_customers.toLocaleString("ru-RU"),
      sub: `Можно слать: ${stats.sendable_count.toLocaleString("ru-RU")} · Стоп: ${stats.unsendable_count.toLocaleString("ru-RU")}`,
      icon: Users,
      color: "bg-indigo-50 text-indigo-600",
      tab: "customers" as NavTab,
    },
    {
      label: "Загружено файлов",
      value: stats.total_files.toLocaleString("ru-RU"),
      sub: "Импортированные базы",
      icon: FileSpreadsheet,
      color: "bg-emerald-50 text-emerald-600",
      tab: "files" as NavTab,
    },
    {
      label: "Сегментов",
      value: stats.total_segments.toLocaleString("ru-RU"),
      sub: "Динамические фильтры",
      icon: Filter,
      color: "bg-amber-50 text-amber-600",
      tab: "segments" as NavTab,
    },
    {
      label: "Адресных книг",
      value: stats.total_address_books.toLocaleString("ru-RU"),
      sub: "Списки для рассылок",
      icon: BookUser,
      color: "bg-sky-50 text-sky-600",
      tab: "address-books" as NavTab,
    },
  ];

  const maxDomain = stats.top_domains[0]?.count || 1;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            Обзор базы клиентов
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Импортируйте CSV-файлы, фильтруйте клиентов и собирайте адресные книги для рассылок.
          </p>
        </div>
        <Button size="lg" onClick={() => onNavigate("files")}>
          <Upload className="h-4 w-4" />
          Импортировать CSV
        </Button>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <button
              key={card.label}
              onClick={() => onNavigate(card.tab)}
              className="group cursor-pointer rounded-2xl border border-border bg-card p-5 text-left shadow-2xs transition hover:border-primary/40 hover:shadow-md"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-muted-foreground">
                  {card.label}
                </span>
                <div className={`rounded-xl p-2 ${card.color}`}>
                  <Icon className="h-4 w-4" />
                </div>
              </div>
              <div className="mt-3 text-2xl font-bold text-foreground">
                {card.value}
              </div>
              <div className="mt-1 flex items-center justify-between text-xs text-muted-foreground">
                <span>{card.sub}</span>
                <ArrowRight className="h-3.5 w-3.5 text-slate-300 transition group-hover:translate-x-0.5 group-hover:text-primary" />
              </div>
            </button>
          );
        })}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-border bg-card p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-foreground">
              Топ почтовых доменов
            </h2>
            <span className="text-xs text-muted-foreground">
              С именем: {stats.with_name.toLocaleString("ru-RU")}
            </span>
          </div>
          {stats.top_domains.length === 0 ? (
            <p className="py-8 text-center text-sm text-muted-foreground">
              Пока нет данных. Загрузите первый CSV-файл.
            </p>
          ) : (
            <div className="space-y-3">
              {stats.top_domains.map((item) => (
                <div key={item.domain} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-medium text-foreground">
                      @{item.domain}
                    </span>
                    <span className="tabular-nums text-muted-foreground">
                      {item.count.toLocaleString("ru-RU")}
                    </span>
                  </div>
                  <div className="h-2 overflow-hidden rounded-full bg-secondary">
                    <div
                      className="h-full rounded-full bg-primary"
                      style={{
                        width: `${Math.max(4, Math.round((item.count / maxDomain) * 100))}%`,
                      }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-border bg-card p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-foreground">
              Последние импорты
            </h2>
            <Button
              variant="link"
              size="sm"
              onClick={() => onNavigate("files")}
              className="h-auto p-0 text-xs"
            >
              Все файлы →
            </Button>
          </div>
          {stats.recent_files.length === 0 ? (
            <div className="flex flex-col items-center justify-center py-8 text-center">
              <Phone className="mb-2 h-8 w-8 text-slate-200" />
              <p className="text-sm text-muted-foreground">
                Ещё не загружено ни одного файла
              </p>
            </div>
          ) : (
            <div className="divide-y divide-border/60">
              {stats.recent_files.map((f) => (
                <div
                  key={f.id}
                  className="flex items-center justify-between py-2.5 text-xs"
                >
                  <div className="min-w-0 pr-3">
                    <div className="truncate font-medium text-foreground">
                      {f.original_name}
                    </div>
                    <div className="mt-0.5 text-muted-foreground">
                      Новых: {f.imported_new.toLocaleString("ru-RU")} · Дублей:{" "}
                      {f.merged_duplicates.toLocaleString("ru-RU")} ·{" "}
                      {f.duration_ms} мс
                    </div>
                  </div>
                  <Badge
                    variant={
                      f.status === "completed"
                        ? "success"
                        : f.status === "failed"
                          ? "destructive"
                          : "warning"
                    }
                    className="shrink-0"
                  >
                    {f.status === "completed"
                      ? "Готово"
                      : f.status === "failed"
                        ? "Ошибка"
                        : "Ожидает маппинга"}
                  </Badge>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Backup & Export Panel */}
      <div className="rounded-2xl border border-border bg-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="rounded-xl bg-indigo-50 p-2.5 text-indigo-600">
              <Database className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-foreground">
                Экспорт и перенос данных (бэкап)
              </h2>
              <p className="mt-0.5 text-xs text-muted-foreground">
                Скачайте полный бэкап базы (клиенты, рейтинги, теги, сегменты, книги, домены —{" "}
                <b className="text-foreground">без API-ключей</b>) для переноса на другой ПК или выгрузите всех клиентов в CSV.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => api.exportCustomers({ format: "csv" })}
              disabled={stats.total_customers === 0}
            >
              <Download className="h-3.5 w-3.5" />
              Экспорт всей базы (CSV)
            </Button>
            <Button
              variant="soft"
              size="sm"
              onClick={() => api.downloadBackup()}
            >
              <Download className="h-3.5 w-3.5" />
              Скачать бэкап (.db)
            </Button>
            <input
              ref={restoreInputRef}
              type="file"
              accept=".db,.sqlite,.sqlite3"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleRestore(f);
                e.target.value = "";
              }}
            />
            <Button
              variant="outline"
              size="sm"
              disabled={restoring}
              onClick={() => restoreInputRef.current?.click()}
            >
              {restoring ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Upload className="h-3.5 w-3.5" />
              )}
              Восстановить (.db)
            </Button>
          </div>
        </div>

        {backupMsg && (
          <div className="mt-3 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-xs font-medium text-emerald-800">
            {backupMsg}
          </div>
        )}
        {backupErr && (
          <div className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs text-rose-700">
            {backupErr}
          </div>
        )}
      </div>
    </div>
  );
}
