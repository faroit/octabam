#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""CHOW TAPE: upstream evaluator, numerical, DSP and image gates.

--standalone needs no firmware: authored harness context only. The default
also builds the selected remix and compares BOTH placed payloads to that
standalone render. A standalone pass never stands for a stock-image pass.
"""
import argparse
import math
import os
from pathlib import Path
import random
import re
import struct
import subprocess
import sys
import wave

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'modules/chowtape'))
import model
import probe
import build_oracle
import generate


def require(ok, message):
    if not ok:
        raise AssertionError(message)
    print('PASS', message, flush=True)


def tone(hz=440, amp=.2, count=4096):
    return [round(amp*model.Q*math.sin(2*math.pi*hz*i/44100)) for i in range(count)]


def error(actual, ref):
    if len(actual) != len(ref):
        raise AssertionError('reference and DSP output lengths differ')
    return max(abs(a/model.Q-b) for a,b in zip(actual,ref))


def pin_gate():
    upstream = ROOT/'modules/chowtape/upstream'
    pin = subprocess.check_output(['git','-C',str(upstream),'rev-parse','HEAD'],text=True).strip()
    require(pin == model.UPSTREAM_COMMIT, 'upstream commit is pinned')
    require(model.model_digest() == 'eb25b8ee039c691036429a6fbe61460e9f826e11767600704aa19131427d599c',
            '25 selected upstream networks match the recorded digest')
    require((model.ROOT/'chowtape.asm').read_text() == generate.source(), 'generated assembly is current')


def oracle_gate():
    exe = build_oracle.build(probe.OUT/'oracle')
    rng = random.Random(56300)
    inputs = [[0.0]*5] + [[rng.uniform(-8,8) for _ in range(5)] for _ in range(100)]
    text = '\n'.join(' '.join(map(str,row)) for row in inputs)+'\n'
    worst = 0.0
    for bias, width in enumerate(model.WIDTHS):
        path = model.ROOT/f'upstream/Plugin/Source/Processors/Hysteresis/STN_Models/hyst_width_{width}.json'
        for sat, amount in enumerate(model.SATS):
            output = subprocess.check_output([str(exe),str(path),f'drive_{amount}_{width}'],input=text,text=True)
            actual = list(map(float,output.split()))
            reference = [model.network(model.models()[bias*5+sat],x) for x in inputs]
            require(len(actual)==len(reference),f'upstream evaluator returned all vectors for {bias}/{sat}')
            worst = max(worst,max(abs(a-b) for a,b in zip(actual,reference)))
    require(worst < 1e-12, f'Python reference vs original STNModel/RTNeural: max error {worst:.3g}')


def dsp_gates():
    symbols = probe.build()
    dis = ROOT/'vendor/dsp56300/build/source/disassemble/dsp56kDisassemble'
    subprocess.run([str(dis),'-in',str(probe.OUT/'probe.bin'),'-pc','2000','-le',
                    '-out',str(probe.OUT/'disassembly.txt')],check=True,capture_output=True)
    listing = (probe.OUT/'disassembly.txt').read_text()
    require(not re.search(r'\b(?:mpysu|macsu|mpyuu|macuu|rnd|max)\b', listing),
            'disassembly has no unsigned multiplies, accidental RND or MAX')
    x = tone()
    worst = 0.0
    max_cost = 0.0
    for bias in range(5):
        for sat in range(5):
            for drive in (0,64,127):
                params=(drive,sat,bias,0,127,127)
                left,right,log=probe.render(x,params,symbols=symbols)
                ref=model.render_reference(x,drive,sat,bias)
                e=error(left,ref); worst=max(worst,e)
                require(left==right and e<.002,
                        f'DSP vs float STN: bias={bias} sat={sat} drive={drive}, peak error={e:.6f}')
                m=re.search(r'\(([\d.]+)/sample max',log)
                if not m:
                    raise AssertionError('emulator omitted its per-core instruction count')
                max_cost=max(max_cost,float(m[1]))
    print(f'MEASURED numerical worst {worst:.8f}; emulator max {max_cost:.1f} instructions/sample',flush=True)
    require(max_cost < 2300, 'standalone instruction ceiling: fewer than 2300/sample')
    # The model is recurrent: test high-frequency reversals as well as a low tone.
    for hz in (40,5000,12000,18000):
        signal=tone(hz,.8,2048)
        for bias,sat in ((0,4),(4,4),(2,2)):
            actual,_,_=probe.render(signal,(127,sat,bias,0,127,127))
            e=error(actual,model.render_reference(signal,127,sat,bias))
            require(e < .004,f'wide-band recurrence {hz} Hz {bias}/{sat}: error {e:.6f}')
    # Full scale, both signs: these expose unsigned arithmetic and headroom errors.
    rng=random.Random(140)
    stress = [rng.randrange(-model.Q,model.Q) for _ in range(4096)]
    stress[:16]=[-model.Q,model.Q-1]*8
    for bias,sat in ((0,0),(0,4),(4,0),(4,4),(2,2)):
        left,_,_=probe.render(stress,(127,sat,bias,0,127,127))
        ref=model.render_reference(stress,127,sat,bias)
        e=error(left,ref)
        require(e < .004, f'full-scale bipolar/noise reference {bias}/{sat}: error {e:.6f}')
    left,_,_=probe.render(stress,(127,4,4,127,0,0))
    require(list(left)==stress,'MIX=0 is bit-exact at both full-scale endpoints')
    # Independent stereo states: the silent channel equals a mono-silence run.
    zeros=[0]*len(x)
    silent,_,_=probe.render(zeros)
    left,right,_=probe.render([v for pair in zip(x,zeros) for v in pair],stereo=True)
    mono,_,_=probe.render(x)
    require(left==mono and right==silent,'stereo channels have independent magnetic and filter state')
    left,right,_=probe.render([v for pair in zip(zeros,x) for v in pair],stereo=True)
    require(left==silent and right==mono,'stereo isolation holds in the other direction')
    # Same engine with the tables relocated to X, as the real build may do.
    probe.build(table_space='x')
    relocated,_,_=probe.render(x)
    require(relocated==mono,'P and X table placements are bit-identical')
    probe.build()
    split,_,_=probe.render(x,extra=('-split','7'))
    require(split==mono,'split dispatch covers every sample once (WOW off)')
    normal,_,_=probe.render(x,(64,2,2,127,100,127),extra=('-guard','256'))
    require(len(normal)==len(x),'transport/tone render returns every frame')
    # Deliberately undersize the allowed buffer: a zero host exit must not hide
    # writes outside the declared window, even when no loaded module is hit.
    try:
        probe.render(x,extra=('-guard','1'))
    except AssertionError as exc:
        require('nonzero DSP memory-guard report' in str(exc),
                'guard detects writes beyond a deliberately undersized buffer')
    else:
        raise AssertionError('buffer guard negative control failed')
    raw_words=','.join(f'0:{slot:x}={(value<<16)|0xffff:06x}'
                       for slot,value in enumerate((64,2,2,127,100,127)))
    fractional,_,_=probe.render(x,(64,2,2,127,100,127),extra=('-pword',raw_words,'-guard','256'))
    require(fractional==normal,'LFO companion bits do not change knobs or table addresses')
    clamped,_,_=probe.render(x,(64,127,127,0,127,127),extra=('-guard','256'))
    last_model,_,_=probe.render(x,(64,4,4,0,127,127))
    require(clamped==last_model,'out-of-range selectors clamp to the last trained model')
    # Dirty Y and X must produce exactly the clean result, including startup.
    for dirty in (0x7fffff,0x800000,0x5a5a5a):
        probe.build(dirty=dirty)
        dirty_out,_,log=probe.render(x,(64,2,2,127,100,127),extra=('-dirty','91','-guard','256'))
        require(dirty_out==normal,f'init clears all used X/Y state (fill {dirty:06x})')
        probe.check_guard(log)
        print('PASS no stray writes or clobbered modules', flush=True)
    probe.build()
    wet,_,_=probe.render(x,(64,2,2,0,127,127))
    dark,_,_=probe.render(x,(64,2,2,0,0,127))
    wobble,_,_=probe.render(x,(64,2,2,127,127,127))
    require(wet!=dark and wet!=wobble,'tone and wow each affect the rendered audio')
    # Parameter reversals, including selectors and dry/wet endpoints.
    automation=probe.OUT/'parameters.txt'
    automation.write_text('\n'.join(f'{b},'+','.join(map(str,
        ([127,4,4,127,0,127,0,0] if b%2 else [0,0,0,0,127,0,0,0]))) for b in range(256))+'\n')
    changed,_,_=probe.render(stress,extra=('-paramfile',str(automation),'-guard','256'))
    require(len(changed)==len(stress),'rapid control reversals return without a hang or buffer overrun')
    # The trained biases have a small zero-input equilibrium: compare and bound it.
    silence,_,_=probe.render([0]*16384)
    tail=max(map(abs,silence[-4096:]))/model.Q
    require(tail<1e-4,f'long silence bounded, final peak {20*math.log10(max(tail,1/model.Q)):.1f} dBFS')
    # A self-contained audition; no licensed firmware/audio in this artifact.
    audition=tone(110,.25,44160)
    left,right,_=probe.render(audition,(90,2,2,64,100,127))
    with wave.open(str(probe.OUT/'audition.wav'),'wb') as f:
        f.setparams((2,2,44100,0,'NONE','not compressed'))
        f.writeframes(b''.join(struct.pack('<hh',a>>8,b>>8) for a,b in zip(left,right)))
    return x,mono


def image_gate(samples, reference):
    sys.path.insert(0,str(ROOT/'tools'))
    import toolpath  # noqa: F401
    import send_probe
    from remix import registry
    mod=registry.by_name('chowtape')
    remix=os.environ.get('REMIX','chowtape')
    env=dict(os.environ,REMIX=remix,XBUS='1',SPEC='1')
    env.setdefault('BUILD','0')
    subprocess.run([sys.executable,'tools/build/build_bus.py'],cwd=ROOT,env=env,check=True)
    for payload in 'AB':
        mem=probe.OUT/f'placed_{payload}.mem'
        send_probe.dump_mem('out/mainos_bus.bin',str(mem),payload)
        init,proc=send_probe.entry_points(str(mem),mod.menu.fx2_id)
        require((init,proc)!=(0,0),'placed module has live entry points')
        # Use the identical samples and settings as the standalone comparison.
        infile=probe.OUT/'placed-in.raw'; outfile=probe.OUT/'placed-out.raw'
        infile.write_bytes(struct.pack(f'<{len(samples)}i',*samples))
        cmd=[str(probe.HOST),'-mem',str(mem),'-init',f'{init:x}','-proc',f'{proc:x}',
             '-r7','2','-alloc','1','-audio','0','-frames','16','-blocks',str(len(samples)//16),
             '-inmask','1','-in',str(infile),'-out',str(outfile),'-params','64,2,2,0,127,127','-guard','256']
        run=subprocess.run(cmd,check=True,capture_output=True,text=True)
        probe.check_guard(run.stdout+run.stderr)
        raw=outfile.read_bytes();values=struct.unpack(f'<{len(raw)//4}i',raw)
        require(values[::2]==reference and values[1::2]==reference,
                f'placed payload {payload} matches standalone DSP bit for bit')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--standalone',action='store_true')
    ap.add_argument('--skip-oracle',action='store_true',help='development only; not an acceptance run')
    args=ap.parse_args()
    os.chdir(ROOT)
    pin_gate()
    if not args.skip_oracle: oracle_gate()
    samples,reference=dsp_gates()
    if not args.standalone: image_gate(samples,reference)
    print(f'PASS CHOW TAPE {"standalone DSP only" if args.standalone else "DSP and placed-image"} gates; artifacts: {probe.OUT}')


if __name__=='__main__':
    main()
