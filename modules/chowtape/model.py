"""CHOW Tape STN reference and DSP tables. GPL-3.0-only.

Equations/weights: Jatin Chowdhury, AnalogTapeModel @ UPSTREAM_COMMIT.
The submodule is the source of truth; no copied model blobs. Five points
on each parameter axis keep the bank within the harvested DSP data space.
"""
import hashlib
import json
import math
from pathlib import Path

UPSTREAM_COMMIT = '604372e4ffd9690c3e283362e4598cb43edbb475'
ROOT = Path(__file__).resolve().parent
WIDTHS = (100, 80, 50, 20, 0)  # plugin BIAS is 1 - internal width
SATS = (0, 25, 50, 75, 100)
Q = 1 << 23


def quant(v):
    return max(-Q, min(Q - 1, round(v * Q)))


def models():
    path = ROOT / 'upstream/Plugin/Source/Processors/Hysteresis/STN_Models'
    result = []
    for width in WIDTHS:
        data = json.loads((path / f'hyst_width_{width}.json').read_text())
        for sat in SATS:
            result.append(data[f'drive_{sat}_{width}']['layers'])
    return result


def network(layers, values):
    """Double reference, upstream JSON orientation (input x output)."""
    for layer in layers:
        weights, biases = layer['weights']
        values = [b + sum(x * weights[i][j] for i, x in enumerate(values))
                  for j, b in enumerate(biases)]
        if layer['activation'] == 'tanh':
            values = [math.tanh(x) for x in values]
    return values[0]


class Reference:
    """Upstream STN state equations at 88.2 kHz; no plugin wrapper/EQ."""
    def __init__(self, drive=64, sat=2, bias=2):
        self.layers = models()[bias * 5 + sat]
        self.drive, self.sat, self.bias = drive, sat, bias
        self.h = self.d = self.m = 0.0

    def step(self, h):
        d = 2.5725 * (h - self.h) - 0.75 * self.d  # derivative / 60000
        ms = 2.0 - 1.5 * SATS[self.sat] / 100
        scale = 0.7071 * (0.01 + 6 * self.drive / 127) / ms
        args = [h * scale, d * scale, self.h * scale, self.d * scale, self.m]
        self.m += network(self.layers, args) * (96000 / 88200)
        self.h, self.d = h, d
        return self.m


# Table offsets are API between generator and engine.
WEIGHTS = 0
TANH = 25 * 49
SCALE = TANH + 1025
GAIN = SCALE + 5 * 128
TONE = GAIN + 25


def tables():
    words = []
    for layers in models():
        for index, layer in enumerate(layers):
            weights, biases = layer['weights']
            for j, bias in enumerate(biases):
                words.append(quant(bias / 2))
                words.extend(quant(row[j] / 2) for row in weights)
    words.extend(quant(math.tanh(i / 128)) for i in range(1025))
    for sat in SATS:
        ms = 2 - 1.5 * sat / 100
        words.extend(quant(0.7071 * (0.01 + 6 * d / 127) / ms / 16) for d in range(128))
    for width in WIDTHS:
        for sat in SATS:
            words.append(quant((1 + .6 * width / 100) / (2 - 1.5 * sat / 100) / 4))
    # One-pole playback bandwidth. TONE=127 bypasses it exactly.
    words.extend(quant(1 - math.exp(-2 * math.pi * (1000 * 18 ** (i / 127)) / 44100))
                 if i < 127 else Q - 1 for i in range(128))
    assert len(words) == TONE + 128
    return tuple(w & 0xffffff for w in words)


def model_digest():
    raw = json.dumps(models(), sort_keys=True, separators=(',', ':')).encode()
    return hashlib.sha256(raw).hexdigest()


if __name__ == '__main__':
    print(f'{len(tables())} DSP table words; selected-model SHA256 {model_digest()}')


def render_reference(samples, drive=64, sat=2, bias=2, tone=127):
    """Float STN + the adaptation's 2x linear/box wrapper, DC and tone.

    This is not the full desktop plugin: its oversampling filters and
    physical loss section are deliberately different. The gate says which
    part of the chain is compared.
    """
    ref = Reference(drive, sat, bias)
    prev = dc_x = dc_y = lp = 0.0
    gain = (1 + .6 * WIDTHS[bias] / 100) / (2 - 1.5 * SATS[sat] / 100)
    r = math.exp(-2 * math.pi * 15 / 44100)
    k = 1 - math.exp(-2 * math.pi * (1000 * 18 ** (tone / 127)) / 44100)
    result = []
    for word in samples:
        h = word / Q
        a = ref.step((prev + h) / 2)
        b = ref.step(h)
        prev = h
        value = max(-1, min(1 - 1/Q, (a + b) * .5 * gain))
        dc_y = max(-1, min(1 - 1/Q, value - dc_x + r * dc_y))
        dc_x = value
        lp += k * (dc_y - lp)
        result.append(dc_y if tone == 127 else lp)
    return result
