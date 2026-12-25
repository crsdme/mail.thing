import { Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectSeparator,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import type {
  AddressBook,
  FilterCondition,
  FilterGroup,
  FilterOperator,
  SourceFile,
} from "@/types";

interface FilterBuilderPanelProps {
  value: FilterGroup;
  onChange: (next: FilterGroup) => void;
  files: SourceFile[];
  addressBooks: AddressBook[];
  extraKeys: string[];
  emailStatuses?: { status: string; count: number }[];
  availableTags?: { tag: string; count: number }[];
  compact?: boolean;
}

const STANDARD_FIELD_OPTIONS = [
  { value: "can_send", label: "Доступность для рассылки" },
  { value: "email_quality", label: "Валидность email" },
  { value: "email_status", label: "Статус email" },
  { value: "rating", label: "Рейтинг (0–5)" },
  { value: "tags", label: "Теги" },
  { value: "added_at", label: "Дата добавления" },
  { value: "email", label: "Email" },
  { value: "email_domain", label: "Домен email" },
  { value: "first_name", label: "Имя" },
  { value: "last_name", label: "Фамилия" },
  { value: "middle_name", label: "Отчество" },
  { value: "phone", label: "Телефон" },
  { value: "file_id", label: "Файл-источник" },
  { value: "address_book_id", label: "Адресная книга" },
];

const TEXT_OPERATORS: { value: FilterOperator; label: string }[] = [
  { value: "eq", label: "равно" },
  { value: "neq", label: "не равно" },
  { value: "contains", label: "содержит" },
  { value: "not_contains", label: "не содержит" },
  { value: "starts_with", label: "начинается с" },
  { value: "ends_with", label: "заканчивается на" },
  { value: "in", label: "одно из (через запятую)" },
  { value: "not_in", label: "кроме (через запятую)" },
  { value: "is_not_empty", label: "заполнено" },
  { value: "is_empty", label: "пусто" },
];

const RATING_OPERATORS: { value: FilterOperator; label: string }[] = [
  { value: "gte", label: "от (>=)" },
  { value: "lte", label: "до (<=)" },
  { value: "eq", label: "равно (=)" },
  { value: "neq", label: "не равно (!=)" },
  { value: "is_not_empty", label: "указан" },
  { value: "is_empty", label: "не указан" },
];

const DATE_OPERATORS: { value: FilterOperator; label: string }[] = [
  { value: "gte", label: "от даты (>=)" },
  { value: "lte", label: "до даты (<=)" },
  { value: "eq", label: "точно в день" },
  { value: "is_not_empty", label: "указана" },
  { value: "is_empty", label: "не указана" },
];

const RELATION_OPERATORS: { value: FilterOperator; label: string }[] = [
  { value: "eq", label: "входит в" },
  { value: "neq", label: "не входит в" },
];

const CAN_SEND_OPERATORS: { value: FilterOperator; label: string }[] = [
  { value: "eq", label: "равно" },
];

const TAG_OPERATORS: { value: FilterOperator; label: string }[] = [
  { value: "contains", label: "содержит тег" },
  { value: "not_contains", label: "не содержит тег" },
  { value: "in", label: "любой из (через запятую)" },
  { value: "is_not_empty", label: "есть теги" },
  { value: "is_empty", label: "без тегов" },
];

function getOperatorsForField(field: string) {
  if (field === "can_send" || field === "email_quality") return CAN_SEND_OPERATORS;
  if (field === "rating") return RATING_OPERATORS;
  if (field === "tags") return TAG_OPERATORS;
  if (field === "added_at") return DATE_OPERATORS;
  if (field === "file_id" || field === "address_book_id") return RELATION_OPERATORS;
  return TEXT_OPERATORS;
}

export function FilterBuilderPanel({
  value,
  onChange,
  files,
  addressBooks,
  extraKeys,
  emailStatuses = [],
  availableTags = [],
  compact = false,
}: FilterBuilderPanelProps) {
  const addCondition = () => {
    onChange({
      ...value,
      conditions: [
        ...value.conditions,
        { field: "can_send", operator: "eq", value: "yes" },
      ],
    });
  };

  const updateCondition = (index: number, patch: Partial<FilterCondition>) => {
    const next = value.conditions.map((cond, i) => {
      if (i !== index) return cond;
      const merged = { ...cond, ...patch };
      if (patch.field) {
        const ops = getOperatorsForField(patch.field);
        if (!ops.some((o) => o.value === merged.operator)) {
          merged.operator = ops[0].value;
        }
        if (patch.field === "can_send") {
          merged.operator = "eq";
          merged.value = "yes";
        } else if (patch.field === "email_quality") {
          merged.operator = "eq";
          merged.value = "invalid";
        } else if (patch.field === "rating") {
          merged.operator = "gte";
          merged.value = "3";
        } else {
          merged.value = "";
        }
      }
      if (
        merged.operator === "is_empty" ||
        merged.operator === "is_not_empty"
      ) {
        merged.value = null;
      }
      return merged;
    });
    onChange({ ...value, conditions: next });
  };

  const removeCondition = (index: number) => {
    onChange({
      ...value,
      conditions: value.conditions.filter((_, i) => i !== index),
    });
  };

  return (
    <div
      className={`rounded-xl border border-border bg-muted/50 ${
        compact ? "p-3" : "p-4"
      }`}
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs font-medium text-muted-foreground">
          <span>Совпадение условий:</span>
          <div className="inline-flex rounded-lg border border-border bg-card p-0.5">
            {(["AND", "OR"] as const).map((mode) => (
              <button
                key={mode}
                type="button"
                onClick={() => onChange({ ...value, match: mode })}
                className={`cursor-pointer rounded-md px-2.5 py-1 text-xs font-semibold transition-colors ${
                  value.match === mode
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:bg-secondary hover:text-foreground"
                }`}
              >
                {mode === "AND" ? "И (все)" : "ИЛИ (любое)"}
              </button>
            ))}
          </div>
        </div>

        <Button type="button" variant="soft" size="sm" onClick={addCondition}>
          <Plus className="h-3.5 w-3.5" />
          Добавить условие
        </Button>
      </div>

      {value.conditions.length === 0 ? (
        <p className="py-2 text-xs text-muted-foreground">
          Условия не заданы — выбраны все клиенты. Нажмите «Добавить условие» для фильтрации.
        </p>
      ) : (
        <div className="space-y-2">
          {value.conditions.map((cond, idx) => {
            const operators = getOperatorsForField(cond.field);
            const hideInput =
              cond.operator === "is_empty" || cond.operator === "is_not_empty";

            return (
              <div
                key={idx}
                className="flex flex-wrap items-center gap-2 rounded-xl border border-border bg-card p-2"
              >
                <Select
                  value={cond.field}
                  onValueChange={(val) => updateCondition(idx, { field: val })}
                >
                  <SelectTrigger className="h-8 w-[195px] text-xs font-medium">
                    <SelectValue placeholder="Поле" />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectGroup>
                      <SelectLabel>Основные поля</SelectLabel>
                      {STANDARD_FIELD_OPTIONS.map((opt) => (
                        <SelectItem
                          key={opt.value}
                          value={opt.value}
                          className="text-xs"
                        >
                          {opt.label}
                        </SelectItem>
                      ))}
                    </SelectGroup>
                    {extraKeys.length > 0 && (
                      <>
                        <SelectSeparator />
                        <SelectGroup>
                          <SelectLabel>Доп. колонки (JSON)</SelectLabel>
                          {extraKeys.map((k) => (
                            <SelectItem
                              key={k}
                              value={`extra.${k}`}
                              className="text-xs"
                            >
                              {k}
                            </SelectItem>
                          ))}
                        </SelectGroup>
                      </>
                    )}
                  </SelectContent>
                </Select>

                {cond.field !== "can_send" && cond.field !== "email_quality" && (
                  <Select
                    value={cond.operator}
                    onValueChange={(val) =>
                      updateCondition(idx, { operator: val as FilterOperator })
                    }
                  >
                    <SelectTrigger className="h-8 w-[160px] text-xs">
                      <SelectValue placeholder="Оператор" />
                    </SelectTrigger>
                    <SelectContent>
                      {operators.map((op) => (
                        <SelectItem
                          key={op.value}
                          value={op.value}
                          className="text-xs"
                        >
                          {op.label}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                )}

                {!hideInput && (
                  <>
                    {cond.field === "can_send" ? (
                      <Select
                        value={String(cond.value || "yes")}
                        onValueChange={(val) =>
                          updateCondition(idx, { value: val })
                        }
                      >
                        <SelectTrigger className="h-8 min-w-[200px] flex-1 text-xs">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="yes" className="text-xs">
                            Можно слать (валидный + не в стоп-листе)
                          </SelectItem>
                          <SelectItem value="no" className="text-xs">
                            Нельзя слать (стоп-лист или ошибка email)
                          </SelectItem>
                        </SelectContent>
                      </Select>
                    ) : cond.field === "email_quality" ? (
                      <Select
                        value={String(cond.value || "invalid")}
                        onValueChange={(val) =>
                          updateCondition(idx, { value: val })
                        }
                      >
                        <SelectTrigger className="h-8 min-w-[200px] flex-1 text-xs">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="valid" className="text-xs">
                            Валидный email (без ошибок)
                          </SelectItem>
                          <SelectItem value="invalid" className="text-xs">
                            Любая ошибка email (все битые)
                          </SelectItem>
                          <SelectItem value="typo_domain" className="text-xs">
                            Опечатка домена (gmail.con, ukr.ner и т.д.)
                          </SelectItem>
                          <SelectItem value="cyrillic" className="text-xs">
                            Кириллица в адресе
                          </SelectItem>
                          <SelectItem value="bad_syntax" className="text-xs">
                            Ошибка синтаксиса (.. / .@)
                          </SelectItem>
                          <SelectItem value="bad_tld" className="text-xs">
                            Битый домен (.com095, .c0m)
                          </SelectItem>
                        </SelectContent>
                      </Select>
                    ) : cond.field === "rating" ? (
                      <Select
                        value={
                          cond.value !== null && cond.value !== undefined && cond.value !== ""
                            ? String(cond.value)
                            : undefined
                        }
                        onValueChange={(val) =>
                          updateCondition(idx, { value: val })
                        }
                      >
                        <SelectTrigger className="h-8 min-w-[160px] flex-1 text-xs">
                          <SelectValue placeholder="Выберите рейтинг..." />
                        </SelectTrigger>
                        <SelectContent>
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
                    ) : cond.field === "tags" &&
                      (cond.operator === "contains" ||
                        cond.operator === "not_contains") &&
                      availableTags.length > 0 ? (
                      <Select
                        value={cond.value ? String(cond.value) : undefined}
                        onValueChange={(val) =>
                          updateCondition(idx, { value: val })
                        }
                      >
                        <SelectTrigger className="h-8 min-w-[200px] flex-1 text-xs">
                          <SelectValue placeholder="Выберите тег..." />
                        </SelectTrigger>
                        <SelectContent>
                          {availableTags.map((t) => (
                            <SelectItem
                              key={t.tag}
                              value={t.tag}
                              className="text-xs"
                            >
                              {t.tag} ({t.count.toLocaleString("ru-RU")})
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    ) : cond.field === "added_at" ? (
                      <Input
                        type="date"
                        value={String(cond.value ?? "")}
                        onChange={(e) =>
                          updateCondition(idx, { value: e.target.value })
                        }
                        className="h-8 min-w-[160px] flex-1 text-xs"
                      />
                    ) : cond.field === "email_status" &&
                      (cond.operator === "eq" || cond.operator === "neq") &&
                      emailStatuses.length > 0 ? (
                      <Select
                        value={cond.value ? String(cond.value) : undefined}
                        onValueChange={(val) =>
                          updateCondition(idx, { value: val })
                        }
                      >
                        <SelectTrigger className="h-8 min-w-[200px] flex-1 text-xs">
                          <SelectValue placeholder="Выберите статус..." />
                        </SelectTrigger>
                        <SelectContent>
                          {emailStatuses.map((st) => (
                            <SelectItem
                              key={st.status}
                              value={st.status}
                              className="text-xs"
                            >
                              {st.status} ({st.count.toLocaleString("ru-RU")})
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    ) : cond.field === "file_id" ? (
                      <Select
                        value={cond.value ? String(cond.value) : undefined}
                        onValueChange={(val) =>
                          updateCondition(idx, { value: val })
                        }
                      >
                        <SelectTrigger className="h-8 min-w-[200px] flex-1 text-xs">
                          <SelectValue placeholder="Выберите файл..." />
                        </SelectTrigger>
                        <SelectContent>
                          {files.map((f) => (
                            <SelectItem
                              key={f.id}
                              value={String(f.id)}
                              className="text-xs"
                            >
                              {f.original_name} (
                              {f.linked_customers.toLocaleString("ru-RU")})
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    ) : cond.field === "address_book_id" ? (
                      <Select
                        value={cond.value ? String(cond.value) : undefined}
                        onValueChange={(val) =>
                          updateCondition(idx, { value: val })
                        }
                      >
                        <SelectTrigger className="h-8 min-w-[200px] flex-1 text-xs">
                          <SelectValue placeholder="Выберите адресную книгу..." />
                        </SelectTrigger>
                        <SelectContent>
                          {addressBooks.map((ab) => (
                            <SelectItem
                              key={ab.id}
                              value={String(ab.id)}
                              className="text-xs"
                            >
                              {ab.name} (
                              {ab.customers_count.toLocaleString("ru-RU")})
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    ) : (
                      <Input
                        type="text"
                        value={String(cond.value ?? "")}
                        onChange={(e) =>
                          updateCondition(idx, { value: e.target.value })
                        }
                        placeholder={
                          cond.field === "email_domain"
                            ? "например: gmail.com"
                            : cond.field === "email_status"
                              ? "например: Active, Unsubscribed"
                              : "Значение..."
                        }
                        className="h-8 min-w-[180px] flex-1 text-xs"
                      />
                    )}
                  </>
                )}

                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  onClick={() => removeCondition(idx)}
                  className="ml-auto h-8 w-8 text-muted-foreground hover:bg-rose-50 hover:text-rose-600"
                  title="Удалить условие"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
