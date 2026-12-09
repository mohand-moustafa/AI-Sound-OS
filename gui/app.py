"""CTRL Z desktop voice assistant."""
from __future__ import annotations

import math
import threading
import tkinter as tk
from datetime import datetime
from typing import Optional

import customtkinter as ctk

from commands.executor import execute
from nlp.classifier import IntentClassifier
from nlp.extractor import extract


BG = "#090b12"
PANEL = "#111521"
PANEL_ALT = "#1a2030"
CARD = "#151b29"
TEXT = "#f4f3f1"
MUTED = "#939db2"
ACCENT = "#9277ff"
ACCENT_HOVER = "#ad9aff"
SUCCESS = "#55d6bd"
WARNING = "#f6bd60"
ERROR = "#ff7189"
ROBOT_INK = "#101820"
ROBOT_SHELL = "#282c3a"
ROBOT_EDGE = "#68728a"
ROBOT_EYE = "#9deaff"


def process_command(text: str, classifier: Optional[IntentClassifier] = None,
                    dry_run: bool = False) -> dict:
    """Run one command through the same pipeline used by the terminal app."""
    classifier = classifier or IntentClassifier()
    intent, confidence = classifier.predict(text)
    params = extract(intent, text)
    result = execute(intent, params, dry_run=dry_run)
    return {
        "text": text,
        "intent": intent,
        "confidence": confidence,
        "params": params,
        "success": result.success,
        "message": result.message,
    }


class CommandUndoHistory:
    """Keep a small undo history for the command draft, not executed actions."""

    def __init__(self) -> None:
        self._states: list[str] = []

    def record(self, previous: str) -> None:
        self._states.append(previous)
        if len(self._states) > 100:
            del self._states[0]

    def undo(self) -> Optional[str]:
        return self._states.pop() if self._states else None

    def clear(self) -> None:
        self._states.clear()


class SoundOSApp(ctk.CTk):
    """Desktop shell around the existing classifier, extractor, and executor."""

    def __init__(self) -> None:
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")
        super().__init__()
        self.title("CTRL Z  •  Voice Assistant")
        self.geometry("1180x720")
        self.minsize(980, 650)
        self.configure(fg_color=BG)

        self.classifier = IntentClassifier()
        self.is_listening = False
        self.stop_event = threading.Event()
        self.wake_listener = None
        self.history: list[dict] = []
        self.command_undo = CommandUndoHistory()
        self._last_command_value = ""
        self._suspend_command_undo = False
        self.robot_mode = "idle"
        self.robot_phase = 0.0
        self._setup_styles()
        self._build_ui()
        self._set_status("Ready to listen", SUCCESS)
        self.after(80, self._animate_robot)
        self.after(350, self._start_wake_mode)

    def _setup_styles(self) -> None:
        self.option_add("*Font", ("Segoe UI", 10))

    def _build_ui(self) -> None:
        root = ctk.CTkFrame(self, fg_color="transparent")
        root.pack(fill="both", expand=True, padx=28, pady=20)
        root.columnconfigure(0, weight=1)
        root.columnconfigure(1, weight=0)
        root.rowconfigure(2, weight=1)

        header = ctk.CTkFrame(root, fg_color="transparent")
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 18))
        header.columnconfigure(1, weight=1)
        brand = tk.Canvas(header, width=46, height=46, bg=BG, highlightthickness=0)
        brand.grid(row=0, column=0, rowspan=2, padx=(0, 12))
        brand.create_oval(2, 2, 44, 44, fill="#211b39", outline="#483b70", width=1)
        brand.create_text(23, 23, text="Z", fill=ACCENT_HOVER,
                          font=("Segoe UI", 24, "bold"))
        ctk.CTkLabel(header, text="CTRL Z", text_color=TEXT,
                     font=("Segoe UI", 24, "bold")).grid(
                         row=0, column=1, sticky="sw")
        ctk.CTkLabel(header, text="YOUR SPACE, IN YOUR WORDS",
                     text_color=MUTED, font=("Segoe UI", 9, "bold")).grid(
                         row=1, column=1, sticky="nw", pady=(2, 0))
        self.status_label = ctk.CTkLabel(header, text="", text_color=MUTED,
                                         font=("Segoe UI", 10))
        self.status_label.grid(row=0, column=2, rowspan=2, sticky="e")
        self.status_dot = tk.Canvas(header, width=12, height=12, bg=BG, highlightthickness=0)
        self.status_dot.grid(row=0, column=3, rowspan=2, padx=(10, 0))

        self._build_sidebar(root)
        self._build_workspace(root)

    def _build_sidebar(self, parent: ctk.CTkFrame) -> None:
        sidebar = ctk.CTkFrame(parent, fg_color=PANEL, corner_radius=20,
                               border_width=1, border_color="#20283a")
        sidebar.grid(row=2, column=1, sticky="nsew", padx=(22, 0))
        sidebar.grid_columnconfigure(0, weight=1)
        sidebar.grid_rowconfigure(13, weight=1)
        ctk.CTkLabel(sidebar, text="YOUR VOICE, YOUR TOOLS", text_color=MUTED,
                     font=("Segoe UI", 9, "bold")).grid(
                         row=0, column=0, sticky="w", padx=18, pady=(20, 13))
        intents = [
            ("↗", "Launch applications"),
            ("＋", "Create files & folders"),
            ("⌂", "Explore your Home"),
            ("◌", "System insights"),
            ("◷", "Time & date"),
            ("◎", "Screen awareness"),
        ]
        for index, (icon, label) in enumerate(intents, start=1):
            row = ctk.CTkFrame(sidebar, fg_color="transparent", corner_radius=10)
            row.grid(row=index, column=0, sticky="ew", padx=10, pady=2)
            ctk.CTkLabel(row, text=icon, text_color=ACCENT_HOVER,
                         font=("Segoe UI Symbol", 15), width=28).pack(side="left", padx=(8, 7))
            ctk.CTkLabel(row, text=label, text_color=TEXT,
                         font=("Segoe UI", 10)).pack(side="left")

        ctk.CTkFrame(sidebar, fg_color=PANEL_ALT, height=1, corner_radius=1).grid(
            row=7, column=0, sticky="ew", padx=18, pady=(15, 13))
        ctk.CTkLabel(sidebar, text="ONE-CLICK STARTERS", text_color=MUTED,
                     font=("Segoe UI", 9, "bold")).grid(
                         row=8, column=0, sticky="w", padx=18, pady=(0, 8))
        for index, command in enumerate(("open Chrome", "show system information",
                                         "take a screenshot", "what time is it"), start=9):
            ctk.CTkButton(
                sidebar, text=command, anchor="w", height=36, corner_radius=10,
                fg_color=PANEL_ALT, hover_color="#252d41", text_color=TEXT,
                font=("Segoe UI", 10),
                command=lambda value=command: self._fill_command(value),
            ).grid(row=index, column=0, sticky="ew", padx=14, pady=3)

        wake_card = ctk.CTkFrame(sidebar, fg_color="#211d35", corner_radius=14,
                                 border_width=1, border_color="#3c315e")
        wake_card.grid(row=14, column=0, sticky="ew", padx=14, pady=(18, 14))
        ctk.CTkLabel(wake_card, text="WAKE WORD", text_color=MUTED,
                     font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=13, pady=(10, 0))
        ctk.CTkLabel(wake_card, text="“Hey Zee”", text_color=TEXT,
                     font=("Segoe UI", 15, "bold")).pack(anchor="w", padx=13, pady=(2, 10))

    def _build_workspace(self, parent: ctk.CTkFrame) -> None:
        workspace = ctk.CTkFrame(parent, fg_color="transparent")
        workspace.grid(row=2, column=0, sticky="nsew")
        workspace.columnconfigure(0, weight=1)
        workspace.rowconfigure(3, weight=1)

        hero = ctk.CTkFrame(workspace, fg_color=PANEL, corner_radius=22,
                            border_width=1, border_color="#20283a")
        hero.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        hero.columnconfigure(0, weight=1)
        ctk.CTkLabel(hero, text="MEET ZEE  /  YOUR VOICE ASSISTANT",
                     text_color=ACCENT_HOVER, font=("Segoe UI", 9, "bold")).grid(
                         row=0, column=0, sticky="w", padx=22, pady=(20, 0))
        ctk.CTkLabel(hero, text="Say it. See it happen.", text_color=TEXT,
                     font=("Segoe UI", 24, "bold")).grid(
                         row=1, column=0, sticky="w", padx=22, pady=(8, 3))
        ctk.CTkLabel(hero, text="A voice-first sidekick for your Linux workspace.",
                     text_color=MUTED, font=("Segoe UI", 10)).grid(
                         row=2, column=0, sticky="w", padx=22)
        self.hero_status = ctk.CTkLabel(
            hero, text="READY WHEN YOU ARE", text_color=ACCENT_HOVER,
            fg_color="#211d35", corner_radius=10, font=("Segoe UI", 8, "bold"))
        self.hero_status.grid(row=3, column=0, sticky="w", padx=22, pady=(16, 20))
        self.hero_orb = tk.Canvas(hero, width=260, height=190, bg=PANEL,
                                  highlightthickness=0, cursor="hand2")
        self.hero_orb.grid(row=0, column=1, rowspan=4, padx=(18, 0))
        self.hero_orb.bind("<Button-1>", lambda _event: self._toggle_listening())
        self.hero_orb.bind("<Enter>", lambda _event: self.hero_orb.configure(cursor="hand2"))
        self.hero_orb.bind("<Leave>", lambda _event: self.hero_orb.configure(cursor=""))

        command_card = ctk.CTkFrame(workspace, fg_color=PANEL, corner_radius=18,
                                    border_width=1, border_color="#20283a")
        command_card.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        command_card.columnconfigure(0, weight=1)
        ctk.CTkLabel(command_card, text="COMMAND CENTER", text_color=MUTED,
                     font=("Segoe UI", 9, "bold")).grid(
                         row=0, column=0, columnspan=2, sticky="w", padx=18, pady=(16, 10))
        ctk.CTkLabel(command_card, text="Ctrl+Z  Undo draft", text_color=MUTED,
                     font=("Segoe UI", 8)).grid(
                         row=0, column=2, sticky="e", padx=18, pady=(16, 10))
        self.command_var = tk.StringVar()
        self.command_entry = ctk.CTkEntry(
            command_card, textvariable=self.command_var,
            placeholder_text="Try “open Firefox” or “what time is it?”",
            fg_color=PANEL_ALT, border_color="#2b3447", text_color=TEXT,
            placeholder_text_color=MUTED, height=48, corner_radius=12,
            font=("Segoe UI", 12))
        self.command_entry.grid(row=1, column=0, sticky="ew", padx=(18, 10), pady=(0, 11))
        self.command_entry.bind("<Return>", lambda _event: self._run_typed_command())
        self.command_var.trace_add("write", self._track_command_edit)
        self.command_entry.bind("<Control-z>", self._undo_command_draft)
        self.bind("<Control-Return>", self._run_typed_command_shortcut)
        self.bind("<Control-l>", lambda _event: self.command_entry.focus_set())
        ctk.CTkButton(
            command_card, text="Run command  ↵", height=48, corner_radius=12,
            fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color=TEXT,
            font=("Segoe UI", 10, "bold"), command=self._run_typed_command,
        ).grid(row=1, column=1, padx=(0, 8), pady=(0, 11))
        self.listen_button = ctk.CTkButton(
            command_card, text="■  Stop listening", height=48, corner_radius=12,
            fg_color=PANEL_ALT, hover_color="#252d41", text_color=TEXT,
            font=("Segoe UI", 10), command=self._toggle_listening)
        self.listen_button.grid(row=1, column=2, padx=(0, 18), pady=(0, 11))
        self.dry_run_var = tk.BooleanVar(value=False)
        ctk.CTkCheckBox(
            command_card, text="Safe preview (dry run)", variable=self.dry_run_var,
            text_color=MUTED, fg_color=ACCENT, hover_color=ACCENT_HOVER,
            border_color="#596078", corner_radius=5, font=("Segoe UI", 9),
        ).grid(row=2, column=0, columnspan=3, sticky="w", padx=18, pady=(0, 15))

        metrics = ctk.CTkFrame(workspace, fg_color="transparent")
        metrics.grid(row=2, column=0, sticky="ew", pady=(0, 14))
        for index in range(3):
            metrics.columnconfigure(index, weight=1)
        self.intent_value = self._metric_card(metrics, 0, "LAST INTENT", "—")
        self.confidence_value = self._metric_card(metrics, 1, "CONFIDENCE", "—")
        self.activity_value = self._metric_card(metrics, 2, "ACTIVITY", "Ready")

        history_panel = ctk.CTkFrame(workspace, fg_color=PANEL, corner_radius=18,
                                     border_width=1, border_color="#20283a")
        history_panel.grid(row=3, column=0, sticky="nsew")
        history_panel.rowconfigure(1, weight=1)
        history_panel.columnconfigure(0, weight=1)
        ctk.CTkLabel(history_panel, text="RECENT ACTIVITY", text_color=MUTED,
                     font=("Segoe UI", 9, "bold")).grid(
                         row=0, column=0, sticky="w", padx=18, pady=(15, 8))
        activity_actions = ctk.CTkFrame(history_panel, fg_color="transparent")
        activity_actions.grid(row=0, column=1, sticky="e", padx=12, pady=(10, 5))
        ctk.CTkButton(
            activity_actions, text="USE LAST", width=82, height=28, corner_radius=9,
            fg_color=PANEL_ALT, hover_color="#252d41", text_color=TEXT,
            font=("Segoe UI", 8, "bold"), command=self._use_last_command,
        ).pack(side="left", padx=3)
        ctk.CTkButton(
            activity_actions, text="CLEAR", width=70, height=28, corner_radius=9,
            fg_color="transparent", hover_color=PANEL_ALT, text_color=MUTED,
            font=("Segoe UI", 8, "bold"), command=self._clear_log,
        ).pack(side="left", padx=3)
        self.log = ctk.CTkTextbox(
            history_panel, fg_color="#0d111a", text_color=TEXT,
            border_color="#252d3b", border_width=1, corner_radius=12,
            wrap="word", font=("Consolas", 10))
        self.log.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 15))
    def _use_last_command(self) -> None:
        if self.history:
            self._fill_command(self.history[-1]["text"])

    def _clear_log(self) -> None:
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def _rounded_rect(self, canvas: tk.Canvas, x1: int, y1: int, x2: int,
                      y2: int, radius: int, **options) -> None:
        points = (
            x1 + radius, y1, x2 - radius, y1, x2, y1,
            x2, y1 + radius, x2, y2 - radius, x2, y2,
            x2 - radius, y2, x1 + radius, y2, x1, y2,
            x1, y2 - radius, x1, y1 + radius, x1, y1,
        )
        canvas.create_polygon(points, smooth=True, splinesteps=12, **options)

    def _animate_robot(self) -> None:
        canvas = self.hero_orb
        canvas.delete("all")
        self.robot_phase += 0.18
        phase = self.robot_phase
        mode = self.robot_mode
        listening = mode == "listening"
        thinking = mode == "thinking"
        success = mode == "success"
        error = mode == "error"
        pulse = (math.sin(phase * (1.8 if listening else 0.8)) + 1) / 2
        bob = int(math.sin(phase) * (2 if not thinking else 1))
        center_x = 157
        head_y = 77 + bob
        ring_color = ERROR if error else SUCCESS if success else ACCENT

        canvas.create_oval(center_x - 76 - pulse * 4, 20 - pulse * 4,
                           center_x + 76 + pulse * 4, 172 + pulse * 4,
                           outline="#29252a", width=1)
        canvas.create_oval(center_x - 64 - pulse * 2, 32 - pulse * 2,
                           center_x + 64 + pulse * 2, 160 + pulse * 2,
                           outline="#393035", width=1)
        canvas.create_oval(center_x - 53, 43, center_x + 53, 149,
                           outline=ring_color if listening else "#4b3034", width=2)
        for index, color in enumerate((ACCENT_HOVER, ROBOT_EYE, SUCCESS)):
            angle = phase * (1.3 if listening else 0.7) + index * math.tau / 3
            orbit_x = center_x + math.cos(angle) * 70
            orbit_y = 96 + math.sin(angle) * 70
            radius = 2 + pulse * 1.5
            canvas.create_oval(orbit_x - radius, orbit_y - radius,
                               orbit_x + radius, orbit_y + radius,
                               fill=color, outline="")

        bubble = {
            "idle": "Hi! I'm Zee",
            "listening": "I'm listening",
            "thinking": "One sec...",
            "success": "Done!",
            "error": "Let's retry",
        }.get(mode, "Hi! I'm Zee")
        self._rounded_rect(canvas, 4, 23, 105, 61, 11, fill="#202830", outline="#35434d")
        canvas.create_polygon(87, 57, 98, 66, 97, 55, fill="#202830", outline="#35434d")
        canvas.create_text(54, 42, text=bubble, fill=TEXT,
                           font=("Segoe UI", 9, "bold"))

        antenna_y = head_y - 42 - int(pulse * (4 if listening else 2))
        canvas.create_line(center_x, head_y - 31, center_x, antenna_y,
                           fill=ROBOT_EDGE, width=3, capstyle="round")
        canvas.create_oval(center_x - 5, antenna_y - 7, center_x + 5, antenna_y + 3,
                           fill=ring_color, outline="")

        arm_lift = int(math.sin(phase * 2) * 4) if listening else 0
        canvas.create_line(center_x - 30, head_y + 37, center_x - 48,
                           head_y + 51 - arm_lift, center_x - 55,
                           head_y + 43 - arm_lift, fill=ROBOT_EDGE, width=8,
                           capstyle="round", joinstyle="round")
        canvas.create_line(center_x + 30, head_y + 37, center_x + 48,
                           head_y + 51 + arm_lift, center_x + 55,
                           head_y + 43 + arm_lift, fill=ROBOT_EDGE, width=8,
                           capstyle="round", joinstyle="round")
        canvas.create_oval(center_x - 61, head_y + 37 - arm_lift,
                           center_x - 49, head_y + 49 - arm_lift,
                           fill=ACCENT, outline="")
        canvas.create_oval(center_x + 49, head_y + 37 + arm_lift,
                           center_x + 61, head_y + 49 + arm_lift,
                           fill=ACCENT, outline="")

        self._rounded_rect(canvas, center_x - 43, head_y - 35,
                           center_x + 43, head_y + 38, 18,
                           fill=ROBOT_SHELL, outline=ROBOT_EDGE, width=2)
        self._rounded_rect(canvas, center_x - 35, head_y - 27,
                           center_x + 35, head_y + 20, 13,
                           fill=ROBOT_INK, outline="#43515e", width=1)

        blink = phase % 20 < 0.45
        eye_y = head_y - 5
        if blink:
            for eye_x in (center_x - 16, center_x + 16):
                canvas.create_line(eye_x - 5, eye_y, eye_x + 5, eye_y,
                                  fill=ROBOT_EYE, width=3, capstyle="round")
        else:
            eye_glow = ROBOT_EYE if listening or thinking else "#a5edef"
            eye_shift = int(math.sin(phase * 0.5) * 2)
            for eye_x in (center_x - 16, center_x + 16):
                canvas.create_oval(eye_x - 7, eye_y - 7, eye_x + 7, eye_y + 7,
                                   fill=eye_glow, outline="")
                canvas.create_oval(eye_x - 3 + eye_shift, eye_y - 3,
                                   eye_x + 1 + eye_shift, eye_y + 1,
                                   fill="#f3ffff", outline="")

        if thinking:
            for index in range(3):
                dot_phase = (phase + index * 1.5) % 4
                dot_y = head_y + 9 - math.sin(dot_phase * math.pi / 2) * 4
                canvas.create_oval(center_x - 7 + index * 7, dot_y,
                                   center_x - 3 + index * 7, dot_y + 4,
                                   fill=ACCENT_HOVER, outline="")
        elif success:
            canvas.create_arc(center_x - 11, head_y + 2, center_x + 11, head_y + 15,
                              start=205, extent=130, style="arc",
                              outline=SUCCESS, width=2)
        elif error:
            canvas.create_line(center_x - 7, head_y + 3, center_x + 7, head_y + 13,
                              fill=ERROR, width=2)
            canvas.create_line(center_x + 7, head_y + 3, center_x - 7, head_y + 13,
                              fill=ERROR, width=2)
        else:
            heights = (5, 9, 13, 9, 5) if listening else (3, 5, 7, 5, 3)
            for index, height in enumerate(heights):
                if listening:
                    height = 4 + int((math.sin(phase * 3 + index * 0.9) + 1) * 5)
                x = center_x - 12 + index * 6
                canvas.create_line(x, head_y + 10 - height // 2,
                                   x, head_y + 10 + height // 2,
                                   fill=ACCENT, width=2, capstyle="round")

        canvas.create_oval(center_x - 4, head_y + 40, center_x + 4, head_y + 48,
                           fill=ACCENT, outline="")
        self._rounded_rect(canvas, center_x - 28, head_y + 44,
                           center_x + 28, head_y + 75, 10,
                           fill=ROBOT_SHELL, outline=ROBOT_EDGE, width=2)
        canvas.create_oval(center_x - 7, head_y + 52, center_x + 7, head_y + 66,
                           fill="#172027", outline="#596a77")
        canvas.create_oval(center_x - 3, head_y + 56, center_x + 3, head_y + 62,
                           fill=ring_color, outline="")
        canvas.create_line(center_x - 13, head_y + 75, center_x - 16,
                           head_y + 84, fill=ROBOT_EDGE, width=6, capstyle="round")
        canvas.create_line(center_x + 13, head_y + 75, center_x + 16,
                           head_y + 84, fill=ROBOT_EDGE, width=6, capstyle="round")
        canvas.create_text(center_x, 181, text="TAP ZEE TO TOGGLE LISTENING",
                           fill=MUTED, font=("Segoe UI", 7, "bold"))
        self.after(80, self._animate_robot)

    def _metric_card(self, parent: ctk.CTkFrame, column: int, title: str,
                     value: str) -> ctk.CTkLabel:
        card = ctk.CTkFrame(parent, fg_color=CARD, corner_radius=15,
                            border_width=1, border_color="#20283a")
        card.grid(row=0, column=column, sticky="ew", padx=(0 if column == 0 else 8, 0))
        ctk.CTkLabel(card, text=title, text_color=MUTED,
                     font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=14, pady=(12, 0))
        label = ctk.CTkLabel(card, text=value, text_color=TEXT,
                             font=("Segoe UI", 13, "bold"))
        label.pack(anchor="w", padx=14, pady=(5, 12))
        return label

    def _fill_command(self, command: str) -> None:
        self.command_var.set(command)
        self.command_entry.focus_set()

    def _track_command_edit(self, *_args) -> None:
        value = self.command_var.get()
        if not self._suspend_command_undo and value != self._last_command_value:
            self.command_undo.record(self._last_command_value)
        self._last_command_value = value

    def _undo_command_draft(self, _event=None) -> str:
        previous = self.command_undo.undo()
        if previous is not None:
            self._suspend_command_undo = True
            self.command_var.set(previous)
            self._last_command_value = previous
            self._suspend_command_undo = False
        return "break"

    def _clear_command_draft(self) -> None:
        self.command_undo.clear()
        self._suspend_command_undo = True
        self.command_var.set("")
        self._last_command_value = ""
        self._suspend_command_undo = False

    def _set_status(self, message: str, color: str) -> None:
        normalized = message.lower()
        if "ready" in normalized:
            self.robot_mode = "idle"
        elif "error" in normalized or "attention" in normalized or "unavailable" in normalized:
            self.robot_mode = "error"
        elif "completed" in normalized or normalized == "transcribed":
            self.robot_mode = "success"
        elif "processing" in normalized or "loading" in normalized or "detected" in normalized:
            self.robot_mode = "thinking"
        elif "listen" in normalized or "wake word" in normalized or "hey zee" in normalized:
            self.robot_mode = "listening"
        else:
            self.robot_mode = "idle"
        self.status_label.configure(text=message)
        self.hero_status.configure(text=message.upper(), text_color=color)
        self.status_dot.delete("all")
        self.status_dot.create_oval(2, 2, 10, 10, fill=color, outline=color)
        self.activity_value.configure(text=message)

    def _log(self, message: str, tag: str = "") -> None:
        self.log.configure(state="normal")
        stamp = datetime.now().strftime("%H:%M:%S")
        marker = {"success": "✓", "error": "!", "accent": "›"}.get(tag, "·")
        self.log.insert("end", f"[{stamp}] {marker} {message}\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _run_typed_command(self) -> None:
        text = self.command_var.get().strip()
        if text:
            self._clear_command_draft()
            self._run_command_async(text)

    def _run_typed_command_shortcut(self, _event=None) -> str:
        self._run_typed_command()
        return "break"

    def _run_command_async(self, text: str) -> None:
        self._set_status("Processing…", WARNING)
        self._log(f"Command: {text}", "accent")
        dry_run = self.dry_run_var.get()
        thread = threading.Thread(target=self._process_worker,
                                  args=(text, dry_run), daemon=True)
        thread.start()

    def _process_worker(self, text: str, dry_run: bool) -> None:
        try:
            result = process_command(text, self.classifier, dry_run)
        except Exception as error:  # surface unexpected runtime errors in the UI
            self.after(0, lambda: self._show_error(str(error)))
            return
        self.after(0, lambda: self._show_result(result))

    def _show_result(self, result: dict) -> None:
        self.history.append(result)
        self.intent_value.configure(text=result["intent"])
        self.confidence_value.configure(text=f'{result["confidence"]:.0%}')
        color = SUCCESS if result["success"] else ERROR
        self._set_status("Completed" if result["success"] else "Needs attention", color)
        self._log(f'{result["intent"]}  •  {result["message"]}',
                  "success" if result["success"] else "error")

    def _show_error(self, message: str) -> None:
        self._set_status("Error", ERROR)
        self._log(f"Error: {message}", "error")

    def _toggle_listening(self) -> None:
        if self.is_listening:
            self.stop_event.set()
            if self.wake_listener is not None:
                self.wake_listener.stop()
            return
        self._start_wake_mode()

    def _start_wake_mode(self) -> None:
        if self.is_listening:
            return
        self.is_listening = True
        self.stop_event.clear()
        self.listen_button.configure(
            text="■  Stop listening", fg_color="#34284e", hover_color="#453363")
        self._set_status('Say "Hey Zee"', ACCENT_HOVER)
        self._log('Wake-word mode active. Say "Hey Zee", then your command.', "accent")
        threading.Thread(target=self._wake_worker, daemon=True).start()

    def _wake_worker(self) -> None:
        try:
            from speech.transcriber import transcribe
            from speech.wake_word import WakeWordListener

            def on_status(message: str) -> None:
                labels = {
                    "LOADING_MODEL": "Loading speech model…",
                    "WAITING_FOR_WAKE_WORD": 'Say "Hey Zee"',
                    "WAKE_WORD_DETECTED": "Wake word detected",
                    "LISTENING": "Listening for command…",
                    "NO_SPEECH_TIMEOUT": "No command heard",
                }
                label = labels.get(message, message.replace("_", " ").title())
                self.after(0, lambda value=label: self._set_status(value, ACCENT_HOVER))

            self.wake_listener = WakeWordListener(on_status=on_status)
            while not self.stop_event.is_set():
                audio = self.wake_listener.listen_for_command()
                if audio is None or self.stop_event.is_set():
                    break
                text = transcribe(audio)
                if text:
                    self.after(0, lambda value=text: self._run_command_async(value))
                else:
                    self.after(0, lambda: self._log("I couldn't understand that.", "error"))
            self.after(0, lambda: self._finish_wake_mode("Wake mode stopped"))
        except Exception as error:
            error_message = str(error)
            self.after(0, lambda: self._finish_wake_mode("Microphone unavailable"))
            self.after(0, lambda message=error_message: self._show_error(message))
        finally:
            self.wake_listener = None

    def _listen_worker(self) -> None:
        try:
            from speech.audio_capture import record_until_silence
            from speech.transcriber import transcribe

            def on_status(message: str) -> None:
                self.after(0, lambda: self._set_status(message.title(), ACCENT_HOVER))

            audio = record_until_silence(on_status=on_status,
                                         stop_check=self.stop_event.is_set)
            if self.stop_event.is_set():
                self.after(0, lambda: self._finish_listening("Listening stopped"))
                return
            if audio is None:
                self.after(0, lambda: self._finish_listening("No speech detected"))
                return
            text = transcribe(audio)
            self.after(0, lambda: self._finish_listening("Transcribed"))
            if text:
                self.after(0, lambda: self._run_command_async(text))
            else:
                self.after(0, lambda: self._log("I couldn't understand that.", "error"))
        except Exception as error:
            error_message = str(error)
            self.after(0, lambda: self._finish_listening("Microphone unavailable"))
            self.after(0, lambda message=error_message: self._show_error(message))

    def _finish_listening(self, status: str) -> None:
        self.is_listening = False
        self.stop_event.clear()
        self.listen_button.configure(
            text="▶  Start listening", fg_color=PANEL_ALT, hover_color="#252d41")
        self._set_status(status, SUCCESS if status == "Transcribed" else WARNING)

    def _finish_wake_mode(self, status: str) -> None:
        self.is_listening = False
        self.stop_event.clear()
        self.listen_button.configure(
            text="▶  Start listening", fg_color=PANEL_ALT, hover_color="#252d41")
        self._set_status(status, WARNING)


def launch() -> None:
    SoundOSApp().mainloop()
