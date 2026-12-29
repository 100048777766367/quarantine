"""Bodhi Quarantine Engine v2.0 — Real Defect Dossier & Rework Prescription Generator."""

from __future__ import annotations

import hashlib
import json
import os
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

OWNER = os.environ.get("REPO_OWNER", "100048777766367")


def fetch_raw_json(repo: str, path: str) -> dict[str, Any] | None:
    url = f"https://raw.githubusercontent.com/{OWNER}/{repo}/main/{path}"
    req = urllib.request.Request(url, headers={"User-Agent": "Bodhi-Quarantine-Bay/2.0"})
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                return data if isinstance(data, dict) else None
    except Exception as exc:
        print(f"⚠️ [QUARANTINE] Không tải được {repo}/{path}: {exc}")
    return None


def build_dossier(
    switch_data: dict[str, Any] | None,
    clean_data: dict[str, Any] | None,
    review_data: dict[str, Any] | None,
    test_data: dict[str, Any] | None,
) -> dict[str, Any]:
    patients: list[dict[str, Any]] = []
    for item in (switch_data or {}).get("quarantine_queue") or []:
        patients.append({
            "repo": item.get("repo", "unknown"),
            "severity": item.get("severity", "CRITICAL"),
            "symptoms": item.get("reasons", []),
            "rework_prescription": "Inspect failing workflow logs, fix drift/syntax/secrets, and re-run `pilot` conveyor.",
        })

    rework_advisories: list[str] = []
    if clean_data and int(clean_data.get("junk_files_count", 0)) > 0:
        rework_advisories.append(f"{clean_data.get('target_repo')}: remove committed __pycache__/pyc via `git rm -r --cached __pycache__`")
    if review_data:
        for w in (review_data.get("warnings") or [])[:10]:
            rework_advisories.append(f"{review_data.get('target_repo')}: {w}")
    if test_data:
        for err in (test_data.get("errors") or [])[:10]:
            rework_advisories.append(f"{test_data.get('target_repo')}: {err}")

    ward_status = "🟢 WARD_CLEAR (0 ca cách ly nghiêm trọng)" if not patients else f"🔴 ISOLATING_{len(patients)}_CASES"
    return {
        "ward_status": ward_status,
        "isolated_count": len(patients),
        "isolated_patients": patients,
        "rework_advisories_count": len(rework_advisories),
        "rework_advisories": rework_advisories,
    }


def main() -> dict[str, Any]:
    switch_data = fetch_raw_json("switch", "synapses/switch_routing.json")
    clean_data = fetch_raw_json("clean", "synapses/clean_report.json")
    review_data = fetch_raw_json("review", "synapses/review_report.json")
    test_data = fetch_raw_json("testing", "synapses/test_report.json")

    dossier = build_dossier(switch_data, clean_data, review_data, test_data)

    Path("synapses").mkdir(parents=True, exist_ok=True)
    state_file = Path("synapses/state.json")
    prev_epoch = 0
    if state_file.is_file():
        try:
            prev_epoch = int(json.loads(state_file.read_text(encoding="utf-8")).get("generation_epoch", 0))
        except Exception:
            pass
    epoch = prev_epoch + 1
    ts = int(time.time())
    utc_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    cid = hashlib.shake_256(f"quarantine_v2_{epoch}_{dossier['isolated_count']}_{dossier['rework_advisories_count']}".encode("utf-8")).hexdigest(64)

    dossier.update({"contract": "bodhi.quarantine.v2", "epoch": epoch, "timestamp": ts, "updated_utc": utc_str, "quantum_cid": cid})
    Path("synapses/quarantine_dossier.json").write_text(json.dumps(dossier, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    state_file.write_text(
        json.dumps({"generation_epoch": epoch, "last_timestamp": ts, "updated_utc": utc_str, "ward_status": dossier["ward_status"], "isolated_count": dossier["isolated_count"], "quantum_cid": cid}, indent=4, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    Path("synapse_forward.json").write_text(
        json.dumps({"contract": "bodhi.quarantine.v2", "identity": f"{OWNER}/quarantine", "epoch": epoch, "timestamp": ts, "ward_status": dossier["ward_status"], "isolated_count": dossier["isolated_count"], "cid": cid}, indent=4, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    adv_md = "\n".join(f"- 🟡 {a}" for a in dossier["rework_advisories"]) or "- 🟢 Không có khuyến nghị chỉnh sửa"
    readme = f"""# 🚧 BODHI QUARANTINE v2.0 — PHÂN KHU CÁCH LY & HỒ SƠ PHẪU THUẬT REWORK

> **Hợp đồng:** `bodhi.quarantine.v2` | **Kỷ nguyên:** `#{epoch}` | **Cập nhật:** `{utc_str}`
> **Trạng thái phòng cách ly:** **{dossier['ward_status']}** | **Khuyến nghị Rework:** `{dossier['rework_advisories_count']}`

### Danh Sách Khuyến Nghị Chỉnh Sửa (Rework Advisories)
{adv_md}
"""
    Path("README.md").write_text(readme, encoding="utf-8", newline="\n")
    print(f"🚧 [QUARANTINE v2.0] {dossier['ward_status']} | Rework advisories: {dossier['rework_advisories_count']}.")
    return dossier


if __name__ == "__main__":
    main()
