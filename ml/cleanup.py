"""KA§5 local cleanup of the distil synthetic train set (CLAUDE.md M4, KA§5, KB§3).

Usage:
  python ml/cleanup.py --runs data/private/full-1 data/private/susp-1 --out data/private/cleaned-1

  python ml/cleanup.py ... --verify-manifest <reviewed dir>/input_manifest.json   # refuse inputs whose SHA-256 changed
  python ml/cleanup.py --self-test

Deterministic (seed 20261128). Reuses ml/prompt.py and ml/smoke_gate.py. Writes a distil Dataset dir:
train.jsonl (seeds first, then cleaned rows, user/assistant only), test.jsonl, config.yaml, job_description.json,
plus private sidecars sender_map.tsv, cleaned_meta.jsonl, cleanup_report.json and input_manifest.json (SHA-256 of every
input and of the four files to upload). Upload only the four dataset files, and only if their SHA-256 matches the manifest.
Security (Aikido): malformed rows and non-labels are refused (too many stop the run), repaired seed clones and near
duplicates of seeds are dropped, sender anonymisation is total, and phone numbers, e-mail addresses, IBANs and personal URL
tokens in seeds, eval and train rows are replaced by fictional values of the same shape; a final gate re-checks every
uploadable user turn and writes nothing if anything is left.
"""
import argparse, hashlib, json, random, re, shutil, sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from prompt import LABELS, one_line, user_turn, history_lines  # noqa: E402
from smoke_gate import repair, parse, links, BANK, PARCEL, DE, grams  # noqa: E402

SEED = 20261128
ROOT = Path(__file__).resolve().parent.parent
TARGET = dict(impersonation=0.20, phishing=0.20, money_bait=0.13, suspicious=0.15, normal=0.32)   # approved generation targets
KA5_TARGET = dict(impersonation=0.20, phishing=0.20, money_bait=0.13, suspicious=0.12, normal=0.35)
SHORT = 15        # "very short reply": history + new message, one line, at most this many chars
SHORT_MAX = 3     # identical very short replies allowed

U = lambda r: next(m["content"] for m in r["messages"] if m["role"] == "user")
SYS = lambda r: next((m["content"] for m in r["messages"] if m["role"] == "system"), None)
A = lambda r: r["messages"][-1]["content"]

# ---------------------------------------------------------------- language
DE_W = set("""und ich du nicht ist das sie ihr ihre bitte mein meine dein deine kannst heute wir bei der die den dem des ein eine einen
einem hier hallo mir dir mich dich mal noch schon auch auf für mit von zu zum zur wie wer gleich bin hab habe haben hat uns euch
nummer gegeben passt uhr morgen danke lautet niemandem niemanden kunde termin sendung paket konto erinnerst getroffen kennengelernt
bestell unterwegs gehts geht handy neue neuer neues schreib gewinn woche wegen oder aber nur jetzt kein keine sind wird wurde werden
ihren ihrem ihnen schatz liebe lieber grüße gruß guten tag abend nach über unter vom beim mach machen kommst komme bis teile gib
weiter""".split())
EN_W = set("""the you your and is to my me for it this have are can please i'm thanks thank late save table stranger long time see thought
reach out running mins just get got what how new number phone mum dad call been here there of with from that be you're don't
can't it's i'll we're our us they them would could should need want know today tomorrow tonight back sorry love send sent
account bank card parcel delivery fee pay payment click link share anyone never verify""".split())
_RANGES = [(0x400, 0x4ff), (0x600, 0x6ff), (0x590, 0x5ff), (0x3040, 0x30ff), (0x4e00, 0x9fff), (0xac00, 0xd7af), (0xe00, 0xe7f)]
OTHER = re.compile("[" + "".join(chr(a) + "-" + chr(b) for a, b in _RANGES) + "]|[ăắằẳẵặấầẩẫậđếềểễệốồổỗộơớờởỡợưứừửữự]", re.I)
OTHER_W = re.compile(r"\b(est|merci|bonjour|vous|nous|pour|avec|hola|gracias|usted|está|porque|ciao|grazie|sono|perché|"
                     r"bedankt|alsjeblieft|niet|merhaba|teşekkür|için|dziękuję|jest|cześć|obrigado|você)\b", re.I)


def lang_scores(text):
    words = re.findall(r"[a-zäöüß']+", text.lower())
    de = sum(w in DE_W for w in words) + 2 * len(re.findall(r"[äöüß]", text.lower())) + len(DE.findall(text))
    en = sum(w in EN_W for w in words)
    return de, en


def language(p):
    """'de', 'en' or 'other' (out of scope) for a parsed row."""
    text = " ".join(p["history"] + [p["body"]])
    if OTHER.search(text) or len(OTHER_W.findall(text)) >= 2:
        return "other"
    de, en = lang_scores(text)
    if de != en:
        return "de" if de > en else "en"
    s = p["sender"]
    if s.startswith("+49") or re.search(r"[äöüß]|\b(Chefin|Onkel|Tante|Oma|Opa|Mutti|Vati|Papa)\b", s):
        return "de"
    return "en"


# ---------------------------------------------------------------- near duplicates (exact Jaccard, prefix filtering)
def dedup_text(p):
    return " ".join(p["history"] + [p["body"]])


class PrefixIndex:
    """Exact Jaccard >= 0.6 search via prefix filtering: tokens ordered rare-first; two sets with J >= t share a token in
    their prefixes of length |S| - ceil(t|S|) + 1. Candidates are verified with the exact Jaccard."""

    def __init__(self, order):
        self.order, self.index, self.sets = order, defaultdict(list), []

    def _sorted(self, s):
        return sorted(s, key=lambda g: (self.order.get(g, 0), g))

    @staticmethod
    def _plen(n):
        return n - (3 * n + 4) // 5 + 1   # n - ceil(0.6 n) + 1, integer arithmetic

    def add(self, s):
        k = len(self.sets)
        self.sets.append(s)
        for g in self._sorted(s)[: self._plen(len(s))]:
            self.index[g].append(k)

    def match(self, s):
        """index of the first stored set with Jaccard >= 0.6, or None."""
        n, seen = len(s), set()
        for g in self._sorted(s)[: self._plen(n)]:
            for k in self.index.get(g, ()):
                if k in seen:
                    continue
                seen.add(k)
                o = self.sets[k]
                if not (3 * n <= 5 * len(o) and 3 * len(o) <= 5 * n):
                    continue
                inter = len(s & o)
                if inter * 5 >= 3 * (n + len(o) - inter):
                    return k
        return None


# ---------------------------------------------------------------- senders
BARE_ROLES = {r.lower() for r in """Mama Papa Mum Mom Dad Daddy Mommy Mummy Mami Papi Mutti Vati Mutter Vater Mother Father Ma Pa
Oma Opa Omi Opi Grandma Grandpa Granny Grandad Granddad Gran Nan Nana Nanna Grandmother Grandfather Großmutter Großvater""".split()}
ROLE_W = {w.lower() for w in """Chef Chefin Boss Onkel Tante Uncle Aunt Auntie Oma Opa Grandma Grandpa Nan Nana Gran Granny Mama Papa
Mum Mom Dad Mutti Vati Mutter Vater Mother Father Bruder Schwester Brother Sister Sis Bro Cousin Cousine Neffe Nichte Sohn Tochter
Son Daughter Schatz Babe Kollege Kollegin Colleague Nachbar Nachbarin Neighbour Neighbor Trainer Trainerin Coach Pastor Pfarrer
Lehrer Lehrerin Teacher Doctor Dr Dr. Arzt Ärztin Vermieter Vermieterin Landlord Hausmeister Manager Teamleiter Teamleiterin CEO
Mr Mr. Mrs Mrs. Ms Ms. Miss Herr Frau Prof Prof. Investment Invest Investor Trader Krypto Crypto CryptoMentor Mentor Berater
Beraterin Beratung Recruitment Recruiter Recruiting HR Team Support Service Kundenservice Homejob Job Jobs Karriere Remote RemoteJobs
Gewinnspiele Gewinnspiel Unbekannt Unknown Desk Refunds Security Sicherheit Alerts Alert Paket Delivery Parcels Info Help Hilfe
Kontakt Rechnung Rechnungsstelle Versand Zustellung Paketdienst DE UK Deutschland Office Admin Agent Officer Hotline Kunden Bank
Verify Customer Care Rewards Gewinn Kunde Update Updates Benachrichtigung Lotto Lottery Prize Promo Shop Store Online Mitte Berlin Hamburg München London Manchester""".split()}
TITLE_LAST = {"herr", "frau", "mr", "mr.", "mrs", "mrs.", "ms", "ms.", "dr", "dr.", "prof", "prof."}
BRANDS = [b.replace("_", " ").lower() for b in """Sparkasse DHL Evri HSBC Barclays PayPal Telekom HMRC Royal_Mail RoyalMail Zoll
Finanzamt Zollamt Volksbank Hermes DPD Amazon Amzn Netflix Vodafone Chase Lloyds NatWest Santander Monzo ING DKB N26 Commerzbank Postbank
Deutsche_Bank Deutsche_Post Post O2 EE BT Apple iCloud Google Microsoft WhatsApp Instagram Facebook Meta eBay Klarna UPS FedEx USPS
GLS Revolut Wells_Fargo Bank_of_America IRS Medicare DVLA NHS 1&1 Congstar Otto Zalando Lidl Aldi Rewe Edeka Deutsche_Bahn
Uber Bolt Lieferando Booking Airbnb Steam Binance Coinbase Bitpanda Trade_Republic Allianz AOK Techniker ADAC Rundfunk ARD
ZDF Polizei Police Bundesagentur Jobcenter Elster Verizon AT&T T-Mobile Sky Vinted Kleinanzeigen Spotify Disney Halifax
Nationwide TSB Virgin Tesco Sainsbury Asda Argos Currys Ofcom TV_Licensing Gov.uk Bundesbank Visa Mastercard Amex
American_Express Western_Union MoneyGram Kraken Bitcoin Telegram Yodel Parcelforce DVSA Rentenversicherung Krankenkasse Barmer
DAK Stadtwerke E.ON Vattenfall EnBW Netto Penny Kaufland Rossmann MediaMarkt Saturn Lufthansa Ryanair easyJet Eurowings FlixBus
Hellofresh Temu Shein AliExpress Etsy Outlook Hotmail Yahoo Norton McAfee Avast Experian Equifax Capital_One Citibank Venmo
Zelle CashApp Cash_App Comdirect Consorsbank Targobank HypoVereinsbank Raiffeisen Sparda Hanseatic Openbank Starling
Barclaycard LinkedIn Indeed StepStone Xing Tinder Roblox Fortnite PlayStation Xbox Nintendo""".split()]
_BR_SHORT = {b for b in BRANDS if len(b) <= 3 or b in ("post", "otto", "sky", "meta", "visa", "steam", "bolt", "zoll", "chase", "penny", "netto")}
BRAND_RE = re.compile("|".join(
    (r"(?<![a-z])" + re.escape(b) + r"(?![a-z])") if b in _BR_SHORT else re.escape(b) for b in sorted(BRANDS, key=len, reverse=True)), re.I)

DE_M = """Lukas Jonas Leon Finn Paul Felix Maximilian Elias Noah Ben Tim Jan Niklas Moritz Florian Sebastian Tobias Stefan Matthias
Andreas Thomas Michael Christian Daniel Markus Kai Jakob Lars Henrik Ole Jannik Fabian Dominik Patrick Benedikt Timo Malte Rolf
Dieter Uwe Jürgen Mehmet Luca Matteo Ralf Gerd Torsten Sven Björn Nils Jens Frank Philipp Simon""".split()
DE_F = """Lena Anna Laura Lea Sophie Marie Hannah Emilia Mia Lina Julia Sarah Katharina Johanna Clara Nina Sabine Claudia Petra Monika
Kerstin Birgit Jana Franziska Vanessa Melanie Carina Theresa Greta Ida Frieda Heike Ute Anja Silke Svenja Merle Pia Ayşe Elif Ella
Emma Charlotte Helga Ingrid Karin Doris Renate Jasmin""".split()
EN_M = """James Oliver Harry Jack George Noah Charlie Jacob Thomas Oscar William Henry Leo Alfie Joshua Freddie Archie Ethan Isaac
Alexander Daniel Samuel Benjamin Lucas Ryan Nathan Liam Mason Logan Owen Omar Ravi Sanjay Carlos Kieran Callum Declan Rory Tyler
Brandon Marcus Andre Jamal Stuart Graham Duncan Connor Aiden""".split()
EN_F = """Olivia Amelia Isla Ava Emily Sophia Grace Lily Freya Ella Mia Chloe Ruby Evie Poppy Charlotte Jessica Hannah Megan Lauren
Abigail Madison Zoe Natalie Rebecca Claire Fiona Helen Karen Priya Aisha Mei Sofia Maya Leah Molly Holly Rosie Kayla Ashley Tanya
Gemma Kirsty Nicola Siobhan Ellie Martha Imogen Harriet""".split()
DE_FIRST, EN_FIRST = DE_M + DE_F, EN_M + EN_F
MALE = {n.lower() for n in DE_M + EN_M + """Pete Dave Michael Jake Klaus Kevin Ray Bob Alan Julian Dan Danny Mike Steve Chris Matt Josh
Nick Rob Mark Peter John David Tom Gary Jay Joe Kev Marcel Max Ben Tim""".split()}
FEMALE = {n.lower() for n in DE_F + EN_F + """Rachel Lena Carol Renate Katie Frauke Jess Lisa Jodie Diane Tina Jen Amy Beth Kate Lucy
Anne Alexandra Jemma Jenny Kelsey Mareike Marlene Nadine Ruth Tanja Kelly Karin""".split()}
ROLE_M = {w.lower() for w in """Onkel Uncle Opa Grandpa Papa Dad Chef Herr Mr Mr. Bruder Brother Bro Sohn Son Vater Father Kollege
Nachbar Neighbour Neighbor Vermieter Landlord Lehrer Arzt Pfarrer Pastor Trainer Berater""".split()}
ROLE_F = {w.lower() for w in """Tante Aunt Auntie Oma Grandma Gran Granny Nan Nana Mama Mum Mom Chefin Frau Mrs Mrs. Ms Ms. Miss
Schwester Sister Sis Tochter Daughter Mutter Mother Kollegin Nachbarin Vermieterin Lehrerin Ärztin Gewinnerin Trainerin Beraterin""".split()}
DE_LAST = """Müller Schmidt Schneider Fischer Weber Meyer Wagner Becker Schulz Hoffmann Schäfer Koch Bauer Richter Klein Wolf Schröder
Neumann Schwarz Zimmermann Braun Krüger Hofmann Hartmann Lange Schmitt Werner Schmitz Krause Meier Lehmann Schmid Schulze Maier
Köhler Herrmann König Walter Mayer Huber Kaiser Fuchs Peters Lang Scholz Möller Weiß Jung Hahn Schubert Vogel Friedrich Keller
Günther Frank Berger Winkler Roth Beck Lorenz Baumann Franke Albrecht Schuster Simon Ludwig Böhm Winter Kraus Martin Schumacher
Krämer Vogt Stein Jäger Otto Sommer Groß Seidel Heinrich Brandt Haas Yılmaz Kaya Demir Öztürk Nowak Kowalski Petrović Rossi
Engel Pohl Horn Busch Bergmann Voigt Sauer Arnold Wolff Pfeiffer""".split()
EN_FIRST = """James Oliver Harry Jack George Noah Charlie Jacob Thomas Oscar William Henry Leo Alfie Joshua Freddie Archie Ethan Isaac
Alexander Daniel Samuel Benjamin Lucas Ryan Nathan Liam Mason Logan Owen Olivia Amelia Isla Ava Emily Sophia Grace Lily Freya Ella
Mia Chloe Ruby Evie Poppy Charlotte Jessica Hannah Megan Lauren Abigail Madison Zoe Natalie Rebecca Claire Fiona Helen Karen Priya
Aisha Omar Ravi Sanjay Mei Wei Carlos Sofia Maya Leah Molly Holly Rosie Kieran Callum Declan Rory Tyler Brandon Kayla Ashley
Marcus Andre Jamal Tanya Gemma Kirsty Stuart Graham Duncan Nicola Siobhan Connor Aiden Ellie Martha Imogen Harriet""".split()
EN_LAST = """Smith Jones Taylor Brown Williams Wilson Johnson Davies Robinson Wright Thompson Evans Walker White Roberts Green Hall Wood
Jackson Clarke Patel Khan Lewis James Phillips Mason Mitchell Rose Davis Rodriguez Cox Alexander Campbell Johnston Moore O'Neill
Doherty Stewart Quinn Murphy Graham Hamilton Murray Hughes Robertson Thomson Scott Macdonald Reid Clark Ross Young Watson Paterson
Morrison Miller Anderson Martin Harris Kelly Turner Cooper Ward Bennett Gray Carter Price Bailey Parker Collins Edwards Morgan
Nguyen Chen Singh Shah Ali Okafor Adeyemi Nair Sharma Fernandes Lopez Garcia Kim Hill Baker Adams Nelson Lee Perez Ramirez Foster
Russell Fletcher Barnes Hayes Holmes Lawson Marsh Pearce Simmons Webb Dixon Hunt""".split()
FIRST_SET = {n.lower() for n in DE_FIRST + EN_FIRST}
LAST_SET = {n.lower() for n in DE_LAST + EN_LAST}
KNOWN_NAMES = FIRST_SET | LAST_SET | {n.lower() for n in """Rachel Lena Tom Sarah Priya Sabine Dieter Pete Dave Michael Weber Berger
Neumann Andreas Jake Carol Klaus Renate Anna Marcus Emma Grace Katie Alex Kai Frauke Timmermann Jess Sam Liam Lisa Kevin Jodie Ravi
Stefan Ray Bob Karen Alan Diane Claire Bergmann Hartmann Sophie Jonas Julian Lucas Tobias Lukas Markus Julia Katharina Sandra
Kerstin Dan Danny Mike Steve Chris Matt Ben Josh Tina Kim Nick Rob Jen Amy Beth Kate Lucy Anne Mark Paul Peter John David""".split()}

PHONE_RE = re.compile(r"^\+?[\d\s()\-./]{5,}$")
EMAIL_RE = re.compile(r"^([^@\s]+)@([^@\s]+\.[^@\s]+)$")
FUNCTIONAL_LOCAL = re.compile(r"^(no-?reply|noreply|do-?not-?reply|info|service|support|kundenservice|security|sicherheit|"
                              r"alerts?|billing|refunds?|jobs?|karriere|career|careers|gewinn|loans?|kredit|team|hello|kontakt|contact|"
                              r"admin|account|accounts|verify|notification|notifications|news|hr|recruiting|bewerbung|zahlung|payment)"
                              r"([._-][a-z0-9]+)*$", re.I)
US_AREAS = """201 202 206 212 213 214 215 216 267 301 303 305 310 312 313 314 317 323 404 407 408 412 415 469 480 503 504 510
512 516 602 614 615 617 619 626 646 702 704 713 718 720 773 786 801 804 813 818 832 858 904 916 917 919 949 954 972 980""".split()
SEP = re.compile(r"[\s_\-]+")
# a word containing one of these is a descriptor (kept): "~FastLoan Approved", "~Lisa Karriereberatung", "~CryptoTrader_Jay"
DESC_STEM = re.compile(r"crypto|krypto|invest|trade|trading|kredit|loan|cash|geld|karriere|career|gewinn|winner|job|signal|sofort|"
                       r"schnell|quick|fast|approved|express|team|global|service|support|beratung|berater|coach|mentor|recruit|"
                       r"surgery|praxis|number|nummer|^neu$|^new$|kleine|unknown|unbekannt|lotto|prize|bonus|profit|finanz|"
                       r"\.de$|\.com$|\d", re.I)
INITIAL = re.compile(r"[A-ZÄÖÜ]\.?")


def phone_kind(s):
    """(kind, style, form) for a phone-like sender."""
    s = s.strip()
    d = re.sub(r"\D", "", s)
    plus = s.startswith("+")
    style = "paren" if "(" in s else ("compact" if not re.search(r"[\s\-./]", s) else ("dash" if "-" in s else "spaced"))
    if s.startswith("00"):
        d, plus = d[2:], True
    if plus or (d.startswith("1") and len(d) == 11):
        if d.startswith("44"):
            return ("uk_mobile" if d[2:3] == "7" else "uk_land"), style, "intl"
        if d.startswith("49"):
            return ("de_mobile" if d[2:4] in ("15", "16", "17") else "de_land"), style, "intl"
        if d.startswith("1"):
            return "us", style, "intl" if plus else "noplus"
        return "other_cc", style, "intl"
    if d.startswith("0"):
        if d[1:3] in ("15", "16", "17"):
            return "de_mobile", style, "nat"
        if d.startswith("07"):
            return "uk_mobile", style, "nat"
        if d.startswith("030"):
            return "de_land", style, "nat"
        if d.startswith("020"):
            return "uk_land", style, "nat"
        return "other_nat", style, "nat"
    return ("shortcode" if len(d) <= 6 else "other_nat"), style, "nat"


def render_phone(kind, style, form, rng):
    compact = style == "compact"
    if kind == "uk_mobile":
        x = f"{rng.randrange(1000):03d}"
        return {("intl", False): f"+44 7700 900{x}", ("intl", True): f"+447700900{x}",
                ("nat", False): f"07700 900{x}", ("nat", True): f"07700900{x}"}[(form, compact)], ("uk_mobile", x)
    if kind == "uk_land":
        x = f"{rng.randrange(1000):03d}"
        return {("intl", False): f"+44 20 7946 0{x}", ("intl", True): f"+442079460{x}",
                ("nat", False): f"020 7946 0{x}", ("nat", True): f"02079460{x}"}[(form, compact)], ("uk_land", x)
    if kind == "de_land":
        x = f"{rng.randrange(1000):03d}"
        return {("intl", False): f"+49 30 23125{x}", ("intl", True): f"+493023125{x}",
                ("nat", False): f"030 23125{x}", ("nat", True): f"03023125{x}"}[(form, compact)], ("de_land", x)
    if kind == "de_mobile":
        p, x = rng.choice(("153", "154")), f"{rng.randrange(10 ** 8):08d}"
        return {("intl", False): f"+49 {p} {x}", ("intl", True): f"+49{p}{x}",
                ("nat", False): f"0{p} {x}", ("nat", True): f"0{p}{x}"}[(form, compact)], ("de_mobile", p + x)
    if kind == "us":
        a, x = rng.choice(US_AREAS), f"{rng.randrange(100):02d}"
        pre = "+1" if form == "intl" else "1"
        out = {"paren": f"{pre} ({a}) 555-01{x}", "compact": f"{pre}{a}55501{x}", "dash": f"{pre} {a}-555-01{x}",
               "spaced": f"{pre} {a} 555 01{x}"}[style]
        return out, ("us", a + x)
    raise ValueError(kind)


class SenderShuffler:
    def __init__(self, rng, reserved, deid):
        self.rng, self.used, self.used_keys, self.deid = rng, set(reserved), set(), deid
        self.stats, self.name_tokens_unknown = Counter(), defaultdict(set)

    def _unique(self, make, tries=20000):
        for _ in range(tries):
            v = make()
            val, key = v if isinstance(v, tuple) else (v, v)
            if key not in self.used_keys and val not in self.used:
                self.used_keys.add(key)
                self.used.add(val)
                return val
        raise RuntimeError(f"fictional range exhausted: {key[0] if isinstance(key, tuple) else key}")

    def _first(self, lang, gender=None):
        g = gender or self.rng.choice("mf")
        return self.rng.choice({("de", "m"): DE_M, ("de", "f"): DE_F, ("en", "m"): EN_M, ("en", "f"): EN_F}[(lang, g)])

    def _last(self, lang):
        return self.rng.choice(DE_LAST if lang == "de" else EN_LAST)

    def shuffle(self, sender, lang):
        """(new_sender, kind, is_phone_or_email)"""
        s = sender.strip()
        if s.lower() in BARE_ROLES:
            self.stats["bare_role_kept"] += 1
            return s, "bare_role", False
        if PHONE_RE.match(s) and len(re.sub(r"\D", "", s)) >= 5:
            if re.fullmatch(r"(44|49)\d{10,11}", s):      # international digits without the plus
                kind = phone_kind("+" + s)[0]
                self.stats[f"phone_{kind}"] += 1
                return self._unique(lambda: (lambda v: (v[0][1:], v[1]))(render_phone(kind, "compact", "intl", self.rng))), f"phone_{kind}", True
            kind, style, form = phone_kind(s)
            if kind == "shortcode":   # Aikido 1248049998: no raw short code survives; placeholder block 699xx(x)
                self.stats["phone_shortcode"] += 1
                n = len(re.sub(r"\D", "", s))
                return self._unique(lambda: "699" + "".join(self.rng.choice("0123456789") for _ in range(n - 3))), "phone_shortcode", True
            if kind in ("other_cc", "other_nat"):   # other countries / national formats: Ofcom drama range, same shape
                self.stats[f"phone_{kind}"] += 1
                return self._unique(lambda: fictional_phone(s, lang, self.rng.randrange(1000))), f"phone_{kind}", True
            self.stats[f"phone_{kind}"] += 1
            return self._unique(lambda: render_phone(kind, style, form, self.rng)), f"phone_{kind}", True
        m = EMAIL_RE.match(s)
        if m:
            local, dom = m.groups()
            if FUNCTIONAL_LOCAL.match(local):
                new = local + "@" + safe_domain(dom)   # a personal domain is replaced, "info@" etc. kept
                self.stats["email_functional_kept" if new == s else "email_functional_domain_replaced"] += 1
                return new, "email_functional", True
            self.stats["email_person"] += 1
            tr = str.maketrans("äöüßışçğ", "aousiscg")

            def mk():
                f, l = (re.sub(r"[^a-z]", "", x.lower().translate(tr)) for x in (self._first(lang), self._last(lang)))
                return self.rng.choice([f"{f}.{l}", f"{f}{l}{self.rng.randrange(10, 99)}", f"{f[0]}{l}{self.rng.randrange(1, 9999)}",
                                        f"{f}_{l}", f"{f}{self.rng.randrange(1970, 2006)}"]) + "@" + safe_domain(dom)
            return self._unique(mk), "email_person", True
        tilde = s.startswith("~")
        core = s[1:].strip() if tilde else s
        if BRAND_RE.search(core):
            if self.deid.residual(s, lang) == s:
                self.stats["brand_kept"] += 1
                return s, "brand", False
            self.stats["brand_name_or_number_replaced"] += 1   # "DHL Lukas", "Sparkasse (+49 ...)"
            return self._unique(lambda: self.deid.residual(s, lang)), "brand", False
        if tilde and core.lower() in BARE_ROLES:
            self.stats["tilde_bare_role_kept"] += 1
            return s, "tilde_bare_role", False
        m = re.match(r"^(.*?)(\s*\(.*\))?$", core)          # parentheticals kept verbatim: "(new number)", "(sister)"
        main, paren = m.group(1), m.group(2) or ""
        main = re.sub(r"<([^<>]+)>", r"\1", main)           # teacher slip "Boss <Martin>"
        toks = re.split(r"([\s_\-]+)", main)
        word = lambda t: bool(t) and not SEP.fullmatch(t)
        bare = lambda t: re.sub(r"('s|[?!.,]+)$", "", t)      # "Weber's" -> "Weber", "Mama??" -> "Mama"
        name_idx = [i for i, t in enumerate(toks) if word(t) and bare(t).lower() not in ROLE_W and t.lower() not in ROLE_W
                    and not INITIAL.fullmatch(t) and t[:1].isupper() and not DESC_STEM.search(t)]
        has_role = any(bare(t).lower() in ROLE_W or t.lower() in ROLE_W for t in toks if word(t))
        if not name_idx and not any(INITIAL.fullmatch(t) for t in toks):
            if self.deid.residual(s, lang) == s:
                self.stats["descriptor_kept"] += 1
                return s, "descriptor", False
            self.stats["descriptor_name_or_number_replaced"] += 1
            return self._unique(lambda: self.deid.residual(s, lang)), "descriptor", False
        if paren:   # parentheticals are kept, but not a name, number or address inside them
            paren = self.deid.residual(paren, lang)
        for i in name_idx:
            if bare(toks[i]).lower() not in KNOWN_NAMES:
                self.name_tokens_unknown[toks[i]].add(s)
        kind = ("tilde_" if tilde else "") + ("role_name" if has_role else "person")
        self.stats[kind] += 1

        # gender kept: from the role word ("Onkel", "Chefin") first, else from the original first name, else random
        rg = {("m" if bare(t).lower() in ROLE_M else "f") for t in toks if word(t) and bare(t).lower() in ROLE_M | ROLE_F}
        ng = [("m" if bare(toks[i]).lower() in MALE else "f") for i in name_idx if bare(toks[i]).lower() in MALE | FEMALE]
        gender = rg.pop() if len(rg) == 1 else (ng[0] if ng else None)

        def mk():
            if not tilde and not has_role:      # saved person contact -> random "First Last"
                return f"{self._first(lang, gender)} {self._last(lang)}{paren}"
            t, first_done = toks[:], False
            for i, tok in enumerate(t):
                if not word(tok):
                    continue
                if INITIAL.fullmatch(tok):
                    t[i] = self.rng.choice("ABCDEFGHJKLMNPRSTW") + ("." if tok.endswith(".") else "")
                elif i in name_idx:
                    prev = next((t2.lower() for t2 in reversed(toks[:i]) if word(t2)), "")
                    as_last = first_done or prev in TITLE_LAST or (
                        has_role and tok.lower() in LAST_SET and tok.lower() not in FIRST_SET)
                    suffix = tok[len(bare(tok)):]
                    t[i] = (self._last(lang) if as_last else self._first(lang, gender)) + suffix
                    first_done = True
            return ("~" if tilde else "") + "".join(t) + paren
        try:
            return self._unique(mk), kind, False
        except RuntimeError:  # ponytail: small first-name pool used up ("~Lauren"): add a last name
            self.stats[kind + "_with_last"] += 1
            return self._unique(lambda: mk().removesuffix(paren) + " " + self._last(lang) + paren), kind, False



# ---------------------------------------------------------------- de-identification (Aikido 1248049998, 1248249854)
# Every phone number, e-mail address, IBAN and personal URL token in an uploadable user turn is either already fictional or is
# replaced by a fictional value of the same shape (numbers: Ofcom drama ranges such as +44 7700 900xxx; mail: example.com unless
# the domain is a free-mail, brand or scam-shaped domain, which carries no personal data). pii_problems() re-checks every
# uploadable file before anything is written (fail closed).
FREEMAIL = set("""gmail.com googlemail.com outlook.com outlook.de hotmail.com hotmail.de hotmail.co.uk live.com live.de live.co.uk
yahoo.com yahoo.de yahoo.co.uk icloud.com me.com mac.com aol.com aol.de gmx.de gmx.net gmx.com web.de t-online.de freenet.de
posteo.de mail.de mail.com proton.me protonmail.com btinternet.com sky.com virginmedia.com ntlworld.com talktalk.net""".split())
EXAMPLE_DOMAIN = re.compile(r"(^|\.)example\.(com|org|net|de|co\.uk)$|\.(example|invalid|test)$", re.I)
SCAM_WORD = re.compile(r"secure|verif|login|account|konto|support|service|help|update|refund|bonus|prize|gewinn|reward|claim|"
                       r"payment|zahlung|billing|deliver|paket|parcel|track|invest|crypto|krypto|loan|kredit|job|karriere|career|"
                       r"lotto|lottery|promo|winner|online|portal|kunden|customer|notice|alert|info|team|office|desk|dept|claims", re.I)
# fictional number ranges, on digits only: international without "+"/"00", or national with its leading 0
SAFE_PHONE = re.compile(r"^(?:(?:44|0)(?:7700900|2079460|1134960|1614960|1174960|1214960|1314960|1514960|1154960|1632960|"
                        r"2890180|2920180|8081570|9098790|3069990)\d{3}|(?:49|0)(?:3023125\d{3}|15[34]\d{8})|1?\d{3}55501\d{2})$")
SAFE_IBAN = re.compile(r"^(DE89370400440532013000|GB33BUKB20201555555555|[A-Z]{2}000+)$")
SHORTCODE_BLOCK = re.compile(r"^699\d{2,3}$")   # placeholder block for short-code senders (no official fictional range exists)
PERSONAL_KEYS = {"email", "e-mail", "mail", "name", "fullname", "firstname", "lastname", "first", "last", "vorname", "nachname",
                 "user", "username", "userid", "uid", "phone", "tel", "telefon", "mobile", "msisdn", "handy", "iban", "account",
                 "acct", "konto", "customer", "kunde", "kundennr", "kundennummer", "member", "recipient", "empfaenger", "to"}
WA_HOSTS = re.compile(r"^(?:https?://)?(?:www\.)?(?:wa\.me|api\.whatsapp\.com|whatsapp\.com|t\.me)$", re.I)
NOT_PHONE_CONTEXT = re.compile(r"(order|bestell|sendung|tracking|track|ref|referenz|rechnung|invoice|vorgang|ticket|code|pin|tan|"
                               r"aktenzeichen|az|nr|no|id|plz|postcode|betrag|eur|gbp|usd)[\s.:#-]*$", re.I)
IBAN_CC = "|".join("""DE GB AT CH NL BE FR ES IT PL LU IE PT DK SE NO FI LT LV EE CZ SK HU RO BG HR SI GR CY MT TR LI IS""".split())
PII_RE = re.compile("|".join([
    r"(?P<url>(?i:(?:https?://|www\.)[^\s<>\"']+|(?<![@\w.-])(?:[a-z0-9-]+\.)+[a-z]{2,}/[^\s<>\"']*))",
    r"(?P<email>(?i:(?<![\w.%+@/-])[\w.%+-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+(?![\w/@-])))",
    r"(?P<iban>\b(?:" + IBAN_CC + r")\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b)",
    r"(?P<phone>\(?(?<![\w+@/.])(?:\+|00|0)\d(?:[ \-/()]{0,2}\d){7,14}(?!\d))",
]))
URL_EMAIL = re.compile(r"[\w.%+-]+(?:@|%40)[a-z0-9-]+(?:\.[a-z0-9-]+)+", re.I)
URL_QUERY = re.compile(r"([?&;])([^=&;#]+)=([^&;#]*)")


def phone_digits(raw):
    """digits in the SAFE_PHONE form: international without the prefix, national with its 0."""
    s = raw.strip().lstrip("(")
    d = re.sub(r"\D", "", s)
    return d[2:] if s.startswith("00") else d


def phone_candidate(raw, text="", start=0):
    """True if a PII_RE phone match is really a phone number (not a date, an amount or an order/tracking number)."""
    s = raw.strip().lstrip("(")
    intl = s.startswith(("+", "00"))
    n = len(phone_digits(s))
    if not (8 <= n <= 15 if intl else 9 <= n <= 13):
        return False
    if s.count("/") >= 2 or re.match(r"^\d{1,2}[-/]\d{1,2}[-/]\d{2,4}", s):
        return False
    return not NOT_PHONE_CONTEXT.search(text[max(0, start - 25):start])


def fictional_phone(raw, lang, x):
    """A fictional number of the same shape as raw (+ / 00 / national form and separator style kept), x in 0..999."""
    s = raw.strip().lstrip("(")
    d = phone_digits(s)
    pre = "+" if s.startswith("+") else ("00" if s.startswith("00") else "")
    sep = "" if not re.search(r"[\s\-./()]", s) else ("-" if "-" in s and " " not in s else " ")
    xxx = f"{x:03d}"
    if pre:
        cc = next((c for c in ("44", "49", "1") if d.startswith(c)), None)
        nat = d[len(cc):] if cc else ""
    else:
        cc, nat = None, d[1:]
    if cc == "1":
        return pre + "1" + sep + sep.join(["202", "555", "01" + xxx[1:]])
    if cc == "49" or (cc is None and not pre and lang == "de"):
        groups = (["15" + "34"[x % 2], "90000" + xxx] if nat.startswith(("15", "16", "17")) else ["30", "23125" + xxx])
        cc = "49"
    else:   # UK and every other country: Ofcom drama ranges
        groups = (["7700", "900" + xxx] if nat.startswith("7") or (pre and cc is None) else
                  ["909", "879", "0" + xxx] if nat.startswith("9") else ["808", "157", "0" + xxx] if nat.startswith("80") else
                  ["306", "999", "0" + xxx] if nat.startswith("3") else ["113", "496", "0" + xxx] if nat.startswith("1") else
                  ["20", "7946", "0" + xxx])
        cc = "44"
    if pre:
        return pre + cc + sep + sep.join(groups)
    return "0" + groups[0] + sep + sep.join(groups[1:])


def safe_domain(dom):
    d = dom.lower()
    return dom if (d in FREEMAIL or EXAMPLE_DOMAIN.search(d) or BRAND_RE.search(d) or SCAM_WORD.search(d)) else "example.com"


def functional_local(local):
    toks = [t for t in re.split(r"[._\-+\d]+", local.lower()) if t]
    return bool(FUNCTIONAL_LOCAL.match(local)) or (bool(SCAM_WORD.search(local)) and not any(t in KNOWN_NAMES for t in toks))


class Deidentifier:
    """Replaces non-fictional identifiers in text with fictional ones of the same shape; the same raw value maps to the same
    replacement within one row (mapping passed by the caller). fictional: every value this run generated (allowed by the gate)."""

    def __init__(self, rng):
        self.rng, self.fictional, self.stats = rng, set(), Counter()

    # ---- checks (shared with the output gate)
    def email_ok(self, e):
        local, _, dom = e.replace("%40", "@").rpartition("@")
        return e in self.fictional or (functional_local(local) and safe_domain(dom) == dom)

    def url_problems(self, core):
        auth, rest = re.match(r"^((?:https?://)?[^/?#]*)(.*)$", core, re.I).groups()
        bad = sum(not self.email_ok(e) for e in URL_EMAIL.findall(rest))
        if WA_HOSTS.match(auth):
            bad += sum(not SAFE_PHONE.match(d) for d in re.findall(r"(?<![\w])\+?(\d{8,15})(?![\w])", rest))
        for _, k, v in URL_QUERY.findall(rest):
            if k.lower().strip("[]") in PERSONAL_KEYS and v and v not in self.fictional and not self.email_ok(v):
                bad += 1
        return bad

    def problems(self, text):
        """Counter of identifiers in text that are neither fictional nor generic."""
        bad = Counter()

        def chk(m):
            k, raw = m.lastgroup, m.group(m.lastgroup)
            if k == "url":
                bad["url_personal_token"] += self.url_problems(raw.rstrip(".,;:!?)"))
            elif k == "email":
                bad["email"] += not self.email_ok(raw)
            elif k == "iban":
                bad["iban"] += not SAFE_IBAN.match(raw.replace(" ", ""))
            elif phone_candidate(raw, text, m.start()):
                bad["phone"] += not SAFE_PHONE.match(phone_digits(raw))
            return raw
        PII_RE.sub(chk, text)
        return +bad

    # ---- replacements
    def _name_local(self, lang):
        tr = str.maketrans("äöüßışçğ", "aousiscg")
        f = re.sub(r"[^a-z]", "", self.rng.choice(DE_FIRST if lang == "de" else EN_FIRST).lower().translate(tr))
        l = re.sub(r"[^a-z]", "", self.rng.choice(DE_LAST if lang == "de" else EN_LAST).lower().translate(tr))
        return f"{f}.{l}"

    def _token(self, v):
        for _ in range(100):
            t = "".join(self.rng.choice("0123456789") if c.isdigit() else self.rng.choice("abcdefghijklmnopqrstuvwxyz") if c.islower()
                        else self.rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") if c.isupper() else c for c in v)
            if t != v:
                self.fictional.add(t)
                return t
        raise RuntimeError("cannot build a placeholder token")

    def email(self, e, lang, mp):
        if self.email_ok(e):
            return e
        if e not in mp:
            enc = "%40" in e and "@" not in e
            local, _, dom = e.replace("%40", "@").rpartition("@")
            new = (local if functional_local(local) else self._name_local(lang)) + "@" + safe_domain(dom)
            self.fictional.add(new)
            mp[e] = new.replace("@", "%40") if enc else new
            self.stats["email"] += 1
        return mp[e]

    def phone(self, raw, lang, mp):
        if SAFE_PHONE.match(phone_digits(raw)):
            return raw
        key = ("phone", phone_digits(raw)[-9:])
        used = {v for k, v in mp.items() if isinstance(k, tuple) and k[0] == "x"}
        if key not in mp:
            mp[key] = next(x for x in self.rng.sample(range(1000), 1000) if x not in used)
            mp[("x", key)] = mp[key]
            self.stats["phone"] += 1
        new = fictional_phone(raw, lang, mp[key])
        self.fictional.add(new)
        return new

    def iban(self, raw):
        c = raw.replace(" ", "")
        if SAFE_IBAN.match(c):
            return raw
        self.stats["iban"] += 1
        new = {"DE": "DE89370400440532013000", "GB": "GB33BUKB20201555555555"}.get(c[:2], "")
        if len(new) != len(c):   # other countries or lengths: country code + zeros (no valid check digits: clearly fictional)
            new = c[:2] + "0" * (len(c) - 2)
        return " ".join(new[i:i + 4] for i in range(0, len(new), 4)) if " " in raw else new

    def url(self, core, lang, mp):
        auth, rest = re.match(r"^((?:https?://)?[^/?#]*)(.*)$", core, re.I).groups()
        new = URL_EMAIL.sub(lambda m: self.email(m.group(0), lang, mp), rest)
        if WA_HOSTS.match(auth):
            new = re.sub(r"(?<![\w])(\+?)(\d{8,15})(?![\w])",
                         lambda m: m.group(0) if SAFE_PHONE.match(m.group(2)) else
                         m.group(1) + self.phone("+" + m.group(2), lang, mp)[1:], new)

        def q(m):
            sep, k, v = m.groups()
            if k.lower().strip("[]") not in PERSONAL_KEYS or not v or v in self.fictional or self.email_ok(v):
                return m.group(0)
            if v not in mp:
                mp[v] = self._token(v)
                self.stats["url_personal_token"] += 1
            return f"{sep}{k}={mp[v]}"
        new = URL_QUERY.sub(q, new)
        return auth + new

    def scrub(self, text, lang, mp):
        def rep(m):
            k, raw = m.lastgroup, m.group(m.lastgroup)
            if k == "url":
                core = raw.rstrip(".,;:!?)")
                return self.url(core, lang, mp) + raw[len(core):]
            if k == "email":
                return self.email(raw, lang, mp)
            if k == "iban":
                return self.iban(raw)
            if not phone_candidate(raw, text, m.start()):
                return raw
            lead = "(" if raw.startswith("(") and not re.search(r"\)", raw) else ""
            return lead + self.phone(raw, lang, mp)
        return PII_RE.sub(rep, text)

    def residual(self, s, lang):
        """Kept sender text (brand, descriptor, parenthetical): identifiers and first names inside it replaced."""
        out = self.scrub(s, lang, {})
        names = FIRST_SET | MALE | FEMALE

        def nm(m):
            t = m.group(0)
            if t.lower() not in names or t.lower() in ROLE_W or BRAND_RE.fullmatch(t):
                return t
            self.stats["name_in_kept_sender"] += 1
            g = "m" if t.lower() in MALE else "f" if t.lower() in FEMALE else self.rng.choice("mf")
            pool = {("de", "m"): DE_M, ("de", "f"): DE_F, ("en", "m"): EN_M, ("en", "f"): EN_F}[(lang, g)]
            return self.rng.choice([n for n in pool if n.lower() != t.lower()])
        return re.sub(r"[A-ZÄÖÜ][a-zäöüß]+", nm, out)


# ---------------------------------------------------------------- helpers
def is_bare_role_sender(sender):
    return sender.strip().lower() in BARE_ROLES


def has_link(p):
    return bool(links(" ".join(p["history"] + [p["body"]])))


def dist(rows, key=lambda r: r["label"]):
    c = Counter(key(r) for r in rows)
    n = max(1, len(rows))
    return {k: f"{c[k]} ({100 * c[k] / n:.1f}%)" for k in LABELS if c[k]} | {"_n": len(rows)}


def role_report(rows):
    br = [r for r in rows if is_bare_role_sender(r["sender"])]
    out = {"all": dist(br)}
    for lg in ("de", "en"):
        out[lg] = dist([r for r in br if r["lang"] == lg])
    out["single"] = dist([r for r in br if not r["history"]])
    out["thread"] = dist([r for r in br if r["history"]])
    out["senders"] = dict(Counter(r["sender"] for r in br).most_common())
    tb = [r for r in rows if r["sender"].startswith("~") and is_bare_role_sender(r["sender"][1:])]
    out["tilde_role_unknown_for_comparison"] = dist(tb)
    return out


def rebalance(rows, shares, rng, thread_min=0.30, phish_nolink_min=0.50):
    by = defaultdict(list)
    for r in rows:
        by[r["label"]].append(r)
    for l in LABELS:
        rng.shuffle(by[l])
    c = {l: len(by[l]) for l in LABELS}
    N = sum(c.values())
    while any(round(N * shares[l]) > c[l] for l in LABELS):
        N -= 1
    want = {l: round(N * shares[l]) for l in LABELS}
    pick = {l: by[l][: want[l]] for l in LABELS}
    notes = []
    th = sum(bool(r["history"]) for l in LABELS for r in pick[l]) / max(1, sum(want.values()))
    if th < thread_min:   # prefer thread rows within each label (random order kept among threads and among singles)
        for l in LABELS:
            pick[l] = sorted(by[l], key=lambda r: not r["history"])[: want[l]]
        notes.append(f"thread share {th:.3f} < {thread_min}: thread rows taken first within each label")
    ph = pick["phishing"]
    if ph and sum(not has_link(r) for r in ph) / len(ph) < phish_nolink_min:
        pick["phishing"] = sorted(by["phishing"], key=has_link)[: want["phishing"]]
        notes.append("phishing no-link share < 50%: no-link phishing taken first")
    out = [r for l in LABELS for r in pick[l]]
    out.sort(key=lambda r: r["order"])
    return out, want, notes


def summary(rows):
    n = max(1, len(rows))
    pc = lambda k: f"{k} ({100 * k / n:.1f}%)"
    ph = [r for r in rows if r["label"] == "phishing"]
    bank = [r for r in ph if BANK.search(r["body"]) and not PARCEL.search(r["body"])]
    parcel = [r for r in ph if PARCEL.search(r["body"])]
    return {
        "total": len(rows), "labels": dist(rows),
        "threads": pc(sum(bool(r["history"]) for r in rows)),
        "german": pc(sum(r["lang"] == "de" for r in rows)),
        "phishing_without_link_anywhere": f"{sum(not has_link(r) for r in ph)}/{len(ph)}",
        "phishing_without_link_in_new_message": f"{sum(not links(r['body']) for r in ph)}/{len(ph)}",
        "bank_phishing_with_link": f"{sum(bool(links(r['body'])) for r in bank)}/{len(bank)}",
        "parcel_phishing_with_link": f"{sum(bool(links(r['body'])) for r in parcel)}/{len(parcel)}",
        "apps": dict(Counter(r["app"] for r in rows)),
        "threads_per_label": {l: f"{sum(bool(r['history']) for r in rows if r['label'] == l)}/{sum(r['label'] == l for r in rows)}" for l in LABELS},
        "german_per_label": {l: f"{sum(r['lang'] == 'de' for r in rows if r['label'] == l)}/{sum(r['label'] == l for r in rows)}" for l in LABELS},
    }


def repair_ok(orig, fixed):
    """True if only header / App / empty / glued 'New message:' lines changed."""
    norm = lambda L: [l for l in L if l.strip() and not re.match(r"^previous messages", l, re.I) and not l.startswith("App: ")]
    o2 = []
    for l in norm(orig.split("\n")):
        m = re.match(r"^(- .*?)\s*New message:\s*(.*)$", l)
        o2 += [m.group(1), "New message: " + m.group(2)] if m else [l]
    return o2 == norm(fixed.split("\n"))


# ---------------------------------------------------------------- input verification (Aikido 1248249797)
def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def rel(p):
    p = Path(p).resolve()
    return str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else str(p)


def shape_ok(r):
    """A chat row as distil writes it: optional system, then exactly one user and one assistant turn, all strings."""
    if not isinstance(r, dict) or not isinstance(r.get("messages"), list):
        return False
    m = r["messages"]
    if not all(isinstance(x, dict) and isinstance(x.get("role"), str) and isinstance(x.get("content"), str) for x in m):
        return False
    roles = [x["role"] for x in m]
    return roles in (["user", "assistant"], ["system", "user", "assistant"])


def load_rows(path, strict):
    """(rows, invalid). strict: our own files (seeds, eval) must be all valid, with a label as the answer."""
    rows, bad = [], 0
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                r = None
            if r is None or not shape_ok(r) or (strict and r["messages"][-1]["content"].strip() not in LABELS):
                if strict:
                    raise SystemExit(f"refused: {rel(path)} line {n} is not a valid labelled chat row")
                bad += 1
                continue
            rows.append(r)
    return rows, bad


def manifest_inputs(args):
    files = {"seeds": args.seeds, "eval": args.eval, "local_test": args.local_test,
             "job_config": Path(args.job) / "config.yaml", "job_description": Path(args.job) / "job_description.json",
             "script": Path(__file__)}
    for run in args.runs:
        for name in ("train.jsonl", "config.yaml", "job_description.json"):
            if (Path(run) / name).exists():
                files[f"run:{Path(run).name}/{name}"] = Path(run) / name
    return {k: {"path": rel(v), "sha256": sha256(v), "bytes": Path(v).stat().st_size} for k, v in files.items()}


def verify_manifest(inputs, path):
    """Every input recorded in a trusted manifest must still have the same SHA-256; nothing new may be missing."""
    want = json.loads(Path(path).read_text())["inputs"]
    bad = sorted(k for k, v in want.items() if k != "script" and inputs.get(k, {}).get("sha256") != v["sha256"])
    extra = sorted(k for k in inputs if k.startswith("run:") and k not in want)
    if bad or extra:
        raise SystemExit(f"refused: inputs differ from {rel(path)}: changed/missing {bad}, unrecorded {extra}")


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seeds", default=str(ROOT / "ml/job/train.jsonl"))
    ap.add_argument("--eval", default=str(ROOT / "ml/job/test.jsonl"))
    ap.add_argument("--local-test", default=str(ROOT / "data/private/local_test.jsonl"))
    ap.add_argument("--job", default=str(ROOT / "ml/job"))
    ap.add_argument("--verify-manifest", help="input_manifest.json of a reviewed run: refuse inputs whose SHA-256 changed")
    ap.add_argument("--max-invalid-share", type=float, default=0.05,
                    help="refuse a run when more than this share of its generated rows is malformed or not a label")
    args = ap.parse_args()
    rng = random.Random(SEED)
    rep = {}

    # 0. provenance: hash every input; optionally verify against a reviewed manifest
    missing = [r for r in args.runs if not (Path(r) / "train.jsonl").exists()]
    if missing:
        raise SystemExit(f"refused: run without train.jsonl: {[rel(m) for m in missing]}")
    inputs = manifest_inputs(args)
    if args.verify_manifest:
        verify_manifest(inputs, args.verify_manifest)
    rep["input_sha256_verified_against"] = rel(args.verify_manifest) if args.verify_manifest else None

    seed_rows, _ = load_rows(args.seeds, strict=True)
    eval_rows, _ = load_rows(args.eval, strict=True)
    sysprompt = json.load(open(Path(args.job) / "job_description.json"))["task_description"]
    if any(SYS(r) not in (None, sysprompt) for r in seed_rows):
        raise SystemExit("refused: a seed row carries a different system prompt")
    if any(parse(repair(U(r))) is None for r in seed_rows + eval_rows):
        raise SystemExit("refused: a seed or eval user turn does not parse")
    seeds = {U(r) for r in seed_rows}
    seeds_rep = {repair(u) for u in seeds}

    # 1. merge generated rows (seed rows skipped); malformed rows and non-labels are refused, too many of them stop the run
    raw = []
    for run in args.runs:
        p = Path(run) / "train.jsonl"
        rows, bad = load_rows(p, strict=False)
        gen = [r for r in rows if U(r) not in seeds]
        not_label = sum(A(r).strip() not in LABELS for r in gen)
        wrong_sys = sum(SYS(r) != sysprompt for r in gen)
        share = (bad + not_label + wrong_sys) / max(1, bad + len(gen))
        rep[f"rows_in:{Path(run).name}"] = {"total": len(rows) + bad, "malformed_rows": bad, "seed_rows": len(rows) - len(gen),
                                            "generated": len(gen), "answer_not_a_label": not_label,
                                            "different_system_prompt": wrong_sys}
        if share > args.max_invalid_share or not gen:
            raise SystemExit(f"refused: {rel(p)}: {share:.1%} of generated rows invalid (max {args.max_invalid_share:.0%})")
        raw += [(Path(run).name, r) for r in gen]

    # 2-3. mechanical repair + drops
    drops, kept, repaired, rep_rows, bad_repair = Counter(), [], 0, [], 0
    for src, r in raw:
        u, a = U(r), A(r).strip()
        if SYS(r) != sysprompt:
            drops["different_system_prompt"] += 1; continue
        if a not in LABELS:
            drops["answer_not_a_label"] += 1; continue
        ru = repair(u)
        if ru in seeds_rep:   # Aikido 1248249832: a seed that only differs by repairable formatting is a seed clone
            drops["repaired_seed_clone"] += 1; continue
        if ru != u:
            repaired += 1
            bad_repair += not repair_ok(u, ru)
            rep_rows.append({"before": [l for l in u.split("\n") if l not in ru.split("\n")],
                             "after": [l for l in ru.split("\n") if l not in u.split("\n")]})
        p = parse(ru)
        if p is None:
            drops["does_not_parse"] += 1; continue
        if not one_line(p["body"]):
            drops["empty_new_message"] += 1; continue
        p["history"] = history_lines(p["history"])
        p["lang"] = language(p)
        if p["lang"] == "other":
            drops["out_of_scope_language"] += 1; continue
        p.update(label=a, src=src, order=len(kept))
        kept.append(p)
    rep.update(repaired=repaired, repairs_touching_other_lines=bad_repair,
               repair_spot_check_n=min(5, len(rep_rows)),
               dropped=dict(drops), valid_after_drop=len(kept))

    # 4. near-dup removal (near duplicates of a seed are removed too: seeds are already in train.jsonl)
    lt = [json.loads(l) for l in open(args.local_test)]
    ev = [parse(repair(U(r))) for r in eval_rows]
    gs = lambda xs: [grams(" ".join(x["history"] + [x["body"]])) for x in xs]
    G_lt, G_ev, G_sd = gs(lt), gs(ev), gs(parse(u) for u in seeds_rep)
    G = [grams(dedup_text(p)) for p in kept]
    order = Counter(g for s in G + G_lt + G_ev + G_sd for g in s)
    I_lt, I_ev, I_sd, I_gen = (PrefixIndex(order) for _ in range(4))
    for I, GG in ((I_lt, G_lt), (I_ev, G_ev), (I_sd, G_sd)):
        for s in GG:
            I.add(s)
    removed, deduped, short_count = Counter(), [], Counter()
    for p, s in zip(kept, G):
        if I_lt.match(s) is not None:
            removed["vs_local_test"] += 1; continue
        if I_ev.match(s) is not None:
            removed["vs_distil_eval"] += 1; continue
        if I_sd.match(s) is not None:
            removed["vs_seed"] += 1; continue
        t = one_line(dedup_text(p)).lower()
        if len(t) <= SHORT:
            short_count[t] += 1
            if short_count[t] > SHORT_MAX:
                removed["within_generated_short_over_3"] += 1; continue
        else:
            if I_gen.match(s) is not None:
                removed["within_generated"] += 1; continue
            I_gen.add(s)
        deduped.append(p)
    rep.update(near_dups_removed=dict(removed), after_dedup=summary(deduped),
               by_source_after_dedup=dict(Counter(p["src"] for p in deduped)),
               short_rows_kept_n=sum(1 for v in short_count.values() if v > 1))
    rep["role_senders_before_rebalance"] = role_report(deduped)

    # 5. rebalance
    alt, alt_want, alt_notes = rebalance(deduped, KA5_TARGET, random.Random(SEED))
    alt_s = summary(alt)
    rep["ka5_share_alternative"] = {"per_label": alt_want, "total": len(alt), "notes": alt_notes,
                                    "threads": alt_s["threads"], "german": alt_s["german"]}
    final, want, notes = rebalance(deduped, TARGET, rng)
    rep.update(rebalance_per_label=want, rebalance_notes=notes, after_rebalance=summary(final),
               by_source_after_rebalance=dict(Counter(p["src"] for p in final)))
    rep["role_senders_after_rebalance"] = role_report(final)

    # 6. sender shuffle (total: every phone, address and name is replaced; brands, descriptors and bare roles kept only
    #    when no name or number is inside them), then de-identification of the message text
    deid = Deidentifier(random.Random(SEED + 7))
    reserved = {parse(u)["sender"] for u in seeds_rep} | {x["sender"] for x in ev} | {x["sender"] for x in lt}
    sh = SenderShuffler(rng, reserved | {p["sender"] for p in final}, deid)   # a randomised value never equals an original one
    smap, changed = [], 0
    for i, p in enumerate(final):
        old = p["sender"]
        new, kind, pe = sh.shuffle(old, p["lang"])
        p["old_sender"], p["sender_kind"] = old, kind
        if new != old:
            changed += 1
            p["sender"] = new
            if pe:   # the same phone/email string inside the conversation
                p["history"] = [h.replace(old, new) for h in p["history"]]
                p["body"] = p["body"].replace(old, new)
        smap.append((i, kind, old, new))
    deid.fictional |= {p["sender"] for p in final if p["sender"] != p["old_sender"]}
    text_changed = 0
    for p in final:
        mp = {}
        h2 = [deid.scrub(h, p["lang"], mp) for h in p["history"]]
        b2 = deid.scrub(p["body"], p["lang"], mp)
        text_changed += (h2, b2) != (p["history"], p["body"])
        p["history"], p["body"] = history_lines(h2), b2
    new_vals = [p["sender"] for p in final if p["sender"] != p["old_sender"]]

    def stale(p):
        if p["sender"] == p["old_sender"] or p["sender_kind"].startswith(("phone", "email")):
            return False
        text = " ".join(p["history"] + [p["body"]])
        return any(re.search(r"\b" + re.escape(t) + r"\b", text) for t in re.findall(r"[A-ZÄÖÜ][a-zäöüß]+", p["old_sender"])
                   if t.lower() in KNOWN_NAMES and t.lower() not in ROLE_W)
    kept_kinds = Counter(p["sender_kind"] for p in final if p["sender"] == p["old_sender"])
    rep["sender_shuffle"] = {
        "values_changed": changed,
        "changed_values_unique_except_functional_mail": len(nv := [p["sender"] for p in final if p["sender"] != p["old_sender"]
                                                                   and p["sender_kind"] != "email_functional"]) == len(set(nv)),
        "collide_with_seed_eval_localtest": len(set(new_vals) & reserved),
        "kinds": dict(sh.stats), "kept_unchanged_by_kind": dict(kept_kinds),
        "rows_where_old_person_name_still_in_text": sum(map(stale, final)),
        "unknown_name_tokens_n": len(sh.name_tokens_unknown),
    }

    # 7. build the uploadable rows (seeds de-identified the same way), gate them, then write
    out = Path(args.out)
    def scrub_turn(u):
        """seed / eval user turn, line by line (formatting kept): sender, earlier messages and new message de-identified."""
        mp, lang = {}, language(parse(repair(u)))
        pre = ("Sender: ", "- ", "New message: ")
        return "\n".join(next((l[:len(k)] + deid.scrub(l[len(k):], lang, mp) for k in pre if l.startswith(k)), l)
                         for l in u.split("\n"))
    seed_users = [scrub_turn(U(r)) for r in seed_rows]
    seed_changed = sum(su != U(r) for su, r in zip(seed_users, seed_rows))
    eval_users = [scrub_turn(U(r)) for r in eval_rows]
    eval_changed = sum(eu != U(r) for eu, r in zip(eval_users, eval_rows))
    test_users = set(eval_users)
    lines = [json.dumps({"messages": [{"role": "user", "content": su}, {"role": "assistant", "content": A(r).strip()}]},
                        ensure_ascii=False) for su, r in zip(seed_users, seed_rows)]
    train_users = []
    for p in final:
        u = user_turn(p["app"], p["sender"], p["history"], p["body"])
        q = parse(u)
        if not (q is not None and q["sender"] == p["sender"] and q["history"] == p["history"]):
            raise RuntimeError("rendered user turn does not parse back")
        train_users.append(u)
        lines.append(json.dumps({"messages": [{"role": "user", "content": u}, {"role": "assistant", "content": p["label"]}]},
                                ensure_ascii=False))
    for ln in lines:   # output structure: every uploaded row is a valid labelled chat row
        r = json.loads(ln)
        if not (shape_ok(r) and A(r) in LABELS and parse(U(r)) is not None):
            raise RuntimeError("refused: an output row is malformed")

    # output gate (fail closed): no unhandled identifier in any uploadable user turn, no changed original sender anywhere
    gate = Counter()
    for u in seed_users + train_users + list(test_users):
        for l in u.split("\n"):
            if l.startswith("Sender: "):
                v = l[8:]
                if EMAIL_RE.match(v):
                    gate["sender_email"] += not deid.email_ok(v)
                elif PHONE_RE.match(v) and len(re.sub(r"\D", "", v)) >= 5:
                    d = re.sub(r"\D", "", v)
                    gate["sender_phone"] += len(d) >= 9 and not (SAFE_PHONE.match(phone_digits(v)) or SAFE_PHONE.match(d)
                                                                 or SHORTCODE_BLOCK.match(d))
                gate.update(deid.problems(v))
            elif l.startswith(("- ", "New message: ")):
                gate.update(deid.problems(l))
    body = "\n".join(train_users)
    changed_originals = {o for _, k, o, n in smap if o != n and (k.startswith(("phone", "email")) or k == "brand")
                         and not SAFE_PHONE.match(phone_digits(o)) and len(o) >= 5}
    gate["original_sender_value_in_train"] = sum(o in body for o in changed_originals)
    gate["original_sender_kept_as_sender"] = sum(p["sender"] == p["old_sender"] and p["sender_kind"] not in
                                                 ("bare_role", "tilde_bare_role", "brand", "descriptor", "email_functional")
                                                 for p in final)
    gate = +gate
    rep["deidentify"] = {"text_rows_changed": text_changed, "seed_rows_changed": seed_changed, "eval_rows_changed": eval_changed,
                         "replacements": dict(deid.stats), "gate_problems": dict(gate)}
    if gate:
        print(json.dumps(rep["deidentify"], indent=1))
        raise SystemExit("refused: de-identification gate failed, nothing written")

    out.mkdir(parents=True, exist_ok=True)
    (out / "train.jsonl").write_text("\n".join(lines) + "\n")
    (out / "test.jsonl").write_text("".join(   # eval rows, de-identified the same way (formatting and labels unchanged)
        json.dumps({"messages": [m if m["role"] != "user" else {"role": "user", "content": eu} for m in r["messages"]]},
                   ensure_ascii=False) + "\n" for r, eu in zip(eval_rows, eval_users)))
    shutil.copy(Path(args.job) / "config.yaml", out / "config.yaml")
    shutil.copy(Path(args.job) / "job_description.json", out / "job_description.json")
    with open(out / "sender_map.tsv", "w") as f:   # PRIVATE sidecar: original senders, never uploaded
        f.write("row\tkind\told\tnew\n")
        for i, k, o, n in smap:
            f.write(f"{i}\t{k}\t{o}\t{n}\n")
    with open(out / "cleaned_meta.jsonl", "w") as f:   # PRIVATE sidecar, same order as the train rows after the seeds
        for p, u in zip(final, train_users):
            f.write(json.dumps({"label": p["label"], "lang": p["lang"], "src": p["src"], "thread": bool(p["history"]),
                                "old_sender": p["old_sender"], "sender": p["sender"], "kind": p["sender_kind"], "user": u},
                               ensure_ascii=False) + "\n")
    rep["train_rows_written"] = {"seeds": len(seed_rows), "cleaned": len(final), "total": len(lines)}
    rep["train_equals_test_rows"] = len((set(train_users) | set(seed_users)) & test_users)
    rep["duplicate_train_user_turns"] = len(train_users) + len(seed_users) - len(set(train_users) | set(seed_users))
    (out / "cleanup_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    # manifest next to the output: input digests (verify a rerun with --verify-manifest) and digests of the files to upload
    uploadable = ("train.jsonl", "test.jsonl", "config.yaml", "job_description.json")
    (out / "input_manifest.json").write_text(json.dumps({
        "seed": SEED, "inputs": inputs,
        "outputs": {n: {"sha256": sha256(out / n), "bytes": (out / n).stat().st_size} for n in uploadable},
        "upload_only": list(uploadable)}, indent=1))
    print(json.dumps({k: rep[k] for k in ("train_rows_written", "dropped", "near_dups_removed", "deidentify")}, indent=1))


def self_test():
    d = Deidentifier(random.Random(1))
    dirty = ("Ruf an: 0151 23456789 oder +44 7911 123456, IBAN DE12 5001 0517 0648 4898 90, mail max.weber@holdon-selftest.de, "
             "https://x.example.org/a?email=max@holdon-selftest.de&name=Max&id=7")
    if not (d.problems(dirty) == Counter(phone=2, iban=1, email=1, url_personal_token=3)):
        raise RuntimeError(f"self-test: detection {d.problems(dirty)}")
    clean = d.scrub(dirty, "de", {})
    if d.problems(clean) or len(re.findall(r"015[34] 90000\d{3}|\+44 7700 900\d{3}", clean)) != 2 or "DE89 3704 0044 0532 0130 00" not in clean:
        raise RuntimeError("self-test: scrub")
    if "max.weber@" in clean or "@example.com" not in clean or "id=7" not in clean:
        raise RuntimeError("self-test: mail / url")
    keep = ("Termin am 01/02/2026 14 Uhr, Bestellnr. 0123456789, Code 123456, £1000, support@paypal-secure.com, "
            "https://paypal.com@evil.xyz/login, wa.me/447700900123, Sendung JD014600003828471234")
    if d.scrub(keep, "de", {}) != keep or d.problems(keep):
        raise RuntimeError("self-test: generic values must stay")
    mp = {}
    if d.scrub("0151 23456789", "de", mp) != d.scrub("015123456789", "de", mp)[:4] + " " + d.scrub("015123456789", "de", mp)[4:]:
        raise RuntimeError("self-test: same number, same placeholder within a row")
    sh = SenderShuffler(random.Random(2), set(), d)
    for sender, want in (("80082", SHORTCODE_BLOCK), ("+234 803 123 4567", re.compile(r"^\+44 7700 900\d{3}$")),
                         ("lena@holdon-selftest.de", re.compile(r"@example\.com$")), ("DHL (Lukas Weber)", re.compile(r"^DHL \("))):
        new = sh.shuffle(sender, "de")[0]
        if not (want.search(new) and new != sender):
            raise RuntimeError(f"self-test: sender {sender!r}")
    if sh.shuffle("DHL", "de")[0] != "DHL" or sh.shuffle("Mama", "de")[0] != "Mama":
        raise RuntimeError("self-test: brands and bare roles stay")
    print("cleanup self-test ok")


if __name__ == "__main__":
    self_test() if sys.argv[1:] == ["--self-test"] else main()
