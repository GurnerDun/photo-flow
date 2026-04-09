#!/usr/bin/env python3
"""
PhotoFlow — 13 步调色引擎
读取 grading_params.json → 对每张照片执行 13 步处理 → 输出成品 JPG

处理流程：
  1. RAW 解码 / 图片读取
  2. 曝光调整
  3. 白平衡偏移
  4. 色调映射
  5. 对比度
  6. 色调曲线（阴影提亮 + 高光压暗）
  7. HSL 分通道调整
  8. 全局饱和度
  9. 色彩分级（阴影/高光分别着色）
  10. 暗角
  11. 锐化
  12. 降噪
  13. 胶片颗粒
"""

import argparse
import json
import sys
import time
import warnings
from pathlib import Path

import numpy as np

# 将 scripts 目录加入 path
sys.path.insert(0, str(Path(__file__).parent))
from utils import is_raw, is_heic, validate_params, ensure_dir

warnings.filterwarnings('ignore', category=UserWarning)


# ─────────────────────────────────────────────
# Step 1: 图片读取
# ─────────────────────────────────────────────

def load_image(path: Path) -> np.ndarray:
    """读取图片为 float32 RGB 数组 [0, 1]"""
    from PIL import Image

    if is_raw(path):
        import rawpy
        with rawpy.imread(str(path)) as raw:
            rgb = raw.postprocess(
                use_camera_wb=True,
                no_auto_bright=True,
                output_bps=16,
                half_size=False,
            )
        # 16bit → float32 [0, 1]
        img = rgb.astype(np.float32) / 65535.0
    elif is_heic(path):
        import pillow_heif
        pillow_heif.register_heif_opener()
        pil_img = Image.open(path).convert('RGB')
        img = np.array(pil_img, dtype=np.float32) / 255.0
    else:
        pil_img = Image.open(path).convert('RGB')
        img = np.array(pil_img, dtype=np.float32) / 255.0

    return img


# ─────────────────────────────────────────────
# Step 2: 曝光调整
# ─────────────────────────────────────────────

def apply_exposure(img: np.ndarray, exposure: float) -> np.ndarray:
    """曝光调整，使用 2^exposure 乘法"""
    if abs(exposure) < 0.001:
        return img
    factor = 2.0 ** exposure
    return np.clip(img * factor, 0, 1)


# ─────────────────────────────────────────────
# Step 3: 白平衡偏移
# ─────────────────────────────────────────────

def apply_white_balance(img: np.ndarray, shift_k: float) -> np.ndarray:
    """白平衡色温偏移（简化模型）
    正值偏暖（+红-蓝），负值偏冷（-红+蓝）
    """
    if abs(shift_k) < 1:
        return img
    # 归一化到 [-1, 1] 范围
    t = shift_k / 500.0
    result = img.copy()
    result[:, :, 0] = np.clip(img[:, :, 0] + t * 0.05, 0, 1)  # R
    result[:, :, 2] = np.clip(img[:, :, 2] - t * 0.05, 0, 1)  # B
    return result


# ─────────────────────────────────────────────
# Step 4: 色调映射
# ─────────────────────────────────────────────

def apply_tone_mapping(img: np.ndarray, method: str) -> np.ndarray:
    """色调映射"""
    if method == 'none' or not method:
        return img

    if method == 'reinhard':
        # Reinhard tone mapping
        return img / (1.0 + img)

    elif method == 'filmic':
        # Filmic tone mapping (Uncharted 2)
        A, B, C, D, E, F = 0.15, 0.50, 0.10, 0.20, 0.02, 0.30
        def filmic(x):
            return ((x * (A * x + C * B) + D * E) / (x * (A * x + B) + D * F)) - E / F
        white = 11.2
        return filmic(img) / filmic(np.array([white]))

    elif method == 'aces':
        # ACES Filmic
        a, b, c, d, e = 2.51, 0.03, 2.43, 0.59, 0.14
        return np.clip((img * (a * img + b)) / (img * (c * img + d) + e), 0, 1)

    return img


# ─────────────────────────────────────────────
# Step 5: 对比度
# ─────────────────────────────────────────────

def apply_contrast(img: np.ndarray, contrast: float) -> np.ndarray:
    """对比度调整，以 0.5 为中心做线性缩放"""
    if abs(contrast - 1.0) < 0.001:
        return img
    return np.clip((img - 0.5) * contrast + 0.5, 0, 1)


# ─────────────────────────────────────────────
# Step 6: 色调曲线
# ─────────────────────────────────────────────

def apply_tone_curve(img: np.ndarray, shadows: float, highlights: float) -> np.ndarray:
    """色调曲线：阴影提亮 + 高光压暗
    shadows: 0~30 (提亮暗部)
    highlights: -30~0 (压暗高光)
    """
    if abs(shadows) < 0.5 and abs(highlights) < 0.5:
        return img

    result = img.copy()

    # 转为亮度通道操作
    luminance = 0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2]

    # 阴影提亮：对暗部做非线性提升
    if shadows > 0:
        shadow_amount = shadows / 30.0 * 0.15  # 最大提升 15%
        shadow_mask = np.clip(1.0 - luminance * 2, 0, 1)  # 暗部权重
        for c in range(3):
            result[:, :, c] = np.clip(result[:, :, c] + shadow_amount * shadow_mask, 0, 1)

    # 高光压暗：对亮部做非线性压暗
    if highlights < 0:
        highlight_amount = abs(highlights) / 30.0 * 0.15
        highlight_mask = np.clip(luminance * 2 - 1, 0, 1)  # 亮部权重
        for c in range(3):
            result[:, :, c] = np.clip(result[:, :, c] - highlight_amount * highlight_mask, 0, 1)

    return result


# ─────────────────────────────────────────────
# Step 7: HSL 分通道调整
# ─────────────────────────────────────────────

def rgb_to_hsl(img: np.ndarray) -> tuple:
    """RGB → HSL"""
    r, g, b = img[:, :, 0], img[:, :, 1], img[:, :, 2]
    max_c = np.maximum(np.maximum(r, g), b)
    min_c = np.minimum(np.minimum(r, g), b)
    diff = max_c - min_c

    # Lightness
    l = (max_c + min_c) / 2.0

    # Saturation
    s = np.zeros_like(l)
    mask = diff > 0.001
    s[mask & (l <= 0.5)] = diff[mask & (l <= 0.5)] / (max_c[mask & (l <= 0.5)] + min_c[mask & (l <= 0.5)] + 1e-10)
    s[mask & (l > 0.5)] = diff[mask & (l > 0.5)] / (2.0 - max_c[mask & (l > 0.5)] - min_c[mask & (l > 0.5)] + 1e-10)

    # Hue
    h = np.zeros_like(l)
    r_mask = mask & (max_c == r)
    g_mask = mask & (max_c == g) & ~r_mask
    b_mask = mask & (max_c == b) & ~r_mask & ~g_mask

    h[r_mask] = (60 * ((g[r_mask] - b[r_mask]) / (diff[r_mask] + 1e-10)) % 360)
    h[g_mask] = (60 * ((b[g_mask] - r[g_mask]) / (diff[g_mask] + 1e-10)) + 120) % 360
    h[b_mask] = (60 * ((r[b_mask] - g[b_mask]) / (diff[b_mask] + 1e-10)) + 240) % 360

    return h, s, l


def hsl_to_rgb(h: np.ndarray, s: np.ndarray, l: np.ndarray) -> np.ndarray:
    """HSL → RGB"""
    c = (1 - np.abs(2 * l - 1)) * s
    h_prime = h / 60.0
    x = c * (1 - np.abs(h_prime % 2 - 1))
    m = l - c / 2

    r = np.zeros_like(h)
    g = np.zeros_like(h)
    b = np.zeros_like(h)

    for i in range(6):
        mask = (h_prime >= i) & (h_prime < i + 1)
        if i == 0:
            r[mask], g[mask], b[mask] = c[mask], x[mask], 0
        elif i == 1:
            r[mask], g[mask], b[mask] = x[mask], c[mask], 0
        elif i == 2:
            r[mask], g[mask], b[mask] = 0, c[mask], x[mask]
        elif i == 3:
            r[mask], g[mask], b[mask] = 0, x[mask], c[mask]
        elif i == 4:
            r[mask], g[mask], b[mask] = x[mask], 0, c[mask]
        elif i == 5:
            r[mask], g[mask], b[mask] = c[mask], 0, x[mask]

    rgb = np.stack([r + m, g + m, b + m], axis=2)
    return np.clip(rgb, 0, 1)


# HSL 通道色相范围映射
HSL_CHANNEL_RANGES = {
    'red':     (345, 15),    # 345-360 + 0-15
    'orange':  (15, 45),
    'yellow':  (45, 75),
    'green':   (75, 165),
    'cyan':    (165, 195),
    'blue':    (195, 255),
    'purple':  (255, 285),
    'magenta': (285, 345),
}


def apply_hsl(img: np.ndarray, hsl_adjustments: list) -> np.ndarray:
    """HSL 分通道调整"""
    if not hsl_adjustments:
        return img

    h, s, l = rgb_to_hsl(img)

    for adj in hsl_adjustments:
        channel = adj.get('channel', '').lower()
        hue_shift = adj.get('hue', 0) / 360.0 * 360  # 直接度数
        sat_shift = adj.get('saturation', 0) / 30.0 * 0.3  # 归一化
        lum_shift = adj.get('luminance', 0) / 30.0 * 0.15  # 归一化

        if channel not in HSL_CHANNEL_RANGES:
            continue

        low, high = HSL_CHANNEL_RANGES[channel]

        # 创建通道掩码
        if low > high:  # 跨 360° 的情况（如 red）
            mask = (h >= low) | (h < high)
        else:
            mask = (h >= low) & (h < high)

        # 羽化边缘
        if mask.any():
            h[mask] = (h[mask] + hue_shift) % 360
            s[mask] = np.clip(s[mask] + sat_shift, 0, 1)
            l[mask] = np.clip(l[mask] + lum_shift, 0, 1)

    return hsl_to_rgb(h, s, l)


# ─────────────────────────────────────────────
# Step 8: 全局饱和度
# ─────────────────────────────────────────────

def apply_saturation(img: np.ndarray, saturation: float) -> np.ndarray:
    """全局饱和度调整"""
    if abs(saturation - 1.0) < 0.001:
        return img
    gray = 0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2]
    gray = gray[:, :, np.newaxis]
    return np.clip(gray + (img - gray) * saturation, 0, 1)


# ─────────────────────────────────────────────
# Step 9: 色彩分级
# ─────────────────────────────────────────────

def apply_color_grading(img: np.ndarray, cg: dict) -> np.ndarray:
    """色彩分级：阴影和高光分别着色"""
    if not cg:
        return img

    luminance = 0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2]
    result = img.copy()

    def hue_to_rgb(hue_deg):
        """色相度数转 RGB 方向"""
        h_rad = np.radians(hue_deg)
        return np.array([
            np.cos(h_rad) * 0.5 + 0.5,
            np.cos(h_rad - 2.094) * 0.5 + 0.5,  # -120°
            np.cos(h_rad + 2.094) * 0.5 + 0.5,   # +120°
        ])

    # 阴影着色
    shadows_sat = cg.get('shadows_saturation', 0) / 15.0 * 0.08
    if shadows_sat > 0.001:
        shadows_hue = cg.get('shadows_hue', 0)
        shadow_mask = np.clip(1.0 - luminance * 2, 0, 1)
        color = hue_to_rgb(shadows_hue)
        for c in range(3):
            result[:, :, c] = np.clip(
                result[:, :, c] + (color[c] - 0.5) * shadows_sat * shadow_mask * 2,
                0, 1
            )

    # 高光着色
    highlights_sat = cg.get('highlights_saturation', 0) / 15.0 * 0.08
    if highlights_sat > 0.001:
        highlights_hue = cg.get('highlights_hue', 0)
        highlight_mask = np.clip(luminance * 2 - 1, 0, 1)
        color = hue_to_rgb(highlights_hue)
        for c in range(3):
            result[:, :, c] = np.clip(
                result[:, :, c] + (color[c] - 0.5) * highlights_sat * highlight_mask * 2,
                0, 1
            )

    return result


# ─────────────────────────────────────────────
# Step 10: 暗角
# ─────────────────────────────────────────────

def apply_vignette(img: np.ndarray, strength: float) -> np.ndarray:
    """暗角效果"""
    if strength < 0.001:
        return img

    h, w = img.shape[:2]
    Y, X = np.ogrid[:h, :w]
    cx, cy = w / 2, h / 2
    # 归一化距离
    dist = np.sqrt((X - cx) ** 2 + (Y - cy) ** 2) / np.sqrt(cx ** 2 + cy ** 2)
    # 平滑衰减
    vignette = 1.0 - strength * (dist ** 2)
    vignette = np.clip(vignette, 0, 1)[:, :, np.newaxis]

    return np.clip(img * vignette, 0, 1)


# ─────────────────────────────────────────────
# Step 11: 锐化
# ─────────────────────────────────────────────

def apply_sharpen(img: np.ndarray, amount: float) -> np.ndarray:
    """锐化（UnsharpMask）"""
    from PIL import Image, ImageFilter

    # numpy → PIL
    pil_img = Image.fromarray((img * 255).astype(np.uint8))
    # UnsharpMask: radius=2, percent=amount*2, threshold=3
    pil_img = pil_img.filter(ImageFilter.UnsharpMask(
        radius=2,
        percent=int(amount * 2.5),
        threshold=3
    ))
    return np.array(pil_img, dtype=np.float32) / 255.0


# ─────────────────────────────────────────────
# Step 12: 降噪
# ─────────────────────────────────────────────

def apply_denoise(img: np.ndarray, strength: float) -> np.ndarray:
    """降噪（高斯模糊 + 边缘保护混合）"""
    if strength < 0.5:
        return img

    from PIL import Image, ImageFilter

    pil_img = Image.fromarray((img * 255).astype(np.uint8))

    # 高斯模糊
    sigma = strength * 0.3
    blurred = pil_img.filter(ImageFilter.GaussianBlur(radius=sigma))
    blurred_arr = np.array(blurred, dtype=np.float32) / 255.0

    # 边缘保护：用亮度梯度作为 mask，边缘处保留原图
    gray = 0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2]
    # Sobel 近似
    gy = np.abs(np.diff(gray, axis=0, prepend=gray[:1, :]))
    gx = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
    edge = np.clip((gx + gy) * 10, 0, 1)[:, :, np.newaxis]

    # 混合：边缘处保留原图，平坦处用模糊
    return np.clip(img * edge + blurred_arr * (1 - edge), 0, 1)


# ─────────────────────────────────────────────
# Step 13: 胶片颗粒
# ─────────────────────────────────────────────

def apply_film_grain(img: np.ndarray, strength: float) -> np.ndarray:
    """胶片颗粒效果"""
    if strength < 0.001:
        return img

    h, w = img.shape[:2]
    noise = np.random.normal(0, strength, (h, w, 1)).astype(np.float32)
    # 颗粒偏向在中间调更明显
    luminance = (0.2126 * img[:, :, 0] + 0.7152 * img[:, :, 1] + 0.0722 * img[:, :, 2])
    mid_mask = (1.0 - np.abs(luminance - 0.5) * 2)[:, :, np.newaxis]

    return np.clip(img + noise * mid_mask, 0, 1)


# ─────────────────────────────────────────────
# 主处理流程
# ─────────────────────────────────────────────

def grade_single_photo(src_path: Path, dst_path: Path, params: dict, output_size: int = 3000, quality: int = 95) -> dict:
    """对单张照片执行 13 步调色"""
    from PIL import Image

    info = {'file': src_path.name, 'status': 'ok'}

    try:
        t0 = time.time()

        # 安全校验参数
        params = validate_params(params)

        # Step 1: 读取
        img = load_image(src_path)
        info['original_size'] = list(img.shape[:2])

        # Step 2: 曝光
        img = apply_exposure(img, params.get('exposure', 0))

        # Step 3: 白平衡
        img = apply_white_balance(img, params.get('white_balance_shift', 0))

        # Step 4: 色调映射
        img = apply_tone_mapping(img, params.get('tone_mapping', 'none'))

        # Step 5: 对比度
        img = apply_contrast(img, params.get('contrast', 1.0))

        # Step 6: 色调曲线
        tc = params.get('tone_curve', {})
        img = apply_tone_curve(img, tc.get('shadows', 0), tc.get('highlights', 0))

        # Step 7: HSL
        img = apply_hsl(img, params.get('hsl', []))

        # Step 8: 饱和度
        img = apply_saturation(img, params.get('saturation', 1.0))

        # Step 9: 色彩分级
        img = apply_color_grading(img, params.get('color_grading', {}))

        # Step 10: 暗角
        img = apply_vignette(img, params.get('vignette', 0))

        # Step 11: 锐化
        img = apply_sharpen(img, params.get('sharpen', 20))

        # Step 12: 降噪
        img = apply_denoise(img, params.get('denoise', 0))

        # Step 13: 胶片颗粒
        img = apply_film_grain(img, params.get('film_grain', 0))

        # 输出
        pil_img = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))

        # 自动旋转
        try:
            from PIL import ImageOps
            # 如果原图有 EXIF，保留旋转信息
            src_pil = Image.open(src_path)
            src_pil = ImageOps.exif_transpose(src_pil)
        except Exception:
            pass

        # 等比缩放到输出尺寸
        w, h = pil_img.size
        if max(w, h) > output_size:
            if w > h:
                new_w = output_size
                new_h = int(h * output_size / w)
            else:
                new_h = output_size
                new_w = int(w * output_size / h)
            pil_img = pil_img.resize((new_w, new_h), Image.LANCZOS)

        pil_img.save(dst_path, 'JPEG', quality=quality, optimize=True)

        info['output_size'] = list(pil_img.size)
        info['elapsed_seconds'] = round(time.time() - t0, 2)

    except Exception as e:
        info['status'] = 'error'
        info['error'] = str(e)
        import traceback
        traceback.print_exc(file=sys.stderr)

    return info


def main():
    parser = argparse.ArgumentParser(description='PhotoFlow 13步调色引擎')
    parser.add_argument('--params', '-p', required=True, help='调色参数 JSON 文件路径')
    parser.add_argument('--input', '-i', required=True, help='源文件目录')
    parser.add_argument('--output', '-o', required=True, help='成品输出目录')
    parser.add_argument('--size', type=int, default=3000, help='输出长边最大尺寸（默认3000）')
    parser.add_argument('--quality', type=int, default=95, help='JPEG 质量（默认95）')
    args = parser.parse_args()

    input_dir = Path(args.input).expanduser().resolve()
    output_dir = ensure_dir(Path(args.output).expanduser().resolve())
    params_path = Path(args.params).expanduser().resolve()

    # 读取参数
    with open(params_path, 'r', encoding='utf-8') as f:
        params_data = json.load(f)

    photos = params_data.get('photos', [])
    if not photos:
        print("ERROR: grading_params.json 中没有 photos 数组", file=sys.stderr)
        sys.exit(1)

    print(f"开始调色：{len(photos)} 张照片", file=sys.stderr)
    start_time = time.time()

    results = []
    for i, photo in enumerate(photos):
        filename = photo['file']
        photo_params = photo.get('params', {})

        # 找源文件（支持软链接目录）
        src = input_dir / filename
        if not src.exists():
            # 尝试在子目录中找
            found = list(input_dir.rglob(filename))
            if found:
                src = found[0]
            else:
                print(f"  ⚠ 找不到文件: {filename}，跳过", file=sys.stderr)
                results.append({'file': filename, 'status': 'not_found'})
                continue

        dst = output_dir / (src.stem + '.jpg')
        print(f"  [{i+1}/{len(photos)}] {filename}...", file=sys.stderr, end=' ')

        info = grade_single_photo(src, dst, photo_params, args.size, args.quality)
        results.append(info)

        if info['status'] == 'ok':
            print(f"✓ ({info['elapsed_seconds']}s)", file=sys.stderr)
        else:
            print(f"✗ {info.get('error', '')}", file=sys.stderr)

    elapsed = time.time() - start_time
    success = sum(1 for r in results if r['status'] == 'ok')

    summary = {
        'total': len(photos),
        'success': success,
        'errors': len(photos) - success,
        'elapsed_seconds': round(elapsed, 1),
        'output_dir': str(output_dir),
        'results': results,
    }

    print(json.dumps({k: v for k, v in summary.items() if k != 'results'}, ensure_ascii=False, indent=2))
    print(f"\n✅ 调色完成：{success}/{len(photos)} 成功，总耗时 {elapsed:.1f}s", file=sys.stderr)


if __name__ == '__main__':
    main()
