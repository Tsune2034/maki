"""
MAKI — MA Agent Kernel Intelligence
maki_agent.py: 実エージェント（LLM接続）

ma_runtime.pyのrun_with_c_contact()を流用し、
MAKIカーネルのインターフェースに合わせてラップする。
"""

import sys, os, json, re, time, urllib.request, subprocess
from pathlib import Path
from datetime import datetime

# ma_runtime.pyのパスを追加
sys.path.insert(0, str(Path(__file__).parent.parent))

OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "")

# ── LLM呼び出し（ma_runtime.pyと同じパターン） ────────────
def _call_openrouter(system_prompt: str, user_prompt: str) -> tuple[str, int]:
    if not OPENROUTER_API_KEY:
        raise RuntimeError("OPENROUTER_API_KEY未設定")
    body = json.dumps({
        "model": "openai/gpt-4o",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ],
        "max_tokens": 400,
    }).encode()
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type":  "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read())
    content = data["choices"][0]["message"]["content"]
    tokens  = data.get("usage", {}).get("total_tokens", len(content.split()) * 2)
    return content, tokens


def _call_gemini(system_prompt: str, user_prompt: str) -> tuple[str, int]:
    full = f"{system_prompt}\n\nTask: {user_prompt}"
    r = subprocess.run(
        ["gemini", "-y", "-p", full],
        capture_output=True, text=True, timeout=120,
    )
    out = r.stdout.strip() or r.stderr.strip() or "エラー: 出力なし"
    tokens = len(out.split()) * 2
    return out, tokens


# ── MAKIエージェント実行（C接点切替付き） ─────────────────
def execute_agent(agent_ctx, user_prompt: str) -> dict:
    """
    Returns:
      {
        "output": str,
        "tokens": int,
        "contact": "A" or "B",
        "success": bool,
        "elapsed": float,
      }
    """
    skill_path = Path(__file__).parent / "skills" / f"{agent_ctx.persona.split(':')[0].strip()}.md"
    system_prompt = (
        skill_path.read_text(encoding="utf-8")
        if skill_path.exists()
        else f"あなたは{agent_ctx.persona}として動作するAIエージェントです。簡潔に答えてください。"
    )

    t0 = time.time()

    # A接点（OpenRouter）試行
    if agent_ctx.contact_point in ("A",):
        try:
            out, tokens = _call_openrouter(system_prompt, user_prompt)
            if len(out.strip()) >= 5:
                return {
                    "output":  out,
                    "tokens":  tokens,
                    "contact": "A",
                    "success": True,
                    "elapsed": time.time() - t0,
                }
        except Exception as e:
            print(f"  [MAKI] {agent_ctx.agent_id} A接点失敗 → C接点切替 ({e.__class__.__name__})")
            agent_ctx.switch_contact("B", reason=str(e))

    # B接点（Gemini CLI）フォールバック
    try:
        out, tokens = _call_gemini(system_prompt, user_prompt)
        return {
            "output":  out,
            "tokens":  tokens,
            "contact": "B",
            "success": True,
            "elapsed": time.time() - t0,
        }
    except Exception as e:
        return {
            "output":  f"ERROR: {e}",
            "tokens":  0,
            "contact": "EMO",
            "success": False,
            "elapsed": time.time() - t0,
        }
