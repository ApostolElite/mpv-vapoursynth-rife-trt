import vapoursynth as vs
from vapoursynth import core
from fractions import Fraction
import vsmlrt

# Даем 12 потоков (хватит для загрузки 9950X3D без переполнения)
core.num_threads = 12
# Выделяем жесткий лимит в 32 ГБ (32768 МБ) оперативной памяти под кэш кадров
core.max_cache_size = 32768

if "video_in" not in globals():
    raise RuntimeError("mpv did not provide video_in")

clip = video_in
fps = Fraction(str(container_fps)).limit_denominator(1001)
target_fps = Fraction(str(display_fps)).limit_denominator(1001)

# Умножение до частоты дисплея
multi_factor = float(target_fps / fps)

# SDR BT.709 тест (позже заменим для HDR)
clip = core.resize.Bicubic(clip, format=vs.RGBH, matrix_in_s="709")

backend = vsmlrt.Backend.TRT(
    fp16=True,
    output_format=1,
    num_streams=1, # КРИТИЧНО для 4K: оставляем 1 поток, иначе 16 ГБ VRAM на 5070 Ti закончатся
    use_cuda_graph=False,
    static_shape=True
)

clip = vsmlrt.RIFE(
    clip,
    multi=multi_factor,
    model=vsmlrt.RIFEModel.v4_25,
    backend=backend,
    _implementation=2
)

clip = core.std.AssumeFPS(clip, fpsnum=target_fps.numerator, fpsden=target_fps.denominator)

clip = core.resize.Bicubic(clip, format=vs.YUV420P10, matrix_s="709")
clip.set_output()