# -*- coding: utf-8 -*-
"""LiveContainer HTTP API - Windows desktop client (Python stdlib only)."""
import ctypes
import http.client
import json
import os
import queue
import socket
import threading
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, simpledialog, ttk
from urllib.parse import quote

APP_NAME = "LiveContainer Client"
CONFIG_FILE = os.path.join(os.path.expanduser("~"), ".lcapi-gui.json")
CHUNK_SIZE = 4 * 1024 * 1024

BG = "#F4F6FA"
PANEL = "#FFFFFF"
INK = "#17243A"
MUTED = "#7D899B"
LINE = "#E4E9F0"
NAV = "#14243B"
ACCENT = "#3978F6"
ACCENT_DARK = "#2865DD"
GREEN = "#20A879"
RED = "#D95362"

THEMES = {
    "light": {
        "BG": "#F4F6FA", "PANEL": "#FFFFFF", "INK": "#17243A", "MUTED": "#7D899B",
        "LINE": "#E4E9F0", "NAV": "#14243B", "ACCENT": "#3978F6", "ACCENT_DARK": "#2865DD",
        "GREEN": "#20A879", "RED": "#D95362", "WARN_FG": "#B07816", "TABLE_HEADER": "#F5F7FA", "ROW_SELECTED": "#E8F0FF",
        "SCROLL_BG": "#E6EAF0", "PROGRESS_BG": "#E6ECF4", "ENTRY_BG": "#F5F7FA",
        "BADGE_BG": "#F1F3F6", "BADGE_OK_BG": "#E7F7F0", "BADGE_WARN_BG": "#FFF4DF", "BADGE_ERROR_BG": "#FFF0F1",
        "BTN_LIGHT": "#F3F6FA", "BTN_LIGHT_ACTIVE": "#E8EDF5", "BTN_DANGER": "#FFF0F1", "BTN_DANGER_ACTIVE": "#FFE3E5",
        "BRAND_BG": "#233B5D", "BRAND_FG": "#C9DCFF", "NAV_ACTIVE": "#243A59", "NAV_TEXT": "#AAB8CD", "NAV_MUTED": "#71839D",
    },
    "dark": {
        "BG": "#101827", "PANEL": "#192436", "INK": "#E6ECF5", "MUTED": "#9AA9BD",
        "LINE": "#2A394E", "NAV": "#121F31", "ACCENT": "#5B91FF", "ACCENT_DARK": "#477FEE",
        "GREEN": "#4AD0A1", "RED": "#FF7884", "WARN_FG": "#F0C35E", "TABLE_HEADER": "#202D40", "ROW_SELECTED": "#263957",
        "SCROLL_BG": "#35445A", "PROGRESS_BG": "#26344A", "ENTRY_BG": "#202D40",
        "BADGE_BG": "#273449", "BADGE_OK_BG": "#203B36", "BADGE_WARN_BG": "#3A3424", "BADGE_ERROR_BG": "#3A252F",
        "BTN_LIGHT": "#24344A", "BTN_LIGHT_ACTIVE": "#30425B", "BTN_DANGER": "#3A252F", "BTN_DANGER_ACTIVE": "#54303A",
        "BRAND_BG": "#263B5C", "BRAND_FG": "#DCE8FF", "NAV_ACTIVE": "#253A56", "NAV_TEXT": "#C2CDDD", "NAV_MUTED": "#8294AE",
    },
}


def enable_windows_dpi_awareness():
    if os.name != "nt":
        return
    try:
        if ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):
            return
    except (AttributeError, OSError):
        pass
    try:
        if ctypes.windll.shcore.SetProcessDpiAwareness(2) == 0:
            return
    except (AttributeError, OSError):
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except (AttributeError, OSError):
        pass


def fmt_size(n):
    try:
        n = float(n)
    except (TypeError, ValueError):
        return "—"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return ("%.1f %s" % (n, unit)) if unit != "B" else ("%d B" % n)
        n /= 1024.0


def fmt_date(value):
    try:
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(float(value)))
    except (TypeError, ValueError, OSError):
        return "—"


class APIError(Exception):
    pass


class LCClient:
    """One HTTP/1.1 connection per API request; file bodies are streamed."""
    def __init__(self, host, port, token, timeout=120):
        self.host = host.strip()
        self.port = int(port)
        self.token = token.strip()
        self.timeout = timeout

    @staticmethod
    def _url(path, query=None):
        if not query:
            return path
        parts = []
        for key, value in query.items():
            if value is None:
                continue
            if isinstance(value, bool):
                value = "true" if value else "false"
            parts.append("%s=%s" % (quote(str(key), safe=""), quote(str(value), safe="/")))
        return path + ("?" + "&".join(parts) if parts else "")

    def _connection(self):
        if not self.host:
            raise APIError("请输入设备地址。")
        return http.client.HTTPConnection(self.host, self.port, timeout=self.timeout)

    def _raise_response(self, response, data):
        try:
            obj = json.loads(data.decode("utf-8")) if data else {}
        except Exception:
            obj = {}
        message = obj.get("error") if isinstance(obj, dict) else None
        if not message:
            message = "HTTP %d" % response.status
        raise APIError(str(message))

    def request(self, method, path, query=None, body=None, file_path=None, progress=None):
        url = self._url(path, query)
        length = os.path.getsize(file_path) if file_path else (len(body) if body is not None else None)
        headers = {"Authorization": "Bearer " + self.token, "Connection": "close"}
        if file_path:
            headers["Content-Type"] = "application/octet-stream"
            headers["Content-Length"] = str(length)
        elif body is not None:
            headers["Content-Type"] = "application/json"
            headers["Content-Length"] = str(length)
        conn = self._connection()
        response = None
        try:
            conn.putrequest(method, url)
            for key, value in headers.items():
                conn.putheader(key, value)
            conn.endheaders()
            if body is not None:
                conn.send(body)
            if file_path:
                sent = 0
                with open(file_path, "rb") as stream:
                    while True:
                        block = stream.read(CHUNK_SIZE)
                        if not block:
                            break
                        conn.send(block)
                        sent += len(block)
                        if progress:
                            progress(sent, length)
            response = conn.getresponse()
            payload = response.read()
            if not payload:
                raise APIError("设备没有返回数据。请确认 LiveContainer 在前台运行且 HTTP API 已启用。")
            if response.status < 200 or response.status >= 300:
                self._raise_response(response, payload)
            try:
                envelope = json.loads(payload.decode("utf-8"))
            except Exception:
                raise APIError("服务器返回了无法识别的数据。")
            if not envelope.get("ok"):
                raise APIError(str(envelope.get("error") or "请求失败"))
            return envelope.get("data") or {}
        except socket.timeout:
            raise APIError("连接超时。请确认设备在线、LiveContainer 在前台并启用了 HTTP API。")
        except (ConnectionError, OSError, http.client.HTTPException) as exc:
            raise APIError("无法连接 %s:%s（%s）" % (self.host, self.port, exc))
        finally:
            conn.close()

    def download(self, virtual_path, local_path, progress=None):
        conn = self._connection()
        url = self._url("/api/v1/fs/download", {"path": virtual_path})
        headers = {"Authorization": "Bearer " + self.token, "Connection": "close"}
        temp_path = local_path + ".lcpart"
        try:
            conn.putrequest("GET", url)
            for key, value in headers.items():
                conn.putheader(key, value)
            conn.endheaders()
            response = conn.getresponse()
            if response.status < 200 or response.status >= 300:
                self._raise_response(response, response.read())
            total_header = response.getheader("Content-Length")
            total = int(total_header) if total_header and total_header.isdigit() else 0
            done = 0
            with open(temp_path, "wb") as stream:
                while True:
                    block = response.read(CHUNK_SIZE)
                    if not block:
                        break
                    stream.write(block)
                    done += len(block)
                    if progress:
                        progress(done, total)
            os.replace(temp_path, local_path)
            return done
        except socket.timeout:
            raise APIError("下载超时。请检查设备连接。")
        except (ConnectionError, OSError, http.client.HTTPException) as exc:
            raise APIError("下载失败：%s" % exc)
        finally:
            conn.close()
            try:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
            except OSError:
                pass


class LiveContainerApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_NAME)
        dpi_scale = float(self.root.tk.call("tk", "scaling"))
        ratio = max(1.0, dpi_scale / (4.0 / 3.0))
        window_scale = min(1.55, 1.0 + (ratio - 1.0) * 0.62)
        try:
            screen_w, screen_h = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            window_scale = max(1.0, min(window_scale, (screen_w - 40) / 1160.0, (screen_h - 100) / 760.0))
        except tk.TclError:
            pass
        self.root.geometry("%dx%d" % (round(1160 * window_scale), round(760 * window_scale)))
        self.root.minsize(round(1000 * window_scale), round(640 * window_scale))
        self.root.configure(bg=BG)
        self.queue = queue.Queue()
        self.busy = False
        self.client = None
        self.device_status = None
        self.apps = []
        self.current_path = "/private"
        self.page = "apps"
        self._load_config()
        self._set_palette(self.dark_mode)
        self.root.configure(bg=BG)
        self._style()
        self._build()
        self.root.after(100, self._poll)
        self.root.protocol("WM_DELETE_WINDOW", self._close)

    def _load_config(self):
        self.host_var = tk.StringVar(value="127.0.0.1")
        self.port_var = tk.StringVar(value="8080")
        self.token_var = tk.StringVar(value="")
        self.dark_mode = False
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.host_var.set(data.get("host", "127.0.0.1"))
            self.port_var.set(str(data.get("port", 8080)))
            self.dark_mode = bool(data.get("dark_mode", False))
        except (OSError, ValueError, TypeError):
            pass

    def _save_config(self):
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump({"host": self.host_var.get().strip(), "port": self.port_var.get().strip(), "dark_mode": self.dark_mode}, f)
        except OSError:
            pass

    def _set_palette(self, dark):
        globals().update(THEMES["dark" if dark else "light"])

    def _toggle_theme(self):
        previous = THEMES["dark" if self.dark_mode else "light"]
        self.dark_mode = not self.dark_mode
        current = THEMES["dark" if self.dark_mode else "light"]
        bg_roles = ("BG", "PANEL", "NAV", "ACCENT", "ACCENT_DARK", "TABLE_HEADER", "ROW_SELECTED",
                    "SCROLL_BG", "PROGRESS_BG", "ENTRY_BG", "BADGE_BG", "BADGE_OK_BG", "BADGE_WARN_BG",
                    "BADGE_ERROR_BG", "BTN_LIGHT", "BTN_LIGHT_ACTIVE", "BTN_DANGER", "BTN_DANGER_ACTIVE",
                    "BRAND_BG", "NAV_ACTIVE")
        fg_roles = ("INK", "MUTED", "GREEN", "RED", "WARN_FG", "BRAND_FG", "NAV_TEXT", "NAV_MUTED")
        bg_map = {previous[key].lower(): current[key] for key in bg_roles}
        fg_map = {previous[key].lower(): current[key] for key in fg_roles}
        line_map = {previous["LINE"].lower(): current["LINE"]}
        accent_map = {previous["ACCENT"].lower(): current["ACCENT"]}
        widget_maps = {"bg": bg_map, "fg": fg_map, "activebackground": bg_map,
                       "activeforeground": fg_map, "highlightbackground": line_map,
                       "highlightcolor": accent_map, "selectcolor": bg_map, "insertbackground": fg_map}
        self._set_palette(self.dark_mode)
        self._recolor_widgets(self.root, widget_maps)
        self.root.configure(bg=BG)
        self._style()
        self.theme_button.configure(text="☀  日间模式" if self.dark_mode else "☾  夜间模式")
        self._save_config()

    def _recolor_widgets(self, widget, widget_maps):
        for option, mapping in widget_maps.items():
            try:
                value = str(widget.cget(option)).lower()
                if value in mapping:
                    widget.configure(**{option: mapping[value]})
            except (tk.TclError, TypeError):
                pass
        for child in widget.winfo_children():
            self._recolor_widgets(child, widget_maps)

    def _style(self):
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        row_height = max(36, round(27 * float(self.root.tk.call("tk", "scaling"))) )
        style.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=INK,
                        rowheight=row_height, borderwidth=0, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", background=TABLE_HEADER, foreground=MUTED,
                        relief="flat", borderwidth=0, font=("Segoe UI", 9, "bold"), padding=(10, 9))
        style.map("Treeview", background=[("selected", ROW_SELECTED)], foreground=[("selected", INK)])
        style.configure("Vertical.TScrollbar", background=SCROLL_BG, troughcolor=PANEL, borderwidth=0)
        style.configure("Horizontal.TProgressbar", troughcolor=PROGRESS_BG, background=ACCENT,
                        bordercolor=PROGRESS_BG, lightcolor=ACCENT, darkcolor=ACCENT)
        self.font = tkfont.Font(family="Segoe UI", size=10)
        self.bold = tkfont.Font(family="Segoe UI", size=10, weight="bold")
        self.title_font = tkfont.Font(family="Segoe UI", size=21, weight="bold")

    def _build(self):
        self.shell = tk.Frame(self.root, bg=BG)
        self.shell.pack(fill="both", expand=True)
        self.sidebar = tk.Frame(self.shell, bg=NAV, width=208)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        brand = tk.Frame(self.sidebar, bg=NAV)
        brand.pack(fill="x", padx=22, pady=(26, 36))
        tk.Label(brand, text="LC", bg=BRAND_BG, fg=BRAND_FG, font=("Segoe UI", 13, "bold"),
                 width=3, height=1, pady=7).pack(side="left")
        tk.Label(brand, text="LiveContainer", bg=NAV, fg="#FFFFFF", font=("Segoe UI", 12, "bold")
                 ).pack(side="left", padx=(11, 0))
        self.nav_buttons = {}
        for key, label in (("apps", "应用"), ("files", "文件")):
            b = tk.Button(self.sidebar, text="  " + label, anchor="w", command=lambda k=key: self._show_page(k),
                          font=("Segoe UI", 10, "bold"), bd=0, relief="flat", padx=18, pady=13,
                          cursor="hand2", bg=NAV, fg=NAV_TEXT, activebackground=NAV_ACTIVE,
                          activeforeground="#FFFFFF")
            b.pack(fill="x", padx=12, pady=3)
            self.nav_buttons[key] = b
        tk.Label(self.sidebar, text="HTTP API  ·  v1", bg=NAV, fg=NAV_MUTED,
                 font=("Segoe UI", 9)).pack(side="bottom", anchor="w", padx=23, pady=22)

        self.main = tk.Frame(self.shell, bg=BG)
        self.main.pack(side="left", fill="both", expand=True)
        self._build_connection_bar()
        self.body = tk.Frame(self.main, bg=BG)
        self.body.pack(fill="both", expand=True, padx=30, pady=(22, 14))
        self.status_var = tk.StringVar(value="未连接")
        self.status_line = tk.Label(self.main, textvariable=self.status_var, anchor="w", bg=BG, fg=MUTED,
                                    font=("Segoe UI", 9))
        self.status_line.pack(fill="x", padx=31, pady=(0, 5))
        self.progress = ttk.Progressbar(self.main, mode="determinate", maximum=100)
        self.progress.pack(fill="x", padx=30, pady=(0, 15))
        self._build_apps_page()
        self._build_files_page()
        self._show_page("apps")

    def _build_connection_bar(self):
        bar = tk.Frame(self.main, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        bar.pack(fill="x", padx=26, pady=(20, 0))
        row = tk.Frame(bar, bg=PANEL)
        row.pack(fill="x", padx=18, pady=13)
        tk.Label(row, text="设备", bg=PANEL, fg=MUTED, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 9))
        self.host_entry = self._entry(row, self.host_var, width=18)
        self.host_entry.pack(side="left", ipady=7, padx=(0, 8))
        tk.Label(row, text=":", bg=PANEL, fg=MUTED, font=("Segoe UI", 11)).pack(side="left")
        self.port_entry = self._entry(row, self.port_var, width=7, justify="center")
        self.port_entry.pack(side="left", ipady=7, padx=(7, 15))
        tk.Label(row, text="Token", bg=PANEL, fg=MUTED, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 8))
        self._entry(row, self.token_var, width=30, show="●").pack(side="left", ipady=7, padx=(0, 10))
        self.connect_button = tk.Button(row, text="连接", command=self._connect, bg=ACCENT, fg="white",
                                        activebackground=ACCENT_DARK, activeforeground="white", bd=0,
                                        padx=19, pady=9, font=("Segoe UI", 9, "bold"), cursor="hand2")
        self.connect_button.pack(side="left")
        self.connection_badge = tk.Label(row, text="●  未连接", bg=BADGE_BG, fg=MUTED,
                                         font=("Segoe UI", 9, "bold"), padx=11, pady=7)
        self.connection_badge.pack(side="right", padx=(8, 0))
        self.theme_button = tk.Button(row, text="☾  夜间模式" if not self.dark_mode else "☀  日间模式",
                                      command=self._toggle_theme, bg=BTN_LIGHT, fg=INK, bd=0,
                                      activebackground=BTN_LIGHT_ACTIVE, activeforeground=INK, padx=12, pady=8,
                                      font=("Segoe UI", 9, "bold"), cursor="hand2")
        self.theme_button.pack(side="right", padx=(0, 10))

    def _entry(self, parent, variable, width=20, show=None, justify="left"):
        e = tk.Entry(parent, textvariable=variable, width=width, show=show, justify=justify,
                     relief="flat", bd=0, bg=ENTRY_BG, fg=INK, insertbackground=INK,
                     font=("Segoe UI", 10), highlightthickness=1, highlightbackground=LINE,
                     highlightcolor=ACCENT)
        return e

    def _page_heading(self, parent, title, subtitle=""):
        head = tk.Frame(parent, bg=BG)
        head.pack(fill="x", pady=(0, 18))
        tk.Label(head, text=title, bg=BG, fg=INK, font=self.title_font).pack(anchor="w")
        if subtitle:
            tk.Label(head, text=subtitle, bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", pady=(4, 0))
        return head

    def _card(self, parent, **kwargs):
        return tk.Frame(parent, bg=PANEL, highlightbackground=LINE, highlightthickness=1, **kwargs)

    def _build_apps_page(self):
        self.apps_page = tk.Frame(self.body, bg=BG)
        head = self._page_heading(self.apps_page, "应用", "")
        self.version_label = tk.Label(head, text="", bg=BG, fg=MUTED, font=("Segoe UI", 9))
        self.version_label.pack(anchor="w", pady=(4, 0))
        stats = tk.Frame(self.apps_page, bg=BG)
        stats.pack(fill="x", pady=(0, 17))
        self.app_count_var = tk.StringVar(value="—")
        self.port_status_var = tk.StringVar(value="—")
        self.container_var = tk.StringVar(value="—")
        self._stat_card(stats, "已安装", self.app_count_var, 0)
        self._stat_card(stats, "API 端口", self.port_status_var, 1)
        self._stat_card(stats, "运行模式", self.container_var, 2)
        list_card = self._card(self.apps_page)
        list_card.pack(fill="both", expand=True)
        toolbar = tk.Frame(list_card, bg=PANEL)
        toolbar.pack(fill="x", padx=16, pady=14)
        tk.Label(toolbar, text="搜索", bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(side="left", padx=(0, 8))
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self._render_apps())
        search = self._entry(toolbar, self.search_var, width=30)
        search.pack(side="left", ipady=7)
        search.insert(0, "")
        self.hidden_var = tk.BooleanVar(value=True)
        tk.Checkbutton(toolbar, text="显示隐藏应用", variable=self.hidden_var, bg=PANEL, fg=MUTED,
                       activebackground=PANEL, selectcolor=PANEL, font=("Segoe UI", 9),
                       command=self._refresh_apps).pack(side="left", padx=12)
        self._button(toolbar, "刷新", self._refresh_apps, kind="light").pack(side="right", padx=(8, 0))
        self._button(toolbar, "安装 IPA", self._install_dialog, kind="primary").pack(side="right")
        tree_wrap = tk.Frame(list_card, bg=PANEL)
        tree_wrap.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.apps_tree = ttk.Treeview(tree_wrap, columns=("bundle", "version", "flags"), show="tree headings", selectmode="browse")
        self.apps_tree.heading("#0", text="名称", anchor="w")
        self.apps_tree.heading("bundle", text="Bundle ID", anchor="w")
        self.apps_tree.heading("version", text="版本", anchor="w")
        self.apps_tree.heading("flags", text="状态", anchor="w")
        self.apps_tree.column("#0", width=230, minwidth=150, anchor="w")
        self.apps_tree.column("bundle", width=370, minwidth=190, anchor="w")
        self.apps_tree.column("version", width=105, minwidth=70, anchor="w")
        self.apps_tree.column("flags", width=170, minwidth=100, anchor="w")
        scroll = ttk.Scrollbar(tree_wrap, orient="vertical", command=self.apps_tree.yview)
        self.apps_tree.configure(yscrollcommand=scroll.set)
        self.apps_tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.apps_tree.bind("<Double-1>", lambda _e: self._open_app_container())
        actions = tk.Frame(self.apps_page, bg=BG)
        actions.pack(fill="x", pady=(12, 0))
        tk.Label(actions, text="双击应用可打开其数据目录", bg=BG, fg=MUTED,
                 font=("Segoe UI", 9)).pack(side="left")
        self._button(actions, "卸载", self._uninstall_selected, kind="danger").pack(side="right")
        self._button(actions, "打开容器", self._open_app_container, kind="light").pack(side="right", padx=8)

    def _stat_card(self, parent, title, variable, col):
        card = self._card(parent)
        card.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 8, 0 if col == 2 else 8))
        parent.grid_columnconfigure(col, weight=1)
        tk.Label(card, text=title, bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=16, pady=(12, 2))
        tk.Label(card, textvariable=variable, bg=PANEL, fg=INK, font=("Segoe UI", 16, "bold")).pack(anchor="w", padx=16, pady=(0, 12))

    def _build_files_page(self):
        self.files_page = tk.Frame(self.body, bg=BG)
        head = self._page_heading(self.files_page, "文件", "")
        self.file_count_label = tk.Label(head, text="", bg=BG, fg=MUTED, font=("Segoe UI", 9))
        self.file_count_label.pack(anchor="w", pady=(4, 0))
        card = self._card(self.files_page)
        card.pack(fill="both", expand=True)
        top = tk.Frame(card, bg=PANEL)
        top.pack(fill="x", padx=16, pady=14)
        self.path_var = tk.StringVar(value="/private")
        self.path_entry = self._entry(top, self.path_var, width=56)
        self.path_entry.pack(side="left", fill="x", expand=True, ipady=7)
        self.path_entry.bind("<Return>", lambda _e: self._list_files())
        self._button(top, "打开", self._list_files, kind="primary").pack(side="left", padx=(8, 0))
        self._button(top, "上级", self._parent_directory, kind="light").pack(side="left", padx=(8, 0))
        actions = tk.Frame(card, bg=PANEL)
        actions.pack(fill="x", padx=16, pady=(0, 12))
        self._button(actions, "上传", self._upload_dialog, kind="light").pack(side="left")
        self._button(actions, "下载", self._download_dialog, kind="light").pack(side="left", padx=7)
        self._button(actions, "重命名", self._rename_selected, kind="light").pack(side="left")
        self._button(actions, "删除", self._delete_selected, kind="danger").pack(side="right")
        wrap = tk.Frame(card, bg=PANEL)
        wrap.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.files_tree = ttk.Treeview(wrap, columns=("kind", "size", "modified"), show="tree headings", selectmode="browse")
        self.files_tree.heading("#0", text="名称", anchor="w")
        self.files_tree.heading("kind", text="类型", anchor="w")
        self.files_tree.heading("size", text="大小", anchor="e")
        self.files_tree.heading("modified", text="修改时间", anchor="w")
        self.files_tree.column("#0", width=440, minwidth=180, anchor="w")
        self.files_tree.column("kind", width=100, minwidth=70, anchor="w")
        self.files_tree.column("size", width=120, minwidth=90, anchor="e")
        self.files_tree.column("modified", width=170, minwidth=120, anchor="w")
        scroll = ttk.Scrollbar(wrap, orient="vertical", command=self.files_tree.yview)
        self.files_tree.configure(yscrollcommand=scroll.set)
        self.files_tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.files_tree.bind("<Double-1>", self._file_double_click)

    def _button(self, parent, text, command, kind="light"):
        palette = {"primary": (ACCENT, "#FFFFFF", ACCENT_DARK), "light": (BTN_LIGHT, INK, BTN_LIGHT_ACTIVE),
                   "danger": (BTN_DANGER, RED, BTN_DANGER_ACTIVE)}
        bg, fg, active = palette[kind]
        return tk.Button(parent, text=text, command=command, bg=bg, fg=fg, activebackground=active,
                         activeforeground=fg, bd=0, relief="flat", padx=14, pady=8,
                         font=("Segoe UI", 9, "bold"), cursor="hand2")

    def _show_page(self, name):
        self.page = name
        for child in self.body.winfo_children():
            child.pack_forget()
        (self.apps_page if name == "apps" else self.files_page).pack(fill="both", expand=True)
        for key, button in self.nav_buttons.items():
            button.configure(bg=NAV_ACTIVE if key == name else NAV,
                             fg="#FFFFFF" if key == name else NAV_TEXT)
        if name == "files" and self.client:
            self._list_files()

    def _client_from_fields(self):
        try:
            port = int(self.port_var.get().strip())
            if not 1 <= port <= 65535:
                raise ValueError()
        except ValueError:
            raise APIError("端口需为 1–65535 之间的整数。")
        token = self.token_var.get().strip()
        if not token:
            raise APIError("请输入 API Token。")
        return LCClient(self.host_var.get(), port, token)

    def _connect(self):
        try:
            client = self._client_from_fields()
        except APIError as exc:
            messagebox.showwarning("连接", str(exc), parent=self.root)
            return
        self.client = client
        self._save_config()
        self._set_badge("正在连接", BADGE_WARN_BG, WARN_FG)
        self._start_task("正在连接…", lambda: (client.request("GET", "/api/v1/status"), client),
                         self._connected)

    def _connected(self, result):
        status, client = result
        self.client = client
        self.device_status = status
        self._set_badge("已连接", BADGE_OK_BG, GREEN)
        self.app_count_var.set(str(status.get("appCount", "—")))
        self.port_status_var.set(str(status.get("port", "—")))
        mode = "子容器 · 只读" if status.get("multiLCStatus") == 2 else "主容器"
        self.container_var.set(mode)
        self.version_label.configure(text="LiveContainer  " + str(status.get("version", "")))
        self.status_var.set("在线 · " + self.host_var.get().strip() + ":" + str(status.get("port", self.port_var.get())))
        self._refresh_apps()

    def _set_badge(self, text, bg, fg):
        self.connection_badge.configure(text="●  " + text, bg=bg, fg=fg)

    def _refresh_device_state(self):
        if not self.client:
            return
        client = self.client
        def loaded(status):
            self.device_status = status
            self.app_count_var.set(str(status.get("appCount", len(self.apps))))
            self.port_status_var.set(str(status.get("port", "—")))
            self.container_var.set("子容器 · 只读" if status.get("multiLCStatus") == 2 else "主容器")
            self.version_label.configure(text="LiveContainer  " + str(status.get("version", "")))
            self._refresh_apps()
        self._start_task("正在更新…", lambda: client.request("GET", "/api/v1/status"), loaded)

    def _refresh_apps(self):
        if not self.client:
            return
        client = self.client
        include_hidden = self.hidden_var.get()
        self._start_task("正在加载应用…",
                         lambda: client.request("GET", "/api/v1/apps", {"includeHidden": include_hidden}),
                         self._apps_loaded)

    def _apps_loaded(self, data):
        self.apps = data.get("apps", [])
        if self.device_status is not None:
            self.app_count_var.set(str(self.device_status.get("appCount", len(self.apps))))
        self._render_apps()

    def _render_apps(self):
        if not hasattr(self, "apps_tree"):
            return
        query = self.search_var.get().strip().casefold()
        self.apps_tree.delete(*self.apps_tree.get_children())
        for index, app in enumerate(self.apps):
            if not self.hidden_var.get() and app.get("isHidden"):
                continue
            name = str(app.get("displayName") or app.get("bundleIdentifier") or "未命名应用")
            bundle = str(app.get("bundleIdentifier") or app.get("relativeBundlePath") or "")
            if query and query not in (name + " " + bundle).casefold():
                continue
            flags = []
            if app.get("isHidden"):
                flags.append("隐藏")
            if app.get("isShared"):
                flags.append("共享")
            if app.get("isJITNeeded"):
                flags.append("JIT")
            self.apps_tree.insert("", "end", iid=str(index), text=name,
                                  values=(bundle, str(app.get("version") or "—"), " · ".join(flags) or "正常"))

    def _selected_app(self):
        selection = self.apps_tree.selection()
        if not selection:
            return None
        try:
            return self.apps[int(selection[0])]
        except (ValueError, IndexError):
            return None

    def _install_dialog(self):
        if not self.client:
            messagebox.showinfo("安装 IPA", "请先连接设备。", parent=self.root)
            return
        if self.device_status and self.device_status.get("multiLCStatus") == 2:
            messagebox.showwarning("安装 IPA", "当前为只读子容器。", parent=self.root)
            return
        file_path = filedialog.askopenfilename(parent=self.root, title="选择 IPA 文件",
                                               filetypes=[("iOS 应用", "*.ipa"), ("所有文件", "*.*")])
        if not file_path:
            return
        overwrite = messagebox.askyesno("安装 IPA", "覆盖已有同 Bundle ID 应用？\n选择“否”会作为另一份应用安装。", parent=self.root)
        client = self.client
        size = os.path.getsize(file_path)
        self._start_task("正在安装 · " + fmt_size(size),
                         lambda: client.request("POST", "/api/v1/apps/install", {"overwrite": overwrite},
                                                file_path=file_path, progress=self._progress),
                         self._installed)

    def _installed(self, app):
        self.status_var.set("已安装 · %s" % (app.get("displayName") or app.get("bundleIdentifier") or "IPA"))
        if app.get("signWarning"):
            messagebox.showwarning("安装完成", "应用已放入容器，但签名未成功：\n" + str(app["signWarning"]), parent=self.root)
        self._refresh_device_state()

    def _uninstall_selected(self):
        app = self._selected_app()
        if not app:
            messagebox.showinfo("卸载应用", "请先选择一个应用。", parent=self.root)
            return
        if self.device_status and self.device_status.get("multiLCStatus") == 2:
            messagebox.showwarning("卸载应用", "当前为只读子容器。", parent=self.root)
            return
        name = app.get("displayName") or app.get("bundleIdentifier") or "该应用"
        if not messagebox.askyesno("卸载应用", "卸载「%s」？\n应用数据也将删除。" % name, parent=self.root):
            return
        client = self.client
        body = json.dumps({"relativeBundlePath": app.get("relativeBundlePath") or app.get("bundleIdentifier"),
                           "keepData": False}).encode("utf-8")
        self._start_task("正在卸载…", lambda: client.request("POST", "/api/v1/apps/uninstall", body=body),
                         lambda _d: self._refresh_device_state())

    def _open_app_container(self):
        app = self._selected_app()
        if not app:
            messagebox.showinfo("应用容器", "请先选择一个应用。", parent=self.root)
            return
        containers = app.get("containers") or []
        if not containers:
            messagebox.showinfo("应用容器", "该应用尚无数据容器。", parent=self.root)
            return
        mount = "/shared" if app.get("isShared") else "/private"
        self.path_var.set(mount + "/Data/Application/" + str(containers[0]))
        self._show_page("files")

    def _normalize_virtual(self, path):
        path = path.strip().replace("\\", "/")
        if not path.startswith("/"):
            path = "/" + path
        parts = []
        for part in path.split("/"):
            if not part or part == ".":
                continue
            if part == "..":
                if parts:
                    parts.pop()
                continue
            parts.append(part)
        result = "/" + "/".join(parts)
        if not (result == "/private" or result.startswith("/private/") or result == "/shared" or result.startswith("/shared/")):
            raise APIError("路径需位于 /private 或 /shared 下。")
        return result

    def _list_files(self):
        if not self.client:
            return
        try:
            path = self._normalize_virtual(self.path_var.get())
        except APIError as exc:
            messagebox.showwarning("文件", str(exc), parent=self.root)
            return
        self.path_var.set(path)
        client = self.client
        self._start_task("正在读取…", lambda: client.request("GET", "/api/v1/fs/list", {"path": path}),
                         self._files_loaded)

    def _files_loaded(self, data):
        self.current_path = data.get("path", self.path_var.get())
        self.path_var.set(self.current_path)
        items = data.get("items", [])
        self.files_tree.delete(*self.files_tree.get_children())
        for index, item in enumerate(items):
            is_dir = bool(item.get("isDirectory"))
            label = str(item.get("name", "")) + ("  ↗" if item.get("isSymbolicLink") else "")
            self.files_tree.insert("", "end", iid=str(index), text=label,
                                   values=("文件夹" if is_dir else "文件",
                                           "—" if is_dir else fmt_size(item.get("size", 0)),
                                           fmt_date(item.get("modificationDate"))))
        self.file_items = items
        self.file_count_label.configure(text="%d 项" % len(items))

    def _selected_file(self):
        selection = self.files_tree.selection()
        if not selection:
            return None
        try:
            return self.file_items[int(selection[0])]
        except (ValueError, IndexError, AttributeError):
            return None

    def _file_double_click(self, _event):
        item = self._selected_file()
        if item and item.get("isDirectory"):
            self.path_var.set(item.get("virtualPath", self.current_path))
            self._list_files()
        elif item:
            self._download_dialog()

    def _parent_directory(self):
        try:
            path = self._normalize_virtual(self.path_var.get())
        except APIError:
            path = "/private"
        if path in ("/private", "/shared"):
            return
        parent = path.rsplit("/", 1)[0] or "/private"
        if parent not in ("/private", "/shared") and not parent.startswith(("/private/", "/shared/")):
            parent = "/private"
        self.path_var.set(parent)
        self._list_files()

    def _upload_dialog(self):
        if not self.client:
            messagebox.showinfo("上传", "请先连接设备。", parent=self.root)
            return
        try:
            directory = self._normalize_virtual(self.path_var.get())
        except APIError as exc:
            messagebox.showwarning("上传", str(exc), parent=self.root)
            return
        local = filedialog.askopenfilename(parent=self.root, title="选择要上传的文件")
        if not local:
            return
        remote = directory.rstrip("/") + "/" + os.path.basename(local)
        overwrite = messagebox.askyesno("上传", "如果目标文件已存在，是否覆盖？", parent=self.root)
        client = self.client
        self._start_task("正在上传 · " + fmt_size(os.path.getsize(local)),
                         lambda: client.request("POST", "/api/v1/fs/upload",
                                                {"path": remote, "overwrite": overwrite},
                                                file_path=local, progress=self._progress),
                         lambda _d: self._list_files())

    def _download_dialog(self):
        item = self._selected_file()
        if not item:
            messagebox.showinfo("下载", "请先选择一个文件。", parent=self.root)
            return
        if item.get("isDirectory"):
            messagebox.showinfo("下载", "请选择文件。", parent=self.root)
            return
        destination = filedialog.asksaveasfilename(parent=self.root, title="保存文件",
                                                   initialfile=item.get("name", "download"))
        if not destination:
            return
        client = self.client
        remote = item.get("virtualPath")
        self._start_task("正在下载…", lambda: client.download(remote, destination, self._progress),
                         lambda size: self.status_var.set("下载完成 · " + fmt_size(size)))

    def _rename_selected(self):
        item = self._selected_file()
        if not item:
            messagebox.showinfo("重命名", "请先选择一个项目。", parent=self.root)
            return
        new_name = simpledialog.askstring("重命名", "名称", initialvalue=item.get("name", ""), parent=self.root)
        if not new_name or new_name == item.get("name"):
            return
        if "/" in new_name or "\\" in new_name:
            messagebox.showwarning("重命名", "名称不能包含路径分隔符。", parent=self.root)
            return
        source = item.get("virtualPath")
        target = self.current_path.rstrip("/") + "/" + new_name
        client = self.client
        body = json.dumps({"from": source, "to": target, "overwrite": False}).encode("utf-8")
        self._start_task("正在重命名…", lambda: client.request("POST", "/api/v1/fs/rename", body=body),
                         lambda _d: self._list_files())

    def _delete_selected(self):
        item = self._selected_file()
        if not item:
            messagebox.showinfo("删除", "请先选择一个项目。", parent=self.root)
            return
        path = item.get("virtualPath", "")
        if path in ("/private", "/shared"):
            messagebox.showwarning("删除", "不能删除挂载根目录。", parent=self.root)
            return
        if not messagebox.askyesno("删除", "删除「%s」？" % item.get("name", ""), parent=self.root):
            return
        client = self.client
        self._start_task("正在删除…", lambda: client.request("DELETE", "/api/v1/fs/delete", {"path": path}),
                         lambda _d: self._list_files())

    def _progress(self, done, total):
        self.queue.put(("progress", done, total))

    def _start_task(self, label, operation, on_success=None):
        if self.busy:
            return
        self.busy = True
        self.progress.configure(value=0, mode="determinate")
        self.status_var.set(label)
        self.connect_button.configure(state="disabled")
        def worker():
            try:
                result = operation()
                self.queue.put(("done", result, on_success))
            except Exception as exc:
                self.queue.put(("error", str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def _poll(self):
        try:
            while True:
                item = self.queue.get_nowait()
                if item[0] == "progress":
                    done, total = item[1], item[2]
                    if total:
                        self.progress.configure(value=min(100, done * 100.0 / total))
                        self.status_var.set("传输中 · %s / %s" % (fmt_size(done), fmt_size(total)))
                    else:
                        self.status_var.set("传输中 · " + fmt_size(done))
                elif item[0] == "done":
                    self.busy = False
                    self.connect_button.configure(state="normal")
                    self.progress.configure(value=0)
                    result, callback = item[1], item[2]
                    self.status_var.set("完成")
                    if callback:
                        try:
                            callback(result)
                        except Exception as exc:
                            messagebox.showerror("操作失败", str(exc), parent=self.root)
                elif item[0] == "error":
                    self.busy = False
                    self.connect_button.configure(state="normal")
                    self.progress.configure(value=0)
                    self.status_var.set("操作未完成")
                    if "无法连接" in item[1] or "没有返回数据" in item[1] or "超时" in item[1]:
                        self._set_badge("连接中断", BADGE_ERROR_BG, RED)
                    messagebox.showerror("操作失败", item[1], parent=self.root)
        except queue.Empty:
            pass
        self.root.after(100, self._poll)

    def _close(self):
        self.token_var.set("")
        self.root.destroy()


def main():
    enable_windows_dpi_awareness()
    root = tk.Tk()
    LiveContainerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
