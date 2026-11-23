# `step-jump` — STEP JUMP

Hold a trig key and the sequencer repeats that step, on every selected
track, for as long as the key is down: the Korg volca beats' STEP JUMP
(owner's manual, "Jump step mode", FUNC + STEP MODE) on the Octatrack.

- **CUE + PAGE** switches the mode on and off. A toast says `STEP JUMP ON` /
  `STEP JUMP OFF`. It is off at power-on.
- While it is on, the sixteen trig keys do nothing else: they place no
  trigs, play no tracks and hold no locks, in any trig mode, in GRID
  RECORDING or out of it. Every other key is stock's.
- **Hold a trig key:** every selected track plays that step at each of its
  own steps, with its trigs, locks and recorder trigs, until the key is
  released. The step is the key's on the page shown when it was pressed
  (page 2, trig 3 = step 19); on a track shorter than that, it is folded
  into the track's length.
- **Several keys held** are played in turn, lowest first: holding 1, 5 and 9
  loops those three steps.
- **The last key up** does one of three things, chosen with **CUE + trig
  1 / 2 / 3** while the mode is on (a toast names it; IN TIME at power-on,
  not saved):
  1. `RELEASE: IN TIME` — each track is where it would have been. Its
     position kept counting underneath, so the pattern, the bar, the MIDI
     clock and any synced gear stay together.
  2. `RELEASE: CARRY ON` — the volca's: each track plays on from the step
     after the one it is playing (3 and 5 held, released on 5: 6 is next).
     A tap too short for the step to have started still jumps to it.
  3. `RELEASE: STEP 1` — each track goes to its first step.

  After 2 and 3 the selected tracks are shifted against the bar, the
  deselected tracks, the pattern's own end (stock counts that separately)
  and the MIDI clock, until STOP and PLAY or a pattern change sets every
  track's step again.
- **FUNC + trig n** takes track n out of the selection, or back in: trig
  1–8 are the audio tracks, 9–16 the MIDI tracks (`JUMP T3 OFF`, `JUMP M1
  ON`). All sixteen are selected at power-on; the selection is not saved.

## How

PAGE LOOP's method ([`modules/page-loop`](../page-loop/README.md)), for
sixteen tracks. The play step `0x800064d0[t]` (audio `t` = 0..7, MIDI 8..15)
is each track's position; the tick stores step + 1 and compares it with the
track's length. For a track a key has moved, this module keeps the position
it would have in a shadow (`sj_true`) and stores the held step in its place.
The length compare runs on the shadow, so the pattern's end is stock's. A
step value that is not the one stored here + 1 was written by someone else
(transport start, a resync, a pattern change) and becomes the position.

| site | stock | STEP JUMP |
|---|---|---|
| `0x400a3d88` / `0x400a3ea8` | the new step against the track's length (audio / MIDI) | a selected track with a key held: the key's step stored, the shadow compared |
| `0x400bf2a4` (SymbolRef) | CUE held layer: track keys, YES, REC1, REC2, TEMPO | the same twelve rows + PAGE → `sj_toggle` |
| input layer `SJ_LAYER` (`0x40031494` / `0x4003146c`) | — | pushed while the mode is on: trig 1..16 press, release and repeat → `sj_key` |

The first key down, while the sequencer runs, also writes the step from the
key handler (interrupts masked for the sixteen bytes), and the last key up
writes the true positions back the same way; the tick then finds them
already there. The tick-side code reads and writes only its own `.data` and
the step bytes: no UI or kernel calls there.

## Timing

The held step takes over at the first step boundary after the press. Stock
prepares a step's trig shortly before the step starts: at 120 BPM a press
100 ms or more before a boundary plays the held step at that boundary, and
a press 70 ms before it plays it one step later.

## Limits

- On the MKII the CUE layer's key table is probably the same: both models'
  pointers (`0x400c021c` and `0x400bfc38`) name `0x400bf2a0`. Unconfirmed.
- PER TRACK scale, tracks of different lengths and speeds, keys on pages
  2–4, a pattern change with a key down, the arranger, one-shot trigs and
  trig conditions on a repeated step: what STEP JUMP does with them is
  unconfirmed.
- After CARRY ON or STEP 1, what the pattern's end and a queued pattern
  change do with the shifted tracks is unconfirmed.
- Beside PAGE LOOP: the two hook different instructions of the same loop,
  so they can share an image. A held key on the looped track probably
  replaces the page's step, and PAGE LOOP takes the position back on
  release. Unconfirmed.
- TRACK PATTERNS detours the same two instructions; the build refuses the
  two in one remix.

## Gates

`tools/verify/verify_step_jump.py` (stage `image`), in
`make check REMIX=step-jump` ([`remixes/test/step-jump`](../../remixes/test/step-jump/README.md)).
