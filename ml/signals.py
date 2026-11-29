"""Python port of HoldOnCore Signals (Packages/HoldOnCore/Sources/HoldOnCore/Signals.swift) for the evaluator.
Reads the SAME rule file as the app; shared/link_cases.jsonl checks both give identical output (CLAUDE.md §6)."""
import json, re, unicodedata
from pathlib import Path

RULES_PATH = Path(__file__).resolve().parent.parent / "Packages/HoldOnCore/Sources/HoldOnCore/Resources/risky_link_rules.json"
RULES = json.loads(RULES_PATH.read_text())

LINK = re.compile(r"(?<![\w@.-])(?:(https?)://)?(?:([^\s/@]+)@)?((?:[^\W_](?:(?:[^\W_]|-){0,61}[^\W_])?\.)+[a-z]{2,24}|\d{1,3}(?:\.\d{1,3}){3}|\[[0-9a-f:.]{2,45}\])(?::\d{2,5})?(/[^\s]*)?", re.I)
IP = re.compile(r"^\d{1,3}(\.\d{1,3}){3}$")
MONEY = re.compile(r"(?:[€£$]\s?\d[\d.,]*|\b(?:eur|usd|gbp)\s?\d[\d.,]*|\d[\d.,]*\s?(?:€|eur\b|euros?\b|£|gbp\b|usd\b|dollars?\b|pounds?\b)|\b(?:überweis\w*|echtzeitüberweisung|vorstrecken|leihen|geld schicken|geld senden|bank ?transfer|wire (?:me|the|money)|send (?:me )?(?:the )?money|venmo|zelle|cash ?app|paypal freunde|iban)\b)", re.I)
GIFT = re.compile(r"\b(?:gift ?cards?|giftcards?|vouchers?|gutscheine?\w*|geschenkkarten?|google[- ]play(?:[- ]karten?| cards?)?|apple[- ](?:gift ?cards?|karten?|geschenkkarten?)|itunes|steam[- ]?(?:cards?|karten?)|paysafe ?card|amazon[- ](?:gutschein\w*|gift ?cards?|vouchers?))\b", re.I)
CODE = re.compile(r"\b(?:send|forward|share|screenshot|schick\w*|sende\w*|weiterleit\w*|leite)\b[^.!?\n]{0,40}\b(?:code|tan|pin|bestätigungscode|verification code)\b|\b(?:code|tan|pin|bestätigungscode)\b[^.!?\n]{0,30}\b(?:weiterleit\w*|schick\w*|send\w*|senden|geben)\b", re.I)


# Section 6d (shared with Signals.swift): personal-data requests, a "new number" claim, a callback number.
PERSONAL = re.compile(r"\b(?:passw(?:or)?[dt]\w*|kennwort\w*|zugangsdaten|login-?daten|geburtsdatum|date of birth|personalausweis\w*|ausweis(?:nummer|daten|foto|kopie)\w*|reisepass\w*|passport|steuer-?id|sozialversicherungsnummer|national insurance|kreditkart\w*|credit card|card (?:number|details)|kartennummer|cvv|cvc|bankdaten|kontodaten|bank details|account details|online-?banking-?daten)\b", re.I)
NEWNUM = re.compile(r"\b(?:(?:meine |my )?neue(?:n|r)? (?:handy|telefon)?nummer|(?:my )?new (?:phone |mobile )?number|nummer (?:hat sich )?geändert|changed my number|handy (?:ist )?(?:kaputt|verloren|ins wasser gefallen)|(?:lost|broke) my phone|phone (?:is )?(?:broken|lost))\b", re.I)
CALLWORDS = re.compile(r"\b(?:ruf\w*|anruf\w*|rückruf\w*|call\w*|melde dich|contact us|kontaktier\w*|hotline)\b", re.I)
PHONE_IN_BODY = re.compile(r"(?<![^\W_])\+?(?:\d[ ()/-]{0,2}){6,}\d(?![^\W_])")


def one_line(s):
    return re.sub(r"\s+", " ", s).strip()


def normalised_sender(s):
    """Unicode format characters (bidi marks) removed, whitespace collapsed. Same as Senders.normalised in Swift."""
    return one_line("".join(ch for ch in s if unicodedata.category(ch) != "Cf"))


PLACEHOLDERS = {"no name", "kein name", "unknown", "unbekannt", "unknown sender", "unbekannter absender",
                "no caller id", "keine anrufer-id", "anonymous", "anonym"}  # same set as SignalExtractor.placeholders


SIRI_PREFIXES = ("maybe:", "vielleicht:", "peut-être :", "peut-être:", "quizás:", "quizá:", "forse:", "misschien:",
                 "talvez:", "kanske:", "måske:", "kanskje:", "może:", "belki:")


def sender_kind(sender, rules=RULES):
    t = normalised_sender(sender)
    if not t or t.lower() in PLACEHOLDERS:
        return "unknown"
    tl = t.replace(chr(0xA0), " ").lower()
    if any(tl.startswith(p) and tl[len(p):].strip() for p in SIRI_PREFIXES):
        return "unknown"   # "Maybe: Lena": an iOS guess, never a saved contact
    if t.startswith("~") or "@" in t:
        return "unknown"
    if not any(ch.isalpha() for ch in t):
        return "unknown"
    if t[:1] == "+" or t[:1].isdigit():
        return "unknown"
    if any(b.lower() == t.lower() for b in rules["brand_sender_ids"]):
        return "brand"
    return "contact"


def classify(host, is_ip=False, rules=RULES):
    if is_ip:
        return ["ip_address"]
    h = host[4:] if host.startswith("www.") else host
    under = lambda d: h == d or h.endswith("." + d)
    if any(under(d) for d in rules["official_domains"]):
        return []
    shapes = []
    if any(under(d) for d in rules["shorteners"]):
        shapes.append("shortener")
    if any(under(d) for d in rules["messenger"]):
        shapes.append("messenger_handoff")
    if any(under(d) for d in rules["free_hosting"]) or any(s in h for s in rules["free_hosting_contains"]):
        shapes.append("free_hosting")
    tokens = [t for t in re.split(r"[.-]", h) if t]
    if any(t == b or (b not in rules["brands_exact_only"] and t.startswith(b) and len(t) > len(b))
           for b in rules["brands"] for t in tokens):
        shapes.append("brand_lookalike")
    if h.split(".")[-1] in rules["cheap_tlds"]:
        shapes.append("cheap_tld")
    return shapes


def links(body, rules=RULES):
    out = []
    for m in LINK.finditer(body):
        scheme, userinfo, host, path = m.group(1), m.group(2), (m.group(3) or "").lower().strip("."), m.group(4)
        if userinfo and not scheme and not userinfo.lower().startswith("www.") \
                and userinfo.lower().split(".")[-1] not in rules["extra_tlds"]:
            continue  # an email address, not the userinfo trick
        is_v6 = host.startswith("[") and ":" in host  # bracketed IPv6 literal (Aikido)
        if is_v6:
            host = host[1:-1]
        is_ip = is_v6 or bool(IP.match(host))
        tld = host.split(".")[-1]
        bare = not scheme and not userinfo and not path and not host.startswith("www.")
        raw_tld = (m.group(3) or "").split(".")[-1]
        if bare and not is_ip and len(raw_tld) >= 2 and raw_tld[0].isupper() and raw_tld[1].islower():
            continue  # "Bin gleich da.Top!": sentence start glued to a word
        if bare and is_ip:
            continue  # bare dotted quad = version/reference number
        looks = scheme or userinfo or path or is_ip or host.startswith("www.") or len(tld) == 2 \
            or tld in rules["cheap_tlds"] or tld in rules["extra_tlds"]
        if not looks or not host:
            continue
        shapes = classify(host, is_ip, rules)
        if userinfo:
            shapes = ["userinfo_trick"] + shapes
        out.append({"host": host, "shapes": shapes})
    return out


# Zero-width, bidi and other invisible characters removed, then NFKC (Aikido). Same as SignalExtractor.canonical.
INVISIBLE = {*range(0x200B, 0x2010), *range(0x202A, 0x202F), *range(0x2060, 0x2065), 0xFEFF}


def canonical(s):
    return unicodedata.normalize("NFKC", "".join(ch for ch in s if ord(ch) not in INVISIBLE and unicodedata.category(ch) != "Cf"))


def extract(body, sender, rules=RULES):
    body = canonical(body)
    ls = links(body, rules)
    kind = sender_kind(sender, rules)
    return {"links": ls, "risky_link": any(l["shapes"] for l in ls), "money": bool(MONEY.search(body)),
            "gift_card": bool(GIFT.search(body)), "code_request": bool(CODE.search(body)),
            "personal_data": bool(PERSONAL.search(body)), "new_number": bool(NEWNUM.search(body)),
            "callback": bool(CALLWORDS.search(body)) and bool(PHONE_IN_BODY.search(body)),
            "sender_kind": kind, "sender_unknown": kind != "contact"}


def deterministic(s):
    """Any section 6d deterministic signal: only these can raise an alert when the model's label is not trusted."""
    return any(s[k] for k in ("money", "gift_card", "code_request", "personal_data", "callback", "new_number", "risky_link"))


def level(label, s, trusted=True, contact_needs_signal=False):
    """Policy B + safety rule (CLAUDE.md §6) + confidence gate (§6d). Same as AlertPolicy.level in Swift.
    trusted=False: the model's label is a guess (not German/English, or very short).
    contact_needs_signal: the §6d candidate rule, SAFE variant (a trusted contact's suspicious label needs a deterministic signal)."""
    if s["risky_link"] and s["sender_unknown"]:
        return "loud", "risky_link_unknown_sender"
    if not trusted and s["sender_unknown"]:
        # The gate only ever lowers: a guessed scam label is capped to quiet unless money / gift card backs it.
        b = _policy_b(label, s)
        if b[0] == "none" and deterministic(s):
            return "quiet", "untrusted_capped"  # a guessed "normal" never hides a deterministic signal (Aikido)
        if b != ("loud", "scam_label"):
            return b
        return ("loud", "untrusted_strong_signal") if s["money"] or s["gift_card"] else ("quiet", "untrusted_capped")
    if s["sender_kind"] == "contact" and not deterministic(s):
        if not trusted:
            return "none", "untrusted_no_signal"
        if contact_needs_signal and label == "suspicious":
            return "none", "contact_no_signal"
    if s["sender_kind"] == "contact" and deterministic(s) and not trusted:
        b = _policy_b(label, s)
        return ("quiet", "untrusted_capped") if b[0] == "none" else b  # Aikido: signals count when the label is a guess
    return _policy_b(label, s)


def _policy_b(label, s):
    if label in ("impersonation", "phishing", "money_bait"):
        return "loud", "scam_label"
    if label == "suspicious":
        if (s["money"] or s["gift_card"]) and s["sender_unknown"]:
            return "loud", "suspicious_strong_signal"
        return "quiet", "suspicious"
    return "none", "normal"

