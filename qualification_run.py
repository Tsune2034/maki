"""
MAKI Qualification Run — プロセスクオリフィケーション
  半導体ダミーラン相当: N=30スキャンで安定性・再現性を確認

チェック項目:
  - スキャン成功率
  - C接点切替回数（フォールバック頻度）
  - EMO発火回数
  - トークン消費安定性（CV: 変動係数）
  - ファーストエフェクト（最初5スキャン vs 残り）
  - エラー率推移（時系列でトレンドアップしていないか）
"""

import sys, time, random, yaml, statistics
from datetime import datetime
from pathlib import Path
from dataclasses import dataclass, field

sys.path.insert(0, str(Path(__file__).parent))
from context_register import AgentContext
from emo_bus import EMO_BUS
from logger import MAKILogger

# ── 設定 ──────────────────────────────────────────────────
N_SCANS        = 50     # ダミーランのスキャン数（N数）
WARMUP_SCANS   = 3      # ウォームアップスキャン数（シーズニング相当）
FAULT_RATE     = 0.12   # ランダム軽故障注入率（12%）
EMO_RATE       = 0.05   # ランダムEMO注入率（5%）
FIRST_EFFECT_N = 5      # ファーストエフェクト判定範囲
SCAN_INTERVAL  = 0.05   # 高速ダミーラン用（実際は5秒）
BUDGET_RESET   = 99_999 # ダミーエージェントの大きめ予算

cfg_path = Path(__file__).parent / "project.yaml"
with open(cfg_path) as f:
    PROJECT = yaml.safe_load(f)

logger = MAKILogger(PROJECT["log"])

# ── 計測データクラス ────────────────────────────────────
@dataclass
class ScanRecord:
    scan_no:       int
    success:       bool
    fault:         bool
    emo:           bool
    contact_sw:    int    # C接点切替回数
    tokens_used:   int
    error_count:   int

records: list[ScanRecord] = []

# ── ダミーエージェント初期化 ──────────────────────────────
def make_agents() -> dict[str, AgentContext]:
    agents = {}
    for i, a in enumerate(PROJECT["agents"]):
        ctx = AgentContext(
            agent_id      = a["id"],
            persona       = a["persona"],
            contact_point = "A",
            cost_budget   = BUDGET_RESET,
            state         = "ready",
        )
        agents[a["id"]] = ctx
    return agents

agents = make_agents()
RUN_ID = f"QUAL_{datetime.now():%Y%m%d_%H%M%S}"

print(f"\n{'━'*56}")
print(f"  MAKI Qualification Run  N={N_SCANS}スキャン")
print(f"  project={PROJECT['project']} v{PROJECT['version']}")
print(f"  warmup={WARMUP_SCANS}  fault_rate={FAULT_RATE*100:.0f}%  emo_rate={EMO_RATE*100:.0f}%")
print(f"{'━'*56}")

# ── ウォームアップフェーズ（シーズニング相当） ─────────────
print(f"\n  🔥 ウォームアップ {WARMUP_SCANS}スキャン（シーズニング）")
for w in range(1, WARMUP_SCANS + 1):
    tok_per_agent = random.randint(80, 120)
    for a in agents.values():
        a.consume_tokens(tok_per_agent)
    time.sleep(SCAN_INTERVAL)
    print(f"     warmup #{w} ✓", end="\r")
print(f"  ✅ ウォームアップ完了 → 本スキャン開始\n")
logger.eq("INFO", f"ウォームアップ完了 warmup={WARMUP_SCANS}scan")

# ── スキャンループ ─────────────────────────────────────────
contact_sw_total = 0
emo_total        = 0

for i in range(1, N_SCANS + 1):
    fault     = random.random() < FAULT_RATE
    emo_event = random.random() < EMO_RATE and not EMO_BUS.active
    tokens_used = 0
    scan_contact_sw = 0
    error_count = 0
    success = True

    # EMO注入
    if emo_event:
        EMO_BUS.trigger(f"ダミーEMO #{i}")
        logger.eq("EMO", f"QUAL ダミーEMO発火 scan={i}")
        emo_total += 1

    # EMOアクティブなら即解除（ダミーラン=自動解除）
    if EMO_BUS.active:
        EMO_BUS.release("Tsune2034")
        logger.eq("INFO", f"QUAL EMO自動解除 scan={i}")
        success = False

    # 軽故障注入 → C接点切替
    elif fault:
        victim = random.choice(list(agents.values()))
        prev = victim.contact_point
        victim.switch_contact(
            "B" if victim.contact_point == "A" else "A",
            reason=f"dummy fault scan#{i}"
        )
        scan_contact_sw += 1
        contact_sw_total += 1
        error_count += 1
        logger.eq("WARN", f"QUAL C接点切替: {victim.agent_id} {prev}→{victim.contact_point}")

    # 通常実行
    tok_per_agent = random.randint(100, 140)
    for a in agents.values():
        if a.state in ("ready",):
            a.consume_tokens(tok_per_agent)
            tokens_used += tok_per_agent

    rec = ScanRecord(
        scan_no     = i,
        success     = success,
        fault       = fault,
        emo         = emo_event,
        contact_sw  = scan_contact_sw,
        tokens_used = tokens_used,
        error_count = error_count,
    )
    records.append(rec)

    # プログレスバー
    pct  = i / N_SCANS
    bar  = "█" * int(pct * 30) + "░" * (30 - int(pct * 30))
    flag = "🚨" if emo_event else ("⚠" if fault else " ")
    print(f"  [{bar}] #{i:02d} {flag}  tok={tokens_used}", end="\r")

    time.sleep(SCAN_INTERVAL)

print(f"\n\n{'━'*56}")
print(f"  解析結果 — {RUN_ID}")
print(f"{'━'*56}")

# ── 解析 ──────────────────────────────────────────────────
success_rate = sum(1 for r in records if r.success) / N_SCANS * 100
fault_count  = sum(1 for r in records if r.fault)
tok_list     = [r.tokens_used for r in records if r.tokens_used > 0]
tok_mean     = statistics.mean(tok_list) if tok_list else 0
tok_cv       = (statistics.stdev(tok_list) / tok_mean * 100) if len(tok_list) > 1 else 0

# ファーストエフェクト（最初N vs 残り）
first_recs  = records[:FIRST_EFFECT_N]
rest_recs   = records[FIRST_EFFECT_N:]
first_err   = sum(1 for r in first_recs if not r.success) / FIRST_EFFECT_N * 100
rest_err    = sum(1 for r in rest_recs if not r.success) / max(len(rest_recs), 1) * 100
first_effect_detected = abs(first_err - rest_err) > 15.0

# 判定
ok_success  = success_rate >= 90.0
ok_cv       = tok_cv < 20.0
ok_emo      = emo_total <= N_SCANS * 0.08
ok_first    = not first_effect_detected

print(f"\n  📊 スキャン成功率    : {success_rate:.1f}%  {'✅' if ok_success else '❌ (<90%)'}")
print(f"  📊 C接点切替合計     : {contact_sw_total}回  ({contact_sw_total/N_SCANS*100:.1f}%/scan)")
print(f"  📊 EMO発火回数       : {emo_total}回  {'✅' if ok_emo else '❌'}")
print(f"  📊 軽故障注入回数    : {fault_count}回")
print(f"  📊 トークン消費 mean : {tok_mean:.0f}tok  CV={tok_cv:.1f}%  {'✅' if ok_cv else '❌ (>20%)'}")
print(f"  📊 ファーストエフェクト: 初期={first_err:.0f}%err / 安定後={rest_err:.0f}%err  {'⚠ 検出' if first_effect_detected else '✅ なし'}")

# トレンドチャート（ASCII ビットマップ相当）
print(f"\n  📈 エラートレンド（各スキャンの状態）")
print(f"     ", end="")
for r in records:
    if r.emo:        print("E", end="")
    elif not r.success: print("×", end="")
    elif r.fault:    print("w", end="")
    else:            print(".", end="")
print()
print(f"     ← 凡例: .=正常  w=軽故障  ×=スキャン失敗  E=EMO →")

# 総合判定
all_ok = ok_success and ok_cv and ok_emo and ok_first
print(f"\n{'━'*56}")
if all_ok:
    print(f"  ✅ MAKI QUALIFICATION PASSED")
    print(f"     再現性確認完了。実エージェント投入可能。")
else:
    print(f"  ❌ QUALIFICATION NG — 追加ダミーラン推奨")
    if not ok_success: print(f"     → 成功率不足")
    if not ok_cv:      print(f"     → トークン消費不安定")
    if not ok_emo:     print(f"     → EMO発火頻度高すぎ")
    if first_effect_detected: print(f"     → ファーストエフェクト検出（初期不安定）")
print(f"{'━'*56}\n")

logger.eq("INFO", f"QUAL完了 N={N_SCANS} success={success_rate:.1f}% emo={emo_total} cv={tok_cv:.1f}%")
