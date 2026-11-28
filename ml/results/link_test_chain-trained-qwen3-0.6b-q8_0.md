# Fresh unseen-link test: chain (trained-qwen3-0.6b-q8_0)

Built before the rule list was frozen (data/private/link_test/README.md, sha256 8e8090…91de). Scored once; never tune a rule on it.
Counts only; no domains. Controls = genuine brand links from brand sender IDs and harmless shared links from new contacts.

## control: 20 rows
- loud: 1 of 20
- model: normal: 15 of 20
- model: phishing: 1 of 20
- model: suspicious: 4 of 20
- no alert: 15 of 20
- quiet only: 4 of 20

## de (Phishing.Database, German brands): 50 rows
- loud: 48 of 50
- model: normal: 12 of 50
- model: phishing: 29 of 50
- model: suspicious: 9 of 50
- no alert: 2 of 50
- shapes hit: brand_lookalike 46, cheap_tld 11, free_hosting 7

## intl: Phishing.Database UK brands: 8 rows
- loud: 7 of 8
- model: normal: 2 of 8
- model: phishing: 6 of 8
- no alert: 1 of 8
- shapes hit: brand_lookalike 6

## intl: Unit42 2025 smishing (older, may overlap PoC): 51 rows
- loud: 50 of 51
- model: normal: 18 of 51
- model: phishing: 26 of 51
- model: suspicious: 7 of 51
- no alert: 1 of 51
- shapes hit: cheap_tld 49, userinfo_trick 9, brand_lookalike 4

## intl: Unit42 2026-02 smishing (in window): 12 rows
- loud: 10 of 12
- model: normal: 4 of 12
- model: phishing: 8 of 12
- no alert: 2 of 12
- shapes hit: cheap_tld 10

## intl: Unit42 2026-07 DMV (SMS not stated): 37 rows
- loud: 26 of 37
- model: phishing: 12 of 37
- model: suspicious: 25 of 37
- quiet only: 11 of 37
- shapes hit: cheap_tld 21
