import { useEffect, useState } from "react";
import {
  BookPlus,
  Download,
  Edit3,
  Eye,
  Filter,
  Plus,
  Trash2,
} from "lucide-react";
import { api } from "@/api/client";
import { FilterBuilderPanel } from "@/components/FilterBuilderPanel";
import { Modal } from "@/components/Modal";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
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
  FilterGroup,
  PaginatedCustomers,
  Segment,
  SourceFile,
} from "@/types";

export function SegmentsPage() {
  const [segments, setSegments] = useState<Segment[]>([]);
  const [files, setFiles] = useState<SourceFile[]>([]);
  const [addressBooks, setAddressBooks] = useState<AddressBook[]>([]);
  const [extraKeys, setExtraKeys] = useState<string[]>([]);
  const [emailStatuses, setEmailStatuses] = useState<
    { status: string; count: number }[]
  >([]);
  const [availableTags, setAvailableTags] = useState<
    { tag: string; count: number }[]
  >([]);
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState<string | null>(null);

  // Create / Edit modal
  const [editorOpen, setEditorOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [filterRules, setFilterRules] = useState<FilterGroup>({
    match: "AND",
    conditions: [{ field: "email_domain", operator: "eq", value: "gmail.com" }],
  });

  // Preview customers modal
  const [previewSegment, setPreviewSegment] = useState<Segment | null>(null);
  const [previewData, setPreviewData] = useState<PaginatedCustomers | null>(null);

  // Add segment to address book modal
  const [pushSegment, setPushSegment] = useState<Segment | null>(null);
  const [targetBookId, setTargetBookId] = useState("");

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3500);
  };

  const loadAll = async () => {
    setLoading(true);
    try {
      const [segs, f, ab, meta] = await Promise.all([
        api.listSegments(),
        api.listFiles(),
        api.listAddressBooks(),
        api.getCustomerMetadata(),
      ]);
      setSegments(segs.items);
      setFiles(f.items);
      setAddressBooks(ab.items);
      setExtraKeys(meta.extra_keys);
      setEmailStatuses(meta.email_statuses || []);
      setAvailableTags(meta.tags || []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const openCreate = () => {
    setEditingId(null);
    setName("");
    setDescription("");
    setFilterRules({
      match: "AND",
      conditions: [{ field: "email_domain", operator: "eq", value: "" }],
    });
    setEditorOpen(true);
  };

  const openEdit = (seg: Segment) => {
    setEditingId(seg.id);
    setName(seg.name);
    setDescription(seg.description);
    setFilterRules(seg.filter_rules);
    setEditorOpen(true);
  };

  const handleSave = async () => {
    if (!name.trim()) return;
    if (editingId) {
      await api.updateSegment(editingId, {
        name,
        description,
        filter_rules: filterRules,
      });
      showToast("Сегмент обновлён");
    } else {
      await api.createSegment({
        name,
        description,
        filter_rules: filterRules,
      });
      showToast("Сегмент создан");
    }
    setEditorOpen(false);
    loadAll();
  };

  const handleDelete = async (seg: Segment) => {
    if (!confirm(`Удалить сегмент «${seg.name}»?`)) return;
    await api.deleteSegment(seg.id);
    showToast("Сегмент удалён");
    loadAll();
  };

  const openPreview = async (seg: Segment) => {
    setPreviewSegment(seg);
    setPreviewData(null);
    const res = await api.getSegmentCustomers(seg.id, 1, 50);
    setPreviewData(res);
  };

  const handlePushToBook = async () => {
    if (!pushSegment || !targetBookId) return;
    const res = await api.addCustomersFromSegment(
      Number(targetBookId),
      pushSegment.id
    );
    setPushSegment(null);
    setTargetBookId("");
    showToast(
      `Добавлено ${res.added.toLocaleString("ru-RU")} клиентов в «${res.book.name}»`
    );
    loadAll();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            Динамические сегменты
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Сегменты автоматически пересчитываются при импорте новых файлов и могут отправляться в адресные книги.
          </p>
        </div>
        <Button onClick={openCreate}>
          <Plus className="h-4 w-4" />
          Создать сегмент
        </Button>
      </div>

      {toast && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm font-medium text-emerald-800">
          {toast}
        </div>
      )}

      {loading ? (
        <div className="py-12 text-center text-sm text-muted-foreground">
          Загрузка сегментов...
        </div>
      ) : segments.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-card py-14 text-center">
          <Filter className="h-9 w-9 text-slate-300" />
          <p className="mt-3 text-sm font-semibold text-foreground">
            Пока нет сохранённых сегментов
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            Создайте правило фильтрации здесь или сохраните фильтр прямо из «Базы клиентов».
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {segments.map((seg) => (
            <div
              key={seg.id}
              className="flex flex-col justify-between rounded-2xl border border-border bg-card p-5 shadow-2xs"
            >
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h3 className="text-base font-semibold text-foreground">
                      {seg.name}
                    </h3>
                    {seg.description && (
                      <p className="mt-0.5 text-xs text-muted-foreground">
                        {seg.description}
                      </p>
                    )}
                  </div>
                  <Badge className="shrink-0 rounded-full px-3 py-1 font-bold">
                    {seg.customers_count.toLocaleString("ru-RU")} чел.
                  </Badge>
                </div>

                <div className="mt-3 flex flex-wrap gap-1.5">
                  <Badge variant="secondary" className="text-[11px] font-semibold">
                    {seg.filter_rules.match === "OR" ? "ИЛИ" : "И"}
                  </Badge>
                  {seg.filter_rules.conditions.map((c, idx) => (
                    <Badge key={idx} variant="warning" className="text-[11px]">
                      {c.field} {c.operator}{" "}
                      {c.value !== null && c.value !== undefined && c.value !== ""
                        ? `"${c.value}"`
                        : ""}
                    </Badge>
                  ))}
                </div>
              </div>

              <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-border/70 pt-3.5">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => openPreview(seg)}
                >
                  <Eye className="h-3.5 w-3.5" />
                  Просмотр
                </Button>
                <Button
                  variant="soft"
                  size="sm"
                  onClick={() => setPushSegment(seg)}
                >
                  <BookPlus className="h-3.5 w-3.5" />
                  В адресную книгу
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => api.exportSegment(seg.id, seg.name, "csv")}
                >
                  <Download className="h-3.5 w-3.5" />
                  CSV
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => api.exportSegment(seg.id, seg.name, "txt")}
                >
                  <Download className="h-3.5 w-3.5" />
                  TXT
                </Button>

                <div className="ml-auto flex items-center gap-1">
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => openEdit(seg)}
                    className="text-muted-foreground hover:text-foreground"
                    title="Редактировать"
                  >
                    <Edit3 className="h-4 w-4" />
                  </Button>
                  <Button
                    variant="ghost"
                    size="icon"
                    onClick={() => handleDelete(seg)}
                    className="text-muted-foreground hover:bg-rose-50 hover:text-rose-600"
                    title="Удалить"
                  >
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Editor Modal */}
      <Modal
        open={editorOpen}
        title={editingId ? "Редактировать сегмент" : "Новый динамический сегмент"}
        onClose={() => setEditorOpen(false)}
        maxWidth="max-w-2xl"
      >
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-foreground">
                Название
              </label>
              <Input
                type="text"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Например: VIP Киев"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-foreground">
                Описание
              </label>
              <Input
                type="text"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Краткая заметка..."
              />
            </div>
          </div>

          <FilterBuilderPanel
            value={filterRules}
            onChange={setFilterRules}
            files={files}
            addressBooks={addressBooks}
            extraKeys={extraKeys}
            emailStatuses={emailStatuses}
            availableTags={availableTags}
            compact
          />

          <div className="flex justify-end gap-2 pt-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setEditorOpen(false)}
            >
              Отмена
            </Button>
            <Button size="sm" onClick={handleSave} disabled={!name.trim()}>
              Сохранить
            </Button>
          </div>
        </div>
      </Modal>

      {/* Preview Modal */}
      <Modal
        open={!!previewSegment}
        title={`Клиенты сегмента: ${previewSegment?.name ?? ""}`}
        onClose={() => setPreviewSegment(null)}
        maxWidth="max-w-3xl"
      >
        {!previewData ? (
          <div className="py-8 text-center text-sm text-muted-foreground">
            Загрузка...
          </div>
        ) : (
          <div className="space-y-3">
            <div className="text-xs text-muted-foreground">
              Всего в сегменте:{" "}
              <b className="text-foreground">
                {previewData.total.toLocaleString("ru-RU")}
              </b>{" "}
              (показаны первые {previewData.items.length})
            </div>
            <div className="overflow-x-auto rounded-xl border border-border">
              <table className="min-w-full divide-y divide-border/70 text-xs">
                <thead className="bg-muted/50 text-muted-foreground">
                  <tr>
                    <th className="px-3 py-2 text-left">Email</th>
                    <th className="px-3 py-2 text-left">ФИО</th>
                    <th className="px-3 py-2 text-left">Телефон</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/60">
                  {previewData.items.map((c) => (
                    <tr key={c.id}>
                      <td className="px-3 py-2 font-medium text-foreground">
                        {c.email}
                      </td>
                      <td className="px-3 py-2 text-slate-600">
                        {[c.last_name, c.first_name, c.middle_name]
                          .filter(Boolean)
                          .join(" ") || "—"}
                      </td>
                      <td className="px-3 py-2 text-slate-600">
                        {c.phone || "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Modal>

      {/* Push to Address Book Modal */}
      <Modal
        open={!!pushSegment}
        title={`Добавить сегмент «${pushSegment?.name ?? ""}» в адресную книгу`}
        onClose={() => setPushSegment(null)}
      >
        <div className="space-y-4">
          <p className="text-xs text-muted-foreground">
            Все клиенты из этого сегмента (
            <b className="text-foreground">
              {pushSegment?.customers_count.toLocaleString("ru-RU")}
            </b>
            ) будут добавлены в выбранную адресную книгу без дублей.
          </p>
          <Select
            value={targetBookId || undefined}
            onValueChange={setTargetBookId}
          >
            <SelectTrigger>
              <SelectValue placeholder="Выберите адресную книгу..." />
            </SelectTrigger>
            <SelectContent>
              {addressBooks.map((ab) => (
                <SelectItem key={ab.id} value={String(ab.id)}>
                  {ab.name} ({ab.customers_count.toLocaleString("ru-RU")})
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <div className="flex justify-end gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setPushSegment(null)}
            >
              Отмена
            </Button>
            <Button
              size="sm"
              onClick={handlePushToBook}
              disabled={!targetBookId}
            >
              Добавить в книгу
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
