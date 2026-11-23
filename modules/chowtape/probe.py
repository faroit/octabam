"""Firmware-free DSP harness. Authored setup, no stock code or bytes.

This tests the module arithmetic only, not stock dispatch or integration.
"""
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import model

ROOT = Path(__file__).resolve().parents[2]
HOST = ROOT / 'vendor/dsp56300/build/source/dsp_host/dsp_host'
ASM = HOST.with_name('dsp_asm')
BASE = ROOT / 'out/chowtape'
BASE.mkdir(parents=True, exist_ok=True)
OUT = Path(tempfile.mkdtemp(prefix='probe-', dir=BASE))


def build(*, table_space="p", dirty=0):
    OUT.mkdir(parents=True, exist_ok=True)
    source = (model.ROOT / 'chowtape.asm').read_text().replace('$fab1e0', '$8000')
    if table_space == 'x':
        source = source.replace('p:(', 'x:(')
    (OUT / 'probe.asm').write_text(source)
    subprocess.run([str(ASM), '-in', str(OUT/'probe.asm'), '-org', '2000',
                    '-out', str(OUT/'probe.bin'), '-sym', str(OUT/'probe.sym')], check=True)
    symbols = {k: int(v, 16) for k, v in (l.split() for l in (OUT/'probe.sym').read_text().splitlines())}
    raw = (OUT/'probe.bin').read_bytes()
    code = [int.from_bytes(raw[i:i+3], 'little') for i in range(0, len(raw), 3)]
    with (OUT/'probe.mem').open('wb') as f:
        def record(space, addr, data):
            f.write(struct.pack('<BII', space, addr, len(data)))
            f.write(struct.pack(f'<{len(data)}I', *data))
        record(0, 0x2000, code)
        record(0 if table_space == 'p' else 1, 0x8000, model.tables())
        record(0, 0x100, [0, 0])  # authored two-NOP context stub
        for addr, val in {0x415:0x1000, 0x419:0x1100, 0x208:0x1200,
                          0x20a:0x6000, 0x20d:16, 0x256:0x4000,
                          0x255:0x1000, 0x258:0x8000}.items():
            record(1, addr, [val])
        if dirty:
            record(1, 0x6200, [dirty]*256)
        f.write(struct.pack('<BII', 0xff, 0, 0))
    return symbols


def check_guard(log):
    """The host exits zero for stray writes that miss loaded modules."""
    counts = re.findall(r'(\d+) stray write regions, (\d+) CLOBBERING a loaded module', log)
    if not counts or any(int(stray) or int(clobbers) for stray, clobbers in counts):
        raise AssertionError('missing or nonzero DSP memory-guard report:\n' + log)


def render(samples, params=(64,2,2,0,127,127), extra=(), symbols=None, stereo=False):
    if not samples or len(samples) % (32 if stereo else 16):
        raise ValueError('input must contain whole, nonempty 16-frame blocks')
    symbols = symbols or {k:int(v,16) for k,v in (l.split() for l in (OUT/'probe.sym').read_text().splitlines())}
    (OUT/'input.raw').write_bytes(struct.pack(f'<{len(samples)}i', *samples))
    cmd = [str(HOST), '-mem', str(OUT/'probe.mem'), '-ctx', '100,101,102',
           '-init', f'{symbols["init"]:x}', '-proc', f'{symbols["proc"]:x}',
           '-r7','2','-alloc','1','-audio','0','-frames','16','-blocks',str(len(samples)//(32 if stereo else 16)),
           '-inmask','1','-in',str(OUT/'input.raw'),'-out',str(OUT/'output.raw'),
           '-params',','.join(map(str,params)), *(['-stereo'] if stereo else []), *extra]
    p = subprocess.run(cmd, capture_output=True, text=True)
    (OUT/'host.log').write_text(p.stdout+p.stderr)
    if p.returncode:
        raise RuntimeError(f"host exit {p.returncode}: " + p.stdout+p.stderr)
    if '-guard' in extra:
        check_guard(p.stdout+p.stderr)
    raw=(OUT/'output.raw').read_bytes()
    expected_bytes = len(samples) * (4 if stereo else 8)
    if len(raw) != expected_bytes:
        raise AssertionError(f'host returned {len(raw)} bytes; expected {expected_bytes}')
    values=struct.unpack(f'<{len(raw)//4}i',raw)
    return values[::2], values[1::2], p.stdout+p.stderr


if __name__ == '__main__':
    import math
    symbols=build()
    x=[round(.2*model.Q*math.sin(2*math.pi*440*i/44100)) for i in range(4096)]
    left,right,log=render(x,symbols=symbols)
    print(log[-2500:])
    print('peak',max(map(abs,left))/model.Q,'stereo equal',left==right)
