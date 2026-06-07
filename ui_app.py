import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
import matplotlib
import queue
import threading
import numpy as np
import time
import os
from datetime import datetime
from collections import deque
from sensor_manager import SensorManager
from step_detector import StepDetector
from simulator import StepSimulator
from data_recorder import DataRecorder
from bt_auto import AutoConnector, scan_ble_devices

matplotlib.use('TkAgg')
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

MAX_GRAPH_POINTS = 150
GRAPH_INTERVAL = 0.05

class StepCounterApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Step Counter - BWT901")
        self.geometry("1280x800")
        self.minsize(1024, 700)

        self.sensor_mgr = SensorManager(on_data=self._on_sensor_data)
        self.detector = StepDetector(fs=50, debug_callback=lambda msg: self._show_debug(msg))
        self.recording = False
        self.calibrating = False
        self._cal_start_time = 0.0
        self._log_counter = 0

        self._times = {'left': deque(maxlen=MAX_GRAPH_POINTS), 'right': deque(maxlen=MAX_GRAPH_POINTS)}
        self._mags = {'left': deque(maxlen=MAX_GRAPH_POINTS), 'right': deque(maxlen=MAX_GRAPH_POINTS)}
        self._last = {'left': None, 'right': None}
        self._last_gyro = {'left': None, 'right': None}
        self._session_start = 0.0
        self.simulator = StepSimulator(on_data=self._on_sensor_data)
        self.simulating = False
        self.recorder = DataRecorder()
        self.auto_connector = None
        self._data_queue = queue.Queue(maxsize=5000)

        self._build_ui()
        self._scan_ports()
        self._tick()

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        header = ctk.CTkLabel(
            self, text="Step Counter - BWT901",
            font=ctk.CTkFont(size=28, weight="bold")
        )
        header.grid(row=0, column=0, pady=(15, 5))

        main = ctk.CTkFrame(self)
        main.grid(row=1, column=0, sticky="nsew", padx=15, pady=10)
        main.grid_columnconfigure(0, weight=2)
        main.grid_columnconfigure(1, weight=3)

        left_panel = ctk.CTkFrame(main)
        left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        left_panel.grid_rowconfigure(4, weight=1)

        right_panel = ctk.CTkFrame(main)
        right_panel.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        right_panel.grid_rowconfigure(1, weight=1)

        self._build_connection_panel(left_panel)
        self._build_display_panel(left_panel)
        self._build_chart_panel(right_panel)

    def _build_connection_panel(self, parent):
        frame = ctk.CTkFrame(parent)
        frame.pack(fill="x", padx=10, pady=8)
        ctk.CTkLabel(frame, text="Connection",
                      font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w")

        ports_frame = ctk.CTkFrame(frame)
        ports_frame.pack(fill="x", pady=5)

        ctk.CTkLabel(ports_frame, text="Left:").grid(row=0, column=0, padx=5, pady=3, sticky="w")
        self.left_port_var = ctk.StringVar()
        self.left_combo = ctk.CTkComboBox(ports_frame, variable=self.left_port_var, width=160)
        self.left_combo.grid(row=0, column=1, padx=5, pady=3)
        self.left_baud_var = ctk.StringVar(value="115200")
        self.left_baud = ctk.CTkComboBox(ports_frame, variable=self.left_baud_var,
                                          values=["9600","115200","230400"], width=80)
        self.left_baud.grid(row=0, column=2, padx=2, pady=3)
        self.left_connect_btn = ctk.CTkButton(
            ports_frame, text="Connect", width=80,
            command=lambda: self._toggle_sensor('left')
        )
        self.left_connect_btn.grid(row=0, column=3, padx=5, pady=3)
        self.left_status = ctk.CTkLabel(ports_frame, text="● Disconnected", text_color="gray")
        self.left_status.grid(row=0, column=4, padx=5, pady=3)

        ctk.CTkLabel(ports_frame, text="Right:").grid(row=1, column=0, padx=5, pady=3, sticky="w")
        self.right_port_var = ctk.StringVar()
        self.right_combo = ctk.CTkComboBox(ports_frame, variable=self.right_port_var, width=160)
        self.right_combo.grid(row=1, column=1, padx=5, pady=3)
        self.right_baud_var = ctk.StringVar(value="115200")
        self.right_baud = ctk.CTkComboBox(ports_frame, variable=self.right_baud_var,
                                           values=["9600","115200","230400"], width=80)
        self.right_baud.grid(row=1, column=2, padx=2, pady=3)
        self.right_connect_btn = ctk.CTkButton(
            ports_frame, text="Connect", width=80,
            command=lambda: self._toggle_sensor('right')
        )
        self.right_connect_btn.grid(row=1, column=3, padx=5, pady=3)
        self.right_status = ctk.CTkLabel(ports_frame, text="● Disconnected", text_color="gray")
        self.right_status.grid(row=1, column=4, padx=5, pady=3)

        btn_frame = ctk.CTkFrame(frame)
        btn_frame.pack(fill="x", pady=2)
        scan_btn = ctk.CTkButton(btn_frame, text="🔄 Scan Ports", command=self._scan_ports, width=90)
        scan_btn.pack(side="left", padx=2)
        diag_btn = ctk.CTkButton(btn_frame, text="🔍 Diagnose", command=self._diagnose_bt, width=90)
        diag_btn.pack(side="left", padx=2)
        auto_btn = ctk.CTkButton(
            btn_frame, text="🤖 Auto Connect",
            command=self._auto_connect,
            fg_color="#E65100", hover_color="#BF360C",
            width=110
        )
        auto_btn.pack(side="left", padx=2)

        self.sim_btn = ctk.CTkButton(
            frame, text="▶ Simulate Walk",
            command=self._toggle_simulation,
            fg_color="#6A1B9A", hover_color="#4A148C",
            width=120
        )
        self.sim_btn.pack(pady=2, anchor="w")

        self.debug_text = ctk.CTkTextbox(frame, height=100, font=ctk.CTkFont(size=11))
        self.debug_text.pack(fill="x", pady=(8, 0))
        self.debug_text.insert("1.0",
            "=== วิธีใช้ WT901BLE68 ===\n"
            "1. เปิด WT901BLE68 (กดปุ่มค้าง 3 วิจน LED กระพริบ)\n"
            "2. กด 🤖 Auto Connect → รอ 8 วิ (สแกน BLE)\n"
            "3. ถ้าเจอ → เชื่อมต่ออัตโนมัติ\n"
            "4. กด ▶ Start Recording → เริ่มเดิน\n"
            "5. กรอก step smartphone → Update %\n"
            "\n"
            "🔴 ถ้าเชื่อมต่อไม่ได้:\n"
            "- ปิด WT901BLE แล้วเปิดใหม่\n"
            "- ไปที่ การตั้งค่า > บลูทูธ > ลบอุปกรณ์\n"
            "- กด Auto Connect ซ้ำใหม่\n"
        )
        self.debug_text.configure(state="disabled")

    def _build_display_panel(self, parent):
        frame = ctk.CTkFrame(parent)
        frame.pack(fill="both", expand=True, padx=10, pady=8)

        ctk.CTkLabel(frame, text="Step Count",
                      font=ctk.CTkFont(size=16, weight="bold")).pack(anchor="w")

        count_frame = ctk.CTkFrame(frame)
        count_frame.pack(fill="x", pady=10)

        self.step_label = ctk.CTkLabel(
            count_frame, text="0",
            font=ctk.CTkFont(size=64, weight="bold")
        )
        self.step_label.pack()

        self.cal_status_label = ctk.CTkLabel(
            count_frame, text="",
            font=ctk.CTkFont(size=14)
        )
        self.cal_status_label.pack()

        details = ctk.CTkFrame(count_frame)
        details.pack(fill="x", pady=5)
        self.left_step_label = ctk.CTkLabel(
            details, text="Left: 0",
            font=ctk.CTkFont(size=18), text_color="#4FC3F7"
        )
        self.left_step_label.pack(side="left", padx=20)
        self.right_step_label = ctk.CTkLabel(
            details, text="Right: 0",
            font=ctk.CTkFont(size=18), text_color="#FF8A65"
        )
        self.right_step_label.pack(side="right", padx=20)

        compare_frame = ctk.CTkFrame(frame)
        compare_frame.pack(fill="x", pady=10)
        ctk.CTkLabel(compare_frame, text="Smartphone Comparison",
                      font=ctk.CTkFont(size=14, weight="bold")).pack(anchor="w")

        input_frame = ctk.CTkFrame(compare_frame)
        input_frame.pack(fill="x", pady=5)
        ctk.CTkLabel(input_frame, text="Phone steps:").pack(side="left", padx=5)
        self.phone_entry = ctk.CTkEntry(input_frame, width=100)
        self.phone_entry.pack(side="left", padx=5)
        self.phone_entry.insert(0, "0")
        update_btn = ctk.CTkButton(
            input_frame, text="Update %", width=80,
            command=self._update_accuracy
        )
        update_btn.pack(side="left", padx=5)

        self.accuracy_label = ctk.CTkLabel(
            compare_frame, text="Accuracy: -- %",
            font=ctk.CTkFont(size=22, weight="bold")
        )
        self.accuracy_label.pack(pady=8)

        self.accuracy_detail = ctk.CTkLabel(
            compare_frame, text="", font=ctk.CTkFont(size=13)
        )
        self.accuracy_detail.pack()

        ctrl_frame = ctk.CTkFrame(frame)
        ctrl_frame.pack(fill="x", pady=10)
        self.record_btn = ctk.CTkButton(
            ctrl_frame, text="▶ Start Recording",
            command=self._toggle_recording,
            fg_color="#2E7D32", hover_color="#1B5E20",
            height=40, font=ctk.CTkFont(size=14, weight="bold")
        )
        self.record_btn.pack(side="left", padx=5, expand=True)

        self.reset_btn = ctk.CTkButton(
            ctrl_frame, text="⟲ Reset",
            command=self._reset_counts,
            height=40
        )
        self.reset_btn.pack(side="left", padx=5, expand=True)

        ctrl_frame2 = ctk.CTkFrame(frame)
        ctrl_frame2.pack(fill="x", pady=5)
        self.export_csv_btn = ctk.CTkButton(
            ctrl_frame2, text="📄 Export CSV",
            command=lambda: self._export_data('csv'),
            height=35, fg_color="#1565C0"
        )
        self.export_csv_btn.pack(side="left", padx=5, expand=True)
        self.export_xlsx_btn = ctk.CTkButton(
            ctrl_frame2, text="📊 Export Excel",
            command=lambda: self._export_data('xlsx'),
            height=35, fg_color="#2E7D32"
        )
        self.export_xlsx_btn.pack(side="left", padx=5, expand=True)

    def _build_chart_panel(self, parent):
        ctk.CTkLabel(
            parent, text="Real-time Acceleration",
            font=ctk.CTkFont(size=16, weight="bold")
        ).pack(anchor="nw", padx=10, pady=(8, 5))

        self.fig = Figure(figsize=(7, 4), dpi=100, facecolor='#2b2b2b')
        self.ax = self.fig.add_subplot(111)
        self.ax.set_facecolor('#1e1e1e')
        self.ax.set_xlabel('Time from start (s)', color='white')
        self.ax.set_ylabel('Accel Magnitude (m/s²)', color='white')
        self.ax.tick_params(colors='white')
        self.ax.grid(alpha=0.3)

        self.line_left, = self.ax.plot([], [], '#4FC3F7', lw=1.5, label='Left Ankle')
        self.line_right, = self.ax.plot([], [], '#FF8A65', lw=1.5, label='Right Ankle')
        self.ax.legend(loc='upper right', facecolor='#2b2b2b', edgecolor='none', labelcolor='white')

        self.fig.tight_layout()
        self.canvas = FigureCanvasTkAgg(self.fig, parent)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=5)

    def _scan_ports(self):
        ports = self.sensor_mgr.scan_ports()
        port_names = [p.port for p in ports]
        self._show_debug(f"Found {len(ports)} port(s):")
        for p in ports:
            self._show_debug(f"  {p.port} - {p.name}")
        if not port_names:
            port_names = ["No ports found"]
        self.left_combo.configure(values=port_names)
        self.right_combo.configure(values=port_names)
        if port_names and port_names[0] != "No ports found":
            if not self.left_port_var.get() or self.left_port_var.get() not in port_names:
                self.left_port_var.set(port_names[0] if len(port_names) > 0 else "")
            if not self.right_port_var.get() or self.right_port_var.get() not in port_names:
                self.right_port_var.set(port_names[1] if len(port_names) > 1 else port_names[0])

    def _diagnose_bt(self):
        self._show_debug("--- Diagnosis ---")
        try:
            import subprocess
            ps_cmd = '[System.IO.Ports.SerialPort]::getportnames()'
            result = subprocess.run(
                ['powershell', '-Command', ps_cmd],
                capture_output=True, text=True, timeout=5
            )
            ports_found = result.stdout.strip().split('\n') if result.stdout.strip() else []
            self._show_debug(f"System COM ports: {', '.join(ports_found) if ports_found else 'None'}")
            if not ports_found:
                self._show_debug("  ❌ No COM ports detected!")
                self._show_debug("  → Check: Bluetooth > device > Connect first")
                self._show_debug("  → Or: Control Panel > BT Properties > Services > ✅ SPP")
        except Exception as e:
            self._show_debug(f"  Error scanning: {e}")

        self._show_debug("--- How to fix ---")
        self._show_debug("1. Control Panel > Devices & Printers")
        self._show_debug("2. คลิกขวา BWT901 > Properties > Services tab")
        self._show_debug("3. ✅ tick 'Serial Port' (SPP) > OK")
        self._show_debug("4. ไป BT settings > คลิก device > Connect")
        self._show_debug("5. กลับมา Scan Ports ใหม่")

    def _auto_connect(self):
        self.auto_connector = AutoConnector(
            on_sensor_data=self._on_sensor_data,
            debug_callback=lambda msg: self._show_debug(msg)
        )
        self._show_debug("--- Auto Connect (BLE) ---")
        self._show_debug("WT901BLE68: กำลังสแกน 8 วินาที...")
        self.update()

        def connect_thread():
            results = self.auto_connector.scan_and_connect()
            self.after(0, lambda: self._auto_connect_done(results))

        t = threading.Thread(target=connect_thread, daemon=True)
        t.start()

    def _auto_connect_done(self, results):
        if results.get('left'):
            self.left_status.configure(text=f"🟢 {results['left']}", text_color="#4CAF50")
            self.left_connect_btn.configure(text="Disconnect", fg_color="#C62828")
        if results.get('right'):
            self.right_status.configure(text=f"🟢 {results['right']}", text_color="#4CAF50")
            self.right_connect_btn.configure(text="Disconnect", fg_color="#C62828")

        if results.get('left') or results.get('right'):
            self._show_debug("✅ Auto Connect สำเร็จ!")
            self._show_debug("เริ่ม Recording + Calibration อัตโนมัติ...")
            self.after(500, self._start_calibration)
        else:
            self._show_debug(f"❌ {results.get('error', 'เชื่อมต่อไม่ได้')}")
            self._show_debug("💡 เปิด WT901BLE (กดปุ่มค้างจน LED กระพริบ)")
            self._show_debug("💡 แล้วกด Auto Connect อีกครั้ง")

    def _start_calibration(self):
        self.calibrating = True
        self.recording = True
        self._session_start = time.time()
        self._cal_start_time = time.time()
        self._times['left'].clear()
        self._times['right'].clear()
        self._mags['left'].clear()
        self._mags['right'].clear()
        self._last['left'] = None
        self._last['right'] = None
        self._last_gyro['left'] = None
        self._last_gyro['right'] = None
        self.detector.start_calibration()
        self.cal_status_label.configure(
            text="⚙ กำลังปรับเทียบ... เดิน 10 วิ",
            text_color="#FFA726"
        )
        self.step_label.configure(text="CAL")
        self.record_btn.configure(
            text="⏸ Stop Recording",
            fg_color="#C62828", hover_color="#B71C1C"
        )
        self._show_debug("--- การปรับเทียบอัตโนมัติ ---")
        self._show_debug("กำลังบันทึกการเดิน 10 วิ เพื่อตั้งค่าที่ดีที่สุด")
        # Force queue clear
        try:
            while True:
                self._data_queue.get_nowait()
        except queue.Empty:
            pass

    def _finish_calibration(self):
        if not self.calibrating:
            return
        self.calibrating = False
        result = self.detector.finish_calibration()
        th = result.get('diff_threshold', 0)
        self.cal_status_label.configure(
            text=f"✅ Calibrated (|L-R| diff ≥ {th:.0f})",
            text_color="#4CAF50"
        )
        self._show_debug(f"✅ Calibrated: |L-R| diff threshold = {th:.0f}")

    def _toggle_sensor(self, side):
        port = self.left_port_var.get() if side == 'left' else self.right_port_var.get()
        baud_str = self.left_baud_var.get() if side == 'left' else self.right_baud_var.get()
        baudrate = int(baud_str) if baud_str.isdigit() else 115200
        status_label = self.left_status if side == 'left' else self.right_status

        if not port or port == "No ports found":
            status_label.configure(text="● No port selected", text_color="orange")
            return

        if port in self.sensor_mgr.connected_sensors:
            self.sensor_mgr.disconnect(port)
            self._update_sensor_status(side, False)
        else:
            status_label.configure(text="● Connecting...", text_color="orange")
            self.update()
            ok, msg = self.sensor_mgr.connect(port, side, baudrate=baudrate)
            self._update_sensor_status(side, ok)
            if not ok:
                status_label.configure(text="● Failed", text_color="red")
                self._show_debug(f"{side}: {msg}")
            else:
                status_label.configure(text=f"● OK ({self.sensor_mgr.get_baudrate(port)})", text_color="#4CAF50")
                self.sensor_mgr.start_streaming()

    def _update_sensor_status(self, side, connected):
        btn = self.left_connect_btn if side == 'left' else self.right_connect_btn
        status = self.left_status if side == 'left' else self.right_status
        if connected:
            btn.configure(text="Disconnect", fg_color="#C62828", hover_color="#B71C1C")
            status.configure(text="● Connected", text_color="#4CAF50")
            self._show_debug(f"{side}: connected")
        else:
            btn.configure(text="Connect", fg_color="#1565C0", hover_color="#0D47A1")
            status.configure(text="● Disconnected", text_color="gray")
            self._show_debug(f"{side}: disconnected")

    def _on_sensor_data(self, side, ptype, data):
        if ptype != 0x51 or not self.recording:
            return
        try:
            self._data_queue.put_nowait((side, data, time.time()))
        except queue.Full:
            pass

    def _tick(self):
        # Process all queued data on main thread
        try:
            while True:
                side, data, ts = self._data_queue.get_nowait()
                self._process_one(side, data, ts)
        except queue.Empty:
            pass

        if self.calibrating and time.time() - self._cal_start_time >= 10.0:
            self._finish_calibration()

        if self.recording:
            left = list(self._times['left'])
            lm = list(self._mags['left'])
            right = list(self._times['right'])
            rm = list(self._mags['right'])
            if left:
                self.line_left.set_data(left, lm)
            if right:
                self.line_right.set_data(right, rm)
            all_t = left + right
            if all_t:
                tmax = max(all_t)
                self.ax.set_xlim(max(0, tmax - 10), tmax + 0.5)
                all_m = [v for v in lm + rm if np.isfinite(v)]
                if all_m:
                    self.ax.set_ylim(0, min(max(all_m) + 2, 50))
            self.canvas.draw_idle()
            counts = self.detector.get_counts()
            self.step_label.configure(text=str(counts['total']))
            self.left_step_label.configure(text=f"Left: {counts['left']}")
            self.right_step_label.configure(text=f"Right: {counts['right']}")
        self.after(50, self._tick)

    def _process_one(self, side, data, ts):
        try:
            mag = np.sqrt(data.accel[0]**2 + data.accel[1]**2 + data.accel[2]**2)
            if not np.isfinite(mag):
                return
            rel = ts - self._session_start if self._session_start > 0 else 0
            self.recorder.record_sensor(ts, side, data)
            self._last[side] = data.accel
            gyro = getattr(data, 'gyro', (0.0, 0.0, 0.0))
            self._last_gyro[side] = gyro
            self._times[side].append(rel)
            self._mags[side].append(mag)
            other = 'right' if side == 'left' else 'left'
            if self._last[other] is None:
                self._last[other] = data.accel
                self._last_gyro[other] = gyro
                self._times[other].append(rel)
                self._mags[other].append(mag)
            if self._last['left'] is None or self._last['right'] is None:
                return
            if self.calibrating:
                self.detector.feed_calibration(
                    self._last['left'], self._last['right'],
                    self._last_gyro['left'], self._last_gyro['right'], ts)
            else:
                ev = self.detector.feed(
                    self._last['left'], self._last['right'], ts,
                    self._last_gyro['left'], self._last_gyro['right'])
                if ev:
                    self.recorder.record_step(ev.timestamp, ev.side, ev.magnitude)
        except Exception as e:
            self._show_debug(f"⚠ _process_one: {e}")

    def _update_step_display(self):
        counts = self.detector.get_counts()
        self.step_label.configure(text=str(counts['total']))
        self.left_step_label.configure(text=f"Left: {counts['left']}")
        self.right_step_label.configure(text=f"Right: {counts['right']}")

    def _toggle_recording(self):
        if self.calibrating:
            self._finish_calibration()
        self.recording = not self.recording
        self._show_debug(f"Recording = {self.recording}")
        if self.recording:            
            self.recorder.start_session()
            self._session_start = time.time()
            self.record_btn.configure(
                text="⏸ Stop Recording",
                fg_color="#C62828", hover_color="#B71C1C"
            )
        else:
            self.record_btn.configure(
                text="▶ Start Recording",
                fg_color="#2E7D32", hover_color="#1B5E20"
            )

    def _export_data(self, fmt):
        if self.recorder.sensor_count() == 0:
            self.accuracy_detail.configure(text="No data to export")
            return
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        try:
            if fmt == 'csv':
                sensor_path, steps_path = self.recorder.save_csv(f"step_data_{ts}.csv")
                msg = f"Exported: {os.path.basename(sensor_path)}, {os.path.basename(steps_path)}"
            else:
                path = self.recorder.save_excel(f"step_data_{ts}.xlsx")
                msg = f"Exported: {os.path.basename(path)}"
            self.accuracy_detail.configure(text=msg)
        except Exception as e:
            self.accuracy_detail.configure(text=f"Export failed: {e}")

    def _reset_counts(self):
        self.calibrating = False
        self._cal_start_time = 0.0
        self.detector.reset()
        self.recorder = DataRecorder()
        self.step_label.configure(text="0")
        self.left_step_label.configure(text="Left: 0")
        self.right_step_label.configure(text="Right: 0")
        self.accuracy_label.configure(text="Accuracy: -- %")
        self.accuracy_detail.configure(text="")
        self.cal_status_label.configure(text="")
        self._times['left'].clear()
        self._times['right'].clear()
        self._mags['left'].clear()
        self._mags['right'].clear()
        self._last['left'] = None
        self._last['right'] = None
        self._last_gyro['left'] = None
        self._last_gyro['right'] = None
        self._session_start = 0.0
        self.line_left.set_data([], [])
        self.line_right.set_data([], [])
        self.canvas.draw_idle()

    def _update_accuracy(self):
        try:
            phone_steps = int(self.phone_entry.get())
        except ValueError:
            phone_steps = 0

        sensor_steps = self.detector.get_counts()['total']
        if phone_steps > 0 and sensor_steps > 0:
            diff = abs(sensor_steps - phone_steps)
            accuracy = max(0, (1 - diff / phone_steps) * 100)
            self.accuracy_label.configure(text=f"Accuracy: {accuracy:.1f} %")
            if sensor_steps >= phone_steps:
                detail = f"Sensor: +{sensor_steps - phone_steps} steps more than phone"
            else:
                detail = f"Sensor: {phone_steps - sensor_steps} steps less than phone"
            self.accuracy_detail.configure(text=detail)
        elif phone_steps == 0 and sensor_steps == 0:
            self.accuracy_label.configure(text="Accuracy: 100.0 %")
            self.accuracy_detail.configure(text="Both at 0 steps")
        else:
            self.accuracy_label.configure(text="Accuracy: -- %")
            self.accuracy_detail.configure(text="Enter phone step count")

    def _show_debug(self, msg):
        if threading.current_thread() is not threading.main_thread():
            self.after(0, lambda m=msg: self._show_debug(m))
            return
        try:
            self.debug_text.configure(state="normal")
            self.debug_text.insert("end", f"> {msg}\n")
            self.debug_text.see("end")
            self.debug_text.configure(state="disabled")
        except Exception:
            pass

    def _toggle_simulation(self):
        self.simulating = not self.simulating
        if self.simulating:
            self.sim_btn.configure(
                text="⏸ Stop Sim",
                fg_color="#C62828", hover_color="#B71C1C"
            )
            self.simulator.start()
            self.recording = True
            self._session_start = time.time()
            self.record_btn.configure(
                text="⏸ Stop Recording",
                fg_color="#C62828", hover_color="#B71C1C"
            )
        else:
            self.sim_btn.configure(
                text="▶ Simulate Walk",
                fg_color="#6A1B9A", hover_color="#4A148C"
            )
            self.simulator.stop()
            self.recording = False
            self.record_btn.configure(
                text="▶ Start Recording",
                fg_color="#2E7D32", hover_color="#1B5E20"
            )

    def destroy(self):
        self.sensor_mgr.stop_streaming()
        self.sensor_mgr.disconnect_all()
        if self.auto_connector:
            self.auto_connector.disconnect_all()
        super().destroy()

def run_app():
    app = StepCounterApp()
    app.mainloop()

if __name__ == "__main__":
    run_app()
