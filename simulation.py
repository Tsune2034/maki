"""
MAKI シミュレーション — 仮説検証
  ・project.yaml 読み込み → カーネル起動
  ・5スキャン正常動作
  ・Scan #3 で agent-001 がタイムアウト → C接点切替
  ・Scan #4 で 外部DOエラー → EMO発火
  ・EMO解除 → Scan #5 で復帰確認
"""

import sys, time, yaml
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from context_register import AgentContext
from emo_bus import EMO_BUS
from logger import MAKILogger

# ── project.yaml 読み込み（ビンファイル） ─────────────────
cfg_path = Path(__file__).parent / "project.yaml"
with open(cfg_path) as f:
    PROJECT = yaml.safe_load(f)

SCAN_INTERVAL = PROJECT["kernel"]["scan_interval"]
logger = MAKILogger(PROJECT["log"])
logger.rotate()

# ── エージェント初期化 ─────────────────────────────────────
agents: dict[str, AgentContext] = {}
for a in PROJECT["agents"]:
    ctx = AgentContext(
        agent_id      = a["id"],
        persona       = a["persona"],
        contact_point = a["contact"],
        cost_budget   = a["budget"],
        state         = "ready",
    )
    agents[a["id"]] = ctx

RUN_ID = f"RUN_{datetime.now():%Y%m%d_%H%M%S}"

# ── スキャンサイクル ──────────────────────────────────────
def scan(n: int) -> None:
    print(f"\n{'='*54}")
    print(f"  MAKI SCAN #{n}  project={PROJECT['project']} v{PROJECT['version']}")
    print(f"{'='*54}")
    logger.eq("INFO", f"SCAN #{n} 開始")

    # Rung 0: EMO
    if EMO_BUS.active:
        logger.eq("EMO", f"EMO ACTIVE — 全スキャンスキップ")
        for a in agents.values():
            a.state = "emo"
        logger.trend(n, 0, 0, True, sum(a.cost_budget for a in agents.values()))
        return

    # Rung 1: エージェント状態処理
    ready_count   = 0
    sleeping_count = 0
    total_cost    = 0

    for a in agents.values():
        if a.cost_budget <= 0 and a.state == "ready":
            a.state = "sleeping"

        if a.state == "ready":
            # 仮想タスク実行（トークン消費）
            tok = 120
            ok  = a.consume_tokens(tok)
            if ok:
                a.run_count += 1
                a.last_run_at = datetime.now()
                logger.process(RUN_ID, a.agent_id, "EXECUTE",
                               tokens=tok, score=0.85)
                ready_count += 1
            else:
                a.state = "sleeping"

        elif a.state == "sleeping":
            sleeping_count += 1
            logger.process(RUN_ID, a.agent_id, "SLEEPING(budget=0)")

        elif a.state == "emo":
            logger.process(RUN_ID, a.agent_id, "EMO_HOLD")

        total_cost += a.cost_budget

    # Trend記録
    logger.trend(n, ready_count, sleeping_count, False, total_cost)

    # 状態サマリ
    for a in agents.values():
        bar = "▓" * (a.cost_budget // 500) + "░" * (16 - a.cost_budget // 500)
        print(f"  {a.agent_id} [{a.contact_point}接点] [{bar}] {a.cost_budget:5d}tok  {a.state}")

    logger.eq("INFO", f"SCAN #{n} 完了 — ready={ready_count} sleeping={sleeping_count}")


# ── シミュレーション実行 ───────────────────────────────────
print(f"\n🟢 MAKI 起動 — {PROJECT['project']} v{PROJECT['version']}")
print(f"   SCAN_INTERVAL={SCAN_INTERVAL}s | agents={len(agents)}")
logger.eq("INFO", f"MAKI起動 project={PROJECT['project']} run={RUN_ID}")

for i in range(1, 6):
    time.sleep(SCAN_INTERVAL)

    # Scan #3: agent-001 C接点切替シナリオ
    if i == 3:
        print(f"\n  ⚡ [シナリオ] agent-001 タイムアウト → C接点切替 A→B")
        agents["agent-001"].switch_contact("B", reason="timeout simulation")
        logger.eq("WARN", "agent-001 タイムアウト → C接点切替 A→B")

    # Scan #4: 外部DOエラー → EMO
    if i == 4:
        print(f"\n  🚨 [シナリオ] 外部DOエラー受信 → EMO発火")
        logger.eq("EMO", "外部DOエラー: 重故障信号受信")
        EMO_BUS.trigger("外部DO重故障（シミュレーション）")

    scan(i)

    # EMO後すぐ人間が解除
    if i == 4 and EMO_BUS.active:
        time.sleep(0.3)
        print(f"\n  ✅ [シナリオ] Tsune2034 が EMO解除")
        EMO_BUS.release("Tsune2034")
        logger.eq("INFO", "EMO解除: Tsune2034")
        for a in agents.values():
            if a.state == "emo":
                a.state = "ready"

print(f"\n{'='*54}")
print(f"  シミュレーション完了 — {RUN_ID}")
print(f"{'='*54}")
logger.eq("INFO", f"シミュレーション完了 run={RUN_ID}")

# ── ログファイル確認 ──────────────────────────────────────
from pathlib import Path
log_dir = Path(__file__).parent / "logs"
print(f"\n📁 生成されたログ:")
for f in sorted(log_dir.iterdir()):
    print(f"   {f.name}  ({f.stat().st_size:,} bytes)")
