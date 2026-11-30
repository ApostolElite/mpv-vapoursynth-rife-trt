import vapoursynth as vs
from vapoursynth import core
from fractions import Fraction
import vsmlrt

core.max_cache_size = 4096

if "video_in" not in globals():
    raise RuntimeError("mpv did not provide video_in")

clip = video_in
fps = Fraction(str(container_fps)).limit_denominator(1001)

# Входной клип: YUV без переданной VapourSynth матрицы.
# Явно указываем BT.709 при преобразовании YUV -> RGB.
clip = core.resize.Bicubic(
    clip,
    format=vs.RGBH,
    matrix_in_s="709"
)

backend = vsmlrt.Backend.TRT(
    fp16=True,
    output_format=1,
    num_streams=1,
    use_cuda_graph=False,
    static_shape=True
)

clip = vsmlrt.RIFE(
    clip,
    multi=2,
    model=vsmlrt.RIFEModel.v4_25,
    backend=backend,
    _implementation=2
)

clip = core.std.AssumeFPS(
    clip,
    fpsnum=fps.numerator * 2,
    fpsden=fps.denominator
)

# Выход обратно в YUV, с матрицей BT.709.
clip = core.resize.Bicubic(
    clip,
    format=vs.YUV420P10,
    matrix_s="709"
)

clip.set_output()