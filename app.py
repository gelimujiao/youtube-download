import json
import os
import queue
import shutil
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

APP_TITLE = "YouTube Downloader Pro"
SETTINGS_FILE = Path("downloader_settings.json")
STARTUP_NOTICE = (
    "本软件由 ocean_liu 开发，供免费使用。\n"
    "如有代码开发需求，可以联系本人微信：oushen_liu。\n"
    "恭祝大家身体健康，万事如意。"
)


def _ffmpeg_executable_name() -> str:
    return "ffmpeg.exe" if os.name == "nt" else "ffmpeg"


def _find_ffmpeg_in_path(path_value: Path) -> str:
    exe_name = _ffmpeg_executable_name()
    if path_value.is_file():
        if path_value.name.lower() in ("ffmpeg", "ffmpeg.exe"):
            return str(path_value)
        return ""
    if not path_value.is_dir():
        return ""

    candidates = [
        path_value / exe_name,
        path_value / "bin" / exe_name,
        path_value / "ffmpeg" / "bin" / exe_name,
    ]
    for c in candidates:
        if c.exists() and c.is_file():
            return str(c)
    return ""


def _yt_dlp_executable_name() -> str:
    return "yt-dlp.exe" if os.name == "nt" else "yt-dlp"


def _find_yt_dlp_in_path(path_value: Path) -> str:
    exe_name = _yt_dlp_executable_name()
    if path_value.is_file():
        if path_value.name.lower() in ("yt-dlp", "yt-dlp.exe"):
            return str(path_value)
        return ""
    if not path_value.is_dir():
        return ""

    candidates = [
        path_value / exe_name,
        path_value / "bin" / exe_name,
        path_value / "tools" / exe_name,
    ]
    for c in candidates:
        if c.exists() and c.is_file():
            return str(c)
    return ""


def find_yt_dlp_executable() -> str:
    env_path = os.environ.get("YTDLP_PATH", "").strip()
    if env_path:
        env_ytdlp = _find_yt_dlp_in_path(Path(env_path))
        if env_ytdlp:
            return env_ytdlp

    app_dir = Path(__file__).resolve().parent
    exe_name = _yt_dlp_executable_name()
    bundled_paths = [
        app_dir / "tools" / "yt-dlp",
        app_dir / "tools",
        app_dir / "yt-dlp",
        app_dir,
        app_dir / exe_name,
    ]
    for p in bundled_paths:
        bundled_ytdlp = _find_yt_dlp_in_path(p)
        if bundled_ytdlp:
            return bundled_ytdlp

    return shutil.which("yt-dlp") or shutil.which("yt-dlp.exe") or ""


def detect_yt_dlp() -> tuple[bool, str]:
    try:
        import yt_dlp  # noqa: F401

        return True, "Python 包: yt-dlp"
    except Exception:
        exe = find_yt_dlp_executable()
        if exe:
            return True, exe
        return False, "未找到 yt-dlp（可安装依赖内置版本，或加入 PATH）"


def detect_ffmpeg(candidate: str = "") -> tuple[bool, str]:
    candidate = candidate.strip()
    if candidate:
        user_pick = _find_ffmpeg_in_path(Path(candidate))
        if user_pick:
            return True, user_pick

    env_path = os.environ.get("FFMPEG_PATH", "").strip()
    if env_path:
        env_ffmpeg = _find_ffmpeg_in_path(Path(env_path))
        if env_ffmpeg:
            return True, env_ffmpeg

    app_dir = Path(__file__).resolve().parent
    exe_name = _ffmpeg_executable_name()
    bundled_paths = [
        app_dir / "tools" / "ffmpeg",
        app_dir / "tools" / "ffmpeg" / "bin",
        app_dir / "ffmpeg",
        app_dir / "ffmpeg" / "bin",
        app_dir,
        app_dir / exe_name,
    ]
    for p in bundled_paths:
        bundled_ffmpeg = _find_ffmpeg_in_path(p)
        if bundled_ffmpeg:
            return True, bundled_ffmpeg

    try:
        import imageio_ffmpeg

        pkg_ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        if pkg_ffmpeg and Path(pkg_ffmpeg).exists():
            return True, pkg_ffmpeg
    except Exception:
        pass

    system_ffmpeg = shutil.which("ffmpeg") or shutil.which("ffmpeg.exe")
    if system_ffmpeg:
        return True, system_ffmpeg
    return False, "未找到 ffmpeg（可安装依赖内置版本，或加入 PATH，或手动指定路径）"


def test_connectivity(proxy: str = "") -> tuple[bool, str]:
    test_url = "https://www.youtube.com/generate_204"
    try:
        if proxy.strip():
            handler = urllib.request.ProxyHandler(
                {"http": proxy.strip(), "https": proxy.strip()}
            )
            opener = urllib.request.build_opener(handler)
            with opener.open(test_url, timeout=8) as resp:
                if 200 <= resp.status < 400:
                    return True, f"代理可用：{proxy.strip()}"
        else:
            with urllib.request.urlopen(test_url, timeout=8) as resp:
                if 200 <= resp.status < 400:
                    return True, "直连可访问 YouTube"
    except Exception as e:
        if proxy.strip():
            return False, f"代理不可用：{e}"
        return False, f"直连不可用：{e}"
    return False, "连接测试失败"


class QueueLogger:
    def __init__(self, q: queue.Queue):
        self.q = q

    def debug(self, msg):
        self.q.put(("log", f"[DEBUG] {msg}"))

    def warning(self, msg):
        self.q.put(("log", f"[WARN] {msg}"))

    def error(self, msg):
        self.q.put(("log", f"[ERROR] {msg}"))


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("green")

        self.title(APP_TITLE)
        self.geometry("980x720")
        self.minsize(900, 640)

        self.log_queue: queue.Queue = queue.Queue()
        self.download_thread: threading.Thread | None = None

        self.mode_var = ctk.StringVar(value="video")

        self._build_ui()
        self._load_settings()
        self._poll_queue()
        self.after(150, self._show_startup_notice)
        self.after(300, self.run_initial_checks)

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(self, corner_radius=0, fg_color="#eef2f5", height=54)
        top.grid(row=0, column=0, sticky="ew")
        top.grid_propagate(False)

        left_dots = ctk.CTkFrame(top, fg_color="transparent")
        left_dots.place(x=16, y=16)
        for i, color in enumerate(["#ff5f57", "#febc2e", "#28c840"]):
            dot = ctk.CTkFrame(left_dots, width=13, height=13, corner_radius=7, fg_color=color)
            dot.grid(row=0, column=i, padx=4)

        title = ctk.CTkLabel(
            top,
            text="YouTube Downloader",
            font=ctk.CTkFont(family="SF Pro Display", size=18, weight="bold"),
            text_color="#1f2937",
        )
        title.place(relx=0.5, rely=0.5, anchor="center")

        container = ctk.CTkFrame(self, corner_radius=20, fg_color="#f8fafc")
        container.grid(row=1, column=0, sticky="nsew", padx=18, pady=18)
        container.grid_columnconfigure(0, weight=1)
        container.grid_rowconfigure(7, weight=1)

        ctk.CTkLabel(
            container,
            text="YouTube 链接（支持多行）",
            font=ctk.CTkFont(family="SF Pro Text", size=14, weight="bold"),
            text_color="#334155",
        ).grid(row=0, column=0, sticky="w", padx=18, pady=(18, 8))

        self.url_text = ctk.CTkTextbox(
            container, height=120, corner_radius=14, border_width=1, border_color="#dbeafe"
        )
        self.url_text.grid(row=1, column=0, sticky="ew", padx=18)

        path_row = ctk.CTkFrame(container, fg_color="transparent")
        path_row.grid(row=2, column=0, sticky="ew", padx=18, pady=(16, 0))
        path_row.grid_columnconfigure(0, weight=1)

        self.output_entry = ctk.CTkEntry(
            path_row,
            placeholder_text="输出目录",
            height=38,
            corner_radius=12,
            border_color="#cbd5e1",
        )
        self.output_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        ctk.CTkButton(
            path_row,
            text="选择文件夹",
            width=110,
            height=38,
            corner_radius=12,
            command=self.choose_output_dir,
            fg_color="#0f766e",
            hover_color="#0d9488",
        ).grid(row=0, column=1)

        proxy_row = ctk.CTkFrame(container, fg_color="transparent")
        proxy_row.grid(row=3, column=0, sticky="ew", padx=18, pady=(12, 0))
        proxy_row.grid_columnconfigure(0, weight=1)

        self.proxy_entry = ctk.CTkEntry(
            proxy_row,
            placeholder_text="代理（可选），例如 http://127.0.0.1:7890 或 socks5://127.0.0.1:1080",
            height=38,
            corner_radius=12,
            border_color="#cbd5e1",
        )
        self.proxy_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        ctk.CTkButton(
            proxy_row,
            text="网络检测",
            width=110,
            height=38,
            corner_radius=12,
            command=self.check_network,
            fg_color="#334155",
            hover_color="#475569",
        ).grid(row=0, column=1)

        ffmpeg_row = ctk.CTkFrame(container, fg_color="transparent")
        ffmpeg_row.grid(row=4, column=0, sticky="ew", padx=18, pady=(12, 0))
        ffmpeg_row.grid_columnconfigure(0, weight=1)

        self.ffmpeg_entry = ctk.CTkEntry(
            ffmpeg_row,
            placeholder_text="ffmpeg 路径（可选，留空自动检测）",
            height=38,
            corner_radius=12,
            border_color="#cbd5e1",
        )
        self.ffmpeg_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        ctk.CTkButton(
            ffmpeg_row,
            text="选择 ffmpeg",
            width=110,
            height=38,
            corner_radius=12,
            command=self.choose_ffmpeg,
            fg_color="#1d4ed8",
            hover_color="#2563eb",
        ).grid(row=0, column=1)

        mode_row = ctk.CTkFrame(container, fg_color="transparent")
        mode_row.grid(row=5, column=0, sticky="ew", padx=18, pady=(12, 0))

        ctk.CTkLabel(
            mode_row,
            text="下载模式：",
            font=ctk.CTkFont(family="SF Pro Text", size=14, weight="bold"),
            text_color="#334155",
        ).pack(side="left")

        self.mode_segment = ctk.CTkSegmentedButton(
            mode_row,
            values=["video", "audio"],
            variable=self.mode_var,
            selected_color="#0f766e",
            selected_hover_color="#0d9488",
            unselected_color="#e2e8f0",
            unselected_hover_color="#cbd5e1",
            width=240,
        )
        self.mode_segment.pack(side="left", padx=12)

        self.status_label = ctk.CTkLabel(
            container,
            text="工具状态：等待检测",
            text_color="#0f172a",
            font=ctk.CTkFont(size=13),
        )
        self.status_label.grid(row=6, column=0, sticky="w", padx=18, pady=(12, 6))

        self.progress = ctk.CTkProgressBar(container, height=16, corner_radius=10)
        self.progress.grid(row=7, column=0, sticky="ew", padx=18, pady=(0, 10))
        self.progress.set(0)

        self.log_box = ctk.CTkTextbox(container, corner_radius=14, border_width=1, border_color="#dbeafe")
        self.log_box.grid(row=8, column=0, sticky="nsew", padx=18, pady=(0, 16))
        container.grid_rowconfigure(8, weight=1)

        action_row = ctk.CTkFrame(container, fg_color="transparent")
        action_row.grid(row=9, column=0, sticky="e", padx=18, pady=(0, 18))

        self.check_btn = ctk.CTkButton(
            action_row,
            text="检测工具",
            width=110,
            height=38,
            corner_radius=12,
            command=self.run_initial_checks,
            fg_color="#334155",
            hover_color="#475569",
        )
        self.check_btn.pack(side="left", padx=(0, 10))

        self.start_btn = ctk.CTkButton(
            action_row,
            text="开始下载",
            width=160,
            height=38,
            corner_radius=12,
            command=self.start_download,
            fg_color="#16a34a",
            hover_color="#22c55e",
            font=ctk.CTkFont(size=14, weight="bold"),
        )
        self.start_btn.pack(side="left")

    def _load_settings(self):
        if SETTINGS_FILE.exists():
            try:
                data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
                self.output_entry.insert(0, data.get("output_dir", ""))
                self.proxy_entry.insert(0, data.get("proxy", ""))
                self.ffmpeg_entry.insert(0, data.get("ffmpeg_path", ""))
                mode = data.get("mode", "video")
                if mode in ("video", "audio"):
                    self.mode_var.set(mode)
            except Exception:
                pass

    def _save_settings(self):
        data = {
            "output_dir": self.output_entry.get().strip(),
            "proxy": self.proxy_entry.get().strip(),
            "ffmpeg_path": self.ffmpeg_entry.get().strip(),
            "mode": self.mode_var.get(),
        }
        SETTINGS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def log(self, message: str):
        self.log_box.insert("end", f"[{time.strftime('%H:%M:%S')}] {message}\n")
        self.log_box.see("end")

    def choose_output_dir(self):
        path = filedialog.askdirectory()
        if path:
            self.output_entry.delete(0, "end")
            self.output_entry.insert(0, path)

    def choose_ffmpeg(self):
        path = filedialog.askopenfilename(
            title="选择 ffmpeg 可执行文件",
            filetypes=[("Executable", "ffmpeg*"), ("All files", "*.*")],
        )
        if path:
            self.ffmpeg_entry.delete(0, "end")
            self.ffmpeg_entry.insert(0, path)

    def _show_startup_notice(self):
        messagebox.showinfo("温馨提示", STARTUP_NOTICE)

    def run_initial_checks(self):
        ok_ytdlp, ytdlp_info = detect_yt_dlp()
        ok_ffmpeg, ffmpeg_info = detect_ffmpeg(self.ffmpeg_entry.get())

        if ok_ytdlp and ok_ffmpeg:
            self.status_label.configure(text=f"工具状态：OK | yt-dlp: {ytdlp_info} | ffmpeg: {ffmpeg_info}", text_color="#15803d")
        else:
            self.status_label.configure(
                text=f"工具状态：异常 | yt-dlp: {ytdlp_info} | ffmpeg: {ffmpeg_info}",
                text_color="#b91c1c",
            )
        self.log(f"yt-dlp 检测：{ytdlp_info}")
        self.log(f"ffmpeg 检测：{ffmpeg_info}")

    def check_network(self):
        proxy = self.proxy_entry.get().strip()

        ok_direct, msg_direct = test_connectivity("")
        self.log(msg_direct)

        if proxy:
            ok_proxy, msg_proxy = test_connectivity(proxy)
            self.log(msg_proxy)
            if ok_proxy:
                messagebox.showinfo("网络检测", "直连和代理检测完成，请查看日志。")
            else:
                messagebox.showwarning("网络检测", "代理连通性失败，请检查代理地址。")
        else:
            if ok_direct:
                messagebox.showinfo("网络检测", "直连可用。")
            else:
                messagebox.showwarning("网络检测", "直连不可用，建议填写代理后再试。")

    def _collect_urls(self) -> list[str]:
        raw = self.url_text.get("1.0", "end").strip()
        urls = []
        for line in raw.splitlines():
            for token in line.strip().split():
                t = token.strip()
                if t:
                    urls.append(t)
        return urls

    def start_download(self):
        if self.download_thread and self.download_thread.is_alive():
            messagebox.showwarning("提示", "已有下载任务正在进行")
            return

        urls = self._collect_urls()
        if not urls:
            messagebox.showerror("错误", "请先输入至少一个 YouTube 链接")
            return

        output_dir = self.output_entry.get().strip()
        if not output_dir:
            messagebox.showerror("错误", "请先选择输出目录")
            return

        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)

        ok_ytdlp, ytdlp_info = detect_yt_dlp()
        ok_ffmpeg, ffmpeg_info = detect_ffmpeg(self.ffmpeg_entry.get())
        if not ok_ytdlp or not ok_ffmpeg:
            messagebox.showerror("错误", f"工具检测失败\nyt-dlp: {ytdlp_info}\nffmpeg: {ffmpeg_info}")
            return

        self._save_settings()
        self.progress.set(0)
        self.start_btn.configure(state="disabled", text="下载中...")

        proxy = self.proxy_entry.get().strip()
        mode = self.mode_var.get().strip()

        self.download_thread = threading.Thread(
            target=self.download_worker,
            args=(urls, str(out_path), proxy, ffmpeg_info, mode),
            daemon=True,
        )
        self.download_thread.start()

    def download_worker(self, urls: list[str], output_dir: str, proxy: str, ffmpeg_path: str, mode: str):
        try:
            try:
                import yt_dlp
            except Exception:
                yt_dlp = None

            class Hook:
                def __init__(self, q: queue.Queue):
                    self.q = q

                def __call__(self, d):
                    status = d.get("status")
                    if status == "downloading":
                        total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                        done = d.get("downloaded_bytes") or 0
                        if total:
                            pct = max(0.0, min(1.0, done / total))
                            speed = d.get("speed")
                            eta = d.get("eta")
                            msg = f"下载中 {pct*100:.1f}%"
                            if speed:
                                msg += f" | {speed/1024/1024:.2f} MB/s"
                            if eta:
                                msg += f" | ETA {eta}s"
                            self.q.put(("progress", pct, msg))
                    elif status == "finished":
                        self.q.put(("log", "单个任务下载完成，进入后处理..."))

            self.log_queue.put(("log", f"开始下载，共 {len(urls)} 个链接，模式: {mode}"))
            if yt_dlp is not None:
                ydl_opts = {
                    # 限制标题长度，避免 Windows 路径过长导致下载失败
                    "outtmpl": os.path.join(output_dir, "%(title).90B [%(id)s].%(ext)s"),
                    "trim_file_name": 120,
                    "windowsfilenames": os.name == "nt",
                    "noprogress": True,
                    "noplaylist": True,
                    "continue_dl": True,
                    "retries": 5,
                    "fragment_retries": 5,
                    "concurrent_fragment_downloads": 4,
                    "socket_timeout": 20,
                    "logger": QueueLogger(self.log_queue),
                    "progress_hooks": [Hook(self.log_queue)],
                    "ffmpeg_location": ffmpeg_path,
                }

                if proxy:
                    ydl_opts["proxy"] = proxy

                if mode == "audio":
                    ydl_opts.update(
                        {
                            "format": "bestaudio/best",
                            "postprocessors": [
                                {
                                    "key": "FFmpegExtractAudio",
                                    "preferredcodec": "mp3",
                                    # LAME V0（接近最高 MP3 质量）
                                    "preferredquality": "0",
                                }
                            ],
                        }
                    )
                else:
                    ydl_opts.update(
                        {
                            # 最高画质视频 + 最高音质音轨
                            "format": "bestvideo*+bestaudio/best",
                            "merge_output_format": "mp4",
                        }
                    )

                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    for i, url in enumerate(urls, 1):
                        self.log_queue.put(("log", f"[{i}/{len(urls)}] {url}"))
                        ydl.download([url])
                        self.log_queue.put(("progress", i / len(urls), f"整体进度 {i}/{len(urls)}"))
            else:
                ytdlp_exe = find_yt_dlp_executable()
                if not ytdlp_exe:
                    raise RuntimeError("未找到 yt-dlp（Python 包或可执行文件）")

                for i, url in enumerate(urls, 1):
                    self.log_queue.put(("log", f"[{i}/{len(urls)}] {url}"))
                    cmd = [
                        ytdlp_exe,
                        "--newline",
                        "--no-playlist",
                        "--retries",
                        "5",
                        "--fragment-retries",
                        "5",
                        "--concurrent-fragments",
                        "4",
                        "--ffmpeg-location",
                        ffmpeg_path,
                        "-o",
                        os.path.join(output_dir, "%(title).90B [%(id)s].%(ext)s"),
                    ]
                    if proxy:
                        cmd.extend(["--proxy", proxy])

                    if mode == "audio":
                        cmd.extend(["-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "0"])
                    else:
                        cmd.extend(["-f", "bestvideo*+bestaudio/best", "--merge-output-format", "mp4"])

                    cmd.append(url)

                    proc = subprocess.run(
                        cmd,
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                    )
                    if proc.stdout.strip():
                        for line in proc.stdout.splitlines():
                            if line.strip():
                                self.log_queue.put(("log", line.strip()))
                    if proc.returncode != 0:
                        err = proc.stderr.strip() or "yt-dlp 命令执行失败"
                        raise RuntimeError(err)

                    self.log_queue.put(("progress", i / len(urls), f"整体进度 {i}/{len(urls)}"))

            self.log_queue.put(("done", "全部下载完成"))

        except Exception as e:
            self.log_queue.put(("error", str(e)))

    def _poll_queue(self):
        try:
            while True:
                item = self.log_queue.get_nowait()
                kind = item[0]
                if kind == "log":
                    self.log(item[1])
                elif kind == "progress":
                    pct, msg = item[1], item[2]
                    self.progress.set(pct)
                    self.status_label.configure(text=msg, text_color="#0f172a")
                elif kind == "done":
                    self.progress.set(1)
                    self.status_label.configure(text=item[1], text_color="#15803d")
                    self.log(item[1])
                    self.start_btn.configure(state="normal", text="开始下载")
                    messagebox.showinfo("完成", item[1])
                elif kind == "error":
                    self.status_label.configure(text=f"下载失败：{item[1]}", text_color="#b91c1c")
                    self.log(f"下载失败：{item[1]}")
                    self.start_btn.configure(state="normal", text="开始下载")
                    messagebox.showerror("错误", item[1])
        except queue.Empty:
            pass
        finally:
            self.after(120, self._poll_queue)


if __name__ == "__main__":
    app = App()
    app.mainloop()
