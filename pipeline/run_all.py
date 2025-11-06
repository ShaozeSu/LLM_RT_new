#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统一主流程脚本：运行 RAG 集成的 LLM 预测流程
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from pipeline.config import ensure_dirs, CODE_ROOT, OUTPUT_DIR, DATA_DIR


def main():
    """主流程入口"""
    print("=" * 60)
    print("LLM-based Radiology & Thyroid Analysis System")
    print("RAG-Integrated Prediction Pipeline")
    print("=" * 60)
    
    # 确保输出目录存在
    ensure_dirs()
    
    print("\n配置信息:")
    print(f"  项目根目录: {PROJECT_ROOT}")
    print(f"  代码目录: {CODE_ROOT}")
    print(f"  输出目录: {OUTPUT_DIR}")
    print(f"  数据目录: {DATA_DIR}")
    
    print("\n" + "=" * 60)
    print("提示：")
    print("=" * 60)
    print("1. 请确保已设置环境变量：")
    print("   - ANTHROPIC_API_KEY")
    print("   - DEEPSEEK_API_KEY")
    print("   - OPENAI_API_KEY")
    print("\n2. 运行预测脚本：")
    print("   - 乳腺预测: python code/code1/prediction_R.py")
    print("   - 甲状腺预测: python code/code1/prediction_T.py")
    print("\n3. 所有预测脚本已集成 RAG，会自动检索相关指南证据")
    print("=" * 60)


if __name__ == "__main__":
    main()

