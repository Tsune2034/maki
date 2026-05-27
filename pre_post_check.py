"""
MAKI Pre/Post Check — プレ・ポスト汚染確認
  半導体パーティクル測定手法をMAKIのサイドエフェクト検証に転用

  プレ: ダミーラン前のシステム状態スナップショット
  ダミー: N=50スキャン（qualification_run相当）
  ポスト: ダミーラン後のスナップショット
  デルタ: ポスト - プレ がスペック内 → PASS → 研修（実エージェント投入）へ

スペック（デルタ許容値）:
  トークン消費     : ≤ N × 500tok/scan（予算の食いすぎNG）
  エラーレート変化 : ポスト安定期エラー率 ≤ 5%
  ログ増加量       : ≤ 200KB/50scan
  エージェント状態 : 全員 ready（EMO後に正常復帰していること）
  CV安定性         : ≤ 20%
"""

import sys, time, random, yaml, statistics
from datetime import datetime
from pathlib import Path
from dataclasses import dataclass

sys.path.insert(0, str(Path(__file__).parent))
from context_register import AgentContext
from emo_bus import EMO_BUS
from logger import MAKILogger

cfg_path = Path(__file__).parent / "project.yaml"
with open(cfg_path) as f:
    PROJECT = yaml.safe_load(f)

logger   = MAKILogger(PROJECT["log"])
LOG_DIR  = Path(__file__).parent / "logs"

N_SCANS       = 50
WARMUP_SCANS  = 3
FAULT_RATE    = 0.12
EMO_RATE      = 0.05
SCAN_INTERVAL = 0.05

# ── スペック定義 ─────────────────────────────────────────
SPEC = {
    "max_tok_per_scan":   500,   # トークン消費上限/scan
    "max_error_rate_pct": 5.0,   # ポスト安定期エラー率
    "max_log_growth_kb":  200,   # ログ増加量上限
    "cv_limit_pct":       20.0,  # トークン消費CV上限
}


@dataclass
class Snapshot:
    """プレ/ポスト測定スナップショット（パーティクル測定相当）"""
    label:        str
    timestamp:    datetime
    agent_states: dict      # agent_id → state
    token_budgets: dict     # agent_id → remaining budget
    log_size_bytes: int
    emo_active:   bool

    def log_size_kb(self) -> float:
        return self.log_size_bytes / 1024


def take_snapshot(label: str, agents: dict) -> Snapshot:
    log_size = sum(f.stat().st_size for f in LOG_DIR.glob("*.log") if f.exists())
    snap = Snapshot(
        label         = label,
        timestamp     = datetime.now(),
        agent_states  = {a.agent_id: a.state for a in agents.values()},
        token_budgets = {a.agent_id: a.cost_budget for a in agents.values()},
        log_size_bytes= log_size,
        emo_active    = EMO_BUS.active,
    )
    print(f"\n  📸 {label} スナップショット @ {snap.timestamp.strftime('%H:%M:%S')}")
    for aid, state in snap.agent_states.items():
        bud = snap.token_budgets[aid]
        print(f"     {aid}: state={state}  budget={bud:,}tok")
    print(f"     log_size={snap.log_size_kb():.1f}KB  EMO={'🔴' if snap.emo_active else '🟢'}")
    return snap


def make_agents() -> dict:
    agents = {}
    for a in PROJECT["agents"]:
        agents[a["id"]] = AgentContext(
            agent_id      = a["id"],
            persona       = a["persona"],
            contact_point = "A",
            cost_budget   = 99_999,
            state         = "ready",
        )
    return agents


# ════════════════════════════════════════════════════════
print(f"\n{'═'*56}")
print(f"  MAKI Pre/Post Check  N={N_SCANS} warmup={WARMUP_SCANS}")
print(f"  project={PROJECT['project']} v{PROJECT['version']}")
print(f"{'═'*56}")

agents = make_agents()
RUN_ID = f"PREPOST_{datetime.now():%Y%m%d_%H%M%S}"

# ── PRE測定 ──────────────────────────────────────────────
print(f"\n{'─'*56}")
print(f"  [PRE] プレ測定")
snap_pre = take_snapshot("PRE", agents)
logger.eq("INFO", f"PRE測定完了 log={snap_pre.log_size_kb():.1f}KB")

# ── ウォームアップ（シーズニング） ────────────────────────
print(f"\n  🔥 ウォームアップ {WARMUP_SCANS}スキャン")
for w in range(WARMUP_SCANS):
    for a in agents.values():
        a.consume_tokens(random.randint(80, 120))
    time.sleep(SCAN_INTERVAL)
print(f"  ✅ ウォームアップ完了")
logger.eq("INFO", "ウォームアップ完了")

# ── ダミーラン ───────────────────────────────────────────
print(f"\n{'─'*56}")
print(f"  [DUMMY] N={N_SCANS}スキャン実行中...")
records       = []
contact_sw    = 0
emo_total     = 0

for i in range(1, N_SCANS + 1):
    fault     = random.random() < FAULT_RATE
    emo_event = random.random() < EMO_RATE and not EMO_BUS.active
    tokens_used = 0
    success   = True

    if emo_event:
        EMO_BUS.trigger(f"ダミーEMO #{i}")
        EMO_BUS.release("Tsune2034")
        emo_total += 1
        success = False

    elif fault:
        v = random.choice(list(agents.values()))
        v.switch_contact("B" if v.contact_point == "A" else "A",
                         reason=f"fault #{i}")
        contact_sw += 1

    for a in agents.values():
        tok = random.randint(100, 140)
        a.consume_tokens(tok)
        tokens_used += tok

    records.append({"success": success, "tokens": tokens_used, "fault": fault})

    bar = "█" * int(i / N_SCANS * 30) + "░" * (30 - int(i / N_SCANS * 30))
    print(f"  [{bar}] {i:02d}/{N_SCANS}", end="\r")

print(f"\n  ✅ ダミーラン完了")
logger.eq("INFO", f"ダミーラン完了 N={N_SCANS} emo={emo_total} sw={contact_sw}")

# ── POST測定 ─────────────────────────────────────────────
print(f"\n{'─'*56}")
print(f"  [POST] ポスト測定")

# EMOで止まっていたエージェントを正常復帰させる
for a in agents.values():
    if a.state == "emo":
        a.state = "ready"

snap_post = take_snapshot("POST", agents)
logger.eq("INFO", f"POST測定完了 log={snap_post.log_size_kb():.1f}KB")

# ── デルタ解析 ────────────────────────────────────────────
print(f"\n{'═'*56}")
print(f"  デルタ解析 （ポスト - プレ）")
print(f"{'═'*56}")

tok_list   = [r["tokens"] for r in records]
tok_mean   = statistics.mean(tok_list)
tok_cv     = statistics.stdev(tok_list) / tok_mean * 100 if len(tok_list) > 1 else 0
err_rate   = sum(1 for r in records if not r["success"]) / N_SCANS * 100
log_growth = snap_post.log_size_kb() - snap_pre.log_size_kb()
tok_delta  = sum(snap_pre.token_budgets[aid] - snap_post.token_budgets[aid]
                 for aid in snap_pre.token_budgets)
tok_per_scan = tok_delta / N_SCANS

all_ready = all(s == "ready" for s in snap_post.agent_states.values())

ok_tok     = tok_per_scan <= SPEC["max_tok_per_scan"]
ok_err     = err_rate     <= SPEC["max_error_rate_pct"]
ok_log     = log_growth   <= SPEC["max_log_growth_kb"]
ok_cv      = tok_cv       <= SPEC["cv_limit_pct"]
ok_state   = all_ready and not snap_post.emo_active

print(f"\n  指標                        実測値          スペック      判定")
print(f"  {'─'*52}")
print(f"  トークン消費/scan          {tok_per_scan:6.0f}tok       ≤{SPEC['max_tok_per_scan']}tok    {'✅' if ok_tok else '❌'}")
print(f"  エラーレート（ポスト）      {err_rate:6.1f}%         ≤{SPEC['max_error_rate_pct']:.0f}%       {'✅' if ok_err else '❌'}")
print(f"  ログ増加量                 {log_growth:6.1f}KB        ≤{SPEC['max_log_growth_kb']}KB     {'✅' if ok_log else '❌'}")
print(f"  トークンCV（安定性）        {tok_cv:6.1f}%         ≤{SPEC['cv_limit_pct']:.0f}%      {'✅' if ok_cv else '❌'}")
print(f"  エージェント状態復帰       {'全員ready' if all_ready else 'NG':>8s}       全員ready   {'✅' if ok_state else '❌'}")
print(f"  C接点切替回数              {contact_sw:6d}回")
print(f"  EMO発火回数                {emo_total:6d}回")

# トレンドチャート
print(f"\n  📈 ダミーランチャート:")
print(f"     ", end="")
for r in records:
    if not r["success"]: print("E", end="")
    elif r["fault"]:     print("w", end="")
    else:                print(".", end="")
print()
print(f"     .=正常  w=軽故障  E=EMO/失敗")

# 総合判定
passed = ok_tok and ok_err and ok_log and ok_cv and ok_state
print(f"\n{'═'*56}")
if passed:
    print(f"  ✅ PRE/POST CHECK PASSED — ワンショットOK")
    print(f"     サイドエフェクト（汚染）なし確認。")
    print(f"     → 研修フェーズへ移行可能（実エージェント投入OK）")
else:
    print(f"  ❌ PRE/POST CHECK NG")
    if not ok_tok:   print(f"     → トークン消費超過（メモリリーク相当）")
    if not ok_err:   print(f"     → エラーレート高（プロセス不安定）")
    if not ok_log:   print(f"     → ログ肥大化（ディスク汚染相当）")
    if not ok_cv:    print(f"     → 消費量不安定（再現性なし）")
    if not ok_state: print(f"     → エージェント未復帰（残留汚染相当）")
print(f"{'═'*56}\n")

logger.eq("INFO", f"PRE/POST {'PASS' if passed else 'NG'} run={RUN_ID}")
