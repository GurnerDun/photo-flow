# 📸 PhotoFlow — AI Photography Post-Processing Pipeline

> **From shutter to social media in one sentence.** AI-powered photo selection, color grading, and layout — all automated.

> **从快门到朋友圈，一句话搞定。** AI 驱动的选片、调色、排版全自动流水线。

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9+-blue.svg)](https://www.python.org/)
[![Platform](https://img.shields.io/badge/Platform-macOS%20%7C%20Linux-lightgrey.svg)]()

---

## The Problem / 痛点

You come home from a photo walk with 200+ RAW files. You open Lightroom, stare at the endless thumbnails, and think: *"I'll do it tomorrow."* Tomorrow becomes next week. The folder sits untouched forever.

拍完照回来，200 多张 RAW 文件静静躺在硬盘里。打开 Lightroom，面对几十个滑块不知道从哪下手。"明天再弄吧"——然后就没有然后了。

**PhotoFlow fixes this.** One sentence to your AI agent, and 67 seconds later, you have 9 beautifully graded photos in a ready-to-post grid layout.

**PhotoFlow 解决这个问题。** 跟 AI 说一句话，67 秒后，9 张精选调色成品 + 九宫格排版就出来了。

---

## ✨ Features / 功能亮点

| Feature | Description |
|---------|-------------|
| 🔄 **Photo Dedup** | Filename pattern + perceptual hash (pHash) dual deduplication |
| 📅 **Date Filter** | EXIF-based date filtering |
| 🖼️ **Thumbnails** | RAW/JPG/HEIC/PNG → 1200px JPG preview in seconds |
| 🎯 **CLIP Pre-filter** | Local AI aesthetic scoring + burst dedup + scene classification |
| 🎨 **AI Curation** | Multimodal AI selects best 9 photos with individual grading params |
| 🎬 **13-Step Grading Engine** | Pure Python color grading: exposure → white balance → tone mapping → contrast → tone curve → HSL → saturation → color grading → vignette → sharpen → denoise → film grain |
| 📱 **Grid Layout** | One-click 3×3 grid for social media posting |
| 🎭 **8 Style Presets** | Japanese Fresh · Film Analog · Cinematic · Bright & Airy · Moody Dark · B&W Classic · Vintage Retro · Natural |
| 🏛️ **Master References** | Hideaki Hamada · Alec Soth · Fan Ho · Saul Leiter · Daido Moriyama |

---

## 🏗️ Architecture / 架构

```
User: "Process my photos in cinematic style"
         │
         ▼
┌─ Step 0: Dedup ──────────────────────────────┐
│  Filename rules + pHash content dedup         │
└───────────────────────────────────────────────┘
         │
┌─ Step 1: Date Filter (optional) ─────────────┐
│  EXIF date → select target date              │
└───────────────────────────────────────────────┘
         │
┌─ Step 2: Thumbnails ─────────────────────────┐
│  RAW/JPG/HEIC/PNG → 1200px JPG              │
└───────────────────────────────────────────────┘
         │
┌─ Step 3: CLIP Pre-filter ────────────────────┐
│  Aesthetic scoring + burst dedup + scene tag  │
└───────────────────────────────────────────────┘
         │
┌─ Step 4: AI Selection + Grading Plan ────────┐
│  PhotoCurator: pick 9 + design color params  │
│  "Aesthetic decisions" (AI) separated from    │
│  "Faithful execution" (Python engine)         │
└───────────────────────────────────────────────┘
         │
┌─ Step 5: Batch Color Grading ────────────────┐
│  13-step Python engine → JPG output          │
└───────────────────────────────────────────────┘
         │
┌─ Step 6: Layout Preview ─────────────────────┐
│  3×3 grid → ready to post                    │
└───────────────────────────────────────────────┘
```

### Core Design: Separation of Aesthetic Decisions and Faithful Execution

核心设计：**审美决策与忠实执行分离**

```
┌─────────────────────┐      JSON       ┌─────────────────────┐
│   PhotoCurator      │ ─────────────→  │   Grading Engine    │
│   (AI Model)        │  grading params │   (Python)          │
│                     │                 │                     │
│  "warm highlights,  │                 │  Read JSON →        │
│   cool shadows,     │                 │  RAW decode →       │
│   compress highs"   │                 │  13 steps →         │
│                     │                 │  Output JPG         │
└─────────────────────┘                 └─────────────────────┘
```

- ✅ **Auditable** — Grading params are standard JSON, human-readable
- ✅ **Reproducible** — Same params, same result, every time
- ✅ **Traceable** — Every session preserves all intermediate files
- ✅ **Safe** — Parameter guardrails auto-clamp out-of-range values

---

## 🚀 Installation / 安装

### Method 1: npx skills (recommended)
```bash
npx skills add GurnerDun/photo-flow -g -y
```

### Method 2: Manual
```bash
git clone https://github.com/GurnerDun/photo-flow.git
cp -r photo-flow/skills/photo-flow ~/.workbuddy/skills/
# or for CodeBuddy:
# cp -r photo-flow/skills/photo-flow ~/.codebuddy/skills/
```

### Install Python dependencies
```bash
bash ~/.workbuddy/skills/photo-flow/scripts/install_deps.sh
# For CLIP pre-filter (optional, ~1.7GB):
bash ~/.workbuddy/skills/photo-flow/scripts/install_deps.sh --with-clip
```

---

## 📸 Usage / 使用

Put your photos in `~/Desktop/PhotoFlow/input/`, then tell your AI agent:

把照片放进 `~/Desktop/PhotoFlow/input/`，然后跟 AI 说：

- **"帮我处理照片"** / "Process my photos"
- **"选片调色"** / "Select and grade"
- **"处理 3/15 拍的照片"** / "Process photos from March 15"
- **"照片去重"** / "Deduplicate photos"
- **"用电影感风格"** / "Use cinematic style"

### Interactive Flow / 分步交互

The pipeline runs step-by-step with confirmation at each stage:

```
🤖 Step 0 — "Found 18 duplicates. Remove them?"
🧑 "Yes"

🤖 Step 2 — "Generated 187 thumbnails (27s)"

🤖 Step 4 — "Which style?"
   1. 🌸 Japanese Fresh    5. 🌑 Moody Dark
   2. 🎞️ Film Analog       6. ⬛ B&W Classic
   3. 🎬 Cinematic         7. 📻 Vintage Retro
   4. ☀️ Bright & Airy     8. 🌿 Natural
🧑 "Cinematic"

🤖 "Selected 9 photos. Grading params saved. Review?"
🧑 "Photo 3 — compress highlights more"
🤖 "Adjusted. Continue?"

🤖 Step 5 — "9 photos graded (39s)"
🤖 Step 6 — "Grid layout ready! 📱"
```

---

## 🎬 Output / 输出

Each session creates a timestamped directory:

```
~/Desktop/PhotoFlow/output/YYYYMMDD-HHMMSS/
├── dedup_report.json      ← Dedup report
├── selected/              ← Source files (symlinks)
├── thumbnails/            ← 1200px JPG thumbnails
├── filter_report.json     ← CLIP pre-filter report
├── grading_params.json    ← Grading params (auditable JSON)
├── selection.md           ← Selection rationale
├── graded/                ← 🎯 Final graded JPGs
└── layout_preview.jpg     ← 3×3 grid preview
```

---

## 🎬 Style Presets / 风格预设

| # | Style | Keywords | Best For |
|---|-------|----------|----------|
| 1 | 🌸 Japanese Fresh | Airy, soft, warm | Flowers, daily life, portraits |
| 2 | 🎞️ Film Analog | Film grain, faded blacks, green-cyan tint | Street, travel, documentary |
| 3 | 🎬 Cinematic | Orange-teal, contrast, vignette | Urban, night, landscape epics |
| 4 | ☀️ Bright & Airy | High exposure, lifted shadows, vivid | Wedding, lifestyle, food |
| 5 | 🌑 Moody Dark | Low-key, desaturated, heavy vignette | Dark portraits, rain, architecture |
| 6 | ⬛ B&W Classic | Monochrome, high contrast, grain | Portraits, street, documentary |
| 7 | 📻 Vintage Retro | Warm, faded, purple shadows | Travel, nostalgia, old streets |
| 8 | 🌿 Natural | Minimal adjustment, true-to-life | All scenes, purist approach |

---

## 🔧 Tech Stack / 技术栈

- **RAW Processing**: `rawpy` (LibRaw) — NEF, CR2, ARW, DNG
- **Image Processing**: `Pillow`, `NumPy` — pure Python, no Lightroom dependency
- **HEIC Support**: `pillow-heif` — iPhone photos
- **Photo Dedup**: `ImageHash` — perceptual hashing
- **CLIP Pre-filter**: `open-clip-torch` — local aesthetic scoring (optional)
- **Color Grading**: Custom 13-step engine with safety guardrails

### Safety Guardrails / 安全护栏

The engine auto-clamps parameters that AI might overshoot:

| Parameter | Lightroom Range | Engine Safe Range | Why Different |
|-----------|----------------|-------------------|---------------|
| Exposure | -2 ~ +2 | -0.3 ~ +0.3 | Engine uses 2^x multiplication |
| Sharpen | 0 ~ 150 | 10 ~ 40 | Pillow UnsharpMask is sensitive |
| Color Grading Sat | 0 ~ 100 | 0 ~ 15 | >20 causes severe color cast |

---

## 📁 Supported Formats / 支持格式

| Format | Source | Handler |
|--------|--------|---------|
| NEF | Nikon | rawpy (LibRaw) |
| CR2/CR3 | Canon | rawpy (LibRaw) |
| ARW | Sony | rawpy (LibRaw) |
| DNG | Universal/DJI | rawpy (LibRaw) |
| HEIC | iPhone | pillow-heif |
| PNG | DJI Drone | Pillow native |
| JPG/JPEG | Universal | Pillow native |

---

## 🏗️ Project Structure / 项目结构

```
skills/photo-flow/
├── SKILL.md                          ← Skill entry point
├── scripts/
│   ├── dedup_photos.py               ← Photo deduplication
│   ├── filter_by_date.py             ← EXIF date filtering
│   ├── generate_thumbnails.py        ← Thumbnail generation
│   ├── clip_prefilter.py             ← CLIP aesthetic pre-filter
│   ├── color_grading.py              ← 13-step grading engine
│   ├── layout_preview.py             ← Grid layout generator
│   ├── utils.py                      ← Shared utilities
│   ├── requirements.txt              ← Python dependencies
│   └── install_deps.sh               ← One-click installer
└── references/
    ├── photo_curator_prompt.md        ← PhotoCurator AI role guide
    ├── grading_params_schema.md       ← JSON Schema + safety ranges
    └── style_presets.md               ← 8 presets + 5 master references
```

---

## 🙏 Credits / 致谢

Inspired by [arikxzheng](https://km.woa.com/articles/show/6554987)'s brilliant article: *"From Shutter to WeChat Moments: Building an AI Photography Post-Processing Pipeline with OpenClaw"* (从快门到朋友圈：用 OpenClaw 打造 AI 摄影后期全自动流水线).

---

## 📄 License

[MIT](LICENSE) — Free to use, modify, and distribute.
