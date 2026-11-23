"""STEP JUMP -- hold a trig key and the sequencer repeats that step, in time.

The Korg volca beats' STEP JUMP on the Octatrack. CUE + PAGE switches the
mode on and off (toast STEP JUMP ON / OFF). While it is on, a held trig key
is the step every selected track plays at each of its steps; several held
keys are played in turn; FUNC + trig n takes track n (1-8 audio, 9-16 =
MIDI 1-8) out of the selection or back in. CUE + trig 1 / 2 / 3 picks what
the last key up does: each track back where it would have been (its true
position kept counting in a shadow; the default), on from the step it is
playing (the volca's), or to its first step.

Two detours on the tick's compare of the new step with the track's length
(0x400a3d88 audio, 0x400a3ea8 MIDI): a selected track's play step
0x800064d0[t] holds the held step while the shadow keeps the position
(PAGE LOOP's method, modules/page-loop, for sixteen tracks). The CUE held
layer's key rows repointed (SymbolRef 0x400bf2a4) to a copy of stock's
twelve rows plus PAGE. The mode's trig keys are an input layer pushed over
the stock ones (0x40031494), so nothing below it sees a trig key.

Sites read from the disassembly of 1.40C; behaviour measured under the
port by verify_step_jump (MKI panel). Not flashed.
"""

from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module, SymbolRef

H = bytes.fromhex

MODULE = Module(
    name="step-jump",
    key="STEP JUMP",
    kind=Kind.CF_PATCH,
    category=Category.MACHINES,
    author="faroit",
    author_url="https://github.com/faroit",
    evidence=(Evidence(Level.EMULATOR, ref="verify_step_jump",
                       note="mode on / off, a held step repeats on every selected track, "
                            "several keys in turn, the three releases (in time, carry on, step 1), deselected "
                            "tracks untouched, no trig placed, under the port (MKI)"),),
    doc="CUE + PAGE: STEP JUMP mode. Hold a trig key: every selected track repeats "
        "that step; FUNC + trig selects tracks, CUE + trig 1-3 what a release does.",
    linked=(Linked("sj", "modules/step-jump/stepjump.s", dram=True),),
    detours=(
        Detour(0x400a3d88, H("73817100b081"), "sj", "sj_step_a",
               "audio: the new step against the length; a held step replaces it", kind="jmp"),
        Detour(0x400a3ea8, H("73817100b081"), "sj", "sj_step_m",
               "MIDI: the new step against the length; a held step replaces it", kind="jmp"),
    ),
    symbol_refs=(
        SymbolRef(0x400bf2a4, 0x400bf122, "sj", "SJ_CUE_KEYS",
                  "CUE held layer: stock rows + PAGE (the mode switch)"),
    ),
    gates=(Gate("tools/verify/verify_step_jump.py", venv=True, stage="image"),),
)
