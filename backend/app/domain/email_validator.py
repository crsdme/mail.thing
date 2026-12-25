import re


CYRILLIC_RE = re.compile(r"[а-яА-ЯёЁіїєґІЇЄҐ]")
VALID_LOCAL_RE = re.compile(r"^[a-zA-Z0-9.!#$%&'*+/=?^_`{|}~-]+$")
VALID_DOMAIN_LABEL_RE = re.compile(r"^[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?$")

KNOWN_TYPO_DOMAINS: frozenset[str] = frozenset({
    # gmail typos
    "gamil.com", "gmial.com", "gmal.com", "gmai.com", "gmil.com", "gnail.com",
    "gimail.com", "gmaik.com", "gmaill.com", "gmail.con", "gmail.co", "gmail.cm",
    "gmail.om", "gmail.vom", "gmail.xom", "gmail.cmo", "gmail.ocm", "gmail.ru",
    "gmail.ua", "gmail.com.ua", "gmail.net", "gmail.org", "gmeil.com", "gmsil.com",
    "gmaol.com", "gmael.com", "gmali.com", "qmail.com", "hmail.com", "jmail.com",
    "fmail.com", "vmail.com",
    # ukr.net typos
    "ukr.ner", "ukr.nte", "ukr.met", "ukr.et", "ukr.ne", "ukr.bet", "ukr.ney",
    "ukr.com", "ukr.neto", "ukr.nen", "ukr.neg", "urk.net", "uk.net", "ukrnet.ua",
    "mail.ukr",
    # icloud / outlook / hotmail / yahoo / i.ua / meta.ua typos
    "icloud.con", "icoud.com", "iclod.com", "iclud.com", "icloud.co", "icloud.ru",
    "outlok.com", "outlook.con", "hotmal.com", "hotmail.con", "hotmai.com",
    "yaho.com", "yahoo.con", "yahooo.com", "i.au", "meta.au", "mail.ur",
    "yandex.ur", "bigmir.ner", "bigmir.met",
})

CANONICAL_MAJOR_DOMAINS: tuple[str, ...] = (
    "gmail.com",
    "ukr.net",
    "icloud.com",
    "hotmail.com",
    "outlook.com",
    "yahoo.com",
    "bigmir.net",
)


def _levenshtein_is_one(a: str, b: str) -> bool:
    """Fast O(n) check whether Levenshtein edit distance between a and b is exactly 1."""
    la, lb = len(a), len(b)
    if abs(la - lb) > 1 or a == b:
        return False
    if la == lb:
        diffs = 0
        for ca, cb in zip(a, b):
            if ca != cb:
                diffs += 1
                if diffs > 1:
                    return False
        return diffs == 1
    if la > lb:
        a, b = b, a
        la, lb = lb, la
    i = j = diffs = 0
    while i < la and j < lb:
        if a[i] == b[j]:
            i += 1
            j += 1
        else:
            diffs += 1
            if diffs > 1:
                return False
            j += 1
    return True


def classify_email_error(email: str, domain: str | None = None) -> str | None:
    """Return an error code if email has syntax/encoding/typo issues, or None if valid."""
    if not email or "@" not in email:
        return "bad_syntax"

    if CYRILLIC_RE.search(email):
        return "cyrillic"

    if not email.isascii():
        return "bad_syntax"

    parts = email.split("@")
    if len(parts) != 2:
        return "bad_syntax"

    local, dom = parts[0], (domain or parts[1]).lower()
    if not local or not dom or "." not in dom:
        return "bad_syntax"

    if local.startswith(".") or local.endswith(".") or ".." in local:
        return "bad_syntax"

    if not VALID_LOCAL_RE.match(local):
        return "bad_syntax"

    if dom.startswith(".") or dom.endswith(".") or ".." in dom:
        return "bad_syntax"

    labels = dom.split(".")
    tld = labels[-1]
    if len(tld) < 2 or not tld.isalpha():
        return "bad_tld"

    for lbl in labels:
        if not VALID_DOMAIN_LABEL_RE.match(lbl):
            return "bad_syntax"

    if dom in KNOWN_TYPO_DOMAINS:
        return "typo_domain"

    # Catch 1-character typos of major email providers (e.g. gmaul.com, ukr.ney)
    if dom not in CANONICAL_MAJOR_DOMAINS and len(dom) >= 7:
        for canon in CANONICAL_MAJOR_DOMAINS:
            if _levenshtein_is_one(dom, canon):
                return "typo_domain"

    return None
