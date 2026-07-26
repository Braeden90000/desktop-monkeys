"""Desktop monkey pets — six guys crawling around the screen like monkeys.

Each pet is a frameless, always-on-top, color-keyed transparent window.
They crawl on the ground (top of taskbar), jump, and land on / crawl along
the top edges of other application windows. Window sides act as walls.
Drag one with the mouse and throw it. Right-click a pet to quit.
"""
import ctypes
import ctypes.wintypes as wt
import glob
import math
import os
import random
import sys
import tkinter as tk

from PIL import Image, ImageOps, ImageTk

# ---------------------------------------------------------------- constants
KEY = "#ff00fe"                 # chroma key for window transparency
KEY_RGB = (255, 0, 254)
PET_H = 175                     # standing height, px
TICK = 33                       # ms per physics tick (~30 fps)
GRAV = 1.6
CANVAS_W = PET_H + 80
CANVAS_H = PET_H + 24

user32 = ctypes.windll.user32
dwmapi = ctypes.windll.dwmapi
user32.SetProcessDPIAware()


def rpath(rel):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


# ---------------------------------------------------------------- win32 bits
def work_area():
    r = wt.RECT()
    user32.SystemParametersInfoW(48, 0, ctypes.byref(r), 0)  # SPI_GETWORKAREA
    return r.left, r.top, r.right, r.bottom


def window_rects(exclude):
    """Visible top-level app windows as (left, top, right, bottom)."""
    rects = []
    buf = ctypes.create_unicode_buffer(256)

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(hwnd, _):
        if hwnd in exclude or not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
            return True
        cloaked = wt.DWORD(0)
        dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)
        if cloaked.value:
            return True
        user32.GetClassNameW(hwnd, buf, 256)
        if buf.value in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
                        "Windows.UI.Core.CoreWindow"):
            return True
        if user32.GetWindowTextLengthW(hwnd) == 0:   # untitled overlays/ghosts
            return True
        r = wt.RECT()
        if dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r)):
            user32.GetWindowRect(hwnd, ctypes.byref(r))
        if r.right - r.left < 140 or r.bottom - r.top < 90:
            return True
        rects.append((r.left, r.top, r.right, r.bottom))
        return True

    user32.EnumWindows(cb, 0)
    return rects


# ---------------------------------------------------------------- animation
def rot_pt(p, deg, old_size, new_size):
    """Where point p of an image lands after PIL rotate(deg, expand=True)."""
    th = math.radians(deg)
    dx, dy = p[0] - old_size[0] / 2, p[1] - old_size[1] / 2
    rx = dx * math.cos(th) + dy * math.sin(th)
    ry = -dx * math.sin(th) + dy * math.cos(th)
    return rx + new_size[0] / 2, ry + new_size[1] / 2


def bent_pose(person, phase):
    """All-fours crawl pose facing right: legs planted, torso pitched forward.

    Built by splitting the standing sprite at the waist and re-hinging the
    torso ~80 deg forward so the head leads; phase drives the gallop rock.
    """
    w, H = person.size
    waist = int(H * 0.50)
    ov = max(4, int(H * 0.04))
    torso = person.crop((0, 0, w, waist + ov))
    legs = person.crop((0, waist, w, H))
    s = math.sin(2 * math.pi * phase)
    th_t = -88 + 8 * s                  # torso pitch: head leads, ~horizontal
    th_l = -12 - 8 * s                  # legs stay under the hips
    tr = torso.rotate(th_t, Image.BICUBIC, expand=True)
    lr = legs.rotate(th_l, Image.BICUBIC, expand=True)
    hip_l = rot_pt((w / 2, 3), th_l, legs.size, lr.size)
    hip_t = rot_pt((w / 2, torso.size[1] - ov / 2), th_t, torso.size, tr.size)
    cv = Image.new("RGBA", (3 * H, 2 * H), (0, 0, 0, 0))
    pl = (int(H * 1.0), int(H * 0.8))
    cv.paste(lr, pl, lr)
    pt = (int(pl[0] + hip_l[0] - hip_t[0]), int(pl[1] + hip_l[1] - hip_t[1]))
    cv.paste(tr, pt, tr)
    return cv.crop(cv.getbbox())


def build_frames(png_path, idx):
    """Pre-render every animation frame as a PhotoImage dict."""
    person = Image.open(png_path).convert("RGBA")
    w = int(person.width * PET_H / person.height)
    person = person.resize((w, PET_H), Image.LANCZOS)

    def compose(img, bob=0):
        canvas = Image.new("RGB", (CANVAS_W, CANVAS_H), KEY_RGB)
        fw, fh = img.size
        # hard-edge mask: soft alpha would blend with the chroma key and
        # leave a magenta halo around the sprite
        mask = img.split()[3].point(lambda v: 255 if v > 140 else 0)
        canvas.paste(img, ((CANVAS_W - fw) // 2, CANVAS_H - fh - bob), mask)
        return ImageTk.PhotoImage(canvas)

    frames = {"idle": [], "crawl_r": [], "crawl_l": [], "air_r": [], "air_l": []}

    # one scale for every pose of this person: assets are pre-normalized to a
    # common body scale (normalize_scale.py), crawl height anchors it on screen
    pose_scale = None
    crawl_raw = [Image.open(f).convert("RGBA") for f in
                 sorted(glob.glob(rpath(os.path.join("assets", f"crawl{idx}_*.png"))))]
    if crawl_raw:
        pose_scale = (PET_H * 0.60) / max(im.height for im in crawl_raw)

    def load_seq(prefix, rel_h):
        if prefix == "crawl":
            seq = crawl_raw
        else:
            seq = [Image.open(f).convert("RGBA") for f in
                   sorted(glob.glob(rpath(os.path.join("assets", f"{prefix}{idx}_*.png"))))]
        if not seq:
            return []
        scale = pose_scale
        if scale is None:
            scale = (PET_H * rel_h) / max(im.height for im in seq)
        return [im.resize((max(1, int(im.width * scale)),
                           max(1, int(im.height * scale))), Image.LANCZOS) for im in seq]

    # idle: monkey-squat art if present, else standing sway
    sit = load_seq("sit", 0.62)
    if sit:
        for im in sit + sit[-2:0:-1]:
            frames["idle"].append(compose(im))
    else:
        for ang in (-2, 0, 2, 0):
            frames["idle"].append(compose(person.rotate(ang, Image.BICUBIC, expand=True)))

    # real crawl-cycle art if present (assets/crawl<idx>_<frame>.png,
    # side view facing right), else the procedural paper-doll fallback
    seq = load_seq("crawl", 0.60)
    if seq:
        order = list(range(len(seq))) + list(range(len(seq) - 2, 0, -1))
        for j in order:
            frames["crawl_r"].append(compose(seq[j]))
            frames["crawl_l"].append(compose(ImageOps.mirror(seq[j])))
        jump = load_seq("jump", 0.72)
        if jump:
            for im in jump:                  # frame 0 = leap (rising), 1 = tuck (falling)
                frames["air_r"].append(compose(im, 6))
                frames["air_l"].append(compose(ImageOps.mirror(im), 6))
            return frames
        air = seq[len(seq) // 2].rotate(20, Image.BICUBIC, expand=True)
    else:
        for i in range(8):
            fr = bent_pose(person, i / 8)
            bob = int(2 + 2 * math.sin(2 * math.pi * i / 8))
            frames["crawl_r"].append(compose(fr, bob))
            frames["crawl_l"].append(compose(ImageOps.mirror(fr), bob))
        air = bent_pose(person, 0.12).rotate(20, Image.BICUBIC, expand=True)

    frames["air_r"].append(compose(air, 6))
    frames["air_l"].append(compose(ImageOps.mirror(air), 6))
    return frames


# ---------------------------------------------------------------- pet actor
class Pet:
    def __init__(self, app, png, x, idx):
        self.app = app
        self.win = tk.Toplevel(app.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.attributes("-transparentcolor", KEY)
        self.win.config(bg=KEY)
        self.frames = build_frames(png, idx)
        self.label = tk.Label(self.win, bg=KEY, bd=0)
        self.label.pack()
        self.hwnd = user32.GetAncestor(self.win.winfo_id(), 2)

        self.x = float(x)                      # feet center, screen coords
        self.y = float(app.ground - 200 - random.randint(0, 250))
        self.vx = 0.0
        self.vy = 0.0
        self.dir = random.choice((-1, 1))
        self.speed = random.uniform(2.2, 4.2)
        self.state = "air"                     # crawl | idle | air | drag
        self.platform = None                   # (x0, x1, y) or None
        self.timer = random.randint(30, 120)
        self.anim = 0.0
        self.cur_img = None
        self.drag_hist = []

        self.label.bind("<ButtonPress-1>", self.on_grab)
        self.label.bind("<B1-Motion>", self.on_drag)
        self.label.bind("<ButtonRelease-1>", self.on_release)
        self.label.bind("<Button-3>", app.on_menu)
        self.render()

    # -------------------------------------------------------- mouse
    def on_grab(self, e):
        self.state = "drag"
        self.drag_hist = [(e.x_root, e.y_root)]

    def on_drag(self, e):
        self.x = float(e.x_root)
        self.y = float(e.y_root + CANVAS_H // 3)
        self.drag_hist.append((e.x_root, e.y_root))
        self.drag_hist = self.drag_hist[-4:]

    def on_release(self, e):
        if len(self.drag_hist) >= 2:
            (x0, y0), (x1, y1) = self.drag_hist[0], self.drag_hist[-1]
            n = max(1, len(self.drag_hist) - 1)
            self.vx = max(-30, min(30, (x1 - x0) / n * 2.5))
            self.vy = max(-30, min(30, (y1 - y0) / n * 2.5))
            if abs(self.vx) > 1:
                self.dir = 1 if self.vx > 0 else -1
        self.state = "air"
        self.platform = None

    # -------------------------------------------------------- physics
    def start_jump(self, big=False):
        self.vy = -random.uniform(17, 24) * (1.4 if big else 1.0)
        self.vx = self.dir * self.speed * random.uniform(1.4, 2.2)
        self.state = "air"
        self.platform = None

    def land_on(self, y, plat):
        self.y = y
        self.vy = self.vx = 0.0
        self.platform = plat
        self.state = "crawl"
        self.timer = random.randint(40, 200)

    def support_y(self):
        return self.platform[2] if self.platform else None

    def tick(self):
        app = self.app
        if self.state == "drag":
            self.render()
            return

        if self.state == "air":
            prev_y = self.y
            self.vy = min(self.vy + GRAV, 28)
            self.y += self.vy
            self.x += self.vx
            if self.x < app.left + 10 or self.x > app.right - 10:
                self.vx = -self.vx * 0.6
                self.dir = -self.dir
                self.x = max(app.left + 10, min(app.right - 10, self.x))
            if self.vy > 0:
                for x0, x1, py in app.platforms:
                    if x0 - 6 <= self.x <= x1 + 6 and prev_y <= py <= self.y:
                        self.land_on(py, (x0, x1, py))
                        break
                else:
                    if self.y >= app.ground:
                        self.land_on(app.ground, None)
            if self.y > app.ground + 400:      # safety net
                self.land_on(app.ground, None)

        elif self.state in ("crawl", "idle"):
            # is our platform still there?
            if self.platform and not app.platform_alive(self.platform):
                self.state = "air"
                self.platform = None
                self.vy = 0
            else:
                if self.state == "crawl":
                    nx = self.x + self.dir * self.speed
                    if app.wall_ahead(self.x, self.y, self.dir, self.speed):
                        self.dir = -self.dir
                    elif self.platform:
                        x0, x1, _ = self.platform
                        if nx < x0 - 12 or nx > x1 + 12:
                            if random.random() < 0.45:
                                self.dir = -self.dir
                            else:
                                self.x = nx
                                self.state = "air"
                                self.platform = None
                                self.vy = 0
                                self.vx = self.dir * self.speed
                        else:
                            self.x = nx
                    else:
                        if nx < app.left + 10 or nx > app.right - 10:
                            self.dir = -self.dir
                        else:
                            self.x = nx
                self.timer -= 1
                if self.timer <= 0:
                    r = random.random()
                    if r < 0.16:
                        self.state = "idle"
                        self.timer = random.randint(45, 150)
                    elif r < 0.30:
                        self.dir = -self.dir
                        self.timer = random.randint(60, 240)
                    elif r < 0.55:
                        self.start_jump(big=random.random() < 0.3)
                    else:
                        self.state = "crawl"
                        self.speed = random.uniform(2.2, 4.5)
                        self.timer = random.randint(60, 240)

        self.anim += 0.45 if self.state == "crawl" else 0.15
        self.render()

    # -------------------------------------------------------- draw
    def render(self):
        if self.state in ("crawl", "drag"):
            key = "crawl_r" if self.dir > 0 else "crawl_l"
        elif self.state == "air":
            key = "air_r" if self.dir > 0 else "air_l"
        else:
            key = "idle"
        seq = self.frames[key]
        if self.state == "air" and len(seq) > 1:
            img = seq[0] if self.vy < 0 else seq[1]
        else:
            img = seq[int(self.anim) % len(seq)]
        if img is not self.cur_img:
            self.label.config(image=img)
            self.cur_img = img
        self.win.geometry(f"+{int(self.x) - CANVAS_W // 2}+{int(self.y) - CANVAS_H}")


# ---------------------------------------------------------------- app
class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.left, _, self.right, self.ground = work_area()
        self.platforms = []
        self.rects = []
        self.pets = []
        self.count = 0

        n = 6
        span = (self.right - self.left) / (n + 1)
        for i in range(n):
            png = rpath(os.path.join("assets", f"person{i + 1}.png"))
            self.pets.append(Pet(self, png, self.left + span * (i + 1), i + 1))

        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label="Close pets", command=self.quit)
        self.refresh_windows()
        self.root.after(TICK, self.tick)

    def on_menu(self, e):
        self.menu.tk_popup(e.x_root, e.y_root)

    def quit(self):
        self.root.destroy()

    def refresh_windows(self):
        exclude = {p.hwnd for p in self.pets}
        self.rects = window_rects(exclude)
        plats = []
        for l, t, r, b in self.rects:
            if t > 120:                       # skip (near-)maximized windows
                plats.append((l + 6, r - 6, t + 2))
        self.platforms = plats

    def platform_alive(self, plat):
        x0, x1, y = plat
        return any(abs(px0 - x0) < 30 and abs(py - y) < 8 and abs(px1 - x1) < 30
                   for px0, px1, py in self.platforms)

    def wall_ahead(self, x, y, d, speed):
        for l, t, r, b in self.rects:
            if t < y - 46 and b > y - 8:      # wall tall enough at feet level
                side = l if d > 0 else r
                if 0 < (side - x) * d <= speed + 8:
                    return True
        return False

    def tick(self):
        self.count += 1
        if self.count % 15 == 0:
            self.left, _, self.right, self.ground = work_area()
            self.refresh_windows()
        for p in self.pets:
            p.tick()
        self.root.after(TICK, self.tick)


if __name__ == "__main__":
    App().root.mainloop()
