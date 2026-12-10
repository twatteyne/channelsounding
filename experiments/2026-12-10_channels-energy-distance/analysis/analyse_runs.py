"""Per-run validity, energy, timing and per-procedure distance estimates (acquisitions of 2026-12-10).

Usage: python analyse_runs.py <raw_dir> <results_dir>
"""
import json, re, sys, datetime as dt
from pathlib import Path
from collections import Counter
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
import cs_estimators as xc

RAW = Path(sys.argv[1]); OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
IQ = re.compile(r"^(\d);(\d);(\d+);(\d);(-?\d+);(-?\d+);(-?\d+);(-?\d+)$")
NAME = re.compile(r"^(\d{8}-\d{6})_d(\d{4})cm_c(\d+)_tx(-?\d+)_s(\d+)$")

def parse_init(path, t0):
    procs, steps, modes = [], [], []
    for l in open(path, errors="replace"):
        ts, _, b = l.rstrip("\n").partition(" -> ")
        try:
            h, m, s, ms = map(int, ts.split(":"))
        except ValueError:
            continue
        tt = (t0.replace(hour=h, minute=m, second=s, microsecond=ms * 1000) - t0).total_seconds()
        mm = IQ.match(b)
        if mm:
            steps.append([int(x) for x in mm.groups()]); continue
        if b.startswith("MODE;") and b[5:6].isdigit():
            modes.append(tt)
        elif b.startswith("PWR;"):
            f = b.split(";")
            try:
                procs.append(dict(t=tt, counter=int(f[1]), rssi=float(f[3]), steps=np.array(steps, int).reshape(-1, 8)))
            except (ValueError, IndexError):
                pass   # PWR line cut by a LOG line: the procedure is dropped
            steps = []
    return procs, modes

def lpm_split(t, I, fs, V, nproc_span, T):
    k = 10; m = np.convolve(I, np.ones(k) / k, "same")
    sd = np.sqrt(np.maximum(np.convolve(I**2, np.ones(k) / k, "same") - m**2, 0))
    burst = sd > 1.2e-3; low = (~burst) & (m < 1.2e-3); plat = (~burst) & (~low)
    per = nproc_span / T
    r = {}
    for name, msk in (("radio", burst), ("uart", plat), ("fond", low)):
        r[f"t_{name}_ms"] = msk.sum() / fs / (T * per) * 1e3
        r[f"E_{name}_mJ"] = V * I[msk].sum() / fs / (T * per) * 1e3
    return r

runs, procrows = [], []
for meta_p in sorted(RAW.glob("20261210-*_meta.json")):
    stem = meta_p.name[:-10]; mn = NAME.match(stem)
    if not mn: continue
    meta = json.load(open(meta_p)); t0 = dt.datetime.fromisoformat(meta["start_wall"])
    V = meta["lpm"]["volt_mv"] / 1000; fs = meta["lpm"]["freq_hz"]
    procs, modes = parse_init(RAW / f"{stem}_init.txt", t0)
    r = dict(stem=stem, d_m=int(mn.group(2)) / 100, label_ch=int(mn.group(3)), n_pwr=len(procs),
             dur_s=(meta["monotonic_ns"]["stop"] - meta["monotonic_ns"]["start"]) / 1e9)
    if len(procs) < 20:
        r["verdict"] = "rejeté: < 20 procédures"; runs.append(r); print(f"{stem}: {r['verdict']}"); continue
    nch = np.array([len(set(p["steps"][:, 2])) for p in procs])
    ntone = np.array([len(p["steps"]) for p in procs])
    last_mode = modes[-1] if modes else -1
    steady = np.array([p["t"] > last_mode + 0.3 for p in procs])
    dom = Counter(nch[steady]).most_common(1)[0][0]
    keep = steady & (nch == dom) & (ntone == dom)
    kp = [p for p, k in zip(procs, keep) if k]
    c = np.array([p["counter"] for p in kp]); tt = np.array([p["t"] for p in kp])
    span = c[-1] - c[0] + 1 if len(c) > 1 else 1
    rate = (c[-1] - c[0]) / (tt[-1] - tt[0]) if len(c) > 1 and tt[-1] > tt[0] else np.nan
    r.update(real_ch=dom, n_valid=len(kp), n_start72=int((~steady).sum()), counter_span=int(span),
             recv_pct=100 * len(kp) / span, rate_hz=rate, t_first_s=tt[0] if len(tt) else np.nan)
    # energy on the steady window [first valid proc, last valid proc]
    try:
        d = pd.read_csv(RAW / f"{stem}_lpm.csv").to_numpy(); t, I = d[:, 0], d[:, 1]
        w = (t >= tt[0]) & (t <= tt[-1]); T = w.sum() / fs
        r.update(lpm_ok=len(t) > 0, I_mA=I[w].mean() * 1e3, P_mW=V * I[w].mean() * 1e3,
                 E_proc_mJ=V * I[w].mean() / rate * 1e3 if rate == rate else np.nan,
                 **lpm_split(t[w], I[w], fs, V, rate * T, T))
    except Exception as e:
        r.update(lpm_ok=False, lpm_err=str(e)[:60])
    verdict, notes = [], []
    if dom not in (36, 54, 72): verdict.append(f"canaux réels {dom}")
    elif dom != r["label_ch"]: notes.append(f"reclassé c{dom} (étiquette c{r['label_ch']})")
    if len(kp) < 200: verdict.append(f"seulement {len(kp)} procédures valides")
    if r["recv_pct"] < 80: verdict.append(f"{r['recv_pct']:.0f} % reçues")
    elif r["recv_pct"] < 90: notes.append(f"{r['recv_pct']:.0f} % reçues")
    if not (9 < rate < 11): verdict.append(f"rythme {rate:.1f}/s")
    r["verdict"] = ("OK" + (" (" + "; ".join(notes) + ")" if notes else "")) if not verdict else "rejeté: " + "; ".join(verdict)
    runs.append(r)
    if r["verdict"].startswith("OK"):
        for p in kp:
            ni, ns, ok = xc.nordic(p["steps"])
            g, mask = xc.channel_response(p["steps"])
            procrows.append(dict(stem=stem, d_m=r["d_m"], ch=dom, counter=p["counter"], rssi=p["rssi"],
                                 nordic_ifft=ni, nordic_phase_slope=ns, slope=xc.est_slope(g, mask), fft=xc.est_fft(g, mask),
                                 q_not_high=float(np.mean((p["steps"][:, 0] != 0) | (p["steps"][:, 1] != 0)))))
    print(f"{stem}: {r['verdict']}", flush=True) if r["verdict"] != "OK" else None

pd.DataFrame(runs).to_csv(OUT / "runs.csv", index=False)
pd.DataFrame(procrows).to_csv(OUT / "procedures.csv", index=False)
