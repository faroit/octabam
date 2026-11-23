"""Compile upstream's STNModel unchanged, with its pinned RTNeural (GPLv3).

Only JUCE's unused debug/ownership macros are shimmed. No DSP expression
is replaced. SDKROOT/CXX may select the local host toolchain.
"""
from pathlib import Path
import os
import shlex
import subprocess

ROOT = Path(__file__).resolve().parent


def build(out):
    upstream = ROOT / 'upstream'
    rt = upstream / 'Plugin/modules/RTNeural'
    if not (rt / 'RTNeural/RTNeural.h').exists():
        raise RuntimeError('Initialise the pinned evaluator: git -C modules/chowtape/upstream '
                           'submodule update --init --recursive Plugin/modules/RTNeural')
    out.mkdir(parents=True, exist_ok=True)
    (out / 'JuceHeader.h').write_text('''#pragma once
#include <RTNeural/RTNeural.h>
#define JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(T) T(const T&) = delete; T& operator=(const T&) = delete;
#define DBG(x) do {} while (false)
''')
    source = upstream / 'Plugin/Source/Processors/Hysteresis'
    exe = out / 'oracle'
    cmd = shlex.split(os.environ.get('CXX', 'c++')) + [
        '-std=c++17', '-O2', '-DRTNEURAL_USE_STL=1', '-DRTNEURAL_DEFAULT_ALIGNMENT=16',
        f'-I{out}', f'-I{rt}', f'-I{source}', str(ROOT/'oracle.cpp'),
        str(source/'STNModel.cpp'), '-o', str(exe)]
    p = subprocess.run(cmd, text=True, capture_output=True)
    (out/'build.log').write_text(p.stdout+p.stderr)
    if p.returncode:
        raise RuntimeError(f'Upstream evaluator build failed; see {out / "build.log"}\n{p.stderr[-1200:]}')
    return exe
