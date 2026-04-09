# 风格预设库

## 内置风格预设

当用户选择预设风格时，以下参数作为基底。PhotoCurator 应根据每张照片的实际情况在基底上微调。

### 1. 🌸 日系清新 (japanese_fresh)

**关键词**：通透、柔和、偏暖、低对比
**适用场景**：花卉、日常、旅行、人像

```json
{
  "exposure": 0.15,
  "white_balance_shift": 200,
  "tone_mapping": "none",
  "contrast": 0.95,
  "tone_curve": { "shadows": 15, "highlights": -10 },
  "hsl": [
    {"channel": "orange", "hue": 5, "saturation": 5, "luminance": 10},
    {"channel": "green", "hue": -5, "saturation": -10, "luminance": 10}
  ],
  "saturation": 0.9,
  "color_grading": {
    "shadows_hue": 210, "shadows_saturation": 5,
    "highlights_hue": 40, "highlights_saturation": 4
  },
  "vignette": 0.05,
  "sharpen": 15,
  "denoise": 3,
  "film_grain": 0.01
}
```

### 2. 🎞️ 胶片质感 (film_analog)

**关键词**：胶片灰、颗粒感、暗部提升、绿-青色偏
**适用场景**：街拍、旅行、纪实、人文

```json
{
  "exposure": 0.05,
  "white_balance_shift": 50,
  "tone_mapping": "none",
  "contrast": 1.05,
  "tone_curve": { "shadows": 20, "highlights": -8 },
  "hsl": [
    {"channel": "green", "hue": 10, "saturation": -5, "luminance": 5},
    {"channel": "blue", "hue": -5, "saturation": 5, "luminance": -5}
  ],
  "saturation": 0.95,
  "color_grading": {
    "shadows_hue": 160, "shadows_saturation": 6,
    "highlights_hue": 50, "highlights_saturation": 4
  },
  "vignette": 0.15,
  "sharpen": 18,
  "denoise": 2,
  "film_grain": 0.05
}
```

### 3. 🎬 电影感 (cinematic)

**关键词**：橙青色调、适度对比、暗角、戏剧性
**适用场景**：都市、夜景、人像、风景大片

> ⚠️ 经验教训：filmic tone mapping + 高对比 + 暗角叠加会让画面过暗。电影感的核心是色彩分级（橙青），不是压暗。

```json
{
  "exposure": 0.1,
  "white_balance_shift": -80,
  "tone_mapping": "none",
  "contrast": 1.12,
  "tone_curve": { "shadows": 18, "highlights": -12 },
  "hsl": [
    {"channel": "orange", "hue": 0, "saturation": 10, "luminance": 5},
    {"channel": "cyan", "hue": 0, "saturation": 15, "luminance": -5}
  ],
  "saturation": 0.95,
  "color_grading": {
    "shadows_hue": 200, "shadows_saturation": 10,
    "highlights_hue": 35, "highlights_saturation": 8
  },
  "vignette": 0.15,
  "sharpen": 25,
  "denoise": 2,
  "film_grain": 0.03
}
```

### 4. ☀️ 明亮通透 (bright_airy)

**关键词**：高曝光、阴影提亮、柔和高饱和、轻盈
**适用场景**：婚礼、生活方式、美食、产品

```json
{
  "exposure": 0.25,
  "white_balance_shift": 100,
  "tone_mapping": "none",
  "contrast": 0.9,
  "tone_curve": { "shadows": 25, "highlights": -5 },
  "hsl": [
    {"channel": "orange", "hue": 0, "saturation": 10, "luminance": 10},
    {"channel": "yellow", "hue": 0, "saturation": 5, "luminance": 10}
  ],
  "saturation": 1.15,
  "color_grading": {
    "shadows_hue": 40, "shadows_saturation": 3,
    "highlights_hue": 50, "highlights_saturation": 2
  },
  "vignette": 0.0,
  "sharpen": 15,
  "denoise": 3,
  "film_grain": 0.0
}
```

### 5. 🌑 暗调情绪 (moody_dark)

**关键词**：低曝光、高对比、去饱和、暗角重
**适用场景**：暗调人像、雨天、建筑、氛围片

```json
{
  "exposure": -0.15,
  "white_balance_shift": -50,
  "tone_mapping": "filmic",
  "contrast": 1.25,
  "tone_curve": { "shadows": 0, "highlights": -25 },
  "hsl": [
    {"channel": "blue", "hue": 0, "saturation": 5, "luminance": -10}
  ],
  "saturation": 0.85,
  "color_grading": {
    "shadows_hue": 240, "shadows_saturation": 8,
    "highlights_hue": 30, "highlights_saturation": 3
  },
  "vignette": 0.35,
  "sharpen": 25,
  "denoise": 4,
  "film_grain": 0.04
}
```

### 6. ⬛ 黑白经典 (bw_classic)

**关键词**：单色、高对比、中等颗粒、戏剧光影
**适用场景**：人像、建筑、街拍、纪实

```json
{
  "exposure": 0.05,
  "white_balance_shift": 0,
  "tone_mapping": "none",
  "contrast": 1.2,
  "tone_curve": { "shadows": 5, "highlights": -15 },
  "hsl": [],
  "saturation": 0.0,
  "color_grading": {
    "shadows_hue": 0, "shadows_saturation": 0,
    "highlights_hue": 0, "highlights_saturation": 0
  },
  "vignette": 0.2,
  "sharpen": 30,
  "denoise": 3,
  "film_grain": 0.05
}
```

> 注：`saturation: 0.0` 会将图片转为灰度。

### 7. 📻 复古怀旧 (vintage_retro)

**关键词**：暖色、褪色、紫红阴影、黄色高光
**适用场景**：旅行、纪念、人文、老街

```json
{
  "exposure": 0.1,
  "white_balance_shift": 300,
  "tone_mapping": "none",
  "contrast": 1.0,
  "tone_curve": { "shadows": 20, "highlights": -5 },
  "hsl": [
    {"channel": "orange", "hue": 5, "saturation": 10, "luminance": 0},
    {"channel": "green", "hue": 10, "saturation": -15, "luminance": 0}
  ],
  "saturation": 0.9,
  "color_grading": {
    "shadows_hue": 300, "shadows_saturation": 8,
    "highlights_hue": 45, "highlights_saturation": 6
  },
  "vignette": 0.2,
  "sharpen": 15,
  "denoise": 2,
  "film_grain": 0.04
}
```

### 8. 🌿 自然真实 (natural)

**关键词**：最小干预、白平衡校正、轻微锐化
**适用场景**：所有场景，适合追求真实感的用户

```json
{
  "exposure": 0.0,
  "white_balance_shift": 0,
  "tone_mapping": "none",
  "contrast": 1.0,
  "tone_curve": { "shadows": 5, "highlights": -5 },
  "hsl": [],
  "saturation": 1.0,
  "color_grading": {
    "shadows_hue": 0, "shadows_saturation": 0,
    "highlights_hue": 0, "highlights_saturation": 0
  },
  "vignette": 0.0,
  "sharpen": 20,
  "denoise": 5,
  "film_grain": 0.0
}
```

---

## 大师风格参考（进阶）

以下不是硬编码参数，而是给 PhotoCurator 的审美参考。当用户说"滨田英明那种感觉"时，在最接近的预设基底上按这些倾向微调。

### 滨田英明 (Hideaki Hamada)
- **风格**：日系通透，过曝柔光，粉嫩梦幻
- **基底预设**：日系清新
- **微调倾向**：曝光再 +0.1，对比度再降到 0.9，饱和度降到 0.85，暗部大幅提亮 shadows=25

### Alec Soth
- **风格**：冷调叙事，冷静疏离，大画幅感
- **基底预设**：暗调情绪
- **微调倾向**：白平衡偏冷 -200，饱和度 0.8，高对比但暗部有层次

### 何藩
- **风格**：光影戏剧，明暗对比强烈，香港老街
- **基底预设**：黑白经典
- **微调倾向**：对比度拉满 1.3，暗角 0.4，阴影压到底 shadows=0

### Saul Leiter
- **风格**：色彩丰富，朦胧，都市感，雨天玻璃
- **基底预设**：电影感
- **微调倾向**：暖色偏移 +200K，饱和度 1.1，轻微柔焦感（降低锐化到 12）

### 森山大道
- **风格**：高反差黑白，粗颗粒，街头能量
- **基底预设**：黑白经典
- **微调倾向**：对比度 1.3，颗粒 0.08，锐化 35，暗部完全死黑 shadows=0
