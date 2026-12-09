---
version: 1.0.0
name: AutoTele Design System
inspiredBy:
  - getdesign.md/raycast (obsidian surface ladder, hairline chrome, command-palette framing, white primary pill)
  - getdesign.md/linear.app (low-glare surface hierarchy, 1px borders, quiet technical telemetry)
  - getdesign.md/framer (motion-first choreography, disciplined spotlight surface accents)
description: >
  Dark-mode-first Arabic RTL enterprise SaaS design system for AutoTele (telegauto.com).
  Combines obsidian void canvases (#07080a), four-step surface elevation without drop shadows,
  1px hairline borders (#22252a), high-contrast white primary action pills (#ffffff on #07080a),
  and a restrained electric-sky accent (#57c1ff) reserved for live telemetry, status indicators,
  and interactive focus highlights.

colors:
  primary: "#ffffff"
  primary-pressed: "#e4e4e7"
  on-primary: "#07080a"
  accent-sky: "#57c1ff"
  accent-sky-soft: "rgba(87, 193, 255, 0.14)"
  accent-cobalt: "#2481cc"
  canvas: "#07080a"
  surface: "#0d0e11"
  surface-elevated: "#121418"
  surface-card: "#171a20"
  hairline: "#22252a"
  hairline-soft: "rgba(255, 255, 255, 0.08)"
  hairline-strong: "rgba(255, 255, 255, 0.16)"
  ink: "#f4f4f6"
  body: "#b8bcc6"
  mute: "#7e8490"
  ash: "#525763"
  semantic-success: "#34d399"
  semantic-success-soft: "rgba(52, 211, 153, 0.14)"
  semantic-warning: "#fbbf24"
  semantic-danger: "#fb7185"

typography:
  ar-display: "Cairo, IBM Plex Sans Arabic, Tajawal, system-ui, sans-serif"
  ar-body: "IBM Plex Sans Arabic, Cairo, Tajawal, system-ui, sans-serif"
  mono: "JetBrains Mono, ui-monospace, SFMono-Regular, Menlo, monospace"

rounded:
  xs: 4px
  sm: 6px
  md: 8px
  lg: 12px
  xl: 16px
  xxl: 24px
  pill: 9999px
---

# AutoTele Design System (`DESIGN.md`)

## 1. Visual Theme & Atmosphere
AutoTele presents a high-precision dark cloud command center rather than a generic neon-blue marketing template. Depth comes from a clean four-tier obsidian surface ladder (`#07080a` -> `#0d0e11` -> `#121418` -> `#171a20`) separated strictly by crisp `1px` hairline borders (`#22252a`). No blurry purple/blue button glows, no blocking splash preloader, and no emoji icons.

## 2. Color Palette & Roles
- **Primary Action (`#ffffff` / ink `#07080a`)**: Solid high-contrast white pill reserved strictly for the single primary CTA per fold ("ابدأ تجربتك المجانية").
- **Restrained Chromatic Accent (`#57c1ff`)**: Telegram sky-cyan used solely for live status dots, active terminal commands, interactive selection highlights, and hairline focus accents.
- **Semantic Statuses**: Live/Running (`#34d399`), Warning/Pending (`#fbbf24`), Error/Blocked (`#fb7185`).

## 3. Typography Rules (Arabic RTL + Tabular Mono)
- **Arabic Display (`Cairo`, 700-900)**: Tight vertical rhythm (`line-height: 1.15-1.25`), clear scale hierarchy (`clamp(2rem, 4.4vw, 3.75rem)` hero H1).
- **Arabic Body (`IBM Plex Sans Arabic`, 400-500)**: Crisp legibility (`15px-17px`, `line-height: 1.7`, `max-width: 62ch`).
- **Telemetry & Commands (`JetBrains Mono`, LTR isolated)**: Always `font-variant-numeric: tabular-nums` and `direction: ltr` for `.يلا`, `.حملة`, latencies, and counters.

## 4. Component Stylings
- **Interactive Command Console (Hero)**: Raycast-inspired two-tone command surface showing live queue tabs (`.يلا`, `.حملة`, `.مسح`, `SOCKS5`) with clickable interactive state.
- **Bento Feature Cells**: `12`-column asymmetric grid (`rounded: 16px`, `1px` hairline, radial cursor-follow highlight on pointer hover).
- **Vector Icons**: Pure monochrome/tinted inline SVG icons (`stroke-width: 1.5`), zero Unicode emojis.

## 5. Layout & Responsive Behavior
- Max container width `1240px`, section vertical rhythm `88px-112px` desktop / `56px` mobile.
- `min-h-[100dvh]` safe viewport hero, full RTL (`dir="rtl"`) flow, `44px+` touch targets, sticky topbar collapsing to clean mobile drawer.
