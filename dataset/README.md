# Matterport3D goes here

The benchmark is built on [Matterport3D](https://niessner.github.io/Matterport/) (Chang et al., 3DV 2017). Its terms
do not allow redistribution, so this repository ships no image from it. To use the benchmark:

1. Request access on the Matterport3D page (sign the [Terms of Use](http://kaldir.vc.in.tum.de/matterport/MP_TOS.pdf));
   you receive the official download script `download_mp.py`.
2. Download the **`undistorted_color_images`** of all 90 scans (the benchmark uses 1,266 of their photographs, listed
   in [`required_photos.txt`](required_photos.txt); the scans' other file types are only needed for the provenance
   code, see below):

   ```bash
   python download_mp.py -o dataset --type undistorted_color_images
   ```

3. Unzip so that the photographs sit at `dataset/v1/scans/<scan>/undistorted_color_images/<photo>.jpg`. To extract
   only the photographs the benchmark uses:

   ```bash
   cd dataset/v1/scans
   for z in */undistorted_color_images.zip; do
     scan=${z%%/*}
     unzip -q -o "$z" $(grep "^v1/scans/$scan/" ../../required_photos.txt | sed 's|^v1/scans/||')
   done
   ```

   (Each zip stores `<scan>/undistorted_color_images/<photo>.jpg`; the image rebuilder also accepts a zip unpacked
   inside its scan folder, `<scan>/<scan>/undistorted_color_images/...`.)

4. Rebuild the benchmark's images from them and check every one against its recorded hash:

   ```bash
   .venv/bin/python scripts/materialize_images.py
   ```

Expected layout:

```
dataset/
  v1/scans/
    17DRP5sb8fy/undistorted_color_images/*.jpg
    1LXtFkjw3qL/undistorted_color_images/*.jpg
    ... (90 scans)
```

**Only for the provenance code** (how the Stage 2 walks were found, `provenance/stage2_walks/`): the walk census also
read `house_segmentations` (rooms, region labels, objects), `matterport_mesh` with its segmentation files,
`undistorted_camera_parameters` and `undistorted_depth_images`, plus the Matterport3DSimulator connectivity graphs.
None of these is needed to rebuild, run or score the benchmark.
