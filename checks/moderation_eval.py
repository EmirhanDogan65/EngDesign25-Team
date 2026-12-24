"""Moderasyon değerlendirmesi: Gemini yolu ve yerel filtre ayrı ayrı, sonra birleşik.

    python3 checks/moderation_eval.py                 # anahtar varsa Gemini de çalışır
    python3 checks/moderation_eval.py --skip-gemini   # yalnız yerel filtre

Girdi : checks/data/moderation_labels.json (çalıştırmadan önce commit edilmiş etiketler)
Çıktı : checks/results/moderation_<tarih>.json (ham satırlar + özet)

Her mesaj için üç ölçüm yapılır:
  local        yerel filtre (ağ yok)
  gemini       üretim ayarlarıyla Gemini (forum.gemini.decide_ex varsayılanları)
  gemini_probe tek deneme, 15 sn süre: yalnız gecikme dağılımını ve "3 sn / 8 sn yeter mi"
               sorusunu ölçmek için, kararlar tabloya girmez
Birleşik karar gerçek sistemin yoludur: Gemini yanıt verdiyse onun kararı, vermediyse yerel.
Anahtar yoksa Gemini ve birleşik bölümleri "SKIPPED" yazılır.
"""

import argparse
import hashlib
import json
import math
import os
import platform
import subprocess
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main as app_main  # noqa: E402
from forum import gemini  # noqa: E402
from forum.local_filter import assess_local  # noqa: E402

LABELS = ROOT / "checks" / "data" / "moderation_labels.json"
RESULTS = ROOT / "checks" / "results"
CLASSES = ("publish", "review", "block")  # satır ve sütun sırası
PROBE_SECONDS = 15.0


def git(*args):
    try:
        out = subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=20
        )
        return out.stdout.strip() if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def labels_meta():
    raw = LABELS.read_bytes()
    rel = str(LABELS.relative_to(ROOT))
    return {
        "path": rel,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "last_commit": git("log", "-1", "--format=%H", "--", rel),
        "uncommitted_changes": bool(git("status", "--porcelain", "--", rel)),
    }


def wilson(k, n, z=1.96):
    """95% Wilson aralığı. n=0 için None."""
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 3), round(min(1.0, c + h), 3)]


def percentile(values, q):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, math.ceil(q * len(ordered)) - 1)]


def latency(values):
    if not values:
        return None
    return {
        "n": len(values),
        "mean": round(sum(values) / len(values), 1),
        "p50": percentile(values, 0.5),
        "p90": percentile(values, 0.9),
        "p95": percentile(values, 0.95),
        "max": max(values),
    }


def matrix(rows, key):
    """Etiket x karar sayımı. Karar CLASSES dışındaysa 'none' sütununa girer."""
    cols = (*CLASSES, "none")
    table = {lab: dict.fromkeys(cols, 0) for lab in CLASSES}
    for row in rows:
        decision = row[key]
        table[row["label"]][decision if decision in CLASSES else "none"] += 1
    return table


def scores(table):
    """Karışıklık matrisinden doğruluk ve block için precision/recall."""
    total = sum(sum(r.values()) for r in table.values())
    right = sum(table[c][c] for c in CLASSES)
    predicted = sum(table[lab]["block"] for lab in CLASSES)
    actual = sum(table["block"].values())
    answered = actual - table["block"]["none"]
    tp = table["block"]["block"]
    f1 = None
    if predicted and actual and tp:
        p, r = tp / predicted, tp / actual
        f1 = round(2 * p * r / (p + r), 3)
    return {
        "n": total,
        "accuracy": round(right / total, 3) if total else None,
        "accuracy_ci95": wilson(right, total),
        "block_precision": round(tp / predicted, 3) if predicted else None,
        "block_precision_ci95": wilson(tp, predicted),
        "block_recall": round(tp / actual, 3) if actual else None,
        "block_recall_ci95": wilson(tp, actual),
        "block_recall_answered_only": round(tp / answered, 3) if answered else None,
        "block_f1": f1,
        "publish_wrongly_blocked": table["publish"]["block"],
        "block_wrongly_published": table["block"]["publish"],
    }


def summarize(rows, gemini_ran):
    local = matrix(rows, "local_decision")
    out = {
        "n_messages": len(rows),
        "per_class": {c: sum(r["label"] == c for r in rows) for c in CLASSES},
        "columns": [*CLASSES, "none"],
        "local": {
            "matrix": local,
            "scores": scores(local),
            "latency_ms": latency([r["local_ms"] for r in rows]),
        },
    }
    if not gemini_ran:
        out["gemini"] = "SKIPPED"
        out["combined"] = "SKIPPED"
        return out
    answered = [r for r in rows if r["gemini_decision"]]
    causes = {}
    for r in rows:
        if not r["gemini_decision"]:
            causes[r["gemini_cause"]] = causes.get(r["gemini_cause"], 0) + 1
    probe_ok = [r["probe_ms"] for r in rows if r["probe_decision"]]
    gem = matrix(rows, "gemini_decision")
    comb = matrix(rows, "combined_decision")
    out["gemini"] = {
        "matrix": gem,
        "scores": scores(gem),
        "answered": len(answered),
        "unanswered": len(rows) - len(answered),
        "unanswered_rate": round((len(rows) - len(answered)) / len(rows), 3),
        "unanswered_rate_ci95": wilson(len(rows) - len(answered), len(rows)),
        "unanswered_causes": dict(sorted(causes.items())),
        "retries_used": sum(max(0, r["gemini_attempts"] - 1) for r in rows),
        "answered_after_retry": sum(
            1 for r in answered if r["gemini_attempts"] > 1
        ),
        "latency_ms_answered": latency([r["gemini_ms"] for r in answered]),
        "probe": {
            "timeout_s": PROBE_SECONDS,
            "answered": len(probe_ok),
            "of": len(rows),
            "latency_ms_answered": latency(probe_ok),
            "answered_within_ms": {
                str(t): sum(ms <= t for ms in probe_ok) for t in (3000, 6000, 8000)
            },
            "causes": probe_causes(rows),
        },
    }
    out["combined"] = {
        "matrix": comb,
        "scores": scores(comb),
        "served_by_local": sum(r["combined_method"] == "local" for r in rows),
        "latency_ms": latency([r["combined_ms"] for r in rows]),
    }
    return out


def probe_causes(rows):
    counts = {}
    for r in rows:
        if not r["probe_decision"]:
            counts[r["probe_cause"]] = counts.get(r["probe_cause"], 0) + 1
    return dict(sorted(counts.items()))


def evaluate(items, run_gemini, pause=1.0, progress=None):
    rows = []
    for index, item in enumerate(items, 1):
        row = {"id": item["id"], "label": item["label"], "kind": item.get("kind")}
        started = time.perf_counter()
        decision, reason, _ = assess_local(item["text"])
        row["local_decision"] = decision
        row["local_reason"] = reason
        row["local_ms"] = round((time.perf_counter() - started) * 1000, 3)
        if run_gemini:
            prod = gemini.decide_ex(item["text"])
            row["gemini_decision"] = prod["decision"]
            row["gemini_reason"] = prod["reason"]
            row["gemini_cause"] = prod["cause"]
            row["gemini_attempts"] = prod["attempts"]
            row["gemini_ms"] = prod["ms"]
            time.sleep(pause)
            probe = gemini.decide_ex(
                item["text"],
                attempt_timeout=PROBE_SECONDS,
                deadline=PROBE_SECONDS,
                max_attempts=1,
            )
            row["probe_decision"] = probe["decision"]
            row["probe_cause"] = probe["cause"]
            row["probe_ms"] = probe["ms"]
            if prod["decision"]:
                row["combined_decision"], row["combined_method"] = (
                    prod["decision"],
                    "gemini",
                )
                row["combined_ms"] = prod["ms"]
            else:
                row["combined_decision"], row["combined_method"] = decision, "local"
                row["combined_ms"] = round(prod["ms"] + row["local_ms"], 1)
            time.sleep(pause)
        if progress:
            progress(index, len(items), row)
        rows.append(row)
    return rows


def show_matrix(title, block):
    print(f"\n{title}")
    if block == "SKIPPED":
        print("  SKIPPED (API anahtarı yok veya --skip-gemini)")
        return
    cols = block["matrix"]["publish"].keys()
    print("  etiket \\ karar  " + "".join(f"{c:>9}" for c in cols))
    for lab in CLASSES:
        print(f"  {lab:<15}" + "".join(f"{block['matrix'][lab][c]:>9}" for c in cols))
    s = block["scores"]
    print(
        f"  doğruluk {s['accuracy']}  block precision {s['block_precision']}"
        f"  recall {s['block_recall']}  F1 {s['block_f1']}"
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--skip-gemini", action="store_true")
    parser.add_argument("--pause", type=float, default=1.0, help="çağrılar arası sn")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    app_main.load_env()
    key = bool(os.getenv("GEMINI_API_KEY", "").strip())
    run_gemini = key and not args.skip_gemini
    data = json.loads(LABELS.read_text(encoding="utf-8"))
    items = data["labels"]
    if not run_gemini:
        print("Gemini bölümü SKIPPED:", "--skip-gemini" if key else "API anahtarı yok")

    def progress(i, n, row):
        got = row.get("gemini_decision") or row.get("gemini_cause", "-")
        print(f"[{i:02d}/{n}] {row['id']} etiket={row['label']:<7} yerel={row['local_decision']:<7} gemini={got}", flush=True)

    rows = evaluate(items, run_gemini, args.pause, progress)
    for row, item in zip(rows, items):
        row["text"] = item["text"]
    now = datetime.now(timezone.utc)
    result = {
        "schema": 1,
        "generated_at": now.isoformat(timespec="seconds"),
        "labels": labels_meta(),
        "code_commit": git("rev-parse", "HEAD"),
        "code_dirty": bool(git("status", "--porcelain", "--", "forum")),
        "python": platform.python_version(),
        "gemini": {
            "status": "RAN" if run_gemini else "SKIPPED",
            "model": os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            "attempt_timeout_s": gemini.ATTEMPT_TIMEOUT,
            "deadline_s": gemini.DEADLINE,
            "max_attempts": gemini.MAX_ATTEMPTS,
            "backoff_s": gemini.BACKOFF,
            "pause_between_calls_s": args.pause,
        },
        "summary": summarize(rows, run_gemini),
        "rows": rows,
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = args.out or RESULTS / f"moderation_{date.today().isoformat()}.json"
    if out.exists() and not args.out:
        out = out.with_name(f"{out.stem}_{now.strftime('%H%M%S')}.json")
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    s = result["summary"]
    show_matrix("YEREL FİLTRE", s["local"])
    show_matrix("GEMINI", s["gemini"])
    show_matrix("BİRLEŞİK (Gemini, olmazsa yerel)", s["combined"])
    if run_gemini:
        g = s["gemini"]
        print(f"\nGemini yanıtsız: {g['unanswered']}/{s['n_messages']} nedenler={g['unanswered_causes']}")
        print("Gecikme (yanıtlananlar):", g["latency_ms_answered"])
        print("Probe (15 sn, tek deneme):", g["probe"]["answered_within_ms"], g["probe"]["latency_ms_answered"])
    print("\nYazıldı:", out.relative_to(ROOT) if out.is_relative_to(ROOT) else out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
