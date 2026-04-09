#!/bin/bash
# PhotoFlow — 依赖安装脚本
# 用法: bash install_deps.sh [--with-clip]

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
YELLOW='\033[1;33m'
GREEN='\033[1;32m'
RED='\033[1;31m'
NC='\033[0m'

echo -e "${GREEN}📸 PhotoFlow 依赖安装${NC}"
echo "================================"

# 检查 Python
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}❌ 未找到 python3${NC}"
    exit 1
fi

PYTHON_VERSION=$(python3 --version 2>&1)
echo -e "Python: ${PYTHON_VERSION}"

# 安装基础依赖
echo -e "\n${YELLOW}安装基础依赖...${NC}"
pip3 install --quiet rawpy Pillow numpy exifread pillow-heif ImageHash

echo -e "${GREEN}✅ 基础依赖安装完成${NC}"

# CLIP 依赖（可选，体积较大）
if [[ "$1" == "--with-clip" ]]; then
    echo -e "\n${YELLOW}安装 CLIP 依赖（约 1.7GB，需要时间）...${NC}"
    pip3 install --quiet open-clip-torch torch torchvision
    echo -e "${GREEN}✅ CLIP 依赖安装完成${NC}"

    # 预下载 CLIP 模型
    echo -e "\n${YELLOW}预下载 CLIP 模型...${NC}"
    python3 -c "
import open_clip
model, _, preprocess = open_clip.create_model_and_transforms('ViT-B-32', pretrained='laion2b_s34b_b79k')
print('CLIP 模型下载完成')
"
    echo -e "${GREEN}✅ CLIP 模型就绪${NC}"
else
    echo -e "\n${YELLOW}💡 如需 CLIP 预筛功能，运行: bash install_deps.sh --with-clip${NC}"
fi

# 创建工作目录
echo -e "\n${YELLOW}创建工作目录...${NC}"
mkdir -p ~/Desktop/PhotoFlow/input
mkdir -p ~/Desktop/PhotoFlow/output
echo -e "  📥 ~/Desktop/PhotoFlow/input/"
echo -e "  📤 ~/Desktop/PhotoFlow/output/"

echo -e "\n${GREEN}🎉 安装完成！把照片放到 ~/Desktop/PhotoFlow/input/ 就可以开始了${NC}"
