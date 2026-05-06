"""
番茄闹钟 - 桌面版
基于 tkinter 的番茄工作法计时器
"""
import tkinter as tk
from tkinter import ttk, messagebox
import time
import json
import os
import math
import winsound
import threading
from datetime import date
from collections import OrderedDict

# ─── 配置 ───
CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".tomato")
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")
STATS_FILE = os.path.join(CONFIG_DIR, "stats.json")
DEFAULT_SETTINGS = OrderedDict([
    ("pomodoro", 25),
    ("short_break", 5),
    ("long_break", 15),
    ("long_break_interval", 4),
    ("auto_start", False),
    ("sound_enabled", True),
    ("volume", 80),
    ("always_on_top", False),
])

# ─── 颜色主题 ───
COLORS = {
    "bg": "#1a1a2e",
    "bg2": "#16213e",
    "bg3": "#0f3460",
    "fg": "#ffffff",
    "fg2": "#8899aa",
    "fg3": "#667788",
    "accent": "#e94560",
    "accent_break": "#4ecdc4",
    "btn_bg": "#2a2a4a",
    "btn_hover": "#3a3a5a",
    "border": "#2a2a4a",
    "input_bg": "#1a1a2e",
}


class Settings:
    def __init__(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        self.data = dict(DEFAULT_SETTINGS)
        self.load()

    def load(self):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                for k in self.data:
                    if k in saved:
                        self.data[k] = saved[k]
        except (FileNotFoundError, json.JSONDecodeError):
            pass

    def save(self):
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)

    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value
        self.save()


class Stats:
    def __init__(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        self.count = 0
        self.minutes = 0
        self.current_date = str(date.today())
        self.load()

    def load(self):
        try:
            with open(STATS_FILE, "r", encoding="utf-8") as f:
                s = json.load(f)
                if s.get("date") == self.current_date:
                    self.count = s.get("count", 0)
                    self.minutes = s.get("minutes", 0)
        except (FileNotFoundError, json.JSONDecodeError):
            pass

    def save(self):
        with open(STATS_FILE, "w", encoding="utf-8") as f:
            json.dump({
                "date": self.current_date,
                "count": self.count,
                "minutes": self.minutes,
            }, f, ensure_ascii=False, indent=2)

    def add_pomodoro(self, mins):
        self.count += 1
        self.minutes += mins
        self.save()

    def reset_daily(self):
        today = str(date.today())
        if self.current_date != today:
            self.count = 0
            self.minutes = 0
            self.current_date = today


def play_alarm(volume=80):
    """播放闹铃"""
    def _play():
        freq = 800
        for i in range(3):
            for harmonic in [1, 1.25, 1.5]:
                try:
                    winsound.Beep(int(freq * harmonic), 150)
                except:
                    pass
            time.sleep(0.05)
        try:
            winsound.Beep(1200, 300)
        except:
            pass
    threading.Thread(target=_play, daemon=True).start()


# ═══════════════════════════════════════════════════════════════
# 主应用
# ═══════════════════════════════════════════════════════════════
class TomatoApp:
    def __init__(self):
        self.settings = Settings()
        self.stats = Stats()
        self.stats.reset_daily()

        self.window = tk.Tk()
        self.window.title("🍅 番茄闹钟")
        self.window.configure(bg=COLORS["bg"])
        self.window.resizable(False, False)

        # 窗口居中
        win_w, win_h = 440, 620
        sw = self.window.winfo_screenwidth()
        sh = self.window.winfo_screenheight()
        x = (sw - win_w) // 2
        y = (sh - win_h) // 2
        self.window.geometry(f"{win_w}x{win_h}+{x}+{y}")

        # 置顶
        self.window.attributes("-topmost", self.settings["always_on_top"])

        # ─── 状态 ───
        self.mode = "pomodoro"       # pomodoro | short_break | long_break
        self.state = "idle"          # idle | running | paused
        self.time_left = 0
        self.current_max = 0
        self.timer_id = None

        # ─── UI ───
        self.setup_ui()
        self.reset_timer()

        # 关闭事件
        self.window.protocol("WM_DELETE_WINDOW", self.on_close)

    def setup_ui(self):
        w = self.window

        # ─── 标题 ───
        title_frame = tk.Frame(w, bg=COLORS["bg"])
        title_frame.pack(pady=(30, 0))
        tk.Label(title_frame, text="🍅 番茄闹钟",
                 font=("Microsoft YaHei", 20, "bold"),
                 fg=COLORS["accent"], bg=COLORS["bg"]).pack()
        tk.Label(title_frame, text="专注 25 分钟，休息一下",
                 font=("Microsoft YaHei", 11),
                 fg=COLORS["fg2"], bg=COLORS["bg"]).pack(pady=(4, 0))

        # ─── 模式标签 ───
        self.tab_frame = tk.Frame(w, bg=COLORS["bg"])
        self.tab_frame.pack(pady=(24, 0))

        self.tabs = {}
        modes = [
            ("pomodoro", "专注"),
            ("short_break", "短休息"),
            ("long_break", "长休息"),
        ]
        for i, (key, label) in enumerate(modes):
            tab = tk.Label(self.tab_frame, text=label,
                           font=("Microsoft YaHei", 12),
                           bg=COLORS["btn_bg"], fg=COLORS["fg2"],
                           padx=18, pady=6, cursor="hand2")
            tab.pack(side=tk.LEFT, padx=4)
            tab.bind("<Button-1>", lambda e, k=key: self.switch_mode(k))
            tab.bind("<Enter>", lambda e, t=tab: t.configure(
                fg=COLORS["fg"]) if self.mode != t.cget("bg") else None)
            tab.bind("<Leave>", lambda e, t=tab: t.configure(
                fg=COLORS["fg2"]) if self.mode != t.cget("bg") else None)
            self.tabs[key] = tab

        # ─── 圆形计时器 ───
        self.canvas_frame = tk.Frame(w, bg=COLORS["bg"])
        self.canvas_frame.pack(pady=(20, 0))

        self.canvas_size = 260
        self.cx = self.canvas_size // 2
        self.cy = self.canvas_size // 2
        self.radius = 100
        self.canvas = tk.Canvas(self.canvas_frame,
                                width=self.canvas_size,
                                height=self.canvas_size,
                                bg=COLORS["bg"],
                                highlightthickness=0)
        self.canvas.pack()

        # 背景圆环
        self.bg_arc = self.canvas.create_oval(
            self.cx - self.radius, self.cy - self.radius,
            self.cx + self.radius, self.cy + self.radius,
            outline=COLORS["border"], width=8)

        # 进度弧（用 arc 实现）
        self.progress_arc = self.canvas.create_arc(
            self.cx - self.radius, self.cy - self.radius,
            self.cx + self.radius, self.cy + self.radius,
            start=90, extent=0,
            outline="", width=0,
            style=tk.ARC)

        # 中间时间文字
        self.timer_label = tk.Label(self.canvas_frame,
                                    text="25:00",
                                    font=("Consolas", 56, "bold"),
                                    fg=COLORS["fg"], bg=COLORS["bg"])
        self.timer_label.place(relx=0.5, rely=0.5, anchor="center")

        self.phase_label = tk.Label(self.canvas_frame,
                                    text="专注时间",
                                    font=("Microsoft YaHei", 11),
                                    fg=COLORS["fg2"], bg=COLORS["bg"])
        self.phase_label.place(relx=0.5, rely=0.62, anchor="center")

        # ─── 按钮 ───
        btn_frame = tk.Frame(w, bg=COLORS["bg"])
        btn_frame.pack(pady=(20, 0))

        self.main_btn = tk.Button(btn_frame, text="开始",
                                  font=("Microsoft YaHei", 14, "bold"),
                                  bg=COLORS["accent"], fg="white",
                                  relief="flat", padx=40, pady=10,
                                  cursor="hand2", command=self.main_action,
                                  activebackground="#d63850",
                                  activeforeground="white")
        self.main_btn.pack(side=tk.LEFT, padx=6)

        self.reset_btn = tk.Button(btn_frame, text="重置",
                                   font=("Microsoft YaHei", 12),
                                   bg=COLORS["btn_bg"], fg=COLORS["fg2"],
                                   relief="flat", padx=24, pady=10,
                                   cursor="hand2", command=self.reset_timer,
                                   activebackground=COLORS["btn_hover"],
                                   activeforeground=COLORS["fg"])
        self.reset_btn.pack(side=tk.LEFT, padx=6)

        # ─── 设置按钮 ───
        self.settings_btn = tk.Button(w, text="⚙ 设置",
                                      font=("Microsoft YaHei", 11),
                                      bg=COLORS["btn_bg"], fg=COLORS["fg2"],
                                      relief="flat", padx=20, pady=6,
                                      cursor="hand2",
                                      command=self.toggle_settings,
                                      activebackground=COLORS["btn_hover"],
                                      activeforeground=COLORS["fg"])
        self.settings_btn.pack(pady=(12, 0))

        # ─── 设置面板 ───
        self.settings_visible = False
        self.settings_frame = tk.Frame(w, bg=COLORS["bg2"],
                                       highlightbackground=COLORS["border"],
                                       highlightthickness=1,
                                       padx=20, pady=16)

        self.setting_widgets = {}
        fields = [
            ("pomodoro", "专注时长（分）"),
            ("short_break", "短休息（分）"),
            ("long_break", "长休息（分）"),
            ("long_break_interval", "几个番茄后长休息"),
        ]
        for i, (key, label) in enumerate(fields):
            row = tk.Frame(self.settings_frame, bg=COLORS["bg2"])
            row.pack(fill=tk.X, pady=4)
            tk.Label(row, text=label, font=("Microsoft YaHei", 11),
                     fg=COLORS["fg2"], bg=COLORS["bg2"]).pack(side=tk.LEFT)
            var = tk.StringVar(value=str(self.settings[key]))
            entry = tk.Entry(row, textvariable=var, width=6,
                             font=("Consolas", 11),
                             bg=COLORS["input_bg"], fg=COLORS["fg"],
                             relief="flat", justify=tk.CENTER,
                             insertbackground=COLORS["accent"])
            entry.pack(side=tk.RIGHT)
            entry.bind("<FocusOut>", lambda e, k=key, v=var: self.save_setting(k, v))
            entry.bind("<Return>", lambda e, k=key, v=var: self.save_setting(k, v))
            self.setting_widgets[key] = var

        # 自动继续
        row = tk.Frame(self.settings_frame, bg=COLORS["bg2"])
        row.pack(fill=tk.X, pady=4)
        tk.Label(row, text="自动继续下一阶段", font=("Microsoft YaHei", 11),
                 fg=COLORS["fg2"], bg=COLORS["bg2"]).pack(side=tk.LEFT)
        self.auto_var = tk.BooleanVar(value=self.settings["auto_start"])
        cb = tk.Checkbutton(row, variable=self.auto_var,
                           bg=COLORS["bg2"], fg=COLORS["fg2"],
                           selectcolor=COLORS["bg3"],
                           activebackground=COLORS["bg2"],
                           command=self.save_auto_setting)
        cb.pack(side=tk.RIGHT)
        self.setting_widgets["auto_start"] = self.auto_var

        # 置顶
        row = tk.Frame(self.settings_frame, bg=COLORS["bg2"])
        row.pack(fill=tk.X, pady=4)
        tk.Label(row, text="窗口置顶", font=("Microsoft YaHei", 11),
                 fg=COLORS["fg2"], bg=COLORS["bg2"]).pack(side=tk.LEFT)
        self.top_var = tk.BooleanVar(value=self.settings["always_on_top"])
        cb = tk.Checkbutton(row, variable=self.top_var,
                           bg=COLORS["bg2"], fg=COLORS["fg2"],
                           selectcolor=COLORS["bg3"],
                           activebackground=COLORS["bg2"],
                           command=self.save_top_setting)
        cb.pack(side=tk.RIGHT)
        self.setting_widgets["always_on_top"] = self.top_var

        # ─── 统计 ───
        stat_frame = tk.Frame(w, bg=COLORS["bg"])
        stat_frame.pack(pady=(20, 0), fill=tk.X, padx=40)

        sep = tk.Frame(stat_frame, height=1, bg=COLORS["border"])
        sep.pack(fill=tk.X, pady=(0, 12))

        row = tk.Frame(stat_frame, bg=COLORS["bg"])
        row.pack(fill=tk.X)

        # 今日番茄
        left = tk.Frame(row, bg=COLORS["bg"])
        left.pack(side=tk.LEFT, expand=True)
        self.count_label = tk.Label(left, text=str(self.stats.count),
                                    font=("Consolas", 24, "bold"),
                                    fg=COLORS["accent"], bg=COLORS["bg"])
        self.count_label.pack()
        tk.Label(left, text="🍅 今日完成", font=("Microsoft YaHei", 10),
                 fg=COLORS["fg3"], bg=COLORS["bg"]).pack()

        # 专注分钟
        right = tk.Frame(row, bg=COLORS["bg"])
        right.pack(side=tk.RIGHT, expand=True)
        self.min_label = tk.Label(right, text=str(self.stats.minutes),
                                  font=("Consolas", 24, "bold"),
                                  fg=COLORS["fg"], bg=COLORS["bg"])
        self.min_label.pack()
        tk.Label(right, text="⏱ 专注分钟", font=("Microsoft YaHei", 10),
                 fg=COLORS["fg3"], bg=COLORS["bg"]).pack()

        # ─── 更新模式标签样式 ───
        self.update_tab_style()

    # ─── 方法 ───
    def get_duration(self):
        return self.settings[self.mode] * 60

    def format_time(self, secs):
        m = int(secs) // 60
        s = int(secs) % 60
        return f"{m:02d}:{s:02d}"

    def update_tab_style(self):
        is_break = self.mode != "pomodoro"
        accent = COLORS["accent_break"] if is_break else COLORS["accent"]
        for key, tab in self.tabs.items():
            if key == self.mode:
                tab.configure(bg=accent, fg="white")
            else:
                tab.configure(bg=COLORS["btn_bg"], fg=COLORS["fg2"])

    def update_display(self):
        self.timer_label.config(text=self.format_time(self.time_left))
        is_break = self.mode != "pomodoro"
        accent = COLORS["accent_break"] if is_break else COLORS["accent"]
        self.timer_label.config(fg=accent)

        # 圆弧进度
        if self.current_max > 0:
            pct = self.time_left / self.current_max
            extent = -360 * (1 - pct)
        else:
            extent = 0

        self.canvas.delete(self.progress_arc)
        self.progress_arc = self.canvas.create_arc(
            self.cx - self.radius, self.cy - self.radius,
            self.cx + self.radius, self.cy + self.radius,
            start=90, extent=extent,
            outline=accent, width=8,
            style=tk.ARC)

        # 阶段文字
        labels = {
            "pomodoro": "专注时间",
            "short_break": "短休息",
            "long_break": "长休息",
        }
        phase = labels.get(self.mode, "")
        if self.mode == "pomodoro" and self.stats.count > 0:
            phase = f"第 {self.stats.count + 1} 个番茄"
        self.phase_label.config(text=phase)

    def update_stats_display(self):
        self.count_label.config(text=str(self.stats.count))
        self.min_label.config(text=str(self.stats.minutes))

    def switch_mode(self, new_mode):
        if self.state == "running":
            self.pause_timer()
        if self.state == "running":
            if not messagebox.askokcancel("切换模式", "切换模式将停止当前计时，确定吗？"):
                return
        if self.state == "running":
            self.stop_timer()
        self.mode = new_mode
        self.state = "idle"
        self.main_btn.config(text="开始", bg=COLORS["accent"])
        self.reset_timer()
        self.update_tab_style()

    def reset_timer(self):
        if self.timer_id:
            self.window.after_cancel(self.timer_id)
            self.timer_id = None
        self.state = "idle"
        self.time_left = self.get_duration()
        self.current_max = self.time_left
        self.main_btn.config(text="开始", bg=COLORS["accent"])
        self.update_display()
        self.update_stats_display()

    def main_action(self):
        if self.state == "idle" or self.state == "paused":
            self.start_timer()
        elif self.state == "running":
            self.pause_timer()

    def start_timer(self):
        if self.state == "idle":
            self.time_left = self.get_duration()
            self.current_max = self.time_left
        self.state = "running"
        self.main_btn.config(text="暂停")
        is_break = self.mode != "pomodoro"
        if is_break:
            self.main_btn.config(bg=COLORS["accent_break"])
        self.tick()

    def pause_timer(self):
        if self.timer_id:
            self.window.after_cancel(self.timer_id)
            self.timer_id = None
        self.state = "paused"
        self.main_btn.config(text="继续", bg=COLORS["accent"])

    def stop_timer(self):
        if self.timer_id:
            self.window.after_cancel(self.timer_id)
            self.timer_id = None
        self.state = "idle"

    def tick(self):
        if self.state != "running":
            return
        self.time_left -= 1
        self.update_display()
        if self.time_left <= 0:
            self.on_complete()
        else:
            self.timer_id = self.window.after(1000, self.tick)

    def on_complete(self):
        self.state = "idle"
        self.main_btn.config(text="开始", bg=COLORS["accent"])
        self.update_display()

        # 声音
        if self.settings["sound_enabled"]:
            play_alarm(self.settings["volume"])

        # 窗口置前
        self.window.attributes("-topmost", True)
        self.window.attributes("-topmost", self.settings["always_on_top"])
        self.window.deiconify()
        self.window.lift()

        if self.mode == "pomodoro":
            self.stats.add_pomodoro(self.settings["pomodoro"])
            self.update_stats_display()
            msg = f"🍅 专注完成！第 {self.stats.count} 个番茄"
            next_mode = "long_break" if self.stats.count % self.settings["long_break_interval"] == 0 else "short_break"
        else:
            msg = "☕ 休息结束！"
            next_mode = "pomodoro"

        # 弹窗
        self.show_notification(msg)

        # 自动继续
        if self.settings["auto_start"]:
            self.mode = next_mode
            self.update_tab_style()
            self.reset_timer()
            self.start_timer()
        else:
            self.mode = next_mode
            self.update_tab_style()
            self.reset_timer()

    def show_notification(self, msg):
        """弹出提醒窗口"""
        top = tk.Toplevel(self.window)
        top.title("⏰ 时间到！")
        top.configure(bg=COLORS["bg"])
        top.resizable(False, False)
        w, h = 320, 180
        sw = self.window.winfo_screenwidth()
        sh = self.window.winfo_screenheight()
        top.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")
        top.attributes("-topmost", True)
        top.transient(self.window)
        top.grab_set()

        tk.Label(top, text="⏰", font=("Segoe UI Emoji", 40),
                 bg=COLORS["bg"]).pack(pady=(20, 0))
        tk.Label(top, text=msg, font=("Microsoft YaHei", 14, "bold"),
                 fg=COLORS["accent"], bg=COLORS["bg"]).pack(pady=(10, 0))
        tk.Button(top, text="知道了", font=("Microsoft YaHei", 12),
                  bg=COLORS["accent"], fg="white", relief="flat",
                  padx=30, pady=6, cursor="hand2",
                  command=top.destroy).pack(pady=(16, 0))

    # ─── 设置 ───
    def toggle_settings(self):
        if self.settings_visible:
            self.settings_frame.pack_forget()
            self.settings_visible = False
        else:
            self.settings_frame.pack(fill=tk.X, padx=30, pady=(8, 0))
            self.settings_visible = True

    def save_setting(self, key, var):
        try:
            val = int(var.get())
            if val < 1:
                val = 1
            var.set(str(val))
        except ValueError:
            var.set(str(self.settings[key]))
            return
        self.settings[key] = val
        if self.state == "idle" or self.state == "paused":
            self.reset_timer()

    def save_auto_setting(self):
        self.settings["auto_start"] = self.auto_var.get()

    def save_top_setting(self):
        self.settings["always_on_top"] = self.top_var.get()
        self.window.attributes("-topmost", self.top_var.get())

    def on_close(self):
        if self.timer_id:
            self.window.after_cancel(self.timer_id)
        self.window.destroy()


def main():
    app = TomatoApp()
    app.window.mainloop()


if __name__ == "__main__":
    main()
