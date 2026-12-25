# Audio credits: Ruins of Aster (Bí mật khu di tích)

All 67 audio files in this folder (ambience, spatial loops, music, stingers, sound effects and
footsteps) were **procedurally synthesized for this project** by the Python scripts in `../audio_src/`.

- **No third-party samples, recordings, sound libraries or loops were used.** Every sound is
  generated from scratch with numpy/scipy: noise generators, oscillators, filters, envelopes,
  modal synthesis, a stick-slip friction model, a bubble model for water, granular textures
  and convolution with synthetic, noise-based impulse responses.
- All melodies, harmonies and arrangements were written for this project. No existing or
  copyrighted melodies are quoted.
- The audio and its generator scripts are released under the same terms as the rest of the
  project.

## Regenerating

```
cd audio_src
python3 build_all.py      # deterministic (fixed seeds); about 2.5 minutes
```

Requirements: Python 3 with numpy, scipy and matplotlib, plus ffmpeg built with libvorbis.
Output is OGG Vorbis (`-c:a libvorbis -q:a 5`) at 44.1 kHz. `python-soundfile` is optional. When
it is installed, `check_audio.py` uses it for sample-exact decoding.

| Script | Produces |
|---|---|
| `audiolib.py` | Shared DSP: periodic noise, circular filtering, STFT noise, synthetic reverb, limiter, loop-seam tools, OGG output |
| `nature.py` | Birds (8 call types), cicadas and crickets, wind and leaves, bubbles, water and drips |
| `mech.py` | Creaks, stone grinding, metal scrapes, modal wood/bronze/stone impacts, ratchets, cloth, paper, whooshes |
| `instruments.py` | Zither pluck, kalimba, stone lithophone, bronze bell, pad, drone, bamboo flute |
| `gen_ambience.py` | `amb_*.ogg` |
| `gen_spatial.py` | `loop_*.ogg` |
| `gen_music.py` | `mus_*.ogg`, `stinger_discovery.ogg` |
| `gen_sfx.py` | UI, item and mechanism one-shots |
| `gen_footsteps.py` | `step_<surface>_<1-4>.ogg` |
| `gen_crow.py` | `crow_caw_<0-3>.ogg` (bản 8: distant crow calls) |
| `check_audio.py` | `manifest.json` and the spectrograms in `check/` |
