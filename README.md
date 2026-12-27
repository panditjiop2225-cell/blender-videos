# blender-videos

3D videos made with Blender and Python.

    ./setup.sh                              # install Blender
    python3 shots/example.py still          # one test frame
    python3 shots/example.py preview        # fast low-res video
    python3 shots/example.py final          # full quality (slow without a GPU)

- `kit/studio.py` – reusable lights, camera, materials and rendering for new shots
- `projects/sheesha/` – voxel lyric reel
- `assets/` – models, logos, HDRIs you want to use

Renders go to `out/`, which is not committed.
