#!/usr/bin/env python3
"""
PhotoFlow — 缩略图生成
将 RAW/JPG/HEIC/PNG 转为 1200px JPG 预览图，让 AI 能"看到"照片。
"""

import argparse
import json
import sys
import time
from pathlib import Path

# 将 scripts 目录加入 path
sys.path.insert(0, str(Path(__file__).parent))
from utils import scan_images, is_raw, is_heic, ensure_dir, format_size, ALL_IMAGE_EXTENSIONS


def generate_thumbnail(src: Path, dst: Path, max_size: int = 1200, quality: int = 85) -> dict:
    """为单张照片生成缩略图，返回处理信息"""
    from PIL import Image

    info = {
        'source': src.name,
        'format': src.suffix.lower(),
        'status': 'ok',
    }

    try:
        img = None

        # RAW 文件处理
        if is_raw(src):
            try:
                import rawpy
                with rawpy.imread(str(src)) as raw:
                    # 先尝试提取内嵌缩略图（快）
                    try:
                        thumb = raw.extract_thumb()
                        if thumb.format == rawpy.ThumbFormat.JPEG:
                            from io import BytesIO
                            img = Image.open(BytesIO(thumb.data))
                        else:
                            import numpy as np
                            img = Image.fromarray(thumb.data)
                    except rawpy.LibRawError:
                        # 没有内嵌缩略图，做半分辨率解码
                        rgb = raw.postprocess(
                            half_size=True,
                            use_camera_wb=True,
                            no_auto_bright=False,
                        )
                        import numpy as np
                        img = Image.fromarray(rgb)
                        info['note'] = 'half_size_decode'
            except ImportError:
                info['status'] = 'skip'
                info['error'] = '需要安装 rawpy: pip install rawpy'
                return info
            except Exception as e:
                info['status'] = 'error'
                info['error'] = str(e)
                return info

        # HEIC 文件处理
        elif is_heic(src):
            try:
                import pillow_heif
                pillow_heif.register_heif_opener()
                img = Image.open(src)
            except ImportError:
                info['status'] = 'skip'
                info['error'] = '需要安装 pillow-heif: pip install pillow-heif'
                return info

        # JPG/PNG 直接读取
        else:
            img = Image.open(src)

        if img is None:
            info['status'] = 'error'
            info['error'] = '无法读取图片'
            return info

        # 保存原始尺寸
        info['original_size'] = list(img.size)

        # 转换色彩空间
        if img.mode in ('RGBA', 'LA', 'P'):
            img = img.convert('RGB')
        elif img.mode != 'RGB':
            img = img.convert('RGB')

        # 等比缩放到 max_size
        w, h = img.size
        if max(w, h) > max_size:
            if w > h:
                new_w = max_size
                new_h = int(h * max_size / w)
            else:
                new_h = max_size
                new_w = int(w * max_size / h)
            img = img.resize((new_w, new_h), Image.LANCZOS)

        info['thumbnail_size'] = list(img.size)

        # 自动旋转（根据 EXIF）
        try:
            from PIL import ImageOps
            img = ImageOps.exif_transpose(img)
        except Exception:
            pass

        # 保存
        img.save(dst, 'JPEG', quality=quality, optimize=True)
        info['output'] = dst.name
        info['output_bytes'] = dst.stat().st_size

    except Exception as e:
        info['status'] = 'error'
        info['error'] = str(e)

    return info


def main():
    parser = argparse.ArgumentParser(description='PhotoFlow 缩略图生成')
    parser.add_argument('--input', '-i', required=True, help='照片源目录')
    parser.add_argument('--output', '-o', required=True, help='缩略图输出目录')
    parser.add_argument('--size', type=int, default=1200, help='最大边长（默认1200）')
    parser.add_argument('--quality', type=int, default=85, help='JPEG 质量（默认85）')
    parser.add_argument('--report', help='处理报告输出路径（JSON）')
    args = parser.parse_args()

    input_dir = Path(args.input).expanduser().resolve()
    output_dir = ensure_dir(Path(args.output).expanduser().resolve())

    if not input_dir.is_dir():
        print(f"ERROR: 目录不存在: {input_dir}", file=sys.stderr)
        sys.exit(1)

    # 扫描图片（如果输入是 selected/ 目录有软链接，follow 它们）
    images = []
    for f in sorted(input_dir.iterdir()):
        real_path = f.resolve() if f.is_symlink() else f
        if real_path.is_file() and real_path.suffix.lower() in ALL_IMAGE_EXTENSIONS:
            images.append(f)

    if not images:
        images = scan_images(input_dir)

    print(f"找到 {len(images)} 个图片文件，开始生成缩略图...", file=sys.stderr)

    start_time = time.time()
    results = []
    success = 0
    errors = 0

    for i, img_path in enumerate(images):
        # 输出文件名统一为 .jpg
        dst_name = img_path.stem + '.jpg'
        dst_path = output_dir / dst_name

        info = generate_thumbnail(img_path, dst_path, args.size, args.quality)
        results.append(info)

        if info['status'] == 'ok':
            success += 1
        else:
            errors += 1
            print(f"  ⚠ {img_path.name}: {info.get('error', info['status'])}", file=sys.stderr)

        # 进度显示
        if (i + 1) % 20 == 0 or i == len(images) - 1:
            elapsed = time.time() - start_time
            print(f"  进度: {i + 1}/{len(images)}（{elapsed:.1f}s）", file=sys.stderr)

    elapsed = time.time() - start_time

    # 汇总
    summary = {
        'total': len(images),
        'success': success,
        'errors': errors,
        'elapsed_seconds': round(elapsed, 1),
        'output_dir': str(output_dir),
        'max_size': args.size,
        'details': results,
    }

    if args.report:
        report_path = Path(args.report).expanduser()
        report_path.parent.mkdir(parents=True, exist_ok=True)
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)

    # 输出简洁摘要到 stdout
    print(json.dumps({
        'total': summary['total'],
        'success': summary['success'],
        'errors': summary['errors'],
        'elapsed_seconds': summary['elapsed_seconds'],
        'output_dir': summary['output_dir'],
    }, ensure_ascii=False, indent=2))

    print(f"\n✅ 缩略图生成完成：{success} 成功，{errors} 失败，耗时 {elapsed:.1f}s", file=sys.stderr)


if __name__ == '__main__':
    main()
