# Third-party notices

This repository holds no third-party code. The packages below are fetched by `uv sync` and
keep their own licences. The licence named is the one each project publishes; check the
installed version if it matters to you.

## Always installed

| Package | Licence | Used for |
| --- | --- | --- |
| [pygame-ce](https://github.com/pygame-community/pygame-ce) | LGPL-2.1 (bundles SDL2, zlib licence) | window, drawing, sound |

## Camera input (`--extra camera`, `--extra realsense`)

| Package | Licence | Used for |
| --- | --- | --- |
| [ultralytics](https://github.com/ultralytics/ultralytics) | **AGPL-3.0**, or a paid Ultralytics Enterprise licence | pose estimation |
| YOLO26 pose weights (`yolo26*-pose.pt`) | **AGPL-3.0**, same terms as above | downloaded by ultralytics on first run, not stored here |
| [torch](https://github.com/pytorch/pytorch), torchvision | BSD-3-Clause | pulled in by ultralytics |
| [opencv-python](https://github.com/opencv/opencv-python) | Apache-2.0 (the wheels bundle FFmpeg and, on Linux, Qt, both LGPL) | camera capture |
| [numpy](https://numpy.org) | BSD-3-Clause | arrays |
| [lap](https://github.com/gatagat/lap) | BSD-2-Clause | tracker assignment |
| [coremltools](https://github.com/apple/coremltools) | BSD-3-Clause | Core ML export on macOS |
| [pyobjc](https://github.com/ronaldoussoren/pyobjc) | MIT | camera names and permission on macOS |
| [pyrealsense2](https://github.com/IntelRealSense/librealsense) | Apache-2.0 | RealSense depth |
| [pyrealsense2-macosx](https://github.com/cansik/pyrealsense2-macosx) | Apache-2.0 | community macOS build of the same |

Ultralytics and its weights are the only copyleft part. The games run without them on the
keyboard and mouse stand-in. With camera input turned on, the running program includes
Ultralytics, and Ultralytics' terms ask that such a project be open source under AGPL-3.0
unless an Enterprise licence is bought: https://www.ultralytics.com/license

## Development and asset tools (not needed to play)

| Package | Licence | Used for |
| --- | --- | --- |
| [pytest](https://github.com/pytest-dev/pytest) | MIT | tests |
| [Pillow](https://github.com/python-pillow/Pillow) | MIT-CMU | asset scripts |
| [scipy](https://scipy.org) | BSD-3-Clause | asset scripts |
| [rembg](https://github.com/danielgatis/rembg) | MIT | cutting subjects out of photos |
| DejaVu Sans Bold | Bitstream Vera / DejaVu font licence | lettering drawn into one Pēdējais tramvajs sprite; the font file is not stored here |

## Pictures

The digitized sprites and backdrops are adaptations of photographs listed in the
[Open Images](https://storage.googleapis.com/openimages/web/index.html) dataset under
CC BY 2.0. Every photo, its author and its source is in [CREDITS.md](CREDITS.md), along with
what was changed. Anyone who reuses those pictures must keep that attribution. Open Images
lists the licences as given on Flickr and does not guarantee them.

The other sprites, the covers, the pixel font (`engine/rbg/font.py`), the sound effects and the
music are drawn or synthesized by the scripts in this repository.
