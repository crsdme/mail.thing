import { useCallback, useEffect, useState } from "react";
import {
  BookPlus,
  BookmarkPlus,
  ChevronLeft,
  ChevronRight,
  Download,
  Filter,
  Search,
  Tag,
  Trash2,
} from "lucide-react";
import { api } from "@/api/client";
import { FilterBuilderPanel } from "@/components/FilterBuilderPanel";
import { Modal } from "@/components/Modal";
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
import { Textarea } from "@/components/ui/textarea";
import {
  EmailErrorBadge,
  EmailStatusBadge,
  RatingStars,
  formatDateShort,
} from "@/lib/status";
import type {
  AddressBook,
  FilterGroup,
  PaginatedCustomers,
  SourceFile,
} from "@/types";

export function CustomersPage() {
  const [data, setData] = useState<PaginatedCustomers | null>(null);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);

  const [showFilters, setShowFilters] = useState(false);
  const [filterDraft, setFilterDraft] = useState<FilterGroup>({
    match: "AND",
    conditions: [],
  });
  const [appliedFilter, setAppliedFilter] = useState<FilterGroup>({
    match: "AND",
    conditions: [],
  });

  const [files, setFiles] = useState<SourceFile[]>([]);
  const [addressBooks, setAddressBooks] = useState<AddressBook[]>([]);
  const [extraKeys, setExtraKeys] = useState<string[]>([]);
  const [emailStatuses, setEmailStatuses] = useState<
    { status: string; count: number }[]
  >([]);
  const [availableTags, setAvailableTags] = useState<
    { tag: string; count: number }[]
  >([]);
  const [sendableTab, setSendableTab] = useState<"all" | "yes" | "no" | "errors">("all");
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [toast, setToast] = useState<string | null>(null);

  // Modals
  const [saveSegmentOpen, setSaveSegmentOpen] = useState(false);
  const [segmentName, setSegmentName] = useState("");
  const [segmentDesc, setSegmentDesc] = useState("");

  const [addToBookOpen, setAddToBookOpen] = useState(false);
  const [targetBookId, setTargetBookId] = useState<string>("");
  const [addMode, setAddMode] = useState<"selected" | "filtered">("filtered");
  const [deleteAllOpen, setDeleteAllOpen] = useState(false);
  const [deletingAll, setDeletingAll] = useState(false);

  const [tagsModalOpen, setTagsModalOpen] = useState(false);
  const [tagsAddList, setTagsAddList] = useState<string[]>([]);
  const [tagsRemoveList, setTagsRemoveList] = useState<string[]>([]);
  const [tagsMode, setTagsMode] = useState<"selected" | "filtered">("filtered");

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3500);
  };

  useEffect(() => {
    Promise.all([
      api.listFiles(),
      api.listAddressBooks(),
      api.getCustomerMetadata(),
    ]).then(([f, ab, meta]) => {
      setFiles(f.items);
      setAddressBooks(ab.items);
      setExtraKeys(meta.extra_keys);
      setEmailStatuses(meta.email_statuses || []);
      setAvailableTags(meta.tags || []);
    });
  }, []);

  const buildEffectiveFilter = useCallback((): FilterGroup | null => {
    const conditions = [...appliedFilter.conditions];
    if (sendableTab === "errors") {
      conditions.push({
        field: "email_quality",
        operator: "eq",
        value: "invalid",
      });
    } else if (sendableTab !== "all") {
      conditions.push({
        field: "can_send",
        operator: "eq",
        value: sendableTab,
      });
    }
    if (conditions.length === 0) return null;
    return { match: appliedFilter.match, conditions };
  }, [appliedFilter, sendableTab]);

  const fetchCustomers = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.queryCustomers({
        search: appliedSearch || undefined,
        filter_rules: buildEffectiveFilter(),
        page,
        page_size: pageSize,
      });
      setData(res);
      setSelectedIds([]);
    } finally {
      setLoading(false);
    }
  }, [appliedSearch, buildEffectiveFilter, page, pageSize]);

  useEffect(() => {
    fetchCustomers();
  }, [fetchCustomers]);

  const applyFilters = () => {
    setPage(1);
    setAppliedSearch(search);
    setAppliedFilter({ ...filterDraft });
  };

  const resetFilters = () => {
    const empty: FilterGroup = { match: "AND", conditions: [] };
    setSearch("");
    setAppliedSearch("");
    setFilterDraft(empty);
    setAppliedFilter(empty);
    setSendableTab("all");
    setPage(1);
  };

  const allSelected =
    !!data?.items.length && selectedIds.length === data.items.length;

  const toggleSelectAll = () => {
    if (!data) return;
    if (allSelected) {
      setSelectedIds([]);
    } else {
      setSelectedIds(data.items.map((c) => c.id));
    }
  };

  const toggleSelect = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleSaveSegment = async () => {
    if (!segmentName.trim()) return;
    const conditions = [...filterDraft.conditions];
    if (sendableTab === "errors" && !conditions.some((c) => c.field === "email_quality")) {
      conditions.push({ field: "email_quality", operator: "eq", value: "invalid" });
    } else if (
      (sendableTab === "yes" || sendableTab === "no") &&
      !conditions.some((c) => c.field === "can_send")
    ) {
      conditions.push({ field: "can_send", operator: "eq", value: sendableTab });
    }
    await api.createSegment({
      name: segmentName,
      description: segmentDesc,
      filter_rules: { match: filterDraft.match, conditions },
    });
    setSaveSegmentOpen(false);
    setSegmentName("");
    setSegmentDesc("");
    showToast("Сегмент сохранён!");
  };

  const handleAddToBook = async () => {
    const bookId = Number(targetBookId);
    if (!bookId) return;
    const res =
      addMode === "selected" && selectedIds.length > 0
        ? await api.addCustomersByIds(bookId, selectedIds)
        : await api.addCustomersByFilter(bookId, {
            search: appliedSearch || undefined,
            filter_rules: buildEffectiveFilter(),
          });
    setAddToBookOpen(false);
    showToast(`Добавлено в адресную книгу: ${res.added.toLocaleString("ru-RU")}`);
    fetchCustomers();
    const updatedBooks = await api.listAddressBooks();
    setAddressBooks(updatedBooks.items);
  };

  const handleDeleteSelected = async () => {
    if (
      !selectedIds.length ||
      !confirm(`Удалить выбранных клиентов (${selectedIds.length}) из базы?`)
    )
      return;
    await api.deleteCustomers(selectedIds);
    showToast(`Удалено клиентов: ${selectedIds.length}`);
    fetchCustomers();
  };

  const handleDeleteAllFiltered = async () => {
    setDeletingAll(true);
    try {
      const res = await api.deleteCustomersByFilter({
        search: appliedSearch || undefined,
        filter_rules: buildEffectiveFilter(),
      });
      setDeleteAllOpen(false);
      showToast(`Удалено клиентов: ${res.deleted.toLocaleString("ru-RU")}`);
      setPage(1);
      fetchCustomers();
    } finally {
      setDeletingAll(false);
    }
  };

  const handleApplyTags = async () => {
    if (!tagsAddList.length && !tagsRemoveList.length) return;
    const res = await api.bulkUpdateTags({
      add_tags: tagsAddList,
      remove_tags: tagsRemoveList,
      customer_ids:
        tagsMode === "selected" && selectedIds.length > 0 ? selectedIds : null,
      search: appliedSearch || undefined,
      filter_rules: buildEffectiveFilter(),
    });
    setTagsModalOpen(false);
    setTagsAddList([]);
    setTagsRemoveList([]);
    showToast(`Теги обновлены у ${res.updated.toLocaleString("ru-RU")} клиентов`);
    fetchCustomers();
    const meta = await api.getCustomerMetadata();
    setAvailableTags(meta.tags || []);
  };

  const handleExport = (format: "csv" | "txt") => {
    api.exportCustomers({
      format,
      search: appliedSearch || undefined,
      filter_rules: buildEffectiveFilter(),
    });
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            База клиентов
          </h1>
          <p className="mt-0.5 text-sm text-muted-foreground">
            Найдено:{" "}
            <b className="text-foreground">
              {(data?.total ?? 0).toLocaleString("ru-RU")}
            </b>{" "}
            контактов
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            size="sm"
            onClick={() => {
              setAddMode(selectedIds.length > 0 ? "selected" : "filtered");
              setAddToBookOpen(true);
            }}
            disabled={!data || data.total === 0}
          >
            <BookPlus className="h-4 w-4" />
            В адресную книгу
            {selectedIds.length > 0
              ? ` (${selectedIds.length})`
              : " (всех по фильтру)"}
          </Button>

          <Button
            variant="outline"
            size="sm"
            onClick={() => {
              setTagsMode(selectedIds.length > 0 ? "selected" : "filtered");
              setTagsAddList([]);
              setTagsRemoveList([]);
              setTagsModalOpen(true);
            }}
            disabled={!data || data.total === 0}
          >
            <Tag className="h-3.5 w-3.5 text-indigo-600" />
            Теги
          </Button>

          <Button
            variant="outline"
            size="sm"
            onClick={() => setSaveSegmentOpen(true)}
          >
            <BookmarkPlus className="h-4 w-4 text-amber-600" />
            Сохранить как сегмент
          </Button>

          <Button
            variant="outline"
            size="sm"
            onClick={() => handleExport("csv")}
            disabled={!data || data.total === 0}
          >
            <Download className="h-3.5 w-3.5" />
            CSV
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => handleExport("txt")}
            disabled={!data || data.total === 0}
          >
            <Download className="h-3.5 w-3.5" />
            TXT (emails)
          </Button>
        </div>
      </div>

      {toast && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm font-medium text-emerald-800">
          {toast}
        </div>
      )}

      {/* Search & Filter Toolbar */}
      <div className="space-y-3 rounded-2xl border border-border bg-card p-4">
        <div className="flex flex-wrap items-center gap-2.5">
          <div className="inline-flex rounded-lg border border-border bg-muted/60 p-0.5 text-xs">
            {(
              [
                { id: "all", label: "Все" },
                { id: "yes", label: "Можно слать" },
                { id: "no", label: "Стоп-лист" },
                { id: "errors", label: "Ошибки email" },
              ] as const
            ).map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => {
                  setSendableTab(tab.id);
                  setPage(1);
                }}
                className={`cursor-pointer rounded-md px-2.5 py-1.5 font-medium transition ${
                  sendableTab === tab.id
                    ? tab.id === "no" || tab.id === "errors"
                      ? "bg-rose-600 text-white"
                      : tab.id === "yes"
                        ? "bg-emerald-600 text-white"
                        : "bg-card text-foreground shadow-2xs"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <div className="relative min-w-[220px] flex-1">
            <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && applyFilters()}
              placeholder="Поиск по email, имени, фамилии, телефону..."
              className="pl-9"
            />
          </div>

          <Button
            variant={
              showFilters || appliedFilter.conditions.length > 0
                ? "soft"
                : "outline"
            }
            size="sm"
            onClick={() => setShowFilters((s) => !s)}
          >
            <Filter className="h-3.5 w-3.5" />
            Фильтры
            {appliedFilter.conditions.length > 0 && (
              <span className="rounded-full bg-primary px-1.5 py-0.5 text-[10px] text-primary-foreground">
                {appliedFilter.conditions.length}
              </span>
            )}
          </Button>

          <Button
            size="sm"
            onClick={applyFilters}
            className="bg-slate-900 text-white hover:bg-slate-800"
          >
            Применить
          </Button>

          {(appliedSearch || appliedFilter.conditions.length > 0) && (
            <Button variant="ghost" size="sm" onClick={resetFilters}>
              Сбросить
            </Button>
          )}

          {selectedIds.length > 0 ? (
            <Button
              variant="destructive"
              size="sm"
              onClick={handleDeleteSelected}
              className="ml-auto"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Удалить выбранных ({selectedIds.length})
            </Button>
          ) : (
            data &&
            data.total > 0 && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => setDeleteAllOpen(true)}
                className="ml-auto border-rose-200 text-rose-700 hover:bg-rose-50 hover:text-rose-800"
              >
                <Trash2 className="h-3.5 w-3.5" />
                {appliedSearch ||
                appliedFilter.conditions.length > 0 ||
                sendableTab !== "all"
                  ? `Удалить по фильтру (${data.total.toLocaleString("ru-RU")})`
                  : `Очистить базу (${data.total.toLocaleString("ru-RU")})`}
              </Button>
            )
          )}
        </div>

        {showFilters && (
          <FilterBuilderPanel
            value={filterDraft}
            onChange={setFilterDraft}
            files={files}
            addressBooks={addressBooks}
            extraKeys={extraKeys}
            emailStatuses={emailStatuses}
            availableTags={availableTags}
          />
        )}
      </div>

      {/* Table */}
      <div className="overflow-hidden rounded-2xl border border-border bg-card">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-border/70 text-sm">
            <thead className="bg-muted/50 text-xs font-medium text-muted-foreground">
              <tr>
                <th className="w-10 px-4 py-3 text-left">
                  <Checkbox
                    checked={allSelected}
                    onCheckedChange={toggleSelectAll}
                    aria-label="Выбрать всех на странице"
                  />
                </th>
                <th className="px-4 py-3 text-left">Email</th>
                <th className="px-4 py-3 text-left">Статус</th>
                <th className="px-4 py-3 text-left">Рейтинг</th>
                <th className="px-4 py-3 text-left">Теги</th>
                <th className="px-4 py-3 text-left">ФИО</th>
                <th className="px-4 py-3 text-left">Телефон</th>
                <th className="px-4 py-3 text-left">Добавлен</th>
                <th className="px-4 py-3 text-left">Файлы / Книги</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border/60">
              {loading ? (
                <tr>
                  <td
                    colSpan={9}
                    className="py-12 text-center text-muted-foreground"
                  >
                    Загрузка клиентов...
                  </td>
                </tr>
              ) : !data || data.items.length === 0 ? (
                <tr>
                  <td
                    colSpan={9}
                    className="py-12 text-center text-muted-foreground"
                  >
                    Клиенты не найдены
                  </td>
                </tr>
              ) : (
                data.items.map((c) => {
                  const fullName = [c.last_name, c.first_name, c.middle_name]
                    .filter(Boolean)
                    .join(" ");
                  const isSelected = selectedIds.includes(c.id);
                  return (
                    <tr
                      key={c.id}
                      className={
                        isSelected ? "bg-accent/30" : "hover:bg-muted/30"
                      }
                    >
                      <td className="px-4 py-3">
                        <Checkbox
                          checked={isSelected}
                          onCheckedChange={() => toggleSelect(c.id)}
                          aria-label={`Выбрать ${c.email}`}
                        />
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-foreground">
                          {c.email}
                        </div>
                        <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[11px] text-muted-foreground">
                          <span>@{c.email_domain}</span>
                          <EmailErrorBadge error={c.email_error} />
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <EmailStatusBadge status={c.email_status} />
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap">
                        <RatingStars rating={c.rating} />
                      </td>
                      <td className="max-w-[200px] px-4 py-3">
                        {c.tags && c.tags.length > 0 ? (
                          <div className="flex flex-wrap gap-1">
                            {c.tags.slice(0, 3).map((t) => (
                              <Badge
                                key={t}
                                variant="default"
                                className="text-[11px]"
                              >
                                {t}
                              </Badge>
                            ))}
                            {c.tags.length > 3 && (
                              <span className="text-[11px] text-muted-foreground">
                                +{c.tags.length - 3}
                              </span>
                            )}
                          </div>
                        ) : (
                          <span className="text-slate-300">—</span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-slate-700">
                        {fullName || <span className="text-slate-300">—</span>}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap text-slate-700">
                        {c.phone || <span className="text-slate-300">—</span>}
                      </td>
                      <td className="px-4 py-3 whitespace-nowrap text-xs tabular-nums text-muted-foreground">
                        {formatDateShort(c.added_at || c.created_at)}
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex flex-wrap gap-1">
                          {c.source_files.map((sf) => (
                            <Badge
                              key={`f-${sf.id}`}
                              variant="success"
                              className="text-[11px]"
                            >
                              {sf.name}
                            </Badge>
                          ))}
                          {c.address_books.map((ab) => (
                            <Badge
                              key={`ab-${ab.id}`}
                              variant="info"
                              className="text-[11px]"
                            >
                              {ab.name}
                            </Badge>
                          ))}
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {data && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border/70 px-4 py-3 text-xs text-muted-foreground">
            <div className="flex items-center gap-2">
              <span>Показывать по:</span>
              <Select
                value={String(pageSize)}
                onValueChange={(val) => {
                  setPageSize(Number(val));
                  setPage(1);
                }}
              >
                <SelectTrigger className="h-8 w-[76px] text-xs">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {[25, 50, 100, 250].map((sz) => (
                    <SelectItem key={sz} value={String(sz)} className="text-xs">
                      {sz}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="flex items-center gap-2">
              <span>
                Страница <b className="text-foreground">{data.page}</b> из{" "}
                <b className="text-foreground">{data.total_pages}</b>
              </span>
              <Button
                variant="outline"
                size="icon"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft className="h-4 w-4" />
              </Button>
              <Button
                variant="outline"
                size="icon"
                disabled={page >= data.total_pages}
                onClick={() => setPage((p) => p + 1)}
              >
                <ChevronRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        )}
      </div>

      {/* Save as Segment Modal */}
      <Modal
        open={saveSegmentOpen}
        title="Сохранить фильтр как динамический сегмент"
        onClose={() => setSaveSegmentOpen(false)}
      >
        <div className="space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-foreground">
              Название сегмента
            </label>
            <Input
              type="text"
              value={segmentName}
              onChange={(e) => setSegmentName(e.target.value)}
              placeholder="Например: Gmail клиенты с телефоном"
            />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-medium text-foreground">
              Описание (необязательно)
            </label>
            <Textarea
              rows={2}
              value={segmentDesc}
              onChange={(e) => setSegmentDesc(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setSaveSegmentOpen(false)}
            >
              Отмена
            </Button>
            <Button
              size="sm"
              onClick={handleSaveSegment}
              disabled={!segmentName.trim()}
            >
              Сохранить сегмент
            </Button>
          </div>
        </div>
      </Modal>

      {/* Add to Address Book Modal */}
      <Modal
        open={addToBookOpen}
        title="Добавить клиентов в адресную книгу"
        onClose={() => setAddToBookOpen(false)}
      >
        <div className="space-y-4">
          {selectedIds.length > 0 && (
            <div className="flex gap-1.5 rounded-xl bg-muted p-1 text-xs">
              <button
                onClick={() => setAddMode("selected")}
                className={`flex-1 cursor-pointer rounded-lg py-2 font-medium transition ${
                  addMode === "selected"
                    ? "bg-card text-primary shadow-2xs"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                Выбранных ({selectedIds.length})
              </button>
              <button
                onClick={() => setAddMode("filtered")}
                className={`flex-1 cursor-pointer rounded-lg py-2 font-medium transition ${
                  addMode === "filtered"
                    ? "bg-card text-primary shadow-2xs"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                Всех по фильтру ({(data?.total ?? 0).toLocaleString("ru-RU")})
              </button>
            </div>
          )}

          <div>
            <label className="mb-1.5 block text-xs font-medium text-foreground">
              Выберите адресную книгу
            </label>
            {addressBooks.length === 0 ? (
              <p className="text-xs text-amber-700">
                Сначала создайте адресную книгу в разделе «Адресные книги».
              </p>
            ) : (
              <Select
                value={targetBookId || undefined}
                onValueChange={setTargetBookId}
              >
                <SelectTrigger>
                  <SelectValue placeholder="Выберите книгу..." />
                </SelectTrigger>
                <SelectContent>
                  {addressBooks.map((ab) => (
                    <SelectItem key={ab.id} value={String(ab.id)}>
                      {ab.name} ({ab.customers_count.toLocaleString("ru-RU")})
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            )}
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setAddToBookOpen(false)}
            >
              Отмена
            </Button>
            <Button
              size="sm"
              onClick={handleAddToBook}
              disabled={!targetBookId}
            >
              Добавить
            </Button>
          </div>
        </div>
      </Modal>

      {/* Bulk Tags Modal */}
      <Modal
        open={tagsModalOpen}
        title="Управление тегами клиентов"
        onClose={() => setTagsModalOpen(false)}
      >
        <div className="space-y-4">
          {selectedIds.length > 0 && (
            <div className="flex gap-1.5 rounded-xl bg-muted p-1 text-xs">
              <button
                type="button"
                onClick={() => setTagsMode("selected")}
                className={`flex-1 cursor-pointer rounded-lg py-2 font-medium transition ${
                  tagsMode === "selected"
                    ? "bg-card text-primary shadow-2xs"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                Выбранным ({selectedIds.length})
              </button>
              <button
                type="button"
                onClick={() => setTagsMode("filtered")}
                className={`flex-1 cursor-pointer rounded-lg py-2 font-medium transition ${
                  tagsMode === "filtered"
                    ? "bg-card text-primary shadow-2xs"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                Всем по фильтру ({(data?.total ?? 0).toLocaleString("ru-RU")})
              </button>
            </div>
          )}

          <div>
            <label className="mb-1.5 block text-xs font-medium text-foreground">
              Добавить теги (можно сразу несколько)
            </label>
            <TagInput
              value={tagsAddList}
              onChange={setTagsAddList}
              suggestions={availableTags.map((t) => t.tag)}
              placeholder="Введите теги через Enter или запятую..."
            />
          </div>

          {availableTags.length > 0 && (
            <div>
              <label className="mb-1.5 block text-xs font-medium text-foreground">
                Снять теги (необязательно)
              </label>
              <TagInput
                value={tagsRemoveList}
                onChange={setTagsRemoveList}
                suggestions={availableTags.map((t) => t.tag)}
                placeholder="Какие теги убрать..."
              />
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setTagsModalOpen(false)}
            >
              Отмена
            </Button>
            <Button
              size="sm"
              onClick={handleApplyTags}
              disabled={!tagsAddList.length && !tagsRemoveList.length}
            >
              Применить теги
            </Button>
          </div>
        </div>
      </Modal>

      {/* Delete All / Filtered Confirmation Modal */}
      <Modal
        open={deleteAllOpen}
        title={
          appliedSearch ||
          appliedFilter.conditions.length > 0 ||
          sendableTab !== "all"
            ? "Удалить всех отфильтрованных клиентов?"
            : "Очистить всю базу клиентов?"
        }
        onClose={() => setDeleteAllOpen(false)}
      >
        <div className="space-y-4">
          <p className="text-sm text-muted-foreground">
            Будет безвозвратно удалено{" "}
            <b className="text-foreground">
              {(data?.total ?? 0).toLocaleString("ru-RU")}
            </b>{" "}
            клиентов (включая их привязки к адресным книгам). Загруженные CSV-файлы и настройки сегментов останутся на месте.
          </p>
          <div className="flex justify-end gap-2 pt-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setDeleteAllOpen(false)}
              disabled={deletingAll}
            >
              Отмена
            </Button>
            <Button
              variant="destructive"
              size="sm"
              onClick={handleDeleteAllFiltered}
              disabled={deletingAll}
            >
              {deletingAll ? "Удаляем..." : "Да, удалить"}
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
