# 调色参数 JSON Schema & 安全范围

## 概述

PhotoCurator 生成的调色参数会传给 `color_grading.py` 执行。参数必须严格符合本文档定义的 schema 和安全范围。

**核心原则**：我们的调色引擎是 Python + rawpy + NumPy/Pillow 实现，**不是 Lightroom**。同名参数在两个系统中的数值含义完全不同。

## 安全范围参照表

| 参数 | Lightroom 常用范围 | 本引擎安全范围 | 差异原因 |
|------|-------------------|-------------|---------|
| exposure | -2 ~ +2 | **-0.3 ~ +0.3** | 引擎用 `2^x` 乘法，0.5 就意味着 1.41 倍亮度 |
| contrast | N/A | **0.8 ~ 1.3** | 线性乘法/S曲线，1.0 为不变 |
| white_balance_shift | -100 ~ +100 | **-500 ~ +500** | 色温偏移(K)，绝对值 |
| tone_curve.shadows | 0 ~ 100 | **0 ~ 30** | 暗部提亮量 |
| tone_curve.highlights | -100 ~ 0 | **-30 ~ 0** | 高光压暗量 |
| hsl.hue | -180 ~ +180 | **-30 ~ +30** | 色相偏移度数 |
| hsl.saturation | -100 ~ +100 | **-30 ~ +30** | 饱和度偏移 |
| hsl.luminance | -100 ~ +100 | **-30 ~ +30** | 明度偏移 |
| saturation | N/A | **0.7 ~ 1.3** | 全局饱和度倍数，1.0 为不变 |
| color_grading.shadows_hue | 0 ~ 360 | **0 ~ 360** | 阴影着色色相 |
| color_grading.shadows_saturation | 0 ~ 100 | **0 ~ 15** | ⚠️ 超过 20 整张照片严重色偏 |
| color_grading.highlights_hue | 0 ~ 360 | **0 ~ 360** | 高光着色色相 |
| color_grading.highlights_saturation | 0 ~ 100 | **0 ~ 15** | ⚠️ 同上 |
| vignette | N/A | **0 ~ 0.4** | 暗角强度，0.4 已经很重 |
| sharpen | 0 ~ 150 | **10 ~ 40** | Pillow UnsharpMask 非常敏感 |
| denoise | N/A | **0 ~ 15** | 降噪强度（高斯 sigma） |
| film_grain | N/A | **0 ~ 0.08** | 颗粒强度，0.08 已经非常明显 |

## JSON Schema

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "type": "object",
  "required": ["style", "photos"],
  "properties": {
    "style": {
      "type": "string",
      "description": "风格标识",
      "enum": [
        "japanese_fresh", "film_analog", "cinematic", "bright_airy",
        "moody_dark", "bw_classic", "vintage_retro", "natural",
        "ai_auto", "custom"
      ]
    },
    "style_description": {
      "type": "string",
      "description": "风格的自然语言描述"
    },
    "photos": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["file", "params"],
        "properties": {
          "file": { "type": "string", "description": "源文件名" },
          "scene": { "type": "string", "description": "场景描述" },
          "selection_reason": { "type": "string", "description": "选片理由" },
          "params": { "$ref": "#/definitions/grading_params" }
        }
      }
    },
    "rejected": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "file": { "type": "string" },
          "reason": { "type": "string" }
        }
      }
    },
    "layout_suggestion": {
      "type": "object",
      "properties": {
        "grid": { "type": "string", "default": "3x3" },
        "arrangement": { "type": "array", "items": { "type": "string" } },
        "notes": { "type": "string" }
      }
    }
  },
  "definitions": {
    "grading_params": {
      "type": "object",
      "properties": {
        "exposure": { "type": "number", "minimum": -0.3, "maximum": 0.3 },
        "white_balance_shift": { "type": "number", "minimum": -500, "maximum": 500 },
        "tone_mapping": { "type": "string", "enum": ["reinhard", "filmic", "aces", "none"] },
        "contrast": { "type": "number", "minimum": 0.8, "maximum": 1.3 },
        "tone_curve": {
          "type": "object",
          "properties": {
            "shadows": { "type": "number", "minimum": 0, "maximum": 30 },
            "highlights": { "type": "number", "minimum": -30, "maximum": 0 }
          }
        },
        "hsl": {
          "type": "array",
          "items": {
            "type": "object",
            "required": ["channel"],
            "properties": {
              "channel": {
                "type": "string",
                "enum": ["red", "orange", "yellow", "green", "cyan", "blue", "purple", "magenta"]
              },
              "hue": { "type": "number", "minimum": -30, "maximum": 30 },
              "saturation": { "type": "number", "minimum": -30, "maximum": 30 },
              "luminance": { "type": "number", "minimum": -30, "maximum": 30 }
            }
          }
        },
        "saturation": { "type": "number", "minimum": 0.7, "maximum": 1.3 },
        "color_grading": {
          "type": "object",
          "properties": {
            "shadows_hue": { "type": "number", "minimum": 0, "maximum": 360 },
            "shadows_saturation": { "type": "number", "minimum": 0, "maximum": 15 },
            "highlights_hue": { "type": "number", "minimum": 0, "maximum": 360 },
            "highlights_saturation": { "type": "number", "minimum": 0, "maximum": 15 }
          }
        },
        "vignette": { "type": "number", "minimum": 0, "maximum": 0.4 },
        "sharpen": { "type": "number", "minimum": 10, "maximum": 40 },
        "denoise": { "type": "number", "minimum": 0, "maximum": 15 },
        "film_grain": { "type": "number", "minimum": 0, "maximum": 0.08 }
      }
    }
  }
}
```

## 安全校验逻辑（执行层）

`color_grading.py` 在读取 JSON 后执行双重校验：

```python
SAFE_RANGES = {
    "exposure": (-0.3, 0.3),
    "white_balance_shift": (-500, 500),
    "contrast": (0.8, 1.3),
    "tone_curve.shadows": (0, 30),
    "tone_curve.highlights": (-30, 0),
    "saturation": (0.7, 1.3),
    "color_grading.shadows_saturation": (0, 15),
    "color_grading.highlights_saturation": (0, 15),
    "vignette": (0, 0.4),
    "sharpen": (10, 40),
    "denoise": (0, 15),
    "film_grain": (0, 0.08),
}

# 越界 → clamp 到边界值 + 输出 warning
```

## 常见参数组合示例

### 日系清新
```json
{
  "exposure": 0.15,
  "white_balance_shift": 200,
  "tone_mapping": "none",
  "contrast": 0.95,
  "tone_curve": { "shadows": 15, "highlights": -10 },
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

### 电影感
```json
{
  "exposure": 0.1,
  "white_balance_shift": -80,
  "tone_mapping": "none",
  "contrast": 1.12,
  "tone_curve": { "shadows": 18, "highlights": -12 },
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
