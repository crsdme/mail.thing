import { useCallback, useEffect, useState } from "react";
import {
  BookUser,
  ChevronLeft,
  ChevronRight,
  Download,
  Filter,
  Plus,
  Search,
  Trash2,
  UserMinus,
} from "lucide-react";
import { api } from "@/api/client";
import { Modal } from "@/components/Modal";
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
import type {
  AddressBook,
  PaginatedCustomers,
  Segment,
  SegmentOrderBy,
} from "@/types";

export function AddressBooksPage() {
  const [books, setBooks] = useState<AddressBook[]>([]);
  const [segments, setSegments] = useState<Segment[]>([]);
  const [selectedBook, setSelectedBook] = useState<AddressBook | null>(null);
  const [customers, setCustomers] = useState<PaginatedCustomers | null>(null);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [selectedCustomerIds, setSelectedCustomerIds] = useState<number[]>([]);
  const [toast, setToast] = useState<string | null>(null);

  // Create modal
  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");

  // Import from segment modal
  const [importSegOpen, setImportSegOpen] = useState(false);
  const [chosenSegmentId, setChosenSegmentId] = useState("");
  const [targetTotal, setTargetTotal] = useState<string>("");
  const [orderBy, setOrderBy] = useState<SegmentOrderBy>("rating_desc");

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3500);
  };

  const loadBooks = useCallback(async () => {
    const [bRes, sRes] = await Promise.all([
      api.listAddressBooks(),
      api.listSegments(),
    ]);
    setBooks(bRes.items);
    setSegments(sRes.items);
    setSelectedBook((prev) => {
      if (!prev) return bRes.items[0] || null;
      return bRes.items.find((x) => x.id === prev.id) || bRes.items[0] || null;
    });
  }, []);

  useEffect(() => {
    loadBooks();
  }, [loadBooks]);

  const loadBookCustomers = useCallback(async () => {
    if (!selectedBook) {
      setCustomers(null);
      return;
    }
    const res = await api.getBookCustomers(selectedBook.id, page, 50, search);
    setCustomers(res);
    setSelectedCustomerIds([]);
  }, [selectedBook, page, search]);

  useEffect(() => {
    loadBookCustomers();
  }, [loadBookCustomers]);

  const handleCreateBook = async () => {
    if (!newName.trim()) return;
    const created = await api.createAddressBook({
      name: newName,
      description: newDesc,
    });
    setCreateOpen(false);
    setNewName("");
    setNewDesc("");
    await loadBooks();
    setSelectedBook(created);
    showToast(`Адресная книга «${created.name}» создана`);
  };

  const handleDeleteBook = async (book: AddressBook) => {
    if (!confirm(`Удалить адресную книгу «${book.name}»?`)) return;
    await api.deleteAddressBook(book.id);
    if (selectedBook?.id === book.id) setSelectedBook(null);
    await loadBooks();
    showToast("Адресная книга удалена");
  };

  const handleAddFromSegment = async () => {
    if (!selectedBook || !chosenSegmentId) return;
    const parsedTarget = targetTotal.trim() ? Number(targetTotal.trim()) : null;
    const res = await api.addCustomersFromSegment(
      selectedBook.id,
      Number(chosenSegmentId),
      {
        target_total:
          parsedTarget && parsedTarget > 0 ? parsedTarget : null,
        order_by: orderBy,
      }
    );
    setImportSegOpen(false);
    setChosenSegmentId("");
    showToast(`Добавлено контактов: ${res.added.toLocaleString("ru-RU")}`);
    await loadBooks();
    await loadBookCustomers();
  };

  const handleRemoveSelected = async () => {
    if (!selectedBook || !selectedCustomerIds.length) return;
    const res = await api.removeCustomersFromBook(
      selectedBook.id,
      selectedCustomerIds
    );
    showToast(`Убрано из книги: ${res.removed}`);
    await loadBooks();
    await loadBookCustomers();
  };

  const allSelected =
    !!customers?.items.length &&
    selectedCustomerIds.length === customers.items.length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">
            Адресные книги
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Создавайте списки для рассылок, наполняйте их из сегментов или базы клиентов и экспортируйте в CSV / TXT.
          </p>
        </div>
        <Button onClick={() => setCreateOpen(true)}>
          <Plus className="h-4 w-4" />
          Новая адресная книга
        </Button>
      </div>

      {toast && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm font-medium text-emerald-800">
          {toast}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Books Sidebar */}
        <div className="space-y-2.5 lg:col-span-4">
          {books.length === 0 ? (
            <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-card p-8 text-center">
              <BookUser className="h-8 w-8 text-slate-300" />
              <p className="mt-2 text-sm font-medium text-foreground">
                Нет адресных книг
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                Нажмите «Новая адресная книга» выше.
              </p>
            </div>
          ) : (
            books.map((book) => {
              const active = selectedBook?.id === book.id;
              return (
                <div
                  key={book.id}
                  onClick={() => {
                    setSelectedBook(book);
                    setPage(1);
                    setSearch("");
                  }}
                  className={`cursor-pointer rounded-2xl border p-4 transition ${
                    active
                      ? "border-primary/60 bg-accent/40 shadow-2xs"
                      : "border-border bg-card hover:border-slate-300"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="truncate text-sm font-semibold text-foreground">
                        {book.name}
                      </div>
                      {book.description && (
                        <div className="mt-0.5 truncate text-xs text-muted-foreground">
                          {book.description}
                        </div>
                      )}
                    </div>
                    <Button
                      variant="ghost"
                      size="icon"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDeleteBook(book);
                      }}
                      className="h-7 w-7 text-muted-foreground hover:bg-rose-50 hover:text-rose-600"
                      title="Удалить книгу"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                  <div className="mt-3 flex items-center justify-between text-xs">
                    <Badge className="rounded-full px-2.5 py-0.5 font-semibold">
                      {book.customers_count.toLocaleString("ru-RU")} контактов
                    </Badge>
                  </div>
                </div>
              );
            })
          )}
        </div>

        {/* Selected Book Details */}
        <div className="lg:col-span-8">
          {!selectedBook ? (
            <div className="flex h-64 items-center justify-center rounded-2xl border border-border bg-card text-sm text-muted-foreground">
              Выберите или создайте адресную книгу
            </div>
          ) : (
            <div className="overflow-hidden rounded-2xl border border-border bg-card">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border/70 p-5">
                <div>
                  <h2 className="text-lg font-bold text-foreground">
                    {selectedBook.name}
                  </h2>
                  <p className="text-xs text-muted-foreground">
                    {selectedBook.description ||
                      "Список контактов для email-рассылки"}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    variant="soft"
                    size="sm"
                    onClick={() => setImportSegOpen(true)}
                  >
                    <Filter className="h-3.5 w-3.5" />
                    Добавить из сегмента
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      api.exportAddressBook(
                        selectedBook.id,
                        selectedBook.name,
                        "csv"
                      )
                    }
                  >
                    <Download className="h-3.5 w-3.5" />
                    CSV
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() =>
                      api.exportAddressBook(
                        selectedBook.id,
                        selectedBook.name,
                        "txt"
                      )
                    }
                  >
                    <Download className="h-3.5 w-3.5" />
                    TXT (emails)
                  </Button>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border/70 bg-muted/40 px-5 py-3">
                <div className="relative min-w-[220px] flex-1">
                  <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
                  <Input
                    type="text"
                    value={search}
                    onChange={(e) => {
                      setSearch(e.target.value);
                      setPage(1);
                    }}
                    placeholder="Поиск внутри адресной книги..."
                    className="h-8 pl-8 text-xs"
                  />
                </div>
                {selectedCustomerIds.length > 0 && (
                  <Button
                    variant="destructive"
                    size="sm"
                    onClick={handleRemoveSelected}
                  >
                    <UserMinus className="h-3.5 w-3.5" />
                    Убрать из книги ({selectedCustomerIds.length})
                  </Button>
                )}
              </div>

              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-border/70 text-sm">
                  <thead className="bg-muted/50 text-xs font-medium text-muted-foreground">
                    <tr>
                      <th className="w-10 px-4 py-2.5 text-left">
                        <Checkbox
                          checked={allSelected}
                          onCheckedChange={() => {
                            if (!customers) return;
                            setSelectedCustomerIds(
                              allSelected
                                ? []
                                : customers.items.map((c) => c.id)
                            );
                          }}
                          aria-label="Выбрать всех в книге"
                        />
                      </th>
                      <th className="px-4 py-2.5 text-left">Email</th>
                      <th className="px-4 py-2.5 text-left">ФИО</th>
                      <th className="px-4 py-2.5 text-left">Телефон</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/60">
                    {!customers || customers.items.length === 0 ? (
                      <tr>
                        <td
                          colSpan={4}
                          className="py-12 text-center text-xs text-muted-foreground"
                        >
                          В этой адресной книге пока нет контактов. Добавьте их из сегмента или из «Базы клиентов».
                        </td>
                      </tr>
                    ) : (
                      customers.items.map((c) => {
                        const isSelected = selectedCustomerIds.includes(c.id);
                        return (
                          <tr
                            key={c.id}
                            className={
                              isSelected ? "bg-accent/30" : "hover:bg-muted/30"
                            }
                          >
                            <td className="px-4 py-2.5">
                              <Checkbox
                                checked={isSelected}
                                onCheckedChange={() =>
                                  setSelectedCustomerIds((prev) =>
                                    prev.includes(c.id)
                                      ? prev.filter((x) => x !== c.id)
                                      : [...prev, c.id]
                                  )
                                }
                                aria-label={`Выбрать ${c.email}`}
                              />
                            </td>
                            <td className="px-4 py-2.5 font-medium text-foreground">
                              {c.email}
                            </td>
                            <td className="px-4 py-2.5 text-slate-600">
                              {[c.last_name, c.first_name, c.middle_name]
                                .filter(Boolean)
                                .join(" ") || "—"}
                            </td>
                            <td className="px-4 py-2.5 text-slate-600">
                              {c.phone || "—"}
                            </td>
                          </tr>
                        );
                      })
                    )}
                  </tbody>
                </table>
              </div>

              {customers && customers.total_pages > 1 && (
                <div className="flex items-center justify-end gap-2 border-t border-border/70 px-4 py-3 text-xs text-muted-foreground">
                  <span>
                    Стр. <b className="text-foreground">{customers.page}</b> из{" "}
                    <b className="text-foreground">{customers.total_pages}</b>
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
                    disabled={page >= customers.total_pages}
                    onClick={() => setPage((p) => p + 1)}
                  >
                    <ChevronRight className="h-4 w-4" />
                  </Button>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Create Book Modal */}
      <Modal
        open={createOpen}
        title="Новая адресная книга"
        onClose={() => setCreateOpen(false)}
      >
        <div className="space-y-4">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-foreground">
              Название
            </label>
            <Input
              type="text"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Например: Новогодняя акция 2026"
            />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-medium text-foreground">
              Описание
            </label>
            <Textarea
              rows={2}
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setCreateOpen(false)}
            >
              Отмена
            </Button>
            <Button
              size="sm"
              onClick={handleCreateBook}
              disabled={!newName.trim()}
            >
              Создать
            </Button>
          </div>
        </div>
      </Modal>

      {/* Import from Segment Modal */}
      <Modal
        open={importSegOpen}
        title="Добавить контакты из сегмента"
        onClose={() => setImportSegOpen(false)}
      >
        <div className="space-y-4">
          {segments.length === 0 ? (
            <p className="text-xs text-amber-700">
              У вас пока нет сохранённых сегментов. Создайте их в разделе «Сегменты».
            </p>
          ) : (
            <>
              <div>
                <label className="mb-1.5 block text-xs font-medium text-foreground">
                  Сегмент
                </label>
                <Select
                  value={chosenSegmentId || undefined}
                  onValueChange={setChosenSegmentId}
                >
                  <SelectTrigger>
                    <SelectValue placeholder="Выберите сегмент..." />
                  </SelectTrigger>
                  <SelectContent>
                    {segments.map((s) => (
                      <SelectItem key={s.id} value={String(s.id)}>
                        {s.name} ({s.customers_count.toLocaleString("ru-RU")} чел.)
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div>
                <div className="mb-1.5 flex items-center justify-between">
                  <label className="text-xs font-medium text-foreground">
                    Добить книгу до (лимит контактов)
                  </label>
                  <span className="text-[11px] text-muted-foreground">
                    Сейчас в книге:{" "}
                    <b>
                      {(selectedBook?.customers_count ?? 0).toLocaleString(
                        "ru-RU"
                      )}
                    </b>
                  </span>
                </div>
                <Input
                  type="number"
                  min={1}
                  value={targetTotal}
                  onChange={(e) => setTargetTotal(e.target.value)}
                  placeholder="Без лимита (добавить весь сегмент)"
                />
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {[
                    { label: "Без лимита", val: "" },
                    { label: "До 19 500", val: "19500" },
                    { label: "До 10 000", val: "10000" },
                    { label: "До 5 000", val: "5000" },
                  ].map((p) => (
                    <button
                      key={p.label}
                      type="button"
                      onClick={() => setTargetTotal(p.val)}
                      className={`cursor-pointer rounded-md border px-2 py-0.5 text-[11px] transition ${
                        targetTotal === p.val
                          ? "border-primary bg-accent text-accent-foreground font-medium"
                          : "border-border bg-card text-muted-foreground hover:text-foreground"
                      }`}
                    >
                      {p.label}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-medium text-foreground">
                  Порядок отбора при обрезке
                </label>
                <Select
                  value={orderBy}
                  onValueChange={(v) => setOrderBy(v as SegmentOrderBy)}
                >
                  <SelectTrigger>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="rating_desc">
                      Сначала высокий рейтинг (5★ → 0★)
                    </SelectItem>
                    <SelectItem value="added_desc">
                      Сначала самые новые по дате добавления
                    </SelectItem>
                    <SelectItem value="random">
                      Случайный порядок (для ротации базы)
                    </SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </>
          )}
          <div className="flex justify-end gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setImportSegOpen(false)}
            >
              Отмена
            </Button>
            <Button
              size="sm"
              onClick={handleAddFromSegment}
              disabled={!chosenSegmentId}
            >
              Добавить
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
