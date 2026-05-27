"""
MAKI Production Run — 2言語比較テスト（論文用）
  JA: 日本語タスク N=15
  EN: 英語タスク   N=15
  合計N=30 → 言語間でトークン・応答時間・出力品質を比較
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

logger  = MAKILogger(PROJECT["log"])
RESULTS = Path(__file__).parent / "logs" / "production_bilingual_results.json"
N_EACH  = 15  # 言語ごとのラン数

TASK_JA = (
    "PLCスキャンサイクルをAIエージェントカーネルのループに転用する設計は有効か？"
    "根拠を含めて100字以内で答えてください。"
)
TASK_EN = (
    "Is it effective to repurpose PLC scan cycles as the main loop of an AI agent kernel? "
    "Answer in under 100 characters with reasoning."
)

LANGUAGES = [("JA", TASK_JA), ("EN", TASK_EN)]

print(f"\n{'═'*62}")
print(f"  MAKI Production Run — 2言語比較テスト（論文用）")
print(f"  JA N={N_EACH} / EN N={N_EACH}  合計N={N_EACH*2}")
print(f"{'═'*62}")
logger.eq("INFO", f"2言語テスト開始 N_EACH={N_EACH}")

all_records = {}

for lang_code, task in LANGUAGES:
    EMO_BUS.release()  # 言語切替時にリセット
    records = []

    print(f"\n{'─'*62}")
    print(f"  [{lang_code}] タスク: {task[:60]}...")
    print(f"{'─'*62}")

    for i in range(1, N_EACH + 1):
        print(f"  [{lang_code}] Run #{i:02d}/{N_EACH}")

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
            "lang":      lang_code,
            "timestamp": datetime.now().isoformat(),
            "researcher": {},
            "critic":     {},
            "total_tokens": 0,
            "success":   False,
        }

        r_res = execute_agent(researcher, task)
        run_record["researcher"] = {
            "tokens":  r_res["tokens"],
            "elapsed": round(r_res["elapsed"], 2),
            "contact": r_res["contact"],
            "success": r_res["success"],
            "output":  r_res["output"][:80] + "..." if len(r_res["output"]) > 80 else r_res["output"],
        }
        print(f"    researcher [{r_res['contact']}] {r_res['tokens']}tok {r_res['elapsed']:.1f}s {'✅' if r_res['success'] else '❌'}")

        if not r_res["success"]:
            records.append(run_record)
            logger.eq("WARN", f"[{lang_code}] Run#{i} researcher失敗")
            continue

        c_prompt = (
            f"以下の回答を評価してください:\n{r_res['output']}"
            if lang_code == "JA"
            else f"Evaluate the following response:\n{r_res['output']}"
        )
        c_res = execute_agent(critic, c_prompt)
        run_record["critic"] = {
            "tokens":  c_res["tokens"],
            "elapsed": round(c_res["elapsed"], 2),
            "contact": c_res["contact"],
            "success": c_res["success"],
            "output":  c_res["output"][:80] + "..." if len(c_res["output"]) > 80 else c_res["output"],
        }
        print(f"    critic     [{c_res['contact']}] {c_res['tokens']}tok {c_res['elapsed']:.1f}s {'✅' if c_res['success'] else '❌'}")

        run_record["total_tokens"] = r_res["tokens"] + c_res["tokens"]
        run_record["success"]      = r_res["success"] and c_res["success"]
        records.append(run_record)

        logger.process(f"BILINGUAL_{lang_code}{i:02d}", "agent-001", "DONE",
                       tokens=r_res["tokens"], score=0.9)
        logger.process(f"BILINGUAL_{lang_code}{i:02d}", "agent-002", "DONE",
                       tokens=c_res["tokens"], score=0.85)

        time.sleep(0.5)

    all_records[lang_code] = records

# ── 統計解析 ──────────────────────────────────────────────────
def stats(data: list) -> dict:
    if not data:
        return {"mean": 0, "std": 0, "cv": 0, "min": 0, "max": 0}
    if len(data) < 2:
        return {"mean": data[0], "std": 0, "cv": 0, "min": data[0], "max": data[0]}
    m = statistics.mean(data)
    s = statistics.stdev(data)
    return {"mean": round(m,1), "std": round(s,1), "cv": round(s/m*100,1) if m else 0,
            "min": min(data), "max": max(data)}

print(f"\n{'═'*62}")
print(f"  📊 言語比較統計 — 論文用データ")
print(f"{'═'*62}")
print(f"\n  {'指標':<30} {'JA':>10} {'EN':>10}")
print(f"  {'─'*52}")

lang_stats = {}
for lang_code in ["JA", "EN"]:
    recs = all_records[lang_code]
    ok   = [r for r in recs if r["success"]]
    rate = len(ok) / N_EACH * 100

    r_tok  = [r["researcher"]["tokens"]  for r in ok if r.get("researcher")]
    c_tok  = [r["critic"]["tokens"]      for r in ok if r.get("critic")]
    r_ela  = [r["researcher"]["elapsed"] for r in ok if r.get("researcher")]
    c_ela  = [r["critic"]["elapsed"]     for r in ok if r.get("critic")]
    tot    = [r["total_tokens"]          for r in ok]

    lang_stats[lang_code] = {
        "success_rate_pct": round(rate, 1),
        "researcher_tokens": stats(r_tok),
        "critic_tokens":     stats(c_tok),
        "total_tokens":      stats(tot),
        "researcher_elapsed_s": stats(r_ela),
        "critic_elapsed_s":     stats(c_ela),
        "n_ok": len(ok),
    }

js = lang_stats["JA"]
es = lang_stats["EN"]

rows = [
    ("成功率 (%)",             f"{js['success_rate_pct']}%",                     f"{es['success_rate_pct']}%"),
    ("researcher tok mean",    f"{js['researcher_tokens']['mean']}",              f"{es['researcher_tokens']['mean']}"),
    ("researcher tok CV%",     f"{js['researcher_tokens']['cv']}%",               f"{es['researcher_tokens']['cv']}%"),
    ("critic tok mean",        f"{js['critic_tokens']['mean']}",                  f"{es['critic_tokens']['mean']}"),
    ("critic tok CV%",         f"{js['critic_tokens']['cv']}%",                   f"{es['critic_tokens']['cv']}%"),
    ("総トークン mean",         f"{js['total_tokens']['mean']}",                   f"{es['total_tokens']['mean']}"),
    ("総トークン CV%",          f"{js['total_tokens']['cv']}%",                    f"{es['total_tokens']['cv']}%"),
    ("researcher 応答(s) mean", f"{js['researcher_elapsed_s']['mean']}",           f"{es['researcher_elapsed_s']['mean']}"),
    ("critic 応答(s) mean",     f"{js['critic_elapsed_s']['mean']}",               f"{es['critic_elapsed_s']['mean']}"),
]
for label, jv, ev in rows:
    print(f"  {label:<30} {jv:>10} {ev:>10}")

# ── 結果保存 ──────────────────────────────────────────────────
paper_data = {
    "experiment": "MAKI Bilingual Production Run",
    "date": datetime.now().strftime("%Y-%m-%d"),
    "N_each": N_EACH,
    "N_total": N_EACH * 2,
    "task_JA": TASK_JA,
    "task_EN": TASK_EN,
    "stats": lang_stats,
    "runs": {lang: all_records[lang] for lang in ["JA", "EN"]},
}
RESULTS.write_text(json.dumps(paper_data, ensure_ascii=False, indent=2))

print(f"\n  💾 論文用データ保存: {RESULTS}")
logger.eq("INFO", f"2言語テスト完了 JA={js['success_rate_pct']}% EN={es['success_rate_pct']}%")

print(f"\n{'═'*62}")
print(f"  ✅ 2言語比較テスト完了")
print(f"{'═'*62}\n")
