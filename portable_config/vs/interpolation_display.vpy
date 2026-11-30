import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from interpolation_common import run

run(video_in, container_fps, display_fps, "display")
