---
name: photo-flow
description: "AI 摄影后期全自动流水线：照片去重→日期筛选→缩略图→CLIP预筛→AI选片调色→批量调色→九宫格排版。支持RAW/JPG/HEIC/PNG，内置8种风格预设。说「帮我处理照片」「选片调色」「照片去重」即可触发。"
description_zh: "从快门到朋友圈：AI摄影后期全流程自动化"
description_en: "AI photography post-processing pipeline: from RAW to social media"
---

# PhotoFlow — AI 摄影后期流水线

从快门到朋友圈的全自动处理。审美决策交给 AI，技术执行交给脚本。

## 触发条件

当用户提到以下内容时加载此 Skill：
- "帮我处理照片" / "处理 XX 日的照片"
- "选片" / "调色" / "选片调色"
- "从 RAW 到朋友圈"
- "照片去重" / "清理重复照片"
- "帮我挑 N 张照片" / "九宫格排版"
- 提及 NEF / CR2 / ARW / DNG / HEIC / RAW 等摄影格式

## 目录约定

```
~/Desktop/PhotoFlow/
├── input/      ← 用户把照片放这里
└── output/     ← 每次处理生成时间戳子目录
```

用户也可以指定其他源目录，脚本会自动适配。

## 工作流（分步交互，每步确认后再继续）

### Step 0: 照片去重

清理 input 目录中的重复文件，确保后续处理不浪费时间。

```bash
python3 SCRIPTS_DIR/dedup_photos.py --input ~/Desktop/PhotoFlow/input --dry-run
# 先 dry-run 看报告，用户确认后：
python3 SCRIPTS_DIR/dedup_photos.py --input ~/Desktop/PhotoFlow/input --execute
```

**两层去重策略：**
1. 文件名规则：识别 `(1)`、`副本`、`copy` 等命名模式
2. 内容哈希：pHash 感知哈希，即使文件名不同也能识别相同内容

⚠️ 删除操作使用 macOS 废纸篓（可恢复），且**必须用户确认**。

### Step 1: 日期筛选（可选）

如果用户指定了日期，按 EXIF 拍摄日期筛选。

```bash
python3 SCRIPTS_DIR/filter_by_date.py --input ~/Desktop/PhotoFlow/input --date 2026-03-15 --output SESSION_DIR/selected
```

### Step 2: 生成缩略图

将 RAW/JPG/HEIC/PNG 转为 1200px JPG 预览图，让 AI 能"看到"照片。

```bash
python3 SCRIPTS_DIR/generate_thumbnails.py --input SESSION_DIR/selected --output SESSION_DIR/thumbnails
```

### Step 3: CLIP 智能预筛

本地运行 CLIP 模型做美学评分、连拍去重、场景分类。

```bash
python3 SCRIPTS_DIR/clip_prefilter.py --input SESSION_DIR/thumbnails --output SESSION_DIR/filter_report.json --top-ratio 0.4
```

### Step 4: AI 选片 + 调色方案

**此步由主 Agent 执行**，切换为 PhotoCurator 角色（参考 `references/photo_curator_prompt.md`）。

1. 查看缩略图 + CLIP 评分报告
2. 选出最终 9 张（可自定义数量）
3. 为每张照片生成独立调色参数（参考 `references/grading_params_schema.md`）
4. 可选择风格预设（参考 `references/style_presets.md`）或 AI 自动决策
5. 输出 `selection.md`（选片说明）和 `grading_params.json`（调色参数）

**风格选择交互：**
向用户展示 8 种预设供选择，也支持"AI 自动"或自然语言描述（如"滨田英明那种感觉"）。

### Step 5: 批量调色

自研 Python 调色引擎，13 步处理。

```bash
python3 SCRIPTS_DIR/color_grading.py --params SESSION_DIR/grading_params.json --input SESSION_DIR/selected --output SESSION_DIR/graded
```

**13 步流程：** RAW解码→曝光→白平衡→色调映射→对比度→色调曲线→HSL→饱和度→色彩分级→暗角→锐化→降噪→胶片颗粒

### Step 6: 排版预览

将成品按九宫格排版拼接为预览大图。

```bash
python3 SCRIPTS_DIR/layout_preview.py --input SESSION_DIR/graded --output SESSION_DIR/layout_preview.jpg
```

## 输出目录结构

每次处理在 `~/Desktop/PhotoFlow/output/` 下创建：

```
YYYYMMDD-HHMMSS/
├── dedup_report.json      ← 去重报告
├── selected/              ← 筛选后的源文件（软链接）
├── thumbnails/            ← JPG 缩略图
├── filter_report.json     ← CLIP 预筛报告
├── grading_params.json    ← 调色参数（可人工审查修改）
├── selection.md           ← 选片说明
├── graded/                ← 🎯 最终调色成品
└── layout_preview.jpg     ← 九宫格排版预览
```

## 安装依赖

首次使用前运行：

```bash
bash SCRIPTS_DIR/install_deps.sh
```

## 脚本参考

| 脚本 | 用途 | 关键参数 |
|------|------|---------|
| `dedup_photos.py` | 照片去重 | `--input`, `--dry-run`, `--execute` |
| `filter_by_date.py` | 日期筛选 | `--input`, `--date`, `--output` |
| `generate_thumbnails.py` | 缩略图生成 | `--input`, `--output`, `--size 1200` |
| `clip_prefilter.py` | CLIP 预筛 | `--input`, `--output`, `--top-ratio` |
| `color_grading.py` | 批量调色 | `--params`, `--input`, `--output` |
| `layout_preview.py` | 排版拼接 | `--input`, `--output`, `--cols 3` |
| `utils.py` | 公共工具 | 被其他脚本 import |

## 支持的格式

| 格式 | 来源 | 处理方式 |
|------|------|---------|
| NEF | Nikon 相机 | rawpy (LibRaw) |
| CR2/CR3 | Canon 相机 | rawpy (LibRaw) |
| ARW | Sony 相机 | rawpy (LibRaw) |
| DNG | 通用/DJI | rawpy (LibRaw) |
| HEIC | iPhone | pillow-heif |
| PNG | DJI 无人机全景 | Pillow 原生 |
| JPG/JPEG | 通用 | Pillow 原生 |

## 注意事项

- 调色引擎参数范围与 Lightroom 不同，有安全护栏自动 clamp
- CLIP 模型首次使用需下载（~1.7GB），建议提前运行 install_deps.sh
- 去重操作使用 macOS 废纸篓，不会永久删除
- 所有中间结果都保存在 session 目录，可随时审查
