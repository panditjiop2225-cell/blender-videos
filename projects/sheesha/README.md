# Sheesha – VYX voxel lyric reel

21.4 s, 1080 x 1920, 24 fps, 84 BPM (30 beats). Every phrase lasts 4 beats.

    ../../setup.sh                                     # installs Blender and Pillow
    python3 film.py frames --scale 75 --samples 4 --skip-existing
    python3 beat.py beat.wav
    python3 post.py frames beat.wav sheesha_vyx.mp4

Quick look at single moments: `python3 film.py test --beats 1.7,5.2,27.4 --scale 40 --samples 6`

| File | What it does |
|---|---|
| `vox.py` | voxel grids to meshes, block material |
| `chars.py` | locked girl and boy designs, rig, live faces |
| `sets.py` | mirror room, village lane, sunflower field |
| `lyric.py` | 3D block lyrics |
| `film.py` | timing, acting, cameras |
| `beat.py`, `post.py` | original beat; whip pans, glow, encode |

## Lining up the song

The five phrases are not sung back to back in the song, so the overlay needs one cut:

| Reel time | Song time | Phrases |
|---|---|---|
| 0:00.00 – 0:09.29 | 0:22.14 – 0:31.42 | 1, 2, 3 |
| 0:09.29 – 0:21.43 | 1:31.42 – 1:43.57 | 4, 5, payoff, end card |

Song times refer to the official lyric video. Both cut points sit on the beat.

| Beat | Reel time | Scene |
|---|---|---|
| 0 | 0:00.00 | Hook: mirror |
| 2 | 0:01.43 | Jib te re pakda yo hath tanne mera |
| 6 | 0:04.29 | Thodi thodi main to ghabrandi phiru su |
| 10 | 0:07.14 | Main to dekh dekh sheesha sharmandi phiru su |
| 14 | 0:10.00 | Aakhya me aankh manne ghali jo beran |
| 18 | 0:12.86 | Teri jhuk gayi thi aankh sharma ke ne beran |
| 22 | 0:15.71 | Flower, heart mirror |
| 28 | 0:20.00 | VYX |

The song itself is not in this repository or in the exported video.
