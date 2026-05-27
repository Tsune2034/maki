"""
MAKI — MA Agent Kernel Intelligence
emo_bus.py: EMO Bus（緊急停止バス）

設計原則: 半導体装置EMO回路転用
  - 全接点失敗 or 重故障 → EMO_BUS.trigger() で全エージェント強制停止
  - 解除は人間（Tsune2034）のみ可能（Legal Interlockと連動）
"""

import threading
from datetime import datetime


class EMOBus:
    """グローバル緊急停止バス — シングルトン"""

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._active = False
                    cls._instance._reason = ""
                    cls._instance._triggered_at = None
        return cls._instance

    @property
    def active(self) -> bool:
        return self._active

    def trigger(self, reason: str) -> None:
        """EMO発火 — 全エージェント停止"""
        self._active = True
        self._reason = reason
        self._triggered_at = datetime.now()
        print(f"\n🚨 [MAKI EMO] 緊急停止: {reason} @ {self._triggered_at}")

    def release(self, operator: str = "Tsune2034") -> None:
        """EMO解除 — 人間のみ可能"""
        if operator != "Tsune2034":
            print(f"[MAKI EMO] 解除拒否: {operator} は権限なし")
            return
        self._active = False
        self._reason = ""
        print(f"[MAKI EMO] 解除完了: {operator}")

    def status(self) -> dict:
        return {
            "active": self._active,
            "reason": self._reason,
            "triggered_at": str(self._triggered_at),
        }


EMO_BUS = EMOBus()
