# Fresh unseen-link test: rule

Built before the rule list was frozen (data/private/link_test/README.md, sha256 8e8090…91de). Scored once; never tune a rule on it.
Counts only; no domains. Controls = genuine brand links from brand sender IDs and harmless shared links from new contacts.

## control: 20 rows
- not escalated: 20 of 20

## de (Phishing.Database, German brands): 50 rows
- escalated (loud): 48 of 50
- no link detected: 1 of 50
- not escalated: 2 of 50
- shapes hit: brand_lookalike 46, cheap_tld 11, free_hosting 7

## intl: Phishing.Database UK brands: 8 rows
- escalated (loud): 6 of 8
- not escalated: 2 of 8
- shapes hit: brand_lookalike 6

## intl: Unit42 2025 smishing (older, may overlap PoC): 51 rows
- escalated (loud): 49 of 51
- not escalated: 2 of 51
- shapes hit: cheap_tld 49, userinfo_trick 9, brand_lookalike 4

## intl: Unit42 2026-02 smishing (in window): 12 rows
- escalated (loud): 10 of 12
- not escalated: 2 of 12
- shapes hit: cheap_tld 10

## intl: Unit42 2026-07 DMV (SMS not stated): 37 rows
- escalated (loud): 21 of 37
- no link detected: 8 of 37
- not escalated: 16 of 37
- shapes hit: cheap_tld 21
