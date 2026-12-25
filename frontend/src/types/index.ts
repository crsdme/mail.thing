export type ColumnRole =
  | "email"
  | "email_status"
  | "rating"
  | "tags"
  | "added_at"
  | "first_name"
  | "last_name"
  | "middle_name"
  | "full_name"
  | "phone"
  | "extra"
  | "ignore";

export type ImportUpdateMode = "update_changed" | "fill_empty";

export interface SourceFile {
  id: number;
  original_name: string;
  file_type: string;
  file_size: number;
  encoding: string;
  delimiter: string;
  headers: string[];
  column_mapping: Record<string, ColumnRole>;
  status: "uploaded" | "importing" | "completed" | "failed";
  total_rows: number;
  imported_new: number;
  updated_existing: number;
  merged_duplicates: number;
  skipped_rows: number;
  duration_ms: number;
  error_message?: string | null;
  linked_customers: number;
  created_at: string;
  imported_at?: string | null;
}

export interface FileUploadPreview {
  file: SourceFile;
  preview_rows: string[][];
  suggested_mapping: Record<string, ColumnRole>;
}

export interface ImportSummary {
  file_id: number;
  total_rows: number;
  imported_new: number;
  updated_existing: number;
  merged_duplicates: number;
  skipped_rows: number;
  duration_ms: number;
}

export interface NamedRef {
  id: number;
  name: string;
}

export interface Customer {
  id: number;
  email: string;
  email_domain: string;
  email_status: string | null;
  email_error: string | null;
  rating: number | null;
  tags: string[];
  added_at: string | null;
  first_name: string | null;
  last_name: string | null;
  middle_name: string | null;
  phone: string | null;
  extra_fields: Record<string, string>;
  source_files: NamedRef[];
  address_books: NamedRef[];
  created_at: string;
  updated_at: string;
}

export interface PaginatedCustomers {
  items: Customer[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export type FilterOperator =
  | "eq"
  | "neq"
  | "gte"
  | "lte"
  | "gt"
  | "lt"
  | "contains"
  | "not_contains"
  | "starts_with"
  | "ends_with"
  | "in"
  | "not_in"
  | "is_empty"
  | "is_not_empty";

export interface FilterCondition {
  field: string;
  operator: FilterOperator;
  value?: string | number | string[] | number[] | null;
}

export interface FilterGroup {
  match: "AND" | "OR";
  conditions: FilterCondition[];
}

export interface Segment {
  id: number;
  name: string;
  description: string;
  filter_rules: FilterGroup;
  customers_count: number;
  created_at: string;
  updated_at: string;
}

export interface AddressBook {
  id: number;
  name: string;
  description: string;
  customers_count: number;
  created_at: string;
  updated_at: string;
}

export interface DashboardStats {
  total_customers: number;
  sendable_count: number;
  unsendable_count: number;
  with_phone: number;
  with_name: number;
  total_files: number;
  total_segments: number;
  total_address_books: number;
  top_domains: { domain: string; count: number }[];
  email_statuses: { status: string; count: number }[];
  recent_files: {
    id: number;
    original_name: string;
    status: string;
    total_rows: number;
    imported_new: number;
    updated_existing: number;
    merged_duplicates: number;
    duration_ms: number;
    created_at: string;
  }[];
}

export interface CustomerMetadata {
  extra_keys: string[];
  top_domains: { domain: string; count: number }[];
  email_statuses: { status: string; count: number }[];
  tags: { tag: string; count: number }[];
}

export type SegmentOrderBy = "rating_desc" | "added_desc" | "random" | "id_desc";

export interface SendPulseConfig {
  configured: boolean;
  client_id: string;
  client_secret_masked: string;
}

export interface SendPulseBook {
  id: number;
  name: string;
  all_email_qty: number;
  active_email_qty: number;
  inactive_email_qty: number;
  creationdate: string;
  status_explain: string;
}

export interface SendPulseJob {
  job_id: string;
  job_type: "sync" | "push";
  status: "running" | "completed" | "failed" | "cancelled";
  processed: number;
  total: number;
  imported_new: number;
  updated_existing: number;
  merged_duplicates: number;
  skipped_rows: number;
  sent_count: number;
  remote_book_id: number | null;
  error: string | null;
  elapsed_ms: number;
  logs: string[];
}

export type DomainFilterMode = "blacklist" | "whitelist";

export interface DomainRule {
  id: number;
  pattern: string;
  rule_type: "allow" | "block";
  note: string;
  created_at: string;
}

export interface DomainOverviewItem {
  domain: string;
  count: number;
  effective_status: "allowed" | "blocked";
  matched_rule: string | null;
}

export interface DomainsOverview {
  mode: DomainFilterMode;
  rules: DomainRule[];
  domains: DomainOverviewItem[];
}
