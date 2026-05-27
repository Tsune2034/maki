"""
MAKI — MA Agent Kernel Intelligence
kernel_live.py: 実エージェント投入版カーネル（研修フェーズ）

研修フェーズの手順:
  1. ウォームアップ（シーズニング）
  2. 実タスクを1件流す（ワンショット）
  3. researcher → critic の順でEtherCATフレーム型チェーン実行
  4. 結果とトークン消費を記録
  5. 問題なければ本番へ
"""

import sys, yaml, time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from context_register import AgentContext
from emo_bus import EMO_BUS
from logger import MAKILogger
from maki_agent import execute_agent

# ── 設定読み込み ──────────────────────────────────────────
cfg_path = Path(__file__).parent / "project.yaml"
with open(cfg_path) as f:
    PROJECT = yaml.safe_load(f)

logger = MAKILogger(PROJECT["log"])
RUN_ID = f"LIVE_{datetime.now():%Y%m%d_%H%M%S}"

print(f"\n{'═'*58}")
print(f"  MAKI kernel_live — 研修フェーズ（実エージェント）")
print(f"  project={PROJECT['project']} v{PROJECT['version']}")
print(f"  run={RUN_ID}")
print(f"{'═'*58}")

# ── エージェント初期化 ────────────────────────────────────
researcher = AgentContext(
    agent_id      = "agent-001",
    persona       = "researcher: 市場調査・最新情報収集",
    contact_point = "A",
    cost_budget   = 8_000,
    state         = "ready",
)
critic = AgentContext(
    agent_id      = "agent-002",
    persona       = "critic: リスク分析・陰の視点",
    contact_point = "A",
    cost_budget   = 5_000,
    state         = "ready",
)

# ── ウォームアップ（ダミー1スキャン）─────────────────────
print(f"\n  🔥 ウォームアップ（研修前シーズニング）")
for a in [researcher, critic]:
    a.consume_tokens(50)
print(f"  ✅ ウォームアップ完了\n")
logger.eq("INFO", f"研修フェーズ開始 run={RUN_ID}")

# ── テストタスク定義 ──────────────────────────────────────
TASK = "2026年のAIエージェントOSの動向について、MAKIのようなPLCインスパイア型カーネルが実用化できるか、50字以内で答えてください。"

print(f"{'─'*58}")
print(f"  📋 テストタスク:")
print(f"  {TASK}")
print(f"{'─'*58}")

# ── EtherCATフレーム型チェーン実行 ────────────────────────
# フレームが researcher → critic を通り抜けてカーネルに戻る

frame = {
    "task":     TASK,
    "chain":    ["researcher", "critic"],
    "slots":    {},
    "run_id":   RUN_ID,
    "start_at": datetime.now().isoformat(),
}

total_tokens = 0

# ── STEP 1: researcher ────────────────────────────────────
print(f"\n  [SCAN] researcher ▶ 実行中...")
logger.eq("INFO", f"researcher 実行開始")
logger.process(RUN_ID, researcher.agent_id, "START")

result_r = execute_agent(researcher, TASK)

if result_r["success"]:
    researcher.consume_tokens(result_r["tokens"])
    researcher.run_count += 1
    total_tokens += result_r["tokens"]
    frame["slots"]["researcher"] = result_r["output"]
    logger.process(RUN_ID, researcher.agent_id, "DONE",
                   tokens=result_r["tokens"], score=0.9)
    logger.eq("INFO", f"researcher 完了 contact={result_r['contact']} {result_r['tokens']}tok {result_r['elapsed']:.1f}s")

    print(f"\n  ┌─ researcher [{result_r['contact']}接点] {result_r['tokens']}tok / {result_r['elapsed']:.1f}s")
    for line in result_r["output"].strip().split("\n"):
        print(f"  │  {line}")
    print(f"  └─")
else:
    logger.eq("EMO", f"researcher 失敗 → EMO発火")
    EMO_BUS.trigger("researcher 実行失敗")
    print(f"  🚨 researcher 失敗 → EMO発火")

# ── EMOチェック ───────────────────────────────────────────
if EMO_BUS.active:
    print(f"\n  🚨 EMO ACTIVE — チェーン中断")
    logger.eq("EMO", "チェーン中断")
    sys.exit(1)

# ── STEP 2: critic（researcherの出力を評価） ──────────────
critic_prompt = f"以下のAI調査結果を評価してください:\n\n{frame['slots'].get('researcher', TASK)}"

print(f"\n  [SCAN] critic ▶ 実行中...")
logger.eq("INFO", f"critic 実行開始")
logger.process(RUN_ID, critic.agent_id, "START")

result_c = execute_agent(critic, critic_prompt)

if result_c["success"]:
    critic.consume_tokens(result_c["tokens"])
    critic.run_count += 1
    total_tokens += result_c["tokens"]
    frame["slots"]["critic"] = result_c["output"]
    logger.process(RUN_ID, critic.agent_id, "DONE",
                   tokens=result_c["tokens"], score=0.85)
    logger.eq("INFO", f"critic 完了 contact={result_c['contact']} {result_c['tokens']}tok {result_c['elapsed']:.1f}s")

    print(f"\n  ┌─ critic [{result_c['contact']}接点] {result_c['tokens']}tok / {result_c['elapsed']:.1f}s")
    for line in result_c["output"].strip().split("\n"):
        print(f"  │  {line}")
    print(f"  └─")

# ── フレーム回収（カーネルへ戻る） ────────────────────────
frame["end_at"]       = datetime.now().isoformat()
frame["total_tokens"] = total_tokens

print(f"\n{'═'*58}")
print(f"  フレーム回収完了 — カーネルへ返却")
print(f"{'═'*58}")
print(f"  researcher残予算: {researcher.cost_budget:,}tok")
print(f"  critic残予算:     {critic.cost_budget:,}tok")
print(f"  総消費トークン:   {total_tokens}tok")
print(f"  C接点切替:        researcher={researcher.contact_point} / critic={critic.contact_point}")
print(f"  EMO:              {'🔴' if EMO_BUS.active else '🟢'}")

# ── 研修判定 ─────────────────────────────────────────────
passed = (result_r["success"] and result_c["success"]
          and not EMO_BUS.active
          and total_tokens < 5_000)

print(f"\n{'═'*58}")
if passed:
    print(f"  ✅ 研修フェーズ PASS — 本番投入OK")
    logger.eq("INFO", f"研修PASS tokens={total_tokens} run={RUN_ID}")
else:
    print(f"  ❌ 研修フェーズ NG")
    logger.eq("WARN", f"研修NG run={RUN_ID}")
print(f"{'═'*58}\n")
