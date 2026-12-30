"""Crea ejemplo/demo.mp4: un fondo de luces suaves, hecho por código, para probar la skill sin grabar nada."""
import math, subprocess
from pathlib import Path
import numpy as np

W, H, FPS, S = 270, 480, 30, 15.6
y, x = np.mgrid[0:H, 0:W].astype(np.float32)
LUCES = [(.2, .22, 95, (92, 60, 34), .5), (.85, .12, 120, (30, 62, 78), .9), (.75, .5, 80, (70, 44, 30), 1.7),
         (.15, .7, 130, (22, 48, 60), 2.6), (.6, .95, 110, (54, 34, 26), 3.3)]
sal = Path(__file__).with_name("demo.mp4")
p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                      "-i", "-", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest", "-vf",
                      "scale=1080:1920:flags=bicubic,noise=alls=4:allf=t,format=yuv420p", "-c:v", "libx264", "-crf", "18",
                      "-c:a", "aac", str(sal)], stdin=subprocess.PIPE)
for n in range(round(S * FPS)):
    t, c = n / FPS, np.full((H, W, 3), (13, 17, 21), np.float32)
    for a, b, r, col, f in LUCES:
        cx, cy = (a + .05 * math.sin(t * .5 + f)) * W, (b + .03 * math.cos(t * .4 + f)) * H
        c += np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (2 * r * r))[..., None] * np.array(col, np.float32)
    p.stdin.write(np.clip(c, 0, 255).astype(np.uint8).tobytes())
p.stdin.close()
p.wait()
print(sal)
