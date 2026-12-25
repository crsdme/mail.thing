import { useEffect, useRef, useState } from "react";
import {
  CheckCircle2,
  FileSpreadsheet,
  Loader2,
  Play,
  Trash2,
  Upload,
} from "lucide-react";
import { api } from "@/api/client";
import { TagInput } from "@/components/TagInput";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { cn } from "@/lib/utils";
import type {
  ColumnRole,
  FileUploadPreview,
  ImportSummary,
  ImportUpdateMode,
  SourceFile,
} from "@/types";

const ROLE_OPTIONS: { value: ColumnRole; label: string }[] = [
  { value: "email", label: "Email (обязательно)" },
  { value: "email_status", label: "Статус email (Active / Unsub...)" },
  { value: "rating", label: "Рейтинг (0–5)" },
  { value: "tags", label: "Теги (через запятую)" },
  { value: "added_at", label: "Дата добавления" },
  { value: "first_name", label: "Имя" },
  { value: "last_name", label: "Фамилия" },
  { value: "middle_name", label: "Отчество (по батькові)" },
  { value: "full_name", label: "ФИО (в одной колонке)" },
  { value: "phone", label: "Телефон" },
  { value: "extra", label: "Доп. поле (в JSON)" },
  { value: "ignore", label: "Игнорировать" },
];

function guessRatingFromFilename(filename: string): string {
  const m = filename.toLowerCase().match(/([0-5])\s*star/);
  return m ? m[1] : "none";
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} Б`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} КБ`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} МБ`;
}

export function FilesPage() {
  const [files, setFiles] = useState<SourceFile[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [importing, setImporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [activePreview, setActivePreview] = useState<FileUploadPreview | null>(
    null
  );
  const [mapping, setMapping] = useState<Record<string, ColumnRole>>({});
  const [updateMode, setUpdateMode] = useState<ImportUpdateMode>("update_changed");
  const [defaultRating, setDefaultRating] = useState<string>("none");
  const [defaultTags, setDefaultTags] = useState<string[]>([]);
  const [resetDefaultTags, setResetDefaultTags] = useState(false);
  const [existingTags, setExistingTags] = useState<string[]>([]);
  const [lastSummary, setLastSummary] = useState<ImportSummary | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const loadFiles = async () => {
    try {
      const [data, meta] = await Promise.all([
        api.listFiles(),
        api.getCustomerMetadata(),
      ]);
      setFiles(data.items);
      setExistingTags((meta.tags || []).map((t) => t.tag));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadFiles();
  }, []);

  const handleUpload = async (file: File) => {
    setError(null);
    setLastSummary(null);
    setUploading(true);
    try {
      const preview = await api.uploadFile(file);
      setActivePreview(preview);
      setMapping(preview.suggested_mapping);
      setDefaultRating(guessRatingFromFilename(preview.file.original_name));
      setDefaultTags([]);
      setResetDefaultTags(false);
      await loadFiles();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setUploading(false);
    }
  };

  const handleOpenExisting = async (
    fileId: number,
    opts?: { encoding?: string; delimiter?: string }
  ) => {
    setError(null);
    setLastSummary(null);
    try {
      const preview = await api.previewFile(fileId, opts);
      setActivePreview(preview);
      setMapping(preview.suggested_mapping);
      if (!opts) {
        setDefaultRating(guessRatingFromFilename(preview.file.original_name));
        setDefaultTags([]);
        setResetDefaultTags(false);
      }
      await loadFiles();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const handleRunImport = async () => {
    if (!activePreview) return;
    setError(null);
    setImporting(true);
    try {
      const summary = await api.executeImport(activePreview.file.id, {
        column_mapping: mapping,
        encoding: activePreview.file.encoding,
        delimiter: activePreview.file.delimiter,
        update_mode: updateMode,
        default_rating: defaultRating === "none" ? null : Number(defaultRating),
        default_tags: defaultTags,
        reset_default_tags: resetDefaultTags,
      });
      setLastSummary(summary);
      setActivePreview(null);
      await loadFiles();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setImporting(false);
    }
  };

  const handleDelete = async (fileId: number) => {
    if (!confirm("Удалить файл? Сами клиенты останутся в общей базе.")) return;
    try {
      await api.deleteFile(fileId);
      if (activePreview?.file.id === fileId) setActivePreview(null);
      await loadFiles();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  const hasEmailMapped = Object.values(mapping).includes("email");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground">
          Файлы и импорт клиентов
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Загрузите CSV-файл, настройте соответствие колонок и импортируйте базу с автоматической дедупликацией по email.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {lastSummary && (
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-emerald-200 bg-emerald-50 px-5 py-4">
          <div className="flex items-center gap-3">
            <CheckCircle2 className="h-5 w-5 text-emerald-600" />
            <div className="text-sm text-emerald-900">
              <span className="font-semibold">
                Импорт завершён за {lastSummary.duration_ms} мс!
              </span>{" "}
              Обработано строк:{" "}
              <b>{lastSummary.total_rows.toLocaleString("ru-RU")}</b> · Новых:{" "}
              <b>{lastSummary.imported_new.toLocaleString("ru-RU")}</b> ·
              Обновлено:{" "}
              <b>{lastSummary.updated_existing.toLocaleString("ru-RU")}</b> ·
              Всего дублей:{" "}
              <b>{lastSummary.merged_duplicates.toLocaleString("ru-RU")}</b> ·
              Пропущено:{" "}
              <b>{lastSummary.skipped_rows.toLocaleString("ru-RU")}</b>
            </div>
          </div>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setLastSummary(null)}
            className="text-emerald-700 hover:bg-emerald-100 hover:text-emerald-900"
          >
            Скрыть
          </Button>
        </div>
      )}

      {/* Upload Dropzone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragOver(false);
          const f = e.dataTransfer.files?.[0];
          if (f) handleUpload(f);
        }}
        onClick={() => inputRef.current?.click()}
        className={cn(
          "flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed p-8 text-center transition",
          dragOver
            ? "border-primary bg-accent/60"
            : "border-slate-300 bg-card hover:border-primary/60 hover:bg-muted/40"
        )}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".csv,.txt"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) handleUpload(f);
            e.target.value = "";
          }}
        />
        {uploading ? (
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
        ) : (
          <Upload className="h-8 w-8 text-primary" />
        )}
        <p className="mt-3 text-sm font-semibold text-foreground">
          {uploading
            ? "Анализ файла..."
            : "Перетащите CSV-файл сюда или нажмите для выбора"}
        </p>
        <p className="mt-1 text-xs text-muted-foreground">
          Автоопределение кодировки (UTF-8 / CP1251) и разделителя (, ; Tab) · Поддержка 100 000+ строк
        </p>
      </div>

      {/* Column Mapping Step */}
      {activePreview && (
        <div className="rounded-2xl border border-indigo-200 bg-card p-6 shadow-sm">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold text-foreground">
                Настройка колонок: {activePreview.file.original_name}
              </h2>
              <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
                <div className="inline-flex items-center gap-1.5">
                  <span>Кодировка:</span>
                  <Select
                    value={activePreview.file.encoding}
                    onValueChange={(val) =>
                      handleOpenExisting(activePreview.file.id, {
                        encoding: val,
                        delimiter: activePreview.file.delimiter,
                      })
                    }
                  >
                    <SelectTrigger className="h-7 w-[170px] text-xs font-medium">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="utf-8" className="text-xs">
                        UTF-8
                      </SelectItem>
                      <SelectItem value="utf-8-sig" className="text-xs">
                        UTF-8 BOM
                      </SelectItem>
                      <SelectItem value="cp1251" className="text-xs">
                        Windows-1251 (CP1251)
                      </SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                <div className="inline-flex items-center gap-1.5">
                  <span>Разделитель:</span>
                  <Select
                    value={activePreview.file.delimiter}
                    onValueChange={(val) =>
                      handleOpenExisting(activePreview.file.id, {
                        encoding: activePreview.file.encoding,
                        delimiter: val,
                      })
                    }
                  >
                    <SelectTrigger className="h-7 w-[165px] text-xs font-medium">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="," className="text-xs">
                        Запятая (,)
                      </SelectItem>
                      <SelectItem value=";" className="text-xs">
                        Точка с запятой (;)
                      </SelectItem>
                      <SelectItem value={"\t"} className="text-xs">
                        Табуляция (TAB)
                      </SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                <span>
                  Примерно строк:{" "}
                  <b className="text-foreground">
                    {activePreview.file.total_rows.toLocaleString("ru-RU")}
                  </b>
                </span>
              </div>
              <div className="mt-2.5 flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
                <div className="inline-flex items-center gap-1.5">
                  <span>Если email уже есть в базе:</span>
                  <Select
                    value={updateMode}
                    onValueChange={(val) =>
                      setUpdateMode(val as ImportUpdateMode)
                    }
                  >
                    <SelectTrigger className="h-7 w-[250px] text-xs font-medium">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="update_changed" className="text-xs">
                        Обновлять изменившиеся поля (рекомендуется)
                      </SelectItem>
                      <SelectItem value="fill_empty" className="text-xs">
                        Только дополнять пустые поля
                      </SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                <div className="inline-flex items-center gap-1.5">
                  <span>Рейтинг по умолчанию:</span>
                  <Select
                    value={defaultRating}
                    onValueChange={setDefaultRating}
                  >
                    <SelectTrigger className="h-7 w-[155px] text-xs font-medium">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="none" className="text-xs">
                        Не задавать
                      </SelectItem>
                      {[5, 4, 3, 2, 1, 0].map((r) => (
                        <SelectItem
                          key={r}
                          value={String(r)}
                          className="text-xs"
                        >
                          {r} {"★".repeat(r)}
                          {"☆".repeat(5 - r)}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <div className="mt-2.5 flex flex-wrap items-start gap-2 text-xs text-muted-foreground">
                <span className="pt-1.5">Теги для всех строк файла:</span>
                <div className="min-w-[280px] flex-1 max-w-xl space-y-2">
                  <TagInput
                    value={defaultTags}
                    onChange={setDefaultTags}
                    suggestions={existingTags}
                    placeholder="Введите теги через Enter или запятую..."
                    compact
                  />
                  {defaultTags.length > 0 && (
                    <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-foreground">
                      <Checkbox
                        checked={resetDefaultTags}
                        onCheckedChange={(v) => setResetDefaultTags(Boolean(v))}
                      />
                      <span>
                        Сбросить эти теги у остальных клиентов перед импортом
                        (удобно для обновления{" "}
                        <code className="rounded bg-muted px-1 py-0.5 text-[11px]">
                          active
                        </code>
                        )
                      </span>
                    </label>
                  )}
                </div>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setActivePreview(null)}
              >
                Отмена
              </Button>
              <Button
                size="sm"
                disabled={!hasEmailMapped || importing}
                onClick={handleRunImport}
              >
                {importing ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Play className="h-4 w-4" />
                )}
                {importing ? "Импортируем..." : "Запустить импорт"}
              </Button>
            </div>
          </div>

          {!hasEmailMapped && (
            <div className="mb-4 rounded-xl bg-amber-50 px-3.5 py-2 text-xs font-medium text-amber-800">
              Укажите хотя бы одну колонку как «Email (обязательно)» для запуска импорта.
            </div>
          )}

          <div className="overflow-x-auto rounded-xl border border-border">
            <table className="min-w-full divide-y divide-border text-xs">
              <thead className="bg-muted/60">
                <tr>
                  {activePreview.file.headers.map((header) => {
                    const role = mapping[header] || "ignore";
                    return (
                      <th
                        key={header}
                        className="min-w-[185px] px-3 py-3 text-left align-top"
                      >
                        <div className="mb-1.5 font-semibold text-foreground">
                          {header}
                        </div>
                        <Select
                          value={role}
                          onValueChange={(val) =>
                            setMapping((prev) => ({
                              ...prev,
                              [header]: val as ColumnRole,
                            }))
                          }
                        >
                          <SelectTrigger
                            className={cn(
                              "h-8 w-full text-xs font-medium",
                              role === "email" &&
                                "border-indigo-400 bg-indigo-50 text-indigo-800 hover:bg-indigo-100/70",
                              role === "ignore" &&
                                "bg-muted text-muted-foreground"
                            )}
                          >
                            <SelectValue />
                          </SelectTrigger>
                          <SelectContent>
                            {ROLE_OPTIONS.map((opt) => (
                              <SelectItem
                                key={opt.value}
                                value={opt.value}
                                className="text-xs"
                              >
                                {opt.label}
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60 bg-card">
                {activePreview.preview_rows.map((row, rIdx) => (
                  <tr key={rIdx} className="hover:bg-muted/40">
                    {row.map((cell, cIdx) => (
                      <td
                        key={cIdx}
                        className="max-w-[220px] truncate px-3 py-2 text-slate-600"
                        title={cell}
                      >
                        {cell || <span className="text-slate-300">—</span>}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Files List */}
      <div className="rounded-2xl border border-border bg-card">
        <div className="border-b border-border/70 px-5 py-4">
          <h2 className="text-sm font-semibold text-foreground">
            Загруженные файлы ({files.length})
          </h2>
        </div>

        {loading ? (
          <div className="p-8 text-center text-sm text-muted-foreground">
            Загрузка...
          </div>
        ) : files.length === 0 ? (
          <div className="p-10 text-center text-sm text-muted-foreground">
            Файлов пока нет. Загрузите первый CSV выше.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-border/70 text-sm">
              <thead className="bg-muted/50 text-xs font-medium text-muted-foreground">
                <tr>
                  <th className="px-5 py-3 text-left">Файл</th>
                  <th className="px-4 py-3 text-left">Статус</th>
                  <th className="px-4 py-3 text-right">Строк</th>
                  <th className="px-4 py-3 text-right">Новых</th>
                  <th className="px-4 py-3 text-right">Обновлено</th>
                  <th className="px-4 py-3 text-right">Дублей</th>
                  <th className="px-4 py-3 text-right">Пропущено</th>
                  <th className="px-4 py-3 text-right">Время</th>
                  <th className="px-5 py-3 text-right">Действия</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/60">
                {files.map((f) => (
                  <tr key={f.id} className="hover:bg-muted/30">
                    <td className="px-5 py-3.5">
                      <div className="flex items-center gap-2.5">
                        <FileSpreadsheet className="h-4 w-4 shrink-0 text-emerald-600" />
                        <div>
                          <div className="font-medium text-foreground">
                            {f.original_name}
                          </div>
                          <div className="text-xs text-muted-foreground">
                            {formatBytes(f.file_size)} · {f.headers.length}{" "}
                            колонок · {f.encoding}
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3.5">
                      <Badge
                        variant={
                          f.status === "completed"
                            ? "success"
                            : f.status === "failed"
                              ? "destructive"
                              : "warning"
                        }
                      >
                        {f.status === "completed"
                          ? "Импортирован"
                          : f.status === "failed"
                            ? "Ошибка"
                            : "Ожидает маппинга"}
                      </Badge>
                    </td>
                    <td className="px-4 py-3.5 text-right tabular-nums text-foreground">
                      {f.total_rows.toLocaleString("ru-RU")}
                    </td>
                    <td className="px-4 py-3.5 text-right tabular-nums font-medium text-emerald-700">
                      {f.imported_new.toLocaleString("ru-RU")}
                    </td>
                    <td className="px-4 py-3.5 text-right tabular-nums font-medium text-indigo-700">
                      {(f.updated_existing ?? 0).toLocaleString("ru-RU")}
                    </td>
                    <td className="px-4 py-3.5 text-right tabular-nums text-amber-700">
                      {f.merged_duplicates.toLocaleString("ru-RU")}
                    </td>
                    <td className="px-4 py-3.5 text-right tabular-nums text-muted-foreground">
                      {f.skipped_rows.toLocaleString("ru-RU")}
                    </td>
                    <td className="px-4 py-3.5 text-right tabular-nums text-muted-foreground">
                      {f.duration_ms ? `${f.duration_ms} мс` : "—"}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => handleOpenExisting(f.id)}
                        >
                          {f.status === "completed" ? "Реимпорт" : "Настроить"}
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          onClick={() => handleDelete(f.id)}
                          className="text-muted-foreground hover:bg-rose-50 hover:text-rose-600"
                          title="Удалить файл"
                        >
                          <Trash2 className="h-4 w-4" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
