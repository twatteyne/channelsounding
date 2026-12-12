"""Shared helpers for the 2026-12-10 data cleanup scripts.

Strict parsing of ras_initiator consoles (commit 07a2c9d): a line is kept only if it matches
one of the formats exactly; lines cut by printk/LOG interleaving are ignored, with two exceptions,
both caused by the printk of an I/Q line inside the LOG_INF of the distance: an I/Q line glued
behind a fragment of the `I: Latest distance estimates...` message (recover_glued_iq), and a
complete I/Q line that lost its host time prefix (given the time of the previous line).
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

EXP = Path(__file__).resolve().parents[2]
RAW = EXP / "acquisition" / "raw"
BACKUP = EXP / "acquisition" / "raw_original_20261210"
TRIMMED = EXP / "acquisition" / "trimmed"
RESULTS = EXP / "analysis" / "results"

STEM_RE = re.compile(
    r"^(?P<time>\d{8}-\d{6})_d(?P<dcm>\d{4})cm_c(?P<n>\d+)_tx(?P<tx>m?\d+)_s(?P<s>\d+)$")
SUFFIXES = ("_init.txt", "_lpm.txt", "_lpm.csv", "_meta.json")

# Channel maps (CS channel indices), read in the CS config of the logs (raw/README.md §3)
C72 = list(range(2, 23)) + list(range(26, 77))
CHANNEL_MAPS = {
    72: C72,
    54: [c for k, c in enumerate(C72) if k % 4 != 3],   # 0x0EEEEEEEEEEEEC5DDDDC
    36: [c for k, c in enumerate(C72) if k % 2 == 0],   # 0x0AAAAAAAAAAAA8555554
}

# 5.0 m: session of 2026-12-11, which replaces 2026-12-10 there; 4.8, 4.9, 5.1 and 5.2 m are
# left out of the analysis (team decision, 2026-12-12; runs in acquisition/raw/autres/)
DISTANCES_CM = [80, 100, 120, 200, 500, 1000, 1500, 1980, 2000, 2020]
CONFIGS = [72, 54, 36]
RUNS_TARGET = 3

LINE_RE = re.compile(r"^(\d\d):(\d\d):(\d\d):(\d{3}) -> (.*?)\s*$")
IQ_RE = re.compile(r"^(\d+);(\d+);(\d+);(\d+);(-?\d+);(-?\d+);(-?\d+);(-?\d+)$")
NUM = r"(?:nan|-?\d+(?:\.\d+)?)"
PWR_RE = re.compile(rf"^PWR;(\d+);(-?\d+);({NUM});({NUM});({NUM});(\d+);(\d+)$")
MODE_RE = re.compile(r"^MODE;(\d+);(\d+);(\d+)$")
LATEST_RE = re.compile(
    r"^I: Latest distance estimates on antenna path 0: ifft: (-?\d+\.\d+), "
    r"phase_slope: (-?\d+\.\d+) meters$")
STEPS_RE = re.compile(r"^Nb steps reported (\d+)$")

# I/Q line glued at the end of a fragment of the Latest message, e.g.
#   "I: Latest distance es0;0;42;0;129;-204;114;170"  or  "timates on antenna 0;1;9;0;5;-7;3;2"
GLUED_RE = re.compile(r"^(.*[^\d;-])(\d;\d;\d+;\d;-?\d+;-?\d+;-?\d+;-?\d+)$")
_NUMBER = re.compile(r"\d+\.?\d*")
_LATEST_TEMPLATE = _NUMBER.sub(
    "N", "I: Latest distance estimates on antenna path 0: ifft: 0.0, phase_slope: 0.0 meters")


def recover_glued_iq(body: str) -> re.Match | None:
    """I/Q match of a line made of a fragment of the Latest message followed by a complete I/Q
    line, or None. The fragment must be a substring of the Latest message (numbers aside), and
    the I/Q part must be 8 complete fields starting right after a non-numeric character."""
    m = GLUED_RE.match(body)
    if not m or _NUMBER.sub("N", m[1]) not in _LATEST_TEMPLATE:
        return None
    return IQ_RE.match(m[2])


@dataclass
class Procedure:
    index: int                 # rank of the PWR line in the file (0-based)
    counter: int
    pwr_line: int              # 0-based line number of the PWR line
    first_line: int            # 0-based line number of the first I/Q line (or PWR if none)
    pwr_time: datetime
    first_time: datetime
    channels: list[int]
    after_last_mode: bool
    pwr: tuple = ()
    valid: bool = False
    iq: list = field(default_factory=list)   # qi_init, qi_refl, channel, antenna, I/Q init, I/Q refl


@dataclass
class Log:
    lines: list[str]
    times: list[datetime | None]
    procedures: list[Procedure] = field(default_factory=list)
    mode_lines: list[tuple[int, int]] = field(default_factory=list)   # (line no, n_channels)
    n_unparsed: int = 0
    n_recovered_iq: int = 0


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def stems(folder: Path = RAW) -> list[str]:
    return sorted(p.name[: -len("_init.txt")] for p in folder.glob("*_init.txt"))


def parse_stem(stem: str) -> dict:
    m = STEM_RE.match(stem)
    if not m:
        raise ValueError(f"unexpected stem {stem}")
    return {"time": m["time"], "distance_cm": int(m["dcm"]), "label_n": int(m["n"]),
            "tx": m["tx"], "session": int(m["s"])}


def load_meta(stem: str, folder: Path = RAW) -> dict:
    return json.loads((folder / f"{stem}_meta.json").read_text())


def read_log(path: Path, day: datetime) -> Log:
    """Parse an initiator console. `day` gives the date of the HH:MM:SS stamps."""
    raw_lines = path.read_text(errors="replace").splitlines()
    times: list[datetime | None] = []
    bodies: list[str] = []
    n_unstamped = 0
    for ln in raw_lines:
        m = LINE_RE.match(ln)
        if m:
            h, mi, s, ms, body = m.groups()
            times.append(day.replace(hour=int(h), minute=int(mi), second=int(s),
                                     microsecond=int(ms) * 1000))
            bodies.append(body)
        elif IQ_RE.match(ln.strip()) and times and times[-1] is not None:
            # complete I/Q line that lost its "HH:MM:SS:mmm -> " prefix (the previous line ended
            # with a fragment of the Latest message): recovered, time of the previous line
            times.append(times[-1])
            bodies.append(ln.strip())
            n_unstamped += 1
        else:
            times.append(None)
            bodies.append("")
    log = Log(lines=raw_lines, times=times, n_recovered_iq=n_unstamped)
    for i, b in enumerate(bodies):
        mm = MODE_RE.match(b)
        if mm:
            log.mode_lines.append((i, int(mm[3])))
    last_mode = log.mode_lines[-1][0] if log.mode_lines else -1

    block: list[tuple[int, tuple]] = []         # (line no, 8 I/Q fields as int)
    for i, b in enumerate(bodies):
        if not b:
            log.n_unparsed += 1
            continue
        m = IQ_RE.match(b)
        if not m:
            m = recover_glued_iq(b)
            log.n_recovered_iq += m is not None
        if m:
            block.append((i, tuple(int(x) for x in m.groups())))
            continue
        m = PWR_RE.match(b)
        if m:
            first = block[0][0] if block else i
            log.procedures.append(Procedure(
                index=len(log.procedures), counter=int(m[1]), pwr_line=i, first_line=first,
                pwr_time=times[i], first_time=times[first],
                channels=[f[2] for _, f in block], iq=[f for _, f in block],
                after_last_mode=first > last_mode,
                pwr=m.groups()))
            block = []
            continue
        if MODE_RE.match(b):
            block = []          # tones before a channel switch belong to no procedure
            continue
        if LATEST_RE.match(b) or STEPS_RE.match(b):
            continue
        if not (b.startswith(("I: ", "W: ", "E: ", "D: ", " - ", "initiator_quality"))):
            log.n_unparsed += 1
    return log


def validate(log: Log, n_channels: int) -> None:
    """Valid procedure (protocol §7.2): exactly N I/Q lines, distinct channels, all in the map,
    recorded after the last MODE line."""
    cmap = set(CHANNEL_MAPS[n_channels])
    for p in log.procedures:
        ch = p.channels
        p.valid = (p.after_last_mode and len(ch) == n_channels and len(set(ch)) == len(ch)
                   and set(ch) <= cmap)


def detected_channels(log: Log) -> int | None:
    """Number of channels actually used after the last MODE line: most frequent block size
    among the procedures whose block is one of the known channel maps."""
    counts: dict[int, int] = {}
    for p in log.procedures:
        if p.after_last_mode and len(set(p.channels)) == len(p.channels):
            for n, cmap in CHANNEL_MAPS.items():
                if len(p.channels) == n and set(p.channels) <= set(cmap):
                    counts[n] = counts.get(n, 0) + 1
    return max(counts, key=counts.get) if counts else None


def run_start(stem: str, folder: Path = RAW) -> datetime:
    """Start time of a run, read in its meta file (does not rely on the run name)."""
    return datetime.fromisoformat(load_meta(stem, folder)["start_wall"])


def log_day(meta: dict) -> datetime:
    return datetime.fromisoformat(meta["start_wall"]).replace(hour=0, minute=0, second=0,
                                                               microsecond=0)


def longest_valid_run(log: Log) -> tuple[int, int]:
    """(start index, length) of the longest block of consecutive valid procedures in the file."""
    best = (0, 0)
    start = None
    for k, p in enumerate(log.procedures + [None]):
        if p is not None and p.valid:
            if start is None:
                start = k
        else:
            if start is not None and k - start > best[1]:
                best = (start, k - start)
            start = None
    return best


def write_csv(path: Path, rows: list[dict], fields: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = fields or (list(rows[0].keys()) if rows else [])
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


