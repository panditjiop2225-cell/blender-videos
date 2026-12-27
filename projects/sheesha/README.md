# Sheesha – VYX voxel lyric reel

23.6 s, 1080 x 1920, 24 fps, 84 BPM (33 beats). Lyrics in Devanagari, timed to the song played straight through.

    ../../setup.sh                                     # installs Blender and Pillow
    python3 film.py frames --scale 75 --samples 4 --skip-existing
    python3 beat.py beat.wav
    python3 post.py frames beat.wav sheesha_vyx.mp4

Quick look at single moments: `python3 film.py test --beats 1.7,8.6,30.4 --scale 40 --samples 6`

| File | What it does |
|---|---|
| `timing.py` | tempo, length, cuts and whips |
| `vox.py` | voxel grids to meshes, block material |
| `chars.py` | locked girl and boy designs, rig, live faces |
| `sets.py` | mirror room, village lane, sunflower field |
| `lyric.py` | 3D block lyrics |
| `film.py` | timing, acting, cameras |
| `beat.py`, `post.py` | original beat; whip pans, glow, encode |

## Lining up the song

No cuts: start the song at **0:20.0** of the official lyric video and let it play.

| Beat | Reel time | Lyric | Scene |
|---|---|---|---|
| 0 | 0:00.0 | तेरे कर द्यूँ हवाले काळा डोरा छोरी का | mirror hook; she gives him her black thread |
| 4.75 | 0:03.4 | हाय जब तै रै पकड़्या यो हाथ तन्नै मेरा | he takes her hand in the lane |
| 8.95 | 0:06.4 | थोड़ी-थोड़ी मैं तो घबराँदी फ़िरूँ सूँ | she runs, hides behind a pillar |
| 12.4 | 0:08.9 | हो मैं तो देख-देख शीशा शरमाँदी फ़िरूँ सूँ | round mirror, then a wall of mirrors |
| 16.65 | 0:11.9 | मैं तो देख-देख शीशा शरमाँदी फ़िरूँ सूँ | mirror among the sunflowers; everything bows |
| 20.85 | 0:14.9 | देख-देख शीशा शरमाँदी फ़िरूँ सूँ | he holds up a mirror; she hides behind it |
| 24.85 | 0:17.8 | मैं तो देख-देख शीशा शरमाँदी फ़िरूँ सूँ | flower in her hair, mirror becomes a heart |
| 31 | 0:22.1 | | VYX |

The song itself is not in this repository or in the exported video.
