#!/usr/bin/env python3
"""
PhotoFlow — 九宫格排版预览
将调色成品按朋友圈九宫格排版拼接成一张预览大图。
"""

import argparse
import json
import sys
from pathlib import Path

from PIL import Image

# 将 scripts 目录加入 path
sys.path.insert(0, str(Path(__file__).parent))
from utils import ensure_dir


def create_grid_layout(
    image_paths: list[Path],
    output_path: Path,
    cols: int = 3,
    cell_size: int = 1000,
    gap: int = 6,
    bg_color: tuple = (255, 255, 255),
    quality: int = 95,
) -> dict:
    """创建网格排版预览图

    Args:
        image_paths: 图片路径列表
        output_path: 输出路径
        cols: 列数（默认3）
        cell_size: 每个格子的边长（像素）
        gap: 格子间距（像素）
        bg_color: 背景色
        quality: JPEG 质量

    Returns:
        处理信息字典
    """
    n = len(image_paths)
    rows = (n + cols - 1) // cols  # 向上取整

    # 计算画布尺寸
    canvas_w = cols * cell_size + (cols + 1) * gap
    canvas_h = rows * cell_size + (rows + 1) * gap

    canvas = Image.new('RGB', (canvas_w, canvas_h), bg_color)

    placed = []
    for idx, img_path in enumerate(image_paths):
        row = idx // cols
        col = idx % cols

        try:
            img = Image.open(img_path).convert('RGB')

            # 居中裁剪为正方形
            w, h = img.size
            if w != h:
                side = min(w, h)
                left = (w - side) // 2
                top = (h - side) // 2
                img = img.crop((left, top, left + side, top + side))

            # 缩放到 cell_size
            img = img.resize((cell_size, cell_size), Image.LANCZOS)

            # 计算位置
            x = gap + col * (cell_size + gap)
            y = gap + row * (cell_size + gap)

            canvas.paste(img, (x, y))
            placed.append({
                'position': [row, col],
                'file': img_path.name,
                'status': 'ok'
            })

        except Exception as e:
            placed.append({
                'position': [row, col],
                'file': img_path.name,
                'status': 'error',
                'error': str(e)
            })

    # 保存
    canvas.save(output_path, 'JPEG', quality=quality, optimize=True)

    return {
        'output': str(output_path),
        'grid': f'{rows}x{cols}',
        'canvas_size': [canvas_w, canvas_h],
        'cell_size': cell_size,
        'photos_placed': len([p for p in placed if p['status'] == 'ok']),
        'total': n,
        'details': placed,
    }


def main():
    parser = argparse.ArgumentParser(description='PhotoFlow 九宫格排版预览')
    parser.add_argument('--input', '-i', required=True, help='调色成品目录')
    parser.add_argument('--output', '-o', required=True, help='预览图输出路径')
    parser.add_argument('--cols', type=int, default=3, help='列数（默认3）')
    parser.add_argument('--cell-size', type=int, default=1000, help='每格边长（默认1000）')
    parser.add_argument('--gap', type=int, default=6, help='间距（默认6）')
    parser.add_argument('--bg', default='white', help='背景色（默认 white）')
    parser.add_argument('--order', help='排列顺序 JSON 文件（可选，按文件名列表指定顺序）')
    args = parser.parse_args()

    input_dir = Path(args.input).expanduser().resolve()
    output_path = Path(args.output).expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if not input_dir.is_dir():
        print(f"ERROR: 目录不存在: {input_dir}", file=sys.stderr)
        sys.exit(1)

    # 获取图片列表
    if args.order:
        # 按指定顺序
        with open(args.order, 'r') as f:
            order = json.load(f)
        image_paths = [input_dir / name for name in order if (input_dir / name).exists()]
    else:
        # 按文件名排序
        image_paths = sorted(
            [f for f in input_dir.iterdir() if f.suffix.lower() in ('.jpg', '.jpeg', '.png')],
            key=lambda x: x.name
        )

    if not image_paths:
        print("ERROR: 没有找到图片文件", file=sys.stderr)
        sys.exit(1)

    print(f"排版 {len(image_paths)} 张照片 → {args.cols} 列网格", file=sys.stderr)

    # 解析背景色
    bg_map = {
        'white': (255, 255, 255),
        'black': (0, 0, 0),
        'gray': (128, 128, 128),
        'darkgray': (40, 40, 40),
    }
    bg_color = bg_map.get(args.bg.lower(), (255, 255, 255))

    result = create_grid_layout(
        image_paths=image_paths,
        output_path=output_path,
        cols=args.cols,
        cell_size=args.cell_size,
        gap=args.gap,
        bg_color=bg_color,
    )

    print(json.dumps({k: v for k, v in result.items() if k != 'details'}, ensure_ascii=False, indent=2))
    print(f"\n✅ 排版预览已生成: {output_path}", file=sys.stderr)


if __name__ == '__main__':
    main()
