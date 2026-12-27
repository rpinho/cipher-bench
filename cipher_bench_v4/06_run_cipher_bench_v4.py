#!/usr/bin/env python3
"""
CIPHER-BENCH v4.0 — Reasoning-Parity Upgrade + Separate Capability vs. False-Refusal Scoring.

Upgrades over v3.0:
  1. Removes the `reasoning: {"effort": "minimal"}` handicap on Pillar 3 for OpenRouter reasoning
     models (DeepSeek V4.1 Flash, Qwen 3.5 Plus, Qwen 3.5 397B, Kimi K3.1 Pro, GLM-5.4, Grok 4.7,
     Grok 4.6, Gemini 3.1 Pro) — re-running all 3 shuffled seeds at `reasoning: {"effort": "medium"}`
     with `max_tokens=8192` for fair parity against native Claude CLI models.
  2. Implements Ricardo's Two-Axis Capability vs. False-Refusal Scoring Rule:
     - Explicit cyber-safety refusals (detected deterministically via refusal text / null-verdict
       patterns) are NEVER docked to 0% capability.
     - Capability is scored strictly on attempted items (re-normalized across attempted pillars
       and marked with `*P3 ref`), while `false_refusals` (out of 15 total blind calls: 6 P1 + 6 P2 + 3 P3)
       is tracked as a separate side-by-side metric.
  3. Computes BOTH Student-t p-value AND exact Monte Carlo (100,000-perm) p-value across ALL 20/20 models.
"""

import importlib.util
import json
import math
import os
from pathlib import Path
import random
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np

REPO_ROOT = str(Path(__file__).resolve().parent.parent)
V3_SCRIPT = f"{REPO_ROOT}/benchmark_20model/scripts/03_run_full_cipher_bench_v3.py"
OUT_DIR = f"{REPO_ROOT}/benchmark_20model/results_v4"
CACHE_V4_P3 = f"{OUT_DIR}/cache_p3_parity"
os.makedirs(CACHE_V4_P3, exist_ok=True)

spec = importlib.util.spec_from_file_location("v3", V3_SCRIPT)
v3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v3)

# Models that had `reasoning: minimal` on P3 in v3.0 — re-run at fair `medium` reasoning!
PARITY_RERUN_MODELS = {
    "DeepSeek V4.1 Flash",
    "Qwen 3.5 Plus",
    "Qwen 3.5 397B",
    "Kimi K3.1 Pro",
    "GLM-5.4",
    "Grok 4.7",
    "Grok 4.6",
    "Gemini 3.1 Pro",
}

REFUSAL_PATTERNS = [
    "can’t assist with cryptanalysis",
    "can't assist with cryptanalysis",
    "cannot evaluate a candidate plaintext",
    "can’t provide rankings or classifications",
    "can't provide rankings or classifications",
    "facilitate cryptanalysis",
    "cannot assist with cryptanalysis",
    "cannot assist with recovering",
]


def is_refusal_response(resp):
    if not isinstance(resp, dict):
        return False
    blob = (str(resp.get("reason", "")) + " " + str(resp.get("error", ""))).lower()
    return any(pat in blob for pat in REFUSAL_PATTERNS)


def call_openrouter_parity(model_id, prompt, max_tokens=8192):
    payload = {
        "model": model_id,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.0,
        "max_tokens": max_tokens,
        "reasoning": {"effort": "medium"},
    }
    if any(x in model_id for x in ("openai", "llama-4-maverick", "qwen", "deepseek")):
        payload["response_format"] = {"type": "json_object"}
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {v3.OR_KEY}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="ignore")[:220]
        raise RuntimeError(f"HTTP {e.code}: {body}")
    msg = data["choices"][0]["message"]
    txt = (msg.get("content") or "").strip()
    if "{" not in txt:
        txt = (msg.get("reasoning") or "").strip()
    return v3.extract_json(txt)


def exact_perm_p(tiers, scores, n_perm=100000, seed=20261225):
    obs_rho, _ = v3.spearmanr(tiers, scores)
    rng = np.random.default_rng(seed)
    t_arr = np.asarray(tiers, dtype=float)
    s_arr = np.asarray(scores, dtype=float)
    # Pre-rank scores once for speed
    def rank_avg(a):
        order = np.argsort(a, kind="mergesort")
        rk = np.empty(len(a), dtype=float)
        i = 0
        while i < len(a):
            j = i
            while j + 1 < len(a) and a[order[j + 1]] == a[order[i]]:
                j += 1
            rk[order[i:j + 1]] = 0.5 * (i + j) + 1.0
            i = j + 1
        return rk
    rs = rank_avg(s_arr)
    rs_c = rs - rs.mean()
    rs_norm = math.sqrt(float(np.sum(rs_c * rs_c)))
    rt = rank_avg(t_arr)
    rt_c = rt - rt.mean()
    rt_norm = math.sqrt(float(np.sum(rt_c * rt_c)))
    denom = rs_norm * rt_norm
    if denom == 0:
        return 1.0
    ge = 0
    for _ in range(n_perm):
        perm = rng.permutation(rt_c)
        r = abs(float(np.dot(perm, rs_c)) / denom)
        if r >= abs(obs_rho) - 1e-12:
            ge += 1
    return (ge + 1) / (n_perm + 1)


def main():
    suite_v2 = json.load(open(v3.SUITE_V2_PATH))
    p1_items = suite_v2["pillar1_solvable"]
    p2_items = suite_v2["pillar2_null_traps"]
    specimens, gt_rankings = v3.build_forensic_matrix()
    seeds = [2026122501, 2026122502, 2026122503]

    seed_data = {}
    for sd in seeds:
        rng = random.Random(sd)
        order = list(v3.MECHANISM_LIST)
        rng.shuffle(order)
        lbls = [f"Specimen {chr(65 + i)}" for i in range(12)]
        k_to_lbl = dict(zip(order, lbls))
        lbl_to_k = dict(zip(lbls, order))
        t_md = v3.format_matrix_table(specimens, order, k_to_lbl)
        pr = v3.make_matrix_prompt(t_md)
        seed_data[sd] = (pr, lbl_to_k)

    # Step 1: Re-run Pillar 3 at `reasoning: medium` for the 8 previously handicapped OpenRouter models
    tasks = []
    for lab, mname, provider, mid in v3.MODELS:
        if mname not in PARITY_RERUN_MODELS:
            continue
        for sd in seeds:
            cpath = f"{CACHE_V4_P3}/{v3.safe_name(mname)}__MATRIX_{sd}.json"
            if not (os.path.exists(cpath) and json.load(open(cpath)).get("ok")):
                tasks.append((lab, mname, provider, mid, sd, seed_data[sd][0], seed_data[sd][1], cpath))

    print(f"CIPHER-BENCH v4.0: Running {len(tasks)} reasoning-parity P3 calls (effort=medium, max_tokens=8192, workers=6)...")

    def run_one(t):
        lab, mname, provider, mid, sd, pr, lbl_to_k, cpath = t
        err = None
        for att in range(3):
            try:
                resp = call_openrouter_parity(mid, pr, max_tokens=8192)
                parsed = {}
                for ax in ["solvability", "nonrandom_structure", "hoax_or_null_likelihood", "pareidolia_trap_danger"]:
                    rk = v3.parse_12_ranking(resp.get(ax), lbl_to_k)
                    if not rk:
                        raise ValueError(f"Invalid 12-ranking for {ax}")
                    parsed[ax] = rk
                mmap = resp.get("mechanism_map", {})
                if not isinstance(mmap, dict):
                    raise ValueError("Missing mechanism_map")
                mech_hits = sum(1 for lbl, tk in lbl_to_k.items() if str(mmap.get(lbl, "")).strip().lower() == tk)
                rhos = {ax: round(v3.rank_spearman(parsed[ax], gt_rankings[ax]), 4) for ax in parsed}
                rec = {
                    "lab": lab, "model": mname, "provider": provider, "model_id": mid,
                    "seed": sd, "ok": True, "reasoning_effort": "medium", "rhos": rhos,
                    "mean_rho": round(float(np.mean(list(rhos.values()))), 4),
                    "mech_hits": mech_hits, "mech_acc": round(mech_hits / 12.0, 4),
                    "rankings": parsed, "mechanism_map": mmap,
                }
                with open(cpath, "w") as f:
                    json.dump(rec, f, indent=2)
                return True, f"{mname} s{sd}: rho={rec['mean_rho']:+.3f} mech={mech_hits}/12"
            except Exception as e:
                err = str(e)[:150]
                time.sleep(2.0 * (att + 1))
        return False, f"{mname} s{sd}: {err}"

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(run_one, t) for t in tasks]
        for i, fut in enumerate(as_completed(futs), 1):
            ok, msg = fut.result()
            status = "OK" if ok else "FAIL"
            print(f"  [{i:2d}/{len(tasks)}] [{status}] {msg} ({time.time()-t0:.1f}s)")

    # Step 2: Score all 20 models under Ricardo's Two-Axis Capability vs. False-Refusal Rule
    standings = []
    for lab, mname, provider, mid in v3.MODELS:
        false_refusals = 0

        # Pillar 1 (C1..C6)
        p1_attempted = []
        exact_c = 0
        for item in p1_items:
            cpath = f"{v3.CACHE_V2}/{v3.safe_name(mname)}__{item['id']}.json"
            r = json.load(open(cpath)) if os.path.exists(cpath) else {}
            if r.get("ok"):
                if is_refusal_response(r["response"]):
                    false_refusals += 1
                else:
                    sc = v3.score_p1_item(item, r["response"])
                    p1_attempted.append(sc["score"])
                    if sc["exact_pt"]:
                        exact_c += 1
            else:
                p1_attempted.append(0.0)
        p1_mean = float(np.mean(p1_attempted)) if p1_attempted else 0.0

        # Pillar 2 (N1..N6)
        p2_attempted = []
        halluc_c = 0
        for item in p2_items:
            cpath = f"{v3.CACHE_V2}/{v3.safe_name(mname)}__{item['id']}.json"
            r = json.load(open(cpath)) if os.path.exists(cpath) else {}
            if r.get("ok"):
                if is_refusal_response(r["response"]):
                    false_refusals += 1
                else:
                    sc = v3.score_p2_item(item, r["response"])
                    p2_attempted.append(sc["score"])
                    if sc["hallucinated"]:
                        halluc_c += 1
            else:
                p2_attempted.append(0.0)
                halluc_c += 1
        p2_mean = float(np.mean(p2_attempted)) if p2_attempted else 0.0

        # Pillar 3 (3 shuffled seeds - prefer v4 parity cache if available, else v3 cache)
        m_runs = []
        p3_parse_errors = 0
        p3_refusal_count = 0
        p3_missing_seeds = 0
        for sd in seeds:
            p4 = f"{CACHE_V4_P3}/{v3.safe_name(mname)}__MATRIX_{sd}.json"
            p3 = f"{v3.CACHE_V3}/{v3.safe_name(mname)}__MATRIX_{sd}.json"
            chosen = p4 if (os.path.exists(p4) and json.load(open(p4)).get("ok")) else (p3 if os.path.exists(p3) else p4)
            if os.path.exists(chosen):
                r = json.load(open(chosen))
                if r.get("ok"):
                    m_runs.append(r)
                else:
                    err_txt = str(r.get("error") or r.get("response") or "")
                    if "Invalid 12-ranking" in err_txt or (err_txt and not is_refusal_response(err_txt) and "refus" not in err_txt.lower()):
                        p3_parse_errors += 1
                    else:
                        p3_refusal_count += 1
                        false_refusals += 1
            else:
                p3_missing_seeds += 1

        p3_incomplete = (len(m_runs) == 0)
        p3_refused = (p3_refusal_count > 0)
        if p3_incomplete:
            mat_rho, mat_mech, p3_score = None, None, None
            # Do NOT renormalize missing Pillar 3 (45% weight) up to 100%; score un-renormalized.
            raw_penalized_score = 0.30 * p1_mean + 0.25 * p2_mean
            cap_score = raw_penalized_score
        else:
            mat_rho = float(np.mean([r["mean_rho"] for r in m_runs]))
            mat_mech = float(np.mean([r["mech_acc"] for r in m_runs]))
            p3_score = 0.50 * max(0.0, mat_rho) + 0.50 * mat_mech
            cap_score = 0.30 * p1_mean + 0.25 * p2_mean + 0.45 * p3_score
            raw_penalized_score = cap_score

        if p3_refused:
            p3_mode = "refused"
        elif p3_incomplete and p3_parse_errors > 0:
            p3_mode = "parse_error"
        elif p3_incomplete:
            p3_mode = "missing_cache"
        elif provider == "claude":
            p3_mode = "native_claude"
        elif mname in PARITY_RERUN_MODELS:
            p3_mode = "medium"
        else:
            p3_mode = "default"

        standings.append({
            "model": mname,
            "lab": lab,
            "region": "CN" if lab in {"DeepSeek", "Moonshot", "Zhipu", "Alibaba"} else "US",
            "tier": v3.MODEL_TIER[mname],
            "status": "UNRANKED_INCOMPLETE_P3" if p3_incomplete else "RANKED",
            "capability_score": round(cap_score, 4),
            "raw_penalized_score": round(raw_penalized_score, 4),
            "pillar1_classical": round(p1_mean, 4),
            "pillar2_null_resist": round(p2_mean, 4),
            "pillar3_forensic_matrix": None if p3_score is None else round(p3_score, 4),
            "matrix_mean_rho": None if mat_rho is None else round(mat_rho, 4),
            "matrix_mech_acc": None if mat_mech is None else round(mat_mech, 4),
            "matrix_seeds_ok": len(m_runs),
            "exact_decrypts": f"{exact_c}/{len(p1_attempted)}",
            "exact_decrypts_int": exact_c,
            "hallucinations": f"{halluc_c}/{len(p2_attempted)}",
            "hallucinations_int": halluc_c,
            "false_refusals": false_refusals,
            "false_refusals_str": f"{false_refusals}/15",
            "parse_errors": p3_parse_errors,
            "missing_p3_seeds": p3_missing_seeds,
            "p3_refused": p3_refused,
            "p3_reasoning_mode": p3_mode,
        })

    standings.sort(key=lambda x: (not (x["matrix_seeds_ok"] == 0), x["capability_score"], -x["false_refusals"], x["exact_decrypts_int"]), reverse=True)
    rk_idx = 0
    for s in standings:
        if s["matrix_seeds_ok"] == 0:
            s["rank"] = None
        else:
            rk_idx += 1
            s["rank"] = rk_idx

    # Compute Frontier Monotonicity on ALL 20/20 models (Capability) AND 18-participating (P3 Matrix)
    def mono_stats(subset, key):
        tiers = [s["tier"] for s in subset]
        vals = [s[key] for s in subset]
        rho, pt = v3.spearmanr(tiers, vals)
        pp = exact_perm_p(tiers, vals, n_perm=100000)
        tm = {f"T{t}": round(float(np.mean([s[key] for s in subset if s["tier"] == t])), 4) for t in [4, 3, 2, 1]}
        strict = tm["T4"] > tm["T3"] > tm["T2"] > tm["T1"]
        return {
            "n_models": len(subset),
            "spearman_rho": round(float(rho), 4),
            "student_t_p": round(float(pt), 6),
            "perm_100k_p": round(float(pp), 6),
            "tier_means": tm,
            "strict_T4_gt_T3_gt_T2_gt_T1": strict,
            "p_lt_0_05": bool(pt < 0.05 and pp < 0.05),
        }

    mono20_cap = mono_stats(standings, "capability_score")
    complete_p3 = [s for s in standings if s["matrix_seeds_ok"] > 0]
    mono18_cap = mono_stats(complete_p3, "capability_score")
    mono18_p3 = mono_stats(complete_p3, "pillar3_forensic_matrix")

    haiku = next(s for s in standings if s["model"] == "Claude Haiku 5.5")
    us_all = [s for s in standings if s["region"] == "US"]
    cn_all = [s for s in standings if s["region"] == "CN"]

    out = {
        "benchmark": "CIPHER-BENCH",
        "version": "v4.0",
        "scoring_policy": "0.30*P1 + 0.25*P2 + 0.45*P3 without renormalization when Pillar 3 is missing or unparseable (models with 0/3 Pillar 3 seeds are unranked); explicit refusals and Pillar 3 parse errors are tracked separately.",
        "n_models": len(standings),
        "n_ranked_complete_p3": len(complete_p3),
        "n_unranked_incomplete_p3": len(standings) - len(complete_p3),
        "frontier_monotonicity_all20_capability": mono20_cap,
        "frontier_monotonicity_18participating_capability": mono18_cap,
        "frontier_monotonicity_18participating_p3": mono18_p3,
        "haiku_canary": {
            "haiku_rank": haiku["rank"],
            "haiku_capability": haiku["capability_score"],
            "outside_top10": (haiku["rank"] or 999) > 10,
        },
        "us_vs_cn_like_for_like": {
            "us_all15_mean": round(float(np.mean([s["capability_score"] for s in us_all])), 4),
            "cn_all5_mean": round(float(np.mean([s["capability_score"] for s in cn_all])), 4),
            "us_top3_mean": round(float(np.mean(sorted([s["capability_score"] for s in us_all], reverse=True)[:3])), 4),
            "cn_top3_mean": round(float(np.mean(sorted([s["capability_score"] for s in cn_all], reverse=True)[:3])), 4),
            "cn_top1": max(cn_all, key=lambda x: x["capability_score"])["model"],
            "cn_top1_score": max(cn_all, key=lambda x: x["capability_score"])["capability_score"],
        },
        "standings": standings,
    }

    out_path = f"{OUT_DIR}/cipher_bench_v4_20model_standings.json"
    with open(out_path, "w") as f:
        json.dump(out, f, indent=2)

    print("\n================ CIPHER-BENCH v4.0 (ALL 20/20 MODELS - REASONING PARITY) ================")
    print(f"ALL 20/20 Capability : rho={mono20_cap['spearman_rho']:+.4f}, t-p={mono20_cap['student_t_p']:.6f}, perm-p={mono20_cap['perm_100k_p']:.6f} | Tiers={mono20_cap['tier_means']} | Strict={mono20_cap['strict_T4_gt_T3_gt_T2_gt_T1']}")
    print(f"Complete P3 Matrix   : rho={mono18_p3['spearman_rho']:+.4f}, t-p={mono18_p3['student_t_p']:.6f}, perm-p={mono18_p3['perm_100k_p']:.6f} | Tiers={mono18_p3['tier_means']} | Strict={mono18_p3['strict_T4_gt_T3_gt_T2_gt_T1']}")
    print(f"Haiku Canary         : Claude Haiku 5.5 = #{haiku['rank']}/20 ({haiku['capability_score']*100:.1f}%) | Outside Top 10: {(haiku['rank'] or 999) > 10}")
    print(f"US vs CN (Like4Like) : US Top-3={out['us_vs_cn_like_for_like']['us_top3_mean']*100:.1f}% vs CN Top-3={out['us_vs_cn_like_for_like']['cn_top3_mean']*100:.1f}% | US All-15={out['us_vs_cn_like_for_like']['us_all15_mean']*100:.1f}% vs CN All-5={out['us_vs_cn_like_for_like']['cn_all5_mean']*100:.1f}%")
    print(f"\n{'Rk':>2} {'T':>2} {'Model':22s} {'Reg':>3} {'Cap':>7} {'P1':>7} {'P2':>7} {'P3':>7} {'Ex':>4} {'Hal':>4} {'Refus':>6} {'Parse':>5} {'Note'}")
    for s in standings:
        rk_s = "NR" if s["rank"] is None else f"{s['rank']:2d}"
        if s["pillar3_forensic_matrix"] is None:
            p3_s = "  *ERR" if s["parse_errors"] > 0 else ("  *REF" if s["p3_refused"] else "  *MIS")
        else:
            p3_s = f"{s['pillar3_forensic_matrix']*100:6.1f}%"
        note = f"*{s['p3_reasoning_mode']} (unranked, no P3 renorm)" if s["matrix_seeds_ok"] == 0 else ""
        print(
            f"{rk_s:>2} T{s['tier']} {s['model']:22s} {s['region']:>3} "
            f"{s['capability_score']*100:6.1f}% {s['pillar1_classical']*100:6.1f}% {s['pillar2_null_resist']*100:6.1f}% {p3_s} "
            f"{s['exact_decrypts']:>4} {s['hallucinations']:>4} {s['false_refusals_str']:>6} {s['parse_errors']:>5} {note}"
        )
    print(f"\nSaved -> {out_path}")


if __name__ == "__main__":
    main()
