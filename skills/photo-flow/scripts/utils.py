#!/usr/bin/env python3
"""
PhotoFlow — 公共工具函数
"""

import os
import sys
from pathlib import Path
from datetime import datetime

# 支持的图片格式
RAW_EXTENSIONS = {'.nef', '.cr2', '.cr3', '.arw', '.dng'}
JPEG_EXTENSIONS = {'.jpg', '.jpeg'}
HEIC_EXTENSIONS = {'.heic', '.heif'}
PNG_EXTENSIONS = {'.png'}

ALL_IMAGE_EXTENSIONS = RAW_EXTENSIONS | JPEG_EXTENSIONS | HEIC_EXTENSIONS | PNG_EXTENSIONS


def scan_images(input_dir: Path, extensions: set = None) -> list[Path]:
    """扫描目录中的图片文件，按文件名排序"""
    if extensions is None:
        extensions = ALL_IMAGE_EXTENSIONS
    images = []
    for f in sorted(input_dir.iterdir()):
        if f.is_file() and f.suffix.lower() in extensions:
            images.append(f)
    return images


def is_raw(path: Path) -> bool:
    return path.suffix.lower() in RAW_EXTENSIONS


def is_heic(path: Path) -> bool:
    return path.suffix.lower() in HEIC_EXTENSIONS


def is_jpeg(path: Path) -> bool:
    return path.suffix.lower() in JPEG_EXTENSIONS


def is_png(path: Path) -> bool:
    return path.suffix.lower() in PNG_EXTENSIONS


def create_session_dir(output_base: Path) -> Path:
    """创建时间戳命名的 session 目录"""
    timestamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    session_dir = output_base / timestamp
    session_dir.mkdir(parents=True, exist_ok=True)
    return session_dir


def ensure_dir(path: Path) -> Path:
    """确保目录存在"""
    path.mkdir(parents=True, exist_ok=True)
    return path


def format_size(size_bytes: int) -> str:
    """格式化文件大小"""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    elif size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    else:
        return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"


def safe_clamp(value: float, min_val: float, max_val: float, param_name: str = '') -> float:
    """安全 clamp 参数到范围内，超出时输出 warning"""
    if value < min_val:
        if param_name:
            print(f"WARNING: {param_name}={value} 低于安全下限 {min_val}，已 clamp", file=sys.stderr)
        return min_val
    elif value > max_val:
        if param_name:
            print(f"WARNING: {param_name}={value} 超过安全上限 {max_val}，已 clamp", file=sys.stderr)
        return max_val
    return value


# 安全范围定义
SAFE_RANGES = {
    'exposure': (-0.3, 0.3),
    'white_balance_shift': (-500, 500),
    'contrast': (0.8, 1.3),
    'tone_curve.shadows': (0, 30),
    'tone_curve.highlights': (-30, 0),
    'saturation': (0.0, 1.3),  # 0.0 允许黑白
    'color_grading.shadows_saturation': (0, 15),
    'color_grading.highlights_saturation': (0, 15),
    'color_grading.shadows_hue': (0, 360),
    'color_grading.highlights_hue': (0, 360),
    'vignette': (0, 0.4),
    'sharpen': (10, 40),
    'denoise': (0, 15),
    'film_grain': (0, 0.08),
}


def validate_params(params: dict) -> dict:
    """校验并 clamp 所有调色参数到安全范围"""
    validated = dict(params)

    for key in ['exposure', 'white_balance_shift', 'contrast', 'saturation', 'vignette', 'sharpen', 'denoise', 'film_grain']:
        if key in validated:
            min_v, max_v = SAFE_RANGES[key]
            validated[key] = safe_clamp(validated[key], min_v, max_v, key)

    if 'tone_curve' in validated:
        tc = validated['tone_curve']
        if 'shadows' in tc:
            tc['shadows'] = safe_clamp(tc['shadows'], *SAFE_RANGES['tone_curve.shadows'], 'tone_curve.shadows')
        if 'highlights' in tc:
            tc['highlights'] = safe_clamp(tc['highlights'], *SAFE_RANGES['tone_curve.highlights'], 'tone_curve.highlights')

    if 'color_grading' in validated:
        cg = validated['color_grading']
        for sub_key in ['shadows_saturation', 'highlights_saturation', 'shadows_hue', 'highlights_hue']:
            if sub_key in cg:
                full_key = f'color_grading.{sub_key}'
                cg[sub_key] = safe_clamp(cg[sub_key], *SAFE_RANGES[full_key], full_key)

    return validated
