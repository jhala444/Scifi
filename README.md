# Megatower

A 40 s, 9:16, 24 fps film in ten 4 s shots, built entirely by Blender Python and path traced in Cycles.
No downloaded models, textures or HDRIs.

## Render on GitHub

1. Push everything here, including the hidden `.github` folder, to a **public** repository.
2. Actions -> **Render film** -> Run workflow.
3. Run the modes in this order:

| mode | what you get | jobs |
|---|---|---|
| `stills` | 10 full-quality frames, contact sheet, measured render time | 10 |
| `preview` | 540x960, 12 fps draft film with sound | 40 chunks, 20 at a time |
| `final` | 1080x1920, 24 fps film with sound | 40 chunks, 20 at a time |

Download the `megatower-<mode>` artifact when the run finishes.

If a job fails or runs out of time, choose **Re-run failed jobs**. Finished frames are kept.
The stills report projects the final render time from real runner speed: read it before starting `final`.

## Speed without losing quality

- Haze is solved analytically in the materials: no fog volume, no fog noise.
- Haze emission is excluded from light sampling (about 2x faster on the test crop, same picture).
- Instanced crops, grass, leaves and city blocks; the BVH is kept between frames.
- Adaptive sampling (max 128, threshold 0.018) with OpenImageDenoise.
- Frames are interleaved across chunks, so every job carries a similar load.

## Local use

Python 3.13:

    pip install --no-deps bpy==5.1.0 && pip install "numpy>=2" zstandard requests
    python render.py --frames mids --quality look --out stills
    python render.py --frames 240 --quality final --out one

## Where things live

| file | contents |
|---|---|
| `film/shots.py` | camera moves, lens, exposure, sun nudges per shot |
| `film/config.py` | sun direction and strength, quality presets |
| `film/materials.py` | sky colours, haze density, all surfaces |
| `film/towers.py` | towers 07 and 06 |
| `film/village.py`, `landscape.py`, `vegetation.py` | farm, terraces, trees |
| `film/city.py`, `fx.py` | city, mountains, steam, craft, birds |
| `tools/`, `audio/` | measured checks, edit, soundscape |
| `critic/megatower_critic.html` | critic app; works only when opened inside claude.ai |
