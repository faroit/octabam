# `chowtape` — CHOW TAPE

An experimental stereo tape insert built around Jatin Chowdhury's CHOW Tape
state-transition network (STN). The original trained weights come from the
pinned `upstream` submodule; the audio engine is DSP56300 assembly. This is a
fixed-point adaptation of the STN mode, not the whole desktop plugin and not
its RK2/RK4/Newton solvers. It has not run on an Octatrack.

The `chowtape` test remix contains this effect alone on FX2 and FILTER on FX1.
The fixture omits DJ EQ from both menus so the 3,043-word table can use the
stock X curve bank. Initially use
**at most one instance per core** (one on tracks 1–4 and one on tracks 5–8).
This is a declared experimental limit, not a limit enforced by the chooser
or a hardware-qualified safe load. Do not add it to a shipping remix on the
strength of the standalone render. Its allocator buffer conflicts with the
shared bus servers, as enforced by the ledger.

## Knobs

| Slot | Knob | Range / default | Meaning |
|---|---|---|---|
| 0 | DRV | 0–127 / 64 | Continuous input scaling into the magnetic model. Zero is the lowest model drive, not bypass. |
| 1 | SAT | 0–4 / 2 | Upstream saturation 0, 25, 50, 75, 100%. |
| 2 | BIAS | 0–4 / 2 | Plugin bias 0, 20, 50, 80, 100%; internal width is its complement. |
| 3 | WOW | 0–127 / 0 | Slow wow plus a small flutter component. Zero bypasses transport delay. |
| 4 | TONE | 0–127 / 100 | Playback one-pole low-pass, 1–18 kHz; 127 bypasses it. |
| 5 | MIX | 0–127 / 127 | Dry/wet. Zero is bit-exact dry; 127 is full wet. |

There is no detail page. Drive and output makeup glide over approximately
3 ms; SAT and BIAS select distinct trained networks, preserving magnetic
state. Do not interpret the five-step selectors as continuous controls.
WOW uses a 32-sample centre delay, approximately ±16 samples at maximum,
with 0.7 Hz capstan and 6 Hz flutter approximated by parabolic oscillators.
The two channels share transport timing but have independent audio state.
Turning WOW on adds that short delay; dry and wet are not latency aligned.

## Algorithm and provenance

Upstream: `jatinchowdhury18/AnalogTapeModel`, commit
`604372e4ffd9690c3e283362e4598cb43edbb475` (v2.11.4).

- The 5→4→4→1 network is upstream `STNModel.h`; 40 weighted multiplies,
  eight tanh activations, nine biases per step.
- `model.py` selects 25 original networks from the 231-model bank. The
  verifier pins their combined SHA256 and compares the Python evaluator to
  the **original, unmodified** `STNModel.h/.cpp` with its pinned RTNeural.
  A small host-only JUCE header replaces debug/ownership macros, not maths.
- `HysteresisProcessing.h` supplies the state equations: current/previous
  field, current/previous differentiated field, and previous magnetisation.
  `HysteresisSTN.cpp` supplies the 96 kHz training-rate correction;
  `HysteresisProcessor.cpp` supplies the bias inversion and makeup law.
- Two steps at 88.2 kHz per 44.1 kHz sample, linear input interpolation,
  average output decimation, then a 15 Hz DC blocker. This wrapper has much
  weaker alias rejection than JUCE's oversampling filters. It must not be
  described as equivalent to the desktop plugin's 2× mode.
- The 1,025-word tanh table has 1/128 spacing, odd symmetry and linear
  interpolation. Weights use signed Q2.22; network inputs use Q6.18,
  magnetisation Q3.21. DSP accumulator precision is retained across dot
  products and through the tanh interpolation fraction. Full-scale output clips to the 24-bit signal range.
- The playback tone and transport are deliberately economical additions,
  not CHOW's physical spacing/thickness/gap-loss FIR, head-bump filter,
  stochastic transport, CHEW, DEGRADE, compressor or stereo/azimuth controls.
  Those desktop sections are omitted.

The full upstream JUCE desktop build was attempted on this machine but failed
in JUCE's macOS GUI build against the installed SDK. The original STN evaluator
build is the numerical oracle used here; no desktop-plugin render equivalence
is claimed.

## Measured

Standalone DSP harness only, with an authored frame-context stub and no
Elektron bytes. `tools/verify/verify_chowtape.py --standalone` records each
comparison and writes the disassembly, oracle build log and a synthetic
stereo audition beneath a unique `out/chowtape/probe-*` directory.

- 25 models × three drives, 440 Hz at 0.2 FS: maximum sample difference
  0.00006538 FS against the double STN with this adaptation's wrapper.
- 40 Hz, 5 kHz, 12 kHz and 18 kHz at 0.8 FS across three model corners:
  maximum difference 0.001317 FS (40 Hz, maximum drive, SAT 4, BIAS 0).
- Full-scale bipolar/noise at five parameter corners: maximum difference
  below 0.000101 FS. These are tested signals, not a bound for every input.
- P-table and X-table execution agree bit for bit. Split dispatch with
  WOW off agrees with whole-block dispatch. Left/right isolation and dirty
  X/Y initialisation are tested against the clean render.
- 1,513 program words, 3,043 table words, 256 Y buffer words per instance.
  The static price is 2,674; the largest emulator count in the 75-model/drive
  sweep is 2,221.2 instructions per sample. DSP code and static cost are
  printed by `make cycles REMIX=chowtape`.
  The static price is a floor, not hardware cycles; the emulator likewise
  counts executed instructions without the chip's contention stalls.

- Both placed DSP payloads match the standalone render bit for bit.
- On 17 Oct 2026, `make check REMIX=chowtape REMIXES=chowtape MODULES='CHOW TAPE'`
  exited 0: all runnable checks passed, including the firmware menu/label
  gates, dirty-state gate and USB enumeration under the port's default MK I
  configuration. `verify_set` skipped because no user project was configured.
  This run needs JIT access: the stock-label Unicorn check crashed inside
  this machine's sandbox and passed outside it.

The stock base was downloaded from Elektron's MK I support page, which links
[OS 1.40C](https://www.elektron.se/wp-content/uploads/2025/03/OCTATRACK_OS1.40C_dist.zip).
The ZIP SHA256 matches the repository's recorded baseline:
`370c55a3dad3996b8e4b46400a205066fdaf185ad4d0255a3a3f835060573ff0`.
The extracted MAIN OS SHA256 is
`164f31224bf61181e3f50e7dec40df9afcae5b16dbf6e4c0d0cc5e986af0a84e`.
All downloaded/extracted firmware remains in gitignored directories.

**Unmeasured:** real project playback and track dispatch under the port,
physical-chip timing, listening on hardware, and the usable concurrent load.
A placement mismatch, failed stock gate, excessive chip load or audible
instability falsifies readiness even if the standalone tests pass.

## Gates and reproduction

```sh
git submodule update --init modules/chowtape/upstream
git -C modules/chowtape/upstream submodule update --init --recursive Plugin/modules/RTNeural
python3 modules/chowtape/generate.py --check
python3 tools/verify/verify_chowtape.py --standalone
make check REMIX=chowtape REMIXES=chowtape MODULES='CHOW TAPE'
```

The standalone gate needs `dsp_asm`, `dsp_host`, the disassembler and a C++17
host compiler. `SDKROOT` and `CXX` can select a working host SDK/compiler.
The default verifier additionally builds the selected remix and compares
**both placed payloads** against the standalone result. It fails when the
stock image or tools are missing; it does not silently skip that proof.

`engine.in` and `generate.py` are the editable source; regenerate
`chowtape.asm` after changes. Calls to the STN core are expanded so the
existing cycle pricer can see the work; tanh is a straight-line shared
subroutine. Neither the build nor the pricer is modified for this module.

## Licence

The adaptation in this directory is GPL-3.0-only, including generated DSP
source, generators and reference tooling, derived from CHOW Tape by Jatin
Chowdhury. `LICENSE` contains GPLv3. Upstream and its dependencies retain
their own notices and licences; octabam's MIT licence does not relicense them.
No upstream source or weights are copied into octabam: the pinned submodule
is read at build time. No stock firmware is included.
