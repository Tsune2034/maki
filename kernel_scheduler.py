"""
MAKI — MA Agent Kernel Intelligence
kernel_scheduler.py: MAKIカーネル本体（PLCスキャンサイクル型スケジューラ）

設計原則:
  - PLCのスキャンサイクル（周期ループ）をAIエージェント管理に転用
  - SCAN_INTERVAL = APIコスト制御の主機構（物理的にトークン消費速度を制限）
  - 優先度はしご: EMO(0) > Legal Interlock(1) > Running(2) > Ready(3) > Sleeping(4)

参考: AIOS (arXiv:2403.16971) のsyscall設計を参照しつつ、PLCスキャン型で独自実装
"""

import time
import threading
from datetime import datetime
from typing import Callable

from context_register import AgentContext, PRIORITY
from emo_bus import EMO_BUS


SCAN_INTERVAL   = 5.0    # スキャン周期（秒）— APIコスト制御の核心
MAX_AGENTS      = 8      # 同時管理エージェント上限
TIMEOUT_SEC     = 120    # エージェントタイムアウト（秒）
LEGAL_HOLD_MSG  = "⚖️  [MAKI LEGAL] 重故障検出 — Tsune2034の解除待ち"


class MAKIKernel:
    """MAKI カーネル本体"""

    def __init__(self):
        self.agents:       dict[str, AgentContext] = {}
        self.legal_hold:   bool = False
        self._running:     bool = False
        self._lock = threading.Lock()
        self._scan_count:  int  = 0

    # ─────────────────────────────────────────
    # エージェント登録 / 解除
    # ─────────────────────────────────────────

    def register(self, agent: AgentContext) -> bool:
        with self._lock:
            if len(self.agents) >= MAX_AGENTS:
                print(f"[MAKI] 登録失敗: 上限({MAX_AGENTS})到達")
                return False
            self.agents[agent.agent_id] = agent
            print(f"[MAKI] 登録: {agent.agent_id} ({agent.persona[:20]}...)")
            return True

    def unregister(self, agent_id: str) -> None:
        with self._lock:
            self.agents.pop(agent_id, None)

    # ─────────────────────────────────────────
    # PLCスキャンサイクル本体
    # ─────────────────────────────────────────

    def _scan_cycle(self) -> None:
        """1スキャン = PLCの1ラダースキャン相当"""
        self._scan_count += 1
        ts = datetime.now().strftime("%H:%M:%S")
        print(f"\n── SCAN #{self._scan_count} @ {ts} ──────────────────")

        # ── Rung 0: EMOチェック（最高優先） ──────────────
        if EMO_BUS.active:
            print(f"🚨 EMO ACTIVE: {EMO_BUS.status()['reason']} — 全スキップ")
            for agent in self.agents.values():
                agent.state = "emo"
            return

        # ── Rung 1: Legal Interlock ───────────────────────
        if self.legal_hold:
            print(LEGAL_HOLD_MSG)
            return

        # ── Rung 2: タイムアウト検出 ─────────────────────
        now = datetime.now()
        for agent in self.agents.values():
            if agent.state == "running" and agent.last_run_at:
                elapsed = (now - agent.last_run_at).seconds
                if elapsed > TIMEOUT_SEC:
                    print(f"⏱ タイムアウト: {agent.agent_id} ({elapsed}s) → C接点切替")
                    agent.switch_contact(
                        "B" if agent.contact_point == "A" else "EMO",
                        reason=f"timeout {elapsed}s"
                    )
                    agent.error_count += 1
                    if agent.error_count >= 3:
                        self._trigger_legal_hold(agent.agent_id)

        # ── Rung 3: コスト予算チェック ───────────────────
        for agent in self.agents.values():
            if agent.cost_budget <= 0 and agent.state == "ready":
                print(f"💸 予算切れ: {agent.agent_id} → sleeping")
                agent.state = "sleeping"

        # ── Rung 4: 優先度はしごで実行順を決定 ───────────
        sorted_agents = sorted(
            [a for a in self.agents.values() if a.state == "ready"],
            key=lambda a: a.priority
        )
        for agent in sorted_agents:
            print(f"▶ 実行キュー: {agent.agent_id} [{agent.contact_point}接点] 残{agent.cost_budget}tok")

        # ── Rung 5: 状態サマリ ───────────────────────────
        state_counts = {}
        for a in self.agents.values():
            state_counts[a.state] = state_counts.get(a.state, 0) + 1
        print(f"   状態: {state_counts} | EMO: {'🔴' if EMO_BUS.active else '🟢'} | LEGAL: {'🔴' if self.legal_hold else '🟢'}")

    def _trigger_legal_hold(self, agent_id: str) -> None:
        """重故障 → Legal Interlock発動"""
        self.legal_hold = True
        print(f"\n⚖️  [MAKI LEGAL] 重故障({agent_id}) — 実行停止。Tsune2034の解除が必要")

    def release_legal_hold(self, operator: str = "Tsune2034") -> None:
        if operator != "Tsune2034":
            print(f"[MAKI] 解除拒否: {operator}")
            return
        self.legal_hold = False
        print(f"[MAKI] Legal Interlock解除: {operator}")

    # ─────────────────────────────────────────
    # カーネル起動 / 停止
    # ─────────────────────────────────────────

    def start(self) -> None:
        self._running = True
        print(f"🟢 [MAKI] カーネル起動 — SCAN_INTERVAL={SCAN_INTERVAL}s")
        try:
            while self._running:
                self._scan_cycle()
                time.sleep(SCAN_INTERVAL)
        except KeyboardInterrupt:
            self.stop()

    def stop(self) -> None:
        self._running = False
        print("\n🔴 [MAKI] カーネル停止")


# ─────────────────────────────────────────────────────
# シミュレーション実行
# ─────────────────────────────────────────────────────

if __name__ == "__main__":
    kernel = MAKIKernel()

    # エージェント登録
    researcher = AgentContext(
        agent_id="agent-001",
        persona="researcher: 市場調査・最新情報収集",
        memory_pointer="chroma_research",
        cost_budget=8_000,
        contact_point="A",
        state="ready",
    )
    critic = AgentContext(
        agent_id="agent-002",
        persona="critic: リスク分析・陰の視点",
        memory_pointer="chroma_critic",
        cost_budget=5_000,
        contact_point="A",
        state="ready",
    )
    sleeping_agent = AgentContext(
        agent_id="agent-003",
        persona="finance: 損益計算（待機中）",
        memory_pointer="chroma_finance",
        cost_budget=0,      # 予算切れ → sleeping
        contact_point="A",
        state="sleeping",
    )

    kernel.register(researcher)
    kernel.register(critic)
    kernel.register(sleeping_agent)

    print("\n" + "="*50)
    print("  MAKI — MA Agent Kernel Intelligence")
    print("  PLCスキャンサイクル型 AIエージェントカーネル")
    print("="*50)

    # 3スキャンで止まるデモ（Ctrl+Cでも停止可）
    import signal, sys
    scan_limit = 3

    original_scan = kernel._scan_cycle
    count = [0]
    def limited_scan():
        original_scan()
        count[0] += 1
        if count[0] >= scan_limit:
            print(f"\n✅ シミュレーション完了（{scan_limit}スキャン）")
            kernel._running = False
    kernel._scan_cycle = limited_scan

    kernel.start()
