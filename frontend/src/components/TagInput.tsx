import { useState } from "react";
import { Plus, Tag, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

interface TagInputProps {
  value: string[];
  onChange: (next: string[]) => void;
  suggestions?: string[];
  placeholder?: string;
  compact?: boolean;
  className?: string;
}

export function TagInput({
  value,
  onChange,
  suggestions = [],
  placeholder = "Введите тег и нажмите Enter...",
  compact = false,
  className,
}: TagInputProps) {
  const [draft, setDraft] = useState("");

  const addTags = (raw: string) => {
    const parts = raw
      .split(/[,;]+/)
      .map((s) => s.trim())
      .filter(Boolean);
    if (!parts.length) return;
    const existingLower = new Set(value.map((t) => t.toLowerCase()));
    const next = [...value];
    for (const p of parts) {
      if (!existingLower.has(p.toLowerCase())) {
        existingLower.add(p.toLowerCase());
        next.push(p);
      }
    }
    onChange(next);
    setDraft("");
  };

  const removeTag = (tag: string) => {
    onChange(value.filter((t) => t !== tag));
  };

  const availableSuggestions = suggestions.filter(
    (s) => !value.some((v) => v.toLowerCase() === s.toLowerCase())
  );

  return (
    <div className={cn("space-y-1.5", className)}>
      <div
        className={cn(
          "flex flex-wrap items-center gap-1.5 rounded-lg border border-input bg-card px-2.5 shadow-2xs focus-within:border-ring focus-within:ring-2 focus-within:ring-ring/40",
          compact ? "min-h-8 py-1" : "min-h-9 py-1.5"
        )}
      >
        <Tag className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
        {value.map((tag) => (
          <Badge
            key={tag}
            variant="default"
            className="gap-1 rounded-md py-0.5 pr-1 pl-2 text-[11px]"
          >
            <span>{tag}</span>
            <button
              type="button"
              onClick={() => removeTag(tag)}
              className="cursor-pointer rounded-sm p-0.5 hover:bg-indigo-200/70"
              aria-label={`Удалить тег ${tag}`}
            >
              <X className="h-2.5 w-2.5" />
            </button>
          </Badge>
        ))}
        <input
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === ",") {
              e.preventDefault();
              addTags(draft);
            } else if (e.key === "Backspace" && !draft && value.length > 0) {
              removeTag(value[value.length - 1]);
            }
          }}
          onBlur={() => {
            if (draft.trim()) addTags(draft);
          }}
          placeholder={value.length === 0 ? placeholder : "Ещё тег..."}
          className="min-w-[120px] flex-1 bg-transparent text-xs text-foreground outline-none placeholder:text-muted-foreground"
        />
        {draft.trim() && (
          <button
            type="button"
            onMouseDown={(e) => {
              e.preventDefault();
              addTags(draft);
            }}
            className="inline-flex cursor-pointer items-center gap-0.5 rounded-md bg-accent px-1.5 py-0.5 text-[11px] font-medium text-accent-foreground hover:bg-indigo-100"
          >
            <Plus className="h-3 w-3" />
            Добавить
          </button>
        )}
      </div>

      {availableSuggestions.length > 0 && (
        <div className="flex flex-wrap items-center gap-1">
          <span className="text-[11px] text-muted-foreground">Быстро:</span>
          {availableSuggestions.slice(0, 8).map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => addTags(s)}
              className="cursor-pointer rounded-md border border-border bg-card px-2 py-0.5 text-[11px] text-muted-foreground transition hover:border-primary/40 hover:bg-accent hover:text-accent-foreground"
            >
              + {s}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
