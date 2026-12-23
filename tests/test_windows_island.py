"""Real Windows Tk layout and control checks, without sending input or storing settings."""
import sys
import time

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows desktop client")


def test_windows_island_layout_and_actions():
    # Tk objects must be finalized on their owning thread, even when the next
    # test runs an HTTP server with garbage collection on a worker thread.
    import subprocess

    subprocess.run([sys.executable, "-X", "utf8", __file__], check=True, timeout=60)


def check_window(monkeypatch):
    import tkinter as tk
    from windows import miniskydive_win as client
    from skydive_agent.windows_ui import work_area

    c = client.MiniSkydiveWindowsClient("ws://127.0.0.1:8790/v1/session")
    root = c.root
    errors = []
    root.report_callback_exception = lambda *args: errors.append(args)
    events = []
    monkeypatch.setattr(c, "_post_net", lambda kind, data: events.append(data["type"]) or True)

    def settle(seconds=.04):
        end = time.monotonic()+seconds
        while time.monotonic() < end:
            root.update()
            time.sleep(.005)
        root.update()
        assert not errors, errors

    try:
        c._apply_live_state(False, status_hint="Paused")
        settle()
        assert root.title() == "niko"
        assert not c.surface.expanded and not c.entry.winfo_viewable()
        assert c.surface.mic_switch.winfo_viewable()
        for widget in (root, c.mic_btn, c.surface.mic_switch, c.surface.toggle):
            widget.event_generate("<Enter>")
        settle(.8)
        assert not c.surface.expanded
        c.surface.mic_switch.invoke()
        assert not c.live_on and not c.mic_enabled and not events
        c.mic_btn.invoke()
        assert c.live_on and not c.recording
        c.surface.mic_switch.invoke()
        assert c.recording
        c.mic_btn.event_generate("<ButtonPress-1>", x=10, y=10)
        settle(.25)
        assert c.live_on and c.mic_btn.armed
        c.mic_btn.event_generate("<ButtonRelease-1>", x=10, y=10)
        assert not c.live_on
        assert events == ["live.start", "live.stop"]
        events.clear()
        c.surface.toggle.invoke()
        settle()
        assert c.surface.expanded
        full = root.winfo_width()
        assert c.surface.edge.hwnd
        assert c.surface.edge_size == (full, root.winfo_height(), True)
        c.entry.insert(0, "未发送的草稿")
        c.surface.toggle.invoke()
        settle()
        compact = root.winfo_width()
        assert compact < full
        root.event_generate("<Enter>")
        c._apply_status_badge("Working")
        settle()
        assert c.stop_btn.winfo_viewable()
        assert not c.surface.expanded and root.winfo_width() == compact
        c.surface.mic_switch.invoke()
        assert not c.mic_enabled and c.task_active and not events
        c.surface.mic_switch.invoke()
        c._apply_status_badge("Paused")
        c.surface.toggle.invoke()
        root.event_generate("<Leave>")
        root.event_generate("<FocusOut>")
        settle(.8)
        assert c.surface.expanded and root.winfo_width() == full
        assert c.entry.get() == "未发送的草稿"
        c.entry.delete(0, "end")
        for _ in range(4):
            c.surface.toggle.invoke()
            settle()
            c.surface.toggle.invoke()
            settle()
            assert root.winfo_width() == full
            assert not c.surface.edge.holding
            assert root.attributes("-alpha") > .85
            assert c.surface.face.size == (full, root.winfo_height())
        settle(.25)
        assert c.entry.winfo_viewable()
        assert c.surface.hint.winfo_viewable()
        c.surface.hint.event_generate("<Button-1>", x=5, y=5)
        settle(.2)
        assert root.focus_get() == c.entry
        assert not c.surface.hint.winfo_viewable()
        c.entry.insert(0, "测试")
        c.surface.send.invoke()
        assert not c.entry.get()
        c.mic_btn.invoke()
        c.mic_btn.invoke()
        c._apply_status_badge("Working")
        settle()
        assert c.stop_btn.winfo_viewable()
        c.stop_btn.invoke()
        assert events == ["input.text.append", "live.start", "live.stop", "computer.input.nack"]
        left, top, right, bottom = work_area(root)
        w, h = root.winfo_width(), root.winfo_height()
        win, body = c.reply.win, c.reply.body
        for bx in (left, (left+right-w)//2, right-w):
            for by in (top, (top+bottom-h)//2, bottom-h):
                root.geometry(f"+{bx}+{by}")
                settle()
                for text in ("已完成。", "带标点的中文换行测试。" * 24, "长回复\n" * 160 + "END", "a"*3600):
                    c._show_caption(text)
                    settle()
                    x, y = win.winfo_rootx(), win.winfo_rooty()
                    assert left <= x and x+win.winfo_width() <= right
                    assert top <= y and y+win.winfo_height() <= bottom
                    assert y+win.winfo_height() <= by or y >= by+h
                    assert body.get("1.0","end-1c") == text
                    assert body.yview()[0] == 0
                    if body.yview()[1] < 1:
                        assert c.reply.scroll.winfo_viewable()
                        assert c._caption_expiry == float("inf")
                        body.yview_moveto(1)
                        settle()
                    assert body.yview()[1] == 1
                    assert body.bbox("end-2c") is not None
        c.clear_ink()
        assert not win.winfo_viewable()
        saved = []
        monkeypatch.setattr(client, "_save_win_settings", saved.append)
        monkeypatch.setattr(c, "_push_settings_to_backend", lambda *args: (True, ""))
        monkeypatch.setattr(c, "_sync_runtime_config_from_backend", lambda: None)
        monkeypatch.setattr(client._NO_PROXY_OPENER, "open", lambda *a,**k: (_ for _ in ()).throw(OSError()))
        c.settings_btn.invoke()
        settle()
        assert c._preferences.title() == "niko Settings"
        def descendants(widget):
            for child in widget.winfo_children():
                yield child
                yield from descendants(child)

        buttons = {b["text"]:b for b in descendants(c._preferences) if isinstance(b, tk.Button)}
        for name in ("Speech", "Remote API", "Controls", "Android · ADB", "Off", "Model", "Gemini Live", "Save and Apply"):
            assert buttons[name].winfo_viewable(), name
            buttons[name].invoke()
            settle()
        assert saved[0]["device_target"] == "android"
        assert saved[0]["asr_mode"] == "http"
        assert saved[0]["dialect"] == "gemini_live"
        assert not saved[0]["virtual_cursor"]
    finally:
        root.destroy()


def test_glass_blends_color_boundary_and_lights_rim():
    from PIL import Image
    from skydive_agent.windows_glass import frost

    sample = Image.new("RGB", (120, 12), "#ef1747")
    sample.paste("#117fee", (60, 0, 120, 12))
    tile = frost(sample, (600, 60))
    red, middle, blue = (tile.getpixel((x, 30)) for x in (110, 300, 490))
    assert red[0] > middle[0] > blue[0]
    assert blue[2] > middle[2] > red[2]
    assert sum(tile.getpixel((300, 1))) > sum(middle)


@pytest.mark.parametrize("size", [(260, 48), (455, 84), (1121, 112), (1280, 128)])
def test_glass_alpha_edge_and_shadow(size):
    from PIL import Image
    from skydive_agent.windows_glass import capsule, edge_image

    width, height = size
    alpha = capsule(width, height)
    assert alpha.getpixel((0, 0)) == 0
    assert alpha.getpixel((width//2, height//2)) == 255
    assert sum(0 < value < 255 for _, value in alpha.getcolors()) > 20
    pad = 30
    layer = edge_image(Image.new("RGB", size, "white"), pad)
    cover = edge_image(Image.new("RGB", size, "white"), pad, solid=True)
    assert cover.getchannel("A").crop((pad,pad,pad+width,pad+height)).getpixel(
        (width//2, height//2)) == 255
    assert cover.getpixel((0, 0))[3] == 0
    coverage = layer.getchannel("A")
    assert coverage.getpixel((pad+width//2, pad+height//2)) == 0
    assert coverage.getpixel((pad+width//2, pad+1)) >= 245
    assert 0 < coverage.getpixel((pad+width//2, pad+height+5)) < 90
    assert coverage.getpixel((0, 0)) == 0


if __name__ == "__main__":
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    with pytest.MonkeyPatch.context() as patch:
        check_window(patch)

def test_microphone_switch_does_not_interrupt_live_task(monkeypatch):
    """Use the actual client loop with a local socket double and synthetic audio."""
    import asyncio
    import json
    from types import SimpleNamespace
    import websockets
    from windows import miniskydive_win as win

    c = win.MiniSkydiveWindowsClient("ws://127.0.0.1:8790/v1/session", tk_module=win._HeadlessTkStub)
    c.task_active = True
    c._hydrate_saved_settings_to_backend = lambda: None
    c._sync_runtime_config_from_backend = lambda: None
    monkeypatch.setattr(win, "capture_windows_screen", lambda **kwargs: None)
    packets = []
    commands = []
    streams = []

    class Stream:
        def __init__(self, callback, **kwargs):
            self.callback = callback

        def __enter__(self):
            streams.append("open")
            self.callback(bytes(1920), 960, None, None)
            return self

        def __exit__(self, *args):
            streams.append("closed")

    class Socket:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def send(self, data):
            if isinstance(data, bytes):
                packets.append(data[0])
            else:
                commands.append(json.loads(data)["type"])

        async def __aiter__(self):
            await c.net_loop.create_future()
            yield ""

    async def wait_for(predicate):
        for _ in range(200):
            if predicate():
                return
            await asyncio.sleep(.01)
        pytest.fail(f"Timed out waiting for audio: {streams}, {commands}")

    async def run():
        network = asyncio.create_task(c._network_main())
        try:
            await wait_for(lambda: len(packets) == 1)
            c._toggle_mic()
            await wait_for(lambda: streams[-1] == "closed")
            await asyncio.sleep(.15)
            assert packets == [2] and c.live_on and c.task_active
            assert not c.recording
            c._toggle_mic()
            await wait_for(lambda: len(packets) == 2)
            assert streams == ["open", "closed", "open"]
            assert c.task_active and c.recording
            assert commands == ["session.create", "live.start"]
        finally:
            network.cancel()
            await asyncio.gather(network, return_exceptions=True)

    monkeypatch.setitem(sys.modules, "sounddevice", SimpleNamespace(RawInputStream=Stream))
    monkeypatch.setattr(websockets, "connect", lambda *a, **kw: Socket())
    asyncio.run(run())
