import type {
  AddressBook,
  ColumnRole,
  CustomerMetadata,
  DashboardStats,
  DomainFilterMode,
  DomainRule,
  DomainsOverview,
  FileUploadPreview,
  FilterGroup,
  ImportSummary,
  PaginatedCustomers,
  Segment,
  SegmentOrderBy,
  SendPulseBook,
  SendPulseConfig,
  SendPulseJob,
  SourceFile,
} from "../types";

const API_BASE = "/api/v1";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    let message = `Ошибка запроса (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) message = typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail);
    } catch {
      // ignore
    }
    throw new Error(message);
  }
  return res.json();
}

async function downloadBlob(url: string, filename: string, init?: RequestInit): Promise<void> {
  const res = await fetch(`${API_BASE}${url}`, init);
  if (!res.ok) {
    throw new Error(`Не удалось выполнить экспорт (${res.status})`);
  }
  const blob = await res.blob();
  const objUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = objUrl;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(objUrl);
}

export const api = {
  getStats: () => request<DashboardStats>("/stats"),

  // Files
  listFiles: () =>
    request<{ items: SourceFile[]; supported_extensions: string[] }>("/files"),

  uploadFile: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<FileUploadPreview>("/files/upload", {
      method: "POST",
      body: form,
    });
  },

  previewFile: (fileId: number, opts?: { encoding?: string; delimiter?: string }) => {
    const params = new URLSearchParams();
    if (opts?.encoding) params.set("encoding", opts.encoding);
    if (opts?.delimiter) params.set("delimiter", opts.delimiter);
    const qs = params.toString() ? `?${params.toString()}` : "";
    return request<FileUploadPreview>(`/files/${fileId}/preview${qs}`);
  },

  executeImport: (
    fileId: number,
    payload: {
      column_mapping: Record<string, ColumnRole>;
      encoding?: string;
      delimiter?: string;
      update_mode?: "update_changed" | "fill_empty";
      default_rating?: number | null;
      default_tags?: string[];
      reset_default_tags?: boolean;
    }
  ) =>
    request<ImportSummary>(`/files/${fileId}/import`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  deleteFile: (fileId: number) =>
    request<{ deleted: boolean }>(`/files/${fileId}`, { method: "DELETE" }),

  // Customers
  queryCustomers: (payload: {
    search?: string;
    filter_rules?: FilterGroup | null;
    address_book_id?: number | null;
    page?: number;
    page_size?: number;
    sort_by?: string;
    sort_dir?: "asc" | "desc";
  }) =>
    request<PaginatedCustomers>("/customers/query", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getCustomerMetadata: () => request<CustomerMetadata>("/customers/metadata"),

  deleteCustomers: (customer_ids: number[]) =>
    request<{ deleted: number }>("/customers/delete", {
      method: "POST",
      body: JSON.stringify({ customer_ids }),
    }),

  deleteCustomersByFilter: (payload: {
    search?: string;
    filter_rules?: FilterGroup | null;
    address_book_id?: number | null;
  }) =>
    request<{ deleted: number }>("/customers/delete-by-filter", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  bulkUpdateTags: (payload: {
    add_tags: string[];
    remove_tags: string[];
    customer_ids?: number[] | null;
    search?: string;
    filter_rules?: FilterGroup | null;
  }) =>
    request<{ updated: number }>("/customers/tags", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  exportCustomers: (payload: {
    format: "csv" | "txt";
    search?: string;
    filter_rules?: FilterGroup | null;
    address_book_id?: number | null;
  }) =>
    downloadBlob("/customers/export", `customers.${payload.format}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  // Segments
  listSegments: () => request<{ items: Segment[] }>("/segments"),

  createSegment: (payload: { name: string; description: string; filter_rules: FilterGroup }) =>
    request<Segment>("/segments", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateSegment: (
    segmentId: number,
    payload: { name: string; description: string; filter_rules: FilterGroup }
  ) =>
    request<Segment>(`/segments/${segmentId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteSegment: (segmentId: number) =>
    request<{ deleted: boolean }>(`/segments/${segmentId}`, { method: "DELETE" }),

  getSegmentCustomers: (segmentId: number, page = 1, pageSize = 50, search = "") =>
    request<PaginatedCustomers>(
      `/segments/${segmentId}/customers?page=${page}&page_size=${pageSize}&search=${encodeURIComponent(search)}`
    ),

  exportSegment: (segmentId: number, name: string, format: "csv" | "txt") =>
    downloadBlob(`/segments/${segmentId}/export?format=${format}`, `${name}.${format}`),

  // Address books
  listAddressBooks: () => request<{ items: AddressBook[] }>("/address-books"),

  createAddressBook: (payload: { name: string; description: string }) =>
    request<AddressBook>("/address-books", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateAddressBook: (bookId: number, payload: { name: string; description: string }) =>
    request<AddressBook>(`/address-books/${bookId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  deleteAddressBook: (bookId: number) =>
    request<{ deleted: boolean }>(`/address-books/${bookId}`, { method: "DELETE" }),

  getBookCustomers: (bookId: number, page = 1, pageSize = 50, search = "") =>
    request<PaginatedCustomers>(
      `/address-books/${bookId}/customers?page=${page}&page_size=${pageSize}&search=${encodeURIComponent(search)}`
    ),

  addCustomersByIds: (bookId: number, customer_ids: number[]) =>
    request<{ added: number; book: AddressBook }>(`/address-books/${bookId}/customers/add-ids`, {
      method: "POST",
      body: JSON.stringify({ customer_ids }),
    }),

  addCustomersByFilter: (
    bookId: number,
    payload: { search?: string; filter_rules?: FilterGroup | null }
  ) =>
    request<{ added: number; book: AddressBook }>(
      `/address-books/${bookId}/customers/add-by-filter`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    ),

  addCustomersFromSegment: (
    bookId: number,
    segment_id: number,
    opts?: { target_total?: number | null; order_by?: SegmentOrderBy }
  ) =>
    request<{ added: number; book: AddressBook }>(
      `/address-books/${bookId}/customers/add-from-segment`,
      {
        method: "POST",
        body: JSON.stringify({
          segment_id,
          target_total: opts?.target_total ?? null,
          order_by: opts?.order_by ?? "rating_desc",
        }),
      }
    ),

  removeCustomersFromBook: (bookId: number, customer_ids: number[]) =>
    request<{ removed: number; book: AddressBook }>(`/address-books/${bookId}/customers/remove`, {
      method: "POST",
      body: JSON.stringify({ customer_ids }),
    }),

  exportAddressBook: (bookId: number, name: string, format: "csv" | "txt") =>
    downloadBlob(`/address-books/${bookId}/export?format=${format}`, `${name}.${format}`),

  // SendPulse integration
  getSendPulseConfig: () => request<SendPulseConfig>("/sendpulse/config"),

  saveSendPulseConfig: (payload: { client_id: string; client_secret: string }) =>
    request<SendPulseConfig>("/sendpulse/config", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listSendPulseBooks: () =>
    request<{ items: SendPulseBook[] }>("/sendpulse/books"),

  syncFromSendPulse: (payload: {
    remote_book_id: number;
    update_mode?: "update_changed" | "fill_empty";
    default_tags?: string[];
    reset_default_tags?: boolean;
  }) =>
    request<SendPulseJob>("/sendpulse/sync", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  pushBookToSendPulse: (payload: {
    local_book_id: number;
    remote_book_id?: number | null;
    remote_book_name?: string | null;
  }) =>
    request<SendPulseJob>("/sendpulse/push", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getLatestSendPulseJob: () =>
    request<{ job: SendPulseJob | null }>("/sendpulse/jobs/latest"),

  getSendPulseJob: (jobId: string) =>
    request<SendPulseJob>(`/sendpulse/jobs/${jobId}`),

  cancelSendPulseJob: (jobId: string) =>
    request<SendPulseJob>(`/sendpulse/jobs/${jobId}/cancel`, {
      method: "POST",
    }),

  // Domain rules
  getDomainsOverview: (search = "", limit = 150) =>
    request<DomainsOverview>(
      `/domains?search=${encodeURIComponent(search)}&limit=${limit}`
    ),

  setDomainMode: (mode: DomainFilterMode) =>
    request<{ mode: DomainFilterMode }>("/domains/mode", {
      method: "PUT",
      body: JSON.stringify({ mode }),
    }),

  upsertDomainRule: (payload: {
    pattern: string;
    rule_type: "allow" | "block";
    note?: string;
  }) =>
    request<DomainRule>("/domains/rules", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  deleteDomainRule: (ruleId: number) =>
    request<{ deleted: boolean }>(`/domains/rules/${ruleId}`, {
      method: "DELETE",
    }),

  deleteDomainRuleByPattern: (pattern: string) =>
    request<{ deleted: boolean }>(
      `/domains/rules/by-pattern/${encodeURIComponent(pattern)}`,
      { method: "DELETE" }
    ),

  // Backup & Restore
  downloadBackup: () => {
    const stamp = new Date().toISOString().slice(0, 10);
    return downloadBlob("/backup/download", `customer_filter_backup_${stamp}.db`);
  },

  restoreBackup: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<{
      restored: boolean;
      customers: number;
      segments: number;
      address_books: number;
      domain_rules: number;
    }>("/backup/restore", {
      method: "POST",
      body: form,
    });
  },
};
