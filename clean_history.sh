#!/bin/bash
# 清理 Git 历史，移除所有 API 密钥
# Windows 用户可以使用 Git Bash 运行此脚本

echo "正在清理 Git 历史..."

# 备份当前分支
git branch backup-before-cleanup

# 删除 .git 目录，重新开始
echo "删除现有 Git 历史..."
rm -rf .git

# 重新初始化
echo "重新初始化 Git 仓库..."
git init

# 添加所有文件
echo "添加所有文件..."
git add .

# 创建干净的初始提交
echo "创建干净的初始提交..."
git commit -m "Initial commit: RAG-integrated LLM prediction system (clean version without API keys)"

echo ""
echo "完成！现在可以推送："
echo "  git remote add origin https://github.com/YOUR_USERNAME/LLM_RT_new.git"
echo "  git push -u origin master --force"
echo ""
echo "注意：这会完全重写历史，确保远程仓库是新创建的。"

