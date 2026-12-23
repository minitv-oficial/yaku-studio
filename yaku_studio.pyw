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
APP_VERSION = "2026.12.23.1"     # se compara con version.json en GitHub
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


VIDEO_EXTS = (".mp4", ".mkv", ".mov", ".avi", ".webm", ".wmv", ".flv", ".m4v", ".mpg", ".mpeg", ".ts",
              ".3gp", ".3g2", ".mts", ".m2ts", ".m2t", ".vob", ".ogv", ".asf", ".divx", ".xvid", ".f4v",
              ".mpe", ".rm", ".rmvb", ".mxf", ".dv", ".qt")
MEDIA_EXTS = VIDEO_EXTS + (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wma", ".aiff", ".amr")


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
    44: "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",
    66: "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",
    88: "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",
}
# Ícono de la ventana (Y blanca sobre fondo de color)
ICON_PNG = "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"

# Íconos para instalar la app del celular (192 y 512 px)
PWA_ICONS = {
    192: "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",
    512: "iVBORw0KGgoAAAANSUhEUgAAAgAAAAIACAMAAADDpiTIAAADAFBMVEXgptsiHF/XYaHf1uivKbDMmi7um6nWJ5pkWSctJZcYJi5cGLyojimigmsdZd0ihLdYIEhYn9ulm+HhqivIU1GiYzHWbcZcgZqobt7jN3c0KbDYUllGHK0IUKtgJNGJZiqjUEbIg0ghSx+qze//qlU4MNEAVf8NV89rGCUpInhcTdiKHcyxbqb/fwDKZjj/VVX//39DGaCqVVW7WEYAUZqjng3/qgAXH41/f39Vqv/BmysBdH2BgYZVAP9qf5JVqqqqqlVIGMS7YTm7izmknqQdYbZ6kbzAYTLhaj01KcMA/wBVVap/f/+NO0alO1Ddkl+/k3+qqqrAS1EAAAD8/PxUBeHyJKtqCdn+Zkv9SHD6NopZBdz+WVf4K5hwFdsFePb+dzQwN/D+py7+mDMEh/P9VWkNZvYpRvL+tyoXWPX+hzBRFuQHlu75iE79d09tJ+PzRoyLFtVkF+FKJuY3Ke/6Z2zVJ6z+bDz4k0f8PXx1NuX0dmrvVYlJNuYdTPUweekuh+YkVPHkHrnaHLcql+NNltNPiNhvWNaNI9rohWeFSOdpJNuMV+iOScmOV8luds5vZ9RshcpYFdfXOqrWiXSXZutUd9r+wSmwk49NaONjDeDjOqKNlah8Q+eLZsakee7QkXE5l9xVAKoToezpZYREd+KoGtCCOOTIh4ezi5N1StXXRKepItJZaNx1l7fTeYmBKeGVdrqGdsNaKN3TI8U2E5NnlcYqoeM9HO2IDtH56PX/AP/VHMI3DJbt1vCccuyqg/B/AH8AAP8AAH///wBDQeqRh7N/AP8A///lIcGclJ0Aqv/hHcEAd8vcfXv/AACEg8L/f39SJzinZ7ibab3gdy0vFFUxZ+pWI0dYW9zZJ5h/fwDgRKD///88it6vRrntx+sAHQRzOM/cdDHPVqrdpyvjk2Kpda3Ck4L2S1daW+KtVrcAbMsAf/9BhOB////glSg6oN3ghSgGhsOJOcehVMLehikCKAVKGrPlc4cDOQdTF8TemCiiS8KliaLbbTe14D6IAAABAHRSTlP/I///9Zr/7CJiFOFcoeqEHf//zqRX/4r/4JTTmV3sNF6wFP8D3AOmFEj/6f8CnAMCcgOPHBQDKAIDbwmUA4gDA7OCg/+G/3TatwEDAi1U/f8DegD//v7+/v7+/v7+/v7+/v7+/v7+/v7+/v7+///+//7+/v7//v7+/v7///7+///+///+/v///v///v////////3//////v7////+/////v4D/v///////////v/+//////7+TP7/////Af9M////AgECAf//AgH//gP/hv8B/wIZ///JGf8d//cC/wH///8J/8j/yf///v7//4QC/wLK/8mE///JDK7/CtXJ///Ji+9+2wAAUY5JREFUeNrtnQmAXMV551sjkECwhMMQjDF4IbFxfIHvxJvYyW6ySXaT7G5rzpZac6g1GrXm0EhzaHQhcYpBHC0J8NjihoAVG2PMIYkIEDJHTIyxsTGXERgf2IttvCYC2Y636p313qvjq6qvXrfi+TzTc0jI0vx/9V31Vb1Ccdp+p60w/SOYBmDapgGYtmkApm0agGmbBmDapgGYtmkA8rA9WXswYZlvkO886H3vgQf83//AA/SzXeR1V2x7dgmM/C76Gx+IPvO/F/+y96vedx544IHgD30gNOZ70ffD/z765cRvZ/5/H99F3h4X2u8OAFS7hx++/k8fnl55Sdv1xAc+8IEPPvHAx4k9/h8QgD3XE0uovv/A/v37X5zj2YwZ5G3GjG9/+9szAvu2//Zt/9PIyDeC3/Rtz/yP8deskT83+A1HH330jBlH0w/f+Q55+47/8ejvfOM7wRdnkP99g/6K97X3C0d7v/sb3/jGd/z/iH7T/y++ERj54gz6Sj+lnx19BvlPyG864wz6h53xjTOODn/nN8LP5kTfmRPYab7tz+DwwQ9+MCcQnAPwIKP8fiLVxz521lknn/zGEYH9KrRTTjmlnLLMN+JvktfwP3jPMmrvIUZfLnzPew55zyFJm+3b6Ch5IxZ/9gyx2eSN2jOezWdtNucL/8Ps2cLfN39+R2jen9sxe+VK8uGtb1351qy9zbe3ePaOv//7v/u7Uw877LToZ/fEB54446AGgLh77+Pfznn3nXeeRVWv1ahmw6EForZmjH6vLLJlHLvwQvJ24T+x9uXYHn20Bc+Ixt4L3zr0bOXKdvKWMMLDh97xjnccdiCg4ImPH5QAPPjwLu/jjMPPOuuNX9WI8rHgWZucHJwk79Qmy/TTyfKw9+FCTUvpPxqZreZwg8juSe9bu/eSsUrlbW/5PwSDICaccVAB8KC/8F+ccdLJbySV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",
}

TV_ARGS = ["--extractor-args", "youtube:player_js_variant=tv"]
PROG_TMPL = ("download:[PROG]%(progress._percent_str)s|%(progress._speed_str)s|"
             "%(progress._eta_str)s|%(progress._total_bytes_str)s|"
             "%(progress._total_bytes_estimate_str)s")
PROG_TMPL += "|%(progress.downloaded_bytes)s"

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
    "mobile_https_url": "",     # dirección https de Tailscale (app instalable)
    "mobile_sessions": [],      # celulares que ya pusieron el PIN (huellas)
    "tray_close": True,         # la X lo deja funcionando junto al reloj (Windows)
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
        "fps": (v.get("r_frame_rate") or v.get("avg_frame_rate")) if v else None,
        "pix_fmt": v.get("pix_fmt") if v else None,
        "vprofile": v.get("profile") if v else None,
        "vtag": v.get("codec_tag_string") if v else None,
        "color": {k: v.get(k) for k in ("color_primaries", "color_transfer", "color_space", "color_range")
                  if v and v.get(k) and v.get(k) != "unknown"} if v else {},
        "sample_rate": a.get("sample_rate") if a else None,
        "channels": a.get("channels") if a else None,
        "abitrate": int(a.get("bit_rate") or 0) if a else 0,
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


def keep_container(ext, vcodec_out="h264"):
    """Misma extensión que el original, salvo que no admita el códec (WebM no admite H.264)."""
    ext = (ext or ".mp4").lower()
    if ext in (".webm",) and vcodec_out in ("h264", "hevc"):
        return ".mkv"
    if ext not in (".mp4", ".mkv", ".mov", ".m4v", ".ts", ".webm", ".avi"):
        return ".mp4"
    return ext


def exact_video_args(info):
    """Recodifica con calidad máxima (visualmente idéntica) y el MISMO formato: resolución, fotogramas
    por segundo, color y tipo de códec del original. No escala ni cambia nada más."""
    vc = (info or {}).get("vcodec") or "h264"
    pix = (info or {}).get("pix_fmt") or "yuv420p"
    if vc == "hevc":
        args = ["-c:v", "libx265", "-preset", "medium", "-crf", "16", "-x265-params", "log-level=error"]
        if not pix.startswith(("yuv420p", "yuv422p", "yuv444p")):
            pix = "yuv420p"
    else:
        args = ["-c:v", "libx264", "-preset", "medium", "-crf", "15"]
        if pix not in ("yuv420p", "yuv422p", "yuv444p", "yuvj420p"):
            pix = "yuv420p"
    args += ["-pix_fmt", pix]
    names = {"color_primaries": "-color_primaries", "color_transfer": "-color_trc",
             "color_space": "-colorspace", "color_range": "-color_range"}
    for k, v in ((info or {}).get("color") or {}).items():
        args += [names[k], v]
    return args


# Contenedores que ffmpeg no adivina por la extensión
FORMAT_BY_EXT = {".divx": "avi", ".xvid": "avi", ".mts": "mpegts", ".m2ts": "mpegts", ".m2t": "mpegts",
                 ".vob": "vob", ".mpe": "mpeg", ".mpg": "mpeg", ".mpeg": "mpeg", ".f4v": "mp4", ".3g2": "3g2",
                 ".asf": "asf", ".ogv": "ogg", ".qt": "mov", ".dv": "dv"}


def out_format_args(dst):
    f = FORMAT_BY_EXT.get(os.path.splitext(dst)[1].lower())
    return ["-f", f] if f else []


# Qué contenedores admiten cada tipo de video
CODEC_CONTAINERS = {
    "h264": (".mp4", ".m4v", ".mov", ".qt", ".mkv", ".ts", ".mts", ".m2ts", ".m2t", ".flv", ".f4v", ".3gp", ".3g2", ".avi"),
    "hevc": (".mp4", ".m4v", ".mov", ".qt", ".mkv", ".ts", ".mts", ".m2ts", ".m2t"),
    "vp9": (".webm", ".mkv", ".mp4"), "vp8": (".webm", ".mkv"), "av1": (".mp4", ".mkv", ".webm"),
    "mpeg4": (".avi", ".divx", ".xvid", ".mp4", ".m4v", ".mov", ".mkv", ".3gp"),
    "mpeg2video": (".mpg", ".mpeg", ".mpe", ".vob", ".ts", ".mts", ".m2ts", ".m2t", ".mkv", ".mxf"),
    "mpeg1video": (".mpg", ".mpeg", ".mpe", ".mkv"),
    "wmv2": (".wmv", ".asf", ".avi", ".mkv"), "msmpeg4v3": (".avi", ".divx", ".mkv"),
    "flv1": (".flv", ".mkv"), "mjpeg": (".avi", ".mov", ".qt", ".mkv"),
    "theora": (".ogv", ".ogg", ".mkv"), "prores": (".mov", ".qt", ".mkv"), "dvvideo": (".dv", ".mov", ".avi", ".mkv"),
}
PRORES_PROFILES = {"proxy": "0", "lt": "1", "standard": "2", "hq": "3", "4444": "4", "4444 xq": "5", "4444xq": "5"}


def audio_args_for(ext, kbps=0):
    """Códec de audio adecuado para ese contenedor, en alta calidad."""
    ext = ext.lower()
    if ext in (".wmv", ".asf"):
        return ["-c:a", "wmav2", "-b:a", "192k"]
    if ext in (".ogv", ".ogg"):
        return ["-c:a", "libvorbis", "-q:a", "7"]
    if ext == ".webm":
        return ["-c:a", "libopus", "-b:a", "192k"]
    if ext in (".mpg", ".mpeg", ".mpe"):
        return ["-c:a", "mp2", "-b:a", "384k"]
    if ext == ".vob":
        return ["-c:a", "ac3", "-b:a", "384k"]
    if ext in (".avi", ".divx", ".xvid"):
        return ["-c:a", "libmp3lame", "-b:a", "320k"]
    if ext == ".dv":
        return ["-c:a", "pcm_s16le", "-ar", "48000"]
    return ["-c:a", "aac", "-b:a", f"{max(192, (kbps or 0) // 1000)}k"]


# Qué audios admite cada contenedor (mkv admite todos)
AUDIO_OK = {
    ".webm": ("opus", "vorbis"), ".ogv": ("vorbis", "opus", "flac"), ".ogg": ("vorbis", "opus", "flac"),
    ".wmv": ("wmav2", "wmav1"), ".asf": ("wmav2", "wmav1"),
    ".mpg": ("mp2", "ac3", "mp3"), ".mpeg": ("mp2", "ac3", "mp3"), ".mpe": ("mp2", "ac3", "mp3"), ".vob": ("ac3", "mp2"),
    ".flv": ("aac", "mp3"), ".f4v": ("aac", "mp3"), ".3gp": ("aac",), ".3g2": ("aac",),
    ".mp4": ("aac", "mp3", "ac3", "eac3", "alac", "opus", "flac"), ".m4v": ("aac", "mp3", "ac3", "eac3", "alac"),
    ".mov": ("aac", "mp3", "ac3", "alac", "pcm_s16le", "pcm_s24le", "pcm_s16be"), ".qt": ("aac", "mp3", "alac", "pcm_s16le"),
    ".avi": ("mp3", "ac3", "pcm_s16le", "mp2"), ".divx": ("mp3", "ac3", "pcm_s16le", "mp2"),
    ".xvid": ("mp3", "ac3", "pcm_s16le", "mp2"),
    ".ts": ("aac", "mp3", "ac3", "eac3", "mp2"), ".mts": ("aac", "mp3", "ac3", "eac3", "mp2"),
    ".m2ts": ("aac", "mp3", "ac3", "eac3", "mp2"), ".m2t": ("aac", "mp3", "ac3", "eac3", "mp2"),
    ".dv": ("pcm_s16le",),
}
ISO_EXTS = (".mp4", ".m4v", ".mov", ".qt", ".3gp", ".3g2")    # aquí el audio se puede copiar al cortar exacto


def audio_same_args(info, ext):
    """El MISMO tipo de audio del original, en alta calidad (si el contenedor lo admite)."""
    ac = (info or {}).get("acodec") or ""
    k = ((info or {}).get("abitrate") or 0) // 1000
    ext = ext.lower()
    table = {"aac": ["-c:a", "aac", "-b:a", f"{max(192, k)}k"], "mp3": ["-c:a", "libmp3lame", "-b:a", "320k"],
             "ac3": ["-c:a", "ac3", "-b:a", f"{max(384, min(k, 640))}k"],
             "eac3": ["-c:a", "eac3", "-b:a", f"{max(384, min(k, 1536))}k"],
             "opus": ["-c:a", "libopus", "-b:a", f"{max(160, k)}k"], "vorbis": ["-c:a", "libvorbis", "-q:a", "7"],
             "flac": ["-c:a", "flac"], "alac": ["-c:a", "alac"], "mp2": ["-c:a", "mp2", "-b:a", f"{max(256, k)}k"],
             "wmav2": ["-c:a", "wmav2", "-b:a", f"{max(192, k)}k"], "wmav1": ["-c:a", "wmav2", "-b:a", f"{max(192, k)}k"]}
    if ac.startswith("pcm_"):
        table[ac] = ["-c:a", ac]
    args = table.get(ac)
    allowed = AUDIO_OK.get(ext)
    out_codec = {"wmav1": "wmav2"}.get(ac, ac)
    if args and (allowed is None or out_codec in allowed):
        return args
    return audio_args_for(ext, (info or {}).get("abitrate"))


def same_format_plan(info, ext):
    """Cómo guardar «en el mismo formato» que el original: mismo tipo de video y contenedor,
    calidad máxima. Devuelve {"code", "vargs", "ext"}."""
    info = info or {}
    vc = info.get("vcodec") or "h264"
    ext = (ext or ".mp4").lower()
    pix = info.get("pix_fmt") or "yuv420p"
    color = []
    names = {"color_primaries": "-color_primaries", "color_transfer": "-color_trc",
             "color_space": "-colorspace", "color_range": "-color_range"}
    for k, v in (info.get("color") or {}).items():
        color += [names[k], v]
    if vc == "hevc":
        code = "hevc"
        vargs = ["-c:v", "libx265", "-preset", "medium", "-crf", "16", "-x265-params", "log-level=error",
                 "-pix_fmt", pix if pix.startswith(("yuv420p", "yuv422p", "yuv444p")) else "yuv420p"] + color
    elif vc == "vp9":
        code, vargs = "vp9", ["-c:v", "libvpx-vp9", "-crf", "18", "-b:v", "0", "-row-mt", "1",
                              "-deadline", "good", "-cpu-used", "3"] + color
    elif vc == "vp8":
        code, vargs = "vp8", ["-c:v", "libvpx", "-crf", "6", "-b:v", "30M", "-deadline", "good", "-cpu-used", "2"]
    elif vc == "av1":
        code, vargs = "av1", ["-c:v", "libsvtav1", "-crf", "24", "-preset", "8"] + color
    elif vc == "mpeg4":
        tag = (info.get("vtag") or "").upper()
        code, vargs = "mpeg4", ["-c:v", "mpeg4", "-q:v", "1"] + (["-vtag", tag] if tag in ("XVID", "DX50", "DIVX", "FMP4") else [])
    elif vc in ("mpeg2video", "mpeg1video"):
        code, vargs = vc, ["-c:v", vc, "-q:v", "1"]
    elif vc in ("wmv1", "wmv2", "wmv3", "vc1"):
        code, vargs = "wmv2", ["-c:v", "wmv2", "-q:v", "1"]
    elif vc in ("msmpeg4v3", "msmpeg4v2", "msmpeg4v1"):
        code, vargs = "msmpeg4v3", ["-c:v", "msmpeg4", "-q:v", "1"]
    elif vc == "flv1":
        code, vargs = "flv1", ["-c:v", "flv", "-q:v", "1"]
    elif vc == "mjpeg":
        code, vargs = "mjpeg", ["-c:v", "mjpeg", "-q:v", "1"]
    elif vc == "theora":
        code, vargs = "theora", ["-c:v", "libtheora", "-q:v", "10"]
    elif vc == "prores":
        prof = PRORES_PROFILES.get(str(info.get("vprofile") or "").lower(), "3")
        code, vargs = "prores", ["-c:v", "prores_ks", "-profile:v", prof]
    else:                                   # h264 y todo lo demás (h263, rv40, etc.)
        p = pix if pix in ("yuv420p", "yuv422p", "yuv444p", "yuvj420p") else "yuv420p"
        code, vargs = "h264", ["-c:v", "libx264", "-preset", "medium", "-crf", "15", "-pix_fmt", p] + color
    if ext not in CODEC_CONTAINERS.get(code, ()):
        ext = ".mp4" if code == "h264" else ".mkv"
    if code == "hevc" and ext in (".mp4", ".m4v", ".mov", ".qt"):
        vargs = vargs + ["-tag:v", "hvc1"]
    return {"code": code, "vargs": vargs, "ext": ext}


MP4_FALLBACK = {"code": "h264", "ext": ".mp4",
                "vargs": ["-c:v", "libx264", "-preset", "medium", "-crf", "15", "-pix_fmt", "yuv420p"]}


def build_trim_exact_cmd(src, dst, start, end, info, plan, audio_copy=True):
    """Corte al fotograma exacto. El audio se copia tal cual (o se recodifica en alta calidad)."""
    cmd = [tool("ffmpeg"), "-hide_banner", "-y", "-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", src,
           "-map", "0:v:0?", "-map", "0:a?", "-map_metadata", "0", "-map_chapters", "-1",
           "-fps_mode", "passthrough"] + plan["vargs"]          # sin fotogramas repetidos en el corte
    ext = os.path.splitext(dst)[1].lower()
    cmd += ["-c:a", "copy"] if audio_copy else audio_same_args(info, ext)
    cmd += faststart(ext[1:]) + out_format_args(dst)
    return cmd + PROGRESS_ARGS + [dst]


def plan_trim(info, outdir, start, end, precise):
    """Lista de intentos (del mejor al más compatible) y archivo de salida para Cortar."""
    src = info["path"]
    stem, ext = os.path.splitext(os.path.basename(src))
    ext = ext or ".mp4"
    if not precise or not info.get("has_video"):
        dst = unique_path(os.path.join(outdir, f"{stem} (cortado){ext}"))
        return [build_trim_cmd(src, dst, start, end, False)], dst
    plan = same_format_plan(info, ext)
    dst = unique_path(os.path.join(outdir, f"{stem} (cortado){plan['ext']}"))
    tries = []
    if plan["ext"] in ISO_EXTS:            # MP4/MOV: el audio se copia tal cual y queda bien recortado
        tries.append(build_trim_exact_cmd(src, dst, start, end, info, plan, True))
    tries.append(build_trim_exact_cmd(src, dst, start, end, info, plan, False))
    if plan["code"] != "h264" or plan["ext"] != ".mp4":         # último recurso: MP4 de máxima calidad
        dst3 = unique_path(os.path.join(outdir, f"{stem} (cortado).mp4"))
        tries.append(("fallback", dst3, build_trim_exact_cmd(src, dst3, start, end, info, MP4_FALLBACK, False)))
    return tries, dst


def build_trim_cmd(src, dst, start, end, precise, has_video=True, gpu=None, info=None, audio_reencode=False):
    if not precise and os.path.splitext(dst)[1].lower() in (".mpg", ".mpeg", ".mpe", ".vob"):
        # MPEG-PS: saltar dentro del archivo daña el audio; se recorre desde el inicio (sigue sin recodificar)
        return ([tool("ffmpeg"), "-hide_banner", "-y", "-i", src, "-ss", f"{start:.3f}", "-to", f"{end:.3f}",
                 "-map", "0:v?", "-map", "0:a?", "-c", "copy"] + out_format_args(dst) + PROGRESS_ARGS + [dst])
    cmd = [tool("ffmpeg"), "-hide_banner", "-y", "-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", src]
    if precise:
        cmd += ["-map", "0:v:0?", "-map", "0:a?", "-map_metadata", "0", "-map_chapters", "-1"]
        if has_video:
            cmd += exact_video_args(info)
            if (info or {}).get("vcodec") == "hevc" and dst.lower().endswith((".mp4", ".mov", ".m4v")):
                cmd += ["-tag:v", "hvc1"]
        if audio_reencode:
            cmd += ["-c:a", "aac", "-b:a", f"{max(192, ((info or {}).get('abitrate') or 0) // 1000)}k"]
        else:
            cmd += ["-c:a", "copy"]                       # el audio se queda tal cual
        cmd += faststart(os.path.splitext(dst)[1][1:].lower())
    else:
        cmd += ["-map", "0:v?", "-map", "0:a?", "-c", "copy", "-avoid_negative_ts", "make_zero"]
    return cmd + out_format_args(dst) + PROGRESS_ARGS + [dst]


def write_concat_list(paths):
    fd, name = tempfile.mkstemp(suffix=".txt", prefix="vs_concat_")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        for p in paths:
            f.write("file '" + os.path.abspath(p).replace("'", "'\\''") + "'\n")
    return name


def build_merge_copy_cmd(listfile, dst):
    ext = os.path.splitext(dst)[1][1:].lower()
    return ([tool("ffmpeg"), "-hide_banner", "-y", "-f", "concat", "-safe", "0", "-i", listfile,
             "-map", "0:v?", "-map", "0:a?", "-c", "copy"] + faststart(ext) + out_format_args(dst)
            + PROGRESS_ARGS + [dst])


def merge_signature(i):
    return (i.get("vcodec"), i.get("width"), i.get("height"), i.get("fps"), i.get("pix_fmt"),
            i.get("acodec"), i.get("sample_rate"), i.get("channels"))


def build_merge_reencode_cmd(infos, dst, gpu=None, plan=None):
    """Une videos distintos con el formato del PRIMERO: su tamaño, sus fotogramas por segundo y su audio.
    Los que tengan otro tamaño se ajustan sin deformarse (con bordes negros)."""
    first = next(i for i in infos if i["has_video"])
    W = max(2, int(first["width"] or 1280) // 2 * 2)
    H = max(2, int(first["height"] or 720) // 2 * 2)
    fps = first.get("fps") if first.get("fps") and first.get("fps") != "0/0" else "30"
    rate = int(first.get("sample_rate") or 48000)
    lay = "mono" if first.get("channels") == 1 else "stereo"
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
        same_size = info.get("width") == first.get("width") and info.get("height") == first.get("height")
        geo = "" if same_size else (f"scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos,"
                                    f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,")
        filt.append(f"[{vi}:v:0]{geo}setsar=1,fps={fps}[v{i}]")
        filt.append(f"[{ai}]aresample={rate},aformat=channel_layouts={lay}[a{i}]")
        pairs.append(f"[v{i}][a{i}]")
    filt.append("".join(pairs) + f"concat=n={len(infos)}:v=1:a=1[v][a]")
    cmd += ["-filter_complex", ";".join(filt), "-map", "[v]", "-map", "[a]"]
    ext = os.path.splitext(dst)[1].lower()
    plan = plan or same_format_plan(first, ext)
    cmd += plan["vargs"] + audio_same_args(first, ext)
    cmd += faststart(ext[1:]) + out_format_args(dst)
    return cmd + PROGRESS_ARGS + [dst]


def plan_merge(infos, outdir, stamp):
    """(intentos, destino, lista temporal) para Unir."""
    first = infos[0]
    first_ext = os.path.splitext(first["path"])[1] or ".mp4"
    plan = same_format_plan(first, first_ext)
    dst_re = unique_path(os.path.join(outdir, f"Video unido {stamp}{plan['ext']}"))
    tries = []
    lst = None
    if len({merge_signature(i) for i in infos}) == 1 and first_ext.lower() not in (".ogv", ".ogg"):
        # mismo formato: tal cual, sin tocar la calidad (Ogg no se une bien sin recodificar)
        dst = unique_path(os.path.join(outdir, f"Video unido {stamp}{first_ext}"))
        lst = write_concat_list([i["path"] for i in infos])
        tries.append(build_merge_copy_cmd(lst, dst))
        if dst_re == dst:
            dst_re = unique_path(os.path.join(outdir, f"Video unido {stamp} (ajustado){plan['ext']}"))
        tries.append(("fallback", dst_re, build_merge_reencode_cmd(infos, dst_re, plan=plan)))
    else:
        dst = dst_re
        tries.append(build_merge_reencode_cmd(infos, dst, plan=plan))
    if plan["code"] != "h264" or plan["ext"] != ".mp4":
        dst3 = unique_path(os.path.join(outdir, f"Video unido {stamp} (mp4).mp4"))
        tries.append(("fallback", dst3, build_merge_reencode_cmd(infos, dst3, plan=MP4_FALLBACK)))
    return tries, dst, lst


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


def build_speed_cmd(src, dst, speed, has_audio, gpu=None, plan=None, info=None):
    cmd = [tool("ffmpeg"), "-hide_banner", "-y", "-i", src]
    if has_audio:
        cmd += ["-filter_complex", f"[0:v:0]setpts=PTS/{speed}[v];[0:a:0]{atempo_chain(speed)}[a]",
                "-map", "[v]", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v:0", "-vf", f"setpts=PTS/{speed}", "-an"]
    ext = os.path.splitext(dst)[1].lower()
    if plan:
        cmd += plan["vargs"] + audio_same_args(info, ext)
    else:
        cmd += gpu_args(gpu, 20) + ["-c:a", "aac", "-b:a", "192k"]
    cmd += faststart(ext[1:]) + out_format_args(dst)
    return cmd + PROGRESS_ARGS + [dst]


def build_mute_cmd(src, dst):
    ext = os.path.splitext(dst)[1][1:].lower()
    return ([tool("ffmpeg"), "-hide_banner", "-y", "-i", src, "-map", "0:v", "-c", "copy", "-an"]
            + faststart(ext) + out_format_args(dst) + PROGRESS_ARGS + [dst])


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
SKIP_EXTS = (".part", ".ytdl", ".json", ".tmp", ".temp", ".srt", ".vtt", ".jpg", ".webp", ".png")


def find_downloaded_file(it, cfg):
    """Encuentra el archivo descargado aunque yt-dlp haya escrito mal su nombre (tildes, ñ…).
    Busca en la carpeta de descarga por el código del video «[id]» o, si no, el más reciente."""
    d = getattr(it, "dir", None) or cfg.get("download_dir") or HOME_DL
    since = getattr(it, "t_start", time.time()) - 5
    vid = getattr(it, "video_id", None)
    if not vid and it.filepath:
        m = re.search(r"\[([\w-]{6,})\]\.[^.\\/]+$", it.filepath)
        vid = m.group(1) if m else None
    best = None
    try:
        for name in os.listdir(d):
            fp = os.path.join(d, name)
            low = name.lower()
            if not os.path.isfile(fp) or low.endswith(SKIP_EXTS) or ".temp." in low or ".part-" in low:
                continue
            mt = os.path.getmtime(fp)
            if mt < since:
                continue
            if vid and f"[{vid}]" not in name:
                continue
            key = (mt, os.path.getsize(fp))
            if best is None or key > best[0]:
                best = (key, fp)
    except OSError:
        return None
    return best[1] if best else None


class SlowGuard:
    """Detecta descargas frenadas por el servidor. feed() devuelve True cuando conviene pedir un enlace nuevo:
    menos de LIMIT de promedio durante WINDOW segundos y todavía falta más de MIN_LEFT, o nada durante STALL."""
    LIMIT = 200 * 1024
    WINDOW = 25
    MIN_LEFT = 180
    STALL = 90
    MAX_RENEW = 3

    def __init__(self):
        self.t0 = self.b0 = None
        self.last = None                          # última señal de avance (None = no está descargando)

    def feed(self, now, done, total):
        if self.t0 is None or done < self.b0:     # empieza otra parte (video → audio)
            self.t0, self.b0 = now, done
        self.last = now
        dt = now - self.t0
        if dt < self.WINDOW:
            return False
        rate = (done - self.b0) / dt
        self.t0, self.b0 = now, done
        if rate >= self.LIMIT:
            return False
        return total <= 0 or (total - done) / max(rate, 1) > self.MIN_LEFT

    def idle(self):
        """yt-dlp está haciendo otra cosa (uniendo, analizando…): no contar ese tiempo."""
        self.t0 = self.b0 = self.last = None

    def stalled(self, now):
        return self.last is not None and now - self.last > self.STALL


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
        self.video_id = (info or {}).get("id") if isinstance(info, dict) else None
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
        it.t_start = time.time()
        if not it.title_known or it.url.find("/share/") >= 0:
            it.url = resolve_url(it.url)
        attempts = [(u, ex, tv, None) for u, ex in source_candidates(it.url, it.extra, self.app.cfg)
                    for tv in tv_order(u, it.used_tv)]
        if it.info_json and os.path.exists(it.info_json):
            attempts.insert(0, (it.url, it.extra, bool(it.used_tv), it.info_json))   # rápido
        renewals = 0
        for n, (u, extra, tv, ij) in enumerate(attempts):
            it.part, it.percent = 0, 0
            it.url, it.extra = u, extra
            if n:
                it.status = "Reintentando con otro método…"
                self.app.ui(self.refresh_item, it)
            rc = self._exec(it, build_download_cmd(self.app.cfg, it, tv, ij), renewals < SlowGuard.MAX_RENEW)
            # Enlace frenado: pedir uno nuevo. Lo ya descargado (.part) se conserva y continúa desde ahí.
            while it.renew and not it.cancel:
                renewals += 1
                it.part, it.speed, it.eta = 0, "", ""
                it.status = "Descarga frenada: pidiendo un enlace nuevo…"
                self.app.ui(self.refresh_item, it)
                time.sleep(2)
                if it.cancel:
                    break
                tv2 = (not tv) if renewals % 2 == 0 and is_youtube(u) else tv
                rc = self._exec(it, build_download_cmd(self.app.cfg, it, tv2, None),
                                renewals < SlowGuard.MAX_RENEW)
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
                if not it.playlist and not (it.filepath and os.path.exists(it.filepath)):
                    it.filepath = find_downloaded_file(it, self.app.cfg) or it.filepath
                if it.filepath and os.path.exists(it.filepath):
                    it.status += f" · {human_size(os.path.getsize(it.filepath))}"
                return
        it.state, it.status = "error", "✘ Error al descargar"
        it.error = last_errors(it.tail, 8)

    def _exec(self, it, cmd, may_renew=False):
        it.renew = False
        try:
            p = popen_lines(cmd)
        except OSError as e:
            it.tail.append(f"ERROR: no se pudo ejecutar yt-dlp: {e}")
            return -1
        it.holder["proc"] = p
        guard = SlowGuard()

        def renew():
            it.renew = True
            kill_tree(p)

        def watch():                              # descarga detenida del todo: yt-dlp ya ni avisa
            while p.poll() is None and not it.renew:
                time.sleep(1)
                if guard.stalled(time.time()):
                    renew()
        if may_renew:
            threading.Thread(target=watch, daemon=True).start()
        for raw in p.stdout:
            line = raw.decode("utf-8", "replace").rstrip()
            if not line:
                continue
            if line.startswith("[PROG]"):
                parts = (line[6:].split("|") + [""] * 6)[:6]
                m = re.search(r"([\d.]+)%", parts[0])
                if m:
                    it.percent = float(m.group(1))
                it.speed = parts[1].strip() if "N/A" not in parts[1] else ""
                it.eta = parts[2].strip() if "N/A" not in parts[2] else ""
                tot = parts[3].strip() if "N/A" not in parts[3] else parts[4].strip()
                it.total = "" if "N/A" in tot else tot
                if parts[5].strip().isdigit() and may_renew and not it.renew:
                    done = int(parts[5])
                    if it.percent >= 100:
                        guard.idle()
                    elif guard.feed(time.time(), done, done * 100 / it.percent if m and it.percent else 0):
                        renew()
                if it.choice["kind"] == "video" and it.part <= 1:
                    it.status = "Descargando video…"
                else:
                    it.status = "Descargando audio…"
                now = time.time()
                if now - it.last_ui > 0.25:
                    it.last_ui = now
                    self.app.ui(self.refresh_item, it)
                continue
            if not line.startswith("[download]"):
                guard.idle()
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
        if rc == 0:
            it.renew = False                      # terminó justo antes de cortarla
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
MEDIA_TYPES = [("Video y audio", " ".join("*" + e for e in MEDIA_EXTS)),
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
    ("merge", "+", "Unir", "Junta varios videos en uno"),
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
        self.var_mode = tk.StringVar(value="precise")
        self.radio(self.inner, self.var_mode, "precise", "Exacto — corta justo en el tiempo que escribiste. Mismo formato, "
                                                         "tamaño y audio; imagen en calidad máxima (tarda un poco)")
        self.radio(self.inner, self.var_mode, "fast", "Instantáneo — copia sin tocar nada, pero el corte puede moverse "
                                                      "unos segundos (al fotograma clave más cercano)")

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
        self.var_mmode = tk.StringVar(value="auto")
        tk.Label(self.inner, text="El resultado tiene el tamaño, los fotogramas por segundo y el formato del PRIMER video "
                                  "de la lista. Si todos los videos son del mismo formato, se unen tal cual, sin tocar "
                                  "la calidad. Si no, se ajustan al primero con calidad máxima.",
                 font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w", justify="left",
                 wraplength=self.app.px(620)).pack(fill="x")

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
            tries, dst = plan_trim(info, outdir, s, e, self.var_mode.get() == "precise")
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
            tries, dst, lst = plan_merge(infos, outdir, stamp)
            if len({merge_signature(i) for i in infos}) > 1:
                self.set_status("Los videos tienen formatos distintos: se ajustan al primero con calidad máxima…")
            return tries, total, dst, lst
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
            plan = same_format_plan(info, ext)
            dst = unique_path(os.path.join(outdir, f"{stem} ({s:g}x){plan['ext']}"))
            tries = [build_speed_cmd(info["path"], dst, s, info["has_audio"], plan=plan, info=info)]
            if plan["ext"] != ".mp4" or plan["code"] != "h264":
                dst3 = unique_path(os.path.join(outdir, f"{stem} ({s:g}x).mp4"))
                tries.append(("fallback", dst3, build_speed_cmd(info["path"], dst3, s, info["has_audio"],
                                                                 plan=MP4_FALLBACK, info=info)))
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
                self.app.ui(self.set_status, "Probando otra forma compatible…")
            else:
                cmd = attempt
                if n:
                    self.app.ui(self.set_status, "Probando otra forma…")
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

        if IS_WIN:
            c = self.card(root, "Segundo plano")
            tk.Label(c, text="Yaku Studio puede quedarse funcionando junto al reloj de Windows (en la flechita ^), "
                             "listo para recibir descargas desde el celular. Gasta muy poco mientras espera.",
                     font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w", justify="left",
                     wraplength=app.px(640)).pack(fill="x")
            rr = tk.Frame(c, bg=C_CARD)
            rr.pack(fill="x", pady=(8, 0))
            Toggle(rr, get_autostart(), self.set_autostart).pack(side="left")
            tk.Label(rr, text="Abrir Yaku Studio al encender la PC (empieza oculto junto al reloj)",
                     font=(FONT, fs(10)), bg=C_CARD, fg=C_TEXT).pack(side="left", padx=10)
            rr = tk.Frame(c, bg=C_CARD)
            rr.pack(fill="x", pady=(8, 0))
            Toggle(rr, app.cfg.get("tray_close", True), lambda v: self.set_cfg("tray_close", v)).pack(side="left")
            tk.Label(rr, text="Al cerrar con la X, seguir funcionando junto al reloj",
                     font=(FONT, fs(10)), bg=C_CARD, fg=C_TEXT).pack(side="left", padx=10)
            self.lbl_auto = tk.Label(c, text="", font=(FONT, fs(9)), bg=C_CARD, fg=C_MUTED, anchor="w")
            self.lbl_auto.pack(fill="x", pady=(6, 0))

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

    def set_autostart(self, on):
        ok = set_autostart(on)
        self.lbl_auto.configure(text=("Listo: se abrirá solo al encender la PC." if on else
                                      "Ya no se abrirá solo al encender la PC.") if ok else
                                "Windows no permitió cambiar esta opción.", fg=C_MUTED if ok else C_ERR)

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
        subprocess.Popen([sys.executable, "--restart"], close_fds=True)
    else:
        exe = sys.executable
        if IS_WIN and os.path.basename(exe).lower() == "python.exe":
            w = os.path.join(os.path.dirname(exe), "pythonw.exe")
            exe = w if os.path.exists(w) else exe
        subprocess.Popen([exe, os.path.abspath(__file__), "--restart"], close_fds=True)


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


def cleanup_phone_files(jobs, max_age=24 * 3600, served_grace=3 * 60):
    """Borra de la PC los videos temporales del celular: 3 min después de guardarlos (completos) en el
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


def tailscale_exe():
    cand = shutil.which("tailscale")
    if cand:
        return cand
    for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", "")):
        p = os.path.join(base, "Tailscale", "tailscale.exe") if base else ""
        if p and os.path.exists(p):
            return p
    return None


def enable_tailscale_https(port, on_link=None, wait=300):
    """Publica el modo celular con https dentro de tu red Tailscale.
    Si Tailscale pide activar HTTPS, avisa el enlace con on_link(enlace) y sigue esperando
    (hasta `wait` segundos) a que lo actives. Devuelve (url_https, enlace, mensaje)."""
    ts = tailscale_exe()
    if not ts:
        return None, None, "No encontré Tailscale en esta PC. Instálalo desde tailscale.com/download."
    try:
        proc = popen_lines([ts, "serve", "--bg", str(port)])
    except OSError as e:
        return None, None, f"No pude ejecutar Tailscale: {e}"
    lines, link = [], [None]

    def reader():
        for raw in proc.stdout:
            line = raw.decode("utf-8", "replace").strip()
            lines.append(line)
            m = re.search(r"https://login\.tailscale\.com/\S+", line)
            if m and not link[0]:
                link[0] = m.group(0)
                if on_link:
                    on_link(link[0])
    t = threading.Thread(target=reader, daemon=True)
    t.start()
    try:
        rc = proc.wait(timeout=wait)
    except subprocess.TimeoutExpired:
        kill_tree(proc)
        if link[0]:
            return None, link[0], ("No se activó a tiempo. Abre el enlace, pulsa «Enable» o «Activar» "
                                   "y vuelve a pulsar «Activar app (https)».")
        return None, None, "Tailscale no respondió. ¿Está abierto y conectado en esta PC?"
    t.join(2)
    txt = "\n".join(lines)
    if rc != 0:
        if link[0]:
            return None, link[0], ("Falta activar HTTPS en tu cuenta de Tailscale. Abre el enlace, "
                                   "acepta, y vuelve a pulsar el botón.")
        return None, None, "Tailscale respondió: " + trunc(last_errors(lines, 3) or txt, 300)
    url = None
    rc2, out2, _ = run_capture([ts, "status", "--json"], timeout=20)
    try:
        name = (json.loads(out2).get("Self") or {}).get("DNSName", "").rstrip(".")
        if name:
            url = f"https://{name}/"
    except ValueError:
        pass
    if not url:
        m = re.search(r"https://[\w.-]+\.ts\.net\S*", txt)
        url = m.group(0).rstrip("/") + "/" if m else None
    if not url:
        return None, None, "Se activó, pero no pude leer la dirección. Mira «tailscale serve status»."
    return url, None, "Listo"


def tailscale_peers():
    """Equipos de tu red Tailscale (sin celulares), con su dirección https."""
    ts = tailscale_exe()
    if not ts:
        return []
    rc, out, _ = run_capture([ts, "status", "--json"], timeout=15)
    try:
        data = json.loads(out)
    except ValueError:
        return []
    res = []
    for p in [data.get("Self") or {}] + list((data.get("Peer") or {}).values()):
        name = (p.get("DNSName") or "").rstrip(".")
        if not name or str(p.get("OS", "")).lower() in ("android", "ios"):
            continue
        if p is not data.get("Self") and not p.get("Online", False):
            continue
        res.append({"name": p.get("HostName") or name.split(".")[0], "url": f"https://{name}"})
    return res


ALLOWED_ORIGIN = re.compile(
    r"^(https://[a-z0-9-]+(\.[a-z0-9-]+)*\.ts\.net"
    r"|https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+"
    r"|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+|100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d+\.\d+))(:\d+)?$")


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


class _MiniHeaders(dict):
    def get(self, k, default=None):
        return super().get(str(k).lower(), default)


class MiniHTTPHandler:
    """Servidor web mínimo (solo usa «socket»), para instalaciones .exe antiguas que no traen
    el módulo http.server. Imita lo poco que usa el modo celular de BaseHTTPRequestHandler."""
    REASONS = {200: "OK", 400: "Bad Request", 401: "Unauthorized", 403: "Forbidden", 404: "Not Found",
               413: "Payload Too Large", 429: "Too Many Requests", 500: "Internal Server Error",
               501: "Not Implemented"}

    def __init__(self, conn, addr):
        self.connection, self.client_address = conn, addr
        self.rfile = conn.makefile("rb")
        self.wfile = conn.makefile("wb")
        self._buf = []

    def handle(self):
        try:
            self.connection.settimeout(60)
            line = self.rfile.readline(65537).decode("latin-1").strip()
            parts = line.split()
            if len(parts) < 2:
                return
            self.command, self.path = parts[0], parts[1]
            self.headers = _MiniHeaders()
            for _ in range(100):
                h = self.rfile.readline(65537).decode("latin-1")
                if h in ("\r\n", "\n", ""):
                    break
                k, _, v = h.partition(":")
                self.headers[k.strip().lower()] = v.strip()
            self.connection.settimeout(None)
            meth = getattr(self, "do_" + self.command, None)
            if meth:
                meth()
            else:
                self.send_response(501)
                self.send_header("Content-Length", "0")
                self.end_headers()
            self.wfile.flush()
        except (OSError, ValueError):
            pass
        finally:
            for f in (self.wfile, self.rfile):
                try:
                    f.close()
                except OSError:
                    pass
            try:
                self.connection.close()
            except OSError:
                pass

    def send_response(self, code, message=None):
        self._buf = [f"HTTP/1.1 {code} {message or self.REASONS.get(code, 'OK')}\r\n",
                     "Connection: close\r\n", "Server: YakuStudio\r\n"]

    def send_header(self, key, value):
        self._buf.append(f"{key}: {value}\r\n")

    def end_headers(self):
        self._buf.append("\r\n")
        self.wfile.write("".join(self._buf).encode("latin-1", "replace"))
        self._buf = []

    def log_message(self, *a):
        pass


class MiniHTTPServer:
    def __init__(self, addr, handler):
        self.handler = handler
        self.daemon_threads = True
        self._stop = False
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            if IS_WIN:
                self.sock.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_EXCLUSIVEADDRUSE", -5), 1)
            else:
                self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.sock.bind(addr)
            self.sock.listen(32)
        except OSError:
            self.sock.close()
            raise
        self.sock.settimeout(0.5)

    def serve_forever(self):
        while not self._stop:
            try:
                conn, addr = self.sock.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            conn.settimeout(None)
            threading.Thread(target=lambda c=conn, a=addr: self.handler(c, a).handle(), daemon=True).start()

    def shutdown(self):
        self._stop = True

    def server_close(self):
        try:
            self.sock.close()
        except OSError:
            pass


class MobileServer:
    def __init__(self, app):
        self.app = app
        self.httpd = None
        # sesiones de los celulares (guardadas como huella, sobreviven a cierres y actualizaciones)
        self.tokens = list(app.cfg.get("mobile_sessions") or [])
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
            try:
                import http.server                # se carga solo al activar el modo celular
                Handler = make_mobile_handler(http.server.BaseHTTPRequestHandler)
                Handler.srv = self
                self.httpd = http.server.ThreadingHTTPServer(("0.0.0.0", port), Handler)
            except ImportError:                   # instalador antiguo sin http.server: servidor propio
                Handler = make_mobile_handler(MiniHTTPHandler)
                Handler.srv = self
                self.httpd = MiniHTTPServer(("0.0.0.0", port), Handler)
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

    def forget_sessions(self):
        """Al cambiar el PIN, todos los celulares tendrán que escribirlo de nuevo."""
        self.tokens = []
        self.app.cfg["mobile_sessions"] = []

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
            for k, v in list(self._cors().items()) + list((headers or {}).items()):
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

        def _cors(self):
            """La app del celular instalada desde una PC puede manejar tus otras PCs."""
            origin = self.headers.get("Origin") or ""
            if origin and ALLOWED_ORIGIN.match(origin.lower()):
                return {"Access-Control-Allow-Origin": origin, "Access-Control-Allow-Credentials": "true",
                        "Vary": "Origin"}
            return {}

        def do_OPTIONS(self):
            self.send_response(204)
            for k, v in self._cors().items():
                self.send_header(k, v)
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Yaku-Token")
            self.send_header("Access-Control-Max-Age", "600")
            if self.headers.get("Access-Control-Request-Private-Network"):
                self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _authed(self):
            cands = [self.headers.get("X-Yaku-Token") or ""]
            q = urllib.parse.parse_qs(self.path.partition("?")[2])
            cands += q.get("t", [])
            for part in (self.headers.get("Cookie") or "").split(";"):
                k, _, v = part.strip().partition("=")
                if k == "yk":
                    cands.append(v)
            return any(v and hashlib.sha256(v.encode()).hexdigest() in self.srv.tokens for v in cands)

        # ── rutas ──
        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/":
                return self._send(200, MOBILE_HTML.replace("__APP__", APP_NAME), "text/html; charset=utf-8")
            if path == "/icon.png":
                return self._send(200, base64.b64decode(ICON_PNG), "image/png")
            if path in ("/icon-192.png", "/icon-512.png"):
                return self._send(200, base64.b64decode(PWA_ICONS[int(path[6:9])]), "image/png")
            if path == "/sw.js":
                return self._send(200, MOBILE_SW, "text/javascript; charset=utf-8")
            if path == "/manifest.json":
                return self._send(200, {"name": APP_NAME, "short_name": "Yaku", "id": "/", "scope": "/",
                                        "start_url": "/", "display": "standalone", "orientation": "portrait",
                                        "share_target": {"action": "/", "method": "GET", "enctype": "application/x-www-form-urlencoded",
                                                         "params": {"title": "title", "text": "text", "url": "url"}},
                                        "background_color": "#16171B", "theme_color": "#16171B",
                                        "icons": [{"src": "/icon-192.png", "sizes": "192x192", "type": "image/png",
                                                   "purpose": "any"},
                                                  {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png",
                                                   "purpose": "any"}]},
                                  "application/manifest+json")
            if path == "/api/hello":                     # sin PIN: solo dice «aquí hay un Yaku Studio»
                return self._send(200, {"app": "yaku", "pc": socket.gethostname(), "version": APP_VERSION})
            if not self._authed():
                return self._send(401, {"error": "pin"})
            if path == "/api/info":
                return self._send(200, {"app": APP_NAME, "version": APP_VERSION, "pc": socket.gethostname()})
            if path == "/api/pcs":
                return self._send(200, tailscale_peers())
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
                    it.served_at = time.time()          # se borrará de la PC en unos 3 minutos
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
            for k, v in self._cors().items():
                self.send_header(k, v)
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
                    self.srv.tokens = (self.srv.tokens + [hashlib.sha256(tok.encode()).hexdigest()])[-40:]
                    self.srv.app.cfg["mobile_sessions"] = list(self.srv.tokens)
                    self.srv.app.ui(save_cfg, self.srv.app.cfg)
                    self.srv.fails.pop(ip, None)
                    return self._send(200, {"ok": True, "token": tok}, headers={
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


MOBILE_SW = r"""const C='yaku-1', SHELL=['/','/icon.png','/icon-192.png','/icon-512.png','/manifest.json'];
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(C).then(c=>c.addAll(SHELL)).catch(()=>{}));});
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));
self.addEventListener('fetch',e=>{
  const u=new URL(e.request.url);
  if(e.request.method!=='GET'||u.origin!==location.origin||SHELL.indexOf(u.pathname)<0)return;
  const key=u.pathname;
  const net=new Promise((ok,no)=>{setTimeout(()=>no('lento'),4000);
    fetch(e.request).then(r=>{if(r.ok){const cp=r.clone();caches.open(C).then(c=>c.put(key,cp));}ok(r);},no);});
  e.respondWith(net.catch(()=>caches.match(key).then(r=>r||fetch(e.request))));
});
"""

MOBILE_HTML = r"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1">
<meta name="theme-color" content="#16171B"><link rel="manifest" href="/manifest.json">
<link rel="apple-touch-icon" href="/icon-192.png"><link rel="icon" href="/icon-192.png">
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
button.sec,a.btn.sec{background:#2B2D34;border:1px solid #3A3D45}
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
.pcbtn{color:#fff;font-weight:600;border-bottom:1px dashed #9AA0A8;cursor:pointer}
.pcrow{display:flex;align-items:center;gap:8px;padding:10px;border:1px solid #3A3D45;border-radius:10px;margin-top:8px}
.pcrow.sel{border-color:#FF2D87;background:#2E2330}
.pcrow div{flex:1;min-width:0}.pcrow b{display:block;font-size:15px}.pcrow span{font-size:11px;color:#9AA0A8;word-break:break-all}
.pcrow button{width:auto;margin:0;padding:8px 11px;font-size:13px;background:#2B2D34;border:1px solid #3A3D45}
</style></head><body>
<header><img src="/icon.png" alt=""><div style="flex:1"><b>__APP__</b>
 <small>PC: <span id="pc" class="pcbtn" onclick="togglePcs()">…</span></small></div></header>
<main>
<div id="pcs" class="card hide"><h2>¿En qué PC descargar?</h2><div id="pclist"></div>
 <button class="sec" onclick="discover()">Buscar mis PCs</button><div id="pcmsg" class="muted" style="margin-top:8px"></div>
 <div class="muted" style="margin-top:8px">Las PCs deben estar prendidas, con Yaku Studio abierto y «Activar app (https)» hecho.</div></div>
<div id="login" class="card hide"><h2 id="ltitle">Escribe el PIN que aparece en tu PC</h2>
 <input id="pin" type="tel" inputmode="numeric" maxlength="8" placeholder="PIN">
 <button onclick="login()">Entrar</button><div id="lerr" class="err"></div>
 <button class="sec" onclick="togglePcs(true)">Elegir otra PC</button></div>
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
 <p class="muted" style="text-align:center">La descarga la hace la PC elegida. Cuando termina, se guarda sola en tu celular.</p>
</div></main>
<script>
let cur=null, sel=null, timer=null, PCS=[], CUR=location.origin;
const $=id=>document.getElementById(id);
/* ── varias PCs en una sola app ── */
function loadPcs(){try{PCS=JSON.parse(localStorage.getItem('ypcs')||'[]');}catch(e){PCS=[];}
  if(!PCS.find(p=>p.url===location.origin))PCS.unshift({url:location.origin,name:'',alias:''});
  CUR=localStorage.getItem('ycur')||location.origin; if(!PCS.find(p=>p.url===CUR))CUR=location.origin;}
function savePcs(){try{localStorage.setItem('ypcs',JSON.stringify(PCS));localStorage.setItem('ycur',CUR);}catch(e){}}
function P(){return PCS.find(p=>p.url===CUR)||{};}
function remote(){return CUR!==location.origin;}
function label(p){return p.alias||p.name||p.url.replace(/^https?:\/\//,'').split(/[.:]/)[0];}
function hdr(x){const h=Object.assign({},x||{});if(remote()&&P().token)h['X-Yaku-Token']=P().token;return h;}
function fileUrl(f){return remote()?CUR+f+'?t='+encodeURIComponent(P().token||''):f;}
async function api(p, body){
  const opt=body===undefined?{headers:hdr()}:{method:'POST',headers:hdr({'Content-Type':'application/json'}),body:JSON.stringify(body)};
  const r = await fetch((remote()?CUR:'')+p, opt);
  if(r.status===401){show('login');throw new Error('pin');}
  return r.json();
}
function show(w){$('login').classList.toggle('hide',w!=='login');$('app').classList.toggle('hide',w!=='app');
  if(w==='login')$('ltitle').textContent='Escribe el PIN que aparece en «'+label(P())+'»';}
function renderPcBtn(){$('pc').textContent=label(P())+' ▾';}
function togglePcs(force){const c=$('pcs');if(force===true)c.classList.remove('hide');else c.classList.toggle('hide');renderPcs();}
function renderPcs(){const box=$('pclist');box.innerHTML='';
  PCS.forEach(p=>{const d=document.createElement('div');d.className='pcrow'+(p.url===CUR?' sel':'');
    const t=document.createElement('div');const b=document.createElement('b');b.textContent=(p.url===CUR?'✔ ':'')+label(p);
    const s=document.createElement('span');s.textContent=(p.url===location.origin?'(la de esta app) ':'')+p.url.replace(/^https?:\/\//,'');
    t.appendChild(b);t.appendChild(s);t.onclick=()=>pick(p.url);d.appendChild(t);
    const r=document.createElement('button');r.textContent='✎ Nombre';r.onclick=()=>ren(p.url);d.appendChild(r);
    if(p.url!==location.origin){const x=document.createElement('button');x.textContent='✕';x.onclick=()=>del(p.url);d.appendChild(x);}
    box.appendChild(d);});}
function pick(url){CUR=url;savePcs();$('pcs').classList.add('hide');$('res').classList.add('hide');cur=null;start();}
function ren(url){const p=PCS.find(x=>x.url===url);const n=prompt('Nombre para esta PC (por ejemplo: PC sala)',p.alias||p.name||'');
  if(n!==null){p.alias=n.trim();savePcs();renderPcs();renderPcBtn();}}
function del(url){if(!confirm('¿Quitar esta PC de la lista?'))return;PCS=PCS.filter(x=>x.url!==url);if(CUR===url)CUR=location.origin;savePcs();renderPcs();start();}
async function discover(){$('pcmsg').textContent='Buscando tus PCs…';
  let list=[];for(const p of PCS){try{const r=await fetch((p.url===location.origin?'':p.url)+'/api/pcs',{headers:p.url===location.origin?{}:{'X-Yaku-Token':p.token||''}});
    if(r.ok){list=await r.json();break;}}catch(e){}}
  let nuevos=0;
  await Promise.all(list.map(async c=>{if(PCS.find(x=>x.url===c.url)&&PCS.find(x=>x.url===c.url).name)return;
    try{const ctl=new AbortController();setTimeout(()=>ctl.abort(),6000);
      const j=await (await fetch(c.url+'/api/hello',{signal:ctl.signal})).json();
      if(j.app==='yaku'){let p=PCS.find(x=>x.url===c.url);if(!p){p={url:c.url,name:j.pc,alias:''};PCS.push(p);nuevos++;}else p.name=j.pc;}}catch(e){}}));
  savePcs();renderPcs();
  $('pcmsg').textContent=nuevos?('Listo: se agregaron '+nuevos+' PC(s). Toca una para usarla.'):
    (list.length?'No encontré PCs nuevas. Revisa que estén prendidas, con Yaku Studio abierto y la app (https) activada.':
     'No pude buscar. Entra primero con el PIN de alguna PC y revisa que Tailscale esté encendido.');}
(function(){const q=new URLSearchParams(location.search);
  const m=[q.get('url'),q.get('text'),q.get('title')].join(' ').match(/https?:\/\/[^\s"'<>]+/);
  if(m){try{sessionStorage.setItem('yshare',m[0]);}catch(e){} history.replaceState(null,'','/');}})();
async function start(){
  loadPcs();renderPcBtn();
  try{const i=await api('/api/info');const p=P();if(p.name!==i.pc){p.name=i.pc;savePcs();}renderPcBtn();show('app');poll();
    let sh=null;try{sh=sessionStorage.getItem('yshare');sessionStorage.removeItem('yshare');}catch(e){}
    if(sh){$('url').value=sh;analyze();}}
  catch(e){if(e.message!=='pin'){show('app');$('jobs').textContent='No se pudo conectar con «'+label(P())+
    '». ¿Está prendida, con Yaku Studio abierto y Tailscale encendido? Toca el nombre de la PC arriba para elegir otra.';}}
  if(navigator.clipboard&&navigator.clipboard.readText)$('bpaste').classList.remove('hide');
}
async function login(){
  $('lerr').textContent='';
  try{const r=await fetch((remote()?CUR:'')+'/api/login',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({pin:$('pin').value})});
    const j=await r.json(); if(j.ok){if(remote()){P().token=j.token;savePcs();}$('pin').value='';start();}
    else $('lerr').textContent=j.error||'Error';}
  catch(e){$('lerr').textContent='No se pudo conectar con esa PC. ¿Está prendida y con Tailscale encendido?';}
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
function lsGet(k){try{return JSON.parse(localStorage.getItem(k)||'[]').map(String);}catch(e){return [];}}
function lsAdd(k,v){const a=lsGet(k);if(a.indexOf(v)<0){a.push(v);while(a.length>200)a.shift();
  try{localStorage.setItem(k,JSON.stringify(a));}catch(e){}}}
function autoSave(j){                 /* guarda solo en el celular, sin tocar nada */
  lsAdd('ydone',CUR+j.id);
  const a=document.createElement('a');a.href=fileUrl(j.file);a.setAttribute('download','');a.style.display='none';
  document.body.appendChild(a);a.click();a.remove();setTimeout(poll,4000);
}
async function download(){
  if(!cur)return; $('bdl').disabled=true;
  try{const j=await api('/api/download',{id:cur.id,key:sel}); if(j.error)alert(j.error);
    else{lsAdd('ymine',CUR+j.id);$('res').classList.add('hide');$('url').value='';poll();}}catch(e){}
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
      if(j.file){const mn=lsGet('ymine'), mine=mn.indexOf(CUR+j.id)>=0||mn.indexOf(j.id)>=0, auto=mine&&lsGet('ydone').indexOf(CUR+j.id)<0;
        if(auto)autoSave(j);
        const n=document.createElement('div');n.className='ok';n.style.marginTop='6px';
        n.textContent=(auto||(!j.saved&&mine))?'⬇ Guardándose en tu celular…':(j.saved?'✔ Guardado en tu celular (carpeta Descargas)':'');
        if(n.textContent)d.appendChild(n);
        const a=document.createElement('a');a.className='btn sec';a.href=fileUrl(j.file);a.textContent=j.saved||mine?'Guardar otra vez':'⬇ Guardar en el celular';a.setAttribute('download','');a.onclick=()=>setTimeout(poll,4000);d.appendChild(a);
        if(j.temp&&j.saved){const m=document.createElement('div');m.className='muted';m.style.marginTop='6px';m.textContent='La PC lo borrará en unos 3 minutos.';d.appendChild(m);}}
      else if(j.state==='done'&&j.playlist){const p=document.createElement('div');p.className='muted';p.textContent='Guardada en la PC (carpeta de la lista).';d.appendChild(p);}
      box.appendChild(d);});}
    if(js.some(j=>j.state==='running'||j.state==='queued'))timer=setTimeout(poll,1500);
  }catch(e){if(e.message!=='pin')timer=setTimeout(poll,4000);}   /* un corte de red no detiene el seguimiento */
}
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&!$('app').classList.contains('hide'))poll();});
window.addEventListener('online',()=>poll());
async function clearDone(){try{await api('/api/clear',{});poll();}catch(e){}}
start();
if('serviceWorker' in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>{});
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
            if cfg.get("mobile_https_url"):
                urls = [("app", cfg["mobile_https_url"])] + urls
            ab = tk.Frame(self.body, bg=C_SOFT, padx=12, pady=8)
            ab.pack(fill="x", pady=(10, 0))
            tk.Label(ab, text="App instalable en el celular (recomendado): pantalla completa, botón Pegar y "
                              "funciona en casa y fuera de casa. Necesita Tailscale en esta PC y en el celular.",
                     font=(FONT, fs(9)), bg=C_SOFT, fg=C_TEXT, justify="left", anchor="w",
                     wraplength=app.px(540)).pack(fill="x")
            ar = tk.Frame(ab, bg=C_SOFT)
            ar.pack(fill="x", pady=(6, 0))
            self.btn_app = FlatButton(ar, "Activar app (https)" if not cfg.get("mobile_https_url") else "Volver a activar",
                                      self.enable_app, kind="primary" if not cfg.get("mobile_https_url") else "outline",
                                      bold=True, padx=12, pady=4)
            self.btn_app.pack(side="left")
            self.lbl_app = tk.Label(ab, text="", font=(FONT, fs(9)), bg=C_SOFT, fg=C_MUTED, anchor="w",
                                    justify="left", wraplength=app.px(540))
            self.lbl_app.pack(fill="x")
            self.btn_link = None
            if not urls:
                tk.Label(self.body, text="Esta PC no está conectada a ninguna red.", font=(FONT, fs(10)),
                         bg=C_CARD, fg=C_ERR).pack(pady=20)
            else:
                self.var_url = tk.StringVar(value=urls[0][1])
                pick = tk.Frame(self.body, bg=C_CARD)
                pick.pack(fill="x", pady=(10, 4))
                for kind, url in urls:
                    txt = {"wifi": "En casa (mismo Wi-Fi)", "tailscale": "Fuera de casa (Tailscale)",
                           "app": "App instalable (https)"}[kind] + f":  {url}"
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

    def enable_app(self):
        self.btn_app.set_enabled(False)
        self.lbl_app.configure(text="Activando HTTPS en Tailscale…", fg=C_MUTED)
        port = int(self.app.cfg.get("mobile_port", 8765))

        def work():
            url, link, msg = enable_tailscale_https(port, on_link=lambda l: self.app.ui(self._app_link, l))
            self.app.ui(self._app_done, url, link, msg)
        threading.Thread(target=work, daemon=True).start()

    def _app_link(self, link):
        if not self.alive():
            return
        self.lbl_app.configure(fg=C_BLUE, text=("Falta un paso: se abrirá una página de Tailscale. Pulsa el botón "
                                                "para activar HTTPS («Enable»). Esta ventana sigue esperando…"))
        if not self.btn_link:
            self.btn_link = FlatButton(self.lbl_app.master, "Abrir enlace para activar HTTPS", lambda: open_url(link),
                                       kind="outline", padx=10, pady=3)
            self.btn_link.pack(anchor="w", pady=(4, 0))
        open_url(link)

    def _app_done(self, url, link, msg):
        if not self.alive():
            return
        self.btn_app.set_enabled(True)
        if url:
            self.app.cfg["mobile_https_url"] = url
            save_cfg(self.app.cfg)
            self.render()
            return
        self.lbl_app.configure(text=msg, fg=C_ERR if not link else C_BLUE)
        if link and not self.btn_link:
            self.btn_link = FlatButton(self.lbl_app.master, "Abrir enlace para activar HTTPS", lambda: open_url(link),
                                       kind="outline", padx=10, pady=3)
            self.btn_link.pack(anchor="w", pady=(4, 0))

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
        self.app.mobile.forget_sessions()
        save_cfg(self.app.cfg)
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
        self.instance_sock = None
        self.hidden = "--tray" in sys.argv
        self._pending_update = None
        self.tray = TrayIcon(lambda: self.ui(self.show_window), lambda: self.ui(self.quit_from_tray),
                             self.force_exit)
        if not self.tray.start() and self.hidden:
            self.hidden = False
            root.deiconify()
        if get_autostart():
            set_autostart(True)                  # por si el programa cambió de carpeta

        root.title(APP_NAME)
        root.geometry(f"{self.px(1180)}x{self.px(760)}")
        root.minsize(self.px(1000), self.px(660))
        self._icon()
        self.build_ui()
        root.bind_all("<MouseWheel>", self._wheel)
        root.protocol("WM_DELETE_WINDOW", self.close_window)
        root.protocol("WM_SAVE_YOURSELF", self.force_exit)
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
                        self.ui(self.offer_update, meta)
                except Exception:  # noqa
                    pass                       # sin internet o GitHub no responde: se intenta otro día
            auto_update_ytdlp(self.cfg)
        threading.Thread(target=work, daemon=True).start()

    def offer_update(self, meta):
        if self.hidden:
            self._pending_update = meta
            self.tray.balloon("Actualización disponible",
                              f"Versión {meta.get('version')}. Abre Yaku Studio para instalarla.")
        else:
            UpdateDialog(self, meta)

    # ── segundo plano ──
    def show_window(self):
        r = self.root
        r.deiconify()
        if r.state() == "iconic":
            r.state("normal")
        r.lift()
        try:
            r.attributes("-topmost", True)
            r.after(300, lambda: r.attributes("-topmost", False))
            r.focus_force()
        except tk.TclError:
            pass
        r.after(80, lambda: dark_titlebar(r, self.theme == "oscuro"))
        self.hidden = False
        if self._pending_update:
            meta, self._pending_update = self._pending_update, None
            r.after(400, lambda: UpdateDialog(self, meta))

    def close_window(self):
        if self.tray.ok and self.cfg.get("tray_close", True):
            self.root.withdraw()             # sin avisos: queda en silencio junto al reloj
            self.hidden = True
        else:
            self.quit()

    def force_exit(self):
        """Windows o un instalador piden cerrar: se cierra sin preguntar."""
        try:
            for name in ("download", "convert"):
                for it in self.pages[name].items:
                    it.cancel = True
                    kill_tree(it.holder.get("proc"))
            kill_tree(self.pages["edit"].holder.get("proc"))
            self.alarm.stop()
            self.mobile.stop()
            save_cfg(self.cfg)
            self._release()
        except Exception:  # noqa
            pass
        os._exit(0)

    def quit_from_tray(self):
        if self.busy():
            self.show_window()
        self.quit()

    def _release(self):
        self.tray.stop()
        release_instance(self.instance_sock)
        self.instance_sock = None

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
        self._release()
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
                self.mobile.forget_sessions()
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
        self._release()
        self.root.destroy()


# ───────────────────────── segundo plano (junto al reloj) ─────────────────────────
INSTANCE_PORT = 47651
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def claim_instance():
    """Evita abrir dos Yaku Studio a la vez. Devuelve el socket si somos el primero,
    False si ya había uno abierto (y le pedimos que se muestre), None si no se pudo comprobar."""
    restarting = "--restart" in sys.argv
    for _ in range(40 if restarting else 1):       # al reiniciar, esperar a que se cierre la copia anterior
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            if IS_WIN:
                s.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_EXCLUSIVEADDRUSE", -5), 1)
            s.bind(("127.0.0.1", INSTANCE_PORT))
            s.listen(4)
            return s
        except OSError:
            s.close()
            if restarting:
                time.sleep(0.25)
    if restarting:
        return None                                  # no se liberó: abrir igual
    try:
        c = socket.create_connection(("127.0.0.1", INSTANCE_PORT), timeout=2)
        c.sendall(b"tray" if "--tray" in sys.argv else b"show")
        c.close()
        return False
    except OSError:
        return None


def release_instance(sock):
    if not sock:
        return
    try:
        sock.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    try:
        sock.close()
    except OSError:
        pass


def listen_instance(sock, on_show):
    def loop():
        while True:
            try:
                c, _ = sock.accept()
            except OSError:
                return
            try:
                c.settimeout(2)
                if c.recv(16).startswith(b"show"):
                    on_show()
            except OSError:
                pass
            finally:
                c.close()
    threading.Thread(target=loop, daemon=True).start()


def autostart_command():
    if FROZEN:
        return f'"{sys.executable}" --tray'
    exe = sys.executable
    if IS_WIN and os.path.basename(exe).lower() == "python.exe":
        w = os.path.join(os.path.dirname(exe), "pythonw.exe")
        exe = w if os.path.exists(w) else exe
    return f'"{exe}" "{os.path.abspath(__file__)}" --tray'


def get_autostart():
    if not IS_WIN:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, APP_NAME)
        return True
    except OSError:
        return False


def set_autostart(on):
    if not IS_WIN:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if on:
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, autostart_command())
            else:
                try:
                    winreg.DeleteValue(k, APP_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


class TrayIcon:
    """Ícono de Yaku Studio junto al reloj de Windows (sin librerías extra)."""
    WM_TRAY = 0x8000 + 0x51

    def __init__(self, on_open, on_quit, on_end=None):
        self.on_open, self.on_quit, self.on_end = on_open, on_quit, on_end
        self.ok = False
        self.hwnd = None

    def start(self):
        if not IS_WIN:
            return False
        try:
            self._setup()
            self.ok = bool(self._notify(0, 0x1 | 0x2 | 0x4))       # NIM_ADD: mensaje, ícono, texto
        except Exception:  # noqa
            self.ok = False
        return self.ok

    def _setup(self):
        import ctypes
        from ctypes import wintypes
        self.ct, self.wt = ctypes, wintypes
        u, k = ctypes.windll.user32, ctypes.windll.kernel32
        self.u = u
        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

        class WNDCLASSW(ctypes.Structure):
            _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                        ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HICON),
                        ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HBRUSH),
                        ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]

        class NOTIFYICONDATAW(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("hWnd", wintypes.HWND), ("uID", wintypes.UINT),
                        ("uFlags", wintypes.UINT), ("uCallbackMessage", wintypes.UINT), ("hIcon", wintypes.HICON),
                        ("szTip", ctypes.c_wchar * 128), ("dwState", wintypes.DWORD),
                        ("dwStateMask", wintypes.DWORD), ("szInfo", ctypes.c_wchar * 256),
                        ("uVersion", wintypes.UINT), ("szInfoTitle", ctypes.c_wchar * 64),
                        ("dwInfoFlags", wintypes.DWORD), ("guidItem", ctypes.c_byte * 16),
                        ("hBalloonIcon", wintypes.HICON)]
        self.NID = NOTIFYICONDATAW
        u.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        u.DefWindowProcW.restype = LRESULT
        u.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                                      ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND,
                                      wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
        u.CreateWindowExW.restype = wintypes.HWND
        u.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int,
                                 wintypes.UINT]
        u.LoadImageW.restype = wintypes.HANDLE
        u.CreatePopupMenu.restype = wintypes.HMENU
        u.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
        u.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                     wintypes.HWND, wintypes.LPVOID]
        u.DestroyMenu.argtypes = [wintypes.HMENU]
        u.SetForegroundWindow.argtypes = [wintypes.HWND]
        u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        u.DestroyWindow.argtypes = [wintypes.HWND]
        k.GetModuleHandleW.restype = wintypes.HMODULE
        ctypes.windll.shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
        self.taskbar_created = u.RegisterWindowMessageW("TaskbarCreated")

        def proc(h, msg, wp, lp):
            try:
                if msg == self.WM_TRAY:
                    ev = lp & 0xFFFF
                    if ev in (0x0202, 0x0203):                 # clic izquierdo / doble clic
                        self.on_open()
                    elif ev == 0x0205:                         # clic derecho
                        self._menu()
                    return 0
                if msg == self.taskbar_created and self.ok:   # el Explorador se reinició
                    self._notify(0, 0x1 | 0x2 | 0x4)
                # Un instalador, una actualización o el apagado de Windows piden cerrar: cerrar de verdad
                if msg == 0x0011:                              # WM_QUERYENDSESSION
                    return 1
                if (msg == 0x0016 and wp) or msg == 0x0010:    # WM_ENDSESSION / WM_CLOSE
                    if self.on_end:
                        self.on_end()
                    return 0
            except Exception:  # noqa
                pass
            return u.DefWindowProcW(h, msg, wp, lp)
        self._proc = WNDPROC(proc)                              # mantener la referencia viva
        hinst = k.GetModuleHandleW(None)
        wc = WNDCLASSW()
        wc.lpfnWndProc = self._proc
        wc.hInstance = hinst
        wc.lpszClassName = "YakuStudioTray"
        u.RegisterClassW(ctypes.byref(wc))
        self.hwnd = u.CreateWindowExW(0, "YakuStudioTray", "Yaku Studio", 0, 0, 0, 0, 0, None, None, hinst, None)
        if not self.hwnd:
            raise OSError("sin ventana")
        self.hicon = self._load_icon()

    def _load_icon(self):
        size = self.u.GetSystemMetrics(49) or 16                  # SM_CXSMICON
        ico = os.path.join(APP_DIR, "icon.ico")
        if not os.path.exists(ico):
            png = base64.b64decode(ICON_PNG)
            ico = os.path.join(tempfile.gettempdir(), "yaku_studio_tray.ico")
            with open(ico, "wb") as f:
                f.write(struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(png), 22) + png)
        return self.u.LoadImageW(None, ico, 1, size, size, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE

    def _notify(self, action, flags, title="", text=""):
        n = self.NID()
        n.cbSize = self.ct.sizeof(self.NID)
        n.hWnd, n.uID, n.uFlags = self.hwnd, 1, flags
        n.uCallbackMessage = self.WM_TRAY
        n.hIcon = self.hicon
        n.szTip = APP_NAME + " · clic para abrir"
        if flags & 0x10:
            n.szInfoTitle, n.szInfo, n.dwInfoFlags = title[:63], text[:255], 0x4   # NIIF_USER (logo)
        return self.ct.windll.shell32.Shell_NotifyIconW(action, self.ct.byref(n))

    def balloon(self, title, text):
        if self.ok:
            try:
                self._notify(1, 0x10, title, text)                 # NIM_MODIFY + NIF_INFO
            except Exception:  # noqa
                pass

    def _menu(self):
        u, wt = self.u, self.wt
        hm = u.CreatePopupMenu()
        u.AppendMenuW(hm, 0, 1, "Abrir Yaku Studio")
        u.AppendMenuW(hm, 0x800, 0, None)
        u.AppendMenuW(hm, 0, 2, "Salir de Yaku Studio")
        pt = wt.POINT()
        u.GetCursorPos(self.ct.byref(pt))
        u.SetForegroundWindow(self.hwnd)
        cmd = u.TrackPopupMenu(hm, 0x0100 | 0x0002 | 0x0020, pt.x, pt.y, 0, self.hwnd, None)
        u.PostMessageW(self.hwnd, 0, 0, 0)
        u.DestroyMenu(hm)
        if cmd == 1:
            self.on_open()
        elif cmd == 2:
            self.on_quit()

    def stop(self):
        if self.ok:
            try:
                self._notify(2, 0)                                  # NIM_DELETE
            except Exception:  # noqa
                pass
            self.ok = False
        if self.hwnd:
            try:
                self.u.DestroyWindow(self.hwnd)
            except Exception:  # noqa
                pass
            self.hwnd = None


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
    try:
        inst = claim_instance()
        if inst is False:
            return                               # ya estaba abierto: lo mostramos y salimos
        root = tk.Tk()
        if "--tray" in sys.argv:
            root.withdraw()                      # arranque con Windows: directo junto al reloj
        app = App(root)
        if inst:
            app.instance_sock = inst
            listen_instance(inst, lambda: app.ui(app.show_window))
        root.mainloop()
    except BaseException:
        write_crash_log()
        raise


def write_crash_log():
    """Si el programa no puede abrir, deja el motivo en «error.txt» para poder arreglarlo."""
    try:
        import traceback
        os.makedirs(UPDATE_DIR, exist_ok=True)
        with open(os.path.join(os.path.dirname(UPDATE_DIR), "error.txt"), "w", encoding="utf-8") as f:
            f.write(f"{APP_NAME} {APP_VERSION}  ·  {time.strftime('%d/%m/%Y %H:%M')}\n"
                    f"exe: {sys.executable}  frozen: {FROZEN}\n\n" + traceback.format_exc())
    except Exception:  # noqa
        pass


if __name__ == "__main__":
    main()
