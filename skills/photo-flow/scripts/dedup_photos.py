#!/usr/bin/env python3
"""
PhotoFlow — 照片去重模块
两层去重策略：
  1. 文件名规则去重：识别 (1)、副本、copy 等命名模式
  2. 内容哈希去重：pHash 感知哈希识别内容相同但文件名不同的照片

安全机制：
  - dry-run 模式默认只输出报告
  - 执行模式使用 macOS 废纸篓（可恢复）
"""

import argparse
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

# 支持的图片格式
IMAGE_EXTENSIONS = {
    '.nef', '.cr2', '.cr3', '.arw', '.dng',  # RAW
    '.jpg', '.jpeg',                            # JPEG
    '.heic', '.heif',                           # HEIC
    '.png',                                      # PNG (DJI etc.)
}

# 文件名重复模式
DUPLICATE_PATTERNS = [
    # name (1).ext, name (2).ext
    (r'^(.+?)\s*\((\d+)\)(\.\w+)$', 'bracket_number'),
    # name 副本.ext, name 副本 2.ext
    (r'^(.+?)\s*副本\s*\d*(\.\w+)$', 'chinese_copy'),
    # name copy.ext, name copy 2.ext
    (r'^(.+?)\s+copy\s*\d*(\.\w+)$', 'english_copy'),
    # name - 副本.ext
    (r'^(.+?)\s*-\s*副本\s*\d*(\.\w+)$', 'dash_copy'),
    # name_copy.ext
    (r'^(.+?)[_-]copy\s*\d*(\.\w+)$', 'underscore_copy'),
]

# macOS 编号模式需要特殊处理（name 2.ext 只在 name.ext 存在时才算重复）
MACOS_NUMBER_PATTERN = re.compile(r'^(.+?)\s+(\d+)(\.\w+)$')


def scan_images(input_dir: Path) -> list[Path]:
    """扫描目录中的所有图片文件"""
    images = []
    for f in sorted(input_dir.iterdir()):
        if f.is_file() and f.suffix.lower() in IMAGE_EXTENSIONS:
            images.append(f)
    return images


def find_filename_duplicates(images: list[Path]) -> list[dict]:
    """第一层：文件名规则去重"""
    # 建立文件名索引
    name_index = {img.name: img for img in images}
    stem_index = defaultdict(list)
    for img in images:
        stem_index[img.stem.lower()].append(img)

    duplicates = []
    seen = set()

    for img in images:
        if img.name in seen:
            continue

        filename = img.name

        # 检查各种重复模式
        for pattern_str, reason in DUPLICATE_PATTERNS:
            pattern = re.compile(pattern_str, re.IGNORECASE)
            m = pattern.match(filename)
            if m:
                # 提取原始文件名
                groups = m.groups()
                if reason == 'bracket_number':
                    original_name = groups[0] + groups[2]  # name + .ext
                else:
                    original_name = groups[0] + groups[-1]  # name + .ext

                # 检查原版是否存在
                if original_name in name_index and original_name != filename:
                    duplicates.append({
                        'keep': str(name_index[original_name]),
                        'remove': str(img),
                        'remove_name': filename,
                        'reason': reason,
                        'size_bytes': img.stat().st_size,
                    })
                    seen.add(filename)
                break

        # macOS 自动编号模式: "name 2.ext"
        if filename not in seen:
            m = MACOS_NUMBER_PATTERN.match(filename)
            if m:
                original_name = m.group(1) + m.group(3)
                if original_name in name_index and original_name != filename:
                    duplicates.append({
                        'keep': str(name_index[original_name]),
                        'remove': str(img),
                        'remove_name': filename,
                        'reason': 'macos_number',
                        'size_bytes': img.stat().st_size,
                    })
                    seen.add(filename)

    return duplicates


def compute_phash(image_path: Path, hash_size: int = 16):
    """计算感知哈希（延迟导入，仅在需要时加载）"""
    try:
        from PIL import Image
        import imagehash
    except ImportError:
        print("ERROR: 需要安装 Pillow 和 ImageHash: pip install Pillow ImageHash", file=sys.stderr)
        return None

    try:
        # 对于 HEIC 文件，尝试加载 pillow-heif
        if image_path.suffix.lower() in ('.heic', '.heif'):
            try:
                import pillow_heif
                pillow_heif.register_heif_opener()
            except ImportError:
                print(f"WARNING: 跳过 HEIC 文件 {image_path.name}（需要 pip install pillow-heif）", file=sys.stderr)
                return None

        # 对于 RAW 文件，需要先提取缩略图
        if image_path.suffix.lower() in ('.nef', '.cr2', '.cr3', '.arw', '.dng'):
            try:
                import rawpy
                with rawpy.imread(str(image_path)) as raw:
                    thumb = raw.extract_thumb()
                    if thumb.format == rawpy.ThumbFormat.JPEG:
                        from io import BytesIO
                        img = Image.open(BytesIO(thumb.data))
                    else:
                        import numpy as np
                        img = Image.fromarray(thumb.data)
            except Exception:
                # rawpy 失败就跳过这个文件
                return None
        else:
            img = Image.open(image_path)

        return imagehash.phash(img, hash_size=hash_size)

    except Exception as e:
        print(f"WARNING: 无法计算 {image_path.name} 的哈希: {e}", file=sys.stderr)
        return None


def find_content_duplicates(images: list[Path], already_removed: set, hash_size: int = 16, max_distance: int = 5) -> list[dict]:
    """第二层：内容哈希去重"""
    # 过滤掉已经被文件名去重标记的文件
    remaining = [img for img in images if str(img) not in already_removed]

    print(f"正在计算 {len(remaining)} 个文件的感知哈希...", file=sys.stderr)

    # 计算所有哈希
    hashes = []
    for i, img in enumerate(remaining):
        h = compute_phash(img, hash_size)
        if h is not None:
            hashes.append((img, h))
        if (i + 1) % 50 == 0:
            print(f"  已处理 {i + 1}/{len(remaining)}...", file=sys.stderr)

    print(f"  成功计算 {len(hashes)} 个哈希", file=sys.stderr)

    # 两两比较找重复
    duplicates = []
    dup_set = set()

    for i in range(len(hashes)):
        if str(hashes[i][0]) in dup_set:
            continue
        group = [hashes[i]]
        for j in range(i + 1, len(hashes)):
            if str(hashes[j][0]) in dup_set:
                continue
            distance = hashes[i][1] - hashes[j][1]
            if distance <= max_distance:
                group.append(hashes[j])
                dup_set.add(str(hashes[j][0]))

        if len(group) > 1:
            # 保留最大的文件（通常是更高质量）或最早的
            group.sort(key=lambda x: (-x[0].stat().st_size, x[0].name))
            keep = group[0][0]
            for _, (remove, _) in enumerate(group[1:]):
                duplicates.append({
                    'keep': str(keep),
                    'remove': str(remove),
                    'remove_name': remove.name,
                    'reason': 'content_phash',
                    'hash_distance': hashes[i][1] - compute_phash(remove, hash_size) if compute_phash(remove, hash_size) else 0,
                    'size_bytes': remove.stat().st_size,
                })

    return duplicates


def move_to_trash(file_path: str) -> bool:
    """使用 macOS 废纸篓安全删除"""
    try:
        # 使用 macOS 原生 trash 方式
        result = subprocess.run(
            ['osascript', '-e', f'tell application "Finder" to delete POSIX file "{file_path}"'],
            capture_output=True, text=True, timeout=10
        )
        return result.returncode == 0
    except Exception as e:
        print(f"WARNING: 无法移到废纸篓 {file_path}: {e}", file=sys.stderr)
        return False


def main():
    parser = argparse.ArgumentParser(description='PhotoFlow 照片去重')
    parser.add_argument('--input', '-i', required=True, help='照片源目录')
    parser.add_argument('--output', '-o', help='报告输出路径（JSON）')
    parser.add_argument('--dry-run', action='store_true', default=True, help='仅输出报告，不执行删除（默认）')
    parser.add_argument('--execute', action='store_true', help='执行删除（移到废纸篓）')
    parser.add_argument('--skip-content', action='store_true', help='跳过内容哈希去重（只做文件名去重）')
    parser.add_argument('--hash-distance', type=int, default=5, help='pHash 最大距离（0=完全相同，默认5）')
    args = parser.parse_args()

    if args.execute:
        args.dry_run = False

    input_dir = Path(args.input).expanduser().resolve()
    if not input_dir.is_dir():
        print(f"ERROR: 目录不存在: {input_dir}", file=sys.stderr)
        sys.exit(1)

    # 扫描图片
    images = scan_images(input_dir)
    print(f"扫描到 {len(images)} 个图片文件", file=sys.stderr)

    if not images:
        print("没有找到图片文件", file=sys.stderr)
        sys.exit(0)

    # 第一层：文件名去重
    print("\n=== 第一层：文件名规则去重 ===", file=sys.stderr)
    filename_dups = find_filename_duplicates(images)
    print(f"找到 {len(filename_dups)} 个文件名重复", file=sys.stderr)

    # 第二层：内容去重
    content_dups = []
    if not args.skip_content:
        print("\n=== 第二层：内容哈希去重 ===", file=sys.stderr)
        already_removed = {d['remove'] for d in filename_dups}
        content_dups = find_content_duplicates(images, already_removed, max_distance=args.hash_distance)
        print(f"找到 {len(content_dups)} 个内容重复", file=sys.stderr)

    # 汇总报告
    all_dups = filename_dups + content_dups
    total_size = sum(d['size_bytes'] for d in all_dups)

    report = {
        'scan_time': datetime.now().isoformat(),
        'input_dir': str(input_dir),
        'total_files': len(images),
        'duplicates_found': {
            'by_filename': filename_dups,
            'by_content': content_dups,
        },
        'total_duplicates': len(all_dups),
        'space_saved_mb': round(total_size / (1024 * 1024), 1),
        'files_after_dedup': len(images) - len(all_dups),
        'mode': 'dry-run' if args.dry_run else 'execute',
    }

    # 输出报告
    if args.output:
        output_path = Path(args.output).expanduser()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print(f"\n报告已保存到: {output_path}", file=sys.stderr)

    # 打印摘要到 stdout（供 Agent 读取）
    print(json.dumps(report, ensure_ascii=False, indent=2))

    # 执行删除
    if not args.dry_run and all_dups:
        print(f"\n=== 执行删除（移到废纸篓）===", file=sys.stderr)
        success = 0
        failed = 0
        for d in all_dups:
            if move_to_trash(d['remove']):
                success += 1
                print(f"  ✓ {d['remove_name']}", file=sys.stderr)
            else:
                failed += 1
                print(f"  ✗ {d['remove_name']}（失败）", file=sys.stderr)
        print(f"\n完成：成功 {success}，失败 {failed}", file=sys.stderr)


if __name__ == '__main__':
    main()
