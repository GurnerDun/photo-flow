#!/usr/bin/env python3
"""
PhotoFlow — EXIF 日期筛选
读取照片 EXIF 拍摄日期，筛选指定日期的照片，创建软链接到 session 目录。
"""

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from utils import scan_images, ensure_dir, ALL_IMAGE_EXTENSIONS


def get_capture_date(filepath: Path) -> str | None:
    """获取照片的拍摄日期（YYYY-MM-DD 格式）"""
    # 优先使用 exifread
    try:
        import exifread
        with open(filepath, 'rb') as f:
            tags = exifread.process_file(f, stop_tag='EXIF DateTimeOriginal', details=False)
        dt_tag = tags.get('EXIF DateTimeOriginal') or tags.get('Image DateTime')
        if dt_tag:
            dt_str = str(dt_tag)
            # 格式: "2026:03:15 14:30:22"
            dt = datetime.strptime(dt_str, '%Y:%m:%d %H:%M:%S')
            return dt.strftime('%Y-%m-%d')
    except Exception:
        pass

    # PIL 兜底
    try:
        from PIL import Image
        from PIL.ExifTags import Base as ExifBase
        img = Image.open(filepath)
        exif = img.getexif()
        if exif:
            dt_str = exif.get(ExifBase.DateTimeOriginal) or exif.get(ExifBase.DateTime)
            if dt_str:
                dt = datetime.strptime(dt_str, '%Y:%m:%d %H:%M:%S')
                return dt.strftime('%Y-%m-%d')
    except Exception:
        pass

    # RAW 文件用 rawpy 提取
    try:
        if filepath.suffix.lower() in ('.nef', '.cr2', '.cr3', '.arw', '.dng'):
            import rawpy
            with rawpy.imread(str(filepath)) as raw:
                # rawpy 不直接提供日期，跳过
                pass
    except Exception:
        pass

    # 最后用文件修改日期
    try:
        mtime = os.path.getmtime(filepath)
        return datetime.fromtimestamp(mtime).strftime('%Y-%m-%d')
    except Exception:
        return None


def main():
    parser = argparse.ArgumentParser(description='PhotoFlow 日期筛选')
    parser.add_argument('--input', '-i', required=True, help='照片源目录')
    parser.add_argument('--output', '-o', required=True, help='筛选结果输出目录（创建软链接）')
    parser.add_argument('--date', '-d', required=True, help='目标日期（格式: YYYY-MM-DD 或 MM-DD 或 M/D）')
    parser.add_argument('--copy', action='store_true', help='复制文件而非创建软链接')
    parser.add_argument('--report', help='报告输出路径（JSON）')
    args = parser.parse_args()

    input_dir = Path(args.input).expanduser().resolve()
    output_dir = ensure_dir(Path(args.output).expanduser().resolve())

    # 解析日期
    target_date = args.date.strip()
    # 支持多种格式
    for fmt in ['%Y-%m-%d', '%m-%d', '%m/%d', '%Y/%m/%d']:
        try:
            dt = datetime.strptime(target_date, fmt)
            if dt.year < 2000:
                dt = dt.replace(year=datetime.now().year)
            target_date = dt.strftime('%Y-%m-%d')
            break
        except ValueError:
            continue

    print(f"目标日期: {target_date}", file=sys.stderr)

    # 扫描
    images = scan_images(input_dir)
    print(f"扫描到 {len(images)} 个文件，正在读取 EXIF 日期...", file=sys.stderr)

    matched = []
    unmatched = []
    no_date = []

    for i, img in enumerate(images):
        date = get_capture_date(img)
        if date is None:
            no_date.append(img.name)
        elif date == target_date:
            matched.append(img)
        else:
            unmatched.append({'file': img.name, 'date': date})

        if (i + 1) % 50 == 0:
            print(f"  已扫描 {i + 1}/{len(images)}...", file=sys.stderr)

    print(f"\n匹配 {target_date}: {len(matched)} 张", file=sys.stderr)
    print(f"其他日期: {len(unmatched)} 张", file=sys.stderr)
    print(f"无日期信息: {len(no_date)} 张", file=sys.stderr)

    # 创建软链接或复制
    for img in matched:
        dst = output_dir / img.name
        if args.copy:
            import shutil
            shutil.copy2(img, dst)
        else:
            if dst.exists() or dst.is_symlink():
                dst.unlink()
            dst.symlink_to(img)

    # 统计格式分布
    format_counts = {}
    for img in matched:
        ext = img.suffix.lower()
        format_counts[ext] = format_counts.get(ext, 0) + 1

    report = {
        'target_date': target_date,
        'total_scanned': len(images),
        'matched': len(matched),
        'format_distribution': format_counts,
        'other_dates': len(unmatched),
        'no_date': len(no_date),
        'output_dir': str(output_dir),
        'mode': 'copy' if args.copy else 'symlink',
    }

    if args.report:
        report_path = Path(args.report).expanduser()
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
