"""
MAKI — MA Agent Kernel Intelligence
context_register.py: AgentContext レジスタ（C接点切替時のペルソナ・記憶保持）

設計原則: HW C接点（チェンジオーバー接点）転用
  A接点（OpenRouter）が落ちた時、コンテキストをそのままB接点（Gemini）に引き継ぐ
"""

from dataclasses import dataclass, field
from typing import Literal
from datetime import datetime


ContactPoint = Literal["A", "B", "EMO"]
AgentState  = Literal["running", "ready", "sleeping", "emo", "legal_hold"]

PRIORITY = {
    "emo":          0,
    "legal_hold":   1,
    "running":      2,
    "ready":        3,
    "sleeping":     4,
}


@dataclass
class AgentContext:
    """エージェント1体分のコンテキストレジスタ"""
    agent_id:       str
    persona:        str                  # 役割定義（切替後も引き継ぐ）
    memory_pointer: str = ""             # ChromaDB コレクション名
    cost_budget:    int = 10_000         # 残トークン予算
    contact_point:  ContactPoint = "A"  # 現在の接点
    state:          AgentState = "ready"
    created_at:     datetime = field(default_factory=datetime.now)
    last_run_at:    datetime | None = None
    run_count:      int = 0
    error_count:    int = 0

    @property
    def priority(self) -> int:
        return PRIORITY.get(self.state, 99)

    def switch_contact(self, to: ContactPoint, reason: str = "") -> None:
        """C接点切替 — ペルソナ・記憶ポインタを保持したまま接点を変える"""
        prev = self.contact_point
        self.contact_point = to
        if to == "EMO":
            self.state = "emo"
        print(f"[MAKI] C接点切替: {self.agent_id} {prev}→{to} ({reason})")

    def consume_tokens(self, tokens: int) -> bool:
        """トークン消費。予算切れならFalseを返す"""
        if self.cost_budget < tokens:
            return False
        self.cost_budget -= tokens
        return True
