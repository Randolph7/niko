"""Small local backdrop for the Windows island. Never pass pixels to the session."""
import ctypes
import sys
from ctypes import wintypes as wt
from functools import lru_cache

import numpy as np
from PIL import Image, ImageFilter


@lru_cache(maxsize=2)
def _lens(width, height):
    # Capsule signed distance, outward normals and a shallow bevel at the rim.
    y, x = np.ogrid[:height, :width]
    r = height / 2
    dx = x - np.clip(x, r-.5, width-r-.5)
    dy = y - (r-.5)
    length = np.hypot(dx, dy)
    edge = np.maximum(0, r-length)
    nx, ny = dx / np.maximum(1, length), dy / np.maximum(1, length)
    offset = r * .24 * np.exp(-edge / (r*.16))
    sx = np.clip(np.rint(x - nx*offset), 0, width-1).astype(np.int32)
    sy = np.clip(np.rint(y - ny*offset), 0, height-1).astype(np.int32)
    light = np.maximum(0, -.62*nx-.78*ny)
    rim = np.exp(-((edge-1)/max(.85, height*.011))**2)
    gloss = (.19+.73*light**2)*rim + .12*np.exp(-edge/(r*.13))
    gloss += .10*np.maximum(0, -dy/r)**3
    return sy, sx, Image.fromarray(np.uint8(np.clip(gloss, 0, 1)*255))


def frost(sample, size):
    width, height = size
    # Blur at reduced resolution before displacing the colored edges.
    blurred = sample.filter(ImageFilter.GaussianBlur(max(1, sample.height*.27)))
    blurred = blurred.resize(size, Image.Resampling.BILINEAR)
    sy, sx, gloss = _lens(width, height)
    base = Image.fromarray(np.asarray(blurred)[sy, sx])
    # Preserve saturated wallpaper; increase contrast over white documents.
    saturation = sample.convert("HSV").getchannel("S").resize((1, 1)).getpixel((0, 0))
    tint = .045 + .54 * (1 - saturation/255)**2
    base = Image.blend(base, Image.new("RGB", size, (9, 14, 32)), tint)
    return Image.composite(Image.new("RGB", size, (236, 248, 255)), base, gloss)


class Backdrop:
    def __init__(self, root):
        self.root = root
        self.reader = None
        self.sample = self.surface = None
        self.next_read = 0
        self.enabled = False
        self.hwnd = wt.HWND(ctypes.windll.user32.GetParent(root.winfo_id()))
        try:
            import mss
            from mss.exception import ScreenShotError
            self.capture_errors = (OSError, RuntimeError, ValueError, ScreenShotError)
            # Exclude the island itself so the background cannot feed back.
            if sys.getwindowsversion().build >= 19041 and ctypes.windll.user32.SetWindowDisplayAffinity(self.hwnd, 0x11):
                self.enabled = True
                try:
                    self.reader = getattr(mss, "MSS", mss.mss)()
                except self.capture_errors:
                    self.close()
        except (ImportError, OSError, AttributeError, RuntimeError):
            self.close()
        root.bind("<Destroy>", self.destroy, add="+")

    def destroy(self, event):
        if event.widget == self.root:
            self.close()

    def close(self):
        if self.reader:
            self.reader.close()
        self.reader = self.sample = self.surface = None
        if self.enabled:
            ctypes.windll.user32.SetWindowDisplayAffinity(self.hwnd, 0)
            self.enabled = False

    def frame(self, now, width, height):
        if self.reader and now >= self.next_read:
            self.next_read = now + .18
            x, y = self.root.winfo_rootx(), self.root.winfo_rooty()
            try:
                shot = self.reader.grab((x, y, x+width, y+height))
                small = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX").reduce(6)
                if small != self.sample or self.surface.size != (width, height):
                    self.surface = frost(small, (width, height))
                    self.sample = small
            except self.capture_errors:
                self.close()
        if self.surface is None:
            self.surface = frost(Image.new("RGB", (8, 4), "#46546c"), (width, height))
        if self.surface.size != (width, height):
            return self.surface.resize((width, height))
        return self.surface

@lru_cache(maxsize=24)
def capsule(width, height, inset=0):
    """4x coverage sampling on each axis, including fractional edge pixels."""
    from PIL import ImageDraw
    mask = Image.new("L", (width*4, height*4))
    pad = inset * 4
    ImageDraw.Draw(mask).rounded_rectangle(
        (pad, pad, width*4-pad-1, height*4-pad-1), radius=height*2-pad, fill=255)
    return mask.resize((width, height), Image.Resampling.LANCZOS)


@lru_cache(maxsize=2)
def _surround(width, height, pad):
    from PIL import ImageChops
    silhouette = capsule(width, height)
    band = ImageChops.subtract(silhouette, capsule(width, height, 6))
    size = width + 2*pad, height + 2*pad
    shadow = Image.new("L", size)
    shadow.paste(silhouette, (pad, pad + pad//5))
    shadow = shadow.filter(ImageFilter.GaussianBlur(pad*.33)).point(lambda x: x*.29)
    shadow.paste(0, (pad, pad), silhouette)
    plate = Image.new("RGBA", size, (9, 12, 30, 0))
    plate.putalpha(shadow)
    return plate, band


def edge_image(glass, pad, *, solid=False):
    plate, band = _surround(*glass.size, pad)
    result = plate.copy()
    rim = glass.convert("RGBA")
    rim.putalpha(capsule(*glass.size) if solid else band)
    result.alpha_composite(rim, (pad, pad))
    return result


class LayeredEdge:
    """Click-through, owned Win32 layer. Tk retains native keyboard and IME input."""
    def __init__(self, root, owner, pad):
        self.root, self.pad = root, pad
        self.holding = False
        self.api = ctypes.WinDLL("user32", use_last_error=True)
        self.gdi = ctypes.WinDLL("gdi32", use_last_error=True)
        self.api.CreateWindowExW.restype = wt.HWND
        self.gdi.CreateCompatibleDC.restype = wt.HDC
        self.gdi.CreateDIBSection.restype = wt.HBITMAP
        self.gdi.SelectObject.restype = wt.HANDLE
        # WS_EX_LAYERED | TRANSPARENT | TOOLWINDOW | NOACTIVATE
        self.hwnd = wt.HWND(self.api.CreateWindowExW(
            0x080800A0, "STATIC", "", 0x80000000, 0, 0, 0, 0, owner, None, None, None))
        if self.hwnd:
            self.api.SetWindowDisplayAffinity(self.hwnd, 0x11)
            root.bind("<Configure>", self.move, add="+")
            root.bind("<Destroy>", self.destroy, add="+")

    def destroy(self, event=None):
        if self.hwnd and (event is None or event.widget == self.root):
            self.api.DestroyWindow(self.hwnd)
            self.hwnd = None

    def move(self, event):
        if self.hwnd and not self.holding and event.widget == self.root:
            self.api.SetWindowPos(self.hwnd, None, self.root.winfo_rootx()-self.pad,
                                  self.root.winfo_rooty()-self.pad, 0, 0, 0x15)

    def paint(self, glass, *, solid=False):
        if not self.hwnd:
            return False
        frame = edge_image(glass, self.pad, solid=solid)
        width, height = frame.size
        # A top-down premultiplied BGRA DIB is required by AC_SRC_ALPHA.
        header = (wt.DWORD * 10)(40, width, -height, 0x00200001)
        bits = ctypes.c_void_p()
        gdi = self.gdi
        dc = wt.HDC(gdi.CreateCompatibleDC(None))
        bitmap = wt.HBITMAP(gdi.CreateDIBSection(dc, header, 0, ctypes.byref(bits), None, 0))
        old = None
        try:
            if not bitmap or not bits.value:
                self.destroy()
                return False
            old = wt.HANDLE(gdi.SelectObject(dc, bitmap))
            data = frame.convert("RGBa").tobytes("raw", "BGRa")
            ctypes.memmove(bits, data, len(data))
            xy = wt.POINT(self.root.winfo_rootx()-self.pad, self.root.winfo_rooty()-self.pad)
            blend = (ctypes.c_ubyte*4)(0, 0, 255, 1)
            if not self.api.UpdateLayeredWindow(self.hwnd, None, ctypes.byref(xy),
                    ctypes.byref(wt.SIZE(width, height)), dc, ctypes.byref(wt.POINT()), 0, blend, 2):
                self.destroy()
                return False
            self.api.ShowWindow(self.hwnd, 8)
            return True
        finally:
            if old:
                gdi.SelectObject(dc, old)
            if bitmap:
                gdi.DeleteObject(bitmap)
            if dc:
                gdi.DeleteDC(dc)
