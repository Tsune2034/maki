"""
MAKI — MA Agent Kernel Intelligence
logger.py: 3系統ログマネージャー（装置ログ構造転用）

  EQログ    → カーネル・システムイベント（永久保存）
  Processログ → タスク実行ログ（30日圧縮→90日削除）
  Trendログ  → 時系列CSV（コスト・CIIE）
"""

import csv
import gzip
import shutil
from datetime import datetime, timedelta
from pathlib import Path


LOG_DIR = Path(__file__).parent / "logs"
LOG_DIR.mkdir(exist_ok=True)


class MAKILogger:

    def __init__(self, config: dict):
        self.config   = config
        self._eq_path = LOG_DIR / "maki_eq.log"
        self._tr_path = LOG_DIR / "maki_trend.csv"
        self._proc_path = lambda: LOG_DIR / f"maki_process_{datetime.now():%Y%m%d}.log"
        self._init_trend()

    # ── EQログ（設備・カーネルイベント） ─────────────────
    def eq(self, level: str, msg: str) -> None:
        ts  = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        tag = {"INFO": "ℹ️ ", "WARN": "⚠️ ", "FAULT": "🔴", "EMO": "🚨"}.get(level, "  ")
        line = f"[{ts}] [{level:5s}] {tag} {msg}\n"
        with open(self._eq_path, "a") as f:
            f.write(line)
        print(f"EQ  {line.rstrip()}")

    # ── Processログ（タスク実行ログ） ────────────────────
    def process(self, run_id: str, agent_id: str, event: str,
                tokens: int = 0, score: float = -1.0) -> None:
        ts   = datetime.now().strftime("%H:%M:%S")
        sc   = f" score={score:.2f}" if score >= 0 else ""
        tok  = f" tok={tokens}" if tokens else ""
        line = f"[{ts}] {run_id} | {agent_id} | {event}{tok}{sc}\n"
        with open(self._proc_path(), "a") as f:
            f.write(line)
        print(f"PROC{line.rstrip()}")

    # ── Trendログ（CSV時系列） ───────────────────────────
    def _init_trend(self) -> None:
        if not self._tr_path.exists():
            with open(self._tr_path, "w", newline="") as f:
                csv.writer(f).writerow(
                    ["timestamp", "scan_no", "agents_ready", "agents_sleeping",
                     "emo_active", "total_cost", "ciie_score"])

    def trend(self, scan_no: int, ready: int, sleeping: int,
              emo: bool, cost: int, ciie: float = 0.0) -> None:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(self._tr_path, "a", newline="") as f:
            csv.writer(f).writerow(
                [ts, scan_no, ready, sleeping, int(emo), cost, f"{ciie:.3f}"])

    # ── ローテーション（起動時に古いログを圧縮・削除） ───
    def rotate(self) -> None:
        rotate_days = self.config.get("rotate_days", 30)
        delete_days = self.config.get("delete_after_days", 90)
        now = datetime.now()

        for log_file in LOG_DIR.glob("maki_process_*.log"):
            try:
                date_str = log_file.stem.replace("maki_process_", "")
                file_date = datetime.strptime(date_str, "%Y%m%d")
                age = (now - file_date).days

                if age >= delete_days:
                    gz = log_file.with_suffix(".log.gz")
                    if gz.exists():
                        gz.unlink()
                    log_file.unlink()
                    self.eq("INFO", f"ログ削除: {log_file.name} ({age}日経過)")

                elif age >= rotate_days and not log_file.with_suffix(".log.gz").exists():
                    gz = log_file.with_suffix(".log.gz")
                    with open(log_file, "rb") as f_in, gzip.open(gz, "wb") as f_out:
                        shutil.copyfileobj(f_in, f_out)
                    log_file.unlink()
                    self.eq("INFO", f"ログ圧縮: {log_file.name} → .gz")

            except ValueError:
                pass
