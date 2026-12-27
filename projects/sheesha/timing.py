"""Shared timing. Beat 0 = 0:20.00 of the official lyric video; the song then runs straight through, no cuts."""
BPM, FPS, BEATS = 84, 24, 33
FRAMES = round(BEATS * 60 / BPM * FPS)
# beat of the cut -> direction of the whip (dx, dy). The last one joins the end card to the opening.
WHIPS = {2.4: (-1, 0), 8.95: (1, 0), 12.4: (-1, 0), 16.65: (0, 1), 20.85: (1, 0), 24.85: (-1, 0), 31: (0, -1), 33: (1, 0)}
HARD = [4.75, 6.9, 10.9, 14.7, 18.9, 22.9, 27.85, 29.2]
