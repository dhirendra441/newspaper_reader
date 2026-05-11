import queue
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from assistant.core import NewsAssistant
from config import DEFAULT_INPUT_SOURCE
from state.news_state import CURRENT_PAGE


class NewsAssistantUI(tk.Tk):
    def __init__(self, default_source_type: str = "pdf", default_source: str | None = None):
        super().__init__()
        self.title("AI Newspaper Assistant")
        self.geometry("1380x860")
        self.minsize(1120, 700)
        self.configure(bg="#f5f7fb")

        self.ui_queue = queue.Queue()
        self.assistant = NewsAssistant(
            speak_output=True,
            status_callback=self._enqueue_log,
        )
        self.voice_thread = None
        self.voice_stop_event = threading.Event()
        self._syncing_settings = False
        self.default_source_type = default_source_type
        self.default_source = default_source

        self.status_var = tk.StringVar(value="Choose a source and scan it to begin.")
        initial_file_type = default_source_type if default_source_type in {"pdf", "image"} else "pdf"
        initial_file_value = (
            default_source
            if default_source_type in {"pdf", "image"} and default_source
            else str(DEFAULT_INPUT_SOURCE)
        )
        initial_url_value = default_source if default_source_type == "url" and default_source else ""

        self.file_source_type_var = tk.StringVar(value=initial_file_type)
        self.file_source_value_var = tk.StringVar(
            value=initial_file_value
        )
        self.url_source_value_var = tk.StringVar(value=initial_url_value)
        self.command_var = tk.StringVar(value="")
        self.voice_mode_var = tk.StringVar(value="Voice mode is off.")
        self.assistant_state_var = tk.StringVar(value="Idle")
        self.reading_progress_var = tk.StringVar(value="No article loaded")
        self.current_article_var = tk.StringVar(value="No current article")
        self.live_reading_label_var = tk.StringVar(value="Waiting for speech")
        self.source_toggle_var = tk.StringVar(value="Hide Source")
        self.style_var = tk.StringVar(value="guided")
        self.rate_var = tk.IntVar(value=0)
        self.voice_var = tk.StringVar(value="")
        self.source_visible = True
        self._displayed_article_index = None
        self._last_live_text = None
        self._last_snapshot = {}
        self._pulse_step = 0

        self._build_styles()
        self._build_layout()
        self._set_default_source()
        self._refresh_settings_from_assistant()
        self.after(80, self._drain_ui_queue)
        self.after(250, self._refresh_snapshot)
        self.after(180, self._animate_voice_stage)

    def _build_styles(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("App.TFrame", background="#f5f7fb")
        style.configure("Card.TFrame", background="#ffffff", relief="flat")
        style.configure(
            "Hero.TLabel",
            background="#f5f7fb",
            foreground="#172033",
            font=("Georgia", 21, "bold"),
        )
        style.configure(
            "SubHero.TLabel",
            background="#f5f7fb",
            foreground="#475569",
            font=("Segoe UI", 10),
        )
        style.configure(
            "CardTitle.TLabel",
            background="#ffffff",
            foreground="#0f766e",
            font=("Georgia", 13, "bold"),
        )
        style.configure(
            "Muted.TLabel",
            background="#ffffff",
            foreground="#64748b",
            font=("Segoe UI", 10),
        )
        style.configure(
            "Body.TLabel",
            background="#ffffff",
            foreground="#111827",
            font=("Segoe UI", 10),
        )
        style.configure(
            "Status.TLabel",
            background="#e0f2fe",
            foreground="#075985",
            padding=(8, 4),
            font=("Segoe UI", 10, "bold"),
        )
        style.configure(
            "Accent.TButton",
            background="#0f766e",
            foreground="#f8fafc",
            borderwidth=0,
            padding=(12, 6),
            font=("Segoe UI", 10, "bold"),
        )
        style.map(
            "Accent.TButton",
            background=[("active", "#0d9488"), ("pressed", "#115e59")],
            foreground=[("disabled", "#d1fae5")],
        )
        style.configure(
            "Secondary.TButton",
            background="#e8eef7",
            foreground="#1e3a8a",
            borderwidth=0,
            padding=(10, 6),
            font=("Segoe UI", 10, "bold"),
        )
        style.map(
            "Secondary.TButton",
            background=[("active", "#dce7f7"), ("pressed", "#c7d7ee")],
        )
        style.configure(
            "App.TNotebook",
            background="#f5f7fb",
            borderwidth=0,
        )
        style.configure(
            "App.TNotebook.Tab",
            padding=(10, 6),
            font=("Segoe UI", 10, "bold"),
            background="#e8eef7",
            foreground="#475569",
        )
        style.map(
            "App.TNotebook.Tab",
            background=[("selected", "#ffffff")],
            foreground=[("selected", "#0f766e")],
        )

    def _build_live_stage(self, parent):
        live_stage = tk.Frame(
            parent,
            bg="#062f2f",
            highlightbackground="#14b8a6",
            highlightthickness=2,
            padx=14,
            pady=10,
        )
        live_stage.grid(row=2, column=0, columnspan=5, sticky="ew", pady=(8, 0))
        live_stage.columnconfigure(1, weight=1)

        self.voice_meter = tk.Canvas(
            live_stage,
            width=118,
            height=56,
            bg="#062f2f",
            highlightthickness=0,
        )
        self.voice_meter.grid(row=0, column=0, rowspan=2, sticky="nsw", padx=(0, 18))
        self.voice_orb = self.voice_meter.create_oval(
            10,
            8,
            54,
            52,
            fill="#0f766e",
            outline="#5eead4",
            width=2,
        )
        self.voice_meter.create_text(
            32,
            30,
            text="AI",
            fill="#ecfeff",
            font=("Georgia", 13, "bold"),
        )
        self.voice_bars = []
        for index in range(5):
            x1 = 68 + (index * 9)
            bar = self.voice_meter.create_rectangle(
                x1,
                42,
                x1 + 5,
                48,
                fill="#5eead4",
                outline="",
            )
            self.voice_bars.append(bar)

        tk.Label(
            live_stage,
            textvariable=self.live_reading_label_var,
            bg="#062f2f",
            fg="#99f6e4",
            font=("Segoe UI", 11, "bold"),
        ).grid(row=0, column=1, sticky="w")

        self.live_reading_text = tk.Text(
            live_stage,
            wrap="word",
            bg="#0f3f3f",
            fg="#f0fdfa",
            insertbackground="#f0fdfa",
            font=("Georgia", 13),
            relief="flat",
            highlightthickness=0,
            height=2,
            padx=12,
            pady=8,
        )
        self.live_reading_text.grid(row=1, column=1, sticky="ew", pady=(6, 0))
        self.live_reading_text.tag_configure(
            "spoken_word",
            foreground="#99f6e4",
        )
        self.live_reading_text.tag_configure(
            "current_word",
            background="#facc15",
            foreground="#111827",
            font=("Georgia", 13, "bold"),
            relief="raised",
            borderwidth=1,
        )
        self.live_reading_text.tag_configure(
            "upcoming_word",
            foreground="#f0fdfa",
        )
        self.live_reading_text.tag_raise("spoken_word")
        self.live_reading_text.tag_raise("current_word")
        self.live_reading_text.insert(
            "1.0",
            "The assistant's spoken words will appear here live while it reads.",
        )
        self.live_reading_text.config(state="disabled")

    def _build_layout(self):
        root = ttk.Frame(self, style="App.TFrame", padding=12)
        root.pack(fill="both", expand=True)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(3, weight=1)

        header = ttk.Frame(root, style="App.TFrame")
        header.grid(row=0, column=0, sticky="ew")
        ttk.Label(
            header,
            text="AI Newspaper Assistant",
            style="Hero.TLabel",
        ).pack(anchor="w")
        ttk.Label(
            header,
            text=(
                "Scan PDF, image, online news, or pasted text. "
                "Then read, summarize, and control it by voice or command."
            ),
            style="SubHero.TLabel",
        ).pack(anchor="w", pady=(4, 0))

        self.source_card = ttk.Frame(root, style="Card.TFrame", padding=10)
        self.source_card.grid(row=1, column=0, sticky="ew", pady=(10, 8))
        self.source_card.columnconfigure(0, weight=1)
        ttk.Label(self.source_card, text="Source Studio", style="CardTitle.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            self.source_card,
            text="Pick where the newspaper content should come from right now.",
            style="Muted.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(2, 6))

        self.source_notebook = ttk.Notebook(
            self.source_card,
            style="App.TNotebook",
            height=76,
        )
        self.source_notebook.grid(row=2, column=0, sticky="ew")

        self.file_tab = ttk.Frame(self.source_notebook, style="Card.TFrame", padding=8)
        self.web_tab = ttk.Frame(self.source_notebook, style="Card.TFrame", padding=8)
        self.text_tab = ttk.Frame(self.source_notebook, style="Card.TFrame", padding=8)
        self.source_notebook.add(self.file_tab, text="Local File")
        self.source_notebook.add(self.web_tab, text="Online Article")
        self.source_notebook.add(self.text_tab, text="Paste Text")

        self._build_file_tab()
        self._build_web_tab()
        self._build_text_tab()

        source_actions = ttk.Frame(self.source_card, style="Card.TFrame")
        source_actions.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        ttk.Button(
            source_actions,
            text="Process Source",
            style="Accent.TButton",
            command=self._process_source,
        ).pack(side="left")
        ttk.Button(
            source_actions,
            text="Use Sample PDF",
            style="Secondary.TButton",
            command=self._load_sample_pdf,
        ).pack(side="left", padx=(10, 0))
        ttk.Button(
            source_actions,
            text="Reset Page",
            style="Secondary.TButton",
            command=self._reset_page_state,
        ).pack(side="left", padx=(10, 0))

        status_card = ttk.Frame(root, style="Card.TFrame", padding=10)
        status_card.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        status_card.columnconfigure(1, weight=1)
        status_card.columnconfigure(3, weight=1)
        ttk.Label(status_card, text="Assistant", style="CardTitle.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, 10)
        )
        ttk.Label(status_card, textvariable=self.assistant_state_var, style="Status.TLabel").grid(
            row=0, column=1, sticky="ew", padx=(0, 14)
        )
        ttk.Label(status_card, text="Now Reading", style="CardTitle.TLabel").grid(
            row=0, column=2, sticky="w", padx=(0, 10)
        )
        ttk.Label(status_card, textvariable=self.current_article_var, style="Status.TLabel").grid(
            row=0, column=3, sticky="ew"
        )
        ttk.Button(
            status_card,
            textvariable=self.source_toggle_var,
            style="Secondary.TButton",
            command=self._toggle_source_panel,
        ).grid(row=0, column=4, sticky="e", padx=(10, 0))
        ttk.Label(status_card, textvariable=self.reading_progress_var, style="Muted.TLabel").grid(
            row=1, column=0, columnspan=5, sticky="ew", pady=(6, 0)
        )
        self._build_live_stage(status_card)

        workspace = ttk.Frame(root, style="App.TFrame")
        workspace.grid(row=3, column=0, sticky="nsew")
        workspace.columnconfigure(0, weight=0, minsize=360)
        workspace.columnconfigure(1, weight=1)
        workspace.rowconfigure(0, weight=1)

        left_card = ttk.Frame(workspace, style="Card.TFrame", padding=10)
        left_card.grid(row=0, column=0, sticky="nsw", padx=(0, 14))
        left_card.rowconfigure(2, weight=1)
        ttk.Label(left_card, text="Detected Articles", style="CardTitle.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            left_card,
            text="Select an article or let the assistant pick one by voice.",
            style="Muted.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(2, 6))

        list_frame = ttk.Frame(left_card, style="Card.TFrame")
        list_frame.grid(row=2, column=0, sticky="nsew")
        list_frame.rowconfigure(0, weight=1)
        list_frame.columnconfigure(0, weight=1)

        self.article_listbox = tk.Listbox(
            list_frame,
            bg="#ffffff",
            fg="#111827",
            selectbackground="#0f766e",
            selectforeground="#f8fafc",
            activestyle="none",
            font=("Segoe UI", 10),
            height=8,
            relief="flat",
            highlightthickness=0,
        )
        self.article_listbox.grid(row=0, column=0, sticky="nsew")
        self.article_listbox.bind("<<ListboxSelect>>", self._on_article_selected)

        article_scroll = ttk.Scrollbar(
            list_frame,
            orient="vertical",
            command=self.article_listbox.yview,
        )
        article_scroll.grid(row=0, column=1, sticky="ns")
        self.article_listbox.config(yscrollcommand=article_scroll.set)

        left_actions = ttk.Frame(left_card, style="Card.TFrame")
        left_actions.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        for index in range(2):
            left_actions.columnconfigure(index, weight=1)

        ttk.Button(
            left_actions,
            text="Read Selected",
            style="Accent.TButton",
            command=self._read_selected_article,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ttk.Button(
            left_actions,
            text="Speak Summary",
            style="Secondary.TButton",
            command=self._summarize_selected_article,
        ).grid(row=0, column=1, sticky="ew")
        ttk.Button(
            left_actions,
            text="Read Headlines",
            style="Secondary.TButton",
            command=self._announce_headlines,
        ).grid(row=1, column=0, sticky="ew", pady=(6, 0), padx=(0, 6))
        ttk.Button(
            left_actions,
            text="Next Article",
            style="Secondary.TButton",
            command=self._read_next_article,
        ).grid(row=1, column=1, sticky="ew", pady=(6, 0))

        right_stack = ttk.Frame(workspace, style="App.TFrame")
        right_stack.grid(row=0, column=1, sticky="nsew")
        right_stack.rowconfigure(0, weight=1)
        right_stack.rowconfigure(1, weight=0)
        right_stack.columnconfigure(0, weight=1)

        article_card = ttk.Frame(right_stack, style="Card.TFrame", padding=10)
        article_card.grid(row=0, column=0, sticky="nsew")
        article_card.rowconfigure(3, weight=1)
        article_card.columnconfigure(0, weight=1)
        ttk.Label(article_card, text="Reading Desk", style="CardTitle.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        self.article_title_label = ttk.Label(
            article_card,
            text="No article selected yet.",
            style="Body.TLabel",
            font=("Georgia", 15, "bold"),
            wraplength=760,
        )
        self.article_title_label.grid(row=1, column=0, sticky="w", pady=(6, 2))
        self.article_meta_label = ttk.Label(
            article_card,
            text="Process a source to populate the assistant.",
            style="Muted.TLabel",
        )
        self.article_meta_label.grid(row=2, column=0, sticky="w", pady=(0, 6))

        self.article_body_text = tk.Text(
            article_card,
            wrap="word",
            bg="#ffffff",
            fg="#111827",
            insertbackground="#111827",
            font=("Segoe UI", 11),
            relief="flat",
            highlightthickness=0,
            height=6,
            padx=14,
            pady=14,
        )
        self.article_body_text.grid(row=3, column=0, sticky="nsew")
        self.article_body_text.tag_configure(
            "live_chunk",
            background="#fef3c7",
            foreground="#111827",
            spacing1=2,
            spacing3=2,
        )
        self.article_body_text.tag_configure(
            "live_word",
            background="#facc15",
            foreground="#111827",
            font=("Segoe UI", 11, "bold"),
        )
        self.article_body_text.config(state="disabled")

        bottom_row = ttk.Frame(right_stack, style="App.TFrame")
        bottom_row.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        bottom_row.columnconfigure(0, weight=1)
        bottom_row.columnconfigure(1, weight=1)

        control_card = ttk.Frame(bottom_row, style="Card.TFrame", padding=10)
        control_card.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        control_card.columnconfigure(0, weight=1)
        ttk.Label(control_card, text="Command Console", style="CardTitle.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            control_card,
            text="Type a command or let the microphone drive the assistant.",
            style="Muted.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(2, 6))

        command_row = ttk.Frame(control_card, style="Card.TFrame")
        command_row.grid(row=2, column=0, sticky="ew")
        command_row.columnconfigure(0, weight=1)

        self.command_entry = ttk.Entry(
            command_row,
            textvariable=self.command_var,
            font=("Segoe UI", 10),
        )
        self.command_entry.grid(row=0, column=0, sticky="ew")
        self.command_entry.bind("<Return>", lambda _event: self._send_typed_command())
        ttk.Button(
            command_row,
            text="Send",
            style="Accent.TButton",
            command=self._send_typed_command,
        ).grid(row=0, column=1, padx=(10, 0))

        voice_row = ttk.Frame(control_card, style="Card.TFrame")
        voice_row.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        ttk.Button(
            voice_row,
            text="Listen Once",
            style="Secondary.TButton",
            command=self._listen_once,
        ).pack(side="left")
        ttk.Button(
            voice_row,
            text="Start Voice Mode",
            style="Secondary.TButton",
            command=self._start_voice_mode,
        ).pack(side="left", padx=(10, 0))
        ttk.Button(
            voice_row,
            text="Stop Voice Mode",
            style="Secondary.TButton",
            command=self._stop_voice_mode,
        ).pack(side="left", padx=(10, 0))
        ttk.Button(
            voice_row,
            text="Turn Page",
            style="Secondary.TButton",
            command=self._turn_page,
        ).pack(side="left", padx=(10, 0))

        reading_row = ttk.Frame(control_card, style="Card.TFrame")
        reading_row.grid(row=4, column=0, sticky="ew", pady=(8, 0))
        for column in range(6):
            reading_row.columnconfigure(column, weight=1)
        ttk.Button(
            reading_row,
            text="Continue",
            style="Accent.TButton",
            command=self._continue_reading,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 6))
        ttk.Button(
            reading_row,
            text="Pause",
            style="Secondary.TButton",
            command=self._pause_reading,
        ).grid(row=0, column=1, sticky="ew", padx=(0, 6))
        ttk.Button(
            reading_row,
            text="Repeat",
            style="Secondary.TButton",
            command=self._repeat_last,
        ).grid(row=0, column=2, sticky="ew", padx=(0, 6))
        ttk.Button(
            reading_row,
            text="Stop Speech",
            style="Secondary.TButton",
            command=self._stop_speech,
        ).grid(row=0, column=3, sticky="ew", padx=(0, 6))
        ttk.Button(
            reading_row,
            text="Page Summary",
            style="Secondary.TButton",
            command=self._page_summary,
        ).grid(row=0, column=4, sticky="ew", padx=(0, 6))
        ttk.Button(
            reading_row,
            text="Help",
            style="Secondary.TButton",
            command=self._help_user,
        ).grid(row=0, column=5, sticky="ew")

        settings_row = ttk.Frame(control_card, style="Card.TFrame")
        settings_row.grid(row=5, column=0, sticky="ew", pady=(8, 0))
        settings_row.columnconfigure(1, weight=1)
        settings_row.columnconfigure(3, weight=1)
        ttk.Label(settings_row, text="Style", style="Body.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, 8)
        )
        self.style_box = ttk.Combobox(
            settings_row,
            textvariable=self.style_var,
            values=("guided", "balanced", "brief"),
            state="readonly",
            width=12,
        )
        self.style_box.grid(row=0, column=1, sticky="ew", padx=(0, 12))
        self.style_box.bind("<<ComboboxSelected>>", lambda _event: self._change_style())

        ttk.Label(settings_row, text="Voice", style="Body.TLabel").grid(
            row=0, column=2, sticky="w", padx=(0, 8)
        )
        self.voice_box = ttk.Combobox(
            settings_row,
            textvariable=self.voice_var,
            state="readonly",
            width=24,
        )
        self.voice_box.grid(row=0, column=3, sticky="ew")
        self.voice_box.bind("<<ComboboxSelected>>", lambda _event: self._change_voice())

        rate_row = ttk.Frame(control_card, style="Card.TFrame")
        rate_row.grid(row=6, column=0, sticky="ew", pady=(6, 0))
        rate_row.columnconfigure(1, weight=1)
        ttk.Label(rate_row, text="Pace", style="Body.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, 8)
        )
        self.rate_scale = ttk.Scale(
            rate_row,
            from_=-5,
            to=5,
            orient="horizontal",
            command=self._change_rate_from_scale,
        )
        self.rate_scale.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        ttk.Button(
            rate_row,
            text="Slower",
            style="Secondary.TButton",
            command=self._slow_down,
        ).grid(row=0, column=2, padx=(0, 6))
        ttk.Button(
            rate_row,
            text="Faster",
            style="Secondary.TButton",
            command=self._speed_up,
        ).grid(row=0, column=3)

        ttk.Label(
            control_card,
            textvariable=self.voice_mode_var,
            style="Muted.TLabel",
        ).grid(row=7, column=0, sticky="w", pady=(6, 0))

        log_card = ttk.Frame(bottom_row, style="Card.TFrame", padding=10)
        log_card.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        log_card.rowconfigure(1, weight=1)
        log_card.columnconfigure(0, weight=1)
        ttk.Label(log_card, text="Activity Feed", style="CardTitle.TLabel").grid(
            row=0, column=0, sticky="w"
        )

        self.log_text = tk.Text(
            log_card,
            wrap="word",
            bg="#ffffff",
            fg="#334155",
            insertbackground="#111827",
            font=("Consolas", 10),
            relief="flat",
            highlightthickness=0,
            height=7,
            padx=12,
            pady=12,
        )
        self.log_text.grid(row=1, column=0, sticky="nsew", pady=(10, 0))
        self.log_text.config(state="disabled")

        footer = ttk.Label(
            root,
            textvariable=self.status_var,
            style="SubHero.TLabel",
        )
        footer.grid(row=4, column=0, sticky="ew", pady=(6, 0))

    def _build_file_tab(self):
        self.file_tab.columnconfigure(1, weight=1)
        ttk.Label(self.file_tab, text="File type", style="Body.TLabel").grid(
            row=0, column=0, sticky="w", padx=(0, 8)
        )
        file_type_box = ttk.Combobox(
            self.file_tab,
            textvariable=self.file_source_type_var,
            state="readonly",
            values=("pdf", "image"),
            font=("Segoe UI", 10),
            width=10,
        )
        file_type_box.grid(row=0, column=1, sticky="w")

        ttk.Label(self.file_tab, text="File path", style="Body.TLabel").grid(
            row=1, column=0, sticky="w", pady=(8, 0), padx=(0, 8)
        )
        ttk.Entry(
            self.file_tab,
            textvariable=self.file_source_value_var,
            font=("Segoe UI", 10),
        ).grid(row=1, column=1, sticky="ew", pady=(8, 0))
        ttk.Button(
            self.file_tab,
            text="Browse",
            style="Secondary.TButton",
            command=self._browse_file,
        ).grid(row=1, column=2, padx=(10, 0), pady=(8, 0))

    def _build_web_tab(self):
        self.web_tab.columnconfigure(0, weight=1)
        ttk.Label(
            self.web_tab,
            text="Paste a news article URL and the assistant will pull the readable story text.",
            style="Muted.TLabel",
        ).grid(row=0, column=0, sticky="w")
        ttk.Entry(
            self.web_tab,
            textvariable=self.url_source_value_var,
            font=("Segoe UI", 10),
        ).grid(row=1, column=0, sticky="ew", pady=(8, 0))

    def _build_text_tab(self):
        self.text_tab.columnconfigure(0, weight=1)
        self.text_tab.rowconfigure(0, weight=1)
        self.pasted_text_widget = tk.Text(
            self.text_tab,
            wrap="word",
            bg="#ffffff",
            fg="#111827",
            insertbackground="#111827",
            font=("Segoe UI", 10),
            relief="flat",
            highlightthickness=0,
            height=3,
            padx=10,
            pady=8,
        )
        self.pasted_text_widget.grid(row=0, column=0, sticky="nsew")

    def _set_default_source(self):
        if self.default_source_type == "url" and self.default_source:
            self.source_notebook.select(self.web_tab)
            self.assistant.configure_source("url", self.url_source_value_var.get())
            return

        if self.default_source_type == "text" and self.default_source:
            self.source_notebook.select(self.text_tab)
            self.pasted_text_widget.delete("1.0", "end")
            self.pasted_text_widget.insert("1.0", self.default_source)
            self.assistant.configure_source("text", self.default_source)
            return

        self.assistant.configure_source(
            self.file_source_type_var.get(),
            self.file_source_value_var.get(),
        )

    def _refresh_settings_from_assistant(self):
        snapshot = self.assistant.get_snapshot()
        voices = snapshot.get("available_voices", [])
        if hasattr(self, "voice_box"):
            self.voice_box.configure(values=voices)

        self._syncing_settings = True
        try:
            self.style_var.set(snapshot.get("assistant_style", "guided"))
            self.voice_var.set(snapshot.get("speech_voice", "") or (voices[0] if voices else ""))
            self.rate_var.set(snapshot.get("speech_rate", 0))
            if hasattr(self, "rate_scale"):
                self.rate_scale.set(snapshot.get("speech_rate", 0))
        finally:
            self._syncing_settings = False

    def _refresh_snapshot(self):
        self._apply_snapshot(self.assistant.get_snapshot())
        self.after(90, self._refresh_snapshot)

    def _apply_snapshot(self, snapshot: dict):
        self._last_snapshot = snapshot
        status = snapshot.get("reading_status", "idle").replace("_", " ").title()
        if snapshot.get("is_speaking"):
            status = "Speaking"
        self.assistant_state_var.set(status)

        headline = snapshot.get("current_headline") or "No current article"
        active_index = snapshot.get("active_index")
        if active_index is not None and headline != "No current article":
            headline = f"{active_index + 1}. {headline}"
        self.current_article_var.set(headline)

        if snapshot.get("reading_status") == "speaking" and active_index is not None:
            if active_index != self._displayed_article_index:
                self._select_article(active_index)

        total_chunks = snapshot.get("total_chunks", 0)
        next_chunk = snapshot.get("next_chunk_index", 0)
        if total_chunks:
            current_chunk = snapshot.get("current_reading_chunk_index")
            if snapshot.get("reading_status") == "speaking" and current_chunk is not None:
                shown_chunk = current_chunk + 1
            else:
                shown_chunk = min(next_chunk + 1, total_chunks)
            prompt = snapshot.get("reading_prompt", "")
            self.reading_progress_var.set(
                f"Part {shown_chunk} of {total_chunks}. {prompt}".strip()
            )
        elif snapshot.get("article_count"):
            self.reading_progress_var.set(
                f"{snapshot['article_count']} articles ready. {snapshot.get('reading_prompt', '')}".strip()
            )
        else:
            self.reading_progress_var.set("No article loaded")

        live_text = snapshot.get("current_reading_text") or (
            "The assistant's spoken words will appear here live while it reads."
        )
        live_label = snapshot.get("current_reading_label") or "Waiting for speech"
        started_at = snapshot.get("current_reading_started_at") or 0.0
        is_live = snapshot.get("is_speaking") or (
            snapshot.get("reading_status") == "speaking" and started_at > 0
        )
        if is_live and live_label:
            live_label = f"Speaking now: {live_label}"
        self.live_reading_label_var.set(live_label)
        self._set_live_reading_text(live_text)
        self._highlight_live_word(snapshot)
        self._highlight_current_reading(snapshot)

    def _animate_voice_stage(self):
        if not hasattr(self, "voice_meter"):
            self.after(180, self._animate_voice_stage)
            return

        snapshot = self._last_snapshot or {}
        started_at = snapshot.get("current_reading_started_at") or 0.0
        is_live = snapshot.get("is_speaking") or (
            snapshot.get("reading_status") == "speaking" and started_at > 0
        )
        self._pulse_step = (self._pulse_step + 1) % 8
        active_heights = [12, 24, 38, 28, 18, 34, 20, 30]
        idle_heights = [7, 10, 8, 11, 7, 9, 8, 10]
        heights = active_heights if is_live else idle_heights

        self.voice_meter.itemconfig(self.voice_orb, fill="#14b8a6" if is_live else "#0f766e")
        for index, bar in enumerate(self.voice_bars):
            x1, _y1, x2, _y2 = self.voice_meter.coords(bar)
            height = heights[(self._pulse_step + index) % len(heights)]
            self.voice_meter.coords(bar, x1, 50 - height, x2, 50)
            self.voice_meter.itemconfig(bar, fill="#ccfbf1" if is_live else "#5eead4")

        self.after(180, self._animate_voice_stage)

    def _enqueue_log(self, message: str):
        self.ui_queue.put(("log", message))
        self.ui_queue.put(("snapshot", None))

    def _drain_ui_queue(self):
        while True:
            try:
                item_type, payload = self.ui_queue.get_nowait()
            except queue.Empty:
                break

            if item_type == "log":
                self._append_log(payload)
                self.status_var.set(payload)
            elif item_type == "snapshot":
                self._apply_snapshot(self.assistant.get_snapshot())
            elif item_type == "refresh_articles":
                self._refresh_article_list()
            elif item_type == "select_article":
                self._select_article(payload)
            elif item_type == "show_error":
                self._append_log(f"Error: {payload}")
                self.status_var.set(payload)
                messagebox.showerror("AI Newspaper Assistant", payload)
            elif item_type == "voice_state":
                self.voice_mode_var.set(payload)
            elif item_type == "clear_article_view":
                self._clear_article_view()
            elif item_type == "collapse_source":
                self._set_source_panel_visible(False)

        self.after(80, self._drain_ui_queue)

    def _toggle_source_panel(self):
        self._set_source_panel_visible(not self.source_visible)

    def _set_source_panel_visible(self, visible: bool):
        self.source_visible = visible
        if visible:
            self.source_card.grid()
            self.source_toggle_var.set("Hide Source")
        else:
            self.source_card.grid_remove()
            self.source_toggle_var.set("Show Source")

    def _append_log(self, message: str):
        self.log_text.config(state="normal")
        self.log_text.insert("end", f"{message}\n")
        self.log_text.see("end")
        self.log_text.config(state="disabled")

    def _browse_file(self):
        filetypes = [
            ("PDF files", "*.pdf"),
            ("Image files", "*.png;*.jpg;*.jpeg;*.bmp;*.tif;*.tiff;*.webp"),
            ("All files", "*.*"),
        ]
        file_path = filedialog.askopenfilename(title="Choose a file", filetypes=filetypes)
        if not file_path:
            return

        suffix = Path(file_path).suffix.lower()
        if suffix == ".pdf":
            self.file_source_type_var.set("pdf")
        else:
            self.file_source_type_var.set("image")
        self.file_source_value_var.set(file_path)

    def _load_sample_pdf(self):
        self.source_notebook.select(self.file_tab)
        self.file_source_type_var.set("pdf")
        self.file_source_value_var.set(str(DEFAULT_INPUT_SOURCE))
        self.status_var.set("Sample PDF loaded into the source panel.")
        self.assistant.configure_source("pdf", self.file_source_value_var.get())

    def _reset_page_state(self):
        self._run_background_task(self._reset_page_worker)

    def _reset_page_worker(self):
        self.assistant.turn_page()
        self.ui_queue.put(("refresh_articles", None))
        self.ui_queue.put(("clear_article_view", None))

    def _clear_article_view(self):
        self._displayed_article_index = None
        self.article_title_label.config(text="No article selected yet.")
        self.article_meta_label.config(text="Process a source to populate the assistant.")
        self.article_body_text.config(state="normal")
        self.article_body_text.delete("1.0", "end")
        self.article_body_text.config(state="disabled")
        self.live_reading_label_var.set("Waiting for speech")
        self._set_live_reading_text(
            "The assistant's spoken words will appear here live while it reads."
        )

    def _get_source_from_ui(self):
        current_tab = self.source_notebook.tab(self.source_notebook.select(), "text")

        if current_tab == "Local File":
            source_kind = self.file_source_type_var.get().strip() or "pdf"
            source_value = self.file_source_value_var.get().strip()
            return source_kind, source_value

        if current_tab == "Online Article":
            return "url", self.url_source_value_var.get().strip()

        return "text", self.pasted_text_widget.get("1.0", "end").strip()

    def _process_source(self):
        source_kind, source_value = self._get_source_from_ui()
        self._run_background_task(self._process_source_worker, source_kind, source_value)

    def _process_source_worker(self, source_kind: str, source_value: str):
        self.assistant.load_source(
            source_kind=source_kind,
            source_value=source_value,
            announce_after_scan=False,
        )
        self.ui_queue.put(("collapse_source", None))
        self.ui_queue.put(("refresh_articles", None))
        if CURRENT_PAGE["articles"]:
            self.ui_queue.put(("select_article", 0))

    def _refresh_article_list(self):
        self.article_listbox.delete(0, "end")
        for index, article in enumerate(CURRENT_PAGE["articles"]):
            headline = article.get("headline", f"Article {index + 1}")
            category = article.get("category", "general").replace("_", " ")
            self.article_listbox.insert(
                "end",
                f"{index + 1}. {headline} [{category}]",
            )

    def _select_article(self, index: int):
        if index < 0 or index >= len(CURRENT_PAGE["articles"]):
            return
        self.article_listbox.selection_clear(0, "end")
        self.article_listbox.selection_set(index)
        self.article_listbox.activate(index)
        self.article_listbox.see(index)
        self._show_article(index)

    def _on_article_selected(self, _event=None):
        selection = self.article_listbox.curselection()
        if not selection:
            return
        self._show_article(selection[0])

    def _show_article(self, index: int):
        article = self.assistant.get_article(index)
        if article is None:
            return

        title = article.get("headline", "Untitled article")
        category = article.get("category", "general").replace("_", " ").title()
        summary = article.get("summary", "No summary available.")
        body = article.get("body", "")

        self.article_title_label.config(text=title)
        self.article_meta_label.config(
            text=f"Article {index + 1} | Category: {category} | Summary: {summary}"
        )

        self.article_body_text.config(state="normal")
        self.article_body_text.delete("1.0", "end")
        self.article_body_text.insert("1.0", body)
        self.article_body_text.config(state="disabled")
        self._displayed_article_index = index
        self._highlight_current_reading(self.assistant.get_snapshot())

    def _set_live_reading_text(self, text: str):
        if text == self._last_live_text:
            return

        self._last_live_text = text
        self.live_reading_text.config(state="normal")
        self.live_reading_text.delete("1.0", "end")
        self.live_reading_text.insert("1.0", text)
        self.live_reading_text.see("1.0")
        self.live_reading_text.config(state="disabled")

    def _current_word_index(self, snapshot: dict) -> int | None:
        word_count = snapshot.get("current_reading_word_count", 0)
        if not word_count:
            return None

        started_at = snapshot.get("current_reading_started_at") or 0.0
        is_live = snapshot.get("is_speaking") or (
            snapshot.get("reading_status") == "speaking" and started_at > 0
        )
        if not is_live:
            return None

        duration = snapshot.get("current_reading_duration_seconds") or 0.0
        if started_at <= 0 or duration <= 0:
            return 0

        elapsed = max(0.0, time.monotonic() - started_at)
        word_timings = snapshot.get("current_reading_word_timings") or []
        if word_timings:
            current_from_timing = 0
            for index, timing in enumerate(word_timings[:word_count]):
                start = timing.get("start", 0.0)
                end = timing.get("end", start)
                if elapsed < start:
                    break
                current_from_timing = index
                if start <= elapsed <= max(end, start + 0.08):
                    return index
            return min(word_count - 1, current_from_timing)

        progress = max(0.0, min(0.999, elapsed / duration))
        return min(word_count - 1, int(progress * word_count))

    def _highlight_live_word(self, snapshot: dict):
        spans = snapshot.get("current_reading_word_spans") or []
        current_index = self._current_word_index(snapshot)

        self.live_reading_text.config(state="normal")
        self.live_reading_text.tag_remove("spoken_word", "1.0", "end")
        self.live_reading_text.tag_remove("current_word", "1.0", "end")
        self.live_reading_text.tag_remove("upcoming_word", "1.0", "end")

        if spans:
            self.live_reading_text.tag_add("upcoming_word", "1.0", "end")

        if current_index is not None and 0 <= current_index < len(spans):
            start, end = spans[current_index]
            current_start = f"1.0+{start}c"
            current_end = f"1.0+{end}c"
            if start > 0:
                self.live_reading_text.tag_add("spoken_word", "1.0", current_start)
            self.live_reading_text.tag_add("current_word", current_start, current_end)
            self.live_reading_text.see(current_start)

        self.live_reading_text.config(state="disabled")

    def _highlight_current_reading(self, snapshot: dict):
        if self._displayed_article_index != snapshot.get("active_index"):
            return

        self.article_body_text.config(state="normal")
        self.article_body_text.tag_remove("live_chunk", "1.0", "end")
        self.article_body_text.tag_remove("live_word", "1.0", "end")

        current_text = snapshot.get("current_reading_text", "")
        if snapshot.get("current_reading_kind") == "article_chunk" and current_text:
            normalized = " ".join(current_text.split())
            snippets = []
            for length in (140, 100, 70, 40):
                snippet = normalized[:length].strip()
                if len(snippet) >= 20 and snippet not in snippets:
                    snippets.append(snippet)

            for snippet in snippets:
                start = self.article_body_text.search(
                    snippet,
                    "1.0",
                    stopindex="end",
                    nocase=True,
                )
                if start:
                    end = f"{start}+{len(snippet)}c"
                    self.article_body_text.tag_add("live_chunk", start, end)
                    self.article_body_text.see(start)
                    break

            current_index = self._current_word_index(snapshot)
            spans = snapshot.get("current_reading_word_spans") or []
            if current_index is not None and 0 <= current_index < len(spans):
                word_start, word_end = spans[current_index]
                current_word = current_text[word_start:word_end]
                if len(current_word.strip()) >= 2:
                    context_start = max(0, word_start - 70)
                    context = current_text[context_start:word_end].strip()
                    search_text = context if len(context) >= len(current_word) + 4 else current_word
                    match_start = self.article_body_text.search(
                        search_text,
                        "1.0",
                        stopindex="end",
                        nocase=True,
                    )
                    if match_start:
                        offset = max(0, len(search_text) - len(current_word))
                        highlight_start = f"{match_start}+{offset}c"
                        highlight_end = f"{highlight_start}+{len(current_word)}c"
                        self.article_body_text.tag_add("live_word", highlight_start, highlight_end)
                        self.article_body_text.see(highlight_start)

        self.article_body_text.config(state="disabled")

    def _get_selected_index(self):
        selection = self.article_listbox.curselection()
        if selection:
            return selection[0]
        if CURRENT_PAGE["active_index"] is not None:
            return CURRENT_PAGE["active_index"]
        return None

    def _read_selected_article(self):
        index = self._get_selected_index()
        self._run_background_task(self._read_selected_worker, index)

    def _read_selected_worker(self, index: int | None):
        if index is None:
            raise ValueError("Choose an article first.")
        self.assistant.read_article(index)
        self.ui_queue.put(("select_article", index))

    def _summarize_selected_article(self):
        index = self._get_selected_index()
        self._run_background_task(self._summarize_selected_worker, index)

    def _summarize_selected_worker(self, index: int | None):
        if index is None:
            raise ValueError("Choose an article first.")
        self.assistant.summarize_article(index)
        self.ui_queue.put(("select_article", index))

    def _announce_headlines(self):
        self._run_background_task(self._announce_headlines_worker)

    def _announce_headlines_worker(self):
        self.assistant.announce_headlines()
        active_index = CURRENT_PAGE["active_index"]
        if active_index is not None:
            self.ui_queue.put(("select_article", active_index))

    def _read_next_article(self):
        self._run_background_task(self._read_next_worker)

    def _read_next_worker(self):
        last_read = CURRENT_PAGE["last_read_index"]
        if not CURRENT_PAGE["articles"]:
            raise ValueError("Process a source before reading the next article.")

        if last_read is None:
            index = 0
        else:
            index = min(last_read + 1, max(len(CURRENT_PAGE["articles"]) - 1, 0))
        self.assistant.read_article(index)
        self.ui_queue.put(("select_article", index))

    def _turn_page(self):
        self._run_background_task(self._turn_page_worker)

    def _turn_page_worker(self):
        self.assistant.turn_page()
        self.ui_queue.put(("refresh_articles", None))
        self.ui_queue.put(("clear_article_view", None))

    def _continue_reading(self):
        self._run_background_task(self._continue_reading_worker)

    def _continue_reading_worker(self):
        self.assistant.continue_reading()
        self._queue_active_article_refresh()

    def _pause_reading(self):
        self._run_background_task(self._pause_reading_worker)

    def _pause_reading_worker(self):
        self.assistant.pause_reading()
        self._queue_active_article_refresh()

    def _repeat_last(self):
        self._run_background_task(self._repeat_last_worker)

    def _repeat_last_worker(self):
        self.assistant.repeat_last()
        self._queue_active_article_refresh()

    def _stop_speech(self):
        self._run_background_task(self._stop_speech_worker)

    def _stop_speech_worker(self):
        self.assistant.stop_output()
        self._queue_active_article_refresh()

    def _page_summary(self):
        self._run_background_task(self._page_summary_worker)

    def _page_summary_worker(self):
        self.assistant.speak_page_summary()
        self._queue_active_article_refresh()

    def _help_user(self):
        self._run_background_task(self._help_user_worker)

    def _help_user_worker(self):
        self.assistant.help_user()
        self._queue_active_article_refresh()

    def _slow_down(self):
        self._run_background_task(self._send_command_worker, "slower")

    def _speed_up(self):
        self._run_background_task(self._send_command_worker, "faster")

    def _change_style(self):
        self.assistant.set_guidance_style(self.style_var.get())

    def _change_voice(self):
        self.assistant.set_speech_voice(self.voice_var.get())

    def _change_rate_from_scale(self, value):
        if self._syncing_settings:
            return
        rate = round(float(value))
        if rate != self.rate_var.get():
            self.rate_var.set(rate)
            self.assistant.set_speech_rate(rate)

    def _queue_active_article_refresh(self):
        active_index = CURRENT_PAGE["active_index"]
        if active_index is not None:
            self.ui_queue.put(("select_article", active_index))
        self.ui_queue.put(("refresh_articles", None))

    def _send_typed_command(self):
        command = self.command_var.get().strip()
        if not command:
            return
        self.command_var.set("")
        self._run_background_task(self._send_command_worker, command)

    def _send_command_worker(self, command: str):
        result = self.assistant.handle_command(command)
        self._queue_active_article_refresh()
        if result.get("action") == "stop":
            self._stop_voice_mode()

    def _listen_once(self):
        self._run_background_task(self._listen_once_worker)

    def _listen_once_worker(self):
        result = self.assistant.listen_and_handle_once(timeout_seconds=12)
        self._queue_active_article_refresh()
        if result.get("action") == "stop":
            self._stop_voice_mode()

    def _start_voice_mode(self):
        if self.voice_thread and self.voice_thread.is_alive():
            self.status_var.set("Voice mode is already running.")
            return

        self.voice_stop_event = threading.Event()
        self.voice_thread = threading.Thread(target=self._voice_loop_worker, daemon=True)
        self.voice_thread.start()
        self.ui_queue.put(("voice_state", "Voice mode is listening continuously."))

    def _stop_voice_mode(self):
        self.voice_stop_event.set()
        self.ui_queue.put(("voice_state", "Voice mode is off."))

    def _voice_loop_worker(self):
        while not self.voice_stop_event.is_set():
            result = self.assistant.listen_and_handle_once(
                stop_event=self.voice_stop_event,
                timeout_seconds=10,
            )
            if self.voice_stop_event.is_set():
                break

            self._queue_active_article_refresh()

            if result.get("action") == "stop":
                self.voice_stop_event.set()
                break

        self.ui_queue.put(("voice_state", "Voice mode is off."))

    def _run_background_task(self, target, *args):
        thread = threading.Thread(
            target=self._background_task_wrapper,
            args=(target, *args),
            daemon=True,
        )
        thread.start()

    def _background_task_wrapper(self, target, *args):
        try:
            target(*args)
        except Exception as exc:
            self.ui_queue.put(("show_error", str(exc)))


def launch_ui(default_source_type: str = "pdf", default_source: str | None = None):
    app = NewsAssistantUI(
        default_source_type=default_source_type,
        default_source=default_source,
    )
    app.mainloop()
