#!/usr/bin/env python3
"""STEP JUMP under the port: CUE + PAGE switches the mode; a held trig key
is the step every selected track plays, and a release puts each track back
where it would have been.

    python3 tools/verify/verify_step_jump.py REMIX

Bank 0 pattern 0 is made 64 steps long after the load; T1 gets a sample
trig on step 14 with an AMP VOL lock of 33. One load, forked. In every
scenario but `all`, FUNC + trig 2 first takes T2 out of the selection, so
T2's play step is the position every other track would have.

  none     mode on, T2 out, 1.1 s of play, no key: T1 = T2, AMP VOL is the
           Part's (step 14 not reached) -- the contrast for `hold`.
  hold     ... trig 14 held from 0.45 s to the end: T1, T3..T8 and the eight
           MIDI tracks sit on step index 13, T2 does not; step 14 has fired
           (live AMP VOL 33).
  all      no FUNC + trig 2: T2 sits on 13 too.
  release  held 0.45 s, released, 0.4 s more: every track = T2 again.
  wrap     held for 9 s (past the 64-step end), released: every track = T2.
  restart  held, STOP, PLAY, 0.6 s, released: every track = T2.
  three_k  trigs 3, 7 and 11 held; six runs, each ending one step later
           than the one before: T1's step goes 2, 6, 10, 2, 6, 10 from
           wherever the first run caught it (ascending, then around), every
           selected track is on the same step, T2 advances one step a run.
  add_k    trig 3 held, trig 7 added 0.4 s later; two runs one step apart:
           T1 is on 2 in one and 6 in the other.
  drop_k   trigs 3, 7 and 11 held, trig 7 released after 0.5 s; four runs
           one step apart: T1 alternates 2 and 10, never 6.
  carry_k  CUE + trig 2 (carry on), trig 14 held 0.45 s, released; two runs,
           0.3 s and one step more after the release: the selected tracks
           are together, past step 14 (index 14..17), one step on in the
           second run, and not where T2 is.
  first_k  CUE + trig 3 (step 1), the same: index 0..3, one step on.
  grid     GRID RECORDING, mode on, trig 3 tapped: no trig placed. CUE up
           before PAGE: the shown page did not flip.
  off      GRID RECORDING, mode on and off again, trig 3 tapped: the trig
           is placed (the keys are stock's again).

Uses OT_PROJECT / ~/.octabam_project when set, else an empty project.
Cannot see: the hardware, the audio (what a repeated step sounds like, and
how soon after the press), the LCD and the toasts, trig LEDs.
"""
import os
import pathlib
import shutil
import struct
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import toolpath  # noqa: E402,F401
from remix import registry  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
EMU = ROOT / "out/emu/ot_emu"
OUT = pathlib.Path("out/stepjump-verify")   # relative: --scenario is split at spaces
BLOB = 0x400e21e0                     # bank 0, pattern 0, track 0
PAT_LEN = 0x8e53
STEP = 0x800064d0                     # play step, 16 tracks (8 audio, 8 MIDI)
PAGE = 0x460d1e04
LANES = 0x80000810
K = dict(no=0x32, rec=0x29, play=0x28, stop=0x27, page=0x1b, cue=0x2a, func=0x2d)
HELD = 13                             # trig 14
STEP_MS = 125                         # a 16th at the empty project's 120 BPM


class Script:
    def __init__(self):
        self.t, self.lines = 1500, []

    def key(self, k, down, gap):
        code = K[k] if isinstance(k, str) else k
        self.lines.append(f"{self.t} key {code:#x} {'down' if down else 'up'}"); self.t += gap

    def tap(self, k, gap=300):
        self.key(k, True, 40); self.key(k, False, gap)

    def combo(self, hold, k):
        self.key(hold, True, 150); self.tap(k, 150); self.key(hold, False, 400)

    def text(self):
        return "\n".join(self.lines + [f"{self.t} quit"]) + "\n"


def scenario(tag):
    s = Script()
    s.tap("no", 400)
    if tag in ("grid", "off"):
        s.tap("rec", 400)
        if tag == "grid":                       # CUE up first, PAGE still down
            s.key("cue", True, 150); s.key("page", True, 150)
            s.key("cue", False, 150); s.key("page", False, 400)
        else:
            s.combo("cue", "page"); s.combo("cue", "page")
        s.tap(2, 400)
        return s
    s.combo("cue", "page")
    if tag != "all":
        s.combo("func", 1)
    if tag.startswith(("carry_", "first_")):
        s.combo("cue", 1 if tag.startswith("carry_") else 2)
    s.tap("play", 450)
    if tag in ("hold", "all"):
        s.key(HELD, True, 650)
    elif tag == "release":
        s.key(HELD, True, 450); s.key(HELD, False, 400)
    elif tag == "wrap":
        s.key(HELD, True, 9000); s.key(HELD, False, 400)
    elif tag == "restart":
        s.key(HELD, True, 450); s.tap("stop", 400); s.tap("play", 600); s.key(HELD, False, 400)
    elif tag.startswith(("carry_", "first_")):
        s.key(HELD, True, 450); s.key(HELD, False, 300 + STEP_MS * int(tag[-1]))
    elif tag.startswith("three_"):
        s.key(2, True, 60); s.key(6, True, 60); s.key(10, True, 530 + STEP_MS * int(tag[-1]))
    elif tag.startswith("add_"):
        s.key(2, True, 400); s.key(6, True, 530 + STEP_MS * int(tag[-1]))
    elif tag.startswith("drop_"):
        s.key(2, True, 60); s.key(6, True, 60); s.key(10, True, 500)
        s.key(6, False, 530 + STEP_MS * int(tag[-1]))
    else:
        s.t += 650
    return s


def main():
    os.chdir(ROOT)
    remix = sys.argv[1]
    if "STEP JUMP" not in registry.remix(remix).modules:
        return 0
    if not EMU.is_file():
        print("  [SKIP] verify_step_jump: no port (make emu-cf)")
        return 0
    project = os.environ.get("OT_PROJECT", "")
    if not project:
        cfg = pathlib.Path("~/.octabam_project").expanduser()
        project = cfg.read_text().strip() if cfg.exists() else ""
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)
    if not project:
        (OUT / "empty-project").mkdir()
        project = str(OUT / "empty-project")
    if "--no-build" not in sys.argv:           # --no-build: gate the image already in out/
        env = dict(os.environ, REMIX=remix, XBUS="1", SPEC="1")
        subprocess.run([sys.executable, "tools/build/build_bus.py"], cwd=ROOT, env=env,
                       stdout=subprocess.DEVNULL, check=True)
    image = OUT / "mainos.bin"
    shutil.copy2(ROOT / "out/mainos_bus.bin", image)
    nm = subprocess.run(["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")],
                        capture_output=True, text=True).stdout
    sym = {f[2]: int(f[0], 16) for f in (l.split() for l in nm.splitlines()) if len(f) == 3}
    card = OUT / "card.img"
    subprocess.run([str(ROOT / ".venv/bin/python3"), "tools/emu/ot_emu/stage_card.py",
                    project, "SJSET", "SJPRJ", "--out", str(card)], cwd=ROOT,
                   stdout=subprocess.DEVNULL, check=True)

    # T1: a trig on step 14 (index 13: mask 0 byte 6 bit 5), AMP VOL lock 33.
    fixture = [(BLOB + 6, 0x20), (BLOB + 0x59 + HELD * 32 + 15, 33), (BLOB + PAT_LEN, 64)]
    poke = ";".join(f"{a:#x}={v:#04x}" for a, v in fixture)
    tags = (("none", "hold", "all", "release", "wrap", "restart", "grid", "off")
            + tuple(f"three_{k}" for k in range(6)) + tuple(f"add_{k}" for k in range(2))
            + tuple(f"drop_{k}" for k in range(4))
            + tuple(f"carry_{k}" for k in range(2)) + tuple(f"first_{k}" for k in range(2)))
    cmd = [str(EMU), "--image", str(image), "--card", str(card),
           "--set", "SJSET", "--project", "SJPRJ", "--load-ms", "90000"]
    for tag in tags:
        sp = OUT / f"{tag}.script"; sp.write_text(scenario(tag).text())
        dump = (f"{STEP:#x},16={OUT / (tag + '_step.bin')};"
                f"{sym['sj_mode']:#x},28={OUT / (tag + '_state.bin')};"
                f"{PAGE:#x},4={OUT / (tag + '_page.bin')};"
                f"{BLOB:#x},8={OUT / (tag + '_mask.bin')};"
                f"{LANES:#x},72={OUT / (tag + '_lane.bin')}")
        cmd += ["--scenario", f"{OUT / (tag + '.log')} --live-script {sp} --poke {poke} --mem-dump {dump}"]
    with (OUT / "port.log").open("w") as f:
        r = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)
    if r.returncode:
        print(f"  [FAIL] verify_step_jump: ot_emu exit {r.returncode} -- {OUT / 'port.log'}")
        return 1

    fails = 0

    def check(ok, what):
        nonlocal fails
        print(f"  [{'PASS' if ok else 'FAIL'}] verify_step_jump: {what}")
        fails += not ok

    got, moved = {}, {}
    for tag in tags:
        log = (OUT / f"{tag}.log").read_text(errors="replace")
        step = (OUT / f"{tag}_step.bin").read_bytes()
        mode, tracks, disp, _base, held = struct.unpack(">IIII8xH", (OUT / f"{tag}_state.bin").read_bytes()[:26])
        shown = struct.unpack(">I", (OUT / f"{tag}_page.bin").read_bytes())[0]
        mask = (OUT / f"{tag}_mask.bin").read_bytes()
        vol = (OUT / f"{tag}_lane.bin").read_bytes()[15]
        others = [step[i] for i in range(16) if i != 1]
        info = (f"mode={mode} tracks={tracks:#06x} moved={disp:#06x} held={held:#06x} "
                f"steps={step.hex()} shown={shown} mask={mask.hex()} vol={vol}")
        clean = "ended on quit" in log
        got[tag] = step if clean and mode == 1 else None
        moved[tag] = disp
        back = clean and mode == 1 and disp == 0 and all(x == step[1] for x in others)
        if tag == "none":
            check(back and tracks == 0xfffd and 0 < step[1] < HELD and vol != 33,
                  f"none: mode on, T2 out, no key: every track = T2, step 14 not reached ({info})")
        elif tag == "hold":
            check(clean and mode == 1 and all(x == HELD for x in others) and step[1] != HELD
                  and disp == 0xfffd and vol == 33,
                  f"hold: trig 14 held: 15 tracks on step 14, T2 plays on, step 14 fired ({info})")
        elif tag == "all":
            check(clean and mode == 1 and tracks == 0xffff and all(x == HELD for x in step),
                  f"all: nothing deselected: all 16 tracks on step 14 ({info})")
        elif tag == "release":
            check(back, f"release: every track back in time with T2 ({info})")
        elif tag == "wrap":
            check(back, f"wrap: held 9 s, past the pattern's end, released: back in time ({info})")
        elif tag == "restart":
            check(back, f"restart: held through STOP and PLAY, released: back in time ({info})")
        elif tag == "grid":
            check(clean and mode == 1 and shown == 0 and mask == bytes.fromhex("0000000000002000"),
                  f"grid: CUE up before PAGE: mode on, no page flip; trig 3 places nothing ({info})")
        elif tag == "off":
            check(clean and mode == 0 and mask == bytes.fromhex("0000000000002004"),
                  f"off: mode off again: trig 3 places its trig ({info})")

    def seq(name, n):
        runs = [got[f"{name}_{k}"] for k in range(n)]
        if any(r is None for r in runs):
            return None, False
        t1 = [r[0] for r in runs]
        same = (all(all(r[i] == r[0] for i in range(16) if i != 1) for r in runs)
                and all(b[1] == a[1] + 1 for a, b in zip(runs, runs[1:])))   # T2 plays on, a step a run
        return t1, same

    def turns(t1, keys):
        return (t1 is not None and set(t1) == set(keys)
                and all(b == keys[(keys.index(a) + 1) % len(keys)] for a, b in zip(t1, t1[1:])))

    t1, same = seq("three", 6)
    check(turns(t1, [2, 6, 10]) and same,
          f"three: trigs 3, 7, 11 held, six runs a step apart: T1 on {t1} (ascending, then around), "
          f"the 15 selected tracks together, T2 a step on each run")
    t1, same = seq("add", 2)
    check(turns(t1, [2, 6]) and same, f"add: trig 7 added to a held trig 3: T1 on {t1}")
    for name, lo, what in (("carry", HELD + 1, "on from step 14"), ("first", 0, "from step 1")):
        t1, same = seq(name, 2)
        ok = (t1 is not None and same and lo <= t1[0] <= lo + 3 and t1[1] == t1[0] + 1
              and got[f"{name}_0"][1] != t1[0] and not moved[f"{name}_0"] and not moved[f"{name}_1"])
        check(ok, f"{name}: released, the selected tracks play {what}: T1 on {t1}, "
                  f"T2 on {got[name + '_0'] and got[name + '_0'][1]}")
    t1, same = seq("drop", 4)
    check(turns(t1, [2, 10]) and same, f"drop: trig 7 released from 3, 7, 11: T1 on {t1}, never 6")
    return int(bool(fails))


if __name__ == "__main__":
    sys.exit(main())
