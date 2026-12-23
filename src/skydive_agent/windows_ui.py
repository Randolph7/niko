"""Windows companion surfaces. All layout measurements are physical pixels."""
import ctypes
import time
import os
import math
from functools import lru_cache
from ctypes import wintypes as wt
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageDraw, ImageTk

WHITE = "#ffffff"
PANEL = "#f5f5f7"
INK = "#1d1d1f"
GRAY = "#63636b"
BLUE = "#0071e3"
EDGE = "#dcdce2"
FACE = "Segoe UI"
SYMBOL = "Segoe MDL2 Assets"


def work_area(root):
    """Monitor work rectangle, excluding docked taskbars, including negative origins."""
    class Info(ctypes.Structure):
        _fields_ = [("size", wt.DWORD), ("monitor", wt.RECT), ("work", wt.RECT), ("flags", wt.DWORD)]

    api = ctypes.windll.user32
    monitor = api.MonitorFromWindow
    monitor.restype = wt.HANDLE
    info = Info()
    info.size = ctypes.sizeof(info)
    handle = monitor(wt.HWND(root.winfo_id()), 2)
    if api.GetMonitorInfoW(wt.HANDLE(handle), ctypes.byref(info)):
        r = info.work
        return r.left, r.top, r.right, r.bottom
    return 0, 0, root.winfo_screenwidth(), root.winfo_screenheight()


def caption_bounds(area, bar, desired, gap):
    left, top, right, bottom = area
    bx, by, bw, bh = bar
    width, height = desired
    left, top, right, bottom = left + gap, top + gap, right - gap, bottom - gap
    width = min(width, right - left)
    x = min(max(left, bx + (bw - width) // 2), right - width)
    above = min(bottom, by - gap) - top
    below = bottom - max(top, by + bh + gap)
    if above >= below:
        height = min(height, above)
        y = top + above - height
    else:
        height = min(height, below)
        y = bottom - below
    return x, y, width, height


def round_window(win, radius, inset=0):
    api = ctypes.windll.user32
    hwnd = wt.HWND(api.GetParent(win.winfo_id()))
    gdi = ctypes.windll.gdi32
    gdi.CreateRoundRectRgn.restype = wt.HANDLE
    region = wt.HANDLE(gdi.CreateRoundRectRgn(inset, inset, win.winfo_width()+1-inset,
                                             win.winfo_height()+1-inset, (radius-inset)*2, (radius-inset)*2))
    if not api.SetWindowRgn(hwnd, region, True):
        gdi.DeleteObject(region)


def button(parent, sp, label, command, width=34, *, icon=False, color=INK, fill=None, height=34):
    """Use a native focusable button with an antialiased rounded background."""
    bg = parent.cget("bg")
    fill = fill or bg
    size = sp(width), sp(height)

    def tile(value):
        w, h = size
        im = Image.new("RGB", (w*3, h*3), bg)
        ImageDraw.Draw(im).rounded_rectangle((0, 0, w*3-1, h*3-1), min(h*1.5, sp(10)*3) if not icon else h*1.5, value)
        return ImageTk.PhotoImage(im.resize(size, Image.Resampling.LANCZOS), master=parent)

    normal = tile(fill)
    hover = tile("#0061cb" if fill == BLUE else "#414149" if bg in ("#09090d", "#131528") else "#e6e9ef")
    btn = tk.Button(parent, image=normal, compound="center", text=label, fg=color,
                    font=(SYMBOL if icon else FACE, -sp(16 if icon else 13)),
                    command=command, bg=bg, activebackground=bg, activeforeground=color,
                    bd=0, relief="flat", highlightthickness=0, cursor="hand2", padx=0, pady=0)
    btn.bind("<Enter>", lambda _: btn.configure(image=hover))
    btn.bind("<Leave>", lambda _: btn.configure(image=normal))
    return btn


def logo(parent, sp):
    n = sp(34)
    im = Image.new("RGB", (n*3, n*3), parent.cget("bg"))
    d = ImageDraw.Draw(im)
    for i in range(n*3):
        t = i / (3*n)
        d.line((0, i, n*3, i), fill=(int(36+66*t), int(173-98*t), 251))
    mask = Image.new("L", im.size)
    ImageDraw.Draw(mask).ellipse((0, 0, n*3-1, n*3-1), 255)
    im = Image.composite(im, Image.new("RGB", im.size, parent.cget("bg")), mask)
    d = ImageDraw.Draw(im)
    for i, h in enumerate([6, 14, 21, 11, 6]):
        x = n*3*(9+4*i)/34
        y = n*3*h/68
        d.rounded_rectangle((x-n*.10, n*1.5-y, x+n*.10, n*1.5+y), n*.10, WHITE)
    photo = ImageTk.PhotoImage(im.resize((n,n), Image.Resampling.LANCZOS), master=parent)
    widget = tk.Label(parent, image=photo, bg=parent.cget("bg"), bd=0)
    widget.photo = photo
    return widget


@lru_cache(maxsize=24)
def _typeface(name, size):
    from PIL import ImageFont
    try:
        return ImageFont.truetype(os.path.join(os.environ["WINDIR"], "Fonts", name), size)
    except OSError:
        return ImageFont.truetype("segoeui.ttf", size)


class GlassControl(tk.Label):
    """An image-only control without the native button's rectangular pressed face."""

    def __init__(self, parent, title, command, highlight):
        super().__init__(parent, text=title, takefocus=True, bd=0, highlightthickness=0,
                         padx=0, pady=0, cursor="hand2")
        self.command = command
        self.highlight = highlight
        self.armed = False
        self.bind("<ButtonPress-1>", self.press)
        self.bind("<ButtonRelease-1>", self.release)
        self.bind("<Enter>", lambda _: highlight(self))
        self.bind("<Leave>", lambda _: highlight(None))
        self.bind("<FocusIn>", lambda _: highlight(self))
        self.bind("<FocusOut>", lambda _: highlight(None))
        for key in ("Return", "space"):
            self.bind(f"<Key-{key}>", lambda _: self.invoke())

    def invoke(self):
        return self.command()

    def press(self, event):
        self.armed = True
        self.highlight(self)

    def release(self, event):
        armed, self.armed = self.armed, False
        self.highlight(None)
        if armed and 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height():
            self.invoke()


class FloatingBar:
    """Two fixed island layouts, switched only by the user."""

    def scale(self, px):
        # Size the island independently of the reply text and preferences.
        return self.c._sp(px * .84)

    def __init__(self, client):
        from .windows_glass import Backdrop, LayeredEdge
        self.c = c = client
        sp, root = self.scale, c.root
        self.expanded = False
        self.anchor = None
        self.phase = 0
        self.label = "Connecting"
        self.hover = None
        self.last = None
        self.dirty = True
        dark = "#151b2d"
        root.configure(bg=dark)
        bar = c.bar_frame = tk.Label(root, bg=dark, bd=0, padx=0, pady=0)
        bar.pack(fill="both", expand=True)
        bar.bind("<ButtonPress-1>", c._on_drag_start)
        bar.bind("<B1-Motion>", c._on_drag_move)

        def control(title, callback):
            return GlassControl(bar, title, callback, self.highlight)

        c.mic_btn = control("Pause or resume", c._toggle_live)
        self.mic_switch = control("Microphone", c._toggle_mic)
        c.clear_btn = control("Quit", c._quit_app)
        c.settings_btn = control("Settings", c._open_settings_dialog)
        c.stop_btn = control("Stop", c._on_stop_clicked)
        self.toggle = control("Expand or collapse", self.toggle_size)
        self.send = control("Send", c._on_submit_text)
        self.field_color = "#ecf1fb"
        c.entry = tk.Entry(bar, bg=self.field_color, fg="#192339", insertbackground="#2363cf",
                           selectbackground="#bddaff", selectforeground="#122144", bd=0,
                           relief="flat", font=(FACE, -sp(15)), width=1)
        c.entry.bind("<Return>", c._on_submit_text)
        c.entry.bind("<Escape>", lambda _: (c._on_stop_clicked(), root.focus_set()))
        c.entry.bind("<FocusIn>", lambda _: self.edit(True))
        c.entry.bind("<FocusOut>", lambda _: self.edit(False))
        self.hint = tk.Label(bar, cursor="xterm", bd=0, padx=0, pady=0)
        self.hint.bind("<Button-1>", lambda _: c.entry.focus_set())
        root.update_idletasks()
        l, t, r, _ = work_area(root)
        self.small = sp(218), sp(50)
        self.large = sp(640), sp(64)
        width, height = self.small
        root.geometry(f"{width}x{height}+{(l+r-width)//2}+{t+sp(10)}")
        root.update_idletasks()
        round_window(root, height//2)
        self.backdrop = Backdrop(root)
        root.attributes("-alpha", .998 if self.backdrop.reader else .90)
        self.edge = LayeredEdge(root, self.backdrop.hwnd, sp(19))
        self.edge_size = None
        self.tick()

    def highlight(self, btn):
        self.hover = btn
        self.dirty = True

    def edit(self, active):
        if active:
            self.hint.place_forget()
        self.dirty = True

    def tick(self):
        self.draw()
        self.c.root.after(95 if self.c.recording or self.c.task_active else 150, self.tick)

    @staticmethod
    def picture(widget, image):
        photo = ImageTk.PhotoImage(image, master=widget)
        widget.configure(image=photo)
        widget.photo = photo

    def draw(self):
        from PIL import ImageFilter, ImageChops
        from .windows_glass import capsule
        c, sp = self.c, self.scale
        root = c.root
        w, h = root.winfo_width(), root.winfo_height()
        bg = self.backdrop.frame(time.monotonic(), w, h)
        moving = c.recording or c.task_active
        editing = bool(c.entry.get()) or root.focus_get() == c.entry
        state = (self.label, c.live_on, c.mic_enabled, c.task_active, editing, self.expanded)
        if getattr(self, "current_glass", None) is bg and self.last == state and not self.dirty:
            if moving:
                self.animate_meter()
            return
        self.last = state
        if getattr(self, "current_glass", None) is not bg:
            layered = self.edge.holding or self.edge.paint(bg)
            if self.edge_size != (w, h, layered):
                round_window(root, h//2, 3 if layered else 0)
                self.edge_size = w, h, layered
        self.current_glass = bg
        self.dirty = False
        glass = bg.copy()
        # Draw all the controls on the same background so no rectangular
        # seams appear where a native button meets the body of the island.
        d = ImageDraw.Draw(glass, "RGBA")
        shadow = Image.new("L", glass.size)
        shade = ImageDraw.Draw(shadow)
        captions = []
        controls = {}

        def text(x, y, value, face, size, color=WHITE, anchor="mm"):
            f = _typeface(face, sp(size))
            shade.text((x, y+sp(1)), value, font=f, fill=147, stroke_width=1, anchor=anchor)
            captions.append(((x, y), value, f, color, anchor))

        def zone(widget, left, width, height, fill=None, stroke=None):
            top = (h-height)//2
            controls[widget] = (left, top, left+width, top+height)
            mask = capsule(width, height)
            def overlay(color, shape):
                glass.paste(color[:3], (left, top, left+width, top+height),
                            shape.point(lambda v: v*color[3]/255))
            if fill:
                overlay(fill, mask)
            if stroke:
                overlay(stroke, ImageChops.subtract(mask, capsule(width, height, sp(1))))
            if widget == self.hover:
                overlay((255, 255, 255, 62 if widget.armed else 32), mask)
            return left + width//2

        expanded = self.expanded and w > sp(410)
        mic_width = sp(102)
        active = c.recording or c.task_active
        accent = "#a4ffe9" if active else "#edf4ff"
        self.meter_widget = c.stop_btn if c.task_active and not expanded else c.mic_btn
        zone(self.meter_widget, sp(13), mic_width, sp(38),
             (255,255,255,28) if active else (255,255,255,25),
             (182,255,248,42) if active else (255,255,255,70))
        label = self.label
        if not expanded:
            if c.task_active:
                label, accent = "Stop", "#ffdfdf"
            elif label not in ("Offline", "Retrying", "Connecting"):
                label = "Listening" if c.live_on else "Paused"
        if not c.task_active and label in ("Listening", "Hearing", "Idle") and c.live_on and not c.mic_enabled:
            label = "Muted"
        size = 13
        while size > 9 and _typeface("segoeuib.ttf", sp(size)).getlength(label) > sp(64):
            size -= 1
        text(sp(77), h//2, label, "segoeuib.ttf", size, accent)
        if expanded:
            right = w-sp(13)
            for widget, icon in [(c.clear_btn, "\ue711"), (c.settings_btn, "\ue713"), (self.toggle, "\ue76b"), (self.send, "\ue724")]:
                right -= sp(36)
                cx = zone(widget, right, sp(36), sp(36))
                text(cx, h//2, icon, "segmdl2.ttf", 17)
            right -= sp(48)
            switch_x = right
            right -= sp(8)
            d.line((right, sp(18), right, h-sp(18)), (255,255,255,65), sp(1))
            if c.task_active:
                right -= sp(86)
                cx = zone(c.stop_btn, right, sp(74), sp(34), (229,48,104,216), (255,186,203,195))
                text(cx, h//2, "■  Stop", "segoeuib.ttf", 13)
            left = sp(130)
            field_width = max(1, right-left-sp(17))
            if editing:
                inset = sp(8)
                box = left-inset, sp(11), left+field_width+inset, h-sp(11)
                mask = capsule(field_width+2*inset, h-2*sp(11))
                glass.paste(self.field_color, box, mask)
            else:
                msg = "Ask niko or start talking…" if c.recording else "Ask niko…"
                if field_width < sp(248):
                    msg = "Type a command…"
                text(left+sp(2), h//2, msg, "segoeui.ttf", 15, "#eff5ff", "lm")
                zone(self.hint, left, field_width, sp(32))
        else:
            cx = zone(self.toggle, w-sp(43), sp(34), sp(34))
            text(cx, h//2, "\ue76c", "segmdl2.ttf", 16)
            switch_x = sp(124)
        # Separate switch remains available even while the status stops a task.
        cx = zone(self.mic_switch, switch_x, sp(48), sp(36))
        track_w, track_h = sp(39), sp(23)
        x, y = cx-track_w//2, (h-track_h)//2
        glass.paste("#28bf70" if c.mic_enabled else "#70798b",
                    (x,y,x+track_w,y+track_h), capsule(track_w,track_h))
        knob = track_h-2*sp(2)
        kx = x+sp(2)+(track_w-track_h if c.mic_enabled else 0)
        ky = y+sp(2)
        glass.paste(WHITE, (kx,ky,kx+knob,ky+knob), capsule(knob,knob))
        glass.paste((5,11,29), mask=shadow.filter(ImageFilter.GaussianBlur(sp(1.7))))
        d = ImageDraw.Draw(glass)
        for point, value, face, color, anchor in captions:
            d.text(point, value, font=face, fill=color, anchor=anchor)
        self.face = glass
        self.picture(c.bar_frame, glass)
        for widget in (c.mic_btn, self.mic_switch, c.stop_btn, c.clear_btn, c.settings_btn, self.send, self.toggle, self.hint):
            if widget not in controls:
                widget.place_forget()
                continue
            left, top, end, bottom = controls[widget]
            if widget != self.meter_widget:
                self.picture(widget, glass.crop(controls[widget]))
            widget.place(x=left, y=top, width=end-left, height=bottom-top)
        if expanded:
            c.entry.place(x=sp(130), y=(h-sp(28))//2, width=field_width, height=sp(28))
            if editing:
                c.entry.lift()
            else:
                self.hint.lift()
        else:
            c.entry.place_forget()

        self.meter_box = controls[self.meter_widget]
        self.meter = glass.crop(self.meter_box)
        self.animate_meter()

    def animate_meter(self):
        c, sp = self.c, self.scale
        moving = c.recording or c.task_active
        accent = "#a4ffe9" if moving else "#edf4ff"
        patch = self.meter.copy()
        d = ImageDraw.Draw(patch)
        h = patch.height
        for i, amp in enumerate((4, 7, 10, 6, 4)):
            if moving:
                amp = 3 + 7*abs(math.sin(self.phase+i*.87))
            x = sp(14+i*4)
            d.rounded_rectangle((x, h//2-sp(amp), x+sp(2), h//2+sp(amp)), sp(1), accent)
        self.phase += .46
        self.face.paste(patch, self.meter_box)
        self.picture(self.meter_widget, patch)

    def toggle_size(self):
        root = self.c.root
        left, top, right, bottom = work_area(root)
        self.expanded = not self.expanded
        width, height = self.large if self.expanded else self.small
        width = min(width, right-left-self.c._sp(12))
        if self.anchor is None:
            self.anchor = root.winfo_rootx() + root.winfo_width()//2, root.winfo_rooty()
        cx, y = self.anchor
        x = max(left, min(cx-width//2, right-width))
        y = max(top, min(y, bottom-height))
        if not self.expanded and root.focus_get() == self.c.entry:
            root.focus_set()
        # Pin the previous frame to its screen coordinates while Tk resizes.
        # The border window can temporarily carry an entire composited face.
        edge = self.edge
        alpha = root.attributes("-alpha")
        edge.holding = edge.paint(self.face, solid=True)
        try:
            if edge.holding:
                root.attributes("-alpha", 0.0)
            root.geometry(f"{width}x{height}+{x}+{y}")
            root.update_idletasks()
            self.backdrop.next_read = 0
            self.draw()
            root.update_idletasks()
            if edge.holding:
                edge.paint(self.face, solid=True)
        finally:
            if edge.holding:
                edge.holding = False
                root.attributes("-alpha", alpha)
                root.update_idletasks()
                # Allow the compositor to present the new controls behind
                # the cover before returning the layer to a hollow rim.
                ctypes.windll.dwmapi.DwmFlush()
                if not edge.paint(self.current_glass):
                    round_window(root, height//2)

    def status(self, c, low, color, working):
        labels = {"offline":"Offline", "reconnecting":"Retrying", "paused":"Paused", "idle":"Idle",
                  "listening":"Listening", "thinking":"Thinking", "working":"Working", "action":"Acting",
                  "planning":"Planning", "search":"Searching", "tool":"Tool use", "hearing":"Hearing", "connecting":"Connecting"}
        self.label = labels.get(low, "Listening" if c.live_on else "Paused")
        c.task_active = working
        self.draw()


class Reply:
    def __init__(self, c):
        self.c = c
        sp = c._sp
        dark = "#131528"
        w = self.win = tk.Toplevel(c.root, bg=dark)
        w.withdraw()
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        head = tk.Frame(w, bg=dark)
        head.pack(fill="x", padx=sp(16), pady=(sp(8), 0))
        tk.Label(head, text="niko", font=("Segoe UI", -sp(14), "bold"), fg="#9dcaff", bg=dark).pack(side="left")
        button(head, sp, "\ue711", self.hide, 28, height=28, icon=True, color="#e1e1eb").pack(side="right")
        self.height = sp(130)
        self.head = head
        self.scroll = ttk.Scrollbar(w)
        self.body = tk.Text(w, bg=dark, fg="#f5f5fa", relief="flat", bd=0, highlightthickness=0,
                            width=1, height=1, font=(FACE, -sp(16)), wrap="word", spacing3=sp(3),
                            yscrollcommand=self.scroll.set, selectbackground="#315580")
        self.scroll.configure(command=self.body.yview)
        self.body.pack(fill="both", expand=True, padx=sp(18), pady=(sp(4), sp(16)))
        w.bind("<Escape>", lambda _: self.hide())
        c.root.bind("<Configure>", self.follow, add="+")

    def hide(self):
        self.body.unbind("<Configure>")
        self.win.withdraw()
        self.c._caption_expiry = 0

    def follow(self, event):
        if event.widget == self.c.root and self.win.winfo_viewable():
            self.layout()

    def layout(self):
        c, w, sp = self.c, self.win, self.c._sp
        root = c.root
        bar = root.winfo_rootx(), root.winfo_rooty(), root.winfo_width(), root.winfo_height()
        x, y, width, height = caption_bounds(work_area(root), bar, (c.surface.large[0], self.height), sp(10))
        if height < self.height:
            self.scroll.pack(side="right", before=self.body, fill="y", pady=sp(10))
            c._caption_expiry = float("inf")
        else:
            self.scroll.pack_forget()
        w.geometry(f"{width}x{height}+{x}+{y}")
        w.update_idletasks()
        round_window(w, sp(19))

    def show(self, text, ttl):
        self.hide()
        if not text:
            return
        c, w, sp = self.c, self.win, self.c._sp
        self.body.configure(state="normal")
        self.body.delete("1.0", "end")
        self.body.insert("1.0", text)
        self.body.configure(state="disabled")
        self.scroll.pack_forget()
        l, top, r, _ = work_area(c.root)
        width = min(c.surface.large[0], r-l-sp(20))
        w.attributes("-alpha", 0.0)
        w.geometry(f"{width}x{sp(130)}+{l}+{top}")
        w.deiconify()
        w.update_idletasks()
        if self.body.winfo_width() < width // 2:
            self.body.bind("<Configure>", lambda _: self.measure(text, ttl))
        else:
            self.measure(text, ttl)

    def measure(self, text, ttl):
        self.body.unbind("<Configure>")
        c, w, sp = self.c, self.win, self.c._sp
        pixels = int(self.body.tk.call(self.body._w, "count", "-update", "-ypixels", "1.0", "end"))
        self.height = self.head.winfo_reqheight() + sp(30) + pixels
        c._caption_expiry = time.monotonic() + max(2, ttl/1000, len(text)/5)
        self.layout()
        self.body.yview_moveto(0)
        w.attributes("-alpha", .82 if self.height < sp(250) else .94)
        w.lift()


class Preferences:
    def __init__(self, c, win):
        self.sp = sp = c._sp
        self.win = win
        win.configure(bg=PANEL)
        win.title("niko Settings")
        win.bind("<Escape>", lambda _: win.destroy())
        head = tk.Frame(win, bg=PANEL)
        head.pack(fill="x", padx=sp(24), pady=(sp(19), sp(14)))
        logo(head, sp).pack(side="left")
        tk.Label(head, text="niko", font=("Segoe UI", -sp(21), "bold"),
                 fg=INK, bg=PANEL).pack(side="left", padx=sp(9))
        self.tab = tk.StringVar(win, value="Model")
        self.segment(win, self.tab, [(i, i) for i in ("Model", "Speech", "Controls")], self.switch)
        self.pages = {name: tk.Frame(win, bg=PANEL) for name in ("Model", "Speech", "Controls")}
        self.footer = tk.Frame(win, bg=PANEL)
        self.footer.pack(side="bottom", fill="x", padx=sp(22), pady=sp(16))
        self.notice = tk.Label(win, bg=PANEL, fg="#b72b26", font=(FACE,-sp(12)), wraplength=sp(480))
        self.notice.pack(side="bottom", fill="x")
        self.switch()

    def switch(self):
        for page in self.pages.values():
            page.pack_forget()
        self.pages[self.tab.get()].pack(fill="both", expand=True, pady=self.sp(5))

    def label(self, page, text):
        sp = self.sp
        tk.Label(self.pages[page], text=text, fg=GRAY, bg=PANEL, font=(FACE, -sp(13)),
                 anchor="w").pack(fill="x", padx=sp(24), pady=(sp(11), sp(3)))

    def field(self, page, title, value, secret=False):
        self.label(page, title)
        sp = self.sp
        row = tk.Frame(self.pages[page], bg=WHITE, highlightthickness=1, highlightbackground=EDGE)
        row.pack(fill="x", padx=sp(24))
        e = tk.Entry(row, font=("Segoe UI", -sp(15)), bg=WHITE, fg=INK,
                     relief="flat", bd=0, insertbackground=BLUE, show="•" if secret else "")
        e.pack(fill="x", padx=sp(10), pady=sp(7))
        e.insert(0, value)
        e.bind("<FocusIn>", lambda _: row.configure(highlightbackground=BLUE))
        e.bind("<FocusOut>", lambda _: row.configure(highlightbackground=EDGE))
        return e

    def segment(self, parent, var, choices, callback=None):
        sp = self.sp
        row = tk.Frame(parent, bg="#e6e6eb", padx=sp(3), pady=sp(3))
        row.pack(fill="x", padx=sp(24))
        buttons = {}

        def refresh():
            for key, btn in buttons.items():
                btn.configure(bg=WHITE if var.get()==key else row["bg"],
                              fg=BLUE if var.get()==key else INK)

        def choose(key):
            var.set(key)
            refresh()
            if callback:
                callback()

        for key, label in choices:
            b = tk.Button(row, text=label, command=lambda k=key: choose(k), width=1, cursor="hand2",
                          relief="flat", bd=0, font=(FACE, -sp(13)), pady=sp(5), activebackground=WHITE)
            b.pack(side="left", expand=True, fill="x")
            buttons[key] = b
        refresh()

    def finish(self, save, mirror, admin):
        f, sp = self.footer, self.sp
        button(f, sp, "Web Mirror", mirror, 96, color=BLUE).pack(side="left")
        if admin:
            button(f, sp, "Restart as Admin", admin, 138, color=BLUE).pack(side="left")
        button(f, sp, "Save and Apply", save, 125, color=WHITE, fill=BLUE).pack(side="right")
        button(f, sp, "Cancel", self.win.destroy, 68, fill=WHITE).pack(side="right", padx=sp(8))
        win = self.win
        l, t, r, b = work_area(win.master)
        width, height = min(sp(534), r-l-sp(24)), min(sp(518), b-t-sp(52))
        win.geometry(f"{width}x{height}+{(l+r-width)//2}+{(t+b-height)//2}")
        win.minsize(width, height)
        win.lift()
