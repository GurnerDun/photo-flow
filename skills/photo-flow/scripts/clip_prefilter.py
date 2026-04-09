#!/usr/bin/env python3
"""
PhotoFlow — CLIP 智能预筛
本地运行 CLIP 模型做三件事：
  1. 美学评分：给每张照片打 1-10 分
  2. 连拍去重：相似度 > 97% 的只保留最高分的
  3. 场景分类：自动标注场景类型

依赖较大（~1.7GB），需要单独安装：
  pip install open-clip-torch torch torchvision
"""

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

# 将 scripts 目录加入 path
sys.path.insert(0, str(Path(__file__).parent))
from utils import ensure_dir

# 场景分类词表
SCENE_CATEGORIES = [
    "landscape with mountains and sky",
    "flower or plant close-up",
    "portrait of a person",
    "street photography in a city",
    "architecture and buildings",
    "food photography",
    "night scene with lights",
    "ocean or lake with water",
    "sunset or sunrise sky",
    "animal or pet",
    "indoor scene",
    "starry night sky",
    "reflection in glass or water",
    "statue or monument",
]

SCENE_LABELS = [
    "风景", "花卉", "人像", "街拍", "建筑",
    "美食", "夜景", "水景", "日落", "动物",
    "室内", "星空", "倒影", "雕塑",
]

# 美学正面/负面描述
AESTHETIC_POSITIVE = [
    "a beautiful, well-composed photograph with great lighting",
    "a stunning professional photograph, sharp focus, vivid colors",
    "an aesthetically pleasing image with excellent composition",
    "a masterpiece of photography, perfect exposure and framing",
]

AESTHETIC_NEGATIVE = [
    "a blurry, poorly exposed photograph",
    "an ugly, badly composed image with poor lighting",
    "a dark, grainy, out of focus photograph",
    "a boring, flat, overexposed snapshot",
]


def load_clip_model(device: str = None):
    """加载 CLIP 模型"""
    try:
        import open_clip
        import torch
    except ImportError:
        print("ERROR: 需要安装 CLIP 依赖:", file=sys.stderr)
        print("  pip install open-clip-torch torch torchvision", file=sys.stderr)
        sys.exit(1)

    if device is None:
        if torch.backends.mps.is_available():
            device = "mps"
        elif torch.cuda.is_available():
            device = "cuda"
        else:
            device = "cpu"

    print(f"加载 CLIP 模型（设备: {device}）...", file=sys.stderr)
    model, _, preprocess = open_clip.create_model_and_transforms(
        'ViT-B-32', pretrained='laion2b_s34b_b79k'
    )
    model = model.to(device)
    model.eval()
    tokenizer = open_clip.get_tokenizer('ViT-B-32')

    return model, preprocess, tokenizer, device


def encode_images(model, preprocess, image_paths: list[Path], device: str, batch_size: int = 32):
    """批量编码图片为 CLIP 特征向量"""
    import torch
    from PIL import Image

    all_features = []
    valid_paths = []

    for i in range(0, len(image_paths), batch_size):
        batch_paths = image_paths[i:i + batch_size]
        batch_tensors = []

        for p in batch_paths:
            try:
                img = Image.open(p).convert('RGB')
                tensor = preprocess(img).unsqueeze(0)
                batch_tensors.append(tensor)
                valid_paths.append(p)
            except Exception as e:
                print(f"  ⚠ 跳过 {p.name}: {e}", file=sys.stderr)

        if batch_tensors:
            batch = torch.cat(batch_tensors).to(device)
            with torch.no_grad():
                features = model.encode_image(batch)
                features = features / features.norm(dim=-1, keepdim=True)
            all_features.append(features.cpu().numpy())

        if (i + batch_size) % 100 < batch_size:
            print(f"  已编码 {min(i + batch_size, len(image_paths))}/{len(image_paths)}", file=sys.stderr)

    if all_features:
        return np.vstack(all_features), valid_paths
    return np.array([]), valid_paths


def encode_texts(model, tokenizer, texts: list[str], device: str):
    """编码文本为 CLIP 特征向量"""
    import torch
    tokens = tokenizer(texts).to(device)
    with torch.no_grad():
        features = model.encode_text(tokens)
        features = features / features.norm(dim=-1, keepdim=True)
    return features.cpu().numpy()


def compute_aesthetic_scores(image_features: np.ndarray, model, tokenizer, device: str) -> np.ndarray:
    """计算美学评分 (1-10)"""
    pos_features = encode_texts(model, tokenizer, AESTHETIC_POSITIVE, device)
    neg_features = encode_texts(model, tokenizer, AESTHETIC_NEGATIVE, device)

    # 计算与正面/负面描述的相似度
    pos_sim = image_features @ pos_features.T  # (N, 4)
    neg_sim = image_features @ neg_features.T  # (N, 4)

    pos_mean = pos_sim.mean(axis=1)
    neg_mean = neg_sim.mean(axis=1)

    # 归一化到 1-10 分
    raw_score = pos_mean - neg_mean  # 通常在 -0.1 ~ 0.2 范围
    # 线性映射
    min_s, max_s = raw_score.min(), raw_score.max()
    if max_s - min_s > 0.001:
        scores = 1 + 9 * (raw_score - min_s) / (max_s - min_s)
    else:
        scores = np.full_like(raw_score, 5.0)

    return np.round(scores, 1)


def find_similar_groups(image_features: np.ndarray, threshold: float = 0.97) -> list[list[int]]:
    """找出相似度超过阈值的组"""
    similarity = image_features @ image_features.T
    n = len(image_features)
    visited = set()
    groups = []

    for i in range(n):
        if i in visited:
            continue
        group = [i]
        for j in range(i + 1, n):
            if j in visited:
                continue
            if similarity[i, j] > threshold:
                group.append(j)
                visited.add(j)
        if len(group) > 1:
            groups.append(group)
            visited.add(i)

    return groups


def classify_scenes(image_features: np.ndarray, model, tokenizer, device: str) -> list[str]:
    """场景分类"""
    scene_features = encode_texts(model, tokenizer, SCENE_CATEGORIES, device)
    similarity = image_features @ scene_features.T  # (N, num_scenes)
    top_indices = similarity.argmax(axis=1)
    return [SCENE_LABELS[idx] for idx in top_indices]


def main():
    parser = argparse.ArgumentParser(description='PhotoFlow CLIP 智能预筛')
    parser.add_argument('--input', '-i', required=True, help='缩略图目录')
    parser.add_argument('--output', '-o', required=True, help='报告输出路径（JSON）')
    parser.add_argument('--top-ratio', type=float, default=0.4, help='保留比例（默认0.4，即保留前40%）')
    parser.add_argument('--similarity-threshold', type=float, default=0.97, help='连拍去重相似度阈值')
    parser.add_argument('--device', help='计算设备（auto/cpu/mps/cuda）')
    parser.add_argument('--batch-size', type=int, default=32, help='批大小')
    args = parser.parse_args()

    input_dir = Path(args.input).expanduser().resolve()
    output_path = Path(args.output).expanduser().resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if not input_dir.is_dir():
        print(f"ERROR: 目录不存在: {input_dir}", file=sys.stderr)
        sys.exit(1)

    # 收集缩略图
    thumbnails = sorted([
        f for f in input_dir.iterdir()
        if f.suffix.lower() in ('.jpg', '.jpeg', '.png')
    ])

    if not thumbnails:
        print("ERROR: 没有找到缩略图", file=sys.stderr)
        sys.exit(1)

    print(f"找到 {len(thumbnails)} 张缩略图", file=sys.stderr)

    # 加载模型
    model, preprocess, tokenizer, device = load_clip_model(args.device)

    # 编码图片
    print("\n编码图片...", file=sys.stderr)
    t0 = time.time()
    image_features, valid_paths = encode_images(model, preprocess, thumbnails, device, args.batch_size)
    encode_time = time.time() - t0
    print(f"  编码完成: {len(valid_paths)} 张, {encode_time:.1f}s", file=sys.stderr)

    if len(valid_paths) == 0:
        print("ERROR: 没有成功编码的图片", file=sys.stderr)
        sys.exit(1)

    # 1. 美学评分
    print("\n计算美学评分...", file=sys.stderr)
    scores = compute_aesthetic_scores(image_features, model, tokenizer, device)
    print(f"  评分分布: min={scores.min():.1f}, max={scores.max():.1f}, mean={scores.mean():.1f}", file=sys.stderr)

    # 2. 连拍去重
    print("\n检测连拍重复...", file=sys.stderr)
    similar_groups = find_similar_groups(image_features, args.similarity_threshold)
    removed_indices = set()
    dedup_log = []

    for group in similar_groups:
        # 保留组内评分最高的
        group_scores = [(idx, scores[idx]) for idx in group]
        group_scores.sort(key=lambda x: -x[1])
        keep_idx = group_scores[0][0]
        for idx, score in group_scores[1:]:
            removed_indices.add(idx)
            dedup_log.append({
                'removed': valid_paths[idx].name,
                'kept': valid_paths[keep_idx].name,
                'similarity': float(image_features[idx] @ image_features[keep_idx]),
                'removed_score': float(score),
                'kept_score': float(group_scores[0][1]),
            })

    print(f"  去重: {len(removed_indices)} 张被淘汰（{len(similar_groups)} 组连拍）", file=sys.stderr)

    # 3. 场景分类
    print("\n场景分类...", file=sys.stderr)
    scenes = classify_scenes(image_features, model, tokenizer, device)

    # 汇总结果
    results = []
    for i, path in enumerate(valid_paths):
        results.append({
            'file': path.stem,  # 不含扩展名，对应源文件名
            'thumbnail': path.name,
            'aesthetic_score': float(scores[i]),
            'scene': scenes[i],
            'is_duplicate': i in removed_indices,
        })

    # 排序：非重复的按评分排序
    remaining = [r for r in results if not r['is_duplicate']]
    remaining.sort(key=lambda x: -x['aesthetic_score'])

    # 按比例保留
    keep_count = max(9, int(len(remaining) * args.top_ratio))
    kept = remaining[:keep_count]
    filtered_out = remaining[keep_count:]

    # 统计场景分布
    scene_dist = {}
    for r in kept:
        s = r['scene']
        scene_dist[s] = scene_dist.get(s, 0) + 1

    # 评分分布
    score_bins = {
        '9-10 (优秀)': sum(1 for r in results if r['aesthetic_score'] >= 9),
        '7-8 (好)': sum(1 for r in results if 7 <= r['aesthetic_score'] < 9),
        '5-6 (一般)': sum(1 for r in results if 5 <= r['aesthetic_score'] < 7),
        '1-4 (差)': sum(1 for r in results if r['aesthetic_score'] < 5),
    }

    report = {
        'total_input': len(thumbnails),
        'successfully_encoded': len(valid_paths),
        'duplicates_removed': len(removed_indices),
        'after_dedup': len(remaining),
        'kept_for_selection': len(kept),
        'filtered_out': len(filtered_out),
        'score_distribution': score_bins,
        'scene_distribution': scene_dist,
        'processing_time_seconds': round(time.time() - t0, 1),
        'device': device,
        'kept': kept,
        'dedup_log': dedup_log,
        'all_results': results,
    }

    # 保存报告
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    # 打印摘要
    summary = {k: v for k, v in report.items() if k not in ('kept', 'dedup_log', 'all_results')}
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    print(f"\n✅ CLIP 预筛完成", file=sys.stderr)
    print(f"  · 输入: {len(thumbnails)} 张", file=sys.stderr)
    print(f"  · 去重淘汰: {len(removed_indices)} 张", file=sys.stderr)
    print(f"  · 精选进入下一轮: {len(kept)} 张", file=sys.stderr)
    print(f"  · 报告: {output_path}", file=sys.stderr)


if __name__ == '__main__':
    main()
