# -*- coding: utf-8 -*-
"""
Yaku Studio — Descargar, convertir y editar videos.

Requisitos (ya los tienes):
  - Python 3.9 o superior
  - yt-dlp instalado con pip:  pip install -U --pre "yt-dlp[default]"
  - ffmpeg y ffprobe en el PATH
  - Deno (para resolver los desafíos de YouTube)
"""
import os
import re
import sys
import json
import base64
import socket
import hashlib
import math
import wave
import struct
import time
import queue
import shutil
import tempfile
import threading
import subprocess
import urllib.parse
import urllib.request

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# ════════════════════════════════════════════════════════════════════
#  Constantes y configuración
# ════════════════════════════════════════════════════════════════════
APP_NAME = "Yaku Studio"
APP_VERSION = "2026.12.16.6"     # se compara con version.json en GitHub
CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".yaku_studio.json")
OLD_CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".video_studio.json")   # versión anterior
IS_WIN = os.name == "nt"
NO_WINDOW = subprocess.CREATE_NO_WINDOW if IS_WIN else 0
HOME_DL = os.path.join(os.path.expanduser("~"), "Downloads")

# Versión instalada (.exe): yt-dlp, ffmpeg, ffprobe y deno viajan en la carpeta "bin"
FROZEN = getattr(sys, "frozen", False)
APP_DIR = os.path.dirname(sys.executable if FROZEN else os.path.abspath(__file__))
BIN_DIR = os.path.join(APP_DIR, "bin")
if os.path.isdir(BIN_DIR):
    os.environ["PATH"] = BIN_DIR + os.pathsep + os.environ.get("PATH", "")

THEMES = {
    "claro": {
        "C_BG": "#F4F5F8", "C_SIDE": "#FFFFFF", "C_CARD": "#FFFFFF", "C_SOFT": "#F6F7F9",
        "C_BORDER": "#E4E6EB", "C_TEXT": "#1F2329", "C_MUTED": "#5B6270",
        "C_ACCENT": "#E53935", "C_ACCENT_D": "#C62828", "C_ACCENT_L": "#FDECEC",
        "C_PURPLE": "#7C4DFF", "C_BLUE": "#2F6BFF", "C_OK": "#16A34A", "C_ERR": "#DC2626",
        "C_BTN": "#FFFFFF", "C_HOVER": "#F1F2F5", "C_GHOST_HOVER": "#EEF0F3", "C_DISABLED": "#B8BCC4",
        "C_SEG": "#E9EBEF", "C_SEG_SEL": "#FFFFFF", "C_TOGGLE_OFF": "#C9CDD4", "C_FOOT": "#FAFAFB",
        "C_ERRBG": "#FEF2F2", "C_INPUT_BORDER": "#F3B4B2", "C_ROWHOV": "#F7F7F9", "C_ARROW": "#9CA3AF",
        "C_ICONBG": "#EAF0FF", "C_TROUGH": "#ECEEF1", "C_SCROLL": "#D5D8DE", "C_NAVHOV": "#F5F6F8",
        "C_INPUT": "#FFFFFF",
    },
    "oscuro": {
        "C_BG": "#16171B", "C_SIDE": "#1D1E23", "C_CARD": "#23252B", "C_SOFT": "#2B2D34",
        "C_BORDER": "#34373F", "C_TEXT": "#E8EAED", "C_MUTED": "#A9AFB7",
        "C_ACCENT": "#EF5350", "C_ACCENT_D": "#E53935", "C_ACCENT_L": "#3B2427",
        "C_PURPLE": "#9575FF", "C_BLUE": "#6B9BFF", "C_OK": "#4ADE80", "C_ERR": "#F87171",
        "C_BTN": "#2B2D34", "C_HOVER": "#353841", "C_GHOST_HOVER": "#2F3138", "C_DISABLED": "#5A5F68",
        "C_SEG": "#2B2D34", "C_SEG_SEL": "#40434C", "C_TOGGLE_OFF": "#4A4E57", "C_FOOT": "#1F2126",
        "C_ERRBG": "#3A2224", "C_INPUT_BORDER": "#6B3A3A", "C_ROWHOV": "#2C2E35", "C_ARROW": "#6B7280",
        "C_ICONBG": "#22304D", "C_TROUGH": "#33363E", "C_SCROLL": "#454952", "C_NAVHOV": "#272930",
        "C_INPUT": "#2B2D34",
    },
}


def system_is_dark():
    if not IS_WIN:
        return False
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                           r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        val, _ = winreg.QueryValueEx(k, "AppsUseLightTheme")
        return val == 0
    except OSError:
        return False


def resolve_theme(mode):
    if mode == "sistema":
        return "oscuro" if system_is_dark() else "claro"
    return mode if mode in THEMES else "claro"


def apply_theme(mode):
    """Pone los colores del tema elegido en las variables C_* del programa."""
    name = resolve_theme(mode)
    globals().update(THEMES[name])
    return name


# (se rellenan con apply_theme)
C_ACCENT = ""
C_ACCENT_D = ""
C_ACCENT_L = ""
C_ARROW = ""
C_BG = ""
C_BLUE = ""
C_BORDER = ""
C_BTN = ""
C_CARD = ""
C_DISABLED = ""
C_ERR = ""
C_ERRBG = ""
C_FOOT = ""
C_GHOST_HOVER = ""
C_HOVER = ""
C_ICONBG = ""
C_INPUT = ""
C_INPUT_BORDER = ""
C_MUTED = ""
C_NAVHOV = ""
C_OK = ""
C_PURPLE = ""
C_ROWHOV = ""
C_SCROLL = ""
C_SEG = ""
C_SEG_SEL = ""
C_SIDE = ""
C_SOFT = ""
C_TEXT = ""
C_TOGGLE_OFF = ""
C_TROUGH = ""
apply_theme("claro")


def dark_titlebar(window, dark):
    """Barra de título oscura en Windows 10/11."""
    if not IS_WIN:
        return
    try:
        import ctypes
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        val = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val)) == 0:
                break
    except Exception:  # noqa
        pass


def enable_file_drop(widget, callback):
    """Permite arrastrar archivos desde el Explorador de Windows a la ventana (sin librerías extra)."""
    if not IS_WIN:
        return False
    try:
        import ctypes
        from ctypes import wintypes
        user32, shell32 = ctypes.windll.user32, ctypes.windll.shell32
        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
        user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT,
                                           wintypes.WPARAM, wintypes.LPARAM]
        user32.CallWindowProcW.restype = LRESULT
        setwl = getattr(user32, "SetWindowLongPtrW", None) or user32.SetWindowLongW
        setwl.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
        setwl.restype = ctypes.c_void_p
        shell32.DragQueryFileW.argtypes = [ctypes.c_void_p, wintypes.UINT, ctypes.c_wchar_p, wintypes.UINT]
        shell32.DragQueryFileW.restype = wintypes.UINT
        shell32.DragFinish.argtypes = [ctypes.c_void_p]
        shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
        WM_DROPFILES, GWLP_WNDPROC = 0x0233, -4
        hwnd = widget.winfo_id()
        state = {}

        def proc(h, msg, wp, lp):
            if msg == WM_DROPFILES:
                try:
                    n = shell32.DragQueryFileW(wp, 0xFFFFFFFF, None, 0)
                    files = []
                    for i in range(n):
                        size = shell32.DragQueryFileW(wp, i, None, 0) + 1
                        buf = ctypes.create_unicode_buffer(size)
                        shell32.DragQueryFileW(wp, i, buf, size)
                        files.append(buf.value)
                    shell32.DragFinish(wp)
                    callback(files)
                except Exception:  # noqa
                    pass
                return 0
            return user32.CallWindowProcW(state["old"], h, msg, wp, lp)

        new_proc = WNDPROC(proc)
        widget._drop_proc = new_proc          # evitar que Python lo borre
        state["old"] = setwl(hwnd, GWLP_WNDPROC, ctypes.cast(new_proc, ctypes.c_void_p))
        shell32.DragAcceptFiles(hwnd, True)
        return True
    except Exception:  # noqa
        return False


MEDIA_EXTS = (".mp4", ".mkv", ".mov", ".avi", ".webm", ".wmv", ".flv", ".m4v", ".mpg", ".mpeg", ".ts",
              ".3gp", ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wma")


def expand_media(paths):
    """Archivos de video/audio de una lista (las carpetas se recorren por dentro)."""
    out = []
    for p in paths:
        if os.path.isdir(p):
            for root_dir, _, files in os.walk(p):
                for f in sorted(files):
                    if f.lower().endswith(MEDIA_EXTS):
                        out.append(os.path.join(root_dir, f))
        elif os.path.isfile(p):
            out.append(p)
    seen, res = set(), []
    for p in out:
        k = os.path.normcase(os.path.abspath(p))
        if k not in seen:
            seen.add(k)
            res.append(os.path.normpath(p))
    return res


def add_context_menu(root):
    """Menú de clic derecho (Cortar / Copiar / Pegar / Seleccionar todo) en todos los campos de texto."""
    def popup(e):
        w = e.widget
        try:
            editable = str(w.cget("state")) not in ("disabled", "readonly")
        except tk.TclError:
            editable = True
        try:
            w.focus_set()
        except tk.TclError:
            pass
        m = tk.Menu(w, tearoff=0, bg=C_CARD, fg=C_TEXT, activebackground=C_ACCENT_L,
                    activeforeground=C_TEXT, bd=1, relief="solid", font=(FONT, fs(10)))
        st = "normal" if editable else "disabled"
        m.add_command(label="Cortar", accelerator="Ctrl+X", state=st,
                      command=lambda: w.event_generate("<<Cut>>"))
        m.add_command(label="Copiar", accelerator="Ctrl+C", command=lambda: w.event_generate("<<Copy>>"))
        m.add_command(label="Pegar", accelerator="Ctrl+V", state=st,
                      command=lambda: w.event_generate("<<Paste>>"))
        m.add_separator()

        def select_all():
            try:
                if isinstance(w, tk.Text):
                    w.tag_add("sel", "1.0", "end-1c")
                else:
                    w.select_range(0, "end")
                    w.icursor("end")
            except tk.TclError:
                pass
        m.add_command(label="Seleccionar todo", command=select_all)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    for cls in ("Entry", "Text", "TEntry", "TCombobox"):
        root.bind_class(cls, "<Button-3>", popup, add="+")


FONT = "Segoe UI"
FONT_SB = "Segoe UI Semibold"      # títulos y botones: más profesional que la negrita
FONT_DELTA = 1                      # tamaño de letra (Ajustes → Apariencia)


def fs(n):
    """Tamaño de letra según el ajuste del usuario."""
    return n + FONT_DELTA

# Logo dentro del programa (Y en degradado)
LOGO_PNG = {
    44: "iVBORw0KGgoAAAANSUhEUgAAACwAAAAsCAYAAAAehFoBAAANpUlEQVR4Xr1ZeYxd1X3+fufc/b5lZjye8QJesNlsCCSCQGixjRKiRAIlbTLzT5e0akJEiQhtopB0e/PaqrRKW0KVLoKqAkpT1a9BrRLShm08FAihQDDgAS+zeMae4c3y3rz93XfvOb/q3hknWIxjD0b9pKOZp3fvO9/9zvdbzrnACjiXE6f+PxsY++XZrjk3MOVybJzp2hxYAEzv/D75wGAiEM985amtXvemy2ixLqOwzYgMQDMjiCBrFDWXgplNT33sTRCYkROEvD43YqtheU6Ov8rtt/60cfMuq6160YigWOpStT39zUcvPLp8Z0yakkuJB/ZLKgyqhVue+nh214WPGqXAR6kNNDXQUitDA22FqNlk1YxebwaVv+5pfu6h90r6lEBAzvjLL931u9kl8zZVoh0UWVBKQ4PR4iCaF9FjB2Xx9h/+cNdsDjmRR14bL3dfFFtBIex82tjk+/qFw4EoawPNCFghikBDB0wyioQB6wO2SD9Ytx68ljq/8aXYHoRBda5K52Lr5cF7b3mp95e2XfrdddOpPTNHWmh2mqxFg2EAZAkIi2V/tvdTl0i1aewTP7gR//3JEBgiMX7/uI6NUR858khncVaLX+gx4EaCXS3Z0RIuJ39JKAFSUKhrrRdDP8reUco8fHtM9tw9zbR79xARDsibL9rxaGosteeNH5c7C6qlmzao6RiiEQ9birppYi6odDY666/9qHv1rXmQzu09IMVgPOFn98tt7S8/X3/i2IO4rF/qfqFBIUh0AMQjBDgCWEFAC0BLcEn50v7z45d+ZxNwKPH02VTO5Q7IwUFSX71r9zf6yl03vvlitdNJCysgIZpSom4I1C2JmiVQNyXVTSHYgs6Y1keS3963L14AAIVDzJwTY3TgG961fZ929mzswvQRzRwKaAUKGfzT8OJ4QQQ4iKyoO9Ot5D2E/OfOpnIux2JoCGpyduKyjTr9exPPBqrtkqmI0DEZ2gIig6BNAkxASgFDKAQ2qNGm4JQYiSpJtA/upp30D3PVxw7+AXxX6EscTpTVETgMARXbNB7LzJmkgdqCcrX5a8VrCjck1hg4c7rbvRtERLzdy347GHWc+UqEliWoLgWaiaKEmgVULUI9/mwDyhPUMEDTzXA4nnN0NMlzy6DCoI6tMTL+O/fXn371FXHDRsl+zDIEwphotDJiwhHiWA6hYMwHlIZ5by5W/QzYP8CJFb7++flfyS51f3Ts1VbU8Uk2DEIjJmgQaoZA1RKo2pSQbVpKef2+nG7XXvze9555Ol6hQoHUOydhFAoYJKjq939yp6pVGdd3LZPUcaJRYOg4naBNERqs0SCS9VpJuRX3w3dc/++/GadH3jt8WiGI09GhXeDfun6qZ530/2rqBaXrDNEwYyUJVZNQMQhL1vKIFa7ZzKLHQomD6LXZ0u3AoBodLSQ14zRVCIUkADe3v/Vcc+TVh8RVfZK3GwpGrGqctxkhCbRgoAmBBiSWSFJjuqy7dPpPXvjwP2cwsk8N4x2k9w6JfJ70RVdk7okm3f6TkwF3XEoI10yganJCdDEmHKtrEZqOUHaPLafKtb946+ltrwwMsCwUllPnu5cxDsBcTsw/+dTXg5cnyuLGftK9zAQTTCZCWOiwjTbMhHQTUpxo11lP0sYPRBf8Ewnim3BT7B/kMGzkRyj6w88sXGcveV9489lARR7JlgU0YrJGPJbJLlgCi5ZA0SSVWe8apVr94AuF4h8vk10JnNUIJwE4upt24Oni4uMTOVTTgi7OaDIkmB1EsBCShQ6ZCGCgDgNVMuUbc/Oqc8z4zPz6Zx6b2Hngg8z7Zd64KXr45lf7/Mj6+5kfSaq3NNou0DCAugnUTELREnjbEqgs24ORkUhZoRo/UfsC4YpOYTnCkrK8nCBWR1yyRaFQwL5rbnlp/YbtV6sfjSsq2bIEQjUunQDaoCRLB9CIKE7Ppu6T60TdUqg69puBI+oLmzdeNFbdsm7ySIvbPUTlDFDzCLUUYc4jLLkAHEA4gLY4um6HY7SnF/7s4APrf39vjo2RPCWrdVpaWwWMAjCIgpo9VrlzoeNhcsMuaOHAYg9MHiI46MT2QKy0jQabqAohDuuammiHqJTpcoHstbOV3nUnjzRYu0xtO+6nGB1To2owKqZGXAmECWiK9IUXOIbRqL5+8IHh/MB+liP5JI+ehjOmolN59aqlO//n0InqI+0LL5XPGFuUECm47EMhBYaHiD2E7CJkH23tosGObLPNtM7SR8wudXyswzAVdTyFyNSITIXQ1GiYGiwZJDVYKDa7JW91An1sfOHzhMFOIfHCz6xwNoUTDBUOcdys/Hg0unuyUV6a37mNvqs3c1Nm0cUOiD0IuCB4ADwYhg83nUZq43o6LjaJiSlTCtakLQ0VVzMzSgabCiQV4uxDMXFbqUs2ObI6tfTNYmHHi3viHrlAqzZUP7f+x+0cDuwTd+PjM4dna3lzZ48Y87r0v2IzRo1euOQDlIaWKVi2DyObRcPqwpGSh+I8IEhDWQx2FIQRQhgRhKkhDAXHVDAsDS0i3d/vGV6xPPraA6/kzmSFswXdO8A0MFAQ44Wy+OVfvPUngvt2jz1X00JCbKUWdnENWkUoA2iAUIOBNmx0SKBpSgQe0HYZLYfQ9ICaHw9CNSWw6EqW3Ya+MmOJiVfnbpx6YttzGGB5JnVXTWvvBjEKA3gZXwyPjbfuqq0D9AU+15SD13UG/4F+jFldMOCA4UCQjbhfVRIQroZpRrCNELbZgW0GcIwQnhkia4bosztq74as5GLpvpjs3tzwGa2wBoWXsZzASX1yX+Xftm7KDB59vKPsNknWCi1HY5duYVe1jTIRWpIROgxlq8SvoaMRuBqBx2h6hFZKoO6S3riti2SrM/Yvfztz1cDAeFAoDOjVAu1c0tq7UCjE+zim4cnG14p2p+5dL8X0Oub5DSLJqc/0uDjY68H0BDgFmE4E1+rAsdpIWS1krCa67AbWOXX0mHVckg34SqdNrYmZ24BrmssTvjsrnHNaW8Uaet9eyPbkpuMnltoP9l0pqbEeat4jzPtIKtXTPQ7KXQZsV8N2Qvh2gIzdRNauocepodupoc+tYrNTUjdeIKV+e/LvHv3BNcO53LBxqlc4G864xV4NI31xB8R0uDj70GVXuHdkLxHyjWM6TgegSENrwjFT4vp2BC068GQLptkAeS3A74A9BSUjvXlzSoSVoxNP/udLd3OO4z2eyp+N6QrOuq05DQXS8da8+nzptaYIp/q2GRRmtI7SjDDFiHyN42mC8DUcL0DKryHrV9DrldGfmsNGZwaX9s7rHV0lap0c++LIfL5eGC0k2/1z5Ls2heP+8o+YRZ6o07Eab3V1Y2tS8CICGXHzqVGOCKGh4KOFtKwjZZXhOkswvCoMp6l27sgYR08c/cdfL9z3xHAuZ9yUHzytVzgb1mSJGAeGklXRgVBzPWkAGWJuaZDipFmNFKAdBZvbSMsqstYCfGcOwq7qDVtJqPbJ6dro819NTpqG8grn6oUVrJnwKZAPrW0ALkCClrd6QsPREUwVwEENKWMBWWsWrj2PVE+Ve9ZDjI/O/PbNT45X+LZRSfSzPvdcsWbCfbuTrQeEp9zAilsIAZgqOQKAYGQ5VreFFCoJ4XSssP226rqcZWW28siOv/nf73Nur0GDhTVZ4b0FXVxAVu70MuSHcS/rg5BiIKOADKMv04KfriGVXUI6W4KfndOZy2oi4IXZ6vThL8dWGMLIez6TW1uWSCressLS5lS81YHHIF+BUxEo3cHWVBnpdBmZTBnp7CLSGxdZbFFUa5W+tuXeaukA8iKfX7sV3rPCK7tRKJdTYWwoVydEOROhN1PHDr+Ibn8OXX4Zfqai5cWubCv15renpr4Tq3vTKk35WrBWhUlSkjNJutIP4rvdDnEqgMi0cZ1TwhZ7Ft3uArpSFVjdkcbmzdBWuD9Rdd+B+I5zzrmrYY1Bl3AFdt5nSYO85PjK68Cwm7hIVrCnPos+s4geYxGeVYHscQVkGrpZeTaZfN/IeZGNsTbCSWEGcN11tk3sKhnC9Ft0uVHBh1QRu9Q0uq0islYVptFgpHpF1AxVszw1mcw2dH7qJtlpLf75qYG3sJsV7GR0E1eKRVyJIj4SHMcmcRwpWYZj1EBGB7BNcKSXmoewkKzM+0B4bQoPDcX6cr8FtycMnYubDWxtzuJiYwK7gklk5DzSogqb6xAiZJgRUbUzty2PSvywdKZDhTVgTQrnMJT89NUy8vuDwNxensHlzRN0dWsS/dEs0noBvipDogUtWhqyytFs8RABzPzZ+EXO/6+HTx3I9dmW29toYX3lGKeCo7TdOImUWEQKZdiyDeYAwlWM0klqHSk+lDzl8r79vLEmhQdWytw2tNwLgkV9YWWUt9ankG0Wkeq8DVvNgvikZnmyg3TNbL1RfLzn7pnHOAdBg+8+FHkvWJuHV3Bp+4TeMbcooqVRZdgL2jPehiXmIWRTwFJCpC0rGDNePDHe+6vxe62hZSe9L1hrGCQv1u6/9Rb3E9s7/7Vlw4k9cKYBvwlYGmwYUGwc77Sdhw++9bF7bri30GKOT97P37unsFbC8cxxsPPwXhgf3Nf/ofiQFK4BWC6Hme7K4cqnxm74yr3xWWG8a31fyZ4Pfu6Dcg5GTPZ8JjgT/g+77aM61cINkAAAAABJRU5ErkJggg==",
    66: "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",
    88: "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",
}
# Ícono de la ventana (Y blanca sobre fondo de color)
ICON_PNG = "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"

TV_ARGS = ["--extractor-args", "youtube:player_js_variant=tv"]
PROG_TMPL = ("download:[PROG]%(progress._percent_str)s|%(progress._speed_str)s|"
             "%(progress._eta_str)s|%(progress._total_bytes_str)s|"
             "%(progress._total_bytes_estimate_str)s")

DEFAULT_CFG = {
    "download_dir": HOME_DL,
    "convert_dir": HOME_DL,
    "edit_dir": HOME_DL,
    "cookies": "auto",          # auto = Firefox si está instalado; "archivo" = cookies.txt
    "cookies_file": "",
    "playlist_mode": "video",   # "video" = solo el video, "lista" = lista completa
    "theme": "sistema",         # "claro", "oscuro" o "sistema"
    "font_delta": 1,            # tamaño de letra: 0 compacta, 1 normal, 2 grande, 3 muy grande
    "alarm_sound": "campana",
    "alarm_repeat": 3,          # 1, 3 o 0 (= hasta que la detenga)
    "alarm_when": "cada",       # "cada" descarga o cuando terminen "todas"
    "sub_style": "clasico",     # estilo de los subtítulos quemados
    "sub_size": "mediano",
    "auto_update": True,        # buscar versiones nuevas del programa al abrirlo
    "auto_ytdlp": True,         # actualizar yt-dlp solo, una vez por semana
    "ytdlp_last_update": 0,
    "mobile_enabled": False,    # modo celular (página web para el celular)
    "mobile_port": 8765,
    "mobile_pin": "",
    "mobile_keep_copy": False,  # False = lo que se pide desde el celular no se queda en la PC
    "gpu": True,
    "recent": [],
}


def load_cfg():
    cfg = dict(DEFAULT_CFG)
    path = CONFIG_PATH if os.path.exists(CONFIG_PATH) else OLD_CONFIG_PATH   # conserva tus ajustes
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            cfg.update(data)
    except (OSError, ValueError):
        pass
    for k in ("download_dir", "convert_dir", "edit_dir"):
        if not cfg.get(k):
            cfg[k] = HOME_DL
    return cfg


def save_cfg(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


# ════════════════════════════════════════════════════════════════════
#  Utilidades
# ════════════════════════════════════════════════════════════════════
class Cancelled(Exception):
    pass


def python_exe():
    """python.exe (no pythonw.exe) para poder leer la salida de yt-dlp."""
    exe = sys.executable
    carpeta, nombre = os.path.split(exe)
    if nombre.lower() == "pythonw.exe":
        cand = os.path.join(carpeta, "python.exe")
        if os.path.exists(cand):
            return cand
    return exe


def ytdlp_exe():
    """yt-dlp.exe incluido con el instalador (o None si se usa el de pip)."""
    cand = os.path.join(BIN_DIR, "yt-dlp.exe" if IS_WIN else "yt-dlp")
    if os.path.exists(cand):
        return cand
    return shutil.which("yt-dlp") if FROZEN else None


def ytdlp_cmd():
    exe = ytdlp_exe()
    return [exe] if exe else [python_exe(), "-m", "yt_dlp"]


def ytdlp_update_cmd():
    exe = ytdlp_exe()
    if exe:
        return [exe, "--update-to", "nightly"]
    return [python_exe(), "-m", "pip", "install", "-U", "--pre", "yt-dlp[default]"]


def tool(name):
    return shutil.which(name) or name


def utf8_env():
    return dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")


def run_capture(cmd, timeout=None):
    try:
        r = subprocess.run(cmd, capture_output=True, stdin=subprocess.DEVNULL,
                           env=utf8_env(), creationflags=NO_WINDOW, timeout=timeout)
        return (r.returncode, r.stdout.decode("utf-8", "replace"),
                r.stderr.decode("utf-8", "replace"))
    except (OSError, subprocess.TimeoutExpired) as e:
        return -1, "", str(e)


def popen_lines(cmd, cwd=None):
    return subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, env=utf8_env(),
                            creationflags=NO_WINDOW, cwd=cwd)


def kill_tree(proc):
    if not proc or proc.poll() is not None:
        return
    try:
        if IS_WIN:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           capture_output=True, creationflags=NO_WINDOW)
        else:
            proc.kill()
    except OSError:
        pass


def human_size(n):
    if not n:
        return "—"
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.2f} {unit}"
        n /= 1024
    return "—"


def fmt_dur(s):
    if not s:
        return "—"
    s = int(round(float(s)))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def fmt_hms(s):
    s = max(0.0, float(s or 0))
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    sec = s - h * 3600 - m * 60
    txt = f"{h:02d}:{m:02d}:{sec:06.3f}"
    return txt[:-4] if txt.endswith(".000") else txt


def parse_time(t):
    """'90' · '1:30' · '01:02:03.5' → segundos."""
    t = str(t).strip().replace(",", ".")
    if not t:
        raise ValueError("vacío")
    total = 0.0
    for part in t.split(":"):
        total = total * 60 + float(part)
    if total < 0:
        raise ValueError("negativo")
    return total


def unique_path(path):
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    i = 1
    while os.path.exists(f"{base} ({i}){ext}"):
        i += 1
    return f"{base} ({i}){ext}"


def trunc(s, n):
    s = s or ""
    return s if len(s) <= n else s[: n - 1] + "…"


def short_codec(c):
    c = (c or "").lower()
    if c.startswith(("avc", "h264")):
        return "H.264"
    if c.startswith(("hev", "hvc", "h265")):
        return "H.265"
    if c.startswith(("vp09", "vp9")):
        return "VP9"
    if c.startswith(("av01", "av1")):
        return "AV1"
    if c.startswith("vp8"):
        return "VP8"
    return c.split(".")[0].upper() if c and c != "none" else "—"


def open_path(path, select=False):
    if not path:
        return
    try:
        if IS_WIN:
            if select and os.path.exists(path):
                subprocess.Popen(f'explorer /select,"{os.path.normpath(path)}"')
            else:
                os.startfile(path if os.path.exists(path) else os.path.dirname(path))
        else:
            subprocess.Popen(["xdg-open", path if not select else os.path.dirname(path)])
    except OSError:
        pass


BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/130.0 Safari/537.36")


def resolve_url(url):
    """Limpia enlaces de X y convierte los enlaces 'share' de Facebook en el enlace real del video."""
    try:
        u = urllib.parse.urlsplit(url)
    except ValueError:
        return url
    host = u.netloc.lower()
    if host.endswith(("x.com", "twitter.com")) and "/status/" in u.path:
        return urllib.parse.urlunsplit((u.scheme, u.netloc, u.path, "", ""))
    if host.endswith("facebook.com") and u.path.startswith("/share/"):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA,
                                                       "Accept-Language": "es-ES,es;q=0.9"})
            with urllib.request.urlopen(req, timeout=12) as r:
                final = r.geturl()
            if "/share/" not in final and "login" not in final:
                return final
        except Exception:  # noqa
            pass
    return url


def error_hint(msg):
    """Explicación sencilla del error de yt-dlp."""
    m = (msg or "").lower()
    if "no module named yt_dlp" in m or "no está instalado" in m:
        return "Falta yt-dlp. Ve a Ajustes → Actualizar yt-dlp."
    if any(k in m for k in ("sign in", "login", "log in", "cookies", "age", "private", "privado",
                            "authentication", "registered users", "not available in your")):
        return ("Este video pide iniciar sesión. Inicia sesión en ese sitio con Firefox y ciérralo, "
                "o usa un archivo cookies.txt de cualquier navegador (Ajustes → Descargas) y reintenta.")
    if "unsupported url" in m:
        return "yt-dlp no reconoce este enlace. Copia el enlace directo del video (no de la página o del perfil)."
    if "odnoklassniki" in m and "unable to extract" in m:
        return ("Ya se probaron 5 caminos (con y sin cookies, y la versión embed). Revisa que el video se vea "
                "en Firefox con tu sesión iniciada, CIERRA Firefox por completo y pulsa Reintentar. Si el video "
                "no se ve en el navegador, está bloqueado o borrado. Si se ve y aun así falla, es un fallo de "
                "yt-dlp: actualízalo en unos días.")
    if "unable to extract" in m or "cannot parse" in m or "report this issue" in m:
        return ("El sitio cambió y yt-dlp todavía no se adapta. Ve a Ajustes → Actualizar yt-dlp. "
                "Si sigue igual, el arreglo aún no existe: vuelve a probar en unos días.")
    if "unable to open for writing" in m or "errno 22" in m or "file name too long" in m:
        return "El nombre del archivo era demasiado largo para Windows. Esta versión ya lo recorta: pulsa Reintentar."
    if "403" in m or "429" in m:
        return "El sitio bloqueó la descarga por un momento. Actualiza yt-dlp o espera unos minutos."
    if "requested format is not available" in m:
        return "No se encontró ese formato. Actualiza yt-dlp en Ajustes o elige «Máxima calidad»."
    return "Prueba con Ajustes → Actualizar yt-dlp y vuelve a intentarlo."


def open_url(url):
    try:
        if IS_WIN:
            os.startfile(url)
        else:
            subprocess.Popen(["xdg-open", url])
    except OSError:
        pass


def last_errors(lines, n=6):
    errs = [l for l in lines if "ERROR" in l or "Error" in l or "error" in l]
    return "\n".join((errs or lines)[-n:]).strip() or "Error desconocido"


# ════════════════════════════════════════════════════════════════════
#  ffprobe / ffmpeg
# ════════════════════════════════════════════════════════════════════
def probe(path):
    rc, out, err = run_capture([tool("ffprobe"), "-v", "error", "-print_format", "json",
                                "-show_format", "-show_streams", path], timeout=60)
    if rc != 0:
        raise RuntimeError(err.strip() or "No se pudo leer el archivo (¿está instalado ffprobe?)")
    d = json.loads(out or "{}")
    fmt = d.get("format", {})
    streams = d.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"
              and not (s.get("disposition") or {}).get("attached_pic")), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    try:
        dur = float(fmt.get("duration") or (v or a or {}).get("duration") or 0)
    except ValueError:
        dur = 0.0
    try:
        size = int(fmt.get("size") or os.path.getsize(path))
    except (OSError, ValueError):
        size = 0
    return {
        "path": path,
        "duration": dur,
        "size": size,
        "width": v.get("width") if v else None,
        "height": v.get("height") if v else None,
        "vcodec": v.get("codec_name") if v else None,
        "acodec": a.get("codec_name") if a else None,
        "has_video": bool(v),
        "has_audio": bool(a),
        "ext": os.path.splitext(path)[1][1:].upper() or "?",
        "subs": [{"n": n, "codec": st.get("codec_name"), "lang": (st.get("tags") or {}).get("language", ""),
                  "title": (st.get("tags") or {}).get("title", ""),
                  "bitmap": st.get("codec_name") in ("hdmv_pgs_subtitle", "dvd_subtitle", "dvb_subtitle", "xsub")}
                 for n, st in enumerate(x for x in streams if x.get("codec_type") == "subtitle")],
    }


def gpu_args(enc, crf):
    if enc == "h264_nvenc":
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", str(crf),
                "-b:v", "0", "-pix_fmt", "yuv420p"]
    if enc == "h264_qsv":
        return ["-c:v", "h264_qsv", "-global_quality", str(crf), "-pix_fmt", "nv12"]
    if enc == "h264_amf":
        return ["-c:v", "h264_amf", "-rc", "cqp", "-qp_i", str(crf), "-qp_p", str(crf),
                "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", "fast", "-crf", str(crf), "-pix_fmt", "yuv420p"]


_GPU = {}


def detect_gpu_encoder():
    """Devuelve el codificador H.264 por GPU que funciona en esta PC, o None."""
    if "enc" in _GPU:
        return _GPU["enc"]
    enc = None
    rc, out, _ = run_capture([tool("ffmpeg"), "-hide_banner", "-encoders"], timeout=30)
    for name in ("h264_nvenc", "h264_qsv", "h264_amf"):
        if name in out:
            test = ([tool("ffmpeg"), "-hide_banner", "-v", "error", "-f", "lavfi",
                     "-i", "color=c=black:s=320x240:d=0.3"] + gpu_args(name, 23) + ["-f", "null", "-"])
            if run_capture(test, timeout=40)[0] == 0:
                enc = name
                break
    _GPU["enc"] = enc
    return enc


def scale_filter(q):
    """Limita el lado corto a q píxeles (funciona con videos horizontales y verticales)."""
    if q and str(q).isdigit():
        n = int(q)
        return (f"scale='if(gte(iw,ih),-2,min({n},trunc(iw/2)*2))'"
                f":'if(gte(iw,ih),min({n},trunc(ih/2)*2),-2)'")
    return "scale=trunc(iw/2)*2:trunc(ih/2)*2"


AUDIO_CODECS = {
    "mp3": ("mp3", lambda b: ["-c:a", "libmp3lame", "-b:a", f"{b}k", "-id3v2_version", "3"]),
    "aac": ("m4a", lambda b: ["-c:a", "aac", "-b:a", f"{b}k"]),
    "wav": ("wav", lambda b: ["-c:a", "pcm_s16le"]),
    "flac": ("flac", lambda b: ["-c:a", "flac"]),
    "ogg": ("ogg", lambda b: ["-c:a", "libvorbis", "-b:a", f"{b}k"]),
    "opus": ("opus", lambda b: ["-c:a", "libopus", "-b:a", f"{b}k"]),
    "wma": ("wma", lambda b: ["-c:a", "wmav2", "-b:a", f"{b}k"]),
}
H264_CONTAINERS = ("mp4", "mov", "m4v", "mkv")


def video_codec_args(container, crf, gpu=None):
    if container in H264_CONTAINERS:
        return gpu_args(gpu, crf) + ["-c:a", "aac", "-b:a", "192k"]
    if container == "avi":
        return ["-c:v", "mpeg4", "-q:v", "3", "-pix_fmt", "yuv420p",
                "-c:a", "libmp3lame", "-b:a", "192k"]
    if container == "webm":
        return ["-c:v", "libvpx-vp9", "-crf", str(min(63, crf + 11)), "-b:v", "0",
                "-row-mt", "1", "-deadline", "good", "-cpu-used", "4", "-pix_fmt", "yuv420p",
                "-c:a", "libopus", "-b:a", "128k"]
    if container == "wmv":
        return ["-c:v", "wmv2", "-q:v", "3", "-c:a", "wmav2", "-b:a", "192k"]
    return gpu_args(gpu, crf) + ["-c:a", "aac", "-b:a", "192k"]


def faststart(container):
    return ["-movflags", "+faststart"] if container in ("mp4", "mov", "m4v") else []


PROGRESS_ARGS = ["-progress", "pipe:1", "-nostats"]


def build_convert_cmd(src, dst, preset, gpu=None, force_reencode=False, subs=None, sub_style="", acodec=None):
    """subs: None, {"kind": "text", "file": "sub.srt"} (ffmpeg corre en esa carpeta) o {"kind": "bitmap", "n": N}."""
    cmd = [tool("ffmpeg"), "-hide_banner", "-y", "-i", src]
    t = preset["type"]
    burn = ""
    if subs and subs["kind"] == "text":
        burn = f"subtitles={subs['file']}:force_style='{sub_style}',"
    if t == "audio":
        cmd += ["-map", "0:a:0", "-vn"] + AUDIO_CODECS[preset["codec"]][1](preset.get("bitrate") or 192)
    elif t == "gif":
        w = preset.get("width", 480)
        fps = preset.get("fps", 12)
        cmd += ["-an", "-vf", f"{burn}fps={fps},scale='min({w},iw)':-1:flags=lanczos,"
                              f"split[a][b];[a]palettegen[p];[b][p]paletteuse"]
    else:
        cont = preset["container"]
        q = preset["quality"]
        if q == "copy" and not force_reencode and not subs:
            if cont in ("mp4", "mov", "m4v") and acodec and acodec not in ("aac", "mp3", "alac", "ac3", "eac3"):
                # p. ej. MKV de YouTube con audio Opus: el video se copia tal cual y el audio pasa a AAC 256k
                cmd += ["-map", "0:v:0?", "-map", "0:a?", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k"]
            else:
                cmd += ["-map", "0:v:0?", "-map", "0:a?", "-c", "copy"]
        else:
            if subs and subs["kind"] == "bitmap":
                cmd += ["-filter_complex", f"[0:v:0][0:s:{subs['n']}]overlay=(W-w)/2:H-h,{scale_filter(q)}[v]",
                        "-map", "[v]", "-map", "0:a:0?"]
            else:
                cmd += ["-map", "0:v:0", "-map", "0:a:0?", "-vf", burn + scale_filter(q)]
            cmd += video_codec_args(cont, preset.get("crf", 21), gpu)
        cmd += faststart(cont)
    return cmd + PROGRESS_ARGS + [dst]


def build_trim_cmd(src, dst, start, end, precise, has_video=True, gpu=None):
    cmd = [tool("ffmpeg"), "-hide_banner", "-y", "-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", src]
    if precise:
        cmd += ["-map", "0:v:0?", "-map", "0:a:0?"]
        if has_video:
            cmd += gpu_args(gpu, 20) + ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]
    else:
        cmd += ["-map", "0:v?", "-map", "0:a?", "-c", "copy", "-avoid_negative_ts", "make_zero"]
    return cmd + PROGRESS_ARGS + [dst]


def write_concat_list(paths):
    fd, name = tempfile.mkstemp(suffix=".txt", prefix="vs_concat_")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        for p in paths:
            f.write("file '" + os.path.abspath(p).replace("'", "'\\''") + "'\n")
    return name


def build_merge_copy_cmd(listfile, dst):
    ext = os.path.splitext(dst)[1][1:].lower()
    return ([tool("ffmpeg"), "-hide_banner", "-y", "-f", "concat", "-safe", "0", "-i", listfile,
             "-map", "0:v?", "-map", "0:a?", "-c", "copy"] + faststart(ext) + PROGRESS_ARGS + [dst])


def build_merge_reencode_cmd(infos, dst, gpu=None):
    first = next(i for i in infos if i["has_video"])
    W = max(2, int(first["width"] or 1280) // 2 * 2)
    H = max(2, int(first["height"] or 720) // 2 * 2)
    cmd = [tool("ffmpeg"), "-hide_banner", "-y"]
    filt, pairs, idx = [], [], 0
    for i, info in enumerate(infos):
        cmd += ["-i", info["path"]]
        vi = idx
        idx += 1
        if info["has_audio"]:
            ai = f"{vi}:a:0"
        else:
            cmd += ["-f", "lavfi", "-t", f"{max(info['duration'], 0.1):.3f}",
                    "-i", "anullsrc=r=48000:cl=stereo"]
            ai = f"{idx}:a:0"
            idx += 1
        filt.append(f"[{vi}:v:0]scale={W}:{H}:force_original_aspect_ratio=decrease,"
                    f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p[v{i}]")
        filt.append(f"[{ai}]aresample=48000,aformat=channel_layouts=stereo[a{i}]")
        pairs.append(f"[v{i}][a{i}]")
    filt.append("".join(pairs) + f"concat=n={len(infos)}:v=1:a=1[v][a]")
    cmd += ["-filter_complex", ";".join(filt), "-map", "[v]", "-map", "[a]"]
    cmd += gpu_args(gpu, 21) + ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]
    return cmd + PROGRESS_ARGS + [dst]


ROTATIONS = [
    ("r90", "Girar 90° a la derecha", "transpose=1"),
    ("l90", "Girar 90° a la izquierda", "transpose=2"),
    ("180", "Girar 180°", "hflip,vflip"),
    ("hflip", "Voltear horizontal (espejo)", "hflip"),
    ("vflip", "Voltear vertical", "vflip"),
]


def build_rotate_cmd(src, dst, key, gpu=None):
    vf = dict((k, f) for k, _, f in ROTATIONS)[key]
    return ([tool("ffmpeg"), "-hide_banner", "-y", "-i", src, "-map", "0:v:0", "-map", "0:a:0?",
             "-vf", vf] + gpu_args(gpu, 20) +
            ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"] + PROGRESS_ARGS + [dst])


def atempo_chain(s):
    parts = []
    while s > 2.0:
        parts.append("atempo=2.0")
        s /= 2.0
    while s < 0.5:
        parts.append("atempo=0.5")
        s /= 0.5
    parts.append(f"atempo={s:.4f}")
    return ",".join(parts)


def build_speed_cmd(src, dst, speed, has_audio, gpu=None):
    cmd = [tool("ffmpeg"), "-hide_banner", "-y", "-i", src]
    if has_audio:
        cmd += ["-filter_complex", f"[0:v:0]setpts=PTS/{speed}[v];[0:a:0]{atempo_chain(speed)}[a]",
                "-map", "[v]", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v:0", "-vf", f"setpts=PTS/{speed}", "-an"]
    cmd += gpu_args(gpu, 20) + ["-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]
    return cmd + PROGRESS_ARGS + [dst]


def build_mute_cmd(src, dst):
    ext = os.path.splitext(dst)[1][1:].lower()
    return ([tool("ffmpeg"), "-hide_banner", "-y", "-i", src, "-map", "0:v", "-c", "copy", "-an"]
            + faststart(ext) + PROGRESS_ARGS + [dst])


_FF_NOISE = ("frame=", "fps=", "bitrate=", "total_size=", "out_time", "dup_frames=",
             "drop_frames=", "speed=", "progress=", "stream_", "avg_")


def run_ffmpeg(cmd, duration, on_progress, holder, cwd=None):
    """Ejecuta ffmpeg leyendo -progress. Devuelve (código, últimas líneas)."""
    try:
        p = popen_lines(cmd, cwd)
    except OSError as e:
        return -1, [f"No se pudo ejecutar ffmpeg: {e}"]
    holder["proc"] = p
    tail = []
    for raw in p.stdout:
        line = raw.decode("utf-8", "replace").strip()
        if not line:
            continue
        if line.startswith(("out_time_us=", "out_time_ms=")):
            try:
                us = int(line.split("=", 1)[1])
                if duration and duration > 0:
                    on_progress(max(0.0, min(99.5, us / 1e6 / duration * 100)))
            except ValueError:
                pass
        elif not line.startswith(_FF_NOISE):
            tail.append(line)
            tail = tail[-30:]
    rc = p.wait()
    holder["proc"] = None
    return rc, tail


# ════════════════════════════════════════════════════════════════════
#  Formatos de conversión (presets)
# ════════════════════════════════════════════════════════════════════
def _p(pid, ptype, name, detail, **kw):
    d = {"id": pid, "type": ptype, "name": name, "detail": detail}
    d.update(kw)
    return d


VIDEO_CONTAINERS = [("mp4", "MP4"), ("mkv", "MKV"), ("mov", "MOV"), ("avi", "AVI"),
                    ("webm", "WEBM"), ("wmv", "WMV"), ("m4v", "M4V")]
VIDEO_QUALITIES = [
    ("copy", "Igual al original", "Sin recodificar · rápido"),
    ("orig", "Misma resolución", "Recodificado"),
    ("2160", "4K Ultra HD", "3840x2160"),
    ("1440", "2K QHD", "2560x1440"),
    ("1080", "Full HD 1080p", "1920x1080"),
    ("720", "HD 720p", "1280x720"),
    ("480", "SD 480p", "854x480"),
    ("360", "360p", "640x360"),
]
AUDIO_FORMATS = [
    ("mp3", "MP3", [320, 256, 192, 128]),
    ("aac", "M4A", [256, 192, 128]),
    ("wav", "WAV", [0]),
    ("flac", "FLAC", [0]),
    ("ogg", "OGG", [192, 128]),
    ("opus", "OPUS", [160, 96]),
    ("wma", "WMA", [192, 128]),
]

PRESETS = {}
for _c, _cn in VIDEO_CONTAINERS:
    for _q, _qn, _qd in VIDEO_QUALITIES:
        PRESETS[f"v:{_c}:{_q}"] = _p(f"v:{_c}:{_q}", "video", _cn, _qn, res=_qd,
                                     container=_c, quality=_q, crf=21)
for _c, _cn, _bits in AUDIO_FORMATS:
    for _b in _bits:
        if _c == "wav":
            _d = "Sin compresión"
        elif _c == "flac":
            _d = "Sin pérdida"
        else:
            _d = ("Alta calidad" if _b >= 256 else "Calidad media" if _b >= 160 else "Liviano")
        PRESETS[f"a:{_c}:{_b}"] = _p(f"a:{_c}:{_b}", "audio", _cn, _d,
                                     res=f"{_b} kbps" if _b else "", codec=_c, bitrate=_b)

DEVICE_PRESETS = [
    _p("d:iphone", "video", "iPhone", "MP4 · H.264 · 1080p", container="mp4", quality="1080", crf=21),
    _p("d:ipad", "video", "iPad", "MP4 · H.264 · 1080p", container="mp4", quality="1080", crf=21),
    _p("d:android", "video", "Android", "MP4 · H.264 · 1080p", container="mp4", quality="1080", crf=21),
    _p("d:android720", "video", "Android (liviano)", "MP4 · H.264 · 720p", container="mp4", quality="720", crf=23),
    _p("d:tv", "video", "Smart TV", "MP4 · H.264 · hasta 4K", container="mp4", quality="2160", crf=20),
    _p("d:consola", "video", "PlayStation / Xbox", "MP4 · H.264 · 1080p", container="mp4", quality="1080", crf=21),
]
WEB_PRESETS = [
    _p("w:youtube", "video", "YouTube", "MP4 · 1080p · alta calidad", container="mp4", quality="1080", crf=18),
    _p("w:facebook", "video", "Facebook", "MP4 · 720p", container="mp4", quality="720", crf=22),
    _p("w:instagram", "video", "Instagram", "MP4 · 1080p", container="mp4", quality="1080", crf=21),
    _p("w:tiktok", "video", "TikTok", "MP4 · 1080p", container="mp4", quality="1080", crf=21),
    _p("w:whatsapp", "video", "WhatsApp", "MP4 · 480p · pesa poco", container="mp4", quality="480", crf=28),
    _p("w:gif", "gif", "GIF animado", "480 px · 12 fps", width=480, fps=12),
]
for _pr in DEVICE_PRESETS + WEB_PRESETS:
    PRESETS[_pr["id"]] = _pr

DEFAULT_PRESET = "a:mp3:320"


def preset_ext(p):
    if p["type"] == "audio":
        return AUDIO_CODECS[p["codec"]][0]
    if p["type"] == "gif":
        return "gif"
    return p["container"]


def preset_detail(p):
    extra = p.get("res") or ""
    if p["type"] == "audio" and extra:
        return f"{p['detail']} · {extra}"
    return p["detail"]


def estimate_size(p, info):
    if not info or not info.get("duration"):
        return None
    d = info["duration"]
    if p["type"] == "audio":
        kbps = {"wav": 1411, "flac": 850}.get(p["codec"], p.get("bitrate") or 192)
        return kbps * 1000 / 8 * d
    if p["type"] == "video" and p.get("quality") == "copy":
        return info.get("size")
    return None


# ════════════════════════════════════════════════════════════════════
#  yt-dlp
# ════════════════════════════════════════════════════════════════════
NO_COOKIES = ["--no-cookies", "--no-cookies-from-browser"]


def firefox_installed():
    base = os.environ.get("APPDATA") or os.path.expanduser("~/.mozilla")
    return any(os.path.isdir(os.path.join(base, *parts)) for parts in
               (("Mozilla", "Firefox", "Profiles"), ("firefox",)))


def cookie_args(cfg):
    """Cookies según Ajustes. Funciona en PCs sin Firefox (en ese caso no usa cookies)."""
    mode = cfg.get("cookies") or "auto"
    if mode == "archivo":
        f = cfg.get("cookies_file") or ""
        return ["--cookies", f] if os.path.isfile(f) else []
    if mode == "auto":
        return ["--cookies-from-browser", "firefox"] if firefox_installed() else []
    if mode == "firefox" and not firefox_installed():
        return []
    if mode != "ninguno":
        return ["--cookies-from-browser", mode]
    return []


def ytdlp_base(cfg, playlist=None):
    cmd = ytdlp_cmd() + ["--newline", "--color", "never",
           "--remote-components", "ejs:github"]
    cmd += cookie_args(cfg)
    if playlist is True:
        cmd.append("--yes-playlist")
    elif playlist is False or cfg.get("playlist_mode") == "video":
        cmd.append("--no-playlist")
    return cmd


def is_youtube(url):
    host = urllib.parse.urlsplit(url).netloc.lower()
    return host.endswith(("youtube.com", "youtu.be", "youtube-nocookie.com"))


def source_candidates(url, extra=None, cfg=None):
    """Formas de pedir el mismo video, en orden. OK.ru tiene caminos alternativos (embed, referer).
    Si se usan cookies, el último intento es sin ellas (por si las cookies fallan en esa PC)."""
    cands = [(url, list(extra or []))]
    if not extra and cfg is not None and cookie_args(cfg) and \
            not re.search(r"(?:ok\.ru|odnoklassniki\.ru)/", url):
        cands.append((url, list(NO_COOKIES)))
    m = re.search(r"(?:ok\.ru|odnoklassniki\.ru)/(?:video|videoembed|live)/(\d+)", url)
    if m and not extra:
        alt = f"https://ok.ru/videoembed/{m.group(1)}"
        cands.append((alt, ["--referer", "https://ok.ru/"]))
        # Sin cookies (a veces las del navegador estorban)
        cands.append((url, list(NO_COOKIES)))
        cands.append((alt, ["--referer", "https://ok.ru/"] + NO_COOKIES))
        cands.append((url, ["--referer", "https://ok.ru/", "--add-headers", "Accept-Language:ru-RU,ru;q=0.9"]))
    return cands


def tv_order(url, used_tv=None):
    if not is_youtube(url):
        return [False]
    return [True, False] if used_tv is not False else [False, True]


def analyze_url(url, cfg, holder):
    """Pide la información del enlace a yt-dlp. Devuelve (info, tv, url_usada, args_extra)."""
    last_err = "No se pudo analizar el enlace."
    attempts = [(u, ex, tv) for u, ex in source_candidates(url, cfg=cfg) for tv in tv_order(u)]
    for u, extra, tv in attempts:
        cmd = ytdlp_base(cfg) + ["-J", "--flat-playlist"] + (TV_ARGS if tv else []) + extra + [u]
        try:
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 stdin=subprocess.DEVNULL, env=utf8_env(), creationflags=NO_WINDOW)
        except OSError as e:
            raise RuntimeError(f"No se pudo ejecutar yt-dlp: {e}")
        holder["proc"] = p
        out, err = p.communicate()
        holder["proc"] = None
        if holder.get("cancel"):
            raise Cancelled()
        err_txt = err.decode("utf-8", "replace")
        if "No module named yt_dlp" in err_txt:
            raise RuntimeError('yt-dlp no está instalado para este Python.\n'
                               'Instálalo con:  pip install -U --pre "yt-dlp[default]"')
        if p.returncode == 0:
            try:
                return json.loads(out.decode("utf-8", "replace")), tv, u, extra
            except ValueError:
                last_err = "yt-dlp devolvió una respuesta que no se pudo leer."
        else:
            last_err = last_errors(err_txt.splitlines())
    raise RuntimeError(last_err)


def _fsize(f, dur):
    s = f.get("filesize") or f.get("filesize_approx")
    if not s and f.get("tbr") and dur:
        s = f["tbr"] * 1000 / 8 * dur
    return s or 0


# El MP4 lleva audio AAC (compatible con editores y celulares). En vez de usar el AAC de 128 kbps
# de YouTube, se toma el MEJOR audio (normalmente Opus) y se convierte a AAC 256 kbps, sin pérdida audible.
MP4_AUDIO = ["--ppa", "Merger+ffmpeg_o:-c:a aac -b:a 256k"]


def best_audio(formats):
    """El mejor audio, como lo elegiría yt-dlp (Premium > normal, sin DRC, mayor bitrate)."""
    audios = [f for f in formats if f.get("vcodec") == "none" and f.get("acodec") not in (None, "none")]
    return max(audios, key=lambda f: (f.get("source_preference") or 0, f.get("quality") or 0,
                                      f.get("abr") or f.get("tbr") or 0), default=None)


def build_video_options(info):
    """Lista de opciones de video (de mayor a menor resolución), como en MiniTool."""
    formats = info.get("formats") or []
    dur = info.get("duration") or 0
    audios = [f for f in formats if f.get("vcodec") == "none"
              and f.get("acodec") not in (None, "none")]

    def best(lst):
        return max(lst, key=lambda f: (f.get("abr") or f.get("tbr") or 0), default=None)

    a_any = best_audio(formats) or best(audios)
    a_webm = best_audio([a for a in audios if a.get("ext") == "webm"]) or a_any

    groups = {}
    for f in formats:
        if f.get("vcodec") in (None, "none") or not f.get("height"):
            continue
        ext = f.get("ext")
        if ext not in ("mp4", "webm"):
            continue
        key = (f["height"], ext)
        h264 = ext == "mp4" and str(f.get("vcodec", "")).startswith(("avc", "h264"))
        score = (not str(f.get("protocol", "")).startswith("m3u8"), h264, f.get("tbr") or 0, f.get("fps") or 0)
        if key not in groups or score > groups[key][0]:
            groups[key] = (score, f)

    opts = []
    for (h, ext), (_, f) in sorted(groups.items(), key=lambda kv: (-kv[0][0], kv[0][1] != "mp4")):
        progressive = f.get("acodec") not in (None, "none")
        if progressive:
            sel, size, merge = f["format_id"], _fsize(f, dur), ext
        else:
            a = a_any if ext == "mp4" else a_webm
            if ext == "mp4":
                sel = f"{f['format_id']}+ba/{f['format_id']}"
                merge = "mp4"
            else:
                sel = f"{f['format_id']}+ba[ext=webm]/{f['format_id']}+ba/{f['format_id']}"
                merge = "webm" if a and a.get("ext") == "webm" else "mkv"
            size = _fsize(f, dur) + (_fsize(a, dur) if a else 0)
        fps = f.get("fps")
        res = f"{f.get('width') or '?'}x{h}" + (f" {int(fps)}fps" if fps and fps > 30 else "")
        opts.append({
            "key": f"v{len(opts)}", "kind": "video", "name": merge, "res": res,
            "codec": short_codec(f.get("vcodec")), "size": size, "height": h,
            "args": ["-f", sel, "--merge-output-format", merge] + (MP4_AUDIO if merge == "mp4" else []),
            "label": f"Video {merge.upper()} · {h}p",
        })
    return opts


def best_video_options(info, video_opts):
    top = video_opts[0] if video_opts else None
    res = top["res"] if top else "Automática"
    size = max((o["size"] for o in video_opts), default=0)
    return [
        {"key": "best_mkv", "kind": "video", "name": "Máxima calidad (MKV)", "res": res,
         "codec": "Auto", "size": size,
         "args": ["-f", "bv*+ba/b", "--merge-output-format", "mkv"], "label": "Máxima calidad · MKV"},
        {"key": "best_mp4", "kind": "video", "name": "Máxima calidad (MP4)", "res": res,
         "codec": "Auto", "size": 0,
         "args": ["-f", "bv*+ba/b", "-S", "res,vcodec:h264,vext:mp4", "--merge-output-format", "mp4"] + MP4_AUDIO,
         "label": "Máxima calidad · MP4"},
    ]


AUDIO_DL = [
    ("orig", "original", "Igual a YouTube · sin conversión", ["-f", "ba/b", "-x"], "orig"),
    ("mp3_320", "mp3", "320 kbps", ["-f", "ba/b", "-x", "--audio-format", "mp3", "--audio-quality", "320K",
                                    "--embed-thumbnail"], 320),
    ("mp3_256", "mp3", "256 kbps", ["-f", "ba/b", "-x", "--audio-format", "mp3", "--audio-quality", "256K",
                                    "--embed-thumbnail"], 256),
    ("mp3_128", "mp3", "128 kbps", ["-f", "ba/b", "-x", "--audio-format", "mp3", "--audio-quality", "128K",
                                    "--embed-thumbnail"], 128),
    ("m4a", "m4a", "AAC 256 kbps · compatible", ["-f", "ba/b", "-x", "--audio-format", "m4a",
                                                 "--audio-quality", "256K", "--embed-thumbnail"], 256),
    ("wav", "wav", "Sin compresión", ["-f", "ba/b", "-x", "--audio-format", "wav"], 1411),
    ("flac", "flac", "Sin pérdida", ["-f", "ba/b", "-x", "--audio-format", "flac"], 850),
]


def build_audio_options(info=None):
    dur = (info or {}).get("duration") or 0
    formats = (info or {}).get("formats") or []
    opts = []
    for key, name, quality, args, rate in AUDIO_DL:
        size = 0
        if isinstance(rate, int) and dur:
            size = rate * 1000 / 8 * dur
        elif rate == "orig":
            b = best_audio(formats)
            size = _fsize(b, dur) if b else 0
            if b:
                codec = (b.get("acodec") or "").split(".")[0].replace("mp4a", "aac").upper()
                kb = int(b.get("abr") or b.get("tbr") or 0)
                quality = f"{codec} {kb} kbps · igual a YouTube" if kb else quality
        if key == "orig":
            name = "Original (máxima calidad)"
        opts.append({"key": key, "kind": "audio", "name": name, "res": quality, "codec": "",
                     "size": size, "args": list(args), "label": f"Audio {name.upper()} · {quality}"})
    return opts


def generic_video_options():
    opts = [
        {"key": "best_mkv", "kind": "video", "name": "Máxima calidad", "res": "MKV · recomendado",
         "args": ["-f", "bv*+ba/b", "--merge-output-format", "mkv"], "label": "Máxima calidad · MKV"},
        {"key": "best_mp4", "kind": "video", "name": "Máxima calidad", "res": "MP4 · más compatible",
         "args": ["-f", "bv*+ba/b", "-S", "res,vcodec:h264,vext:mp4", "--merge-output-format", "mp4"] + MP4_AUDIO,
         "label": "Máxima calidad · MP4"},
    ]
    for h in (1080, 720, 480, 360):
        opts.append({"key": f"h{h}", "kind": "video", "name": f"{h}p", "res": "MP4",
                     "args": ["-f", "bv*+ba/b", "-S", f"res:{h},vcodec:h264,vext:mp4", "--merge-output-format", "mp4"] + MP4_AUDIO,
                     "label": f"Video MP4 · {h}p"})
    return opts


def subtitle_choices(info):
    """[(texto, (idioma, automático))]"""
    out = [("Ninguno", None)]
    for lang, lst in sorted((info.get("subtitles") or {}).items()):
        if lang == "live_chat":
            continue
        name = (lst[0].get("name") if lst else "") or lang
        out.append((f"{name} ({lang})", (lang, False)))
    auto = info.get("automatic_captions") or {}
    for lang, lst in sorted(auto.items()):
        if lang.endswith("-orig") or lang == info.get("language"):
            name = (lst[0].get("name") if lst else "") or lang
            out.append((f"{name} ({lang}) · automático", (lang, True)))
    return out


def build_download_cmd(cfg, item, tv, info_json=None):
    """info_json: análisis ya hecho (se reutiliza para no volver a analizar el enlace)."""
    cmd = ytdlp_base(cfg, item.playlist) + ["--progress-template", PROG_TMPL,
                                            "--embed-metadata", "--no-mtime",
                                            "--concurrent-fragments", "4"]
    if tv:
        cmd += TV_ARGS
    cmd += item.choice["args"]
    cmd += item.extra
    if item.sub:
        lang, auto = item.sub
        cmd += ["--write-auto-subs" if auto else "--write-subs", "--sub-langs", lang]
        cmd += ["--embed-subs"] if item.choice["kind"] == "video" else ["--convert-subs", "srt"]
    d = getattr(item, "dir", None) or cfg.get("download_dir") or HOME_DL
    # Los títulos de Facebook/Instagram/TikTok son el texto completo de la publicación:
    # se recortan para que Windows acepte el nombre del archivo (límite de 255 caracteres).
    if item.playlist:
        tmpl = os.path.join(d, "%(playlist_title).60B", "%(playlist_index)03d - %(title).90B [%(id)s].%(ext)s")
    else:
        tmpl = os.path.join(d, "%(title).110B [%(id)s].%(ext)s")
    cmd += ["--trim-filenames", "180", "--replace-in-metadata", "title", r"[\r\n\t]+", " ", "-o", tmpl]
    return cmd + (["--load-info-json", info_json] if info_json else [item.url])


def title_from_path(path):
    stem = os.path.splitext(os.path.basename(path))[0]
    stem = re.sub(r"\.f[\w-]+$", "", stem)
    stem = re.sub(r"\s\[[^\]]+\]$", "", stem)
    return stem


# ════════════════════════════════════════════════════════════════════
#  Widgets
# ════════════════════════════════════════════════════════════════════
class FlatButton(tk.Label):
    @staticmethod
    def styles():
        return {
            "primary": (C_ACCENT, "white", C_ACCENT_D, None),
            "secondary": (C_BTN, C_TEXT, C_HOVER, C_BORDER),
            "outline": (C_BTN, C_ACCENT, C_ACCENT_L, C_ACCENT),
            "ghost": (None, C_MUTED, C_GHOST_HOVER, None),
        }

    def __init__(self, master, text, command=None, kind="secondary", size=10, bold=False,
                 padx=14, pady=6, **kw):
        bg, fg, hover, border = self.styles()[kind]
        if bg is None:
            bg = master.cget("bg")
        super().__init__(master, text=text, bg=bg, fg=fg, cursor="hand2", padx=padx, pady=pady,
                         font=(FONT_SB if bold else FONT, fs(size)), **kw)
        if border:
            self.configure(highlightthickness=1, highlightbackground=border, highlightcolor=border)
        self._bg, self._fg, self._hover = bg, fg, hover
        self.command = command
        self.enabled = True
        self.bind("<Enter>", lambda e: self.enabled and self.configure(bg=self._hover))
        self.bind("<Leave>", lambda e: self.configure(bg=self._bg))
        self.bind("<Button-1>", self._click)

    def _click(self, _e=None):
        if self.enabled and self.command:
            self.command()

    def set_enabled(self, enabled):
        self.enabled = enabled
        self.configure(fg=self._fg if enabled else C_DISABLED, cursor="hand2" if enabled else "arrow")


class Segmented(tk.Frame):
    def __init__(self, master, options, command):
        super().__init__(master, bg=C_SEG, padx=3, pady=3)
        self.command = command
        self.labels = []
        for i, txt in enumerate(options):
            lb = tk.Label(self, text=txt, font=(FONT_SB, fs(10)), padx=26, pady=5, cursor="hand2")
            lb.pack(side="left")
            lb.bind("<Button-1>", lambda e, i=i: self.select(i, True))
            self.labels.append(lb)
        self.select(0)

    def select(self, idx, fire=False):
        self.index = idx
        for i, lb in enumerate(self.labels):
            lb.configure(bg=C_SEG_SEL if i == idx else C_SEG, fg=C_TEXT if i == idx else C_MUTED)
        if fire and self.command:
            self.command(idx)


class Toggle(tk.Canvas):
    def __init__(self, master, value, command=None):
        super().__init__(master, width=42, height=22, bg=master.cget("bg"),
                         highlightthickness=0, cursor="hand2")
        self.value = bool(value)
        self.command = command
        self.bind("<Button-1>", self.flip)
        self.draw()

    def draw(self):
        self.delete("all")
        col = C_BLUE if self.value else C_TOGGLE_OFF
        self.create_oval(1, 1, 21, 21, fill=col, outline=col)
        self.create_oval(21, 1, 41, 21, fill=col, outline=col)
        self.create_rectangle(11, 1, 31, 21, fill=col, outline=col)
        x = 31 if self.value else 11
        self.create_oval(x - 8, 3, x + 8, 19, fill="white", outline="white")

    def flip(self, _e=None):
        self.value = not self.value
        self.draw()
        if self.command:
            self.command(self.value)


class ScrollFrame(tk.Frame):
    registry = {}

    def __init__(self, master, bg=None):
        bg = bg or C_BG
        super().__init__(master, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.sb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self.win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.win, width=e.width))
        self.canvas.configure(yscrollcommand=self.sb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.sb.pack(side="right", fill="y")
        ScrollFrame.registry[str(self.canvas)] = self

    def scroll(self, delta):
        if self.inner.winfo_height() > self.canvas.winfo_height():
            self.canvas.yview_scroll(int(-delta / 120) or (-1 if delta > 0 else 1), "units")

    def clear(self):
        for w in self.inner.winfo_children():
            w.destroy()
        self.canvas.yview_moveto(0)


def hsep(master, color=None):
    return tk.Frame(master, bg=color or C_BORDER, height=1)


def bind_tree(widget, event, fn):
    widget.bind(event, fn)
    for ch in widget.winfo_children():
        bind_tree(ch, event, fn)


# ════════════════════════════════════════════════════════════════════
#  Diálogos base
# ════════════════════════════════════════════════════════════════════
class BaseDialog(tk.Toplevel):
    def __init__(self, app, title, w, h, resizable=False):
        super().__init__(app.root)
        self.app = app
        self.withdraw()
        self.title(title)
        self.configure(bg=C_CARD)
        self.transient(app.root)
        self.resizable(resizable, resizable)
        grow = 1 + 0.07 * FONT_DELTA
        w, h = app.px(int(w * grow)), app.px(int(h * grow))
        app.root.update_idletasks()
        x = app.root.winfo_rootx() + max(0, (app.root.winfo_width() - w) // 2)
        y = app.root.winfo_rooty() + max(0, (app.root.winfo_height() - h) // 2 - 20)
        self.geometry(f"{w}x{h}+{x}+{y}")

        head = tk.Frame(self, bg=C_CARD)
        head.pack(side="top", fill="x", padx=20, pady=(14, 6))
        self.lbl_head = tk.Label(head, text=title, font=(FONT_SB, fs(12)), bg=C_CARD, fg=C_TEXT, anchor="w")
        self.lbl_head.pack(side="left", fill="x", expand=True)
        FlatButton(head, "✕", self.close, kind="ghost", size=12, padx=8, pady=0).pack(side="right")

        self.footer = tk.Frame(self, bg=C_FOOT)
        self.footer.pack(side="bottom", fill="x")
        hsep(self).pack(side="bottom", fill="x")
        self.body = tk.Frame(self, bg=C_CARD)
        self.body.pack(side="top", fill="both", expand=True, padx=20, pady=(0, 12))

        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())
        self.deiconify()
        dark_titlebar(self, app.theme == "oscuro")
        self.after(10, self._grab)

    def _grab(self):
        try:
            self.grab_set()
            self.focus_force()
        except tk.TclError:
            pass

    def on_close(self):
        pass

    def close(self):
        self.on_close()
        try:
            self.grab_release()
            self.destroy()
        except tk.TclError:
            pass

    def alive(self):
        try:
            return bool(self.winfo_exists())
        except tk.TclError:
            return False

    def clear(self, frame):
        for w in frame.winfo_children():
            w.destroy()


def error_box(parent, app, msg, height=4):
    """Recuadro con el error completo (seleccionable) + consejo + botón Copiar."""
    box = tk.Frame(parent, bg=C_CARD)
    tk.Label(box, text="Consejo: " + error_hint(msg), font=(FONT_SB, fs(9)),
             bg=C_CARD, fg=C_TEXT, justify="left", anchor="w", wraplength=app.px(560)).pack(fill="x", pady=(0, 4))
    row = tk.Frame(box, bg=C_CARD)
    row.pack(fill="both", expand=True)
    txt = tk.Text(row, height=height, font=("Consolas", fs(9)), wrap="word", relief="flat", bg=C_ERRBG,
                  fg=C_ERR, padx=8, pady=6, highlightthickness=0)
    sb = ttk.Scrollbar(row, orient="vertical", command=txt.yview)
    txt.configure(yscrollcommand=sb.set)
    sb.pack(side="right", fill="y")
    txt.pack(side="left", fill="both", expand=True)
    txt.insert("1.0", msg)
    txt.configure(state="disabled")

    def copy():
        app.root.clipboard_clear()
        app.root.clipboard_append(msg)
        btn.configure(text="✔ Copiado")
    btn = FlatButton(box, "Copiar error", copy, kind="ghost", size=9, padx=8, pady=2)
    btn.pack(anchor="e", pady=(3, 0))
    return box


class ErrorDialog(BaseDialog):
    def __init__(self, app, title, msg):
        super().__init__(app, title, 640, 380, resizable=True)
        error_box(self.body, app, msg, height=10).pack(fill="both", expand=True, pady=(4, 0))
        FlatButton(self.footer, "Cerrar", self.close, padx=22, pady=7).pack(side="right", padx=20, pady=12)


class OptionTable(tk.Frame):
    """Tabla de opciones con radio buttons y columnas alineadas."""

    def __init__(self, master, var, widths):
        super().__init__(master, bg=C_CARD)
        self.var = var
        self.rows = {}
        self.r = 0
        for i, wdt in enumerate(widths):
            self.grid_columnconfigure(i, minsize=wdt, weight=1 if i == 0 else 0)
        var.trace_add("write", lambda *a: self._recolor())

    def header(self, icon, title, cols):
        tk.Label(self, text=f"{icon}  {title}", font=(FONT_SB, fs(10)), bg=C_CARD, fg=C_TEXT,
                 anchor="w").grid(row=self.r, column=0, sticky="w", padx=10, pady=(12, 4))
        for i, c in enumerate(cols, 1):
            tk.Label(self, text=c, font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w").grid(
                row=self.r, column=i, sticky="w", padx=6, pady=(12, 4))
        self.r += 1

    def add(self, key, cells):
        widgets = []
        rb = tk.Radiobutton(self, text="  " + cells[0], variable=self.var, value=key, bg=C_CARD,
                            activebackground=C_ACCENT_L, selectcolor=C_INPUT, font=(FONT_SB, fs(10)),
                            fg=C_TEXT, anchor="w", cursor="hand2", bd=0, highlightthickness=0)
        rb.grid(row=self.r, column=0, sticky="ew", padx=(10, 0), ipady=5)
        widgets.append(rb)
        for i, c in enumerate(cells[1:], 1):
            lb = tk.Label(self, text=c, font=(FONT, fs(10)), bg=C_CARD, fg=C_TEXT, anchor="w", cursor="hand2")
            lb.grid(row=self.r, column=i, sticky="ew", padx=6, ipady=5)
            lb.bind("<Button-1>", lambda e, k=key: self.var.set(k))
            widgets.append(lb)
        self.rows[key] = widgets
        self.r += 1
        self._recolor()

    def _recolor(self):
        sel = self.var.get()
        for k, ws in self.rows.items():
            bg = C_ACCENT_L if k == sel else C_CARD
            for w in ws:
                w.configure(bg=bg)


# ════════════════════════════════════════════════════════════════════
#  DESCARGAR VIDEO
# ════════════════════════════════════════════════════════════════════
class DLItem:
    def __init__(self, url, choice, title=None, sub=None, playlist=None, used_tv=None, extra=None, info=None):
        self.url = url
        self.info_json = None
        if info and info.get("formats"):
            try:
                fd, self.info_json = tempfile.mkstemp(suffix=".info.json", prefix="yaku_")
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    json.dump(info, f)
            except (OSError, TypeError, ValueError):
                self.info_json = None
        self.extra = list(extra or [])
        self.choice = choice
        self.title = title or url
        self.title_known = bool(title)
        self.sub = sub
        self.playlist = playlist
        self.used_tv = used_tv
        self.state = "queued"
        self.status = "En cola"
        self.percent = 0.0
        self.speed = self.eta = self.total = ""
        self.part = 0
        self.pl_pos = ""
        self.filepath = None
        self.tail = []
        self.error = ""
        self.cancel = False
        self.holder = {}
        self.card = None
        self.last_ui = 0.0


class PasteDialog(BaseDialog):
    def __init__(self, app, page):
        super().__init__(app, "Pegar URL", 660, 470, resizable=True)
        self.page = page
        self.holder = {}
        self.saved = ""
        clip = ""
        try:
            clip = app.root.clipboard_get().strip()
        except tk.TclError:
            pass
        if re.match(r"https?://", clip):
            self.saved = clip
        self.show_edit()

    def show_edit(self, error=None):
        self.clear(self.body)
        self.clear(self.footer)
        top = tk.Frame(self.body, bg=C_CARD)
        top.pack(fill="x", pady=(4, 6))
        tk.Label(top, text="Escribe o pega uno o varios enlaces (uno por línea)", font=(FONT, fs(10)),
                 bg=C_CARD, fg=C_TEXT).pack(side="left")
        tk.Label(top, text="YouTube · Facebook · Instagram · TikTok · X", font=(FONT, fs(9)),
                 bg=C_CARD, fg=C_MUTED).pack(side="right")
        self.txt = tk.Text(self.body, height=5 if error else 7, font=(FONT, fs(11)), relief="flat", wrap="word",
                           highlightthickness=1, highlightbackground=C_INPUT_BORDER, highlightcolor=C_ACCENT,
                           padx=10, pady=8, fg=C_TEXT)
        self.txt.pack(fill="both", expand=True)
        if self.saved:
            self.txt.insert("1.0", self.saved)
        if error:
            error_box(self.body, self.app, error).pack(fill="x", pady=(8, 0))
        FlatButton(self.footer, "Descargar", self.go, kind="primary", bold=True, padx=26, pady=7).pack(
            side="right", padx=20, pady=12)
        self.txt.focus_set()
        self.txt.bind("<Control-Return>", lambda e: (self.go(), "break")[1])

    def go(self):
        text = self.txt.get("1.0", "end")
        urls = []
        for tok in text.split():
            tok = tok.strip()
            if re.match(r"https?://", tok) and tok not in urls:
                urls.append(tok)
        if not urls:
            self.saved = text.strip()
            self.show_edit("Pega un enlace válido (debe empezar con http:// o https://).")
            return
        if len(urls) > 1:
            self.close()
            GenericDialog(self.app, self.page, urls=urls)
            return
        self.saved = urls[0]
        self.show_analyzing(urls[0])
        threading.Thread(target=self._analyze, args=(urls[0],), daemon=True).start()

    def show_analyzing(self, url):
        self.clear(self.body)
        self.clear(self.footer)
        tk.Label(self.body, text="Analizando el enlace…", font=(FONT_SB, fs(12)), bg=C_CARD,
                 fg=C_TEXT).pack(pady=(40, 6))
        tk.Label(self.body, text=trunc(url, 80), font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED).pack()
        bar = ttk.Progressbar(self.body, mode="indeterminate", style="Red.Horizontal.TProgressbar",
                              length=self.app.px(360))
        bar.pack(pady=18)
        bar.start(12)
        FlatButton(self.footer, "Cancelar", self.close, padx=22, pady=7).pack(side="right", padx=20, pady=12)

    def _analyze(self, url):
        try:
            url = resolve_url(url)
            info, tv, url, extra = analyze_url(url, self.app.cfg, self.holder)
            self.app.ui(self._done, url, info, tv, extra)
        except Cancelled:
            pass
        except Exception as e:  # noqa
            self.app.ui(self._fail, str(e))

    def _done(self, url, info, tv, extra):
        if not self.alive():
            return
        self.close()
        if info.get("_type") in ("playlist", "multi_video"):
            GenericDialog(self.app, self.page, playlist=info, url=url, used_tv=tv, extra=extra)
        else:
            FormatDialog(self.app, self.page, url, info, tv, extra)

    def _fail(self, msg):
        if self.alive():
            self.show_edit(msg)

    def on_close(self):
        self.holder["cancel"] = True
        kill_tree(self.holder.get("proc"))


class _ChoiceDialog(BaseDialog):
    """Base para los diálogos que muestran la lista de formatos."""

    def build_table(self, sections, default_key):
        frame = tk.Frame(self.body, bg=C_CARD, highlightthickness=1, highlightbackground=C_BORDER)
        frame.pack(fill="both", expand=True, pady=(6, 8))
        sf = ScrollFrame(frame, bg=C_CARD)
        sf.pack(fill="both", expand=True)
        self.var = tk.StringVar(value=default_key)
        self.options = {}
        table = OptionTable(sf.inner, self.var, [self.app.px(w) for w in (230, 120, 80, 90)])
        table.pack(fill="x")
        for icon, title, cols, opts in sections:
            if not opts:
                continue
            table.header(icon, title, cols)
            for o in opts:
                self.options[o["key"]] = o
                cells = [o["name"], o.get("res", "")]
                if len(cols) >= 2:
                    cells.append(o.get("codec", ""))
                if len(cols) >= 3:
                    cells.append(("≈ " if o.get("approx") else "") + human_size(o.get("size")))
                table.add(o["key"], cells)

    def folder_row(self):
        row = tk.Frame(self.footer, bg=C_FOOT)
        row.pack(side="left", padx=20, pady=12)
        tk.Label(row, text="Guardar en:", font=(FONT, fs(9)), bg=C_FOOT, fg=C_MUTED).pack(side="left")
        self.lbl_dir = tk.Label(row, text=trunc(self.app.cfg["download_dir"], 38), font=(FONT, fs(9)),
                                bg=C_FOOT, fg=C_TEXT)
        self.lbl_dir.pack(side="left", padx=4)
        FlatButton(row, "Cambiar", self.change_dir, kind="ghost", size=9, padx=6, pady=2).pack(side="left")

    def change_dir(self):
        d = filedialog.askdirectory(parent=self, initialdir=self.app.cfg["download_dir"])
        if d:
            self.app.cfg["download_dir"] = os.path.normpath(d)
            save_cfg(self.app.cfg)
            self.lbl_dir.configure(text=trunc(self.app.cfg["download_dir"], 38))

    def buttons(self, on_ok):
        FlatButton(self.footer, "Cancelar", self.close, padx=20, pady=7).pack(side="right", padx=(6, 20), pady=12)
        FlatButton(self.footer, "Descargar", on_ok, kind="primary", bold=True, padx=24, pady=7).pack(
            side="right", pady=12)


class FormatDialog(_ChoiceDialog):
    def __init__(self, app, page, url, info, used_tv, extra=None):
        super().__init__(app, trunc(url, 70), 700, 640, resizable=True)
        self.page, self.url, self.info, self.used_tv, self.extra = page, url, info, used_tv, extra
        self.lbl_head.configure(font=(FONT_SB, fs(10)))
        title = info.get("title") or url
        tk.Label(self.body, text=title, font=(FONT_SB, fs(13)), bg=C_CARD, fg=C_TEXT, anchor="w",
                 justify="left", wraplength=app.px(640)).pack(fill="x")
        meta = []
        if info.get("duration"):
            meta.append(f"Duración {fmt_dur(info['duration'])}")
        if info.get("uploader") or info.get("channel"):
            meta.append(info.get("channel") or info.get("uploader"))
        tk.Label(self.body, text="   ·   ".join(meta), font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED,
                 anchor="w").pack(fill="x", pady=(2, 0))

        vopts = build_video_options(info)
        best = best_video_options(info, vopts) if vopts or info.get("formats") else []
        aopts = build_audio_options(info)
        for o in aopts:
            o["approx"] = o["key"] in ("mp3_320", "mp3_256", "mp3_128", "wav", "flac")
        self.build_table([
            ("▶", "Descargar video", ["Resolución", "Códec", "Tamaño"], best + vopts),
            ("♪", "Descargar audio", ["Calidad", "", "Tamaño"], aopts),
        ], "best_mkv" if best else "mp3_320")

        subs = subtitle_choices(info)
        self.subs = dict(subs)
        row = tk.Frame(self.body, bg=C_CARD)
        row.pack(fill="x")
        tk.Label(row, text="Descargar subtítulos", font=(FONT, fs(10)), bg=C_CARD, fg=C_TEXT).pack(side="left")
        self.cb_sub = ttk.Combobox(row, values=[s[0] for s in subs], state="readonly", width=36)
        self.cb_sub.current(0)
        self.cb_sub.pack(side="left", padx=10)
        self.folder_row()
        self.buttons(self.ok)

    def ok(self):
        choice = self.options.get(self.var.get())
        if not choice:
            return
        sub = self.subs.get(self.cb_sub.get())
        item = DLItem(self.url, choice, title=self.info.get("title"), sub=sub,
                      playlist=False, used_tv=self.used_tv, extra=self.extra, info=self.info)
        self.close()
        self.page.enqueue([item])


class GenericDialog(_ChoiceDialog):
    """Para listas de reproducción o varios enlaces a la vez."""

    def __init__(self, app, page, urls=None, playlist=None, url=None, used_tv=None, extra=None):
        super().__init__(app, "Elegir formato", 640, 600, resizable=True)
        self.page, self.urls, self.playlist, self.url, self.used_tv = page, urls, playlist, url, used_tv
        self.extra = extra
        if playlist:
            n = playlist.get("playlist_count") or len(playlist.get("entries") or [])
            head = f"Lista: {playlist.get('title') or url}"
            sub = f"{n} videos · se guardarán en una carpeta con el nombre de la lista"
        else:
            head = f"{len(urls)} enlaces"
            sub = "El formato elegido se aplicará a todos."
        tk.Label(self.body, text=head, font=(FONT_SB, fs(13)), bg=C_CARD, fg=C_TEXT, anchor="w",
                 justify="left", wraplength=app.px(590)).pack(fill="x")
        tk.Label(self.body, text=sub, font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w").pack(fill="x")
        self.build_table([
            ("▶", "Descargar video", ["Formato"], generic_video_options()),
            ("♪", "Descargar audio", ["Calidad"], build_audio_options(None)),
        ], "best_mkv")
        self.folder_row()
        self.buttons(self.ok)

    def ok(self):
        choice = self.options.get(self.var.get())
        if not choice:
            return
        if self.playlist:
            items = [DLItem(self.url, choice, title=self.playlist.get("title"), playlist=True,
                            used_tv=self.used_tv, extra=self.extra)]
        else:
            items = [DLItem(u, choice) for u in self.urls]
        self.close()
        self.page.enqueue(items)


class DownloadCard(tk.Frame):
    def __init__(self, master, page, item, done=False):
        super().__init__(master, bg=C_CARD, highlightthickness=1, highlightbackground=C_BORDER)
        self.page, self.item, self.done = page, item, done
        audio = item.choice["kind"] == "audio"
        tk.Label(self, text="♪" if audio else "▶", font=(FONT_SB, fs(18)), fg="white",
                 bg=C_PURPLE if audio else C_ACCENT, width=4, height=2).grid(
            row=0, column=0, rowspan=3, padx=14, pady=12, sticky="n")
        self.lbl_title = tk.Label(self, font=(FONT_SB, fs(11)), bg=C_CARD, fg=C_TEXT, anchor="w")
        self.lbl_title.grid(row=0, column=1, sticky="ew", pady=(12, 0))
        self.lbl_info = tk.Label(self, font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w")
        self.lbl_info.grid(row=1, column=1, sticky="ew")
        self.bar = ttk.Progressbar(self, style="Red.Horizontal.TProgressbar", maximum=100)
        self.lbl_stats = tk.Label(self, font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w")
        if not done:
            self.bar.grid(row=2, column=1, sticky="ew", pady=(6, 0))
            self.lbl_stats.grid(row=3, column=1, sticky="ew", pady=(2, 10))
        self.btns = tk.Frame(self, bg=C_CARD)
        self.btns.grid(row=0, column=2, rowspan=4, padx=14)
        self.columnconfigure(1, weight=1)
        self._state = None
        self.refresh()

    def refresh(self):
        it = self.item
        self.lbl_title.configure(text=trunc(it.title, 80))
        color = {"error": C_ERR, "done": C_OK, "cancelled": C_MUTED}.get(it.state, C_MUTED)
        status = it.status + (f" · {it.pl_pos}" if it.pl_pos and it.state == "running" else "")
        self.lbl_info.configure(text=f"{it.choice['label']}   ·   {status}", fg=color)
        if not self.done:
            self.bar["value"] = it.percent
            stats = [s for s in (it.total and f"Tamaño {it.total}", it.speed and f"Velocidad {it.speed}",
                                 it.eta and f"Restante {it.eta}") if s]
            self.lbl_stats.configure(text="   ·   ".join(stats) if it.state == "running" else "")
        if self._state != it.state:
            self._state = it.state
            for w in self.btns.winfo_children():
                w.destroy()
            p = self.page
            if it.state in ("queued", "running"):
                FlatButton(self.btns, "Cancelar", lambda: p.cancel(it), kind="outline").pack(side="left")
            elif it.state in ("error", "cancelled"):
                FlatButton(self.btns, "Reintentar", lambda: p.retry(it), kind="outline").pack(side="left", padx=3)
                if it.state == "error":
                    FlatButton(self.btns, "Ver error", lambda: p.show_error(it)).pack(side="left", padx=3)
                FlatButton(self.btns, "Quitar", lambda: p.remove(it), kind="ghost").pack(side="left", padx=3)
            elif it.state == "done":
                FlatButton(self.btns, "Abrir", lambda: open_path(it.filepath), kind="outline").pack(side="left", padx=3)
                FlatButton(self.btns, "Carpeta", lambda: open_path(
                    it.filepath or p.app.cfg["download_dir"], select=bool(it.filepath))).pack(side="left", padx=3)
                FlatButton(self.btns, "Quitar", lambda: p.remove(it), kind="ghost").pack(side="left", padx=3)


class DownloadPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=C_BG)
        self.app = app
        self.items = []
        self.cv = threading.Condition()
        self.tab = 0

        top = tk.Frame(self, bg=C_BG)
        top.pack(fill="x", padx=24, pady=(18, 10))
        FlatButton(top, "＋  Pegar URL", self.open_paste, bold=True, padx=16, pady=7).pack(side="left")
        FlatButton(top, "▣  Usar desde el celular", app.open_mobile, padx=14, pady=7).pack(side="left", padx=10)
        self.seg = Segmented(top, ["Descargando", "Completados"], self.switch)
        self.seg.pack(side="right")
        hsep(self).pack(fill="x", padx=24)

        self.body = tk.Frame(self, bg=C_BG)
        self.body.pack(fill="both", expand=True, padx=24, pady=12)
        self.sf_active = ScrollFrame(self.body)
        self.sf_done = ScrollFrame(self.body)
        self.empty = self._make_empty()
        self.rebuild()
        threading.Thread(target=self._worker, daemon=True).start()

    def _make_empty(self):
        wrap = tk.Frame(self.body, bg=C_BG)
        card = tk.Frame(wrap, bg=C_CARD, padx=50, pady=30)
        card.place(relx=0.5, rely=0.45, anchor="center")
        tk.Label(card, text="⬇", font=(FONT_SB, fs(40)), bg=C_CARD, fg=C_ACCENT).pack()
        tk.Label(card, text="Paso 1.  Copia el enlace de un video o de una lista.", font=(FONT, fs(11)),
                 bg=C_CARD, fg=C_TEXT, anchor="w").pack(fill="x", pady=(10, 2))
        tk.Label(card, text="Paso 2.  Pulsa «Pegar URL» y elige el formato.", font=(FONT, fs(11)),
                 bg=C_CARD, fg=C_TEXT, anchor="w").pack(fill="x")
        tk.Label(card, text="YouTube · Facebook · Instagram · TikTok · X · y cientos de sitios más",
                 font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED).pack(pady=(10, 14))
        FlatButton(card, "＋  Pegar URL", self.open_paste, kind="primary", bold=True, padx=22, pady=8).pack()
        tk.Label(wrap, text="Para videos privados o con restricción de edad, inicia sesión en Firefox "
                            "o usa un archivo cookies.txt (Ajustes → Descargas).",
                 font=(FONT, fs(9)), bg=C_BG, fg=C_MUTED).place(relx=0.5, rely=0.92, anchor="center")
        return wrap

    def switch(self, idx):
        self.tab = idx
        self.rebuild()

    def open_paste(self):
        PasteDialog(self.app, self)

    def enqueue(self, items):
        with self.cv:
            self.items.extend(items)
            self.cv.notify_all()
        self.seg.select(0)
        self.tab = 0
        self.rebuild()

    def rebuild(self):
        for w in (self.sf_active, self.sf_done, self.empty):
            w.pack_forget()
        active = [i for i in self.items if i.state != "done"]
        done = [i for i in self.items if i.state == "done"]
        if self.tab == 0:
            if not active:
                self.empty.pack(fill="both", expand=True)
                return
            sf, lst, is_done = self.sf_active, active, False
        else:
            sf, lst, is_done = self.sf_done, done, True
        sf.pack(fill="both", expand=True)
        sf.clear()
        if not lst:
            tk.Label(sf.inner, text="Todavía no hay descargas completadas.", font=(FONT, fs(11)),
                     bg=C_BG, fg=C_MUTED).pack(pady=60)
        for it in lst:
            it.card = DownloadCard(sf.inner, self, it, done=is_done)
            it.card.pack(fill="x", pady=5)

    def refresh_item(self, it):
        try:
            if it.card and it.card.winfo_exists():
                it.card.refresh()
        except tk.TclError:
            pass

    # ── acciones ──
    def cancel(self, it):
        it.cancel = True
        if it.state == "queued":
            it.state, it.status = "cancelled", "Cancelado"
            self.rebuild()
        kill_tree(it.holder.get("proc"))

    def retry(self, it):
        with self.cv:
            it.state, it.status, it.cancel, it.percent, it.error = "queued", "En cola", False, 0, ""
            it.tail = []
            self.cv.notify_all()
        self.rebuild()

    def remove(self, it):
        if it in self.items:
            self.items.remove(it)
        self.rebuild()

    def show_error(self, it):
        ErrorDialog(self.app, "Error al descargar", f"{it.url}\n\n{it.error or 'Error desconocido'}")

    # ── hilo de descargas ──
    def _worker(self):
        while True:
            with self.cv:
                it = next((i for i in self.items if i.state == "queued"), None)
                while it is None:
                    self.cv.wait()
                    it = next((i for i in self.items if i.state == "queued"), None)
                it.state, it.status = "running", "Iniciando…"
            self.app.ui(self.rebuild)
            try:
                self._run(it)
            except Exception as e:  # noqa
                it.state, it.status, it.error = "error", "Error", str(e)
            self.app.ui(self.rebuild)
            if it.state == "done":
                self.app.ui(self.app.download_finished, it)

    def _run(self, it):
        if not it.title_known or it.url.find("/share/") >= 0:
            it.url = resolve_url(it.url)
        attempts = [(u, ex, tv, None) for u, ex in source_candidates(it.url, it.extra, self.app.cfg)
                    for tv in tv_order(u, it.used_tv)]
        if it.info_json and os.path.exists(it.info_json):
            attempts.insert(0, (it.url, it.extra, bool(it.used_tv), it.info_json))   # rápido
        for n, (u, extra, tv, ij) in enumerate(attempts):
            it.part, it.percent = 0, 0
            it.url, it.extra = u, extra
            if n:
                it.status = "Reintentando con otro método…"
                self.app.ui(self.refresh_item, it)
            rc = self._exec(it, build_download_cmd(self.app.cfg, it, tv, ij))
            if ij:
                try:
                    os.remove(ij)
                except OSError:
                    pass
                it.info_json = None
            if it.cancel:
                it.state, it.status = "cancelled", "Cancelado"
                return
            if rc == 0:
                it.state, it.status, it.percent = "done", "✔ Completado", 100
                if it.filepath and os.path.exists(it.filepath):
                    it.status += f" · {human_size(os.path.getsize(it.filepath))}"
                return
        it.state, it.status = "error", "✘ Error al descargar"
        it.error = last_errors(it.tail, 8)

    def _exec(self, it, cmd):
        try:
            p = popen_lines(cmd)
        except OSError as e:
            it.tail.append(f"ERROR: no se pudo ejecutar yt-dlp: {e}")
            return -1
        it.holder["proc"] = p
        for raw in p.stdout:
            line = raw.decode("utf-8", "replace").rstrip()
            if not line:
                continue
            if line.startswith("[PROG]"):
                parts = (line[6:].split("|") + [""] * 5)[:5]
                m = re.search(r"([\d.]+)%", parts[0])
                if m:
                    it.percent = float(m.group(1))
                it.speed = parts[1].strip() if "N/A" not in parts[1] else ""
                it.eta = parts[2].strip() if "N/A" not in parts[2] else ""
                tot = parts[3].strip() if "N/A" not in parts[3] else parts[4].strip()
                it.total = "" if "N/A" in tot else tot
                if it.choice["kind"] == "video" and it.part <= 1:
                    it.status = "Descargando video…"
                else:
                    it.status = "Descargando audio…"
                now = time.time()
                if now - it.last_ui > 0.25:
                    it.last_ui = now
                    self.app.ui(self.refresh_item, it)
                continue
            it.tail.append(line)
            it.tail = it.tail[-60:]
            m = re.match(r"\[download\] Destination: (.+)$", line)
            if m:
                it.part += 1
                it.filepath = m.group(1).strip()
                if not it.title_known:
                    it.title = title_from_path(it.filepath)
                    it.title_known = True
            m = re.match(r"\[download\] Downloading item (\d+) of (\d+)", line)
            if m:
                it.pl_pos = f"video {m.group(1)} de {m.group(2)}"
            m = re.match(r'\[Merger\] Merging formats into "(.+)"$', line)
            if m:
                it.filepath = m.group(1)
                it.status = "Uniendo video y audio…"
            m = re.match(r"\[ExtractAudio\] Destination: (.+)$", line)
            if m:
                it.filepath = m.group(1).strip()
                it.status = "Convirtiendo audio…"
            m = re.match(r"\[download\] (.+) has already been downloaded", line)
            if m:
                it.filepath = m.group(1).strip()
                if not it.title_known:
                    it.title, it.title_known = title_from_path(it.filepath), True
            if line.startswith(("[EmbedSubtitle]", "[Metadata]", "[EmbedThumbnail]")):
                it.status = "Finalizando…"
            self.app.ui(self.refresh_item, it)
        rc = p.wait()
        it.holder["proc"] = None
        return rc


# ════════════════════════════════════════════════════════════════════
#  Selector de formatos (Recientes · Video · Audio · Dispositivo · Web)
# ════════════════════════════════════════════════════════════════════
class FormatPicker(BaseDialog):
    TABS = ["Recientes", "Video", "Audio", "Dispositivo", "Web"]

    def __init__(self, app, on_pick, current=None):
        super().__init__(app, "Formato de salida", 680, 470)
        self.on_pick = on_pick
        self.current = current
        self.footer.pack_forget()
        bar = tk.Frame(self.body, bg=C_CARD)
        bar.pack(fill="x")
        self.tab_lbls = []
        for i, t in enumerate(self.TABS):
            col = tk.Frame(bar, bg=C_CARD)
            col.pack(side="left", expand=True, fill="x")
            lb = tk.Label(col, text=t, font=(FONT_SB, fs(10)), bg=C_CARD, cursor="hand2", pady=6)
            lb.pack()
            line = tk.Frame(col, height=2, bg=C_CARD)
            line.pack(fill="x", padx=12)
            lb.bind("<Button-1>", lambda e, i=i: self.show(i))
            self.tab_lbls.append((lb, line))
        hsep(self.body).pack(fill="x")
        self.content = tk.Frame(self.body, bg=C_CARD)
        self.content.pack(fill="both", expand=True, pady=(8, 0))
        start = 0 if app.cfg.get("recent") else 1
        if current and current.get("type") == "audio" and not app.cfg.get("recent"):
            start = 2
        self.show(start)

    def show(self, idx):
        for i, (lb, line) in enumerate(self.tab_lbls):
            lb.configure(fg=C_ACCENT if i == idx else C_MUTED)
            line.configure(bg=C_ACCENT if i == idx else C_CARD)
        self.clear(self.content)
        [self.tab_recent, self.tab_video, self.tab_audio,
         lambda: self.tab_list(DEVICE_PRESETS), lambda: self.tab_list(WEB_PRESETS)][idx]()

    def row(self, parent, p, icon, cols, trash=None):
        r = tk.Frame(parent, bg=C_CARD, cursor="hand2")
        r.pack(fill="x")
        sel = self.current and self.current.get("id") == p["id"]
        bg = C_ACCENT_L if sel else C_CARD
        r.configure(bg=bg)
        tk.Label(r, text=icon, font=(FONT, fs(13)), bg=bg, fg=C_TEXT, width=3).pack(side="left", pady=7)
        widths = (14, 26, 14)
        for i, c in enumerate(cols):
            tk.Label(r, text=c, font=(FONT_SB if i == 0 else FONT, fs(10)), bg=bg, fg=C_TEXT,
                     anchor="w", width=widths[i] if i < 3 else 10).pack(side="left")
        if trash:
            FlatButton(r, "✕", trash, kind="ghost", size=9, padx=8, pady=0).pack(side="right", padx=8)

        def enter(_e):
            if not sel:
                for w in [r] + list(r.winfo_children()):
                    if not isinstance(w, FlatButton):
                        w.configure(bg=C_ROWHOV)

        def leave(_e):
            for w in [r] + list(r.winfo_children()):
                if not isinstance(w, FlatButton):
                    w.configure(bg=bg)
        r.bind("<Enter>", enter)
        r.bind("<Leave>", leave)
        for w in [r] + list(r.winfo_children()):
            if not isinstance(w, FlatButton):
                w.bind("<Button-1>", lambda e, p=p: self.pick(p))

    def pick(self, p):
        rec = [x for x in self.app.cfg.get("recent", []) if x != p["id"]]
        self.app.cfg["recent"] = ([p["id"]] + rec)[:8]
        save_cfg(self.app.cfg)
        cb = self.on_pick
        self.close()
        cb(p)

    @staticmethod
    def icon_for(p):
        return "♪" if p["type"] == "audio" else "▶"

    def tab_recent(self):
        ids = [i for i in self.app.cfg.get("recent", []) if i in PRESETS]
        if not ids:
            tk.Label(self.content, text="Aquí aparecerán los formatos que uses.", font=(FONT, fs(10)),
                     bg=C_CARD, fg=C_MUTED).pack(pady=40)
            return
        for pid in ids:
            p = PRESETS[pid]
            self.row(self.content, p, self.icon_for(p), [p["name"], p["detail"], p.get("res", "")],
                     trash=lambda pid=pid: self._del_recent(pid))

    def _del_recent(self, pid):
        self.app.cfg["recent"] = [x for x in self.app.cfg.get("recent", []) if x != pid]
        save_cfg(self.app.cfg)
        self.show(0)

    def _two_cols(self, left_items, render_right, start_key):
        left = tk.Frame(self.content, bg=C_SOFT, width=self.app.px(150))
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        right = tk.Frame(self.content, bg=C_CARD)
        right.pack(side="left", fill="both", expand=True, padx=(10, 0))
        labels = {}

        def select(key):
            for k, lb in labels.items():
                lb.configure(bg=C_CARD if k == key else C_SOFT, fg=C_ACCENT if k == key else C_TEXT)
            self.clear(right)
            render_right(right, key)
        for key, name in left_items:
            lb = tk.Label(left, text=name, font=(FONT_SB, fs(10)), bg=C_SOFT, fg=C_TEXT, anchor="w",
                          padx=16, pady=7, cursor="hand2")
            lb.pack(fill="x")
            lb.bind("<Button-1>", lambda e, k=key: select(k))
            labels[key] = lb
        select(start_key)

    def tab_video(self):
        cur = self.current.get("container") if self.current and self.current["type"] == "video" else "mp4"
        cur = cur if cur in dict(VIDEO_CONTAINERS) else "mp4"

        def right(frame, cont):
            for q, qn, qd in VIDEO_QUALITIES:
                p = PRESETS[f"v:{cont}:{q}"]
                self.row(frame, p, "▶", [p["name"], qn, qd])
        self._two_cols(VIDEO_CONTAINERS, right, cur)

    def tab_audio(self):
        cur = self.current.get("codec") if self.current and self.current["type"] == "audio" else "mp3"

        def right(frame, codec):
            bits = dict((c, b) for c, _, b in AUDIO_FORMATS)[codec]
            for b in bits:
                p = PRESETS[f"a:{codec}:{b}"]
                self.row(frame, p, "♪", [p["name"], p["detail"], p.get("res", "")])
        self._two_cols([(c, n) for c, n, _ in AUDIO_FORMATS], right, cur or "mp3")

    def tab_list(self, presets):
        for p in presets:
            self.row(self.content, p, self.icon_for(p), [p["name"], p["detail"]])


# ════════════════════════════════════════════════════════════════════
#  CONVERTIR VIDEO
# ════════════════════════════════════════════════════════════════════
MEDIA_TYPES = [("Video y audio", "*.mp4 *.mkv *.mov *.avi *.webm *.wmv *.flv *.m4v *.mpg *.mpeg *.ts *.3gp "
                                 "*.mp3 *.wav *.m4a *.aac *.flac *.ogg *.opus *.wma"),
               ("Todos los archivos", "*.*")]


# ════════════════════════════════════════════════════════════════════
#  SUBTÍTULOS QUEMADOS (se dibujan dentro de la imagen del video)
# ════════════════════════════════════════════════════════════════════
SUB_EXTS = (".srt", ".vtt", ".ass", ".ssa")
BITMAP_SUBS = ("hdmv_pgs_subtitle", "dvd_subtitle", "dvb_subtitle", "xsub")
LANG_NAMES = {"spa": "Español", "es": "Español", "eng": "Inglés", "en": "Inglés", "por": "Portugués",
              "pt": "Portugués", "fra": "Francés", "fre": "Francés", "fr": "Francés", "ita": "Italiano",
              "it": "Italiano", "deu": "Alemán", "ger": "Alemán", "de": "Alemán", "jpn": "Japonés",
              "ja": "Japonés", "kor": "Coreano", "ko": "Coreano", "chi": "Chino", "zho": "Chino",
              "zh": "Chino", "rus": "Ruso", "ru": "Ruso", "ara": "Árabe", "ar": "Árabe"}
SUB_STYLES = [("clasico", "Blanco con borde negro"), ("amarillo", "Amarillo con borde negro"),
              ("caja", "Blanco sobre franja negra")]
SUB_SIZES = [("pequeno", "Pequeño", 16), ("mediano", "Mediano", 20), ("grande", "Grande", 26)]


def lang_name(code):
    base = (code or "").lower().replace("_", "-").split("-")[0]
    return LANG_NAMES.get(base, code or "")


def sidecar_subs(video_path):
    """Archivos de subtítulos junto al video con el mismo nombre (video.srt, video.es.srt…)."""
    folder = os.path.dirname(video_path) or "."
    stem = os.path.splitext(os.path.basename(video_path))[0].lower()
    out = []
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return out
    for f in names:
        low = f.lower()
        if low.endswith(SUB_EXTS) and low.startswith(stem):
            out.append(os.path.join(folder, f))
    return out


def subtitle_options(info):
    """Opciones de subtítulos para un video: pistas internas y archivos .srt/.vtt/.ass al lado."""
    opts = []
    for s in info.get("subs", []):
        name = lang_name(s.get("lang")) or "Sin idioma"
        extra = f" · {s['title']}" if s.get("title") else ""
        kind = " (imagen)" if s["bitmap"] else ""
        opts.append({"kind": "track", "n": s["n"], "bitmap": s["bitmap"], "lang": s.get("lang") or "",
                     "label": f"Pista {s['n'] + 1}: {name}{extra}{kind}"})
    for path in sidecar_subs(info["path"]):
        stem = os.path.splitext(os.path.basename(info["path"]))[0]
        middle = os.path.splitext(os.path.basename(path))[0][len(stem):].strip(". _-")
        opts.append({"kind": "file", "path": path, "lang": middle,
                     "label": f"Archivo: {os.path.basename(path)}"})
    return opts


def auto_subtitle(info):
    """La mejor opción automática: primero español, luego archivos de texto, luego pistas de texto."""
    opts = subtitle_options(info) if info else []
    if not opts:
        return None
    spanish = [o for o in opts if lang_name(o.get("lang")) == "Español" and not o.get("bitmap")]
    text = [o for o in opts if not o.get("bitmap")]
    return (spanish or [o for o in text if o["kind"] == "file"] or text or opts)[0]


def sub_force_style(cfg, portrait=False):
    size = dict((k, v) for k, _, v in SUB_SIZES).get(cfg.get("sub_size", "mediano"), 20)
    margin = 22
    if portrait:            # video vertical (TikTok, Reels, Shorts): letras según el ancho, más arriba
        size, margin = max(9, round(size * 0.68)), 60
    base = f"FontName=Arial,FontSize={size},Bold=1,Alignment=2,MarginV={margin}"
    style = cfg.get("sub_style", "clasico")
    if style == "amarillo":
        return base + ",PrimaryColour=&H0000FFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1"
    if style == "caja":
        return base + ",PrimaryColour=&H00FFFFFF,OutlineColour=&H70000000,BackColour=&H70000000,BorderStyle=3,Outline=4,Shadow=0"
    return base + ",PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1"


def _read_text_any(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "utf-16"):
        try:
            txt = raw.decode(enc)
            if enc == "utf-16" and not raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
                continue
            return txt
        except UnicodeDecodeError:
            pass
    return raw.decode("cp1252", errors="replace")      # archivos .srt antiguos en español


def prepare_subs(choice, src, workdir):
    """Deja los subtítulos listos en la carpeta de trabajo. Devuelve lo que necesita build_convert_cmd."""
    if choice["kind"] == "track" and choice.get("bitmap"):
        return {"kind": "bitmap", "n": choice["n"]}
    target = os.path.join(workdir, "sub.srt")
    if choice["kind"] == "track":
        cmd = [tool("ffmpeg"), "-hide_banner", "-y", "-i", src, "-map", f"0:s:{choice['n']}",
               "-c:s", "srt", target]
    else:
        ext = os.path.splitext(choice["path"])[1].lower() or ".srt"
        tmp_in = os.path.join(workdir, "entrada" + ext)
        with open(tmp_in, "w", encoding="utf-8") as f:
            f.write(_read_text_any(choice["path"]))
        cmd = [tool("ffmpeg"), "-hide_banner", "-y", "-i", tmp_in, "-c:s", "srt", target]
    rc, _, err = run_capture(cmd, timeout=120)
    if rc != 0 or not os.path.exists(target) or os.path.getsize(target) == 0:
        raise RuntimeError(last_errors(err.splitlines(), 3) if err.strip() else "El archivo de subtítulos está vacío.")
    return {"kind": "text", "file": "sub.srt"}


class ConvItem:
    def __init__(self, path, preset):
        self.path = path
        self.preset = preset
        self.info = None
        self.state = "probing"
        self.status = "Leyendo archivo…"
        self.percent = 0.0
        self.out_path = None
        self.error = ""
        self.cancel = False
        self.holder = {}
        self.card = None
        self.last_ui = 0.0
        self.sub = None            # subtítulos a quemar (None = ninguno)
        self.sub_user = False      # True si el usuario lo eligió a mano


class ConvertCard(tk.Frame):
    def __init__(self, master, page, it, done=False):
        super().__init__(master, bg=C_CARD, highlightthickness=1, highlightbackground=C_BORDER)
        self.page, self.it, self.done = page, it, done
        info = it.info or {}
        audio_src = info and not info.get("has_video")
        tk.Label(self, text="♪" if audio_src else "▶", font=(FONT_SB, fs(18)), fg="white",
                 bg=C_PURPLE if audio_src else "#4B5563", width=4, height=2).grid(
            row=0, column=0, rowspan=3, padx=14, pady=12, sticky="n")

        src = tk.Frame(self, bg=C_CARD)
        src.grid(row=0, column=1, sticky="ew", pady=(12, 0))
        tk.Label(src, text="Origen: " + trunc(os.path.basename(it.path), 42), font=(FONT, fs(10)),
                 bg=C_CARD, fg=C_TEXT, anchor="w").pack(fill="x")
        if it.info:
            res = f"{info['width']}x{info['height']}" if info.get("width") else "Solo audio"
            meta = f"{info['ext']}    ·    {res}    ·    {human_size(info['size'])}    ·    {fmt_dur(info['duration'])}"
        else:
            meta = it.status
        tk.Label(src, text=meta, font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w").pack(fill="x", pady=(3, 0))
        if page.burn_on and it.info and info.get("has_video") and it.preset["type"] != "audio":
            if it.sub:
                stxt = "CC  Subtítulos: " + trunc(it.sub["label"], 40)
            else:
                stxt = "CC  Sin subtítulos en este video"
            if not done and it.state in ("ready", "error", "cancelled"):
                stxt += "   ▾ cambiar"
            lb_sub = tk.Label(src, text=stxt, font=(FONT_SB, fs(9)), bg=C_CARD,
                              fg=C_BLUE if it.sub else C_MUTED, anchor="w", cursor="hand2")
            lb_sub.pack(fill="x", pady=(3, 0))
            if not done and it.state in ("ready", "error", "cancelled"):
                lb_sub.bind("<Button-1>", lambda e: page.choose_sub(it))

        tk.Label(self, text="➜", font=(FONT, fs(14)), bg=C_CARD, fg=C_ARROW).grid(row=0, column=2, padx=10)

        p = it.preset
        tgt = tk.Frame(self, bg=C_SOFT, cursor="hand2", padx=12, pady=6)
        tgt.grid(row=0, column=3, sticky="w", pady=(10, 0))
        name = os.path.splitext(os.path.basename(it.out_path or it.path))[0]
        if page.burn_on and it.sub and not it.out_path and p["type"] != "audio":
            name = trunc(name, 18) + " (subtitulado)"
        tk.Label(tgt, text=trunc(name, 34) + "." + preset_ext(p), font=(FONT_SB, fs(9)), bg=C_SOFT,
                 fg=C_TEXT, anchor="w").pack(fill="x")
        est = estimate_size(p, it.info)
        tk.Label(tgt, text=f"{p['name']}  ·  {preset_detail(p)}" + (f"  ·  ≈ {human_size(est)}" if est else ""),
                 font=(FONT, fs(9)), bg=C_SOFT, fg=C_MUTED, anchor="w").pack(fill="x")
        if not done and it.state in ("ready", "error", "cancelled"):
            tk.Label(tgt, text="⚙ cambiar formato", font=(FONT, fs(8)), bg=C_SOFT, fg=C_BLUE, anchor="w").pack(fill="x")
            bind_tree(tgt, "<Button-1>", lambda e: page.change_format(it))

        self.btns = tk.Frame(self, bg=C_CARD)
        self.btns.grid(row=0, column=4, rowspan=3, padx=14)
        self.columnconfigure(1, weight=1)

        self.lbl_status = tk.Label(self, font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w")
        self.bar = ttk.Progressbar(self, style="Red.Horizontal.TProgressbar", maximum=100)
        self.lbl_status.grid(row=1, column=1, columnspan=3, sticky="ew", pady=(4, 0))
        if it.state in ("queued", "running"):
            self.bar.grid(row=2, column=1, columnspan=3, sticky="ew", pady=(2, 10))
        else:
            tk.Frame(self, bg=C_CARD, height=8).grid(row=2, column=1)
        self._build_btns()
        self.refresh()

    def _build_btns(self):
        it, p = self.it, self.page
        if it.state in ("ready", "error", "cancelled"):
            FlatButton(self.btns, "Convertir", lambda: p.start([it]), kind="outline").pack(side="left", padx=3)
            FlatButton(self.btns, "✕", lambda: p.remove(it), kind="ghost", size=11, padx=8).pack(side="left")
        elif it.state in ("queued", "running"):
            FlatButton(self.btns, "Cancelar", lambda: p.cancel(it), kind="outline").pack(side="left")
        elif it.state == "done":
            FlatButton(self.btns, "Abrir", lambda: open_path(it.out_path), kind="outline").pack(side="left", padx=3)
            FlatButton(self.btns, "Carpeta", lambda: open_path(it.out_path, select=True)).pack(side="left", padx=3)
            FlatButton(self.btns, "✕", lambda: p.remove(it), kind="ghost", size=11, padx=8).pack(side="left")

    def refresh(self):
        it = self.it
        color = {"error": C_ERR, "done": C_OK}.get(it.state, C_MUTED)
        txt = it.status
        if it.state == "running":
            txt = f"Convirtiendo…  {it.percent:.0f}%"
        if it.state == "error" and it.error:
            txt = "✘ " + trunc(it.error.splitlines()[-1], 110)
        self.lbl_status.configure(text=txt, fg=color)
        self.bar["value"] = it.percent


class ConvertPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=C_BG)
        self.app = app
        self.items = []
        self.cv = threading.Condition()
        self.tab = 0
        self.preset = PRESETS.get(app.cfg.get("convert_preset"), PRESETS[DEFAULT_PRESET])
        self.burn_on = False

        top = tk.Frame(self, bg=C_BG)
        top.pack(fill="x", padx=24, pady=(18, 10))
        FlatButton(top, "＋  Agregar archivos", self.add_files, bold=True, padx=16, pady=7).pack(side="left")
        FlatButton(top, "Agregar carpeta", self.add_folder, padx=14, pady=7).pack(side="left", padx=(8, 0))
        FlatButton(top, "Borrar todo", self.clear_all, kind="ghost", padx=12, pady=7).pack(side="left", padx=8)
        self.seg = Segmented(top, ["Convirtiendo", "Completados"], self.switch)
        self.seg.pack(side="right")
        gpu = tk.Frame(top, bg=C_BG)
        gpu.pack(side="right", padx=18)
        tk.Label(gpu, text="⚡ Aceleración GPU", font=(FONT, fs(10), "underline"), bg=C_BG, fg=C_BLUE).pack(side="left")
        self.tg = Toggle(gpu, app.cfg.get("gpu", True), self._gpu)
        self.tg.pack(side="left", padx=6)

        bottom = tk.Frame(self, bg=C_CARD, highlightthickness=1, highlightbackground=C_BORDER)
        bottom.pack(side="bottom", fill="x", padx=24, pady=(0, 18))
        left = tk.Frame(bottom, bg=C_CARD)
        left.pack(side="left", padx=20, pady=14)
        tk.Label(left, text="Convertir todo a", font=(FONT, fs(10)), bg=C_CARD, fg=C_TEXT).grid(row=0, column=0, sticky="w")
        self.btn_fmt = FlatButton(left, "", self.pick_all, padx=12, pady=5)
        self.btn_fmt.grid(row=0, column=1, sticky="w", padx=12, pady=4)
        tk.Label(left, text="Carpeta de salida", font=(FONT, fs(10)), bg=C_CARD, fg=C_TEXT).grid(row=1, column=0, sticky="w")
        out = tk.Frame(left, bg=C_CARD)
        out.grid(row=1, column=1, sticky="w", padx=12, pady=4)
        self.var_out = tk.StringVar(value=app.cfg["convert_dir"])
        tk.Entry(out, textvariable=self.var_out, width=46, relief="flat", highlightthickness=1,
                 highlightbackground=C_BORDER, font=(FONT, fs(9))).pack(side="left", ipady=4)
        FlatButton(out, "Cambiar", self.change_out, padx=10, pady=3).pack(side="left", padx=6)
        FlatButton(out, "Abrir", lambda: open_path(self.var_out.get()), kind="ghost", padx=8, pady=3).pack(side="left")
        tk.Label(left, text="Quemar subtítulos", font=(FONT, fs(10)), bg=C_CARD, fg=C_TEXT).grid(row=2, column=0, sticky="w")
        sb = tk.Frame(left, bg=C_CARD)
        sb.grid(row=2, column=1, sticky="w", padx=12, pady=4)
        self.tg_burn = Toggle(sb, self.burn_on, self.set_burn)
        self.tg_burn.pack(side="left")
        FlatButton(sb, "Estilo de letra…", self.sub_style_dialog, padx=10, pady=3).pack(side="left", padx=10)
        self.lbl_burn = tk.Label(sb, font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED)
        self.lbl_burn.pack(side="left")
        self._update_burn_lbl()
        self.btn_all = FlatButton(bottom, "Convertir todo", self.convert_all, kind="primary", bold=True,
                                  size=12, padx=30, pady=10)
        self.btn_all.pack(side="right", padx=24)
        self._update_fmt_btn()

        hsep(self).pack(fill="x", padx=24)
        self.body = tk.Frame(self, bg=C_BG)
        self.body.pack(fill="both", expand=True, padx=24, pady=12)
        self.sf_active = ScrollFrame(self.body)
        self.sf_done = ScrollFrame(self.body)
        self.empty = self._make_empty()
        self.rebuild()
        threading.Thread(target=self._worker, daemon=True).start()

    def _make_empty(self):
        wrap = tk.Frame(self.body, bg=C_BG)
        card = tk.Frame(wrap, bg=C_CARD, padx=60, pady=30, cursor="hand2")
        card.place(relx=0.5, rely=0.45, anchor="center")
        tk.Label(card, text="⟳", font=(FONT_SB, fs(40)), bg=C_CARD, fg=C_BLUE).pack()
        tk.Label(card, text="Arrastra aquí tus videos o audios", font=(FONT_SB, fs(12)),
                 bg=C_CARD, fg=C_TEXT).pack(pady=(8, 2))
        tk.Label(card, text="Puedes soltar varios archivos o una carpeta completa a la vez",
                 font=(FONT, fs(10)), bg=C_CARD, fg=C_TEXT).pack(pady=(0, 6))
        tk.Label(card, text="MP4, MKV, MOV, AVI, WEBM, MP3, WAV, FLAC… y formatos para celular o redes",
                 font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED).pack(pady=(0, 14))
        FlatButton(card, "＋  Agregar archivos", self.add_files, kind="primary", bold=True, padx=22, pady=8).pack()
        return wrap

    def _gpu(self, val):
        self.app.cfg["gpu"] = val
        save_cfg(self.app.cfg)
        st = self.app.pages.get("settings") if hasattr(self.app, "pages") else None
        if st:
            st.tg.value = val
            st.tg.draw()

    def _update_fmt_btn(self):
        p = self.preset
        self.btn_fmt.configure(text=f"{p['name']}  {trunc(preset_detail(p), 30)}   ▾")

    def pick_all(self):
        def done(p):
            self.preset = p
            self.app.cfg["convert_preset"] = p["id"]
            save_cfg(self.app.cfg)
            self._update_fmt_btn()
            for it in self.items:
                if it.state in ("ready", "error", "cancelled", "probing"):
                    it.preset = p
            self.rebuild()
        FormatPicker(self.app, done, self.preset)

    def change_format(self, it):
        def done(p):
            it.preset = p
            self.rebuild()
        FormatPicker(self.app, done, it.preset)

    def change_out(self):
        d = filedialog.askdirectory(parent=self.app.root, initialdir=self.var_out.get())
        if d:
            self.var_out.set(os.path.normpath(d))
            self.app.cfg["convert_dir"] = self.var_out.get()
            save_cfg(self.app.cfg)

    def switch(self, idx):
        self.tab = idx
        self.rebuild()

    # ── subtítulos quemados ──
    def _update_burn_lbl(self):
        st = dict(SUB_STYLES).get(self.app.cfg.get("sub_style", "clasico"), "")
        sz = dict((k, n) for k, n, _ in SUB_SIZES).get(self.app.cfg.get("sub_size", "mediano"), "")
        self.lbl_burn.configure(text=f"{st} · {sz}" if self.burn_on else "Apagado: los subtítulos no se dibujan")

    def set_burn(self, on):
        self.burn_on = bool(on)
        if on:
            for it in self.items:
                if it.info and not it.sub_user and it.state != "done":
                    it.sub = auto_subtitle(it.info)
        self._update_burn_lbl()
        self.rebuild()

    def choose_sub(self, it):
        def done(choice):
            it.sub, it.sub_user = choice, True
            self.rebuild()
        SubtitleDialog(self.app, it, done)

    def sub_style_dialog(self):
        SubStyleDialog(self.app, lambda: (self._update_burn_lbl(), self.rebuild()))

    def add_files(self):
        paths = filedialog.askopenfilenames(parent=self.app.root,
                                            title="Agregar archivos (puedes elegir varios con Ctrl o Shift)",
                                            initialdir=self.app.cfg.get("download_dir"), filetypes=MEDIA_TYPES)
        if paths:
            self.add_paths(list(paths))

    def add_folder(self):
        d = filedialog.askdirectory(parent=self.app.root, title="Agregar todos los videos de una carpeta",
                                    initialdir=self.app.cfg.get("download_dir"))
        if d:
            self.add_paths([d])

    def add_paths(self, paths):
        paths = expand_media(paths)
        have = {os.path.normcase(i.path) for i in self.items if i.state != "done"}
        paths = [p for p in paths if os.path.normcase(p) not in have]
        if not paths:
            return
        new = [ConvItem(p, self.preset) for p in paths]
        self.items.extend(new)
        self.seg.select(0)
        self.tab = 0
        self.rebuild()
        threading.Thread(target=self._probe_all, args=(new,), daemon=True).start()

    def _probe_all(self, items):
        last = time.time()
        for it in items:
            try:
                it.info = probe(it.path)
                it.state, it.status = "ready", "Listo para convertir"
                if self.burn_on and not it.sub_user:
                    it.sub = auto_subtitle(it.info)
            except Exception as e:  # noqa
                it.state, it.status, it.error = "error", "No se pudo leer", str(e)
            if time.time() - last > 0.6:
                last = time.time()
                self.app.ui(self.rebuild)
        self.app.ui(self.rebuild)

    def clear_all(self):
        for it in self.items:
            if it.state in ("queued", "running"):
                self.cancel(it)
        self.items = [i for i in self.items if i.state in ("queued", "running")]
        self.rebuild()

    def remove(self, it):
        if it in self.items:
            self.items.remove(it)
        self.rebuild()

    def cancel(self, it):
        it.cancel = True
        if it.state == "queued":
            it.state, it.status = "cancelled", "Cancelado"
        kill_tree(it.holder.get("proc"))
        self.rebuild()

    def start(self, items):
        self.app.cfg["convert_dir"] = self.var_out.get().strip() or HOME_DL
        save_cfg(self.app.cfg)
        with self.cv:
            for it in items:
                if it.state in ("ready", "error", "cancelled") and it.info:
                    it.state, it.status, it.percent, it.cancel, it.error = "queued", "En cola", 0, False, ""
            self.cv.notify_all()
        self.rebuild()

    def convert_all(self):
        pend = [i for i in self.items if i.state in ("ready", "error", "cancelled")]
        if not pend:
            if not self.items:
                self.add_files()
            return
        self.start(pend)

    def rebuild(self):
        for w in (self.sf_active, self.sf_done, self.empty):
            w.pack_forget()
        active = [i for i in self.items if i.state != "done"]
        done = [i for i in self.items if i.state == "done"]
        if self.tab == 0 and not active:
            self.empty.pack(fill="both", expand=True)
            return
        sf, lst, is_done = (self.sf_active, active, False) if self.tab == 0 else (self.sf_done, done, True)
        sf.pack(fill="both", expand=True)
        sf.clear()
        if not lst:
            tk.Label(sf.inner, text="Todavía no hay conversiones completadas.", font=(FONT, fs(11)),
                     bg=C_BG, fg=C_MUTED).pack(pady=60)
        for it in lst:
            it.card = ConvertCard(sf.inner, self, it, done=is_done)
            it.card.pack(fill="x", pady=5)

    def refresh_item(self, it):
        try:
            if it.card and it.card.winfo_exists():
                it.card.refresh()
        except tk.TclError:
            pass

    def _worker(self):
        while True:
            with self.cv:
                it = next((i for i in self.items if i.state == "queued"), None)
                while it is None:
                    self.cv.wait()
                    it = next((i for i in self.items if i.state == "queued"), None)
                it.state, it.status = "running", "Convirtiendo…"
            self.app.ui(self.rebuild)
            try:
                self._run(it)
            except Exception as e:  # noqa
                it.state, it.status, it.error = "error", "Error", str(e)
            self.app.ui(self.rebuild)

    def _progress(self, it, pct):
        it.percent = pct
        now = time.time()
        if now - it.last_ui > 0.25:
            it.last_ui = now
            self.app.ui(self.refresh_item, it)

    def _run(self, it):
        info, p = it.info, it.preset
        if p["type"] in ("video", "gif") and not info["has_video"]:
            it.state, it.status, it.error = "error", "Error", "Este archivo no tiene video (es solo audio)."
            return
        if p["type"] == "audio" and not info["has_audio"]:
            it.state, it.status, it.error = "error", "Error", "Este archivo no tiene audio."
            return
        cfg = self.app.cfg
        outdir = cfg.get("convert_dir") or HOME_DL
        os.makedirs(outdir, exist_ok=True)
        stem = os.path.splitext(os.path.basename(it.path))[0]
        burn = self.burn_on and it.sub and p["type"] in ("video", "gif")
        portrait = (info.get("height") or 0) > (info.get("width") or 0)
        subs, workdir, style = None, None, sub_force_style(cfg, portrait)
        if burn:
            it.status = "Preparando subtítulos…"
            self.app.ui(self.refresh_item, it)
            workdir = tempfile.mkdtemp(prefix="yaku_subs_")
            try:
                subs = prepare_subs(it.sub, it.path, workdir)
            except Exception as e:  # noqa
                shutil.rmtree(workdir, ignore_errors=True)
                it.state, it.status = "error", "Error"
                it.error = f"No se pudieron leer los subtítulos: {e}"
                return
            if subs["kind"] == "bitmap" and p["type"] == "gif":
                shutil.rmtree(workdir, ignore_errors=True)
                it.state, it.status = "error", "Error"
                it.error = "Los subtítulos de imagen (Blu-ray/DVD) no se pueden poner en un GIF. Elige un formato de video."
                return
            stem += " (subtitulado)"
        dst = unique_path(os.path.join(outdir, f"{stem}.{preset_ext(p)}"))
        h264 = p.get("container") in H264_CONTAINERS
        is_copy = p["type"] == "video" and p.get("quality") == "copy" and not subs
        reencode = p["type"] == "video" and not is_copy
        gpu = detect_gpu_encoder() if (cfg.get("gpu") and reencode and h264) else None
        attempts = [(gpu, bool(subs), "")]
        if is_copy:
            g2 = detect_gpu_encoder() if (cfg.get("gpu") and h264) else None
            attempts.append((g2, True, "No se puede copiar directo, recodificando…"))
            if g2:
                attempts.append((None, True, ""))
        elif gpu:
            attempts.append((None, bool(subs), "Reintentando sin aceleración GPU…"))
        prog = lambda pct: self._progress(it, pct)  # noqa
        rc, tail = -1, []
        for g, force, msg in attempts:
            if msg:
                it.status = msg
                self.app.ui(self.refresh_item, it)
            cmd = build_convert_cmd(it.path, dst, p, g, force_reencode=force, subs=subs, sub_style=style,
                                    acodec=info.get("acodec"))
            rc, tail = run_ffmpeg(cmd, info["duration"], prog, it.holder, cwd=workdir)
            if rc == 0 or it.cancel or p["type"] != "video":
                break
        if workdir:
            shutil.rmtree(workdir, ignore_errors=True)
        if it.cancel:
            it.state, it.status = "cancelled", "Cancelado"
        elif rc == 0:
            it.state, it.percent, it.out_path = "done", 100, dst
            it.status = f"✔ Completado · {human_size(os.path.getsize(dst)) if os.path.exists(dst) else ''}"
            return
        else:
            it.state, it.status, it.error = "error", "Error", last_errors(tail)
        try:
            if os.path.exists(dst):
                os.remove(dst)
        except OSError:
            pass


class SubtitleDialog(BaseDialog):
    """Elegir qué subtítulos quemar en un video."""

    def __init__(self, app, it, on_done):
        super().__init__(app, "Subtítulos para quemar", 600, 470)
        self.it, self.on_done = it, on_done
        tk.Label(self.body, text=trunc(os.path.basename(it.path), 70), font=(FONT_SB, fs(11)), bg=C_CARD,
                 fg=C_TEXT, anchor="w").pack(fill="x")
        tk.Label(self.body, text="Elige los subtítulos que se dibujarán dentro de la imagen del video.",
                 font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w").pack(fill="x", pady=(2, 10))
        self.opts = subtitle_options(it.info)
        self.var = tk.StringVar(value="none")
        cur = it.sub
        frame = tk.Frame(self.body, bg=C_CARD, highlightthickness=1, highlightbackground=C_BORDER)
        frame.pack(fill="both", expand=True)
        sf = ScrollFrame(frame, bg=C_CARD)
        sf.pack(fill="both", expand=True)
        self.choices = {"none": None}

        def add(key, text, choice):
            self.choices[key] = choice
            tk.Radiobutton(sf.inner, text="  " + text, variable=self.var, value=key, bg=C_CARD,
                           activebackground=C_CARD, fg=C_TEXT, activeforeground=C_TEXT, selectcolor=C_INPUT,
                           font=(FONT, fs(10)), anchor="w", cursor="hand2").pack(fill="x", padx=10, pady=3)
        add("none", "No quemar subtítulos en este video", None)
        for i, o in enumerate(self.opts):
            add(f"o{i}", o["label"], o)
            if cur and o.get("label") == cur.get("label"):
                self.var.set(f"o{i}")
        if cur and cur.get("kind") == "file" and cur not in self.opts:
            add("custom", cur["label"], cur)
            self.var.set("custom")
        if not self.opts:
            tk.Label(sf.inner, text="Este video no trae subtítulos y no hay archivos .srt / .vtt / .ass "
                                    "con el mismo nombre en su carpeta. Elige un archivo:",
                     font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, justify="left", anchor="w",
                     wraplength=app.px(520)).pack(fill="x", padx=12, pady=8)
        FlatButton(self.body, "Elegir archivo de subtítulos (.srt, .vtt, .ass)…", self.pick_file,
                   padx=12, pady=5).pack(anchor="w", pady=(10, 0))
        FlatButton(self.footer, "Cancelar", self.close, padx=20, pady=7).pack(side="right", padx=(6, 20), pady=12)
        FlatButton(self.footer, "Aceptar", self.ok, kind="primary", bold=True, padx=24, pady=7).pack(
            side="right", pady=12)

    def pick_file(self):
        f = filedialog.askopenfilename(parent=self, title="Elegir subtítulos",
                                       initialdir=os.path.dirname(self.it.path),
                                       filetypes=[("Subtítulos", "*.srt *.vtt *.ass *.ssa"), ("Todos", "*.*")])
        if f:
            choice = {"kind": "file", "path": os.path.normpath(f), "lang": "",
                      "label": f"Archivo: {os.path.basename(f)}"}
            cb = self.on_done
            self.close()
            cb(choice)

    def ok(self):
        choice = self.choices.get(self.var.get())
        cb = self.on_done
        self.close()
        cb(choice)


class SubStyleDialog(BaseDialog):
    def __init__(self, app, on_done):
        super().__init__(app, "Estilo de los subtítulos", 520, 400)
        self.on_done = on_done
        cfg = app.cfg

        def radio(parent, var, val, txt):
            return tk.Radiobutton(parent, text=txt, variable=var, value=val, bg=C_CARD, activebackground=C_CARD,
                                  fg=C_TEXT, activeforeground=C_TEXT, selectcolor=C_INPUT, font=(FONT, fs(10)),
                                  cursor="hand2", anchor="w", command=self.update_preview)
        tk.Label(self.body, text="Color", font=(FONT_SB, fs(10)), bg=C_CARD, fg=C_TEXT, anchor="w").pack(fill="x")
        self.var_st = tk.StringVar(value=cfg.get("sub_style", "clasico"))
        for k, n in SUB_STYLES:
            radio(self.body, self.var_st, k, n).pack(anchor="w")
        tk.Label(self.body, text="Tamaño", font=(FONT_SB, fs(10)), bg=C_CARD, fg=C_TEXT, anchor="w").pack(
            fill="x", pady=(12, 0))
        self.var_sz = tk.StringVar(value=cfg.get("sub_size", "mediano"))
        row = tk.Frame(self.body, bg=C_CARD)
        row.pack(fill="x")
        for k, n, _ in SUB_SIZES:
            radio(row, self.var_sz, k, n).pack(side="left", padx=(0, 18))
        prev_box = tk.Frame(self.body, bg="#3B4A5A", height=app.px(70))
        prev_box.pack(fill="x", pady=(14, 0))
        prev_box.pack_propagate(False)
        self.preview = tk.Label(prev_box, font=("Arial", 14, "bold"), bg="#3B4A5A", padx=10, pady=4)
        self.preview.pack(side="bottom", pady=8)
        self.update_preview()
        FlatButton(self.footer, "Listo", self.ok, kind="primary", bold=True, padx=24, pady=7).pack(
            side="right", padx=20, pady=12)

    def update_preview(self):
        st, sz = self.var_st.get(), self.var_sz.get()
        size = {"pequeno": 11, "mediano": 14, "grande": 18}.get(sz, 14)
        if st == "amarillo":
            self.preview.configure(fg="#FFE600", bg="#3B4A5A", font=("Arial", size, "bold"))
        elif st == "caja":
            self.preview.configure(fg="#FFFFFF", bg="#111111", font=("Arial", size, "bold"))
        else:
            self.preview.configure(fg="#FFFFFF", bg="#3B4A5A", font=("Arial", size, "bold"))
        self.preview.configure(text="Así se verán los subtítulos")

    def ok(self):
        self.app.cfg["sub_style"] = self.var_st.get()
        self.app.cfg["sub_size"] = self.var_sz.get()
        save_cfg(self.app.cfg)
        cb = self.on_done
        self.close()
        cb()


# ════════════════════════════════════════════════════════════════════
#  EDITAR VIDEO
# ════════════════════════════════════════════════════════════════════
EDIT_TOOLS = [
    ("trim", "✂", "Cortar", "Recorta el inicio o el final"),
    ("merge", "⧉", "Unir", "Junta varios videos en uno"),
    ("rotate", "⟲", "Rotar / Voltear", "Gira o pon en espejo"),
    ("speed", "»", "Velocidad", "Cámara lenta o rápida"),
    ("mute", "∅", "Quitar audio", "Deja el video sin sonido"),
]
SPEEDS = [0.25, 0.5, 0.75, 1.25, 1.5, 2.0, 3.0, 4.0]


class EditPage(tk.Frame):
    def __init__(self, master, app):
        super().__init__(master, bg=C_BG)
        self.app = app
        self.tool = "trim"
        self.file_info = None
        self.merge_infos = []
        self.holder = {}
        self.busy = False
        self.cancelled = False
        self.result = None

        head = tk.Frame(self, bg=C_BG)
        head.pack(fill="x", padx=24, pady=(18, 6))
        tk.Label(head, text="Editar video", font=(FONT_SB, fs(16)), bg=C_BG, fg=C_TEXT).pack(side="left")

        cards = tk.Frame(self, bg=C_BG)
        cards.pack(fill="x", padx=18)
        self.cards = {}
        for i, (key, icon, name, desc) in enumerate(EDIT_TOOLS):
            c = tk.Frame(cards, bg=C_CARD, highlightthickness=2, highlightbackground=C_CARD, cursor="hand2",
                         padx=12, pady=10)
            c.grid(row=0, column=i, padx=6, pady=6, sticky="nsew")
            cards.grid_columnconfigure(i, weight=1, uniform="tools")
            tk.Label(c, text=icon, font=(FONT_SB, fs(18)), bg=C_ICONBG, fg=C_BLUE, width=3).pack(side="left")
            txt = tk.Frame(c, bg=C_CARD)
            txt.pack(side="left", padx=10)
            tk.Label(txt, text=name, font=(FONT_SB, fs(10)), bg=C_CARD, fg=C_TEXT, anchor="w").pack(fill="x")
            tk.Label(txt, text=desc, font=(FONT, fs(8)), bg=C_CARD, fg=C_MUTED, anchor="w").pack(fill="x")
            bind_tree(c, "<Button-1>", lambda e, k=key: self.select_tool(k))
            self.cards[key] = c

        bottom = tk.Frame(self, bg=C_CARD, highlightthickness=1, highlightbackground=C_BORDER)
        bottom.pack(side="bottom", fill="x", padx=24, pady=(0, 18))
        row = tk.Frame(bottom, bg=C_CARD)
        row.pack(fill="x", padx=20, pady=(12, 4))
        tk.Label(row, text="Carpeta de salida", font=(FONT, fs(10)), bg=C_CARD, fg=C_TEXT).pack(side="left")
        self.var_out = tk.StringVar(value=app.cfg["edit_dir"])
        tk.Entry(row, textvariable=self.var_out, width=46, relief="flat", highlightthickness=1,
                 highlightbackground=C_BORDER, font=(FONT, fs(9))).pack(side="left", padx=12, ipady=4)
        FlatButton(row, "Cambiar", self.change_out, padx=10, pady=3).pack(side="left")
        self.btn_go = FlatButton(row, "Procesar", self.process, kind="primary", bold=True, size=12, padx=30, pady=8)
        self.btn_go.pack(side="right")
        self.btn_cancel = FlatButton(row, "Cancelar", self.cancel, padx=14, pady=8)
        self.btn_open = FlatButton(row, "Abrir resultado", lambda: open_path(self.result, select=True),
                                   kind="outline", padx=14, pady=8)
        st = tk.Frame(bottom, bg=C_CARD)
        st.pack(fill="x", padx=20, pady=(4, 12))
        self.lbl_status = tk.Label(st, text="", font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w")
        self.lbl_status.pack(fill="x")
        self.bar = ttk.Progressbar(st, style="Red.Horizontal.TProgressbar", maximum=100)
        self.bar.pack(fill="x", pady=(4, 0))

        self.panel = tk.Frame(self, bg=C_CARD, highlightthickness=1, highlightbackground=C_BORDER)
        self.panel.pack(fill="both", expand=True, padx=24, pady=(6, 12))
        self.select_tool("trim")

    # ── interfaz ──
    def select_tool(self, key):
        if self.busy:
            return
        self.tool = key
        for k, c in self.cards.items():
            c.configure(highlightbackground=C_ACCENT if k == key else C_CARD)
        for w in self.panel.winfo_children():
            w.destroy()
        self.inner = tk.Frame(self.panel, bg=C_CARD)
        self.inner.pack(fill="both", expand=True, padx=24, pady=18)
        getattr(self, f"form_{key}")()
        self.set_status("")

    def set_status(self, txt, color=None):
        self.lbl_status.configure(text=txt, fg=color or C_MUTED)

    def change_out(self):
        d = filedialog.askdirectory(parent=self.app.root, initialdir=self.var_out.get())
        if d:
            self.var_out.set(os.path.normpath(d))
            self.app.cfg["edit_dir"] = self.var_out.get()
            save_cfg(self.app.cfg)

    def file_row(self, on_loaded=None):
        self._on_loaded = on_loaded
        row = tk.Frame(self.inner, bg=C_CARD)
        row.pack(fill="x")
        FlatButton(row, "Elegir video…", lambda: self.choose_file(on_loaded), bold=True, padx=14).pack(side="left")
        self.lbl_file = tk.Label(row, text="Ningún archivo elegido (también puedes arrastrarlo aquí)",
                                 font=(FONT, fs(10)), bg=C_CARD, fg=C_MUTED,
                                 anchor="w")
        self.lbl_file.pack(side="left", padx=12, fill="x", expand=True)
        if self.file_info:
            self._show_file(self.file_info)

    def choose_file(self, on_loaded=None):
        p = filedialog.askopenfilename(parent=self.app.root, filetypes=MEDIA_TYPES,
                                       initialdir=self.app.cfg.get("download_dir"))
        if p:
            self.load_path(p, on_loaded)

    def load_path(self, p, on_loaded=None):
        self.lbl_file.configure(text="Leyendo…", fg=C_MUTED)

        def work():
            try:
                info = probe(os.path.normpath(p))
                self.app.ui(self._loaded, info, on_loaded)
            except Exception as e:  # noqa
                msg = f"No se pudo leer: {trunc(str(e), 80)}"
                self.app.ui(lambda: self.lbl_file.configure(text=msg, fg=C_ERR))
        threading.Thread(target=work, daemon=True).start()

    def _loaded(self, info, on_loaded):
        self.file_info = info
        try:
            self._show_file(info)
        except tk.TclError:
            return
        if on_loaded:
            on_loaded(info)

    def _show_file(self, info):
        res = f"{info['width']}x{info['height']}" if info.get("width") else "solo audio"
        self.lbl_file.configure(fg=C_TEXT, text=f"{trunc(os.path.basename(info['path']), 50)}    ·    "
                                                f"{res}    ·    {fmt_dur(info['duration'])}    ·    {human_size(info['size'])}")

    def label(self, text, top=16):
        tk.Label(self.inner, text=text, font=(FONT_SB, fs(10)), bg=C_CARD, fg=C_TEXT, anchor="w").pack(
            fill="x", pady=(top, 4))

    def radio(self, parent, var, value, text, side="top"):
        rb = tk.Radiobutton(parent, text=text, variable=var, value=value, bg=C_CARD, activebackground=C_CARD,
                            font=(FONT, fs(10)), fg=C_TEXT, anchor="w", selectcolor=C_INPUT, cursor="hand2")
        rb.pack(side=side, anchor="w", padx=(0, 18), pady=2)
        return rb

    # ── formularios ──
    def form_trim(self):
        tk.Label(self.inner, text="Cortar video", font=(FONT_SB, fs(13)), bg=C_CARD, fg=C_TEXT,
                 anchor="w").pack(fill="x", pady=(0, 10))
        self.file_row(on_loaded=lambda info: (self.var_end.set(fmt_hms(info["duration"])),
                                              self.var_start.set("00:00:00")))
        self.label("Parte que quieres conservar  (formato hh:mm:ss, por ejemplo 00:01:30)")
        row = tk.Frame(self.inner, bg=C_CARD)
        row.pack(fill="x")
        self.var_start = tk.StringVar(value="00:00:00")
        self.var_end = tk.StringVar(value=fmt_hms(self.file_info["duration"]) if self.file_info else "00:00:00")
        for txt, var in (("Desde", self.var_start), ("Hasta", self.var_end)):
            tk.Label(row, text=txt, font=(FONT, fs(10)), bg=C_CARD, fg=C_TEXT).pack(side="left")
            tk.Entry(row, textvariable=var, width=14, font=(FONT, fs(11)), relief="flat", highlightthickness=1,
                     highlightbackground=C_BORDER, justify="center").pack(side="left", padx=(6, 24), ipady=4)
        self.lbl_len = tk.Label(row, text="", font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED)
        self.lbl_len.pack(side="left")

        def upd(*_):
            try:
                d = parse_time(self.var_end.get()) - parse_time(self.var_start.get())
                self.lbl_len.configure(text=f"Duración del resultado: {fmt_dur(d)}" if d > 0 else "El final debe ser mayor que el inicio",
                                       fg=C_MUTED if d > 0 else C_ERR)
            except ValueError:
                self.lbl_len.configure(text="Tiempo no válido", fg=C_ERR)
        self.var_start.trace_add("write", upd)
        self.var_end.trace_add("write", upd)
        upd()
        self.label("Modo")
        self.var_mode = tk.StringVar(value="fast")
        self.radio(self.inner, self.var_mode, "fast", "Rápido — sin perder calidad (el corte cae en el fotograma clave más cercano)")
        self.radio(self.inner, self.var_mode, "precise", "Preciso — corte exacto al segundo (recodifica a MP4, tarda más)")

    def form_merge(self):
        tk.Label(self.inner, text="Unir videos", font=(FONT_SB, fs(13)), bg=C_CARD, fg=C_TEXT,
                 anchor="w").pack(fill="x", pady=(0, 10))
        tk.Label(self.inner, text="Arrastra aquí los videos o pulsa Agregar. Se unen en el orden de la lista (Subir / Bajar).",
                 font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w").pack(fill="x")
        row = tk.Frame(self.inner, bg=C_CARD)
        row.pack(fill="both", expand=True, pady=8)
        self.lb = tk.Listbox(row, font=(FONT, fs(10)), relief="flat", highlightthickness=1,
                             highlightbackground=C_BORDER, selectbackground=C_ACCENT_L,
                             selectforeground=C_TEXT, activestyle="none", height=7)
        self.lb.pack(side="left", fill="both", expand=True)
        col = tk.Frame(row, bg=C_CARD)
        col.pack(side="left", fill="y", padx=(10, 0))
        for txt, fn in (("Agregar…", self.merge_add), ("Quitar", self.merge_del), ("Subir", lambda: self.merge_move(-1)),
                        ("Bajar", lambda: self.merge_move(1)), ("Vaciar", self.merge_clear)):
            FlatButton(col, txt, fn, padx=12, pady=4).pack(fill="x", pady=2)
        self._merge_refresh()
        self.label("Modo", top=6)
        self.var_mmode = tk.StringVar(value="reencode")
        self.radio(self.inner, self.var_mmode, "reencode", "Compatible — funciona con cualquier video (recodifica a MP4)")
        self.radio(self.inner, self.var_mmode, "copy", "Rápido — solo si todos los videos tienen el mismo formato y resolución")

    def merge_add(self):
        paths = filedialog.askopenfilenames(parent=self.app.root, filetypes=MEDIA_TYPES,
                                            initialdir=self.app.cfg.get("download_dir"))
        if paths:
            self.merge_add_paths(list(paths))

    def drop(self, paths):
        """Archivos soltados sobre la sección Editar."""
        if self.busy:
            return
        paths = expand_media(paths)
        if not paths:
            return
        if self.tool == "merge":
            self.merge_add_paths(paths)
        else:
            self.load_path(paths[0], getattr(self, "_on_loaded", None))

    def merge_add_paths(self, paths):
        self.set_status("Leyendo archivos…")

        def work():
            errs = []
            for p in paths:
                try:
                    self.merge_infos.append(probe(os.path.normpath(p)))
                except Exception:  # noqa
                    errs.append(os.path.basename(p))
            self.app.ui(self._merge_refresh)
            self.app.ui(self.set_status, ("No se pudieron leer: " + ", ".join(errs)) if errs else "",
                        C_ERR if errs else C_MUTED)
        threading.Thread(target=work, daemon=True).start()

    def _merge_refresh(self):
        try:
            self.lb.delete(0, "end")
        except (tk.TclError, AttributeError):
            return
        for i, info in enumerate(self.merge_infos, 1):
            res = f"{info['width']}x{info['height']}" if info.get("width") else "solo audio"
            self.lb.insert("end", f"  {i}.  {os.path.basename(info['path'])}    ({res} · {fmt_dur(info['duration'])})")

    def merge_del(self):
        sel = self.lb.curselection()
        if sel:
            del self.merge_infos[sel[0]]
            self._merge_refresh()

    def merge_move(self, d):
        sel = self.lb.curselection()
        if not sel:
            return
        i, j = sel[0], sel[0] + d
        if 0 <= j < len(self.merge_infos):
            self.merge_infos[i], self.merge_infos[j] = self.merge_infos[j], self.merge_infos[i]
            self._merge_refresh()
            self.lb.selection_set(j)

    def merge_clear(self):
        self.merge_infos = []
        self._merge_refresh()

    def form_rotate(self):
        tk.Label(self.inner, text="Rotar / Voltear", font=(FONT_SB, fs(13)), bg=C_CARD, fg=C_TEXT,
                 anchor="w").pack(fill="x", pady=(0, 10))
        self.file_row()
        self.label("Elige el giro")
        self.var_rot = tk.StringVar(value="r90")
        for key, txt, _ in ROTATIONS:
            self.radio(self.inner, self.var_rot, key, txt)

    def form_speed(self):
        tk.Label(self.inner, text="Cambiar velocidad", font=(FONT_SB, fs(13)), bg=C_CARD, fg=C_TEXT,
                 anchor="w").pack(fill="x", pady=(0, 10))
        self.file_row()
        self.label("Velocidad  (menos de 1x = cámara lenta, más de 1x = rápido; el audio se ajusta sin voz de ardilla)")
        grid = tk.Frame(self.inner, bg=C_CARD)
        grid.pack(fill="x")
        self.var_speed = tk.StringVar(value="2.0")
        for s in SPEEDS:
            self.radio(grid, self.var_speed, str(s), f"{s:g}x", side="left")

    def form_mute(self):
        tk.Label(self.inner, text="Quitar audio", font=(FONT_SB, fs(13)), bg=C_CARD, fg=C_TEXT,
                 anchor="w").pack(fill="x", pady=(0, 10))
        self.file_row()
        tk.Label(self.inner, text="Crea una copia del video sin sonido. No se recodifica, así que es casi instantáneo "
                                  "y no pierde calidad.", font=(FONT, fs(10)), bg=C_CARD, fg=C_MUTED, anchor="w",
                 justify="left", wraplength=self.app.px(700)).pack(fill="x", pady=16)

    # ── proceso ──
    def set_busy(self, busy):
        self.busy = busy
        self.btn_go.set_enabled(not busy)
        if busy:
            self.btn_open.pack_forget()
            self.btn_cancel.pack(side="right", padx=8)
        else:
            self.btn_cancel.pack_forget()

    def cancel(self):
        self.cancelled = True
        kill_tree(self.holder.get("proc"))

    def process(self):
        if self.busy:
            return
        outdir = self.var_out.get().strip() or HOME_DL
        self.app.cfg["edit_dir"] = outdir
        save_cfg(self.app.cfg)
        try:
            os.makedirs(outdir, exist_ok=True)
        except OSError:
            messagebox.showerror(APP_NAME, "No puedo usar esa carpeta de salida.", parent=self.app.root)
            return
        job = self._prepare(outdir)
        if not job:
            return
        self.cancelled = False
        self.result = None
        self.set_busy(True)
        self.bar["value"] = 0
        self.set_status("Procesando…")
        threading.Thread(target=self._run, args=job, daemon=True).start()

    def _need_file(self, video=True):
        info = self.file_info
        if not info:
            messagebox.showinfo(APP_NAME, "Primero elige un video.", parent=self.app.root)
            return None
        if video and not info["has_video"]:
            messagebox.showinfo(APP_NAME, "Ese archivo no tiene video.", parent=self.app.root)
            return None
        return info

    def _prepare(self, outdir):
        """Devuelve (lista_de_intentos, duración, destino, archivo_temporal) o None."""
        gpu = _GPU.get("enc") if self.app.cfg.get("gpu") else None   # ya detectada al iniciar
        t = self.tool
        if t == "trim":
            info = self._need_file(video=False)
            if not info:
                return None
            try:
                s, e = parse_time(self.var_start.get()), parse_time(self.var_end.get())
            except ValueError:
                messagebox.showinfo(APP_NAME, "Escribe los tiempos como hh:mm:ss (por ejemplo 00:01:30).",
                                    parent=self.app.root)
                return None
            if e <= s:
                messagebox.showinfo(APP_NAME, "El final debe ser mayor que el inicio.", parent=self.app.root)
                return None
            e = min(e, info["duration"] or e)
            precise = self.var_mode.get() == "precise"
            stem, ext = os.path.splitext(os.path.basename(info["path"]))
            if precise and info["has_video"]:
                ext = ".mp4"
            dst = unique_path(os.path.join(outdir, f"{stem} (cortado){ext}"))
            tries = [build_trim_cmd(info["path"], dst, s, e, precise, info["has_video"], gpu)]
            if precise and gpu:
                tries.append(build_trim_cmd(info["path"], dst, s, e, precise, info["has_video"], None))
            return tries, e - s, dst, None
        if t == "merge":
            infos = self.merge_infos
            if len(infos) < 2:
                messagebox.showinfo(APP_NAME, "Agrega al menos dos videos para unirlos.", parent=self.app.root)
                return None
            if not all(i["has_video"] for i in infos):
                messagebox.showinfo(APP_NAME, "Todos los archivos deben tener video.", parent=self.app.root)
                return None
            total = sum(i["duration"] for i in infos)
            stamp = time.strftime("%Y-%m-%d %H.%M.%S")
            same = len({(i["vcodec"], i["width"], i["height"], i["acodec"]) for i in infos}) == 1
            if self.var_mmode.get() == "copy" and not same:
                self.set_status("Los videos no tienen el mismo formato: se usará el modo compatible.")
            if self.var_mmode.get() == "copy" and same:
                ext = os.path.splitext(infos[0]["path"])[1] or ".mp4"
                dst = unique_path(os.path.join(outdir, f"Video unido {stamp}{ext}"))
                lst = write_concat_list([i["path"] for i in infos])
                dst2 = os.path.splitext(dst)[0] + ".mp4"
                tries = [build_merge_copy_cmd(lst, dst),
                         ("fallback", dst2, build_merge_reencode_cmd(infos, dst2, gpu))]
                if gpu:
                    tries.append(("fallback", dst2, build_merge_reencode_cmd(infos, dst2, None)))
                return tries, total, dst, lst
            dst = unique_path(os.path.join(outdir, f"Video unido {stamp}.mp4"))
            tries = [build_merge_reencode_cmd(infos, dst, gpu)]
            if gpu:
                tries.append(build_merge_reencode_cmd(infos, dst, None))
            return tries, total, dst, None
        info = self._need_file(video=True)
        if not info:
            return None
        stem, ext = os.path.splitext(os.path.basename(info["path"]))
        if t == "rotate":
            dst = unique_path(os.path.join(outdir, f"{stem} (rotado).mp4"))
            tries = [build_rotate_cmd(info["path"], dst, self.var_rot.get(), gpu)]
            if gpu:
                tries.append(build_rotate_cmd(info["path"], dst, self.var_rot.get(), None))
            return tries, info["duration"], dst, None
        if t == "speed":
            s = float(self.var_speed.get())
            dst = unique_path(os.path.join(outdir, f"{stem} ({s:g}x).mp4"))
            tries = [build_speed_cmd(info["path"], dst, s, info["has_audio"], gpu)]
            if gpu:
                tries.append(build_speed_cmd(info["path"], dst, s, info["has_audio"], None))
            return tries, info["duration"] / s, dst, None
        if t == "mute":
            dst = unique_path(os.path.join(outdir, f"{stem} (sin audio){ext}"))
            return [build_mute_cmd(info["path"], dst)], info["duration"], dst, None
        return None

    def _run(self, tries, duration, dst, tmp):
        tail, rc = [], -1
        prog = lambda pct: self.app.ui(self._set_pct, pct)  # noqa
        for n, attempt in enumerate(tries):
            if isinstance(attempt, tuple):
                _, dst, cmd = attempt
                self.app.ui(self.set_status, "No eran compatibles para unir rápido; recodificando…")
            else:
                cmd = attempt
                if n:
                    self.app.ui(self.set_status, "Reintentando sin aceleración GPU…")
            rc, tail = run_ffmpeg(cmd, duration, prog, self.holder)
            if rc == 0 or self.cancelled:
                break
            try:
                if os.path.exists(cmd[-1]):
                    os.remove(cmd[-1])
            except OSError:
                pass
        if tmp:
            try:
                os.remove(tmp)
            except OSError:
                pass
        self.app.ui(self._finished, rc, tail, dst)

    def _set_pct(self, pct):
        self.bar["value"] = pct
        self.set_status(f"Procesando…  {pct:.0f}%")

    def _finished(self, rc, tail, dst):
        self.set_busy(False)
        if self.cancelled:
            self.bar["value"] = 0
            self.set_status("Cancelado.")
            try:
                if os.path.exists(dst):
                    os.remove(dst)
            except OSError:
                pass
        elif rc == 0:
            self.bar["value"] = 100
            self.result = dst
            size = human_size(os.path.getsize(dst)) if os.path.exists(dst) else ""
            self.set_status(f"✔ Listo: {os.path.basename(dst)}   ·   {size}", C_OK)
            self.btn_open.pack(side="right", padx=8)
        else:
            self.bar["value"] = 0
            self.set_status("✘ " + trunc(last_errors(tail, 1), 140), C_ERR)
            messagebox.showerror(APP_NAME, "No se pudo procesar:\n\n" + trunc(last_errors(tail, 8), 1200),
                                 parent=self.app.root)


# ════════════════════════════════════════════════════════════════════
#  AJUSTES
# ════════════════════════════════════════════════════════════════════
class SettingsPage(tk.Frame):
    COOKIE_MODES = [("auto", "Automático (Firefox si está instalado)"), ("firefox", "Firefox"),
                    ("archivo", "Archivo cookies.txt (cualquier navegador)"), ("ninguno", "No usar cookies"),
                    ("chrome", "Chrome (suele fallar)"), ("edge", "Edge (suele fallar)"),
                    ("brave", "Brave"), ("opera", "Opera")]

    def __init__(self, master, app):
        super().__init__(master, bg=C_BG)
        self.app = app
        sf = ScrollFrame(self)
        sf.pack(fill="both", expand=True, padx=24, pady=18)
        root = sf.inner
        tk.Label(root, text="Ajustes", font=(FONT_SB, fs(16)), bg=C_BG, fg=C_TEXT, anchor="w").pack(fill="x")

        c = self.card(root, "Apariencia")
        tk.Label(c, text="Tema de la ventana", font=(FONT, fs(10)), bg=C_CARD, fg=C_TEXT, anchor="w").pack(fill="x")
        self.var_theme = tk.StringVar(value=app.cfg.get("theme", "sistema"))
        rowt = tk.Frame(c, bg=C_CARD)
        rowt.pack(fill="x", pady=(4, 0))
        for val, txt in (("claro", "☀  Claro"), ("oscuro", "☾  Oscuro"), ("sistema", "Igual que Windows")):
            tk.Radiobutton(rowt, text=txt, variable=self.var_theme, value=val, bg=C_CARD, activebackground=C_CARD,
                           fg=C_TEXT, activeforeground=C_TEXT, selectcolor=C_INPUT, font=(FONT, fs(10)),
                           cursor="hand2", command=lambda: app.set_theme(self.var_theme.get())).pack(
                side="left", padx=(0, 22))
        tk.Label(c, text="Tamaño de letra", font=(FONT, fs(10)), bg=C_CARD, fg=C_TEXT, anchor="w").pack(
            fill="x", pady=(12, 0))
        self.var_fd = tk.IntVar(value=int(app.cfg.get("font_delta", 1)))
        rowf = tk.Frame(c, bg=C_CARD)
        rowf.pack(fill="x", pady=(4, 0))
        for val, txt in ((0, "Compacta"), (1, "Normal"), (2, "Grande"), (3, "Muy grande")):
            tk.Radiobutton(rowf, text=txt, variable=self.var_fd, value=val, bg=C_CARD, activebackground=C_CARD,
                           fg=C_TEXT, activeforeground=C_TEXT, selectcolor=C_INPUT, font=(FONT, fs(10)),
                           cursor="hand2", command=lambda: app.set_font_delta(self.var_fd.get())).pack(
                side="left", padx=(0, 22))

        c = self.card(root, "Carpetas")
        self.dir_vars = {}
        for key, txt in (("download_dir", "Descargas"), ("convert_dir", "Conversiones"), ("edit_dir", "Ediciones")):
            r = tk.Frame(c, bg=C_CARD)
            r.pack(fill="x", pady=3)
            tk.Label(r, text=txt, font=(FONT, fs(10)), bg=C_CARD, fg=C_TEXT, width=14, anchor="w").pack(side="left")
            v = tk.StringVar(value=app.cfg[key])
            self.dir_vars[key] = v
            tk.Entry(r, textvariable=v, width=55, relief="flat", highlightthickness=1,
                     highlightbackground=C_BORDER, font=(FONT, fs(9))).pack(side="left", ipady=4)
            FlatButton(r, "Cambiar", lambda k=key: self.pick_dir(k), padx=10, pady=3).pack(side="left", padx=6)
            v.trace_add("write", lambda *a, k=key: self.save_dir(k))

        c = self.card(root, "Descargas")
        r = tk.Frame(c, bg=C_CARD)
        r.pack(fill="x", pady=3)
        tk.Label(r, text="Cookies del navegador", font=(FONT, fs(10)), bg=C_CARD, fg=C_TEXT, width=22,
                 anchor="w").pack(side="left")
        labels = dict(self.COOKIE_MODES)
        keys = {v: k for k, v in self.COOKIE_MODES}
        self.cb = ttk.Combobox(r, values=[v for _, v in self.COOKIE_MODES], state="readonly", width=40)
        self.cb.set(labels.get(app.cfg.get("cookies") or "auto", labels["auto"]))
        self.cb.pack(side="left")
        rf = tk.Frame(c, bg=C_CARD)

        def on_mode(_e=None):
            mode = keys.get(self.cb.get(), "auto")
            self.set_cfg("cookies", mode)
            if mode == "archivo":
                rf.pack(fill="x", pady=(6, 0), after=r)
            else:
                rf.pack_forget()
        self.cb.bind("<<ComboboxSelected>>", on_mode)
        tk.Label(rf, text="Archivo", font=(FONT, fs(10)), bg=C_CARD, fg=C_TEXT, width=22, anchor="w").pack(side="left")
        self.var_cf = tk.StringVar(value=app.cfg.get("cookies_file", ""))
        tk.Entry(rf, textvariable=self.var_cf, width=48, relief="flat", highlightthickness=1,
                 highlightbackground=C_BORDER, font=(FONT, fs(9))).pack(side="left", ipady=4)

        def pick_cf():
            f = filedialog.askopenfilename(parent=app.root, title="Elegir cookies.txt",
                                           filetypes=[("cookies.txt", "*.txt"), ("Todos", "*.*")])
            if f:
                self.var_cf.set(os.path.normpath(f))
        FlatButton(rf, "Elegir…", pick_cf, padx=10, pady=3).pack(side="left", padx=6)
        self.var_cf.trace_add("write", lambda *a: self.set_cfg("cookies_file", self.var_cf.get().strip()))
        if (app.cfg.get("cookies") or "auto") == "archivo":
            rf.pack(fill="x", pady=(6, 0))
        ff = "✔ Firefox está instalado en esta PC." if firefox_installed() else "Firefox no está instalado en esta PC."
        tk.Label(c, text="Las cookies solo hacen falta para videos privados, con restricción de edad o que piden "
                         "iniciar sesión; los videos normales se descargan sin ellas en cualquier PC. "
                         f"{ff}\nCon Chrome, Edge u otro navegador: instala la extensión «Get cookies.txt LOCALLY», "
                         "exporta las cookies del sitio (YouTube, Facebook, OK.ru…) y elige ese archivo arriba. "
                         "Si las cookies fallan, el programa reintenta solo sin ellas.",
                 font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w", justify="left",
                 wraplength=app.px(720)).pack(fill="x", pady=(6, 8))
        tk.Label(c, text="Si el enlace pertenece a una lista de reproducción:", font=(FONT, fs(10)), bg=C_CARD,
                 fg=C_TEXT, anchor="w").pack(fill="x")
        self.var_pl = tk.StringVar(value=app.cfg.get("playlist_mode", "video"))
        for val, txt in (("video", "Descargar solo ese video"), ("lista", "Descargar la lista completa")):
            tk.Radiobutton(c, text=txt, variable=self.var_pl, value=val, bg=C_CARD, activebackground=C_CARD,
                           fg=C_TEXT, activeforeground=C_TEXT,
                           font=(FONT, fs(10)), selectcolor=C_INPUT,
                           command=lambda: self.set_cfg("playlist_mode", self.var_pl.get())).pack(anchor="w")

        c = self.card(root, "Conversión y edición")
        r = tk.Frame(c, bg=C_CARD)
        r.pack(fill="x")
        tk.Label(r, text="Usar aceleración por GPU cuando esté disponible", font=(FONT, fs(10)), bg=C_CARD,
                 fg=C_TEXT).pack(side="left")
        self.tg = Toggle(r, app.cfg.get("gpu", True), lambda v: self.set_cfg("gpu", v))
        self.tg.pack(side="left", padx=10)
        self.lbl_gpu = tk.Label(c, text="", font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w")
        self.lbl_gpu.pack(fill="x", pady=(4, 0))

        c = self.card(root, "Usar desde el celular")
        rm = tk.Frame(c, bg=C_CARD)
        rm.pack(fill="x")
        tk.Label(rm, text=("Activado" if app.mobile.running else "Desactivado") +
                 " · el celular pega el enlace y esta PC descarga", font=(FONT, fs(10)), bg=C_CARD,
                 fg=C_TEXT).pack(side="left")
        FlatButton(rm, "Abrir / ver código QR", app.open_mobile, kind="outline", padx=12, pady=4).pack(side="right")

        c = self.card(root, "Actualizaciones")
        tk.Label(c, text=f"{APP_NAME}  ·  versión {APP_VERSION}", font=(FONT_SB, fs(10)), bg=C_CARD, fg=C_TEXT,
                 anchor="w").pack(fill="x")
        ru = tk.Frame(c, bg=C_CARD)
        ru.pack(fill="x", pady=(8, 0))
        self.btn_chk = FlatButton(ru, "Buscar actualizaciones", self.check_now, kind="outline", padx=12, pady=4)
        self.btn_chk.pack(side="left")
        self.lbl_upd = tk.Label(ru, text="", font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED)
        self.lbl_upd.pack(side="left", padx=10)
        for key, txt in (("auto_update", "Buscar actualizaciones del programa al abrirlo"),
                         ("auto_ytdlp", "Actualizar yt-dlp automáticamente cada semana")):
            rr = tk.Frame(c, bg=C_CARD)
            rr.pack(fill="x", pady=(8, 0))
            Toggle(rr, app.cfg.get(key, True), lambda v, k=key: self.set_cfg(k, v)).pack(side="left")
            tk.Label(rr, text=txt, font=(FONT, fs(10)), bg=C_CARD, fg=C_TEXT).pack(side="left", padx=10)
        last = float(app.cfg.get("ytdlp_last_update", 0) or 0)
        tk.Label(c, text="Última actualización automática de yt-dlp: " +
                         (time.strftime("%d/%m/%Y", time.localtime(last)) if last else "todavía ninguna"),
                 font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w").pack(fill="x", pady=(6, 0))

        c = self.card(root, "Herramientas")
        self.lbl_tools = tk.Label(c, text="Comprobando…", font=("Consolas", fs(9)), bg=C_CARD, fg=C_TEXT,
                                  anchor="w", justify="left")
        self.lbl_tools.pack(fill="x")
        r = tk.Frame(c, bg=C_CARD)
        r.pack(fill="x", pady=(8, 0))
        self.btn_up = FlatButton(r, "Actualizar yt-dlp", self.update_ytdlp, kind="primary", bold=True)
        self.btn_up.pack(side="left")
        FlatButton(r, "Volver a comprobar", self.check_tools).pack(side="left", padx=8)
        self.log = tk.Text(c, height=7, font=("Consolas", fs(9)), relief="flat", bg=C_SOFT, state="disabled")
        self.log.pack(fill="x", pady=(8, 0))
        self.check_tools()

    def card(self, parent, title):
        tk.Label(parent, text=title, font=(FONT_SB, fs(11)), bg=C_BG, fg=C_TEXT, anchor="w").pack(
            fill="x", pady=(18, 6))
        c = tk.Frame(parent, bg=C_CARD, padx=18, pady=14, highlightthickness=1, highlightbackground=C_BORDER)
        c.pack(fill="x")
        return c

    def check_now(self):
        self.btn_chk.set_enabled(False)
        self.lbl_upd.configure(text="Buscando…", fg=C_MUTED)

        def result(meta, err):
            self.btn_chk.set_enabled(True)
            if err:
                self.lbl_upd.configure(text="No se pudo revisar (¿hay internet?)", fg=C_ERR)
            elif meta:
                self.lbl_upd.configure(text=f"Versión {meta.get('version')} disponible", fg=C_BLUE)
                UpdateDialog(self.app, meta)
            else:
                self.lbl_upd.configure(text="✔ Ya tienes la última versión", fg=C_OK)
        self.app.check_updates_now(result)

    def set_cfg(self, key, val):
        self.app.cfg[key] = val
        save_cfg(self.app.cfg)
        if key == "gpu":
            self.app.pages["convert"].tg.value = val
            self.app.pages["convert"].tg.draw()

    def save_dir(self, key):
        self.app.cfg[key] = self.dir_vars[key].get().strip()
        save_cfg(self.app.cfg)
        page = {"convert_dir": "convert", "edit_dir": "edit"}.get(key)
        if page:
            self.app.pages[page].var_out.set(self.app.cfg[key])

    def pick_dir(self, key):
        d = filedialog.askdirectory(parent=self.app.root, initialdir=self.dir_vars[key].get())
        if d:
            self.dir_vars[key].set(os.path.normpath(d))

    def write_log(self, line):
        self.log.configure(state="normal")
        self.log.insert("end", line + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def check_tools(self):
        self.lbl_tools.configure(text="Comprobando…")

        def work():
            rc, out, err = run_capture(ytdlp_cmd() + ["--version"], timeout=60)
            ytv = out.strip() if rc == 0 else "NO INSTALADO  →  pip install -U --pre \"yt-dlp[default]\""
            if rc == 0 and ytdlp_exe():
                ytv += f"   ({ytdlp_exe()})"
            ff = shutil.which("ffmpeg") or "NO ENCONTRADO (agrega ffmpeg al PATH)"
            fp = shutil.which("ffprobe") or "NO ENCONTRADO"
            dn = shutil.which("deno") or "no encontrado (YouTube puede fallar sin Deno)"
            txt = (f"yt-dlp   {ytv}\nffmpeg   {ff}\nffprobe  {fp}\ndeno     {dn}\n"
                   f"python   {python_exe()}")
            self.app.ui(lambda: self.lbl_tools.configure(text=txt))
            enc = detect_gpu_encoder() if shutil.which("ffmpeg") else None
            names = {"h264_nvenc": "NVIDIA (NVENC)", "h264_qsv": "Intel Quick Sync", "h264_amf": "AMD (AMF)"}
            msg = f"GPU detectada: {names[enc]}" if enc else "No se detectó una GPU compatible: se usará el procesador."
            self.app.ui(lambda: self.lbl_gpu.configure(text=msg))
        threading.Thread(target=work, daemon=True).start()

    def update_ytdlp(self):
        self.btn_up.set_enabled(False)
        cmd = ytdlp_update_cmd()
        self.write_log("$ " + " ".join(os.path.basename(c) if i == 0 else c for i, c in enumerate(cmd)))

        def work():
            try:
                p = popen_lines(cmd)
                for raw in p.stdout:
                    line = raw.decode("utf-8", "replace").rstrip()
                    if line:
                        self.app.ui(self.write_log, line)
                rc = p.wait()
            except OSError as e:
                rc = -1
                self.app.ui(self.write_log, str(e))
            self.app.ui(self.write_log, "✔ yt-dlp actualizado." if rc == 0 else "✘ No se pudo actualizar.")
            self.app.ui(self.btn_up.set_enabled, True)
            self.app.ui(self.check_tools)
        threading.Thread(target=work, daemon=True).start()


# ════════════════════════════════════════════════════════════════════
#  Ventana principal
# ════════════════════════════════════════════════════════════════════
# ════════════════════════════════════════════════════════════════════
#  ALARMA (sonidos creados por el programa, sin archivos extra)
# ════════════════════════════════════════════════════════════════════
ALARM_SOUNDS = [
    ("campana", "Campana"),
    ("ding", "Ding-dong"),
    ("melodia", "Melodía"),
    ("digital", "Digital (bip-bip)"),
    ("reloj", "Despertador clásico"),
    ("sirena", "Sirena suave"),
    ("windows", "Alarma de Windows"),
]
ALARM_REPEATS = [(1, "Una vez"), (3, "3 veces"), (0, "Hasta que la detenga")]
ALARM_WHEN = [("cada", "Al terminar cada descarga"), ("todas", "Cuando terminen todas")]
SR = 22050
SOUND_DIR = os.path.join(tempfile.gettempdir(), "yaku_studio_sonidos")


def _env(t, dur, attack=0.006, release=0.04):
    a = min(1.0, t / attack) if attack else 1.0
    r = min(1.0, max(0.0, (dur - t) / release)) if release else 1.0
    return a * r


def _note(freq, dur, decay, partials=((1, 1.0), (2, 0.35), (3, 0.12))):
    n = int(dur * SR)
    tw = 2 * math.pi
    return [_env(i / SR, dur) * math.exp(-decay * i / SR) *
            sum(a * math.sin(tw * freq * m * i / SR) for m, a in partials) for i in range(n)]


def _silence(sec):
    return [0.0] * int(sec * SR)


def _mix_at(base, add, start):
    i0 = int(start * SR)
    need = i0 + len(add) - len(base)
    if need > 0:
        base.extend([0.0] * need)
    for i, v in enumerate(add):
        base[i0 + i] += v
    return base


def synth_sound(key):
    """Muestras (-1..1) del sonido elegido."""
    tw = 2 * math.pi
    if key == "ding":
        out = _note(659.25, 0.9, 3.5)
        return _mix_at(out, _note(523.25, 1.3, 2.6), 0.42)
    if key == "melodia":
        out = []
        for k, f in enumerate((523.25, 659.25, 783.99, 1046.5)):
            out = _mix_at(out, _note(f, 0.9 if k == 3 else 0.5, 3.0 if k == 3 else 6.0), k * 0.16)
        return out
    if key == "digital":
        out = []
        beep = _note(1568.0, 0.09, 0.0, ((1, 1.0), (3, 0.25)))
        for _ in range(2):
            for _ in range(4):
                out += beep + _silence(0.07)
            out += _silence(0.28)
        return out
    if key == "reloj":
        out = []
        for _ in range(3):
            n = int(0.5 * SR)
            for i in range(n):
                t = i / SR
                f = 1046.5 if int(t * 36) % 2 == 0 else 1318.5
                out.append(_env(t, 0.5) * (0.6 + 0.4 * math.sin(tw * 18 * t)) * math.sin(tw * f * t))
            out += _silence(0.16)
        return out
    if key == "sirena":
        dur, ph, out = 1.8, 0.0, []
        for i in range(int(dur * SR)):
            t = i / SR
            f = 760 + 260 * math.sin(tw * 1.1 * t)
            ph += tw * f / SR
            out.append(_env(t, dur, 0.05, 0.25) * (math.sin(ph) + 0.2 * math.sin(2 * ph)))
        return out
    # campana (por defecto)
    out = _note(880.0, 2.0, 2.2, ((1, 1.0), (2.0, 0.5), (2.76, 0.35), (5.4, 0.2), (8.93, 0.08)))
    return _mix_at(out, _note(1318.5, 1.4, 3.0, ((1, 0.35),)), 0.0)


def _write_wav(path, samples):
    peak = max(1e-6, max(abs(v) for v in samples))
    data = b"".join(struct.pack("<h", int(v / peak * 0.8 * 32767)) for v in samples)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data)


def _windows_alarm_file():
    media = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Media")
    for name in ("Alarm01.wav", "Alarm02.wav", "Windows Notify System Generic.wav", "notify.wav"):
        p = os.path.join(media, name)
        if os.path.exists(p):
            return p
    return None


def sound_file(key, reps=1):
    """Ruta de un .wav listo para sonar (se crea la primera vez y se guarda)."""
    os.makedirs(SOUND_DIR, exist_ok=True)
    base = os.path.join(SOUND_DIR, f"{key}.wav")
    if key == "windows":
        base = _windows_alarm_file() or sound_file("campana")
    elif not os.path.exists(base):
        _write_wav(base, synth_sound(key))
    if reps <= 1:
        return base
    out = os.path.join(SOUND_DIR, f"{key}_x{reps}.wav")
    if not os.path.exists(out):
        with wave.open(base, "rb") as r:
            params = r.getparams()
            frames = r.readframes(r.getnframes())
        gap = b"\x00" * int(params.framerate * 0.45) * params.sampwidth * params.nchannels
        with wave.open(out, "wb") as w:
            w.setparams(params)
            w.writeframes(gap.join([frames] * reps))
    return out


class AlarmPlayer:
    def __init__(self):
        self.playing = False

    def play(self, key, repeat):
        def work():
            try:
                path = sound_file(key, 1 if repeat == 0 else repeat)
                if IS_WIN:
                    import winsound
                    flags = winsound.SND_FILENAME | winsound.SND_ASYNC
                    if repeat == 0:
                        flags |= winsound.SND_LOOP
                    winsound.PlaySound(path, flags)
                    self.playing = True
            except Exception:  # noqa
                pass
        threading.Thread(target=work, daemon=True).start()

    def stop(self):
        self.playing = False
        if IS_WIN:
            try:
                import winsound
                winsound.PlaySound(None, 0)
            except Exception:  # noqa
                pass


class AlarmToast(tk.Toplevel):
    """Aviso en la esquina de la pantalla cuando termina una descarga."""

    def __init__(self, app, title, detail, path=None, loop=False):
        super().__init__(app.root)
        self.app = app
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=C_ACCENT)
        box = tk.Frame(self, bg=C_CARD, padx=18, pady=14)
        box.pack(fill="both", expand=True, padx=2, pady=2)
        head = tk.Frame(box, bg=C_CARD)
        head.pack(fill="x")
        tk.Label(head, text="⏰  " + title, font=(FONT_SB, fs(11)), bg=C_CARD, fg=C_TEXT,
                 anchor="w").pack(side="left")
        FlatButton(head, "✕", self.close, kind="ghost", size=10, padx=6, pady=0).pack(side="right")
        tk.Label(box, text=trunc(detail, 60), font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w",
                 justify="left").pack(fill="x", pady=(4, 10))
        row = tk.Frame(box, bg=C_CARD)
        row.pack(fill="x")
        FlatButton(row, "Detener alarma", self.close, kind="primary", bold=True, padx=14, pady=5).pack(side="left")
        if path:
            FlatButton(row, "Abrir carpeta", lambda: (open_path(path, select=True), self.close()),
                       padx=12, pady=5).pack(side="left", padx=8)
        self.update_idletasks()
        w, h = max(self.winfo_reqwidth(), app.px(340)), self.winfo_reqheight()
        x = self.winfo_screenwidth() - w - app.px(24)
        y = self.winfo_screenheight() - h - app.px(70)
        self.geometry(f"{w}x{h}+{x}+{y}")
        if not loop:
            self.after(15000, self.close)
        else:
            self.after(120000, self.close)     # por seguridad: se detiene sola a los 2 minutos

    def close(self):
        self.app.alarm.stop()
        try:
            self.destroy()
        except tk.TclError:
            pass


class AlarmDialog(BaseDialog):
    def __init__(self, app):
        super().__init__(app, "Alarma de descargas", 540, 610)
        cfg = app.cfg
        top = tk.Frame(self.body, bg=C_CARD)
        top.pack(fill="x", pady=(2, 6))
        tk.Label(top, text="Alarma encendida", font=(FONT_SB, fs(11)), bg=C_CARD, fg=C_TEXT).pack(side="left")
        self.tg = Toggle(top, app.alarm_on, lambda v: app.set_alarm(v))
        self.tg.pack(side="left", padx=10)
        tk.Label(self.body, text="La alarma empieza apagada cada vez que abres el programa. "
                                 "Enciéndela solo cuando la quieras usar.",
                 font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w", justify="left",
                 wraplength=app.px(480)).pack(fill="x")

        def section(text):
            tk.Label(self.body, text=text, font=(FONT_SB, fs(10)), bg=C_CARD, fg=C_TEXT, anchor="w").pack(
                fill="x", pady=(14, 4))

        def radio(parent, var, val, txt):
            rb = tk.Radiobutton(parent, text=txt, variable=var, value=val, bg=C_CARD, activebackground=C_CARD,
                                fg=C_TEXT, activeforeground=C_TEXT, selectcolor=C_INPUT, font=(FONT, fs(10)),
                                cursor="hand2", command=self.save, anchor="w")
            return rb

        section("Sonido")
        self.var_sound = tk.StringVar(value=cfg.get("alarm_sound", "campana"))
        grid = tk.Frame(self.body, bg=C_CARD)
        grid.pack(fill="x")
        for i, (key, name) in enumerate(ALARM_SOUNDS):
            radio(grid, self.var_sound, key, name).grid(row=i, column=0, sticky="w", pady=1)
            FlatButton(grid, "▶ Probar", lambda k=key: app.alarm.play(k, 1), kind="ghost", size=9,
                       padx=8, pady=1).grid(row=i, column=1, sticky="w", padx=12)
        section("Repetir")
        self.var_rep = tk.IntVar(value=int(cfg.get("alarm_repeat", 3)))
        rr = tk.Frame(self.body, bg=C_CARD)
        rr.pack(fill="x")
        for val, txt in ALARM_REPEATS:
            radio(rr, self.var_rep, val, txt).pack(side="left", padx=(0, 16))
        section("¿Cuándo suena?")
        self.var_when = tk.StringVar(value=cfg.get("alarm_when", "cada"))
        for val, txt in ALARM_WHEN:
            radio(self.body, self.var_when, val, txt).pack(anchor="w")
        FlatButton(self.footer, "Listo", self.close, kind="primary", bold=True, padx=24, pady=7).pack(
            side="right", padx=20, pady=12)
        FlatButton(self.footer, "Detener sonido", app.alarm.stop, kind="ghost", padx=12, pady=7).pack(
            side="right", pady=12)

    def save(self):
        self.app.cfg["alarm_sound"] = self.var_sound.get()
        self.app.cfg["alarm_repeat"] = int(self.var_rep.get())
        self.app.cfg["alarm_when"] = self.var_when.get()
        save_cfg(self.app.cfg)
        self.app.update_alarm_ui()


# ════════════════════════════════════════════════════════════════════
#  ACTUALIZACIÓN AUTOMÁTICA (desde GitHub: minitv-oficial/yaku-studio)
# ════════════════════════════════════════════════════════════════════
UPDATE_BASE = "https://raw.githubusercontent.com/minitv-oficial/yaku-studio/main/"
UPDATE_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Yaku Studio", "actualizacion")


def version_tuple(v):
    try:
        return tuple(int(x) for x in str(v).strip().split("."))
    except ValueError:
        return (0,)


def fetch_url(url, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": f"YakuStudio/{APP_VERSION}",
                                               "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def check_update():
    """Devuelve el contenido de version.json si hay una versión más nueva; si no, None."""
    data = json.loads(fetch_url(UPDATE_BASE + "version.json?t=%d" % int(time.time())).decode("utf-8"))
    if version_tuple(data.get("version")) > version_tuple(APP_VERSION):
        return data
    return None


def download_update(meta):
    """Descarga el código nuevo, comprueba que llegó completo (sha256) y lo deja listo."""
    code = fetch_url(UPDATE_BASE + meta.get("file", "yaku_studio.pyw") + "?v=" + str(meta["version"]), timeout=60)
    if hashlib.sha256(code).hexdigest() != meta.get("sha256"):
        raise RuntimeError("La descarga llegó incompleta o dañada. Inténtalo de nuevo más tarde.")
    compile(code, "yaku_studio.pyw", "exec")          # que sea código válido antes de usarlo
    if FROZEN:
        os.makedirs(UPDATE_DIR, exist_ok=True)
        target = os.path.join(UPDATE_DIR, "yaku_studio.pyw")
    else:
        target = os.path.abspath(__file__)
        try:
            shutil.copy2(target, target + ".anterior")   # copia de seguridad
        except OSError:
            pass
    tmp = target + ".nuevo"
    with open(tmp, "wb") as f:
        f.write(code)
    os.replace(tmp, target)
    return target


def restart_program():
    """Abre de nuevo el programa (ya actualizado)."""
    if FROZEN:
        subprocess.Popen([sys.executable], close_fds=True)
    else:
        exe = sys.executable
        if IS_WIN and os.path.basename(exe).lower() == "python.exe":
            w = os.path.join(os.path.dirname(exe), "pythonw.exe")
            exe = w if os.path.exists(w) else exe
        subprocess.Popen([exe, os.path.abspath(__file__)], close_fds=True)


def run_downloaded_update():
    """Versión .exe: si hay código más nuevo descargado, lo usa. Si falla, sigue con el original."""
    if not FROZEN or os.environ.get("YAKU_UPDATE_RUNNING"):
        return False
    path = os.path.join(UPDATE_DIR, "yaku_studio.pyw")
    bad = os.path.join(UPDATE_DIR, "fallo.txt")
    if not os.path.exists(path):
        return False
    try:
        src = open(path, encoding="utf-8").read()
        m = re.search(r'^APP_VERSION = "([\d.]+)"', src, re.M)
        if not m or version_tuple(m.group(1)) <= version_tuple(APP_VERSION):
            return False
        if os.path.exists(bad) and open(bad, encoding="utf-8").read().strip() == m.group(1):
            return False                                  # esa versión ya falló una vez
    except OSError:
        return False
    os.environ["YAKU_UPDATE_RUNNING"] = "1"
    try:
        import runpy
        runpy.run_path(path, run_name="__main__")
        return True
    except SystemExit:
        return True
    except BaseException:  # noqa
        try:
            with open(bad, "w", encoding="utf-8") as f:
                f.write(m.group(1))
        except OSError:
            pass
        os.environ.pop("YAKU_UPDATE_RUNNING", None)
        return False


def auto_update_ytdlp(cfg, log=None):
    """Actualiza yt-dlp una vez por semana, en silencio."""
    if not cfg.get("auto_ytdlp", True):
        return
    if time.time() - float(cfg.get("ytdlp_last_update", 0)) < 7 * 24 * 3600:
        return
    rc, out, err = run_capture(ytdlp_update_cmd(), timeout=600)
    if rc == 0:
        cfg["ytdlp_last_update"] = time.time()
        save_cfg(cfg)
    if log:
        log("yt-dlp actualizado automáticamente." if rc == 0 else "No se pudo actualizar yt-dlp automáticamente.")


class UpdateDialog(BaseDialog):
    def __init__(self, app, meta):
        super().__init__(app, "Actualización disponible", 520, 360)
        self.meta = meta
        tk.Label(self.body, text=f"Hay una versión nueva de {APP_NAME}", font=(FONT_SB, fs(12)), bg=C_CARD,
                 fg=C_TEXT, anchor="w").pack(fill="x", pady=(4, 2))
        tk.Label(self.body, text=f"Tu versión: {APP_VERSION}     →     Nueva: {meta.get('version')}",
                 font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w").pack(fill="x")
        notes = meta.get("notes") or ""
        if notes:
            t = tk.Text(self.body, height=6, wrap="word", relief="flat", bg=C_SOFT, fg=C_TEXT, font=(FONT, fs(9)),
                        padx=10, pady=8, highlightthickness=0)
            t.insert("1.0", notes)
            t.configure(state="disabled")
            t.pack(fill="both", expand=True, pady=(10, 0))
        self.lbl = tk.Label(self.body, text="", font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w")
        self.lbl.pack(fill="x", pady=(8, 0))
        FlatButton(self.footer, "Más tarde", self.close, padx=18, pady=7).pack(side="right", padx=(6, 20), pady=12)
        self.btn = FlatButton(self.footer, "Actualizar ahora", self.go, kind="primary", bold=True, padx=22, pady=7)
        self.btn.pack(side="right", pady=12)

    def go(self):
        if self.app.busy():
            self.lbl.configure(text="Hay descargas o conversiones en curso. Espera a que terminen.", fg=C_ERR)
            return
        self.btn.set_enabled(False)
        self.lbl.configure(text="Descargando la actualización…", fg=C_MUTED)

        def work():
            try:
                download_update(self.meta)
                self.app.ui(self._done)
            except Exception as e:  # noqa
                msg = f"No se pudo actualizar: {e}"
                self.app.ui(lambda: (self.lbl.configure(text=trunc(msg, 120), fg=C_ERR), self.btn.set_enabled(True)))
        threading.Thread(target=work, daemon=True).start()

    def _done(self):
        self.lbl.configure(text="✔ Listo. Reiniciando…", fg=C_OK)
        self.app.root.after(700, self.app.restart)


# ════════════════════════════════════════════════════════════════════
#  CÓDIGO QR (generador propio, sin librerías; corrección de errores M)
# ════════════════════════════════════════════════════════════════════
_QR_ECC_M = [-1, 10, 16, 26, 18, 24, 16, 18, 22, 22, 26]     # códigos de corrección por bloque (v1-10)
_QR_BLK_M = [-1, 1, 1, 1, 2, 2, 4, 4, 4, 5, 5]               # número de bloques (v1-10)


def _qr_raw_modules(ver):
    r = (16 * ver + 128) * ver + 64
    if ver >= 2:
        n = ver // 7 + 2
        r -= (25 * n - 10) * n - 55
        if ver >= 7:
            r -= 36
    return r


def _qr_data_codewords(ver):
    return _qr_raw_modules(ver) // 8 - _QR_ECC_M[ver] * _QR_BLK_M[ver]


def _rs_mul(x, y):
    z = 0
    for i in reversed(range(8)):
        z = (z << 1) ^ ((z >> 7) * 0x11D)
        z ^= ((y >> i) & 1) * x
    return z


def _rs_divisor(degree):
    res = [0] * (degree - 1) + [1]
    root = 1
    for _ in range(degree):
        for j in range(degree):
            res[j] = _rs_mul(res[j], root)
            if j + 1 < degree:
                res[j] ^= res[j + 1]
        root = _rs_mul(root, 0x02)
    return res


def _rs_remainder(data, divisor):
    res = [0] * len(divisor)
    for b in data:
        factor = b ^ res.pop(0)
        res.append(0)
        for i, coef in enumerate(divisor):
            res[i] ^= _rs_mul(coef, factor)
    return res


def qr_matrix(text):
    """Matriz QR (lista de listas de bool) para un texto corto, como una dirección web."""
    data = text.encode("utf-8")
    ver = next((v for v in range(1, 11) if 4 + (8 if v < 10 else 16) + 8 * len(data) <= _qr_data_codewords(v) * 8), None)
    if ver is None:
        raise ValueError("Texto demasiado largo para el QR")
    bits = [0, 1, 0, 0]
    cc = 8 if ver < 10 else 16
    bits += [(len(data) >> i) & 1 for i in reversed(range(cc))]
    for byte in data:
        bits += [(byte >> i) & 1 for i in reversed(range(8))]
    cap = _qr_data_codewords(ver) * 8
    bits += [0] * min(4, cap - len(bits))
    bits += [0] * (-len(bits) % 8)
    cw = [int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8)]
    pad = 0xEC
    while len(cw) < cap // 8:
        cw.append(pad)
        pad ^= 0xEC ^ 0x11
    # bloques + corrección de errores, intercalados
    nblocks, ecclen = _QR_BLK_M[ver], _QR_ECC_M[ver]
    raw = _qr_raw_modules(ver) // 8
    nshort = nblocks - raw % nblocks
    shortlen = raw // nblocks
    div = _rs_divisor(ecclen)
    blocks, k = [], 0
    for i in range(nblocks):
        dat = cw[k:k + shortlen - ecclen + (0 if i < nshort else 1)]
        k += len(dat)
        ecc = _rs_remainder(dat, div)
        if i < nshort:
            dat.append(0)
        blocks.append(dat + ecc)
    final = []
    for i in range(len(blocks[0])):
        for j, blk in enumerate(blocks):
            if i != shortlen - ecclen or j >= nshort:
                final.append(blk[i])
    # dibujo
    size = ver * 4 + 17
    mod = [[False] * size for _ in range(size)]
    fun = [[False] * size for _ in range(size)]

    def setf(x, y, dark):
        mod[y][x] = dark
        fun[y][x] = True
    for i in range(size):
        setf(6, i, i % 2 == 0)
        setf(i, 6, i % 2 == 0)
    for cx, cy in ((3, 3), (size - 4, 3), (3, size - 4)):
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                x, y = cx + dx, cy + dy
                if 0 <= x < size and 0 <= y < size:
                    setf(x, y, max(abs(dx), abs(dy)) not in (2, 4))
    if ver > 1:
        n = ver // 7 + 2
        step = (ver * 4 + n * 2 + 1) // (n * 2 - 2) * 2
        pos = list(reversed([size - 7 - i * step for i in range(n - 1)] + [6]))
        for i in range(n):
            for j in range(n):
                if (i == 0 and j == 0) or (i == 0 and j == n - 1) or (i == n - 1 and j == 0):
                    continue
                for dy in range(-2, 3):
                    for dx in range(-2, 3):
                        setf(pos[i] + dx, pos[j] + dy, max(abs(dx), abs(dy)) != 1)

    def draw_format(mask):
        d = (0 << 3) | mask          # nivel M = 0
        rem = d
        for _ in range(10):
            rem = (rem << 1) ^ ((rem >> 9) * 0x537)
        fb = ((d << 10) | rem) ^ 0x5412
        gb = lambda i: (fb >> i) & 1 == 1  # noqa: E731
        for i in range(6):
            setf(8, i, gb(i))
        setf(8, 7, gb(6))
        setf(8, 8, gb(7))
        setf(7, 8, gb(8))
        for i in range(9, 15):
            setf(14 - i, 8, gb(i))
        for i in range(8):
            setf(size - 1 - i, 8, gb(i))
        for i in range(8, 15):
            setf(8, size - 15 + i, gb(i))
        setf(8, size - 8, True)
    draw_format(0)
    if ver >= 7:
        rem = ver
        for _ in range(12):
            rem = (rem << 1) ^ ((rem >> 11) * 0x1F25)
        vb = (ver << 12) | rem
        for i in range(18):
            b = (vb >> i) & 1 == 1
            a, c = size - 11 + i % 3, i // 3
            setf(a, c, b)
            setf(c, a, b)
    i = 0
    right = size - 1
    while right >= 1:
        if right == 6:
            right = 5
        for vert in range(size):
            for j in range(2):
                x = right - j
                up = ((right + 1) & 2) == 0
                y = size - 1 - vert if up else vert
                if not fun[y][x] and i < len(final) * 8:
                    mod[y][x] = (final[i >> 3] >> (7 - (i & 7))) & 1 == 1
                    i += 1
        right -= 2
    mask = 2                                 # columnas: x % 3 == 0
    for y in range(size):
        for x in range(size):
            if not fun[y][x] and x % 3 == 0:
                mod[y][x] = not mod[y][x]
    draw_format(mask)
    return mod


def qr_photoimage(text, scale=6, border=4):
    """Imagen de Tk con el código QR."""
    m = qr_matrix(text)
    n = len(m) + 2 * border
    img = tk.PhotoImage(width=n * scale, height=n * scale)
    rows = []
    for y in range(n):
        row = []
        for x in range(n):
            yy, xx = y - border, x - border
            dark = 0 <= yy < len(m) and 0 <= xx < len(m) and m[yy][xx]
            row += ["#000000" if dark else "#FFFFFF"] * scale
        rows += ["{" + " ".join(row) + "}"] * scale
    img.put(" ".join(rows))
    return img


# ════════════════════════════════════════════════════════════════════
#  MODO CELULAR (página web que se abre desde el celular, la PC descarga)
# ════════════════════════════════════════════════════════════════════
def _token(nbytes=18):
    return base64.urlsafe_b64encode(os.urandom(nbytes)).decode().rstrip("=")


def _new_pin():
    return f"{int.from_bytes(os.urandom(4), 'big') % 1000000:06d}"


VIRTUAL_ADAPTERS = ("virtualbox", "vmware", "vethernet", "hyper-v", "wsl", "loopback", "bluetooth",
                    "docker", "vpn", "radmin", "hamachi", "zerotier")


def _ipconfig_adapters():
    """{ip: nombre del adaptador} leyendo 'ipconfig' (Windows, en cualquier idioma)."""
    out = {}
    if not IS_WIN:
        return out
    rc, txt, _ = run_capture(["ipconfig"], timeout=15)
    if rc != 0:
        return out
    name = ""
    for line in txt.splitlines():
        if line and not line[0].isspace():
            name = line.strip().rstrip(":")
        elif "IPv4" in line and ":" in line:
            ip = line.split(":")[-1].strip().split("(")[0].strip()
            if re.match(r"^\d+\.\d+\.\d+\.\d+$", ip):
                out[ip] = name
    return out


def primary_ip():
    """La IP que usa la PC para salir a internet (la del Wi-Fi o cable de casa)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))                  # UDP: no envía nada, solo elige la ruta
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return None


def local_addresses():
    """[(tipo, ip)]: 'wifi' = red de casa (primero la principal), 'tailscale' = fuera de casa.
    Se ignoran las redes virtuales (VirtualBox, VMware, Hyper-V/WSL…), que el celular no puede ver."""
    names = _ipconfig_adapters()
    ips = set(names)
    try:
        for res in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(res[4][0])
    except OSError:
        pass
    main = primary_ip()
    if main:
        ips.add(main)
    out = []
    for ip in ips:
        if ip.startswith(("127.", "169.254.")) or ip == "0.0.0.0":
            continue
        parts = [int(p) for p in ip.split(".")]
        adapter = names.get(ip, "").lower()
        if (parts[0] == 100 and 64 <= parts[1] <= 127) or "tailscale" in adapter:
            out.append(("tailscale", ip))
        elif ip == main or not any(v in adapter for v in VIRTUAL_ADAPTERS):
            if ip != main and parts[0] == 192 and parts[1] == 168 and parts[2] == 56:
                continue                            # red típica de VirtualBox
            out.append(("wifi", ip))
    out.sort(key=lambda t: (t[0] != "wifi", t[1] != main, t[1]))
    return out


PHONE_TMP = os.path.join(tempfile.gettempdir(), "Yaku Studio celular")


def cleanup_phone_files(jobs, max_age=24 * 3600, served_grace=15 * 60):
    """Borra de la PC los videos temporales del celular: 15 min después de guardarlos en el
    celular, o a las 24 horas si nunca se guardaron."""
    now = time.time()
    for it in list(jobs.values()):
        fp = it.filepath
        if getattr(it, "dir", None) != PHONE_TMP or not fp or not os.path.exists(fp):
            continue
        if getattr(it, "served_at", 0) and now - it.served_at > served_grace:
            try:
                os.remove(fp)
                it.status = "✔ Guardado en el celular (borrado de la PC)"
            except OSError:
                pass
    if os.path.isdir(PHONE_TMP):
        for name in os.listdir(PHONE_TMP):
            fp = os.path.join(PHONE_TMP, name)
            try:
                if os.path.isfile(fp) and now - os.path.getmtime(fp) > max_age:
                    os.remove(fp)
            except OSError:
                pass


def mobile_options(info):
    """Opciones sencillas para el celular."""
    vids = {o["key"]: o for o in generic_video_options()}
    auds = {o["key"]: o for o in build_audio_options(info)}
    pick = [
        (vids["best_mp4"], "Video MP4 · máxima calidad", "Recomendado: se ve en cualquier celular"),
        (vids["h720"], "Video MP4 · 720p", "Pesa menos"),
        (vids["best_mkv"], "Video MKV · original", "Máxima calidad (para la PC)"),
        (auds["orig"], "Audio original", auds["orig"]["res"]),
        (auds["mp3_320"], "Audio MP3 · 320 kbps", "Música para cualquier aparato"),
    ]
    return [(dict(o), label, detail) for o, label, detail in pick]


class MobileServer:
    def __init__(self, app):
        self.app = app
        self.httpd = None
        self.tokens = set()
        self.fails = {}                 # ip -> (intentos, bloqueado_hasta)
        self.analyses = {}              # id -> datos del análisis
        self.jobs = {}                  # id -> DLItem
        self.error = ""

    @property
    def running(self):
        return self.httpd is not None

    def start(self):
        if self.httpd:
            return True
        port = int(self.app.cfg.get("mobile_port", 8765))
        try:
            import http.server                    # se carga solo al activar el modo celular
            Handler = make_mobile_handler(http.server.BaseHTTPRequestHandler)
            Handler.srv = self
            self.httpd = http.server.ThreadingHTTPServer(("0.0.0.0", port), Handler)
        except ImportError:
            self.httpd = None
            self.error = ("Esta instalación no incluye lo necesario para el modo celular. "
                          "Instala la versión más reciente desde GitHub (releases).")
            return False
        except OSError as e:
            self.httpd = None
            self.error = f"No se pudo usar el puerto {port}: {e}"
            return False
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

        def janitor(h=self.httpd):
            while self.httpd is h:
                cleanup_phone_files(self.jobs)
                time.sleep(60)
        threading.Thread(target=janitor, daemon=True).start()
        self.error = ""
        return True

    def stop(self):
        h, self.httpd = self.httpd, None
        if h:
            threading.Thread(target=lambda: (h.shutdown(), h.server_close()), daemon=True).start()
        self.tokens.clear()

    def urls(self):
        port = int(self.app.cfg.get("mobile_port", 8765))
        return [(kind, f"http://{ip}:{port}/") for kind, ip in local_addresses()]


def make_mobile_handler(base):
    class MobileHandler(base):
        srv = None
        server_version = "YakuStudio"

        def log_message(self, *a):
            pass

        # ── utilidades ──
        def _send(self, code, body, ctype="application/json; charset=utf-8", headers=None):
            if isinstance(body, (dict, list)):
                body = json.dumps(body, ensure_ascii=False).encode("utf-8")
            elif isinstance(body, str):
                body = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > 100000:
                return {}
            try:
                return json.loads(self.rfile.read(n).decode("utf-8"))
            except ValueError:
                return {}

        def _authed(self):
            for part in (self.headers.get("Cookie") or "").split(";"):
                k, _, v = part.strip().partition("=")
                if k == "yk" and v in self.srv.tokens:
                    return True
            return False

        # ── rutas ──
        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/":
                return self._send(200, MOBILE_HTML.replace("__APP__", APP_NAME), "text/html; charset=utf-8")
            if path == "/icon.png":
                return self._send(200, base64.b64decode(ICON_PNG), "image/png")
            if path == "/manifest.json":
                return self._send(200, {"name": APP_NAME, "short_name": "Yaku", "start_url": "/", "display": "standalone",
                                        "background_color": "#16171B", "theme_color": "#16171B",
                                        "icons": [{"src": "/icon.png", "sizes": "88x88", "type": "image/png"}]})
            if not self._authed():
                return self._send(401, {"error": "pin"})
            if path == "/api/info":
                return self._send(200, {"app": APP_NAME, "version": APP_VERSION, "pc": socket.gethostname()})
            if path == "/api/jobs":
                out = []
                for jid, it in list(self.srv.jobs.items())[::-1]:
                    ready = it.state == "done" and not it.playlist and it.filepath and os.path.exists(it.filepath)
                    out.append({"id": jid, "title": it.title, "state": it.state, "status": it.status,
                                "percent": round(it.percent, 1), "label": it.choice["label"],
                                "size": human_size(os.path.getsize(it.filepath)) if ready else "",
                                "file": f"/f/{jid}" if ready else "", "playlist": bool(it.playlist),
                                "saved": bool(getattr(it, "served_at", 0)),
                                "temp": getattr(it, "dir", None) == PHONE_TMP})
                return self._send(200, out)
            if path.startswith("/f/"):
                it = self.srv.jobs.get(path[3:])
                if not it or it.state != "done" or not it.filepath or not os.path.exists(it.filepath):
                    return self._send(404, {"error": "no existe"})
                if self._send_file(it.filepath) and getattr(it, "dir", None) == PHONE_TMP:
                    it.served_at = time.time()          # se borrará de la PC en 15 minutos
                return None
            return self._send(404, {"error": "no existe"})

        def _send_file(self, fp):
            size = os.path.getsize(fp)
            name = os.path.basename(fp)
            try:
                import mimetypes
                ctype = mimetypes.guess_type(name)[0] or "application/octet-stream"
            except ImportError:
                ctype = "application/octet-stream"
            ascii_name = name.encode("ascii", "ignore").decode() or "video"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(size))
            self.send_header("Content-Disposition",
                             f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{urllib.parse.quote(name)}")
            self.end_headers()
            try:
                with open(fp, "rb") as f:
                    shutil.copyfileobj(f, self.wfile, 1024 * 1024)
            except OSError:                     # el celular cortó la descarga
                return False
            return True

        def do_POST(self):
            path = self.path.split("?")[0]
            data = self._json()
            ip = self.client_address[0]
            if path == "/api/login":
                n, until = self.srv.fails.get(ip, (0, 0))
                if time.time() < until:
                    return self._send(429, {"error": "Demasiados intentos. Espera un minuto."})
                if str(data.get("pin", "")).strip() == str(self.srv.app.cfg.get("mobile_pin", "")):
                    tok = _token(24)
                    self.srv.tokens.add(tok)
                    self.srv.fails.pop(ip, None)
                    return self._send(200, {"ok": True}, headers={
                        "Set-Cookie": f"yk={tok}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Strict"})
                n += 1
                self.srv.fails[ip] = (n, time.time() + 60 if n >= 5 else 0)
                return self._send(403, {"error": "PIN incorrecto"})
            if not self._authed():
                return self._send(401, {"error": "pin"})
            if path == "/api/analyze":
                url = str(data.get("url", "")).strip()
                m = re.search(r"https?://\S+", url)
                if not m:
                    return self._send(400, {"error": "Pega un enlace válido (empieza con http)."})
                url = resolve_url(m.group(0))
                try:
                    info, tv, url, extra = analyze_url(url, self.srv.app.cfg, {})
                except Exception as e:  # noqa
                    return self._send(200, {"error": str(e), "hint": error_hint(str(e))})
                aid = os.urandom(6).hex()
                playlist = info.get("_type") in ("playlist", "multi_video")
                self.srv.analyses[aid] = (url, info, tv, extra, playlist)
                opts = mobile_options(None if playlist else info)
                return self._send(200, {
                    "id": aid, "title": info.get("title") or url, "playlist": playlist,
                    "count": info.get("playlist_count") or len(info.get("entries") or []) if playlist else 0,
                    "duration": fmt_dur(info.get("duration")) if info.get("duration") else "",
                    "uploader": info.get("channel") or info.get("uploader") or "",
                    "thumb": info.get("thumbnail") or "",
                    "options": [{"key": o["key"], "label": lab, "detail": det} for o, lab, det in opts]})
            if path == "/api/download":
                a = self.srv.analyses.get(str(data.get("id", "")))
                if not a:
                    return self._send(400, {"error": "Vuelve a analizar el enlace."})
                url, info, tv, extra, playlist = a
                opts = {o["key"]: (o, lab) for o, lab, _ in mobile_options(None if playlist else info)}
                if data.get("key") not in opts:
                    return self._send(400, {"error": "Opción no válida."})
                choice, lab = opts[data["key"]]
                choice["label"] = lab + " (celular)"
                if playlist:
                    item = DLItem(url, choice, title=info.get("title"), playlist=True, used_tv=tv, extra=extra)
                else:
                    item = DLItem(url, choice, title=info.get("title"), playlist=False, used_tv=tv, extra=extra, info=info)
                if not playlist and not self.srv.app.cfg.get("mobile_keep_copy", False):
                    item.dir = PHONE_TMP                # solo temporal en la PC
                jid = os.urandom(6).hex()
                self.srv.jobs[jid] = item
                self.srv.app.ui(self.srv.app.pages["download"].enqueue, [item])
                return self._send(200, {"id": jid})
            if path == "/api/clear":
                for jid in [j for j, it in self.srv.jobs.items() if it.state in ("done", "error", "cancelled")]:
                    self.srv.jobs.pop(jid, None)
                return self._send(200, {"ok": True})
            return self._send(404, {"error": "no existe"})
    return MobileHandler


MOBILE_HTML = r"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1">
<meta name="theme-color" content="#16171B"><link rel="manifest" href="/manifest.json">
<link rel="apple-touch-icon" href="/icon.png"><link rel="icon" href="/icon.png">
<title>__APP__</title>
<style>
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{margin:0;background:#16171B;color:#E8EAED;font:16px/1.4 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
header{display:flex;align-items:center;gap:10px;padding:16px 18px;background:#1D1E23;border-bottom:1px solid #2C2E35}
header img{width:36px;height:36px;border-radius:9px}
header b{font-size:19px}header small{display:block;color:#9AA0A8;font-size:12px}
main{padding:16px;max-width:560px;margin:auto}
.card{background:#23252B;border:1px solid #2C2E35;border-radius:14px;padding:16px;margin-bottom:14px}
h2{font-size:15px;margin:0 0 10px;color:#C9CDD4;font-weight:600}
input,textarea{width:100%;background:#2B2D34;color:#fff;border:1px solid #3A3D45;border-radius:10px;padding:13px;font:inherit;font-size:16px}
textarea{height:84px;resize:none}
button,.btn{display:block;width:100%;border:0;border-radius:11px;padding:14px;font-size:16px;font-weight:600;
 background:linear-gradient(135deg,#FF2D87,#7B2FF7);color:#fff;margin-top:10px;text-align:center;text-decoration:none}
button.sec{background:#2B2D34;border:1px solid #3A3D45}
button:disabled{opacity:.5}
.err{color:#F87171;font-size:14px;margin-top:8px;white-space:pre-wrap}
.muted{color:#9AA0A8;font-size:13px}
.opt{display:flex;gap:10px;align-items:center;padding:12px;border:1px solid #3A3D45;border-radius:10px;margin-top:8px}
.opt.sel{border-color:#FF2D87;background:#2E2330}.opt input{width:auto}
.opt b{display:block;font-size:15px}.opt span{font-size:12px;color:#9AA0A8}
.thumb{width:100%;border-radius:10px;margin-bottom:10px;display:none}
.job{padding:12px 0;border-top:1px solid #2C2E35}.job:first-child{border-top:0}
.job b{display:block;font-size:14px;word-break:break-word}
.bar{height:6px;background:#33363E;border-radius:4px;overflow:hidden;margin:8px 0}
.bar i{display:block;height:100%;background:linear-gradient(90deg,#FF2D87,#7B2FF7)}
.ok{color:#4ADE80}.bad{color:#F87171}
.spin{display:inline-block;width:16px;height:16px;border:2px solid #555;border-top-color:#fff;border-radius:50%;animation:s 1s linear infinite;vertical-align:-3px;margin-right:6px}
@keyframes s{to{transform:rotate(360deg)}}
.hide{display:none}
</style></head><body>
<header><img src="/icon.png" alt=""><div><b>__APP__</b><small id="pc">Modo celular</small></div></header>
<main>
<div id="login" class="card hide"><h2>Escribe el PIN que aparece en tu PC</h2>
 <input id="pin" type="tel" inputmode="numeric" maxlength="8" placeholder="PIN">
 <button onclick="login()">Entrar</button><div id="lerr" class="err"></div></div>
<div id="app" class="hide">
 <div class="card"><h2>Pega el enlace del video</h2>
  <textarea id="url" placeholder="Mantén presionado aquí y elige «Pegar»"></textarea>
  <button id="bpaste" class="sec hide" onclick="pasteUrl()">Pegar</button>
  <button id="ban" onclick="analyze()">Analizar</button><div id="aerr" class="err"></div></div>
 <div id="res" class="card hide"><img id="thumb" class="thumb" alt="">
  <h2 id="rtitle"></h2><div id="rmeta" class="muted"></div><div id="opts"></div>
  <button id="bdl" onclick="download()">Descargar</button></div>
 <div class="card"><h2>Mis descargas</h2><div id="jobs" class="muted">Todavía no hay descargas.</div>
  <button class="sec" onclick="clearDone()">Limpiar terminadas</button></div>
 <p class="muted" style="text-align:center">La descarga la hace tu PC. Cuando termine, pulsa «Guardar en el celular».</p>
</div></main>
<script>
let cur=null, sel=null, timer=null;
const $=id=>document.getElementById(id);
async function api(p, body){
  const r = await fetch(p, body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  if(r.status===401){show('login');throw new Error('pin');}
  return r.json();
}
function show(w){$('login').classList.toggle('hide',w!=='login');$('app').classList.toggle('hide',w!=='app');}
async function start(){
  try{const i=await api('/api/info');$('pc').textContent='Conectado a '+i.pc;show('app');poll();}catch(e){}
  if(navigator.clipboard&&navigator.clipboard.readText)$('bpaste').classList.remove('hide');
}
async function login(){
  $('lerr').textContent='';
  const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pin:$('pin').value})});
  const j=await r.json(); if(j.ok){start();} else $('lerr').textContent=j.error||'Error';
}
async function pasteUrl(){try{$('url').value=await navigator.clipboard.readText();}catch(e){}}
async function analyze(){
  const u=$('url').value.trim(); if(!u){$('aerr').textContent='Pega un enlace primero.';return;}
  $('aerr').textContent='';$('res').classList.add('hide');$('ban').disabled=true;
  $('ban').innerHTML='<span class="spin"></span>Analizando… (puede tardar unos segundos)';
  try{
    const j=await api('/api/analyze',{url:u});
    if(j.error){$('aerr').textContent=j.error.split('\n').slice(-2).join('\n')+(j.hint?'\n\n'+j.hint:'');return;}
    cur=j; $('rtitle').textContent=j.title;
    $('rmeta').textContent=j.playlist?('Lista con '+j.count+' videos · se guardarán en la PC'):[j.uploader,j.duration].filter(Boolean).join(' · ');
    if(j.thumb){$('thumb').src=j.thumb;$('thumb').style.display='block';}else $('thumb').style.display='none';
    sel=j.options[0].key; drawOpts(); $('res').classList.remove('hide');
  }catch(e){if(e.message!=='pin')$('aerr').textContent='No se pudo conectar con la PC.';}
  finally{$('ban').disabled=false;$('ban').textContent='Analizar';}
}
function drawOpts(){
  $('opts').innerHTML='';
  cur.options.forEach(o=>{const d=document.createElement('label');d.className='opt'+(o.key===sel?' sel':'');
    d.innerHTML='<input type="radio" name="o"'+(o.key===sel?' checked':'')+'><div><b></b><span></span></div>';
    d.querySelector('b').textContent=o.label;d.querySelector('span').textContent=o.detail;
    d.onclick=()=>{sel=o.key;drawOpts();};$('opts').appendChild(d);});
}
async function download(){
  if(!cur)return; $('bdl').disabled=true;
  try{const j=await api('/api/download',{id:cur.id,key:sel}); if(j.error)alert(j.error);
    else{$('res').classList.add('hide');$('url').value='';poll();}}catch(e){}
  $('bdl').disabled=false;
}
async function poll(){
  clearTimeout(timer);
  try{
    const js=await api('/api/jobs'); const box=$('jobs');
    if(!js.length){box.textContent='Todavía no hay descargas.';}
    else{box.innerHTML='';js.forEach(j=>{const d=document.createElement('div');d.className='job';
      const st=j.state==='done'?'<span class="ok">✔ Listo '+j.size+'</span>':(j.state==='error'?'<span class="bad">✘ Error</span>':j.status);
      d.innerHTML='<b></b><div class="muted"></div>'+(j.state==='running'||j.state==='queued'?'<div class="bar"><i style="width:'+j.percent+'%"></i></div>':'')+'<div class="muted st"></div>';
      d.querySelector('b').textContent=j.title;d.querySelector('.muted').textContent=j.label;d.querySelector('.st').innerHTML=st;
      if(j.file){const a=document.createElement('a');a.className='btn';a.href=j.file;a.textContent=j.saved?'⬇ Guardar otra vez':'⬇ Guardar en el celular';a.setAttribute('download','');a.onclick=()=>setTimeout(poll,4000);d.appendChild(a);
        if(j.temp){const n=document.createElement('div');n.className='muted';n.style.marginTop='6px';n.textContent=j.saved?'Se borrará de la PC en unos minutos.':'Solo se guarda en tu celular (la PC lo borra después).';d.appendChild(n);}}
      else if(j.state==='done'&&j.playlist){const p=document.createElement('div');p.className='muted';p.textContent='Guardada en la PC (carpeta de la lista).';d.appendChild(p);}
      box.appendChild(d);});}
    if(js.some(j=>j.state==='running'||j.state==='queued'))timer=setTimeout(poll,1500);
  }catch(e){}
}
async function clearDone(){try{await api('/api/clear',{});poll();}catch(e){}}
start();
</script></body></html>"""


class MobileDialog(BaseDialog):
    """Activar el modo celular y mostrar el QR / PIN."""

    def __init__(self, app):
        super().__init__(app, "Usar desde el celular", 640, 800, resizable=True)
        self.render()

    def render(self):
        self.clear(self.body)
        self.clear(self.footer)
        app, cfg, srv = self.app, self.app.cfg, self.app.mobile
        top = tk.Frame(self.body, bg=C_CARD)
        top.pack(fill="x", pady=(4, 4))
        tk.Label(top, text="Modo celular", font=(FONT_SB, fs(12)), bg=C_CARD, fg=C_TEXT).pack(side="left")
        Toggle(top, srv.running, self.toggle).pack(side="left", padx=12)
        tk.Label(self.body, text="Tu celular se convierte en el control remoto: pegas el enlace en el celular, "
                                 "esta PC descarga el video y luego lo guardas en el celular.",
                 font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, justify="left", anchor="w",
                 wraplength=app.px(560)).pack(fill="x")
        if srv.error:
            tk.Label(self.body, text=srv.error, font=(FONT, fs(9)), bg=C_CARD, fg=C_ERR, anchor="w",
                     wraplength=app.px(560), justify="left").pack(fill="x", pady=(6, 0))
        if srv.running:
            urls = srv.urls()
            if not urls:
                tk.Label(self.body, text="Esta PC no está conectada a ninguna red.", font=(FONT, fs(10)),
                         bg=C_CARD, fg=C_ERR).pack(pady=20)
            else:
                self.var_url = tk.StringVar(value=urls[0][1])
                pick = tk.Frame(self.body, bg=C_CARD)
                pick.pack(fill="x", pady=(10, 4))
                for kind, url in urls:
                    txt = ("En casa (mismo Wi-Fi)" if kind == "wifi" else "Fuera de casa (Tailscale)") + f":  {url}"
                    tk.Radiobutton(pick, text=txt, variable=self.var_url, value=url, bg=C_CARD,
                                   activebackground=C_CARD, fg=C_TEXT, activeforeground=C_TEXT, selectcolor=C_INPUT,
                                   font=(FONT, fs(9)), anchor="w", command=self.draw_qr).pack(fill="x")
                if not any(k == "tailscale" for k, _ in urls):
                    tk.Label(pick, text="Para usarlo fuera de casa, instala Tailscale en esta PC y en el celular.",
                             font=(FONT, fs(8)), bg=C_CARD, fg=C_MUTED, anchor="w").pack(fill="x", pady=(2, 0))
                self.qr_lbl = tk.Label(self.body, bg=C_CARD)
                self.qr_lbl.pack(pady=8)
                self.draw_qr()
                row = tk.Frame(self.body, bg=C_CARD)
                row.pack()
                tk.Label(row, text="PIN:", font=(FONT, fs(12)), bg=C_CARD, fg=C_TEXT).pack(side="left")
                tk.Label(row, text=cfg.get("mobile_pin", ""), font=(FONT_SB, fs(20)), bg=C_CARD,
                         fg=C_ACCENT).pack(side="left", padx=8)
                FlatButton(row, "Cambiar PIN", self.new_pin, kind="ghost", size=9, padx=8, pady=2).pack(side="left")
                tk.Label(self.body, text="1) Escanea el código con la cámara del celular.  2) Escribe el PIN.\n"
                                         "Consejo: en el celular, menú del navegador → «Agregar a pantalla de inicio».",
                         font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, justify="center").pack(pady=(8, 0))
                kc = tk.Frame(self.body, bg=C_CARD)
                kc.pack(fill="x", pady=(10, 0))
                Toggle(kc, cfg.get("mobile_keep_copy", False), self.set_keep).pack(side="left")
                tk.Label(kc, text="Guardar también una copia en esta PC  (apagado: solo queda en el celular)",
                         font=(FONT, fs(9)), bg=C_CARD, fg=C_TEXT).pack(side="left", padx=8)
                hb = tk.Frame(self.body, bg=C_SOFT, padx=12, pady=8)
                hb.pack(fill="x", pady=(10, 0))
                tk.Label(hb, text="¿No abre en el celular?  1) El celular debe estar en el mismo Wi-Fi (o con "
                                  "Tailscale encendido).  2) Pulsa «Permitir en el firewall» y acepta la ventana de Windows.",
                         font=(FONT, fs(9)), bg=C_SOFT, fg=C_TEXT, justify="left", anchor="w",
                         wraplength=app.px(540)).pack(fill="x")
                br = tk.Frame(hb, bg=C_SOFT)
                br.pack(fill="x", pady=(6, 0))
                FlatButton(br, "Permitir en el firewall", self.allow_firewall, kind="outline", padx=10, pady=3).pack(side="left")
                FlatButton(br, "Probar en esta PC", lambda: open_url(self.var_url.get()), padx=10, pady=3).pack(
                    side="left", padx=8)
                self.lbl_fw = tk.Label(hb, text="", font=(FONT, fs(9)), bg=C_SOFT, fg=C_MUTED, anchor="w")
                self.lbl_fw.pack(fill="x")
        else:
            tk.Label(self.body, text="Enciende el modo celular para ver el código QR.\n\nLa primera vez, Windows "
                                     "puede preguntar si permites que Yaku Studio use la red: pulsa «Permitir acceso».",
                     font=(FONT, fs(10)), bg=C_CARD, fg=C_TEXT, justify="center").pack(pady=30)
        FlatButton(self.footer, "Listo", self.close, kind="primary", bold=True, padx=24, pady=7).pack(
            side="right", padx=20, pady=12)

    def draw_qr(self):
        try:
            self._qr = qr_photoimage(self.var_url.get(), scale=max(4, self.app.px(5)))
            self.qr_lbl.configure(image=self._qr)
        except (ValueError, tk.TclError):
            self.qr_lbl.configure(text=self.var_url.get(), image="")

    def toggle(self, on):
        self.app.set_mobile(on)
        self.render()

    def set_keep(self, on):
        self.app.cfg["mobile_keep_copy"] = bool(on)
        save_cfg(self.app.cfg)

    def allow_firewall(self):
        """Abre la ventana de Windows (administrador) para permitir el puerto del modo celular."""
        if not IS_WIN:
            return
        port = int(self.app.cfg.get("mobile_port", 8765))
        rule = (f"advfirewall firewall add rule name=YakuStudio_celular dir=in action=allow "
                f"protocol=TCP localport={port} profile=any")
        ps = f"Start-Process netsh -Verb RunAs -ArgumentList '{rule}'"
        try:
            subprocess.Popen(["powershell", "-NoProfile", "-Command", ps], creationflags=NO_WINDOW)
            self.lbl_fw.configure(text="Acepta la ventana de Windows que aparece (pide permiso de administrador). "
                                       "Luego vuelve a escanear el código.", fg=C_BLUE)
        except OSError as e:
            self.lbl_fw.configure(text=f"No se pudo abrir: {e}", fg=C_ERR)

    def new_pin(self):
        self.app.cfg["mobile_pin"] = _new_pin()
        save_cfg(self.app.cfg)
        self.app.mobile.tokens.clear()
        self.render()


class App:
    NAV = [("download", "⬇", "Descargar video"), ("convert", "⟳", "Convertir video"),
           ("edit", "✂", "Editar video")]

    def __init__(self, root):
        self.root = root
        self.cfg = load_cfg()
        self.uiq = queue.Queue()
        self.scale = max(1.0, root.winfo_fpixels("1i") / 96.0)
        self.theme = apply_theme(self.cfg.get("theme", "sistema"))
        globals()["FONT_DELTA"] = int(self.cfg.get("font_delta", 1))
        self.pages = {}
        self.alarm = AlarmPlayer()
        self.alarm_on = False          # siempre empieza apagada: se enciende a mano
        self.toast = None
        self.mobile = MobileServer(self)
        if self.cfg.get("mobile_enabled"):
            self.mobile.start()

        root.title(APP_NAME)
        root.geometry(f"{self.px(1180)}x{self.px(760)}")
        root.minsize(self.px(1000), self.px(660))
        self._icon()
        self.build_ui()
        root.bind_all("<MouseWheel>", self._wheel)
        root.protocol("WM_DELETE_WINDOW", self.quit)
        add_context_menu(root)
        enable_file_drop(root, lambda files: self.ui(self.on_drop, files))
        root.after(150, lambda: dark_titlebar(root, self.theme == "oscuro"))
        root.after(60, self._pump)
        root.after(2500, self.startup_checks)

    # ── actualizaciones ──
    def startup_checks(self):
        def work():
            if self.cfg.get("auto_update", True):
                try:
                    meta = check_update()
                    if meta:
                        self.ui(UpdateDialog, self, meta)
                except Exception:  # noqa
                    pass                       # sin internet o GitHub no responde: se intenta otro día
            auto_update_ytdlp(self.cfg)
        threading.Thread(target=work, daemon=True).start()

    def check_updates_now(self, on_result):
        def work():
            try:
                meta = check_update()
                self.ui(on_result, meta, None)
            except Exception as e:  # noqa
                self.ui(on_result, None, str(e))
        threading.Thread(target=work, daemon=True).start()

    def restart(self):
        for it in self.pages["download"].items:
            it.cancel = True
            kill_tree(it.holder.get("proc"))
        self.alarm.stop()
        self.mobile.stop()
        save_cfg(self.cfg)
        try:
            restart_program()
        finally:
            self.root.destroy()

    # ── construcción de la interfaz (se repite al cambiar de tema) ──
    def build_ui(self, keep=None):
        root = self.root
        root.configure(bg=C_BG)
        self._style()
        dark_titlebar(root, self.theme == "oscuro")

        side = tk.Frame(root, bg=C_SIDE, width=self.px(230 + 14 * FONT_DELTA))
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Frame(root, bg=C_BORDER, width=1).pack(side="left", fill="y")
        self.content = tk.Frame(root, bg=C_BG)
        self.content.pack(side="left", fill="both", expand=True)

        logo = tk.Frame(side, bg=C_SIDE)
        logo.pack(fill="x", padx=18, pady=(22, 26))
        size = min(LOGO_PNG, key=lambda k: abs(k - self.px(44)))
        try:
            self._logo = tk.PhotoImage(data=LOGO_PNG[size])
            tk.Label(logo, image=self._logo, bg=C_SIDE).pack(side="left")
        except tk.TclError:
            tk.Label(logo, text="▶", font=(FONT_SB, fs(18)), bg=C_PURPLE, fg="white", width=3).pack(side="left")
        tk.Label(logo, text=APP_NAME, font=(FONT_SB, fs(15)), bg=C_SIDE, fg=C_TEXT,
                 anchor="w").pack(side="left", padx=10)

        self.nav = {}
        for key, icon, text in self.NAV:
            self._nav_item(side, key, icon, text)
        tk.Frame(side, bg=C_SIDE).pack(fill="both", expand=True)
        # Alarma (encima del botón de tema)
        al = tk.Frame(side, bg=C_SIDE)
        al.pack(fill="x", padx=26, pady=(0, 2))
        lbl_al = tk.Label(al, text="⏰  Alarma", font=(FONT, fs(10)), bg=C_SIDE, fg=C_TEXT, cursor="hand2")
        lbl_al.pack(side="left")
        lbl_al.bind("<Button-1>", lambda e: self.open_alarm())
        self.tg_alarm = Toggle(al, self.alarm_on, self.set_alarm)
        self.tg_alarm.pack(side="left", padx=8)
        FlatButton(al, "▾", self.open_alarm, kind="ghost", size=11, padx=6, pady=0).pack(side="left")
        self.lbl_alarm = tk.Label(side, font=(FONT, fs(8)), bg=C_SIDE, fg=C_MUTED, anchor="w", cursor="hand2")
        self.lbl_alarm.pack(fill="x", padx=30, pady=(0, 8))
        self.lbl_alarm.bind("<Button-1>", lambda e: self.open_alarm())
        self.update_alarm_ui()
        dark = self.theme == "oscuro"
        self.btn_theme = FlatButton(side, "☀  Tema claro" if dark else "☾  Tema oscuro", self.toggle_theme,
                                    kind="ghost", size=10, padx=12, pady=6)
        self.btn_theme.pack(fill="x", padx=26, pady=(0, 8))
        hsep(side).pack(fill="x", padx=16)
        self._nav_item(side, "settings", "⚙", "Ajustes", bottom=True)

        old = keep or {}
        self.pages = {
            "download": DownloadPage(self.content, self),
            "convert": ConvertPage(self.content, self),
            "edit": EditPage(self.content, self),
            "settings": SettingsPage(self.content, self),
        }
        for key in ("download", "convert"):
            if key in old:
                self.pages[key].items = [i for i in old[key] if i.state not in ("running", "queued")]
                self.pages[key].rebuild()
        self.show(getattr(self, "current", "download"))

    def busy(self):
        return (any(i.state in ("running", "queued") for i in self.pages["download"].items)
                or any(i.state in ("running", "queued") for i in self.pages["convert"].items)
                or self.pages["edit"].busy)

    def rebuild_ui(self):
        """Vuelve a dibujar la ventana (al cambiar tema o tamaño de letra)."""
        if self.busy():
            messagebox.showinfo(APP_NAME, "Hay descargas o conversiones en curso.\n"
                                          "El cambio se aplicará cuando vuelvas a abrir el programa.",
                                parent=self.root)
            return
        keep = {k: list(self.pages[k].items) for k in ("download", "convert")}
        for w in self.root.winfo_children():
            w.destroy()
        ScrollFrame.registry.clear()
        self.theme = apply_theme(self.cfg.get("theme", "sistema"))
        globals()["FONT_DELTA"] = int(self.cfg.get("font_delta", 1))
        self.build_ui(keep)

    def set_theme(self, mode):
        self.cfg["theme"] = mode
        save_cfg(self.cfg)
        if resolve_theme(mode) != self.theme:
            self.rebuild_ui()

    def set_font_delta(self, delta):
        self.cfg["font_delta"] = int(delta)
        save_cfg(self.cfg)
        if int(delta) != FONT_DELTA:
            self.rebuild_ui()

    # ── modo celular ──
    def set_mobile(self, on):
        self.cfg["mobile_enabled"] = bool(on)
        if on:
            if not self.cfg.get("mobile_pin"):
                self.cfg["mobile_pin"] = _new_pin()
            self.mobile.start()
        else:
            self.mobile.stop()
        save_cfg(self.cfg)

    def open_mobile(self):
        MobileDialog(self)

    # ── alarma ──
    def set_alarm(self, on):
        self.alarm_on = bool(on)
        if not on:
            self.alarm.stop()
        self.update_alarm_ui()

    def update_alarm_ui(self):
        try:
            self.tg_alarm.value = self.alarm_on
            self.tg_alarm.draw()
            name = dict(ALARM_SOUNDS).get(self.cfg.get("alarm_sound", "campana"), "Campana")
            self.lbl_alarm.configure(text=f"Encendida · {name}" if self.alarm_on else "Apagada",
                                     fg=C_BLUE if self.alarm_on else C_MUTED)
        except (tk.TclError, AttributeError):
            pass

    def open_alarm(self):
        AlarmDialog(self)

    def download_finished(self, it):
        if not self.alarm_on:
            return
        items = self.pages["download"].items
        if self.cfg.get("alarm_when", "cada") == "todas":
            if any(i.state in ("queued", "running") for i in items):
                return
            n = sum(1 for i in items if i.state == "done")
            title, detail = "Terminaron todas las descargas", f"{n} descarga(s) completada(s)"
        else:
            title, detail = "Descarga terminada", it.title
        self.ring(title, detail, it.filepath)

    def ring(self, title, detail, path=None):
        rep_n = int(self.cfg.get("alarm_repeat", 3))
        self.alarm.stop()
        self.alarm.play(self.cfg.get("alarm_sound", "campana"), rep_n)
        if self.toast:
            try:
                self.toast.destroy()
            except tk.TclError:
                pass
        self.toast = AlarmToast(self, title, detail, path, loop=(rep_n == 0))

    def toggle_theme(self):
        self.set_theme("claro" if self.theme == "oscuro" else "oscuro")

    def on_drop(self, files):
        """Archivos arrastrados desde el Explorador."""
        if self.current == "edit":
            self.pages["edit"].drop(files)
            return
        if self.current != "convert":
            self.show("convert")
        self.pages["convert"].add_paths(files)

    def px(self, n):
        return int(n * self.scale)

    def _icon(self):
        ico = os.path.join(APP_DIR, "icon.ico")
        if IS_WIN and os.path.exists(ico):
            try:
                self.root.iconbitmap(default=ico)
                return
            except tk.TclError:
                pass
        try:
            self._img = tk.PhotoImage(data=ICON_PNG)
            self.root.iconphoto(True, self._img)
        except tk.TclError:
            pass

    def _style(self):
        r = self.root
        r.option_add("*Font", (FONT, fs(10)))
        for opt, val in (("*Entry.background", C_INPUT), ("*Entry.foreground", C_TEXT),
                         ("*Entry.insertBackground", C_TEXT), ("*Entry.selectBackground", C_ACCENT),
                         ("*Entry.selectForeground", "white"),
                         ("*Text.background", C_INPUT), ("*Text.foreground", C_TEXT),
                         ("*Text.insertBackground", C_TEXT), ("*Text.selectBackground", C_ACCENT),
                         ("*Text.selectForeground", "white"),
                         ("*Listbox.background", C_INPUT), ("*Listbox.foreground", C_TEXT),
                         ("*Radiobutton.foreground", C_TEXT), ("*Radiobutton.activeForeground", C_TEXT),
                         ("*TCombobox*Listbox.background", C_INPUT),
                         ("*TCombobox*Listbox.foreground", C_TEXT),
                         ("*TCombobox*Listbox.selectBackground", C_ACCENT),
                         ("*TCombobox*Listbox.selectForeground", "white")):
            r.option_add(opt, val)
        st = ttk.Style()
        try:
            st.theme_use("clam")
        except tk.TclError:
            pass
        st.configure("Red.Horizontal.TProgressbar", troughcolor=C_TROUGH, background=C_ACCENT,
                     bordercolor=C_TROUGH, lightcolor=C_ACCENT, darkcolor=C_ACCENT, thickness=6)
        st.configure("Vertical.TScrollbar", troughcolor=C_BG, background=C_SCROLL, bordercolor=C_BG,
                     arrowcolor=C_MUTED, lightcolor=C_SCROLL, darkcolor=C_SCROLL)
        st.map("Vertical.TScrollbar", background=[("active", C_ARROW)])
        st.configure("TCombobox", fieldbackground=C_INPUT, background=C_INPUT, foreground=C_TEXT,
                     bordercolor=C_BORDER, arrowcolor=C_MUTED, padding=4,
                     lightcolor=C_INPUT, darkcolor=C_INPUT)
        st.map("TCombobox", fieldbackground=[("readonly", C_INPUT)], foreground=[("readonly", C_TEXT)],
               selectbackground=[("readonly", C_INPUT)], selectforeground=[("readonly", C_TEXT)],
               background=[("readonly", C_INPUT)])

    def _nav_item(self, parent, key, icon, text, bottom=False):
        row = tk.Frame(parent, bg=C_SIDE, cursor="hand2")
        row.pack(fill="x", padx=14, pady=(2, 14 if bottom else 2))
        ic = tk.Label(row, text=icon, font=(FONT, fs(13)), bg=C_SIDE, fg=C_TEXT, width=2)
        ic.pack(side="left", padx=(12, 6), pady=9)
        lb = tk.Label(row, text=text, font=(FONT, fs(11)), bg=C_SIDE, fg=C_TEXT, anchor="w")
        lb.pack(side="left", fill="x", expand=True)
        for w in (row, ic, lb):
            w.bind("<Button-1>", lambda e, k=key: self.show(k))
            w.bind("<Enter>", lambda e, k=key: self._nav_hover(k, True))
            w.bind("<Leave>", lambda e, k=key: self._nav_hover(k, False))
        self.nav[key] = (row, ic, lb)

    def _nav_hover(self, key, on):
        if key == getattr(self, "current", None):
            return
        bg = C_NAVHOV if on else C_SIDE
        for w in self.nav[key]:
            w.configure(bg=bg)

    def show(self, key):
        self.current = key
        for k, (row, ic, lb) in self.nav.items():
            active = k == key
            bg = C_ACCENT_L if active else C_SIDE
            fg = C_ACCENT if active else C_TEXT
            for w in (row, ic, lb):
                w.configure(bg=bg)
            ic.configure(fg=fg)
            lb.configure(fg=fg, font=(FONT_SB if active else FONT, fs(11)))
        for k, page in self.pages.items():
            if k == key:
                page.pack(fill="both", expand=True)
            else:
                page.pack_forget()

    def ui(self, fn, *args):
        self.uiq.put((fn, args))

    def _pump(self):
        for _ in range(300):
            try:
                fn, args = self.uiq.get_nowait()
            except queue.Empty:
                break
            try:
                fn(*args)
            except tk.TclError:
                pass
            except Exception as e:  # noqa
                if sys.stderr:
                    print("UI error:", e, file=sys.stderr)
        self.root.after(60, self._pump)

    def _wheel(self, e):
        try:
            w = self.root.winfo_containing(e.x_root, e.y_root)
        except (tk.TclError, KeyError):
            return
        while w is not None:
            sf = ScrollFrame.registry.get(str(w))
            if sf:
                sf.scroll(e.delta)
                return
            w = getattr(w, "master", None)

    def quit(self):
        if self.busy() and not messagebox.askyesno(APP_NAME, "Hay tareas en curso. ¿Salir de todas formas?",
                                                   parent=self.root):
            return
        for it in self.pages["download"].items:
            it.cancel = True
            kill_tree(it.holder.get("proc"))
        for it in self.pages["convert"].items:
            it.cancel = True
            kill_tree(it.holder.get("proc"))
        kill_tree(self.pages["edit"].holder.get("proc"))
        self.alarm.stop()
        self.mobile.stop()
        save_cfg(self.cfg)
        self.root.destroy()


def main():
    if run_downloaded_update():
        return
    if IS_WIN:
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa
            pass
        try:
            # Para que la barra de tareas muestre el logo de Yaku Studio y no el de Python
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("YakuStudio.App")
        except Exception:  # noqa
            pass
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
