import csv
import os
from datetime import datetime
from collections import deque

class DataRecorder:
    def __init__(self):
        self.sensor_log = deque(maxlen=5000)
        self.step_log = deque(maxlen=5000)
        self._csv_file = None
        self._csv_steps_file = None
        self._csv_w = None
        self._csv_steps_w = None
        self.session_start = None
        self._csv_path = None
        self._steps_path = None
        self._flush_n = 0

    def start_session(self):
        self.sensor_log.clear()
        self.step_log.clear()
        self._flush_n = 0
        if self._csv_file:
            self._csv_file.close()
        if self._csv_steps_file:
            self._csv_steps_file.close()
        self.session_start = datetime.now()
        ts_str = self.session_start.strftime("%Y%m%d_%H%M%S")
        self._csv_path = f"recording_{ts_str}.csv"
        self._steps_path = f"recording_{ts_str}_steps.csv"
        self._csv_file = open(self._csv_path, 'w', newline='', encoding='utf-8-sig')
        self._csv_w = csv.writer(self._csv_file)
        self._csv_w.writerow(['timestamp','side','accel_x','accel_y','accel_z',
                              'gyro_x','gyro_y','gyro_z','angle_roll','angle_pitch','angle_yaw','temperature'])
        self._csv_steps_file = open(self._steps_path, 'w', newline='', encoding='utf-8-sig')
        self._csv_steps_w = csv.writer(self._csv_steps_file)
        self._csv_steps_w.writerow(['timestamp','side','magnitude'])

    def _fmt_time(self, ts):
        return datetime.fromtimestamp(ts).strftime('%H:%M:%S.%f')[:-3]

    def record_sensor(self, timestamp, side, data):
        row = (timestamp, side,
               round(data.accel[0],4), round(data.accel[1],4), round(data.accel[2],4),
               round(data.gyro[0],4), round(data.gyro[1],4), round(data.gyro[2],4),
               round(data.angle[0],2), round(data.angle[1],2), round(data.angle[2],2),
               round(data.temperature,2))
        self.sensor_log.append(row)
        if self._csv_w:
            self._csv_w.writerow(row)
            self._flush_n += 1
            if self._flush_n % 100 == 0:
                self._csv_file.flush()

    def record_step(self, timestamp, side, magnitude):
        row = (timestamp, side, round(magnitude,4))
        self.step_log.append(row)
        if self._csv_steps_w:
            self._csv_steps_w.writerow(row)
            self._csv_steps_file.flush()

    def sensor_count(self):
        return len(self.sensor_log)

    def step_count(self):
        return len(self.step_log)

    def _ensure_dir(self, filepath):
        d = os.path.dirname(filepath)
        if d and not os.path.exists(d):
            os.makedirs(d, exist_ok=True)

    def save_csv(self, filepath):
        self._ensure_dir(filepath)
        if self._csv_file:
            self._csv_file.flush()
            self._csv_file.close()
            self._csv_file = None
        if self._csv_steps_file:
            self._csv_steps_file.flush()
            self._csv_steps_file.close()
            self._csv_steps_file = None
        if self._csv_path and os.path.exists(self._csv_path):
            os.replace(self._csv_path, filepath)
            steps_path = filepath.replace('.csv', '_steps.csv')
            os.replace(self._steps_path, steps_path)
            return filepath, steps_path
        # Fallback: write from memory
        with open(filepath, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f)
            w.writerow(['timestamp','time_str','side','accel_x','accel_y','accel_z',
                        'gyro_x','gyro_y','gyro_z','angle_roll','angle_pitch','angle_yaw','temperature'])
            for row in self.sensor_log:
                w.writerow(list(row[:2]) + [self._fmt_time(row[0])] + list(row[2:]))
        steps_path = filepath.replace('.csv', '_steps.csv')
        with open(steps_path, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f)
            w.writerow(['timestamp','time_str','side','magnitude'])
            for row in self.step_log:
                w.writerow([row[0], self._fmt_time(row[0]), row[1], row[2]])
        return filepath, steps_path

    def save_excel(self, filepath):
        self._ensure_dir(filepath)
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment
            wb = openpyxl.Workbook()
            ws1 = wb.active
            ws1.title = "Sensor Data"
            headers = ['Timestamp','Time','Side','Accel X','Accel Y','Accel Z',
                       'Gyro X','Gyro Y','Gyro Z','Angle Roll','Angle Pitch','Angle Yaw','Temperature']
            ws1.append(headers)
            hf = Font(bold=True, color="FFFFFF")
            hfill = PatternFill(start_color="1565C0", end_color="1565C0", fill_type="solid")
            for cell in ws1[1]:
                cell.font = hf; cell.fill = hfill; cell.alignment = Alignment(horizontal="center")
            for row in self.sensor_log:
                ws1.append([row[0], self._fmt_time(row[0]), row[1]] + list(row[2:]))
            ws2 = wb.create_sheet("Step Events")
            ws2.append(['Timestamp','Time','Side','Magnitude'])
            for cell in ws2[1]:
                cell.font = hf; cell.fill = PatternFill(start_color="2E7D32", end_color="2E7D32", fill_type="solid")
                cell.alignment = Alignment(horizontal="center")
            for row in self.step_log:
                ws2.append([row[0], self._fmt_time(row[0]), row[1], row[2]])
            ws3 = wb.create_sheet("Summary")
            ws3.append(['Metric','Value'])
            for cell in ws3[1]:
                cell.font = hf; cell.fill = PatternFill(start_color="6A1B9A", end_color="6A1B9A", fill_type="solid")
            left = sum(1 for s in self.step_log if s[1]=='left')
            right = sum(1 for s in self.step_log if s[1]=='right')
            ws3.append(['Session Start', self.session_start.isoformat() if self.session_start else 'N/A'])
            ws3.append(['Total Steps', len(self.step_log)])
            ws3.append(['Left Steps', left]); ws3.append(['Right Steps', right])
            ws3.append(['Sensor Records', len(self.sensor_log)])
            if len(self.sensor_log) >= 2:
                ws3.append(['Duration (s)', round(self.sensor_log[-1][0] - self.sensor_log[0][0], 2)])
            wb.save(filepath)
            return filepath
        except ImportError:
            raise ImportError("openpyxl not installed. Run: pip install openpyxl")
