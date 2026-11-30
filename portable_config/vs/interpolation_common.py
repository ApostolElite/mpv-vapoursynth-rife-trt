# Shared RIFE pipeline for mpv + VapourSynth API4 + vs-mlrt/TensorRT.
# Supports SDR BT.709, HDR10/PQ, HLG and Dolby Vision (Profile 8)
# using metadata exported by rife_modes.lua.

import json
import math
import os
from fractions import Fraction

import vapoursynth as vs
from vapoursynth import core
import vsmlrt

core.num_threads = min(8, os.cpu_count() or 8)
core.max_cache_size = 2048

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PARAMS_FILE = os.path.join(SCRIPT_DIR, "mpv_video_params.json")
ENGINE_DIR = os.path.join(SCRIPT_DIR, ".vsjet", "vsscale", "artifact")

MATRIX_MAP = {
    "bt.709": "709",
    "bt.2020-ncl": "2020ncl",
    "bt.2020-cl": "2020cl",
    "bt.601-525": "170m",
    "bt.601-625": "470bg",
    "smpte-170m": "170m",
    "smpte-240m": "240m",
    "bt.470bg": "470bg",
    "fcc": "fcc",
    "ycgco": "ycgco",
    "ictcp": "ictcp",
    # Dolby Vision (Profile 8 / HDR10-compatible): mpv's internal DV decoder
    # outputs BT.2020 NCL pixels; the "dolbyvision" tag is metadata only.
    "dolbyvision": "2020ncl",
}

TRANSFER_MAP = {
    "pq": "st2084",
    "smpte2084": "st2084",
    "st2084": "st2084",
    "hlg": "std-b67",
    "arib-std-b67": "std-b67",
    "std-b67": "std-b67",
    "bt.1886": "709",
    "bt.709": "709",
    "bt.601": "601",
    "smpte-170m": "601",
    "smpte-240m": "240m",
    "srgb": "srgb",
    "linear": "linear",
    "gamma2.2": "709",
}

PRIMARIES_MAP = {
    "bt.709": "709",
    "bt.2020": "2020",
    "bt.601-525": "170m",
    "bt.601-625": "470bg",
    "smpte-170m": "170m",
    "smpte-240m": "240m",
    "bt.470bg": "470bg",
    "dci-p3": "st431-2",
    "display-p3": "st432-1",
}


def _read_video_params():
    if not os.path.isfile(PARAMS_FILE):
        raise RuntimeError(
            "mpv_video_params.json not found. Install portable_config/scripts/rife_modes.lua, "
            "restart mpv, load a video, then activate RIFE."
        )
    with open(PARAMS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise RuntimeError("Invalid mpv_video_params.json")
    return data


def _map_color(name, mapping, kind):
    if not name:
        raise RuntimeError(f"mpv did not report {kind} in video-params")
    key = str(name).strip().lower()
    if key not in mapping:
        raise RuntimeError(
            f"Unsupported {kind} '{name}'. Refusing to guess and risk wrong HDR/SDR colors."
        )
    return mapping[key]


def _fps_fraction(value, label):
    try:
        value = float(value)
    except (TypeError, ValueError):
        raise RuntimeError(f"Cannot read {label}: {value!r}")
    if not math.isfinite(value) or value <= 0:
        raise RuntimeError(f"Invalid {label}: {value!r}")
    return Fraction(str(value)).limit_denominator(1001)


def _resolve_color(data):
    matrix = _map_color(data.get("colormatrix"), MATRIX_MAP, "colormatrix")
    transfer = _map_color(data.get("gamma"), TRANSFER_MAP, "gamma/transfer")
    primaries = _map_color(data.get("primaries"), PRIMARIES_MAP, "primaries")
    levels = str(data.get("colorlevels") or "limited").lower()
    if levels not in ("limited", "full"):
        levels = "limited"
    return matrix, transfer, primaries, levels


def _target_fps(mode, display_fps):
    if mode == "60":
        return Fraction(60, 1)
    if mode == "display":
        try:
            return _fps_fraction(display_fps, "display_fps")
        except RuntimeError:
            # mpv documents display_fps may be 0/unavailable. Use 60 as safe fallback.
            return Fraction(60, 1)
    raise RuntimeError(f"Unknown RIFE target mode: {mode}")


def _rife_cap_dimensions(width, height, target_fps):
    # Keep RIFE within real-time throughput budgets measured on RTX 5070 Ti
    # (num_streams=2, CUDA Graph, FP16):
    # - 1080p (~86 fps) for <=65 FPS targets
    # - 900p  (~120 fps) for <=125 FPS targets
    # - 720p  (~200 fps) for >125 FPS targets (e.g. 165 Hz)
    fps_val = float(target_fps)
    if fps_val <= 65.0:
        max_w, max_h = 1920, 1080
    elif fps_val <= 125.0:
        max_w, max_h = 1600, 900
    else:
        max_w, max_h = 1280, 720

    if width <= max_w and height <= max_h:
        return width, height

    scale = min(max_w / width, max_h / height)
    # Keep even dimensions required by YUV420P10 output.
    out_w = max(2, int(round(width * scale / 2)) * 2)
    out_h = max(2, int(round(height * scale / 2)) * 2)
    return out_w, out_h


def run(video_in, container_fps, display_fps, mode):
    if video_in is None:
        raise RuntimeError("mpv did not provide video_in")

    source_fps = _fps_fraction(container_fps, "container_fps")
    target_fps = _target_fps(mode, display_fps)
    factor = target_fps / source_fps

    data = _read_video_params()
    matrix, transfer, primaries, levels = _resolve_color(data)

    proc_w, proc_h = _rife_cap_dimensions(video_in.width, video_in.height, target_fps)

    print(
        "RIFE mode={0}; source={1}; target={2}; factor={3}; size={4}x{5}->{6}x{7}; "
        "matrix={8}; transfer={9}; primaries={10}; range={11}".format(
            mode,
            source_fps,
            target_fps,
            factor,
            video_in.width,
            video_in.height,
            proc_w,
            proc_h,
            matrix,
            transfer,
            primaries,
            levels,
        )
    )

    # Do not generate frames when the source is already effectively at the target rate.
    if factor <= Fraction(102, 100):
        print("RIFE bypass: source FPS is already at/above target (within 2%).")
        video_in.set_output()
        return

    # Keep the original transfer curve and primaries on both sides of the YUV/RGB
    # conversion. This is not tone mapping; mpv remains responsible for HDR display mapping.
    if proc_w != video_in.width or proc_h != video_in.height:
        clip = core.resize.Spline36(
            video_in,
            width=proc_w,
            height=proc_h,
            format=vs.RGBH,
            matrix_in_s=matrix,
            transfer_in_s=transfer,
            primaries_in_s=primaries,
            range_in_s=levels,
            transfer_s=transfer,
            primaries_s=primaries,
        )
    else:
        clip = core.resize.Bicubic(
            video_in,
            format=vs.RGBH,
            matrix_in_s=matrix,
            transfer_in_s=transfer,
            primaries_in_s=primaries,
            range_in_s=levels,
            transfer_s=transfer,
            primaries_s=primaries,
        )
    clip = core.std.AssumeFPS(
        clip, fpsnum=source_fps.numerator, fpsden=source_fps.denominator
    )

    backend = vsmlrt.Backend.TRT(
        fp16=True,
        output_format=1,
        num_streams=2,
        use_cuda_graph=True,
        static_shape=True,
        engine_folder=ENGINE_DIR,
    )

    if factor >= 2:
        # video_player=True keeps fractional multi (e.g. 24 -> 60 or 24 -> 165 Hz)
        # lazy via FrameEval instead of pre-allocating millions of frame indices in RAM.
        clip = vsmlrt.RIFE(
            clip,
            multi=factor,
            model=vsmlrt.RIFEModel.v4_25,
            backend=backend,
            _implementation=2,
            video_player=True,
        )
        clip = core.std.AssumeFPS(
            clip, fpsnum=target_fps.numerator, fpsden=target_fps.denominator
        )
    else:
        # RIFE's RIFE() wrapper requires multi >= 2. Generate x2, then sample that
        # interpolated timeline at the exact requested output FPS (e.g. 50 -> 60).
        base = vsmlrt.RIFE(
            clip,
            multi=2,
            model=vsmlrt.RIFEModel.v4_25,
            backend=backend,
            _implementation=2,
        )
        base_fps = source_fps * 2
        base = core.std.AssumeFPS(
            base, fpsnum=base_fps.numerator, fpsden=base_fps.denominator
        )

        out_length = max(
            1,
            min(
                int((base.num_frames - 1) * target_fps / base_fps),
                2**31 - 1,
            ),
        )
        timeline = core.std.BlankClip(base, length=out_length, keep=True)
        step = base_fps / target_fps

        def select_time(n):
            source_index = (n * step.numerator) // step.denominator
            source_index = min(source_index, base.num_frames - 1)
            return base[source_index]

        clip = core.std.FrameEval(timeline, select_time)
        clip = core.std.AssumeFPS(
            clip, fpsnum=target_fps.numerator, fpsden=target_fps.denominator
        )

    # Convert back to 10-bit YUV while keeping the source color encoding.
    clip = core.resize.Bicubic(
        clip,
        format=vs.YUV420P10,
        matrix_s=matrix,
        transfer_s=transfer,
        primaries_s=primaries,
        range_s=levels,
    )
    clip.set_output()
