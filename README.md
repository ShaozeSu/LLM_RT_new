# LLM-based Radiology & Thyroid Analysis System

基于大语言模型的乳腺与甲状腺超声报告智能分析系统（集成RAG）。

## 功能特性

- **个性化RAG检索增强生成**：基于原始诊断和报告文本检索相关临床指南证据
- **多模型支持**：Claude-3.5-Sonnet, DeepSeek-V3/R1, GPT-4o
- **多器官支持**：乳腺（Breast）和甲状腺（Thyroid）超声报告分析

## 环境要求

- Python 3.8+
- 所需依赖见 `requirements.txt`

## 配置

1. 设置环境变量（API密钥）：
   ```bash
   # Windows CMD
   set ANTHROPIC_API_KEY=your_key
   set DEEPSEEK_API_KEY=your_key
   set OPENAI_API_KEY=your_key
   
   # Linux/Mac
   export ANTHROPIC_API_KEY=your_key
   export DEEPSEEK_API_KEY=your_key
   export OPENAI_API_KEY=your_key
   ```

2. 准备知识库：将临床指南文件放在 `guidelines/` 或 `knowledge_base/` 目录

## 使用方法

### 运行主流程

```bash
# Windows
run_all.bat

# Linux/Mac
python pipeline/run_all.py
```

### 单独运行预测

```bash
# 乳腺预测
python code/code1/prediction_R.py

# 甲状腺预测
python code/code1/prediction_T.py
```

## 代码结构

- `code/code1/` - 核心预测脚本（已集成RAG）
  - `prediction_R.py` - 乳腺预测主脚本
  - `prediction_T.py` - 甲状腺预测主脚本
  - `prediction_*_other*.py` - 其他变体脚本
  - `prediction_*_onlyAUC.py` - 仅AUC评估脚本
  - `rag_integration.py` - RAG集成模块

- `pipeline/` - 统一流程脚本
  - `run_all.py` - 主流程入口
  - `config.py` - 配置文件

## 输出

- 预测结果：`output/Breast/` 和 `output/Thyroid/`

## 注意事项

- 所有API密钥通过环境变量读取，不会硬编码在代码中
- RAG系统已集成到主预测流程中，在调用LLM前自动检索相关证据
- 请确保知识库文件格式正确，支持中文内容检索

## 许可证

[待定]


