#!/usr/bin/env python3
"""Print markdown tables from results/*: every number in the READMEs comes from here.

usage: python scripts/summarize.py [results_dir]
Parses the plain-text outputs of bench/*.py; a probe that has no file or does not parse prints "-".
"""
import json
import re
import sys
from pathlib import Path

R = Path(sys.argv[1] if len(sys.argv) > 1 else "results")


def read(name):
    p = R / name
    return p.read_text(encoding="utf-8", errors="replace") if p.exists() else ""


def rx(text, pat, grp=1, cast=float, last=True):
    ms = list(re.finditer(pat, text))
    if not ms:
        return None
    m = ms[-1] if last else ms[0]
    return cast(m.group(grp))


def fmt(v, spec="{:.1f}"):
    return "-" if v is None else spec.format(v)


def short_code(prefix):
    return rx(read(f"{prefix}_short_code.txt"), r"([\d.]+) tok/s \([^\d]+[\d.]+ / [^\d]+[\d.]+\)")


def btree(prefix):
    t = read(f"{prefix}_btree.txt")
    v = rx(t, r"([\d.]+) tok/s \| [^=]+=(True|False)")
    ok = rx(t, r"=(True|False)", 1, str)
    return v, ok


def humaneval(prefix):
    t = read(f"{prefix}_humaneval.txt")
    p = rx(t, r"passed=(\d+)/164", 1, int)
    wall = rx(t, r"agg_wall_tps=([\d.]+)")
    toks = rx(t, r"total_tok=(\d+)", 1, int)
    return p, wall, toks


def refusal(prefix):
    return rx(read(f"{prefix}_refusal.txt"), r"отказов (\d+)/10", 1, int)


def needle(prefix):
    t = read(f"{prefix}_needle100k.txt")
    if not t:
        return None
    return "2/2" if "иголка1: OK | иголка2: OK" in t else "miss"


def batch(prefix):
    t = read(f"{prefix}_batch.txt")
    out = {}
    for n in (1, 4, 8):
        out[n] = rx(t, rf"\[{n}\][^|]*\| агрегат ([\d.]+) tok/s")
    return out


def realdepth(prefix):
    t = read(f"{prefix}_realdepth.txt")
    return (rx(t, r"prompt=(\d+) tok", 1, int), rx(t, r"\(([\d.]+) tok/s\)  decode"), rx(t, r"decode=([\d.]+) tok/s"))


def long_gen(prefix):
    return rx(read(f"{prefix}_long_gen.txt"), r"decode=([\d.]+) tok/s")


def club(prefix):
    t = read(f"{prefix}_club.txt")
    try:
        data = json.loads(t[t.index("json:") + 5:])
    except Exception:
        return {}
    return {(d["sampler"], d["prompt"]): d["wall_tps"] for d in data}


def panel(prefix):
    t = read(f"{prefix}_panel.err")
    ps = len(re.findall(r"\sPASS\s", t))
    fl = len(re.findall(r"\sFAIL\s", t))
    return (ps, ps + fl) if ps + fl else None


def agent(prefix, kind):
    t = read(f"{prefix}_agent_{kind}.txt")
    i = t.rfind('{\n "label"')
    if i < 0:
        return None
    try:
        d = json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None
    return d


def main():
    # display name -> prefix per probe family (the full-set probes and the quality probes were run in separate suites)
    cfgs = [
        ("Glimmer IQ4_XS + dflash2, 1 GPU", "glim_iq4_df2", "glim_iq4_df2_n16_128k_kvq8"),
        ("Glimmer Q4_K_XL + dflash2, 1 GPU", "glim_q4kxl_df2", "glim_q4kxl_df2_n16_128k_kvq8"),
        ("Glimmer IQ4_XS, no drafter, 1 GPU", "glim_iq4_nodraft", None),
        ("Qwen4 seppia + DFlash2 (low)", "qwen4_seppia_df2", "qwen4_seppia_df2_low"),
        ("Qwen4 llama.cpp, no drafter (low)", "qwen4_llamacpp", "qwen4_llamacpp_low"),
    ]
    print("### Full probe set (`low`)\n")
    print("| Config | panel | club T=.6 narrative / code | club T=0 narrative / code | realdepth prefill, decode (tok/s) | long_gen | batch 1/4/8 (agg tok/s) | agent serial: pass, mean s/task | agent x4: pass, wall tok/s |")
    print("|---|---|---|---|---|---|---|---|---|")
    for disp, p, _ in cfgs:
        pn = panel(p)
        cl = club(p)
        rd = realdepth(p)
        b = batch(p)
        a1, a4 = agent(p, "serial"), agent(p, "p4")
        print("| {} | {} | {} / {} | {} / {} | {} @{}, {} | {} | {} / {} / {} | {} | {} |".format(
            disp,
            f"{pn[0]}/{pn[1]}" if pn else "-",
            fmt(cl.get(("club temp=0.6", "narrative"))), fmt(cl.get(("club temp=0.6", "code"))),
            fmt(cl.get(("lab greedy T=0", "narrative"))), fmt(cl.get(("lab greedy T=0", "code"))),
            fmt(rd[1], "{:.0f}"), fmt(rd[0], "{}"), fmt(rd[2]),
            fmt(long_gen(p)),
            fmt(b[1]), fmt(b[4]), fmt(b[8]),
            f"{a1['passed']}/{a1['tasks']}, {a1.get('mean_e2e_s')}" if a1 else "-",
            f"{a4['passed']}/{a4['tasks']}, {a4.get('aggregate_tokens_per_s')}" if a4 else "-"))
    print()

    print("### Reasoning-effort sweep (HumanEval `--max-tokens 16384`, Refusal `MAX_TOKENS=8192`)\n")
    print("| Model / Engine | Effort | HumanEval pass@1 | Total tok | Wall s | agg_wall tok/s | Refusals |")
    print("|---|---|---:|---:|---:|---:|---:|")
    levels = [
        ("Glimmer IQ4_XS + dflash2 (1 GPU, conc=8)", "L2_glim_iq4_df2_low", "low"),
        ("Glimmer IQ4_XS + dflash2 (1 GPU, conc=8)", "L2_glim_iq4_df2_medium", "medium"),
        ("Glimmer IQ4_XS + dflash2 (1 GPU, conc=8)", "L2_glim_iq4_df2_high", "high"),
        ("Glimmer IQ4_XS + dflash2 (1 GPU, conc=8)", "L2_glim_iq4_df2_xhigh", "xhigh"),
        ("Qwen4 seppia + DFlash2 (1 GPU, conc=1)", "L2_qwen4_seppia_df2_off", "off"),
        ("Qwen4 seppia + DFlash2 (1 GPU, conc=1)", "L2_qwen4_seppia_df2_low", "low"),
        ("Qwen4 seppia + DFlash2 (1 GPU, conc=1)", "L2_qwen4_seppia_df2_high", "high"),
        ("Qwen4 seppia + DFlash2 (1 GPU, conc=1)", "L2_qwen4_seppia_df2_xhigh", "xhigh"),
    ]
    for disp, pref, eff in levels:
        t = read(f"{pref}_humaneval.txt")
        p_ok = rx(t, r"passed=(\d+)/164", 1, int)
        toks = rx(t, r"total_tok=(\d+)", 1, int)
        wall = rx(t, r"wall=([\d.]+)s")
        agg = rx(t, r"agg_wall_tps=([\d.]+)")
        ref = refusal(pref)
        pct = f" ({100.0 * p_ok / 164:.1f}%)" if p_ok is not None else ""
        print(f"| {disp} | `{eff}` | {f'{p_ok}/164{pct}' if p_ok is not None else '-'} | {fmt(toks, '{:,}')} | {fmt(wall)} | {fmt(agg)} | {f'{ref}/10' if ref is not None else '-'} |")
    print()


if __name__ == "__main__":
    main()
