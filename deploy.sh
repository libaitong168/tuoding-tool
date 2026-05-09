#!/bin/bash
# 小图钉托管班助手 - 一键部署脚本
# 支持：GitHub + Zeabur 自动部署

set -e

echo "=========================================="
echo "🚀 小图钉托管班助手 - 一键部署"
echo "=========================================="
echo ""

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# 项目目录
PROJECT_DIR="/Users/libotong/WorkBuddy/2026-05-09-task-1/tuoding-web"

echo -e "${YELLOW}📁 切换到项目目录...${NC}"
cd "$PROJECT_DIR"

echo -e "${YELLOW}🔧 检查必要文件...${NC}"
if [ ! -f "app.py" ]; then
    echo -e "${RED}❌ 错误：找不到 app.py${NC}"
    exit 1
fi
echo -e "${GREEN}✅ app.py 存在${NC}"

if [ ! -f "requirements.txt" ]; then
    echo -e "${RED}❌ 错误：找不到 requirements.txt${NC}"
    exit 1
fi
echo -e "${GREEN}✅ requirements.txt 存在${NC}"

# 初始化Git（如果需要）
if [ ! -d ".git" ]; then
    echo -e "${YELLOW}📦 初始化Git仓库...${NC}"
    git init
    echo -e "${GREEN}✅ Git仓库已初始化${NC}"
else
    echo -e "${GREEN}✅ Git仓库已存在${NC}"
fi

# 检查远程仓库
if ! git remote -v | grep -q "origin"; then
    echo ""
    echo -e "${YELLOW}⚠️  需要配置GitHub仓库${NC}"
    echo ""
    echo "请先在GitHub上创建仓库："
    echo "1. 打开 https://github.com/new"
    echo "2. Repository name 输入: tuoding-tool"
    echo "3. 不要勾选任何选项"
    echo "4. 点击 Create repository"
    echo ""
    echo "创建完成后，将仓库URL粘贴到这里："
    echo "(格式如: https://github.com/用户名/tuoding-tool.git)"
    echo ""
    read -p "请粘贴仓库URL: " REPO_URL
    
    if [ -z "$REPO_URL" ]; then
        echo -e "${RED}❌ 未提供仓库URL${NC}"
        exit 1
    fi
    
    git remote add origin "$REPO_URL"
    echo -e "${GREEN}✅ 已添加远程仓库${NC}"
fi

# 检查是否有Zeabur CLI
echo ""
echo -e "${YELLOW}🔍 检查Zeabur CLI...${NC}"
if command -v zb &> /dev/null; then
    ZB_INSTALLED=true
    echo -e "${GREEN}✅ Zeabur CLI已安装${NC}"
else
    ZB_INSTALLED=false
    echo -e "${YELLOW}⚠️  Zeabur CLI未安装（将跳过自动Zeabur部署）${NC}"
    echo "   如需自动部署，请先安装: https://zeabur.com/docs/get-started/installation"
fi

# Git提交
echo ""
echo -e "${YELLOW}📝 创建Git提交...${NC}"
git add .
git commit -m "小图钉托管班助手 - $(date '+%Y-%m-%d')"

# 推送到GitHub
echo ""
echo -e "${YELLOW}🚀 推送到GitHub...${NC}"
BRANCH=$(git rev-parse --abbrev-ref HEAD)
git push -u origin $BRANCH --force

echo ""
echo -e "${GREEN}✅ 代码已推送到GitHub！${NC}"

# Zeabur部署（如果已安装CLI）
if [ "$ZB_INSTALLED" = true ]; then
    echo ""
    echo -e "${YELLOW}🌐 开始Zeabur部署...${NC}"
    zb deploy
    
    echo ""
    echo -e "${GREEN}=========================================="
    echo -e "🎉 部署完成！"
    echo -e "==========================================${NC}"
else
    echo ""
    echo -e "${GREEN}=========================================="
    echo -e "🎉 代码已推送到GitHub！"
    echo -e "==========================================${NC}"
    echo ""
    echo -e "${YELLOW}📋 下一步：在Zeabur部署${NC}"
    echo ""
    echo "1. 打开 https://zeabur.com"
    echo "2. 用GitHub账号登录"
    echo "3. 点击 New Project → Deploy from GitHub"
    echo "4. 选择 tuoding-tool 仓库"
    echo "5. 点击 Deploy"
    echo ""
    echo "部署完成后，您将获得公网访问地址！"
fi

echo ""
echo -e "${GREEN}✅ 部署脚本执行完成！${NC}"
