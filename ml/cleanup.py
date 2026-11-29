"""KA§5 local cleanup of the distil synthetic train set (CLAUDE.md M4, KA§5, KB§3).

Usage:
  python ml/cleanup.py --runs data/private/full-1 data/private/susp-1 --out data/private/cleaned-1

Deterministic (seed 20261128). Reuses ml/prompt.py and ml/smoke_gate.py. Writes a distil Dataset dir:
train.jsonl (seeds first, then cleaned rows, user/assistant only), test.jsonl, config.yaml, job_description.json,
plus private sidecars sender_map.tsv, cleaned_meta.jsonl and cleanup_report.json (upload only the four dataset files).
"""
import argparse, json, random, re, shutil, sys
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
    def __init__(self, rng, reserved):
        self.rng, self.used, self.used_keys = rng, set(reserved), set()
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
            if kind in ("shortcode", "other_cc", "other_nat"):
                self.stats[f"phone_{kind}_kept"] += 1
                return s, f"phone_{kind}", True
            self.stats[f"phone_{kind}"] += 1
            return self._unique(lambda: render_phone(kind, style, form, self.rng)), f"phone_{kind}", True
        m = EMAIL_RE.match(s)
        if m:
            local, dom = m.groups()
            if FUNCTIONAL_LOCAL.match(local):
                self.stats["email_functional_kept"] += 1
                return s, "email_functional", True
            self.stats["email_person"] += 1
            tr = str.maketrans("äöüßışçğ", "aousiscg")

            def mk():
                f, l = (re.sub(r"[^a-z]", "", x.lower().translate(tr)) for x in (self._first(lang), self._last(lang)))
                return self.rng.choice([f"{f}.{l}", f"{f}{l}{self.rng.randrange(10, 99)}", f"{f[0]}{l}{self.rng.randrange(1, 9999)}",
                                        f"{f}_{l}", f"{f}{self.rng.randrange(1970, 2006)}"]) + "@" + dom
            return self._unique(mk), "email_person", True
        tilde = s.startswith("~")
        core = s[1:].strip() if tilde else s
        if BRAND_RE.search(core):
            self.stats["brand_kept"] += 1
            return s, "brand", False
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
            self.stats["descriptor_kept"] += 1
            return s, "descriptor", False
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


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seeds", default=str(ROOT / "ml/job/train.jsonl"))
    ap.add_argument("--eval", default=str(ROOT / "ml/job/test.jsonl"))
    ap.add_argument("--local-test", default=str(ROOT / "data/private/local_test.jsonl"))
    ap.add_argument("--job", default=str(ROOT / "ml/job"))
    args = ap.parse_args()
    rng = random.Random(SEED)
    rep = {}

    seed_rows = [json.loads(l) for l in open(args.seeds)]
    seeds = {U(r) for r in seed_rows}
    sysprompt = json.load(open(Path(args.job) / "job_description.json"))["task_description"]

    # 1. merge generated rows (seed rows skipped)
    raw = []
    for run in args.runs:
        p = Path(run) / "train.jsonl"
        if not p.exists():
            rep[f"missing_run:{run}"] = True
            continue
        rows = [json.loads(l) for l in open(p)]
        gen = [r for r in rows if U(r) not in seeds]
        rep[f"rows_in:{Path(run).name}"] = {"total": len(rows), "seed_rows": len(rows) - len(gen), "generated": len(gen)}
        raw += [(Path(run).name, r) for r in gen]

    # 2-3. mechanical repair + drops
    drops, kept, repaired, rep_rows, bad_repair = Counter(), [], 0, [], 0
    for src, r in raw:
        u, a = U(r), A(r).strip()
        if SYS(r) != sysprompt:
            drops["different_system_prompt"] += 1; continue
        ru = repair(u)
        if ru != u:
            repaired += 1
            bad_repair += not repair_ok(u, ru)
            rep_rows.append({"before": [l for l in u.split("\n") if l not in ru.split("\n")],
                             "after": [l for l in ru.split("\n") if l not in u.split("\n")]})
        p = parse(ru)
        if p is None:
            drops["does_not_parse"] += 1; continue
        if a not in LABELS:
            drops["answer_not_a_label"] += 1; continue
        if not one_line(p["body"]):
            drops["empty_new_message"] += 1; continue
        p["history"] = history_lines(p["history"])
        p["lang"] = language(p)
        if p["lang"] == "other":
            drops["out_of_scope_language"] += 1; continue
        p.update(label=a, src=src, order=len(kept))
        kept.append(p)
    rep.update(repaired=repaired, repairs_touching_other_lines=bad_repair,
               repair_spot_check=random.Random(SEED).sample(rep_rows, min(5, len(rep_rows))),
               dropped=dict(drops), valid_after_drop=len(kept))

    # 4. near-dup removal
    lt = [json.loads(l) for l in open(args.local_test)]
    ev = [parse(U(json.loads(l))) for l in open(args.eval)]
    gs = lambda xs: [grams(" ".join(x["history"] + [x["body"]])) for x in xs]
    G_lt, G_ev, G_sd = gs(lt), gs(ev), gs(parse(u) for u in seeds)
    G = [grams(dedup_text(p)) for p in kept]
    order = Counter(g for s in G + G_lt + G_ev + G_sd for g in s)
    I_lt, I_ev, I_sd, I_gen = (PrefixIndex(order) for _ in range(4))
    for I, GG in ((I_lt, G_lt), (I_ev, G_ev), (I_sd, G_sd)):
        for s in GG:
            I.add(s)
    removed, deduped, short_count, seed_near = Counter(), [], Counter(), 0
    for p, s in zip(kept, G):
        if I_lt.match(s) is not None:
            removed["vs_local_test"] += 1; continue
        if I_ev.match(s) is not None:
            removed["vs_distil_eval"] += 1; continue
        t = one_line(dedup_text(p)).lower()
        if len(t) <= SHORT:
            short_count[t] += 1
            if short_count[t] > SHORT_MAX:
                removed["within_generated_short_over_3"] += 1; continue
        else:
            if I_gen.match(s) is not None:
                removed["within_generated"] += 1; continue
            I_gen.add(s)
        seed_near += I_sd.match(s) is not None
        deduped.append(p)
    rep.update(near_dups_removed=dict(removed), after_dedup=summary(deduped), near_dup_of_a_seed_kept=seed_near,
               by_source_after_dedup=dict(Counter(p["src"] for p in deduped)),
               short_rows_kept={k: min(v, SHORT_MAX) for k, v in short_count.items() if v > 1})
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

    # 6. sender shuffle
    reserved = {parse(u)["sender"] for u in seeds} | {x["sender"] for x in ev} | {x["sender"] for x in lt}
    sh = SenderShuffler(rng, reserved | {p["sender"] for p in final})   # a randomised value never equals an original one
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
    new_vals = [p["sender"] for p in final if p["sender"] != p["old_sender"]]

    def stale(p):
        if p["sender"] == p["old_sender"] or p["sender_kind"].startswith(("phone", "email")):
            return False
        text = " ".join(p["history"] + [p["body"]])
        return any(re.search(r"\b" + re.escape(t) + r"\b", text) for t in re.findall(r"[A-ZÄÖÜ][a-zäöüß]+", p["old_sender"])
                   if t.lower() in KNOWN_NAMES and t.lower() not in ROLE_W)
    rep["sender_shuffle"] = {
        "values_changed": changed, "changed_values_unique": len(new_vals) == len(set(new_vals)),
        "collide_with_seed_eval_localtest": len(set(new_vals) & reserved),
        "kinds": dict(sh.stats),
        "kept_values_repeating": {s: c for s, c in Counter(p["sender"] for p in final if p["sender"] == p["old_sender"]).most_common(20) if c > 1},
        "rows_where_old_person_name_still_in_text": sum(map(stale, final)),
        "unknown_name_tokens": {t: sorted(v)[:3] for t, v in sorted(sh.name_tokens_unknown.items())},
        "descriptor_kept_values": sorted({p["sender"] for p in final if p["sender_kind"] == "descriptor"}),
        "brand_kept_values": sorted({p["sender"] for p in final if p["sender_kind"] == "brand"}),
        "other_phone_kept": sorted({p["sender"] for p in final if p["sender_kind"].startswith("phone_") and p["sender"] == p["old_sender"]}),
        "email_functional_kept": sorted({p["sender"] for p in final if p["sender_kind"] == "email_functional"}),
    }

    # 7. write the Dataset dir
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    test_users = {U(json.loads(l)) for l in open(args.eval)}
    lines = [json.dumps({"messages": [{"role": "user", "content": U(r)}, {"role": "assistant", "content": A(r)}]}, ensure_ascii=False)
             for r in seed_rows]
    train_users = []
    for p in final:
        u = user_turn(p["app"], p["sender"], p["history"], p["body"])
        q = parse(u)
        if not (q is not None and q["sender"] == p["sender"] and q["history"] == p["history"]):
            raise RuntimeError(u)
        train_users.append(u)
        lines.append(json.dumps({"messages": [{"role": "user", "content": u}, {"role": "assistant", "content": p["label"]}]},
                                ensure_ascii=False))
    (out / "train.jsonl").write_text("\n".join(lines) + "\n")
    shutil.copy(args.eval, out / "test.jsonl")
    shutil.copy(Path(args.job) / "config.yaml", out / "config.yaml")
    shutil.copy(Path(args.job) / "job_description.json", out / "job_description.json")
    with open(out / "sender_map.tsv", "w") as f:
        f.write("row\tkind\told\tnew\n")
        for i, k, o, n in smap:
            f.write(f"{i}\t{k}\t{o}\t{n}\n")
    with open(out / "cleaned_meta.jsonl", "w") as f:   # same order as the train rows after the seeds
        for p, u in zip(final, train_users):
            f.write(json.dumps({"label": p["label"], "lang": p["lang"], "src": p["src"], "thread": bool(p["history"]),
                                "old_sender": p["old_sender"], "sender": p["sender"], "kind": p["sender_kind"], "user": u},
                               ensure_ascii=False) + "\n")
    rep["train_rows_written"] = {"seeds": len(seed_rows), "cleaned": len(final), "total": len(lines)}
    rep["train_equals_test_rows"] = len((set(train_users) | seeds) & test_users)
    rep["duplicate_train_user_turns"] = len(train_users) + len(seeds) - len(set(train_users) | seeds)
    (out / "cleanup_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    print(json.dumps(rep, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
