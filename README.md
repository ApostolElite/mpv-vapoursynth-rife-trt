# Portable mpv + VapourSynth R82 + vs-mlrt TensorRT (RIFE)

Portable Windows configuration for real-time frame interpolation in `mpv` using **VapourSynth R82 (API 4)** and **vs-mlrt / TensorRT 11.4** (`RIFEModel.v4_25`) with automatic SDR BT.709 / HDR10 (PQ) / HLG color preservation.

## Features

- **Portable launcher (`mpv-portable.bat`)**: configures `VSSCRIPT_PATH` and `PATH` for the embedded Python 3.14 / VapourSynth / CUDA / TensorRT runtime without modifying system environment variables.
- **On-demand RIFE modes (`portable_config/input.conf`)**:
  - `F1`: interpolate to **60 FPS** (`interpolation_60.vpy`, profile `VapourSynth`)
  - `F2`: disable interpolation (`VapourSynthDisplay` & `VapourSynth` restore)
  - `F3`: interpolate to **current display refresh rate** (`interpolation_display.vpy`, profile `VapourSynthDisplay`)
- **Color metadata bridge (`portable_config/scripts/rife_modes.lua`)**: exports active `video-params` (`colormatrix`, `gamma`, `primaries`, `colorlevels`) to `portable_config/vs/mpv_video_params.json` so `interpolation_common.py` converts YUV <-> `RGBH` without guessing or tone-mapping away HDR10/HLG.
- **Memory-safe fractional interpolation**: uses `vsmlrt.RIFE(..., video_player=True)` for non-integer multipliers (e.g. `23.976 -> 164.992 Hz` or `24 -> 60 Hz`), bounded `core.max_cache_size = 2048`, `core.num_threads <= 8`, and `buffered-frames=8:concurrent-frames=4`.

## Repository Layout

```text
.
├── mpv-portable.bat                         # Portable mpv launcher with VapourSynth & TRT PATH
├── mpv-register.bat / mpv-unregister.bat    # Optional Windows file association helpers
├── updater.bat                              # shinchiro mpv updater wrapper
├── mpv/fonts.conf                           # Fontconfig settings
└── portable_config/
    ├── mpv.conf                             # D3D11 gpu-next, HDR10/DV profiles, VapourSynth profiles
    ├── input.conf                           # F1 / F2 / F3 RIFE mode keybindings
    ├── scripts/
    │   └── rife_modes.lua                   # Exports mpv video-params to vs/mpv_video_params.json
    └── vs/
        ├── interpolation_common.py          # Shared SDR/HDR RIFE pipeline & TRT backend config
        ├── interpolation_60.vpy             # F1 entrypoint (target 60 FPS)
        ├── interpolation_display.vpy        # F3 entrypoint (target display_fps)
        └── interpolation.vpy                # Legacy standalone BT.709 x2 test script
```

## Runtime Dependencies (Ignored by Git)

Large binaries and Python wheels are excluded via `.gitignore`:

1. **mpv (Windows x64 with VapourSynth)** — `mpv.exe` / `mpv.com` in the repository root.
2. **Embedded Python 3.14 + VapourSynth R82** under `VapourSyth/` with `vsjetpack`, `vapoursynth-mlrt-trt`, `tensorrt-cu13`, `cuda-python`, `nvidia-cuda-runtime`, `onnx`, `onnxconverter-common`, and `ml-dtypes`.
3. **API 4 `vsmlrt.py`** in `VapourSyth/Lib/site-packages/vsmlrt.py`.
4. **RIFE v4.25 ONNX** in `VapourSyth/Lib/site-packages/vapoursynth/plugins/models/rife_v2/rife_v4.25.onnx`.

TensorRT engines are built on first run per resolution and cached in `portable_config/vs/.vsjet/vsscale/artifact/`.
