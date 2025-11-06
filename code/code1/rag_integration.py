import os
from typing import List


def retrieve_evidence(original_diagnosis: str, original_report: str, organ: str = "BREAST", top_k: int = 5) -> List[str]:
    """从个性化RAG系统检索证据，返回中文证据文本列表。

    说明：复用上层目录的 PersonalizedRAGSystem，不在此处持有任何密钥；
    仅基于 original_diagnosis 与 original_report 进行语义检索。
    """
    try:
        # 延迟导入，避免循环依赖
        from ..posthoc_personalized_rag import PersonalizedRAGSystem  # type: ignore
    except Exception:
        # 兼容从项目根执行
        from code.posthoc_personalized_rag import PersonalizedRAGSystem  # type: ignore

    rag = PersonalizedRAGSystem()
    evidence = rag.extract_personalized_evidence(original_diagnosis or "", original_report or "")
    sources = evidence.get("evidence_sources", [])
    texts: List[str] = []
    for s in sources[: top_k]:
        text = s.get("text", "")
        if text:
            texts.append(str(text))
    return texts


def format_evidence_block(evidence_texts: List[str]) -> str:
    if not evidence_texts:
        return "无可用的指南证据。"
    numbered = [f"({i+1}) {t}" for i, t in enumerate(evidence_texts)]
    return "\n".join(numbered)


