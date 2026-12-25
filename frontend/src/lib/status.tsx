import { Star } from "lucide-react";
import { Badge } from "@/components/ui/badge";

const UNSENDABLE_SET = new Set([
  "unsubscribed",
  "bounced",
  "bounce",
  "hard_bounce",
  "hard bounce",
  "soft_bounce",
  "soft bounce",
  "spam",
  "complained",
  "complaint",
  "invalid",
  "blocked",
  "disabled",
  "inactive",
  "deleted",
  "blacklisted",
  "rejected",
  "not available",
  "you cant send emails to this address",
  "you can't send emails to this address",
  "отписан",
  "отписка",
  "спам",
  "ошибка",
  "неактивен",
  "удален",
  "невалидный",
]);

const POSITIVE_SET = new Set([
  "active",
  "confirmed",
  "subscribed",
  "valid",
  "deliverable",
  "активен",
  "подписан",
]);

export function isUnsendableStatus(status: string | null | undefined): boolean {
  if (!status) return false;
  return UNSENDABLE_SET.has(status.trim().toLowerCase());
}

export function EmailStatusBadge({ status }: { status: string | null | undefined }) {
  if (!status) {
    return <span className="text-xs text-slate-300">—</span>;
  }
  const low = status.trim().toLowerCase();
  const variant = UNSENDABLE_SET.has(low)
    ? "destructive"
    : POSITIVE_SET.has(low)
      ? "success"
      : "secondary";
  return (
    <Badge variant={variant} className="text-[11px]">
      {status}
    </Badge>
  );
}

export function RatingStars({ rating }: { rating: number | null | undefined }) {
  if (rating === null || rating === undefined) {
    return <span className="text-xs text-slate-300">—</span>;
  }
  return (
    <div
      className="inline-flex items-center gap-0.5"
      title={`Рейтинг: ${rating} из 5`}
    >
      {[1, 2, 3, 4, 5].map((n) => (
        <Star
          key={n}
          className={`h-3.5 w-3.5 ${
            n <= rating
              ? "fill-amber-400 text-amber-400"
              : "text-slate-200"
          }`}
        />
      ))}
    </div>
  );
}

export function formatDateShort(raw: string | null | undefined): string {
  if (!raw) return "—";
  return raw.slice(0, 10);
}

const EMAIL_ERROR_LABELS: Record<string, string> = {
  typo_domain: "Опечатка домена",
  cyrillic: "Кириллица",
  bad_syntax: "Ошибка синтаксиса",
  bad_tld: "Битый домен",
};

export function EmailErrorBadge({ error }: { error: string | null | undefined }) {
  if (!error) return null;
  return (
    <Badge variant="destructive" className="text-[10px]">
      {EMAIL_ERROR_LABELS[error] || error}
    </Badge>
  );
}
