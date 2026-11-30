"""
CodeIntel Desktop Software Application
Native Desktop GUI for Static Code Intelligence, Zombie Code Detection, and Predictive Commit Risk Analysis.

100% Local / Zero Cloud APIs / Zero External LLMs.
"""

import sys
import os
import threading
import time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import webbrowser

from codeintel.service.orchestrator import AnalysisOrchestrator, ComprehensiveAnalysisResult, AnalysisCancelledException
from codeintel.reporting.explainer import Explainer
from codeintel.reporting.reporter import ReportGenerator

# Dark Developer Palette
BG_MAIN = "#0f172a"      # Slate 900
BG_PANEL = "#1e293b"     # Slate 800
BG_CARD = "#334155"      # Slate 700
TEXT_MAIN = "#f8fafc"    # Light text
TEXT_MUTED = "#94a3b8"   # Slate 400
CYAN = "#38bdf8"         # Sky Cyan
AMBER = "#fbbf24"        # Warning Amber
ROSE = "#f43f5e"         # Error Rose
EMERALD = "#34d399"      # Success Emerald


class CodeIntelDesktopApp:
    """Standalone Desktop Application for CodeIntel."""

    def __init__(self, root: tk.Tk, initial_path: str = "."):
        self.root = root
        self.root.title("CodeIntel — Standalone Static Code Intelligence Software")
        self.root.geometry("1340x860")
        self.root.minsize(1080, 680)
        self.root.configure(bg=BG_MAIN)

        # State
        target_init = initial_path if initial_path and initial_path != "." else ("C:/carcblog-main" if Path("C:/carcblog-main").exists() else ".")
        self.current_repo_path = tk.StringVar(value=str(Path(target_init).resolve()))
        self.status_text = tk.StringVar(value="Ready. Select a code folder and click 'Analyze Codebase'.")
        self.stage_progress = tk.DoubleVar(value=0.0)
        self.current_result: ComprehensiveAnalysisResult | None = None
        self.is_analyzing = False
        self._cancel_requested = False

        # Filter states
        self._raw_zombies = []
        self._raw_quality = []
        self._raw_graph = []
        self.var_zombie_search = tk.StringVar()
        self.var_zombie_conf = tk.StringVar(value="ALL")
        self.var_quality_search = tk.StringVar()
        self.var_quality_sev = tk.StringVar(value="ALL")
        self.var_graph_search = tk.StringVar()

        self._setup_styles()
        self._build_ui()

    def _setup_styles(self):
        self.style = ttk.Style()
        self.style.theme_use("clam")

        self.style.configure(".", background=BG_MAIN, foreground=TEXT_MAIN, font=("Segoe UI", 10))
        self.style.configure("TFrame", background=BG_MAIN)
        self.style.configure("Panel.TFrame", background=BG_PANEL)
        self.style.configure("Card.TFrame", background=BG_PANEL, relief="flat")

        self.style.configure("TLabel", background=BG_MAIN, foreground=TEXT_MAIN)
        self.style.configure("Panel.TLabel", background=BG_PANEL, foreground=TEXT_MAIN)
        self.style.configure("Muted.TLabel", background=BG_PANEL, foreground=TEXT_MUTED, font=("Segoe UI", 9))
        self.style.configure("Header.TLabel", background=BG_PANEL, foreground=TEXT_MAIN, font=("Segoe UI", 13, "bold"))
        self.style.configure("Score.TLabel", background=BG_PANEL, foreground=CYAN, font=("Segoe UI", 32, "bold"))

        # Buttons
        self.style.configure("Primary.TButton", background=CYAN, foreground="#000", font=("Segoe UI", 10, "bold"), borderwidth=0, padding=8)
        self.style.map("Primary.TButton", background=[("active", "#7dd3fc")])

        self.style.configure("Secondary.TButton", background=BG_CARD, foreground=TEXT_MAIN, font=("Segoe UI", 10), borderwidth=0, padding=8)
        self.style.map("Secondary.TButton", background=[("active", "#475569")])

        self.style.configure("Danger.TButton", background=ROSE, foreground="#fff", font=("Segoe UI", 10, "bold"), borderwidth=0, padding=8)
        self.style.map("Danger.TButton", background=[("active", "#fda4af")])

        # Notebook tabs
        self.style.configure("TNotebook", background=BG_MAIN, borderwidth=0)
        self.style.configure("TNotebook.Tab", background=BG_PANEL, foreground=TEXT_MUTED, padding=[14, 8], font=("Segoe UI", 10, "bold"))
        self.style.map("TNotebook.Tab", background=[("selected", BG_CARD)], foreground=[("selected", "#fff")])

        # Treeview Tables
        self.style.configure("Treeview", background=BG_PANEL, foreground=TEXT_MAIN, fieldbackground=BG_PANEL, rowheight=30, borderwidth=0, font=("Segoe UI", 9))
        self.style.configure("Treeview.Heading", background=BG_CARD, foreground="#ffffff", font=("Segoe UI", 9, "bold"), relief="flat", padding=(6, 6))
        self.style.map("Treeview", background=[("selected", "#0284c7")])

    def _build_ui(self):
        # 1. Top Folder Bar
        top_bar = ttk.Frame(self.root, style="Panel.TFrame", padding=14)
        top_bar.pack(fill="x", side="top", padx=14, pady=(14, 8))

        lbl_title = ttk.Label(top_bar, text="CodeIntel", style="Header.TLabel")
        lbl_title.pack(side="left", padx=(0, 16))

        lbl_folder = ttk.Label(top_bar, text="Target Project:", style="Panel.TLabel")
        lbl_folder.pack(side="left", padx=(0, 8))

        self.entry_path = tk.Entry(top_bar, textvariable=self.current_repo_path, bg=BG_CARD, fg="#fff", insertbackground="#fff", relief="flat", font=("Consolas", 10), width=45)
        self.entry_path.pack(side="left", padx=(0, 8), fill="x", expand=True, ipady=4)

        btn_browse = ttk.Button(top_bar, text="📁 Browse Folder...", style="Secondary.TButton", command=self._browse_folder)
        btn_browse.pack(side="left", padx=(0, 8))

        self.btn_run = ttk.Button(top_bar, text="🚀 Analyze Codebase", style="Primary.TButton", command=self._start_analysis_thread)
        self.btn_run.pack(side="left", padx=(0, 8))

        self.btn_cancel = ttk.Button(top_bar, text="⏹️ Cancel", style="Danger.TButton", command=self._cancel_analysis)
        self.btn_cancel.pack(side="left", padx=(0, 8))
        self.btn_cancel.config(state="disabled")

        btn_export = ttk.Button(top_bar, text="📄 Export Report", style="Secondary.TButton", command=self._export_html_report)
        btn_export.pack(side="left", padx=(0, 8))

        btn_web = ttk.Button(top_bar, text="🌐 Web UI", style="Secondary.TButton", command=self._open_web_browser)
        btn_web.pack(side="left", padx=(0, 8))

        btn_tui = ttk.Button(top_bar, text="📟 TUI", style="Secondary.TButton", command=self._launch_terminal_tui)
        btn_tui.pack(side="left", padx=(0, 8))

        btn_vscode = ttk.Button(top_bar, text="💻 VS Code", style="Secondary.TButton", command=self._open_in_vscode)
        btn_vscode.pack(side="left")

        # 2. Main Notebook Tabs
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=14, pady=8)

        self._build_overview_tab()
        self._build_zombies_tab()
        self._build_quality_tab()
        self._build_graph_tab()
        self._build_git_tab()
        self._build_impact_tab()
        self._build_risk_tab()
        self._build_languages_tab()

        # 3. Bottom Status Bar & Progress
        status_bar = ttk.Frame(self.root, style="Panel.TFrame", padding=8)
        status_bar.pack(fill="x", side="bottom", padx=14, pady=(0, 14))

        self.lbl_status = ttk.Label(status_bar, textvariable=self.status_text, style="Muted.TLabel")
        self.lbl_status.pack(side="left")

        self.progress_bar = ttk.Progressbar(status_bar, mode="determinate", variable=self.stage_progress, length=240)
        self.progress_bar.pack(side="right", padx=10)

    def _browse_folder(self):
        chosen = filedialog.askdirectory(initialdir=self.current_repo_path.get(), title="Select Target Source Code Directory")
        if chosen:
            self.current_repo_path.set(chosen)
            self._start_analysis_thread()

    def _cancel_analysis(self):
        if self.is_analyzing:
            self._cancel_requested = True
            self.status_text.set("Cancelling analysis...")

    # ---------------- TAB 1: OVERVIEW ----------------
    def _build_overview_tab(self):
        tab = ttk.Frame(self.notebook, padding=16)
        self.notebook.add(tab, text="📊 Project Overview")

        # Top metric cards
        cards_row = ttk.Frame(tab)
        cards_row.pack(fill="x", pady=(0, 14))

        # Health
        card_health = ttk.Frame(cards_row, style="Panel.TFrame", padding=16)
        card_health.pack(side="left", fill="both", expand=True, padx=4)
        ttk.Label(card_health, text="ARCHITECTURE HEALTH", style="Muted.TLabel").pack(anchor="w")
        self.lbl_health = ttk.Label(card_health, text="-- / 100", style="Score.TLabel")
        self.lbl_health.pack(anchor="w", pady=4)
        ttk.Label(card_health, text="Heuristic quality score.", style="Muted.TLabel").pack(anchor="w")

        # Files
        card_vol = ttk.Frame(cards_row, style="Panel.TFrame", padding=16)
        card_vol.pack(side="left", fill="both", expand=True, padx=4)
        ttk.Label(card_vol, text="CODE VOLUME", style="Muted.TLabel").pack(anchor="w")
        self.lbl_files = ttk.Label(card_vol, text="-- Files", font=("Segoe UI", 18, "bold"), foreground="#fff", background=BG_PANEL)
        self.lbl_files.pack(anchor="w", pady=4)
        self.lbl_lines = ttk.Label(card_vol, text="-- Lines of code", style="Muted.TLabel")
        self.lbl_lines.pack(anchor="w")

        # Zombies
        card_zomb = ttk.Frame(cards_row, style="Panel.TFrame", padding=16)
        card_zomb.pack(side="left", fill="both", expand=True, padx=4)
        ttk.Label(card_zomb, text="POTENTIAL ZOMBIE CODE", style="Muted.TLabel").pack(anchor="w")
        self.lbl_zombies_overview = ttk.Label(card_zomb, text="-- Candidates", font=("Segoe UI", 18, "bold"), foreground=AMBER, background=BG_PANEL)
        self.lbl_zombies_overview.pack(anchor="w", pady=4)
        self.lbl_zombies_sub = ttk.Label(card_zomb, text="-- High confidence", style="Muted.TLabel")
        self.lbl_zombies_sub.pack(anchor="w")

        # Quality
        card_qual = ttk.Frame(cards_row, style="Panel.TFrame", padding=16)
        card_qual.pack(side="left", fill="both", expand=True, padx=4)
        ttk.Label(card_qual, text="QUALITY ISSUES", style="Muted.TLabel").pack(anchor="w")
        self.lbl_quality_overview = ttk.Label(card_qual, text="-- Issues", font=("Segoe UI", 18, "bold"), foreground=ROSE, background=BG_PANEL)
        self.lbl_quality_overview.pack(anchor="w", pady=4)
        self.lbl_quality_sub = ttk.Label(card_qual, text="-- High severity", style="Muted.TLabel")
        self.lbl_quality_sub.pack(anchor="w")

        # Detailed Executive Description
        desc_frame = ttk.Frame(tab, style="Panel.TFrame", padding=16)
        desc_frame.pack(fill="both", expand=True, padx=4)

        ttk.Label(desc_frame, text="Executive Architecture Description & Summary Insights:", style="Header.TLabel").pack(anchor="w", pady=(0, 6))
        self.txt_overview_desc = tk.Text(desc_frame, bg=BG_CARD, fg=TEXT_MAIN, insertbackground="#fff", relief="flat", font=("Segoe UI", 10), wrap="word", padx=10, pady=10)
        self.txt_overview_desc.pack(fill="both", expand=True)
        self.txt_overview_desc.insert("1.0", "Select a code folder and click 'Analyze Codebase' to dynamically analyze the project.")
        self.txt_overview_desc.config(state="disabled")

    # ---------------- TAB 2: ZOMBIES ----------------
    def _build_zombies_tab(self):
        tab = ttk.Frame(self.notebook, padding=16)
        self.notebook.add(tab, text="🧟 Zombie Code")

        info_frame = ttk.Frame(tab, style="Panel.TFrame", padding=10)
        info_frame.pack(fill="x", pady=(0, 8))
        ttk.Label(info_frame, text="What is Zombie Code?", font=("Segoe UI", 11, "bold"), foreground=CYAN, background=BG_PANEL).pack(anchor="w")
        ttk.Label(info_frame, text="Functions or methods that have 0 incoming callers in the dependency graph, are never imported, and have zero symbol references across the project. NOTE: Suspected zombie code is not automatically safe to delete. Review dynamic usages before removing.", style="Muted.TLabel", wraplength=1100).pack(anchor="w")

        # Filter bar
        filter_bar = ttk.Frame(tab, style="Panel.TFrame", padding=8)
        filter_bar.pack(fill="x", pady=(0, 8))
        ttk.Label(filter_bar, text="🔍 Filter:", style="Panel.TLabel", font=("Segoe UI", 9, "bold")).pack(side="left", padx=(4, 6))

        entry_z = tk.Entry(filter_bar, textvariable=self.var_zombie_search, bg=BG_CARD, fg="#fff", insertbackground="#fff", relief="flat", font=("Segoe UI", 9), width=32)
        entry_z.pack(side="left", padx=(0, 12), ipady=3)
        self.var_zombie_search.trace_add("write", lambda *args: self._filter_zombies_tree())

        ttk.Label(filter_bar, text="Confidence:", style="Muted.TLabel").pack(side="left", padx=(0, 6))
        for opt in ("ALL", "HIGH", "MEDIUM", "LOW"):
            rb = tk.Radiobutton(filter_bar, text=opt, variable=self.var_zombie_conf, value=opt,
                                command=self._filter_zombies_tree, bg=BG_PANEL, fg=TEXT_MAIN,
                                selectcolor=BG_CARD, activebackground=BG_PANEL, activeforeground=CYAN,
                                font=("Segoe UI", 8, "bold"))
            rb.pack(side="left", padx=2)

        lbl_hint = ttk.Label(filter_bar, text="💡 Double-click any row to jump to code in VS Code", style="Muted.TLabel")
        lbl_hint.pack(side="right", padx=10)

        table_frame = ttk.Frame(tab)
        table_frame.pack(fill="both", expand=True)

        cols = ("Score", "Confidence", "Symbol", "File Location", "Primary Reason")
        self.tree_zombies = ttk.Treeview(table_frame, columns=cols, show="headings", height=10)
        self.tree_zombies.heading("Score", text="Suspicion")
        self.tree_zombies.heading("Confidence", text="Confidence")
        self.tree_zombies.heading("Symbol", text="Function / Method Symbol")
        self.tree_zombies.heading("File Location", text="File Location")
        self.tree_zombies.heading("Primary Reason", text="Primary Heuristic Evidence")

        self.tree_zombies.column("Score", width=90, anchor="center")
        self.tree_zombies.column("Confidence", width=110, anchor="center")
        self.tree_zombies.column("Symbol", width=340)
        self.tree_zombies.column("File Location", width=300)
        self.tree_zombies.column("Primary Reason", width=360)

        # Tags for colored text
        self.tree_zombies.tag_configure("high", foreground=ROSE)
        self.tree_zombies.tag_configure("medium", foreground=AMBER)
        self.tree_zombies.tag_configure("low", foreground=CYAN)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree_zombies.yview)
        self.tree_zombies.configure(yscrollcommand=scrollbar.set)
        self.tree_zombies.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.tree_zombies.bind("<<TreeviewSelect>>", self._on_zombie_select)
        self.tree_zombies.bind("<Double-1>", lambda e: self._jump_selected_zombie_to_vscode())

        # Inspector Panel
        inspector = ttk.Frame(tab, style="Panel.TFrame", padding=12)
        inspector.pack(fill="x", pady=(10, 0))

        insp_header = ttk.Frame(inspector, style="Panel.TFrame")
        insp_header.pack(fill="x", pady=(0, 4))
        ttk.Label(insp_header, text="Detailed Explanation & Remediation Guidance (Click row to inspect):", font=("Segoe UI", 10, "bold"), foreground=CYAN, background=BG_PANEL).pack(side="left")

        btn_copy = ttk.Button(insp_header, text="📋 Copy Details", style="Secondary.TButton", command=self._copy_zombie_detail)
        btn_copy.pack(side="right", padx=(4, 0))
        btn_vs = ttk.Button(insp_header, text="💻 Jump to Code", style="Primary.TButton", command=self._jump_selected_zombie_to_vscode)
        btn_vs.pack(side="right", padx=(4, 0))

        self.txt_zombie_detail = tk.Text(inspector, bg=BG_CARD, fg=TEXT_MAIN, height=5, relief="flat", font=("Segoe UI", 10), wrap="word", padx=8, pady=8)
        self.txt_zombie_detail.pack(fill="x", pady=(4, 0))
        self.txt_zombie_detail.insert("1.0", "Click any candidate above to inspect its full evidence factors, score breakdown, and deletion safety recommendations.")
        self.txt_zombie_detail.config(state="disabled")

    # ---------------- TAB 3: QUALITY ----------------
    def _build_quality_tab(self):
        tab = ttk.Frame(self.notebook, padding=16)
        self.notebook.add(tab, text="🛡️ Code Quality")

        info_frame = ttk.Frame(tab, style="Panel.TFrame", padding=10)
        info_frame.pack(fill="x", pady=(0, 8))
        ttk.Label(info_frame, text="Static Code Quality & Standards (CQ001 – CQ008):", font=("Segoe UI", 11, "bold"), foreground=CYAN, background=BG_PANEL).pack(anchor="w")
        ttk.Label(info_frame, text="Evaluates cyclomatic complexity (limit: 10), nesting depth (limit: 4), parameter count (limit: 5), function length (limit: 50 lines), unused imports, and hardcoded plaintext credentials.", style="Muted.TLabel", wraplength=1100).pack(anchor="w")

        # Filter bar
        filter_bar = ttk.Frame(tab, style="Panel.TFrame", padding=8)
        filter_bar.pack(fill="x", pady=(0, 8))
        ttk.Label(filter_bar, text="🔍 Filter:", style="Panel.TLabel", font=("Segoe UI", 9, "bold")).pack(side="left", padx=(4, 6))

        entry_q = tk.Entry(filter_bar, textvariable=self.var_quality_search, bg=BG_CARD, fg="#fff", insertbackground="#fff", relief="flat", font=("Segoe UI", 9), width=32)
        entry_q.pack(side="left", padx=(0, 12), ipady=3)
        self.var_quality_search.trace_add("write", lambda *args: self._filter_quality_tree())

        ttk.Label(filter_bar, text="Severity:", style="Muted.TLabel").pack(side="left", padx=(0, 6))
        for opt in ("ALL", "HIGH", "MEDIUM", "LOW"):
            rb = tk.Radiobutton(filter_bar, text=opt, variable=self.var_quality_sev, value=opt,
                                command=self._filter_quality_tree, bg=BG_PANEL, fg=TEXT_MAIN,
                                selectcolor=BG_CARD, activebackground=BG_PANEL, activeforeground=ROSE,
                                font=("Segoe UI", 8, "bold"))
            rb.pack(side="left", padx=2)

        lbl_hint = ttk.Label(filter_bar, text="💡 Double-click any row to jump to code in VS Code", style="Muted.TLabel")
        lbl_hint.pack(side="right", padx=10)

        table_frame = ttk.Frame(tab)
        table_frame.pack(fill="both", expand=True)

        cols = ("Severity", "Rule", "File & Line", "Message")
        self.tree_quality = ttk.Treeview(table_frame, columns=cols, show="headings", height=10)
        self.tree_quality.heading("Severity", text="Severity")
        self.tree_quality.heading("Rule", text="Rule ID")
        self.tree_quality.heading("File & Line", text="File & Line")
        self.tree_quality.heading("Message", text="Defect Description")

        self.tree_quality.column("Severity", width=100, anchor="center")
        self.tree_quality.column("Rule", width=90, anchor="center")
        self.tree_quality.column("File & Line", width=260)
        self.tree_quality.column("Message", width=650)

        # Tags for colored text
        self.tree_quality.tag_configure("high", foreground=ROSE)
        self.tree_quality.tag_configure("medium", foreground=AMBER)
        self.tree_quality.tag_configure("low", foreground=TEXT_MAIN)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree_quality.yview)
        self.tree_quality.configure(yscrollcommand=scrollbar.set)
        self.tree_quality.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.tree_quality.bind("<<TreeviewSelect>>", self._on_quality_select)
        self.tree_quality.bind("<Double-1>", lambda e: self._jump_selected_quality_to_vscode())

        # Inspector Panel
        inspector = ttk.Frame(tab, style="Panel.TFrame", padding=12)
        inspector.pack(fill="x", pady=(10, 0))

        insp_header = ttk.Frame(inspector, style="Panel.TFrame")
        insp_header.pack(fill="x", pady=(0, 4))
        ttk.Label(insp_header, text="Defect Description & Recommended Refactoring Fix (Click row to inspect):", font=("Segoe UI", 10, "bold"), foreground=CYAN, background=BG_PANEL).pack(side="left")

        btn_copy = ttk.Button(insp_header, text="📋 Copy Details", style="Secondary.TButton", command=self._copy_quality_detail)
        btn_copy.pack(side="right", padx=(4, 0))
        btn_vs = ttk.Button(insp_header, text="💻 Jump to Code", style="Primary.TButton", command=self._jump_selected_quality_to_vscode)
        btn_vs.pack(side="right", padx=(4, 0))

        self.txt_quality_detail = tk.Text(inspector, bg=BG_CARD, fg=TEXT_MAIN, height=5, relief="flat", font=("Segoe UI", 10), wrap="word", padx=8, pady=8)
        self.txt_quality_detail.pack(fill="x", pady=(4, 0))
        self.txt_quality_detail.insert("1.0", "Click any defect above to inspect why it triggers a defect and how to resolve it.")
        self.txt_quality_detail.config(state="disabled")

    # ---------------- TAB 4: GRAPH ----------------
    def _build_graph_tab(self):
        tab = ttk.Frame(self.notebook, padding=16)
        self.notebook.add(tab, text="🕸️ Dependency Graph")

        info_frame = ttk.Frame(tab, style="Panel.TFrame", padding=10)
        info_frame.pack(fill="x", pady=(0, 8))
        ttk.Label(info_frame, text="Dependency & Call Graph Architecture:", font=("Segoe UI", 11, "bold"), foreground=CYAN, background=BG_PANEL).pack(anchor="w")
        ttk.Label(info_frame, text="Directed graph connecting callers to callees and files to imported modules. High Fan-In components are critical structural anchors that affect multiple downstream features.", style="Muted.TLabel", wraplength=1100).pack(anchor="w")

        stats_row = ttk.Frame(tab)
        stats_row.pack(fill="x", pady=(0, 8))

        self.lbl_graph_nodes = ttk.Label(stats_row, text="Total Nodes: --", style="Panel.TLabel", padding=10)
        self.lbl_graph_nodes.pack(side="left", fill="x", expand=True, padx=4)
        self.lbl_graph_edges = ttk.Label(stats_row, text="Call Edges: --", style="Panel.TLabel", padding=10)
        self.lbl_graph_edges.pack(side="left", fill="x", expand=True, padx=4)
        self.lbl_graph_imports = ttk.Label(stats_row, text="Import Edges: --", style="Panel.TLabel", padding=10)
        self.lbl_graph_imports.pack(side="left", fill="x", expand=True, padx=4)
        self.lbl_graph_cycles = ttk.Label(stats_row, text="Cycles: 0", style="Panel.TLabel", padding=10)
        self.lbl_graph_cycles.pack(side="left", fill="x", expand=True, padx=4)

        # Filter bar
        filter_bar = ttk.Frame(tab, style="Panel.TFrame", padding=8)
        filter_bar.pack(fill="x", pady=(0, 8))
        ttk.Label(filter_bar, text="🔍 Search Component:", style="Panel.TLabel", font=("Segoe UI", 9, "bold")).pack(side="left", padx=(4, 6))

        entry_g = tk.Entry(filter_bar, textvariable=self.var_graph_search, bg=BG_CARD, fg="#fff", insertbackground="#fff", relief="flat", font=("Segoe UI", 9), width=36)
        entry_g.pack(side="left", padx=(0, 12), ipady=3)
        self.var_graph_search.trace_add("write", lambda *args: self._filter_graph_tree())

        lbl_hint = ttk.Label(filter_bar, text="💡 Double-click any row to jump to symbol in VS Code", style="Muted.TLabel")
        lbl_hint.pack(side="right", padx=10)

        table_frame = ttk.Frame(tab)
        table_frame.pack(fill="both", expand=True)

        cols = ("Symbol", "Fan-In", "Fan-Out", "Description")
        self.tree_graph = ttk.Treeview(table_frame, columns=cols, show="headings")
        self.tree_graph.heading("Symbol", text="Component Symbol")
        self.tree_graph.heading("Fan-In", text="Fan-In (Dependents)")
        self.tree_graph.heading("Fan-Out", text="Fan-Out (Dependencies)")
        self.tree_graph.heading("Description", text="Architectural Role Description")

        self.tree_graph.column("Symbol", width=420)
        self.tree_graph.column("Fan-In", width=140, anchor="center")
        self.tree_graph.column("Fan-Out", width=140, anchor="center")
        self.tree_graph.column("Description", width=450)

        self.tree_graph.tag_configure("hub", foreground=AMBER)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree_graph.yview)
        self.tree_graph.configure(yscrollcommand=scrollbar.set)
        self.tree_graph.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.tree_graph.bind("<Double-1>", lambda e: self._jump_selected_graph_to_vscode())

    # ---------------- TAB 5: GIT ----------------
    def _build_git_tab(self):
        tab = ttk.Frame(self.notebook, padding=16)
        self.notebook.add(tab, text="📜 Git Analysis")

        self.lbl_git_notice = ttk.Label(tab, text="Git Status: Checking...", font=("Segoe UI", 11, "bold"), foreground=CYAN, background=BG_PANEL, padding=12)
        self.lbl_git_notice.pack(fill="x", pady=(0, 10))

        table_frame = ttk.Frame(tab)
        table_frame.pack(fill="both", expand=True)

        cols = ("Commit", "Author", "Churn", "Date", "Message")
        self.tree_git = ttk.Treeview(table_frame, columns=cols, show="headings")
        self.tree_git.heading("Commit", text="Commit Hash")
        self.tree_git.heading("Author", text="Author")
        self.tree_git.heading("Churn", text="Code Churn")
        self.tree_git.heading("Date", text="Timestamp")
        self.tree_git.heading("Message", text="Commit Message")

        self.tree_git.column("Commit", width=120, anchor="center")
        self.tree_git.column("Author", width=160)
        self.tree_git.column("Churn", width=120, anchor="center")
        self.tree_git.column("Date", width=160, anchor="center")
        self.tree_git.column("Message", width=550)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree_git.yview)
        self.tree_git.configure(yscrollcommand=scrollbar.set)
        self.tree_git.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    # ---------------- TAB 6: IMPACT ----------------
    def _build_impact_tab(self):
        tab = ttk.Frame(self.notebook, padding=16)
        self.notebook.add(tab, text="💥 Change Impact")

        info_frame = ttk.Frame(tab, style="Panel.TFrame", padding=10)
        info_frame.pack(fill="x", pady=(0, 10))
        ttk.Label(info_frame, text="HEAD Commit Blast Radius & Change Impact:", font=("Segoe UI", 11, "bold"), foreground=CYAN, background=BG_PANEL).pack(anchor="w")
        self.lbl_impact_summary = ttk.Label(info_frame, text="Calculates ripple effect of changes by tracing modified code lines to AST symbols and traversing upstream callers.", style="Muted.TLabel", wraplength=1100)
        self.lbl_impact_summary.pack(anchor="w")

        table_frame = ttk.Frame(tab)
        table_frame.pack(fill="both", expand=True)

        cols = ("Type", "Component", "Depth", "Fan-In", "Dependency Ripple Chain")
        self.tree_impact = ttk.Treeview(table_frame, columns=cols, show="headings")
        self.tree_impact.heading("Type", text="Impact Type")
        self.tree_impact.heading("Component", text="Affected Component")
        self.tree_impact.heading("Depth", text="Graph Depth")
        self.tree_impact.heading("Fan-In", text="Fan-In")
        self.tree_impact.heading("Dependency Ripple Chain", text="Why Affected (Call Path)")

        self.tree_impact.column("Type", width=120, anchor="center")
        self.tree_impact.column("Component", width=340)
        self.tree_impact.column("Depth", width=100, anchor="center")
        self.tree_impact.column("Fan-In", width=100, anchor="center")
        self.tree_impact.column("Dependency Ripple Chain", width=460)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree_impact.yview)
        self.tree_impact.configure(yscrollcommand=scrollbar.set)
        self.tree_impact.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    # ---------------- TAB 7: RISK ----------------
    def _build_risk_tab(self):
        tab = ttk.Frame(self.notebook, padding=16)
        self.notebook.add(tab, text="⚡ Commit Risk (ML)")

        info_frame = ttk.Frame(tab, style="Panel.TFrame", padding=10)
        info_frame.pack(fill="x", pady=(0, 10))
        ttk.Label(info_frame, text="Predictive Commit Risk Engine & Local Random Forest (No-LLM):", font=("Segoe UI", 11, "bold"), foreground=CYAN, background=BG_PANEL).pack(anchor="w")
        ttk.Label(info_frame, text="Blends change impact blast radius (35%), ML defect likelihood (25%), code churn (20%), author tenure (10%), and complexity (10%).", style="Muted.TLabel", wraplength=1100).pack(anchor="w")

        table_frame = ttk.Frame(tab)
        table_frame.pack(fill="both", expand=True)

        cols = ("Commit", "Author", "Score", "Tier", "ML Defect %", "Blast Radius", "Factors")
        self.tree_risk = ttk.Treeview(table_frame, columns=cols, show="headings", height=10)
        self.tree_risk.heading("Commit", text="Commit Hash & Message")
        self.tree_risk.heading("Author", text="Author")
        self.tree_risk.heading("Score", text="Risk Score")
        self.tree_risk.heading("Tier", text="Risk Tier")
        self.tree_risk.heading("ML Defect %", text="Defect Likelihood")
        self.tree_risk.heading("Blast Radius", text="Blast Radius")
        self.tree_risk.heading("Factors", text="Top Contributing Risk Factors")

        self.tree_risk.column("Commit", width=280)
        self.tree_risk.column("Author", width=140)
        self.tree_risk.column("Score", width=90, anchor="center")
        self.tree_risk.column("Tier", width=100, anchor="center")
        self.tree_risk.column("ML Defect %", width=120, anchor="center")
        self.tree_risk.column("Blast Radius", width=100, anchor="center")
        self.tree_risk.column("Factors", width=340)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree_risk.yview)
        self.tree_risk.configure(yscrollcommand=scrollbar.set)
        self.tree_risk.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.tree_risk.bind("<<TreeviewSelect>>", self._on_risk_select)

        inspector = ttk.Frame(tab, style="Panel.TFrame", padding=12)
        inspector.pack(fill="x", pady=(10, 0))
        ttk.Label(inspector, text="Commit Risk Description & Review Recommendations:", font=("Segoe UI", 10, "bold"), foreground=CYAN, background=BG_PANEL).pack(anchor="w")
        self.txt_risk_detail = tk.Text(inspector, bg=BG_CARD, fg=TEXT_MAIN, height=5, relief="flat", font=("Segoe UI", 10), wrap="word", padx=8, pady=8)
        self.txt_risk_detail.pack(fill="x", pady=(4, 0))
        self.txt_risk_detail.insert("1.0", "Click any commit to view full defect probability analysis, blast radius components, and review recommendations.")
        self.txt_risk_detail.config(state="disabled")

    # ---------------- TAB 8: LANGUAGES ----------------
    def _build_languages_tab(self):
        tab = ttk.Frame(self.notebook, padding=16)
        self.notebook.add(tab, text="🌐 Languages & Files")

        table_frame = ttk.Frame(tab)
        table_frame.pack(fill="both", expand=True)

        cols = ("Language", "Files", "Percentage", "Parser Status", "Description")
        self.tree_langs = ttk.Treeview(table_frame, columns=cols, show="headings")
        self.tree_langs.heading("Language", text="Programming Language / Format")
        self.tree_langs.heading("Files", text="Files Scanned")
        self.tree_langs.heading("Percentage", text="Share")
        self.tree_langs.heading("Parser Status", text="Parser Capability")
        self.tree_langs.heading("Description", text="Category & Role")

        self.tree_langs.column("Language", width=180)
        self.tree_langs.column("Files", width=100, anchor="center")
        self.tree_langs.column("Percentage", width=100, anchor="center")
        self.tree_langs.column("Parser Status", width=180, anchor="center")
        self.tree_langs.column("Description", width=480)

        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree_langs.yview)
        self.tree_langs.configure(yscrollcommand=scrollbar.set)
        self.tree_langs.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    # ---------------- ANALYSIS EXECUTION ----------------
    def _start_analysis_thread(self):
        if self.is_analyzing:
            return
        path_str = self.current_repo_path.get().strip()
        target = Path(path_str).resolve()
        if not target.exists() or not target.is_dir():
            messagebox.showerror("Invalid Path", f"Target folder does not exist or is not a directory:\n{target}")
            return

        self.is_analyzing = True
        self._cancel_requested = False
        self.btn_run.config(state="disabled")
        self.btn_cancel.config(state="normal")
        self.stage_progress.set(0.0)

        t = threading.Thread(target=self._run_orchestrator, args=(target,), daemon=True)
        t.start()

    def _run_orchestrator(self, target: Path):
        def progress_callback(stage: str, pct: float, msg: str):
            self.root.after(0, lambda: self._update_progress_ui(stage, pct, msg))

        def cancel_check() -> bool:
            return self._cancel_requested

        try:
            orchestrator = AnalysisOrchestrator()
            result = orchestrator.analyze(
                target_path=target,
                progress_callback=progress_callback,
                cancel_check=cancel_check
            )
            self.root.after(0, lambda: self._render_analysis_success(result))
        except AnalysisCancelledException:
            self.root.after(0, self._render_analysis_cancelled)
        except Exception as e:
            self.root.after(0, lambda: self._render_analysis_failed(str(e)))

    def _update_progress_ui(self, stage: str, pct: float, msg: str):
        self.stage_progress.set(pct * 100.0)
        self.status_text.set(f"[{stage}] {msg}")

    def _render_analysis_cancelled(self):
        self.is_analyzing = False
        self.btn_run.config(state="normal")
        self.btn_cancel.config(state="disabled")
        self.status_text.set("Analysis was cancelled by user.")

    def _render_analysis_failed(self, err_msg: str):
        self.is_analyzing = False
        self.btn_run.config(state="normal")
        self.btn_cancel.config(state="disabled")
        self.status_text.set(f"Analysis failed: {err_msg}")
        messagebox.showerror("Analysis Error", f"Encountered an error while analyzing:\n{err_msg}")

    def _render_analysis_success(self, result: ComprehensiveAnalysisResult):
        self.is_analyzing = False
        self.btn_run.config(state="normal")
        self.btn_cancel.config(state="disabled")
        self.current_result = result
        self.stage_progress.set(100.0)

        # 1. Overview
        self.lbl_health.config(text=f"{result.health_score} / 100")
        self.lbl_files.config(text=f"{len(result.scan.files)} Files")
        self.lbl_lines.config(text=f"{result.scan.repository.total_lines:,} lines ({result.scan.stats.size_total / 1024:.1f} KB)")
        self.lbl_zombies_overview.config(text=f"{result.zombies.potential_zombies_count} Candidates")
        self.lbl_zombies_sub.config(text=f"{result.zombies.high_confidence_count} high confidence")
        self.lbl_quality_overview.config(text=f"{result.quality.total_issues} Issues")
        self.lbl_quality_sub.config(text=f"{result.quality.high_severity_count} high severity")

        # Executive Description
        limitations_text = ""
        if result.limitations:
            limitations_text = "\n\nLIMITATIONS & SKIPPED MODULES:\n" + "\n".join(f"  • {lim}" for lim in result.limitations)

        full_desc = f"""PROJECT OVERVIEW & EXECUTIVE ARCHITECTURAL SUMMARY:
• Target Directory: {result.target_path}
• Project Name: {result.project_name}
• Overall Architecture Health Score: {result.health_score}/100 ({'Excellent' if result.health_score >= 90 else 'Moderate' if result.health_score >= 75 else 'Requires Maintenance'})
• Analysis Execution Time: {result.duration_seconds:.3f} seconds

EXECUTIVE INSIGHTS:
{result.executive_summary}
{limitations_text}
"""
        self.txt_overview_desc.config(state="normal")
        self.txt_overview_desc.delete("1.0", "end")
        self.txt_overview_desc.insert("1.0", full_desc)
        self.txt_overview_desc.config(state="disabled")

        # 2. Zombies Tree
        self._raw_zombies = result.zombies.candidates
        self._filter_zombies_tree()

        # 3. Quality Tree
        self._raw_quality = result.quality.issues
        self._filter_quality_tree()

        # 4. Graph Tree
        self.lbl_graph_nodes.config(text=f"Total Nodes: {result.graph_summary.total_nodes}")
        self.lbl_graph_edges.config(text=f"Call Edges: {result.graph_summary.call_edges_count}")
        self.lbl_graph_imports.config(text=f"Import Edges: {result.graph_summary.import_edges_count}")
        self.lbl_graph_cycles.config(text=f"Cycles: {result.graph_summary.cyclic_dependencies_count}")
        self._raw_graph = result.top_fan_in_nodes
        self._filter_graph_tree()

        # 5. Git Tree
        self.tree_git.delete(*self.tree_git.get_children())
        if result.is_git and result.git_state:
            self.lbl_git_notice.config(text=f"Git Active: Branch '{result.git_state.branch or 'HEAD'}' ({len(result.git_state.commits)} commits analyzed)", foreground=EMERALD)
            for c in result.git_state.commits:
                date_str = time.strftime("%Y-%m-%d %H:%M", time.gmtime(c.timestamp))
                self.tree_git.insert("", "end", values=(
                    c.hash[:8],
                    c.author_name,
                    f"+{c.lines_added}/-{c.lines_deleted}",
                    date_str,
                    c.message[:70]
                ))
        else:
            self.lbl_git_notice.config(text=f"Git Status: {result.git_status_message}", foreground=AMBER)

        # 6. Change Impact Tree
        self.tree_impact.delete(*self.tree_impact.get_children())
        if result.head_impact:
            imp = result.head_impact
            self.lbl_impact_summary.config(
                text=f"HEAD Commit ({imp.commit_hash[:8]}): Modified {imp.symbols_changed_count} symbols. "
                     f"Directly Affected: {imp.directly_affected_count} | Indirectly Affected: {imp.indirectly_affected_count} | "
                     f"Total Blast Radius: {imp.impact_radius} components."
            )
            all_affected = [(aff, "Direct") for aff in imp.directly_affected] + [(aff, "Indirect") for aff in imp.indirectly_affected]
            for aff, imp_type in all_affected:
                path_str = " -> ".join(aff.dependency_path) if aff.dependency_path else "Direct dependency"
                self.tree_impact.insert("", "end", values=(
                    imp_type,
                    aff.symbol,
                    aff.depth,
                    aff.fan_in,
                    path_str
                ))
        else:
            self.lbl_impact_summary.config(text=result.git_status_message)

        # 7. Risk Tree
        self.tree_risk.delete(*self.tree_risk.get_children())
        if result.commit_risk and result.commit_risk.commits:
            for rep in result.commit_risk.commits:
                factors_str = ", ".join(f.name for f in rep.top_risk_factors) if rep.top_risk_factors else "Normal churn"
                prob_str = f"{(rep.ml_defect_probability * 100):.1f}%" if rep.ml_defect_probability is not None else "N/A"
                self.tree_risk.insert("", "end", values=(
                    f"{rep.commit_hash[:8]} — {rep.commit_message[:35]}",
                    rep.author,
                    f"{rep.risk_score:.1f}",
                    rep.risk_tier.value,
                    prob_str,
                    f"{rep.blast_radius_metrics.get('impact_radius', 0)}",
                    factors_str
                ))

        # 8. Languages Tree
        self.tree_langs.delete(*self.tree_langs.get_children())
        total_f = max(1, len(result.scan.files))
        for lang, count in sorted(result.scan.repository.languages.items(), key=lambda x: x[1], reverse=True):
            pct = (count / total_f) * 100.0
            status = "AST Parsed" if lang in ("Python", "TypeScript", "JavaScript") else "Scanned & Categorized"
            desc = "UI templates" if lang in ("Astro", "Vue", "Svelte") else "Application source" if lang in ("Python", "TypeScript", "JavaScript") else "Configuration/Asset"
            self.tree_langs.insert("", "end", values=(lang, count, f"{pct:.1f}%", status, desc))

        self.status_text.set(f"Completed dynamic analysis of '{result.project_name}' in {result.duration_seconds:.2f}s.")

    # ---------------- INSPECTOR CALLBACKS ----------------
    def _on_zombie_select(self, event):
        selected = self.tree_zombies.selection()
        if not selected or not self.current_result:
            return
        vals = self.tree_zombies.item(selected[0], "values")
        sym_name = vals[2]
        cand = next((c for c in self.current_result.zombies.candidates if c.symbol == sym_name), None)
        if not cand:
            return

        expl = Explainer.explain_zombie(cand)
        detail_msg = f"""WHAT WAS DETECTED:
{expl.what_detected}

WHERE DETECTED:
{expl.where_detected}

WHY DETECTED:
{expl.why_detected}

EVIDENCE FACTORS:
""" + "\n".join(f"  • {e}" for e in expl.evidence_breakdown) + f"""

WHAT IT MEANS:
{expl.what_it_means}

RECOMMENDED ACTION:
{expl.recommended_action}
"""
        self.txt_zombie_detail.config(state="normal")
        self.txt_zombie_detail.delete("1.0", "end")
        self.txt_zombie_detail.insert("1.0", detail_msg)
        self.txt_zombie_detail.config(state="disabled")

    def _on_quality_select(self, event):
        selected = self.tree_quality.selection()
        if not selected or not self.current_result:
            return
        vals = self.tree_quality.item(selected[0], "values")
        rule_id, loc, msg = vals[1], vals[2], vals[3]
        file_path = loc.split(":")[0]

        iss = next((i for i in self.current_result.quality.issues if i.rule_id == rule_id and i.file == file_path), None)
        if not iss:
            return

        expl = Explainer.explain_quality_issue(iss)
        detail = f"""DEFECT: {expl.title}
SEVERITY: {expl.severity_or_confidence} | LOCATION: {expl.where_detected}

WHAT WAS DETECTED:
{expl.what_detected}

WHY THIS IS A PROBLEM:
{expl.what_it_means}

HOW TO FIX / RECOMMENDED ACTION:
{expl.recommended_action}

TECHNICAL DETAILS:
{expl.technical_details}
"""
        self.txt_quality_detail.config(state="normal")
        self.txt_quality_detail.delete("1.0", "end")
        self.txt_quality_detail.insert("1.0", detail)
        self.txt_quality_detail.config(state="disabled")

    def _on_risk_select(self, event):
        selected = self.tree_risk.selection()
        if not selected or not self.current_result or not self.current_result.commit_risk:
            return
        vals = self.tree_risk.item(selected[0], "values")
        commit_prefix = vals[0].split()[0]
        rep = next((c for c in self.current_result.commit_risk.commits if c.commit_hash.startswith(commit_prefix)), None)
        if not rep:
            return

        expl = Explainer.explain_commit_risk(rep)
        detail = f"""COMMIT: {rep.commit_hash} by {rep.author}
MESSAGE: {rep.commit_message}
RISK TIER: {expl.severity_or_confidence} ({rep.risk_score:.1f}/100)

WHY CONSIDERED RISKY:
{expl.why_detected}

CONTRIBUTING RISK FACTORS:
""" + "\n".join(f"  • {e}" for e in expl.evidence_breakdown) + f"""

WHAT IT MEANS:
{expl.what_it_means}

REVIEW RECOMMENDATIONS:
{expl.recommended_action}
"""
        self.txt_risk_detail.config(state="normal")
        self.txt_risk_detail.delete("1.0", "end")
        self.txt_risk_detail.insert("1.0", detail)
        self.txt_risk_detail.config(state="disabled")

    # ---------------- REAL-TIME FILTERING & JUMP ACTIONS ----------------
    def _filter_zombies_tree(self):
        if not hasattr(self, "tree_zombies"):
            return
        self.tree_zombies.delete(*self.tree_zombies.get_children())
        query = self.var_zombie_search.get().strip().lower()
        conf_filter = self.var_zombie_conf.get()

        for c in self._raw_zombies:
            conf_str = c.confidence.value
            if conf_filter != "ALL" and conf_str != conf_filter:
                continue
            if query:
                sym_match = query in c.symbol.lower()
                file_match = query in c.file.lower()
                reason_match = any(query in r.lower() for r in c.reasons)
                if not (sym_match or file_match or reason_match):
                    continue

            tag = "high" if conf_str == "HIGH" else "medium" if conf_str == "MEDIUM" else "low"
            primary_reason = c.reasons[0] if c.reasons else "No direct callers in dependency graph"
            self.tree_zombies.insert("", "end", values=(
                f"{c.score:.1f}",
                conf_str,
                c.symbol,
                c.file,
                primary_reason
            ), tags=(tag,))

    def _filter_quality_tree(self):
        if not hasattr(self, "tree_quality"):
            return
        self.tree_quality.delete(*self.tree_quality.get_children())
        query = self.var_quality_search.get().strip().lower()
        sev_filter = self.var_quality_sev.get()

        for iss in self._raw_quality:
            sev_str = iss.severity.value
            if sev_filter != "ALL" and sev_str != sev_filter:
                continue
            if query:
                rule_match = query in iss.rule_id.lower()
                file_match = query in iss.file.lower()
                msg_match = query in iss.message.lower()
                if not (rule_match or file_match or msg_match):
                    continue

            tag = "high" if sev_str == "HIGH" else "medium" if sev_str == "MEDIUM" else "low"
            self.tree_quality.insert("", "end", values=(
                sev_str,
                iss.rule_id,
                f"{iss.file}:{iss.line}",
                iss.message
            ), tags=(tag,))

    def _filter_graph_tree(self):
        if not hasattr(self, "tree_graph"):
            return
        self.tree_graph.delete(*self.tree_graph.get_children())
        query = self.var_graph_search.get().strip().lower()

        for item in self._raw_graph:
            sym = item["symbol"]
            if query and query not in sym.lower():
                continue
            fan_in = item["fan_in"]
            role = f"Central hub invoked by {fan_in} dependent components." if fan_in >= 3 else "Standard module component."
            tag = "hub" if fan_in >= 3 else ""
            self.tree_graph.insert("", "end", values=(sym, fan_in, item["fan_out"], role), tags=(tag,))

    def _jump_file_line_to_vscode(self, file_path: str, line: int = 1):
        try:
            target = Path(file_path)
            if not target.is_absolute():
                base = Path(self.current_repo_path.get().strip() or ".").resolve()
                target = base / file_path
            resolved = target.resolve()
            webbrowser.open(f"vscode://file/{resolved}:{line}")
        except Exception as e:
            print(f"[VS Code Jump Error] {e}", file=sys.stderr)

    def _jump_selected_zombie_to_vscode(self):
        selected = self.tree_zombies.selection()
        if not selected or not self.current_result:
            return
        vals = self.tree_zombies.item(selected[0], "values")
        sym_name = vals[2]
        cand = next((c for c in self.current_result.zombies.candidates if c.symbol == sym_name), None)
        if cand:
            self._jump_file_line_to_vscode(cand.file, cand.line_number or 1)

    def _copy_zombie_detail(self):
        txt = self.txt_zombie_detail.get("1.0", "end-1c").strip()
        if txt:
            self.root.clipboard_clear()
            self.root.clipboard_append(txt)
            self.status_text.set("Copied zombie inspection details to clipboard.")

    def _jump_selected_quality_to_vscode(self):
        selected = self.tree_quality.selection()
        if not selected or not self.current_result:
            return
        vals = self.tree_quality.item(selected[0], "values")
        loc = vals[2]
        parts = loc.split(":")
        file_path = parts[0]
        line = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 1
        self._jump_file_line_to_vscode(file_path, line)

    def _copy_quality_detail(self):
        txt = self.txt_quality_detail.get("1.0", "end-1c").strip()
        if txt:
            self.root.clipboard_clear()
            self.root.clipboard_append(txt)
            self.status_text.set("Copied quality defect details to clipboard.")

    def _jump_selected_graph_to_vscode(self):
        selected = self.tree_graph.selection()
        if not selected or not self.current_result:
            return
        vals = self.tree_graph.item(selected[0], "values")
        sym_name = vals[0]
        if self.current_result.code_index and sym_name in self.current_result.code_index.symbols:
            s = self.current_result.code_index.symbols[sym_name]
            self._jump_file_line_to_vscode(s.file_path, s.line_number or 1)
        else:
            self._open_in_vscode()

    def _export_html_report(self):
        if not self.current_result:
            messagebox.showinfo("No Analysis Data", "Please analyze a repository before exporting a report.")
            return

        default_filename = f"CodeIntel_Report_{self.current_result.project_name}.html"
        save_path = filedialog.asksaveasfilename(
            defaultextension=".html",
            filetypes=[("HTML Report", "*.html"), ("All Files", "*.*")],
            initialfile=default_filename,
            title="Save CodeIntel Analysis Report"
        )
        if save_path:
            try:
                out = ReportGenerator.export_html_report(self.current_result, save_path)
                messagebox.showinfo("Report Exported", f"Detailed analysis report saved successfully to:\n{out}")
            except Exception as e:
                messagebox.showerror("Export Failed", f"Failed to export report: {e}")

    def _open_web_browser(self):
        target = self.current_repo_path.get().strip()
        from codeintel.web.app import run_server
        port = 8000
        url = f"http://127.0.0.1:{port}"

        def start_srv():
            try:
                run_server(target, port=port)
            except Exception:
                pass

        threading.Thread(target=start_srv, daemon=True).start()
        time.sleep(1.0)
        webbrowser.open_new_tab(url)

    def _open_in_vscode(self):
        target = self.current_repo_path.get().strip() or "."
        resolved = Path(target).resolve()
        webbrowser.open(f"vscode://file/{resolved}")

    def _launch_terminal_tui(self):
        import subprocess
        target = self.current_repo_path.get().strip() or "."
        cmd = [sys.executable, "-m", "codeintel.main", "tui", target]
        if sys.platform == "win32":
            subprocess.Popen(["cmd.exe", "/c", "start"] + cmd, shell=True)
        else:
            subprocess.Popen(cmd)



def main(target_path: str | None = None):
    initial = target_path if target_path else (sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else ".")
    root = tk.Tk()
    app = CodeIntelDesktopApp(root, initial_path=initial)
    root.after(250, app._start_analysis_thread)
    root.mainloop()


if __name__ == "__main__":
    main()

