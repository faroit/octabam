## CHOW TAPE controls

CHOW TAPE is an experimental stereo tape insert based on Jatin Chowdhury's
magnetic hysteresis model. It is available in the `chowtape` test remix;
it is not included in the official remixes. Both DSP payloads pass render
comparisons and the local firmware menu gates pass. USB enumeration passes
under the MK I emulator configuration. Real-project playback and physical
Octatrack tests are pending.

The test remix keeps FILTER on FX1. DJ EQ is omitted to make room for the
trained-model tables in DSP memory.

| Control | Use |
|---|---|
| DRV | Drive the magnetic model. Zero is minimum drive, not bypass. |
| SAT | Choose one of five saturation settings, 0–4. |
| BIAS | Choose one of five bias settings, 0–4. |
| WOW | Add slow pitch movement and a small flutter component. Zero disables the transport delay. |
| TONE | Darken the playback; 127 leaves the bandwidth unchanged. |
| MIX | Blend dry and processed sound. Zero is dry; 127 is fully processed. |

SAT and BIAS have five settings each. This is a reduced adaptation of CHOW
Tape's STN mode; it does not reproduce the whole desktop plugin. In
particular, its oversampling, playback filtering and transport are simpler.

The test remix declares at most one instance on tracks 1–4 and one on tracks
5–8. The chooser does not enforce that limit, and hardware timing has not yet
established a safe load. It cannot share a remix with the bus servers because
it uses a per-slot audio buffer. See [choosing a remix](../../choosing.md)
for the tested alternatives.
