"""Experimental CHOW TAPE alone; first validate one instance per core."""
from remix.schema import Proof, Remix
REMIX = Remix(name='chowtape', family='effects', proof=Proof.RENDER,
              proof_note='both placed DSP payloads and local firmware gates pass; project playback and hardware timing pending',
              doc='CHOW TAPE alone; experimental stereo tape insert, one per core.',
              # An empty tuple retains stock FX1, including DJ EQ's curve
              # bank. Keep FILTER explicitly so the STN tables can use X.
              modules=('CHOW TAPE',), fallback='NONE', fx1=('FILTER',))
