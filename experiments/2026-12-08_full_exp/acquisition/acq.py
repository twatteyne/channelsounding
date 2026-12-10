#!/usr/bin/env python3
"""Synchronized acquisition: nRF54L15 serial logs (initiator, reflector) + LPM01A current.

All streams start and stop together. One run = one distance / configuration.

Outputs (in --out, default ./raw), file stem = AAAAMMJJ-HHMMSS_dXXXXcm_<variant>:
  <stem>_init.txt   initiator console, "HH:MM:SS:mmm -> <line>" (same format as the
                    VS Code serial monitor, so existing parsers keep working)
  <stem>_refl.txt   reflector console (if --refl)
  <stem>_lpm.txt    raw LPM01A stream (unmodified)
  <stem>_lpm.csv    t_s,current_a  (t_s = sample index / freq, 0 = LPM "start" ack)
  <stem>_meta.json  ports, settings, start/stop times (wall + monotonic), counters
and one line appended to manifest.csv.

Synchronization is software only (USB latency, a few ms to tens of ms): good to
associate a run with its energy, not to cut energy per procedure. For that, use a
GPIO toggled by the firmware (protocol section 9, F6).

Examples:
  python acq.py --init /dev/ttyACM1 --refl /dev/ttyACM3 --lpm /dev/ttyACM0 \
      --variant c72_tx0_s1 --distance-cm 500 --procedures 200
  python acq.py --init /dev/ttyACM1 --lpm /dev/ttyACM0 --variant c72_tx0_s1 --interactive
"""

import argparse
import csv
import datetime as dt
import hashlib
import json
import re
import signal
import sys
import threading
import time
from pathlib import Path

import serial  # pyserial

# One line per processed procedure: "PWR;<counter>;" (ras_initiator) or
# "PROC;<counter>;" (ras_initiator_oneline). The PROC header line does not match.
# Counters keep the "pwr" name so manifest.csv columns stay unchanged.
PWR_RE = re.compile(rb"^(?:PWR|PROC);(\d+);")
DROP_RE = re.compile(rb"Ranging data dropped|Dropped subevent results")
ABORT_RE = re.compile(rb"aborted")
SAMPLE_RE = re.compile(rb"^(\d+)-(\d+)$")  # LPM01A ascii_dec: 6409-07 -> 6409e-7 A


def now_prefix():
    t = dt.datetime.now()
    return f"{t:%H:%M:%S}:{t.microsecond // 1000:03d} -> ".encode()


class NrfLogger(threading.Thread):
    """Reads a nRF console line by line; writes lines only while `recording` is set."""

    def __init__(self, name, port, baud, rtscts=False):
        super().__init__(daemon=True, name=name)
        self.rtscts = rtscts
        self.ser = serial.Serial(port, baud, timeout=0.05, rtscts=rtscts)
        self.recording = threading.Event()
        self.stop_flag = threading.Event()
        self.fh = None
        self.lock = threading.Lock()
        # monotonic time of the last PWR/PROC line, recorded or not (see wait_first_procedure)
        self.last_proc_mono = None
        self.reset_counters()

    def reset_counters(self):
        self.n_lines = self.n_pwr = self.n_drop = self.n_abort = self.n_reconnect = 0
        self.first_counter = self.last_counter = None

    def open(self, path):
        with self.lock:
            self.reset_counters()
            self.fh = open(path, "wb")

    def close(self):
        with self.lock:
            if self.fh:
                self.fh.close()
                self.fh = None

    def _reopen(self):
        """The DK's J-Link re-enumerates if its supply is cut: wait and reopen the same path."""
        port, baud = self.ser.port, self.ser.baudrate
        try:
            self.ser.close()
        except Exception:
            pass
        print(f"\nwarning: {self.name}: port {port} lost, waiting for it to come back...",
              file=sys.stderr)
        self.n_reconnect += 1
        while not self.stop_flag.is_set():
            time.sleep(0.5)
            try:
                self.ser = serial.Serial(port, baud, timeout=0.05, rtscts=self.rtscts)
                print(f"\n{self.name}: port {port} back", file=sys.stderr)
                return
            except (serial.SerialException, OSError):
                continue

    def run(self):
        self._buf = b""
        while not self.stop_flag.is_set():
            try:
                data = self.ser.read(4096)
            except (serial.SerialException, OSError):
                self._reopen()
                continue
            if not data:
                continue
            self._buf += data
            *lines, self._buf = self._buf.split(b"\n")
            if any(PWR_RE.match(raw) for raw in lines):
                self.last_proc_mono = time.monotonic()
            if not self.recording.is_set():
                continue
            with self.lock:
                if not self.fh:
                    continue
                for raw in lines:
                    line = raw.rstrip(b"\r")
                    self.fh.write(now_prefix() + line + b"\n")
                    self.n_lines += 1
                    m = PWR_RE.match(line)
                    if m:
                        self.n_pwr += 1
                        c = int(m.group(1))
                        self.first_counter = c if self.first_counter is None else self.first_counter
                        self.last_counter = c
                    elif DROP_RE.search(line):
                        self.n_drop += 1
                    elif ABORT_RE.search(line):
                        self.n_abort += 1
        self.ser.close()


class Lpm01a(threading.Thread):
    """Drives an X-NUCLEO-LPM01A over its virtual COM port (ascii_dec format)."""

    def __init__(self, port, baud, freq, volt_mv, extra_cmds):
        super().__init__(daemon=True, name="lpm")
        self.ser = serial.Serial(port, baud, timeout=0.05)
        self.freq, self.volt_mv, self.extra_cmds = freq, volt_mv, extra_cmds
        self.stop_flag = threading.Event()
        self.acquiring = threading.Event()
        self.ack = threading.Event()
        self.last_resp = b""
        self.lock = threading.Lock()
        self.raw = self.csvw = self.csvf = None
        self.n = 0
        self.sum_a = 0.0

    # -- control -------------------------------------------------------------
    def cmd(self, text, timeout=2.0):
        self.ack.clear()
        self.ser.write(text.encode() + b"\n")
        if not self.ack.wait(timeout):
            raise RuntimeError(f"LPM01A: no answer to '{text}'")
        low = self.last_resp.lower()
        if b"error" in low or b"nack" in low:
            raise RuntimeError(f"LPM01A: '{text}' -> {self.last_resp.decode(errors='replace')}")
        return self.last_resp

    def try_cmd(self, text):
        try:
            r = self.cmd(text)
            print(f"LPM01A: {text} -> {r.decode(errors='replace')}")
            return True
        except RuntimeError as e:
            print(f"warning: {e}", file=sys.stderr)
            return False

    def volt_get_mv(self):
        """Supply voltage reported by 'volt get' ("ack volt get 2980-03" = 2.980 V), or None."""
        try:
            m = re.search(rb"volt get (\d+)-(\d+)", self.cmd("volt get"))
        except RuntimeError:
            return None
        return int(m.group(1)) * 10.0 ** (3 - int(m.group(2))) if m else None

    def configure(self):
        # Tested on 2026-12-10 (DK powered by the LPM01A): 'htc' and 'volt get' keep the
        # target powered; 'volt <x>' switches it off until 'pwr on'; 'hrc' switches it off
        # and the voltage setting is lost (back to ~3 V). Each cut reboots the nRF54L15
        # and its debug probe, so 'volt' is only sent when the voltage is not right.
        self.cmd("htc")
        cur = self.volt_get_mv()
        if cur is None or abs(cur - self.volt_mv) > 50:
            print(f"LPM01A: supply {cur if cur is None else round(cur)} mV -> {self.volt_mv} mV "
                  "(the target restarts)")
            self.cmd(f"volt {self.volt_mv}m")
        else:
            print(f"LPM01A: supply already at {cur:.0f} mV, not set again (no restart)")
        # Keep the target powered: by default ('pwr auto') the LPM01A switches the
        # target off when the host takes control and after each acquisition, which
        # reboots the nRF54L15 and breaks the CS connection (seen on 2026-12-08).
        self.try_cmd("pwr on")
        self.try_cmd("pwrend on")
        self.cmd("format ascii_dec")
        self.cmd(f"freq {self.freq}")
        self.cmd("acqtime 0")  # infinite, stopped by 'stop'
        for c in self.extra_cmds:
            self.cmd(c)

    def open(self, raw_path, csv_path):
        with self.lock:
            self.raw = open(raw_path, "wb")
            self.csvf = open(csv_path, "w", newline="")
            self.csvw = csv.writer(self.csvf)
            self.csvw.writerow(["t_s", "current_a"])
            self.n, self.sum_a = 0, 0.0

    def start_acq(self):
        self.acquiring.set()
        self.cmd("start")

    def stop_acq(self):
        try:
            self.cmd("stop", timeout=3.0)
        finally:
            self.acquiring.clear()

    def close(self):
        with self.lock:
            for f in (self.raw, self.csvf):
                if f:
                    f.close()
            self.raw = self.csvf = self.csvw = None

    def release(self):
        try:
            self.cmd("hrc")
        except RuntimeError as e:
            print(f"warning: {e}", file=sys.stderr)

    # -- reader --------------------------------------------------------------
    def run(self):
        buf = b""
        while not self.stop_flag.is_set():
            data = self.ser.read(65536)
            if not data:
                continue
            buf += data
            *lines, buf = buf.split(b"\n")
            with self.lock:
                if self.raw and self.acquiring.is_set():
                    self.raw.write(b"\n".join(lines) + b"\n")
                for raw in lines:
                    line = raw.strip(b"\r\x00 ")
                    m = SAMPLE_RE.match(line)
                    if m:
                        if self.csvw and self.acquiring.is_set():
                            a = int(m.group(1)) * 10.0 ** (-int(m.group(2)))
                            self.csvw.writerow([f"{self.n / self.freq:.6f}", f"{a:.4e}"])
                            self.n += 1
                            self.sum_a += a
                    elif line:
                        low = line.lower()
                        # 'stop' is answered by "PowerShield > Acquisition completed"
                        # (no "ack stop"), seen on the real LPM01A on 2026-12-08
                        if (b"ack" in low or b"ok" in low or b"error" in low
                                or b"acquisition completed" in low):
                            self.last_resp = line
                            self.ack.set()
        self.ser.close()


def sha16(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


MANIFEST_COLS = ["file", "role", "distance_m", "variant", "start_time_local", "end_time_local",
                 "duration_s", "n_lines", "n_pwr_lines", "n_dropped_procedures",
                 "n_aborted_lines", "first_counter", "last_counter", "lpm_samples",
                 "lpm_mean_current_a", "sha256_16", "note"]


def append_manifest(path, rows):
    new = not path.exists()
    with open(path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=MANIFEST_COLS)
        if new:
            w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in MANIFEST_COLS})


def wait_first_procedure(init, timeout_s):
    """Wait for a new PWR/PROC line from the initiator, i.e. CS procedures running.

    After a reboot (LPM01A 'htc', reset, reflashing) the initiator prints nothing until it
    is connected to the reflector: starting the run before gives an empty log.
    Returns True when a procedure arrived, False on Ctrl+C or timeout (0 = no timeout).
    """
    t_start = time.monotonic()
    if init.last_proc_mono is not None and init.last_proc_mono > t_start - 1.0:
        return True
    stop = threading.Event()
    old = signal.signal(signal.SIGINT, lambda *_: stop.set())
    try:
        while not stop.is_set():
            if init.last_proc_mono is not None and init.last_proc_mono > t_start:
                print(f"\r  initiator ready after {time.monotonic() - t_start:.1f} s".ljust(90))
                return True
            el = time.monotonic() - t_start
            if timeout_s and el >= timeout_s:
                print(f"\nno procedure from the initiator after {timeout_s:.0f} s: run not started "
                      "(is LED0 on? reset the reflector)", file=sys.stderr)
                return False
            print(f"\r  waiting for the first procedure (PWR/PROC line), {el:5.1f} s "
                  "[LED0 on? Ctrl+C = cancel]", end="", flush=True)
            time.sleep(0.2)
        print("\nrun cancelled", file=sys.stderr)
        return False
    finally:
        signal.signal(signal.SIGINT, old)


def one_run(args, loggers, lpm, distance_cm, note=""):
    init = loggers.get("init")
    if init and args.wait_timeout >= 0 and not wait_first_procedure(init, args.wait_timeout):
        return None
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    start_wall = dt.datetime.now()
    stem = f"{start_wall:%Y%m%d-%H%M%S}_d{distance_cm:04d}cm_{args.variant}"
    paths = {role: out / f"{stem}_{role}.txt" for role in loggers}
    for role, lg in loggers.items():
        lg.open(paths[role])
    if lpm:
        lpm.open(out / f"{stem}_lpm.txt", out / f"{stem}_lpm.csv")

    # --- start together: LPM 'start' ack defines t0, nRF recording starts right after
    t_mono = {}
    if lpm:
        lpm.start_acq()
    t_mono["start"] = time.monotonic_ns()
    for lg in loggers.values():
        lg.recording.set()
    t_mono["nrf_recording"] = time.monotonic_ns()

    stop = threading.Event()
    old = signal.signal(signal.SIGINT, lambda *_: stop.set())
    t0 = time.monotonic()
    try:
        while not stop.is_set():
            time.sleep(0.5)
            el = time.monotonic() - t0
            msg = f"\r  {el:6.1f} s"
            if init:
                msg += f" | proc {init.n_pwr:5d}  dropped {init.n_drop:5d}  aborted {init.n_abort:3d}"
                silent = time.monotonic() - (init.last_proc_mono or t0)
                if silent > args.silence_warn:
                    msg += f" | NO PROCEDURE FOR {silent:4.0f} s"
            if lpm:
                mean = lpm.sum_a / lpm.n if lpm.n else float("nan")
                msg += f" | LPM {lpm.n:8d} samples, mean {mean * 1e3:7.3f} mA"
            print(msg, end="", flush=True)
            if args.duration and el >= args.duration:
                break
            if args.procedures and init and init.n_pwr >= args.procedures:
                break
    finally:
        signal.signal(signal.SIGINT, old)
        # --- stop together
        for lg in loggers.values():
            lg.recording.clear()
        t_mono["nrf_stop"] = time.monotonic_ns()
        if lpm:
            try:
                lpm.stop_acq()
            except RuntimeError as e:
                print(f"\nwarning: {e}", file=sys.stderr)
        t_mono["stop"] = time.monotonic_ns()
        time.sleep(0.2)
        for lg in loggers.values():
            lg.close()
        if lpm:
            lpm.close()
    end_wall = dt.datetime.now()
    print()

    duration = (t_mono["stop"] - t_mono["start"]) / 1e9
    rows = []
    for role, lg in loggers.items():
        rows.append(dict(file=paths[role].name, role=role, distance_m=distance_cm / 100,
                         variant=args.variant, start_time_local=start_wall.isoformat(timespec="seconds"),
                         end_time_local=end_wall.isoformat(timespec="seconds"),
                         duration_s=f"{duration:.2f}", n_lines=lg.n_lines, n_pwr_lines=lg.n_pwr,
                         n_dropped_procedures=lg.n_drop, n_aborted_lines=lg.n_abort,
                         first_counter=lg.first_counter, last_counter=lg.last_counter,
                         sha256_16=sha16(paths[role]),
                         note=(note + f" [port lost {lg.n_reconnect}x]").strip()
                         if lg.n_reconnect else note))
    if lpm:
        rows.append(dict(file=f"{stem}_lpm.txt", role="lpm", distance_m=distance_cm / 100,
                         variant=args.variant, start_time_local=start_wall.isoformat(timespec="seconds"),
                         end_time_local=end_wall.isoformat(timespec="seconds"),
                         duration_s=f"{duration:.2f}", lpm_samples=lpm.n,
                         lpm_mean_current_a=f"{lpm.sum_a / lpm.n:.4e}" if lpm.n else "",
                         sha256_16=sha16(out / f"{stem}_lpm.txt"), note=note))
    append_manifest(out / "manifest.csv", rows)
    meta = dict(stem=stem, distance_cm=distance_cm, variant=args.variant, note=note,
                start_wall=start_wall.isoformat(), end_wall=end_wall.isoformat(),
                monotonic_ns=t_mono, ports=dict(init=args.init, refl=args.refl, lpm=args.lpm),
                nrf_baud=args.baud, nrf_rtscts=args.rtscts, refl_baud=args.refl_baud,
                lpm=dict(baud=args.lpm_baud, freq_hz=args.freq,
                                             volt_mv=args.volt_mv, extra=args.lpm_cmd),
                manifest_rows=rows,
                sync="software (host monotonic clock); LPM t_s=0 at 'start' ack")
    (out / f"{stem}_meta.json").write_text(json.dumps(meta, indent=2, default=str))
    for r in rows:
        print(f"  -> {out / r['file']}")
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--init", required=True, help="initiator serial port, e.g. /dev/ttyACM1")
    p.add_argument("--refl", help="reflector serial port (optional)")
    p.add_argument("--lpm", help="LPM01A serial port (optional)")
    p.add_argument("--baud", type=int, default=115200, help="initiator console baud rate "
                   "(ras_initiator on the nRF54L15 DK: 250000)")
    p.add_argument("--rtscts", action="store_true", help="RTS/CTS flow control on the initiator "
                   "console (not used by the current firmwares)")
    p.add_argument("--refl-baud", type=int, help="reflector console baud rate (default: --baud)")
    p.add_argument("--lpm-baud", type=int, default=3686400, help="LPM01A VCP baud rate")
    p.add_argument("--freq", default="10000", help="LPM01A sampling frequency (Hz, ascii_dec <= 10k-20k)")
    p.add_argument("--volt-mv", type=int, default=1800,
                   help="LPM01A supply voltage (mV); must equal the DK VDD:nRF setting (default 1.8 V), range 1.8-3.3 V")
    p.add_argument("--lpm-cmd", action="append", default=[], help="extra LPM01A command (repeatable)")
    p.add_argument("--variant", required=True, help="e.g. c72_tx0_s1 (channels, TX, session)")
    p.add_argument("--distance-cm", type=int, help="ground-truth distance in cm")
    p.add_argument("--duration", type=float, help="stop after N seconds")
    p.add_argument("--procedures", type=int, help="stop after N PWR/PROC lines (processed procedures) from the initiator")
    p.add_argument("--interactive", action="store_true", help="loop: ask distance, measure, repeat")
    p.add_argument("--wait-timeout", type=float, default=120,
                   help="before each run, wait for a PWR/PROC line from the initiator; give up after "
                        "N s (default 120, 0 = wait forever, -1 = do not wait)")
    p.add_argument("--silence-warn", type=float, default=5,
                   help="during a run, warn when no procedure arrived for N s (default 5)")
    p.add_argument("--out", default="raw", help="output directory")
    p.add_argument("--release", action="store_true",
                   help="hand the LPM01A back ('hrc') at exit: this switches the target off and "
                        "the next launch restarts it (default: keep it in host control, powered)")
    args = p.parse_args()
    if not args.interactive and args.distance_cm is None:
        p.error("--distance-cm is required unless --interactive")
    args.freq = int(args.freq)
    if args.refl_baud is None:
        args.refl_baud = args.baud

    loggers = {"init": NrfLogger("init", args.init, args.baud, args.rtscts)}
    if args.refl:
        loggers["refl"] = NrfLogger("refl", args.refl, args.refl_baud)
    lpm = Lpm01a(args.lpm, args.lpm_baud, args.freq, args.volt_mv, args.lpm_cmd) if args.lpm else None
    for t in [*loggers.values(), *([lpm] if lpm else [])]:
        t.start()
    try:
        if lpm:
            lpm.configure()
        if not args.interactive:
            if one_run(args, loggers, lpm, args.distance_cm) is None:
                sys.exit(1)
            return
        print("Interactive mode: Ctrl+C stops the current run; empty distance or 'q' quits.")
        while True:
            ans = input("\nDistance (cm) [q = quit]: ").strip()
            if ans in ("", "q"):
                break
            try:
                d = int(ans)
            except ValueError:
                print("integer in cm, e.g. 500")
                continue
            note = input("Note (optional): ").strip()
            input(f"Ready for d = {d} cm, variant {args.variant}. Enter to start...")
            one_run(args, loggers, lpm, d, note)
    finally:
        if lpm and args.release:
            lpm.release()
        elif lpm:
            print("LPM01A left in host control, target powered (--release to hand it back)")
        for t in [*loggers.values(), *([lpm] if lpm else [])]:
            t.stop_flag.set()
        time.sleep(0.2)


if __name__ == "__main__":
    main()
