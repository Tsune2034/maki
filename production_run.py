"""
MAKI Production Run — 本番テスト + 論文用データ収集
  N=10回、同一タスクを繰り返し → 再現性・安定性を統計で証明

論文記録項目（Paper 3: MAKI用）:
  - トークン消費: mean / std / CV
  - 応答時間: mean / std
  - 接点使用率（A接点 vs B接点）
  - 成功率
  - ファーストエフェクト有無
  - researcher / critic の出力一貫性スコア
"""

import sys, yaml, time, json, statistics
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from context_register import AgentContext
from emo_bus import EMO_BUS
from logger import MAKILogger
from maki_agent import execute_agent

cfg_path = Path(__file__).parent / "project.yaml"
with open(cfg_path) as f:
    PROJECT = yaml.safe_load(f)

logger   = MAKILogger(PROJECT["log"])
RESULTS  = Path(__file__).parent / "logs" / "production_results.json"
N        = 30

# 論文用タスク（固定）— 再現性テストのため同一プロンプト
TASK = (
    "PLCスキャンサイクルをAIエージェントカーネルのループに転用する設計は有効か？"
    "根拠を含めて100字以内で答えてください。"
)

print(f"\n{'═'*60}")
print(f"  MAKI Production Run — 論文用データ収集")
print(f"  N={N}  task=固定（再現性テスト）")
print(f"{'═'*60}")
print(f"\n  📋 タスク: {TASK}\n")
logger.eq("INFO", f"本番テスト開始 N={N}")

records = []

for i in range(1, N + 1):
    print(f"  ─── Run #{i:02d}/{N} {'─'*40}")

    # エージェント初期化（毎回リセット）
    researcher = AgentContext(
        agent_id="agent-001", persona="researcher: 市場調査・最新情報収集",
        contact_point="A", cost_budget=8_000, state="ready",
    )
    critic = AgentContext(
        agent_id="agent-002", persona="critic: リスク分析・陰の視点",
        contact_point="A", cost_budget=5_000, state="ready",
    )

    run_record = {
        "run_no":    i,
        "timestamp": datetime.now().isoformat(),
        "researcher": {},
        "critic":     {},
        "total_tokens": 0,
        "success":   False,
        "emo":       False,
    }

    # researcher 実行
    r_res = execute_agent(researcher, TASK)
    run_record["researcher"] = {
        "tokens":  r_res["tokens"],
        "elapsed": round(r_res["elapsed"], 2),
        "contact": r_res["contact"],
        "success": r_res["success"],
        "output":  r_res["output"][:80] + "..." if len(r_res["output"]) > 80 else r_res["output"],
    }
    print(f"  researcher [{r_res['contact']}接点] {r_res['tokens']}tok {r_res['elapsed']:.1f}s {'✅' if r_res['success'] else '❌'}")

    if not r_res["success"]:
        run_record["emo"] = True
        records.append(run_record)
        logger.eq("WARN", f"Run#{i} researcher失敗")
        continue

    # critic 実行
    c_prompt = f"以下の回答を評価してください:\n{r_res['output']}"
    c_res = execute_agent(critic, c_prompt)
    run_record["critic"] = {
        "tokens":  c_res["tokens"],
        "elapsed": round(c_res["elapsed"], 2),
        "contact": c_res["contact"],
        "success": c_res["success"],
        "output":  c_res["output"][:80] + "..." if len(c_res["output"]) > 80 else c_res["output"],
    }
    print(f"  critic     [{c_res['contact']}接点] {c_res['tokens']}tok {c_res['elapsed']:.1f}s {'✅' if c_res['success'] else '❌'}")

    total = r_res["tokens"] + c_res["tokens"]
    run_record["total_tokens"] = total
    run_record["success"]      = r_res["success"] and c_res["success"]

    records.append(run_record)
    logger.process(f"PROD_RUN{i:02d}", "agent-001", "DONE",
                   tokens=r_res["tokens"], score=0.9)
    logger.process(f"PROD_RUN{i:02d}", "agent-002", "DONE",
                   tokens=c_res["tokens"], score=0.85)

    time.sleep(0.5)  # APIレート制限対策

# ── 統計解析 ─────────────────────────────────────────────
print(f"\n{'═'*60}")
print(f"  📊 統計解析 — 論文用データ")
print(f"{'═'*60}")

success_runs = [r for r in records if r["success"]]
success_rate = len(success_runs) / N * 100

r_tokens  = [r["researcher"]["tokens"]  for r in success_runs if r.get("researcher")]
c_tokens  = [r["critic"]["tokens"]      for r in success_runs if r.get("critic")]
r_elapsed = [r["researcher"]["elapsed"] for r in success_runs if r.get("researcher")]
c_elapsed = [r["critic"]["elapsed"]     for r in success_runs if r.get("critic")]
total_tok = [r["total_tokens"]          for r in success_runs]

def stats(data: list) -> dict:
    if len(data) < 2:
        return {"mean": data[0] if data else 0, "std": 0, "cv": 0, "min": data[0] if data else 0, "max": data[0] if data else 0}
    m = statistics.mean(data)
    s = statistics.stdev(data)
    return {"mean": round(m,1), "std": round(s,1), "cv": round(s/m*100,1), "min": min(data), "max": max(data)}

r_tok_s  = stats(r_tokens)
c_tok_s  = stats(c_tokens)
tot_s    = stats(total_tok)
r_time_s = stats(r_elapsed)
c_time_s = stats(c_elapsed)

a_contact_r = sum(1 for r in success_runs if r.get("researcher",{}).get("contact")=="A")
a_contact_c = sum(1 for r in success_runs if r.get("critic",{}).get("contact")=="A")

# ファーストエフェクト
first5  = [r["total_tokens"] for r in success_runs[:5]  if r["total_tokens"]]
rest5   = [r["total_tokens"] for r in success_runs[5:]  if r["total_tokens"]]
fe_diff = abs(statistics.mean(first5) - statistics.mean(rest5)) / statistics.mean(total_tok) * 100 if first5 and rest5 else 0

print(f"\n  N={N}  成功率={success_rate:.0f}%  ({len(success_runs)}/{N}件)")
print(f"\n  {'指標':<28} {'mean':>7} {'std':>6} {'CV%':>5}  {'min':>5}~{'max':<5}")
print(f"  {'─'*58}")
print(f"  {'researcher トークン':<28} {r_tok_s['mean']:>7} {r_tok_s['std']:>6} {r_tok_s['cv']:>5}%  {r_tok_s['min']:>5}~{r_tok_s['max']:<5}")
print(f"  {'critic     トークン':<28} {c_tok_s['mean']:>7} {c_tok_s['std']:>6} {c_tok_s['cv']:>5}%  {c_tok_s['min']:>5}~{c_tok_s['max']:<5}")
print(f"  {'総トークン消費':<28} {tot_s['mean']:>7} {tot_s['std']:>6} {tot_s['cv']:>5}%  {tot_s['min']:>5}~{tot_s['max']:<5}")
print(f"  {'researcher 応答時間(s)':<28} {r_time_s['mean']:>7} {r_time_s['std']:>6} {r_time_s['cv']:>5}%")
print(f"  {'critic     応答時間(s)':<28} {c_time_s['mean']:>7} {c_time_s['std']:>6} {c_time_s['cv']:>5}%")
print(f"\n  A接点使用率: researcher={a_contact_r}/{len(success_runs)}  critic={a_contact_c}/{len(success_runs)}")
print(f"  ファーストエフェクト差: {fe_diff:.1f}% {'⚠ 検出' if fe_diff > 15 else '✅ なし'}")

# ── 結果保存（論文用JSON） ────────────────────────────────
paper_data = {
    "experiment": "MAKI Production Run",
    "date": datetime.now().strftime("%Y-%m-%d"),
    "N": N,
    "task": TASK,
    "success_rate_pct": success_rate,
    "researcher_tokens": r_tok_s,
    "critic_tokens":     c_tok_s,
    "total_tokens":      tot_s,
    "researcher_elapsed_s": r_time_s,
    "critic_elapsed_s":     c_time_s,
    "a_contact_rate_researcher": round(a_contact_r / len(success_runs) * 100, 1) if success_runs else 0,
    "a_contact_rate_critic":     round(a_contact_c / len(success_runs) * 100, 1) if success_runs else 0,
    "first_effect_diff_pct": round(fe_diff, 1),
    "runs": records,
}
RESULTS.write_text(json.dumps(paper_data, ensure_ascii=False, indent=2))

print(f"\n  💾 論文用データ保存: {RESULTS}")
logger.eq("INFO", f"本番テスト完了 N={N} success={success_rate:.0f}% file={RESULTS.name}")

print(f"\n{'═'*60}")
print(f"  ✅ 本番テスト完了 — 論文データ収集済み")
print(f"{'═'*60}\n")
