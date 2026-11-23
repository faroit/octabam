"""CHOW TAPE: fixed-point adaptation of Jatin Chowdhury's STN tape core."""
import importlib.util
from pathlib import Path
from remix.schema import (BusRole, Category, Claims, DspSection, Formatter,
                          Gate, Harness, Kind, MenuEntry, Module, Param, Proof, YBase)

_spec = importlib.util.spec_from_file_location('chowtape_tables', Path(__file__).with_name('model.py'))
_model = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_model)

MODULE = Module(
    name='chowtape', key='CHOW TAPE', kind=Kind.DSP_EFFECT,
    category=Category.TRACK, author='Jatin Chowdhury (CHOW Tape), adapted here',
    author_url='https://github.com/jatinchowdhury18/AnalogTapeModel',
    proof=Proof.RENDER, proof_note='both placed DSP payloads and local firmware gates pass; project playback and hardware timing pending',
    doc='Stereo tape hysteresis: 25 upstream STN voices, drive, wow/flutter, tone and mix. Experimental; one per core.',
    menu=MenuEntry(fx2_id=0x0a, donor_desc=0x400d5726,
                   abbr=b'CHOW', fullname=b'Chow Tape', build_tag=False),
    params=(
        Param(b'DRV', 64, active=True, formatter=Formatter.PLAIN,
              doc='continuous drive into the magnetic model'),
        Param(b'SAT', 2, 5, active=True, formatter=Formatter.STEPPED,
              labels=('0', '1', '2', '3', '4'),
              doc='five upstream saturation settings: 0, 25, 50, 75, 100 percent'),
        Param(b'BIAS', 2, 5, active=True, formatter=Formatter.STEPPED,
              labels=('0', '1', '2', '3', '4'),
              doc='five plugin bias settings: 0, 20, 50, 80, 100 percent'),
        Param(b'WOW', 0, active=True, formatter=Formatter.PLAIN,
              doc='0 bypasses the transport delay; above zero adds capstan wow and flutter'),
        Param(b'TONE', 100, active=True, formatter=Formatter.PLAIN,
              doc='playback low-pass, 1..18 kHz; 127 bypasses the filter'),
        Param(b'MIX', 127, active=True, formatter=Formatter.PLAIN,
              doc='dry/wet; 0 exact dry and 127 full wet'),
        *(Param() for _ in range(6)),
    ),
    dsp=DspSection(asm='modules/chowtape/chowtape.asm', priority=11,
                   ptable=_model.tables(), bus_role=BusRole.NONE, ybase=YBase.NEVER,
                   r7_latch_slot=None, gate_label=None, max_per_core=1),
    claims=Claims(stock_instance_buffer=True, buffer_words=256),
    harness=Harness(layout_char="4", is_server=False),
    gates=(Gate('tools/verify/verify_chowtape.py', remix_arg=False),),
    dear={'DRV':127, 'SAT':4, 'BIAS':4, 'WOW':127, 'TONE':0, 'MIX':64},
)
