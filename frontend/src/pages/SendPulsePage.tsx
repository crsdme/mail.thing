import { useCallback, useEffect, useRef, useState } from "react";
import {
  CheckCircle2,
  CloudDownload,
  CloudUpload,
  KeyRound,
  Loader2,
  RefreshCw,
  Square,
  Terminal,
  XCircle,
} from "lucide-react";
import { api } from "@/api/client";
import { TagInput } from "@/components/TagInput";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type {
  AddressBook,
  ImportUpdateMode,
  SendPulseBook,
  SendPulseConfig,
  SendPulseJob,
} from "@/types";

export function SendPulsePage() {
  const [config, setConfig] = useState<SendPulseConfig | null>(null);
  const [clientId, setClientId] = useState("");
  const [clientSecret, setClientSecret] = useState("");
  const [savingConfig, setSavingConfig] = useState(false);

  const [remoteBooks, setRemoteBooks] = useState<SendPulseBook[]>([]);
  const [loadingRemote, setLoadingRemote] = useState(false);
  const [localBooks, setLocalBooks] = useState<AddressBook[]>([]);
  const [existingTags, setExistingTags] = useState<string[]>([]);

  // Sync from SendPulse state
  const [syncBookId, setSyncBookId] = useState<string>("");
  const [syncUpdateMode, setSyncUpdateMode] =
    useState<ImportUpdateMode>("update_changed");
  const [syncTags, setSyncTags] = useState<string[]>([]);
  const [syncResetTags, setSyncResetTags] = useState(false);

  // Push to SendPulse state
  const [pushLocalBookId, setPushLocalBookId] = useState<string>("");
  const [pushTargetMode, setPushTargetMode] = useState<"new" | "existing">(
    "new"
  );
  const [pushRemoteName, setPushRemoteName] = useState("");
  const [pushRemoteBookId, setPushRemoteBookId] = useState<string>("");

  // Active / latest job with live logs
  const [activeJob, setActiveJob] = useState<SendPulseJob | null>(null);
  const logBoxRef = useRef<HTMLDivElement>(null);

  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 4000);
  };

  const loadRemoteBooks = useCallback(async () => {
    setLoadingRemote(true);
    setError(null);
    try {
      const res = await api.listSendPulseBooks();
      setRemoteBooks(res.items);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoadingRemote(false);
    }
  }, []);

  useEffect(() => {
    Promise.all([
      api.getSendPulseConfig(),
      api.listAddressBooks(),
      api.getCustomerMetadata(),
      api.getLatestSendPulseJob(),
    ]).then(([cfg, ab, meta, latest]) => {
      setConfig(cfg);
      setClientId(cfg.client_id || "");
      setLocalBooks(ab.items);
      setExistingTags((meta.tags || []).map((t) => t.tag));
      if (latest.job) {
        setActiveJob(latest.job);
      }
      if (cfg.configured) {
        loadRemoteBooks();
      }
    });
  }, [loadRemoteBooks]);

  // Poll running job every 800ms
  useEffect(() => {
    if (!activeJob || activeJob.status !== "running") return;
    const timer = setInterval(async () => {
      try {
        const updated = await api.getSendPulseJob(activeJob.job_id);
        setActiveJob(updated);
        if (updated.status !== "running") {
          const meta = await api.getCustomerMetadata();
          setExistingTags((meta.tags || []).map((t) => t.tag));
          if (updated.job_type === "push" && updated.status === "completed") {
            loadRemoteBooks();
          }
        }
      } catch {
        // ignore transient poll errors
      }
    }, 800);
    return () => clearInterval(timer);
  }, [activeJob, loadRemoteBooks]);

  // Auto-scroll log console to bottom
  useEffect(() => {
    if (logBoxRef.current) {
      logBoxRef.current.scrollTop = logBoxRef.current.scrollHeight;
    }
  }, [activeJob?.logs.length]);

  const handleSaveConfig = async () => {
    if (!clientId.trim() || !clientSecret.trim()) return;
    setError(null);
    setSavingConfig(true);
    try {
      const saved = await api.saveSendPulseConfig({
        client_id: clientId,
        client_secret: clientSecret,
      });
      setConfig(saved);
      setClientSecret("");
      showToast("Подключение к SendPulse API успешно проверено и сохранено!");
      await loadRemoteBooks();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSavingConfig(false);
    }
  };

  const handleSync = async () => {
    if (!syncBookId) return;
    setError(null);
    try {
      const job = await api.syncFromSendPulse({
        remote_book_id: Number(syncBookId),
        update_mode: syncUpdateMode,
        default_tags: syncTags,
        reset_default_tags: syncResetTags,
      });
      setActiveJob(job);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const handlePush = async () => {
    if (!pushLocalBookId) return;
    setError(null);
    try {
      const job = await api.pushBookToSendPulse({
        local_book_id: Number(pushLocalBookId),
        remote_book_id:
          pushTargetMode === "existing" && pushRemoteBookId
            ? Number(pushRemoteBookId)
            : null,
        remote_book_name:
          pushTargetMode === "new" ? pushRemoteName.trim() || null : null,
      });
      setActiveJob(job);
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const handleCancelJob = async () => {
    if (!activeJob) return;
    const updated = await api.cancelSendPulseJob(activeJob.job_id);
    setActiveJob(updated);
  };

  const isRunning = activeJob?.status === "running";
  const progressPct =
    activeJob && activeJob.total > 0
      ? Math.min(100, Math.round((activeJob.processed / activeJob.total) * 100))
      : 0;
  const speedPerSec =
    activeJob && activeJob.elapsed_ms > 500
      ? Math.round((activeJob.processed / activeJob.elapsed_ms) * 1000)
      : 0;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground">
          Интеграция с SendPulse API
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Синхронизируйте контакты и статусы (Active / Unsubscribed / Bounced) напрямую из SendPulse и выгружайте готовые книги для рассылок в 1 клик.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {toast && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-800">
          {toast}
        </div>
      )}

      {/* Live Job Progress & Log Console */}
      {activeJob && (
        <div className="rounded-2xl border border-border bg-card p-5 shadow-2xs">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              {activeJob.status === "running" ? (
                <Loader2 className="h-4 w-4 animate-spin text-primary" />
              ) : activeJob.status === "completed" ? (
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
              ) : (
                <XCircle className="h-4 w-4 text-rose-600" />
              )}
              <span className="text-sm font-semibold text-foreground">
                {activeJob.job_type === "sync"
                  ? "Синхронизация из SendPulse"
                  : "Выгрузка книги в SendPulse"}
              </span>
              <Badge
                variant={
                  activeJob.status === "completed"
                    ? "success"
                    : activeJob.status === "running"
                      ? "default"
                      : "destructive"
                }
              >
                {activeJob.status === "running"
                  ? "Выполняется"
                  : activeJob.status === "completed"
                    ? "Завершено"
                    : activeJob.status === "cancelled"
                      ? "Отменено"
                      : "Ошибка"}
              </Badge>
            </div>

            <div className="flex items-center gap-3 text-xs text-muted-foreground">
              <span className="tabular-nums">
                {(activeJob.elapsed_ms / 1000).toFixed(1)} сек
                {speedPerSec > 0 && ` · ~${speedPerSec.toLocaleString("ru-RU")} конт/сек`}
              </span>
              {isRunning && (
                <Button
                  variant="destructive"
                  size="sm"
                  onClick={handleCancelJob}
                >
                  <Square className="h-3 w-3" />
                  Остановить
                </Button>
              )}
            </div>
          </div>

          {/* Progress Bar */}
          <div className="mb-3 space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="text-muted-foreground">
                Обработано:{" "}
                <b className="tabular-nums text-foreground">
                  {activeJob.processed.toLocaleString("ru-RU")}
                </b>
                {activeJob.total > 0 && (
                  <>
                    {" "}
                    из{" "}
                    <b className="tabular-nums text-foreground">
                      {activeJob.total.toLocaleString("ru-RU")}
                    </b>
                  </>
                )}
              </span>
              {activeJob.total > 0 && (
                <span className="tabular-nums font-semibold text-primary">
                  {progressPct}%
                </span>
              )}
            </div>
            <div className="h-2.5 overflow-hidden rounded-full bg-secondary">
              <div
                className={`h-full rounded-full transition-all duration-300 ${
                  activeJob.status === "failed"
                    ? "bg-rose-500"
                    : activeJob.status === "completed"
                      ? "bg-emerald-500"
                      : "bg-primary"
                }`}
                style={{ width: `${activeJob.total > 0 ? progressPct : isRunning ? 15 : 100}%` }}
              />
            </div>

            {activeJob.job_type === "sync" && (
              <div className="flex flex-wrap gap-4 pt-1 text-xs text-muted-foreground">
                <span>
                  Новых:{" "}
                  <b className="tabular-nums text-emerald-700">
                    {activeJob.imported_new.toLocaleString("ru-RU")}
                  </b>
                </span>
                <span>
                  Обновлено:{" "}
                  <b className="tabular-nums text-indigo-700">
                    {activeJob.updated_existing.toLocaleString("ru-RU")}
                  </b>
                </span>
                <span>
                  Пропущено:{" "}
                  <b className="tabular-nums text-foreground">
                    {activeJob.skipped_rows.toLocaleString("ru-RU")}
                  </b>
                </span>
              </div>
            )}
          </div>

          {/* Live Log Terminal */}
          <div className="overflow-hidden rounded-xl border border-slate-800 bg-slate-950">
            <div className="flex items-center gap-1.5 border-b border-slate-800 px-3 py-1.5 text-[11px] font-medium text-slate-400">
              <Terminal className="h-3.5 w-3.5" />
              Лог выполнения
            </div>
            <div
              ref={logBoxRef}
              className="max-h-44 overflow-y-auto px-3 py-2 font-mono text-[11px] leading-relaxed text-slate-200"
            >
              {activeJob.logs.map((line, i) => (
                <div
                  key={i}
                  className={
                    line.includes("ОШИБКА")
                      ? "text-rose-400"
                      : line.includes("Готово") || line.includes("завершена")
                        ? "text-emerald-400"
                        : ""
                  }
                >
                  {line}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Credentials Card */}
      <div className="rounded-2xl border border-border bg-card p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <KeyRound className="h-4 w-4 text-primary" />
            <h2 className="text-sm font-semibold text-foreground">
              Подключение к SendPulse REST API
            </h2>
          </div>
          {config?.configured ? (
            <Badge variant="success">Подключено</Badge>
          ) : (
            <Badge variant="warning">Не настроено</Badge>
          )}
        </div>

        <p className="mb-4 text-xs text-muted-foreground">
          Ключи находятся в личном кабинете SendPulse:{" "}
          <b className="text-foreground">
            Настройки аккаунта → API → Активировать REST API
          </b>
          . Хранятся только локально в вашей SQLite БД.
        </p>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
          <div className="md:col-span-5">
            <label className="mb-1 block text-xs font-medium text-foreground">
              Client ID (ID)
            </label>
            <Input
              value={clientId}
              onChange={(e) => setClientId(e.target.value)}
              placeholder="Вставьте ID из SendPulse..."
            />
          </div>
          <div className="md:col-span-5">
            <label className="mb-1 block text-xs font-medium text-foreground">
              Client Secret (Secret)
            </label>
            <Input
              type="password"
              value={clientSecret}
              onChange={(e) => setClientSecret(e.target.value)}
              placeholder={
                config?.configured
                  ? `Сохранён (${config.client_secret_masked}) — введите для замены`
                  : "Вставьте Secret из SendPulse..."
              }
            />
          </div>
          <div className="flex items-end md:col-span-2">
            <Button
              onClick={handleSaveConfig}
              disabled={savingConfig || !clientId.trim() || !clientSecret.trim()}
              className="w-full"
            >
              {savingConfig ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                "Сохранить"
              )}
            </Button>
          </div>
        </div>
      </div>

      {config?.configured && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {/* Sync FROM SendPulse */}
          <div className="space-y-4 rounded-2xl border border-border bg-card p-5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <CloudDownload className="h-4 w-4 text-emerald-600" />
                <h2 className="text-sm font-semibold text-foreground">
                  1. Загрузить контакты и статусы из SendPulse
                </h2>
              </div>
              <Button
                variant="ghost"
                size="icon"
                onClick={loadRemoteBooks}
                disabled={loadingRemote}
                title="Обновить список книг SendPulse"
              >
                <RefreshCw
                  className={`h-3.5 w-3.5 ${loadingRemote ? "animate-spin" : ""}`}
                />
              </Button>
            </div>

            <div className="space-y-3">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-foreground">
                  Адресная книга в SendPulse
                </label>
                <Select
                  value={syncBookId || undefined}
                  onValueChange={setSyncBookId}
                >
                  <SelectTrigger>
                    <SelectValue
                      placeholder={
                        loadingRemote
                          ? "Загрузка книг из SendPulse..."
                          : "Выберите книгу в SendPulse..."
                      }
                    />
                  </SelectTrigger>
                  <SelectContent>
                    {remoteBooks.map((b) => (
                      <SelectItem key={b.id} value={String(b.id)}>
                        {b.name} — всего {b.all_email_qty.toLocaleString("ru-RU")}{" "}
                        (активных {b.active_email_qty.toLocaleString("ru-RU")})
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-foreground">
                  Если email уже есть в локальной базе
                </label>
                <Select
                  value={syncUpdateMode}
                  onValueChange={(v) => setSyncUpdateMode(v as ImportUpdateMode)}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="update_changed">
                      Обновлять изменившиеся поля (статус, ФИО, телефон)
                    </SelectItem>
                    <SelectItem value="fill_empty">
                      Только дополнять пустые поля
                    </SelectItem>
                  </SelectContent>
                </Select>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-foreground">
                  Присвоить теги (необязательно)
                </label>
                <TagInput
                  value={syncTags}
                  onChange={setSyncTags}
                  suggestions={existingTags}
                  placeholder="Например: sendpulse, main..."
                  compact
                />
                {syncTags.length > 0 && (
                  <label className="mt-2 inline-flex cursor-pointer items-center gap-2 text-xs text-foreground">
                    <Checkbox
                      checked={syncResetTags}
                      onCheckedChange={(v) => setSyncResetTags(Boolean(v))}
                    />
                    <span>Сбросить эти теги у остальных перед синхронизацией</span>
                  </label>
                )}
              </div>

              <Button
                onClick={handleSync}
                disabled={isRunning || !syncBookId}
                className="w-full"
              >
                {isRunning && activeJob?.job_type === "sync" ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Идёт синхронизация ({progressPct}%)...
                  </>
                ) : (
                  <>
                    <CloudDownload className="h-4 w-4" />
                    Синхронизировать в локальную базу
                  </>
                )}
              </Button>
            </div>
          </div>

          {/* Push TO SendPulse */}
          <div className="space-y-4 rounded-2xl border border-border bg-card p-5">
            <div className="flex items-center gap-2">
              <CloudUpload className="h-4 w-4 text-primary" />
              <h2 className="text-sm font-semibold text-foreground">
                2. Отправить готовую книгу в SendPulse
              </h2>
            </div>

            <div className="space-y-3">
              <div>
                <label className="mb-1.5 block text-xs font-medium text-foreground">
                  Локальная адресная книга
                </label>
                <Select
                  value={pushLocalBookId || undefined}
                  onValueChange={(val) => {
                    setPushLocalBookId(val);
                    const found = localBooks.find((b) => String(b.id) === val);
                    if (found && !pushRemoteName) {
                      setPushRemoteName(found.name);
                    }
                  }}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="Выберите локальную книгу..." />
                  </SelectTrigger>
                  <SelectContent>
                    {localBooks.map((b) => (
                      <SelectItem key={b.id} value={String(b.id)}>
                        {b.name} ({b.customers_count.toLocaleString("ru-RU")}{" "}
                        контактов)
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="flex gap-1.5 rounded-xl bg-muted p-1 text-xs">
                <button
                  type="button"
                  onClick={() => setPushTargetMode("new")}
                  className={`flex-1 cursor-pointer rounded-lg py-1.5 font-medium transition ${
                    pushTargetMode === "new"
                      ? "bg-card text-primary shadow-2xs"
                      : "text-muted-foreground hover:text-foreground"
                  }`}
                >
                  Создать новую книгу в SendPulse
                </button>
                <button
                  type="button"
                  onClick={() => setPushTargetMode("existing")}
                  className={`flex-1 cursor-pointer rounded-lg py-1.5 font-medium transition ${
                    pushTargetMode === "existing"
                      ? "bg-card text-primary shadow-2xs"
                      : "text-muted-foreground hover:text-foreground"
                  }`}
                >
                  В существующую книгу
                </button>
              </div>

              {pushTargetMode === "new" ? (
                <div>
                  <label className="mb-1.5 block text-xs font-medium text-foreground">
                    Название новой книги в SendPulse
                  </label>
                  <Input
                    value={pushRemoteName}
                    onChange={(e) => setPushRemoteName(e.target.value)}
                    placeholder="Например: 2026-12-25 Рассылка 19.5k"
                  />
                </div>
              ) : (
                <div>
                  <label className="mb-1.5 block text-xs font-medium text-foreground">
                    Существующая книга в SendPulse
                  </label>
                  <Select
                    value={pushRemoteBookId || undefined}
                    onValueChange={setPushRemoteBookId}
                  >
                    <SelectTrigger>
                      <SelectValue placeholder="Выберите книгу в SendPulse..." />
                    </SelectTrigger>
                    <SelectContent>
                      {remoteBooks.map((b) => (
                        <SelectItem key={b.id} value={String(b.id)}>
                          {b.name} ({b.all_email_qty.toLocaleString("ru-RU")})
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              )}

              <Button
                onClick={handlePush}
                disabled={
                  isRunning ||
                  !pushLocalBookId ||
                  (pushTargetMode === "existing" && !pushRemoteBookId)
                }
                className="w-full"
              >
                {isRunning && activeJob?.job_type === "push" ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Идёт выгрузка ({progressPct}%)...
                  </>
                ) : (
                  <>
                    <CloudUpload className="h-4 w-4" />
                    Выгрузить книгу в SendPulse
                  </>
                )}
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
