# 修复 Git 历史中的 API 密钥

## 问题

GitHub 检测到初始提交（542a954）中包含 API 密钥。即使我们已经在后续提交中删除了这些密钥，Git 历史记录仍然包含它们。

## 解决方案

需要使用 `git filter-branch` 或 `BFG Repo-Cleaner` 来重写 Git 历史，完全移除这些密钥。

### 方法 1: 使用 git filter-branch（推荐）

```bash
cd LLM_RT_new

# 备份当前分支
git branch backup-before-cleanup

# 使用 filter-branch 移除所有包含密钥的文件中的密钥
git filter-branch --force --index-filter \
  "git rm --cached --ignore-unmatch \
    code/code1/prediction_R.py \
    code/code1/prediction_R_onlyAUC.py \
    code/code1/prediction_R_other.py \
    code/code1/prediction_R_other_nonoduledetail.py \
    code/code1/prediction_T.py \
    code/code1/prediction_T_onlyAUC.py \
    code/code1/prediction_T_other.py" \
  --prune-empty --tag-name-filter cat -- --all

# 然后重新添加清理后的文件
# (文件已经在工作目录中清理过了)
git add code/code1/*.py
git commit --amend --no-edit

# 强制推送到远程（注意：这会重写历史）
git push origin master --force
```

### 方法 2: 使用 BFG Repo-Cleaner（更简单但需要额外工具）

```bash
# 1. 安装 BFG (需要 Java)
# 下载: https://rtyley.github.io/bfg-repo-cleaner/

# 2. 克隆仓库到新目录
git clone --mirror https://github.com/YOUR_USERNAME/LLM_RT_new.git temp-repo.git

# 3. 创建密钥替换文件 keys.txt，每行一个要替换的密钥
# (示例格式，请替换为实际需要清理的密钥)
echo "YOUR_API_KEY_1==>***REMOVED***" > keys.txt
echo "YOUR_API_KEY_2==>***REMOVED***" >> keys.txt

# 4. 运行 BFG
java -jar bfg.jar --replace-text keys.txt temp-repo.git

# 5. 清理并推送
cd temp-repo.git
git reflog expire --expire=now --all && git gc --prune=now --aggressive
git push
```

### 方法 3: 创建全新的干净仓库（最简单）

如果历史记录不重要，可以：

1. 删除 `.git` 目录
2. 重新初始化仓库
3. 创建新的初始提交
4. 强制推送

```bash
cd LLM_RT_new
rm -rf .git
git init
git add .
git commit -m "Initial commit: RAG-integrated LLM prediction system (clean version)"
git remote add origin https://github.com/YOUR_USERNAME/LLM_RT_new.git
git push -u origin master --force
```

## 注意事项

- **方法 3 最简单**，但会丢失所有 Git 历史
- **方法 1 和 2** 会保留历史，但需要强制推送（`--force`）
- 强制推送后，其他协作者需要重新克隆仓库
- 如果仓库已经公开，建议立即撤销已泄露的 API 密钥

## 推荐操作

由于这是新仓库，建议使用**方法 3**（全新仓库），最简单且安全。

