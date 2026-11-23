"""stock effects with STEP JUMP: a held trig key repeats its step on every selected track."""

from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="step-jump",
    family="mods", evidence=(Evidence(Level.EMULATOR),),
    doc="stock effects with STEP JUMP: a held trig key repeats its step on every selected track.",
    modules=("STEP JUMP",
             "FILTER", "EQUALIZER", "DJ EQ", "PHASER", "FLANGER",
             "CHORUS", "SPATIALIZER", "COMB FILTER", "COMPRESSOR", "LO-FI",
             "DELAY", "PLATE REV", "SPRING REV", "DARK REV"),
    fallback="NONE",
)
