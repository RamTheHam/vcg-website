"""Make an almost-still, seamlessly looping film from one painted still.

Only water ripples and (for summer) the cloud move; everything else stays put.
All motion is periodic over the clip, so the loop has no seam and needs no reverse pass.
Usage: python scripts/animate-still-films.py spring|summer
Writes films/masters/<name>.mp4 (high-quality master, not shipped); then encode delivery files as described in docs/nordic-films.md.
"""
import sys, subprocess, pathlib
import numpy as np, cv2

W, H, FPS, SECONDS = 720, 1280, 24, 32
N = FPS * SECONDS
ROOT = pathlib.Path(__file__).resolve().parents[1]
name = sys.argv[1]
out = str(ROOT / 'films' / 'masters' / f'{name}.mp4')
img = cv2.resize(cv2.imread(str(ROOT / 'films' / 'masters' / f'{name}.png')), (W, H), interpolation=cv2.INTER_AREA)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)

def poly_mask(points, feather):
    m = np.zeros((H, W), np.uint8)
    cv2.fillPoly(m, [np.array(points, np.int32)], 255)
    m = cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), feather)
    return m

class Wave:
    """sin(spatial(x,y) - 2*pi*n*t/N), with the spatial part precomputed."""
    def __init__(self, spatial, n, amp):
        self.S, self.C, self.n, self.amp = np.sin(spatial), np.cos(spatial), n, amp
    def at(self, f):
        th = 2 * np.pi * self.n * f / N
        return self.amp * (self.S * np.cos(th) - self.C * np.sin(th))

rng = np.random.default_rng(7)

if name == 'summer':
    horizon = 850.0
    water = poly_mask([(0, 864), (380, 864), (380, 870), (300, 903), (250, 920), (232, 930), (250, 938),
                       (330, 938), (450, 946), (600, 952), (720, 954), (720, H), (0, H)], 4)
    sky = poly_mask([(0, 0), (W, 0), (W, 600), (560, 620), (470, 700), (430, 740), (0, 740)], 24)
    depth = np.clip(yy - horizon + 6, 1, None) ** 0.55   # ripples crowd together towards the horizon
    fade = np.clip((yy - horizon) / 260, 0.25, 1.0)       # and get smaller in the distance
    water_waves_x = [Wave(k * depth + 0.012 * xx * s + rng.uniform(0, 6.28), n, a)
                     for k, n, a, s in [(1.9, 14, 0.9, 1), (2.7, 20, 0.55, -1), (1.2, 9, 0.6, 0.5)]]
    water_waves_y = [Wave(2.3 * depth + rng.uniform(0, 6.28), 16, 0.35)]
    # The cloud: a slow sideways drift and a soft billow, both returning to rest over the loop.
    cloud_waves_x = [Wave(0.004 * yy + 0.003 * xx + rng.uniform(0, 6.28), 1, 2.2),
                     Wave(0.011 * yy - 0.007 * xx + rng.uniform(0, 6.28), 2, 1.3)]
    cloud_waves_y = [Wave(0.009 * xx + 0.005 * yy + rng.uniform(0, 6.28), 1, 1.4),
                     Wave(-0.006 * xx + 0.012 * yy + rng.uniform(0, 6.28), 3, 0.7)]
    drift = 3.5  # px, sideways, eased in and out over the loop
    def field(f):
        dx = water * fade * sum(w.at(f) for w in water_waves_x)
        dy = water * fade * sum(w.at(f) for w in water_waves_y)
        dx += sky * (sum(w.at(f) for w in cloud_waves_x) + drift * np.sin(2 * np.pi * f / N))
        dy += sky * sum(w.at(f) for w in cloud_waves_y)
        return dx, dy
    glow = None
else:  # spring
    water = poly_mask([(150, 760), (300, 760), (290, 800), (380, 830), (470, 850), (500, 870), (520, 900),
                       (555, 922), (500, 960), (440, 1000), (520, 1040), (560, 1080), (620, 1120), (680, 1160),
                       (720, 1200), (720, H), (0, H), (0, 1240), (100, 1220), (110, 1140), (0, 1090), (0, 1080),
                       (40, 1040), (120, 1000), (200, 960), (150, 920), (190, 880), (260, 862), (200, 840),
                       (195, 800)], 5)
    top = 760.0
    depth = np.clip(yy - top + 6, 1, None) ** 0.6
    fade = np.clip((yy - top) / 380, 0.3, 1.0)
    # The stream runs towards the viewer: ripples travel downwards (phase falls with depth over time).
    water_waves_x = [Wave(k * depth + 0.01 * xx * s + rng.uniform(0, 6.28), n, a)
                     for k, n, a, s in [(1.6, 18, 1.0, 1), (2.4, 26, 0.55, -1), (1.0, 11, 0.5, 0.4)]]
    water_waves_y = [Wave(2.0 * depth + rng.uniform(0, 6.28), 20, 0.4)]
    # Morning haze on the left breathes very slightly brighter and back.
    glow = cv2.GaussianBlur(((xx < 260) & (yy > 250) & (yy < 760)).astype(np.float32), (0, 0), 90)
    def field(f):
        dx = water * fade * sum(w.at(f) for w in water_waves_x)
        dy = water * fade * sum(w.at(f) for w in water_waves_y)
        return dx, dy

ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}',
                       '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14',
                       '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
base = img.astype(np.float32)
for f in range(N):
    dx, dy = field(f)
    frame = cv2.remap(img, (xx + dx).astype(np.float32), (yy + dy).astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    if glow is not None:
        k = 1 + 0.035 * glow * (0.5 - 0.5 * np.cos(2 * np.pi * 2 * f / N))
        frame = np.clip(frame.astype(np.float32) * k[..., None], 0, 255).astype(np.uint8)
    ff.stdin.write(frame.tobytes())
ff.stdin.close(); ff.wait()
print('done', out)
