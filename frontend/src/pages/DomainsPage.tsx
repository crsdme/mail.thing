import { useCallback, useEffect, useState } from "react";
import {
  Ban,
  CheckCircle2,
  Globe,
  Plus,
  Search,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { api } from "@/api/client";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { DomainsOverview } from "@/types";

const POPULAR_ALLOW_DOMAINS = [
  "gmail.com",
  "ukr.net",
  "icloud.com",
  "i.ua",
  "bigmir.net",
  "meta.ua",
  "yahoo.com",
  "hotmail.com",
  "outlook.com",
  "mail.com",
  "mail.ua",
  "ua.fm",
  "email.ua",
  "protonmail.com",
  "proton.me",
];

export function DomainsPage() {
  const [data, setData] = useState<DomainsOverview | null>(null);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  const [newPattern, setNewPattern] = useState("");
  const [newNote, setNewNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3000);
  };

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.getDomainsOverview(search, 200);
      setData(res);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }, [search]);

  useEffect(() => {
    const t = setTimeout(load, 150);
    return () => clearTimeout(t);
  }, [load]);

  const handleAddAllowed = async () => {
    if (!newPattern.trim()) return;
    setError(null);
    try {
      await api.setDomainMode("whitelist");
      await api.upsertDomainRule({
        pattern: newPattern,
        rule_type: "allow",
        note: newNote,
      });
      setNewPattern("");
      setNewNote("");
      showToast("Домен добавлен в разрешённые — все сегменты обновлены");
      load();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const handleDeleteRule = async (id: number) => {
    await api.deleteDomainRule(id);
    load();
  };

  const handleAddPopularPreset = async () => {
    setError(null);
    await api.setDomainMode("whitelist");
    for (const d of POPULAR_ALLOW_DOMAINS) {
      await api.upsertDomainRule({
        pattern: d,
        rule_type: "allow",
        note: "Популярный почтовик",
      });
    }
    showToast("Добавлены популярные UA и мировые почтовые домены");
    load();
  };

  const handleToggleDomain = async (
    domain: string,
    effectiveStatus: "allowed" | "blocked",
    matchedRule: string | null
  ) => {
    await api.setDomainMode("whitelist");
    if (effectiveStatus === "blocked") {
      await api.upsertDomainRule({ pattern: domain, rule_type: "allow" });
    } else if (matchedRule === domain) {
      await api.deleteDomainRuleByPattern(domain);
    } else if (matchedRule) {
      showToast(
        `Домен разрешён маской «${matchedRule}» — удалите маску в списке слева`
      );
      return;
    } else {
      // Whitelist was empty -> add this domain as first allowed
      await api.upsertDomainRule({ pattern: domain, rule_type: "allow" });
    }
    load();
  };

  const allowedRules = (data?.rules || []).filter(
    (r) => r.rule_type === "allow"
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            Разрешённые домены email
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Белый список почтовых доменов: в рассылку («Можно слать» и все рабочие сегменты) попадают{" "}
            <b className="text-foreground">только</b> контакты с разрешёнными доменами. Все остальные и опечатки автоматически отсекаются.
          </p>
        </div>
        <Badge variant="success" className="gap-1.5 px-3 py-1 text-xs">
          <ShieldCheck className="h-3.5 w-3.5" />
          Белый список · {allowedRules.length} доменов
        </Badge>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {toast && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm font-medium text-emerald-800">
          {toast}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Allowed List */}
        <div className="space-y-4 lg:col-span-5">
          <div className="space-y-3 rounded-2xl border border-border bg-card p-5">
            <h3 className="text-sm font-semibold text-foreground">
              Добавить разрешённый домен
            </h3>
            <p className="text-xs text-muted-foreground">
              Укажите домен (например, <code>gmail.com</code>,{" "}
              <code>ukr.net</code>) или маску (<code>*.com.ua</code>).
            </p>

            <div className="space-y-2.5">
              <Input
                value={newPattern}
                onChange={(e) => setNewPattern(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleAddAllowed()}
                placeholder="например: gmail.com или *.ua"
              />
              <div className="flex gap-2">
                <Input
                  value={newNote}
                  onChange={(e) => setNewNote(e.target.value)}
                  placeholder="Заметка (необязательно)"
                  className="flex-1 text-xs"
                />
                <Button onClick={handleAddAllowed} disabled={!newPattern.trim()}>
                  <Plus className="h-4 w-4" />
                  Разрешить
                </Button>
              </div>
            </div>

            <div className="border-t border-border/70 pt-3">
              <Button
                variant="outline"
                size="sm"
                onClick={handleAddPopularPreset}
                className="w-full"
              >
                + Добавить все популярные почтовики (gmail, ukr.net, icloud, i.ua...)
              </Button>
            </div>
          </div>

          <div className="rounded-2xl border border-border bg-card p-5">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="text-sm font-semibold text-foreground">
                Разрешённые домены ({allowedRules.length})
              </h3>
              <Badge variant="success">Можно слать</Badge>
            </div>

            {allowedRules.length === 0 ? (
              <p className="py-4 text-center text-xs text-muted-foreground">
                Список пуст (пока разрешены все домены). Добавьте нужные домены выше или нажмите «Разрешить» в таблице справа.
              </p>
            ) : (
              <div className="max-h-[420px] divide-y divide-border/60 overflow-y-auto">
                {allowedRules.map((rule) => (
                  <div
                    key={rule.id}
                    className="flex items-center justify-between py-2 text-xs"
                  >
                    <div>
                      <span className="font-mono font-semibold text-foreground">
                        @{rule.pattern}
                      </span>
                      {rule.note && (
                        <span className="ml-2 text-muted-foreground">
                          ({rule.note})
                        </span>
                      )}
                    </div>
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={() => handleDeleteRule(rule.id)}
                      className="h-7 w-7 text-muted-foreground hover:bg-rose-50 hover:text-rose-600"
                      title="Убрать из разрешённых"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Right: All Domains in DB */}
        <div className="overflow-hidden rounded-2xl border border-border bg-card lg:col-span-7">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border/70 p-4">
            <div className="flex items-center gap-2">
              <Globe className="h-4 w-4 text-primary" />
              <h3 className="text-sm font-semibold text-foreground">
                Все домены в базе (топ {data?.domains.length ?? 0})
              </h3>
            </div>
            <div className="relative w-60">
              <Search className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
              <Input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Поиск домена..."
                className="h-8 pl-8 text-xs"
              />
            </div>
          </div>

          <div className="max-h-[600px] overflow-y-auto">
            <table className="min-w-full divide-y divide-border/60 text-sm">
              <thead className="sticky top-0 bg-muted/80 text-xs font-medium text-muted-foreground backdrop-blur-xs">
                <tr>
                  <th className="px-4 py-2.5 text-left">Домен</th>
                  <th className="px-4 py-2.5 text-right">Контактов</th>
                  <th className="px-4 py-2.5 text-left">Статус</th>
                  <th className="px-4 py-2.5 text-right">Действие</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/50">
                {loading && !data ? (
                  <tr>
                    <td
                      colSpan={4}
                      className="py-10 text-center text-xs text-muted-foreground"
                    >
                      Загрузка доменов...
                    </td>
                  </tr>
                ) : (
                  (data?.domains || []).map((item) => {
                    const isAllowed = item.effective_status === "allowed";
                    return (
                      <tr key={item.domain} className="hover:bg-muted/30">
                        <td className="px-4 py-2.5 font-mono text-xs font-medium text-foreground">
                          @{item.domain}
                        </td>
                        <td className="px-4 py-2.5 text-right tabular-nums text-xs text-muted-foreground">
                          {item.count.toLocaleString("ru-RU")}
                        </td>
                        <td className="px-4 py-2.5">
                          {isAllowed ? (
                            <Badge variant="success" className="gap-1 text-[11px]">
                              <CheckCircle2 className="h-3 w-3" />
                              Разрешён
                            </Badge>
                          ) : (
                            <Badge
                              variant="secondary"
                              className="gap-1 text-[11px] text-muted-foreground"
                            >
                              <Ban className="h-3 w-3" />
                              Отсечён
                            </Badge>
                          )}
                        </td>
                        <td className="px-4 py-2.5 text-right">
                          <Button
                            variant={isAllowed ? "outline" : "soft"}
                            size="sm"
                            onClick={() =>
                              handleToggleDomain(
                                item.domain,
                                item.effective_status,
                                item.matched_rule
                              )
                            }
                            className={
                              isAllowed
                                ? "h-7 border-rose-200 text-xs text-rose-700 hover:bg-rose-50"
                                : "h-7 text-xs"
                            }
                          >
                            {isAllowed ? "Убрать" : "Разрешить"}
                          </Button>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
