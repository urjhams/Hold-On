# Pitch and README visuals (S1 "Steady Indigo")

Each source file renders to a 2× PNG of the same name. Re-render after any edit:

```sh
zsh design/pitch/render.sh      # headless Chrome, local files only, no network
```

| PNG | Source | Size | What |
|---|---|---|---|
| `hero.png` | `hero.html` | 1600×900 (@2x) | README hero: lock-screen warning + conversation detail screen (real simulator screenshot) |
| `architecture.png` | `architecture.html` | 1600×900 (@2x) | Message → Shortcuts trigger → on-device checks → quiet / loud / no alert, "0 bytes leave the phone" |
| `numbers-slide.png` | `numbers-slide.html` | 1920×1080 (@2x) | Template slide for the numbers table |

Shared colours are in `s1.css` (same values as `HoldOn/DesignKit/DKTokens.swift`). `assets/` holds the app icon and the
detail screenshot.

## Filling in the numbers slide (21:00)

Edit the `DATA` block at the top of `numbers-slide.html`: title, headline, footnote and each row's `values` (column order:
base, Hold On, Gemini 3.1 Pro, Gemini 4 Carbon). Any `null` shows as a dashed placeholder, so an unfinished slide is
obvious. Use counts with their base ("32 / 32"). Then run `render.sh`.

Check before showing: the "Message data sent off the phone" row says "every message" for the cloud columns. That is true
of how the cloud models were run in the evaluation (via API). Change it if the run was different.

## README embed

```md
![Hold On: the lock-screen warning and the conversation detail](design/pitch/hero.png)

![How Hold On checks a message: everything runs on the iPhone, 0 bytes leave the phone](design/pitch/architecture.png)
```
