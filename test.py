"""
generate_complete_data_v5_modified.py
Tạo dữ liệu HOÀN CHỈNH cho 4 nhân viên, 3 năm (2024-2026)

This module is an updated version of the dataset generator for the Power Sight
System.  It adheres strictly to the empty‑field rules described by the user:

* **Delivery empty** → all columns from **E** through **Q** are blank.  Only
  columns **A–D** (Sales Doc., Created On, Time and Created By) contain
  values.  Delivery itself is blank.
* **Delivery present, Bill. Doc. empty** → columns **A–J** contain data and
  columns **K–Q** are blank.
* **Delivery present, Bill. Doc. present** → all columns **A–Q** contain
  data.

Additionally, the legacy columns **Deliv.Date** and **Billing Date** have
been removed entirely.  This simplifies the layout and ensures that no date
fields beyond those requested (Created On and CustRefDat) appear in the
output.  The `Bill. Doc.` values remain numeric strings (no alphabetic
characters), and KPI values vary according to the configured employee level.

To run the generator interactively execute the script as the main module.  It
will prompt before creating the files and provide a summary upon
completion.
"""

import os
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import random
import warnings

warnings.filterwarnings('ignore')

# ============================================
# CẤU HÌNH CHÍNH
# ============================================
BASE_DIR = r"C:\Users\legal\PycharmProjects\PythonProject\Saved_file"

EMPLOYEES = ["EM001", "EM002", "EM003", "EM004"]

EMPLOYEE_LEVEL = {
    "EM001": "HIGH",
    "EM002": "LOW",
    "EM003": "MEDIUM",
    "EM004": "MEDIUM",
}

EMPLOYEE_COLOR = {
    "EM001": "🟢",
    "EM002": "🔴",
    "EM003": "🟡",
    "EM004": "🟡",
}

CREATED_BY_MAP = {
    "EM001": "LEARN-717",
    "EM002": "LEARN-727",
    "EM003": "LEARN-757",
    "EM004": "LEARN-724",
}

YEARS = [2024, 2025, 2026]
MONTHS = range(1, 13)


# ============================================
# CẤU HÌNH DỮ LIỆU THEO CẤP ĐỘ
# ============================================
def get_employee_config(employee: str) -> dict:
    """
    Return a configuration dict based on the employee's performance level.

    The ranges control the number of transactions, KPI values and other
    synthetic measurements.  See the original specification for details.
    """
    level = EMPLOYEE_LEVEL[employee]
    if level == "HIGH":
        return {
            "transactions_per_month": (90, 130),
            "net_value_range": (15000, 60000),
            "kpi_range": (90, 120),
            "fraud_events_range": (8, 16),
            "mouse_sessions_per_month": (70, 100),
            "mouse_anomaly_score": (0.05, 0.20),
            "work_sessions": 20,
            "hours_per_day": (7.5, 8.5),
            "browser_sessions_per_day": (1, 2),
        }
    elif level == "MEDIUM":
        return {
            "transactions_per_month": (60, 100),
            "net_value_range": (8000, 35000),
            "kpi_range": (70, 100),
            "fraud_events_range": (12, 22),
            "mouse_sessions_per_month": (50, 80),
            "mouse_anomaly_score": (0.20, 0.40),
            "work_sessions": 18,
            "hours_per_day": (5.5, 6.5),
            "browser_sessions_per_day": (1, 2),
        }
    else:  # LOW
        return {
            "transactions_per_month": (40, 70),
            "net_value_range": (3000, 20000),
            "kpi_range": (50, 80),
            "fraud_events_range": (25, 40),
            "mouse_sessions_per_month": (30, 55),
            "mouse_anomaly_score": (0.40, 0.65),
            "work_sessions": 14,
            "hours_per_day": (4.0, 5.5),
            "browser_sessions_per_day": (1, 2),
        }


# ============================================
# HÀM TIỆN ÍCH
# ============================================
def setup_directories() -> None:
    """
    Create the folder structure for all employees and months.

    A separate subdirectory is created for each month of each year for each
    employee.  Each month directory also contains a `face_captures`
    subdirectory.
    """
    print("📁 Đang tạo thư mục...")
    count = 0
    for emp in EMPLOYEES:
        for year in YEARS:
            for month in MONTHS:
                month_dir = os.path.join(BASE_DIR, emp, f"{year}_{month:02d}")
                os.makedirs(month_dir, exist_ok=True)
                os.makedirs(os.path.join(month_dir, "face_captures"), exist_ok=True)
                count += 1
    print(f"✅ Đã tạo {count} thư mục tháng.")


def random_datetime(year: int, month: int, start_hour: int = 8, end_hour: int = 20) -> datetime:
    """
    Generate a random `datetime` within the given month and time bounds.

    Parameters
    ----------
    year : int
        The target year.
    month : int
        The target month (1–12).
    start_hour : int, optional
        The earliest hour for the random time, by default 8.
    end_hour : int, optional
        The latest hour for the random time, by default 20.

    Returns
    -------
    datetime
        A datetime value within the month with random day, hour, minute and second.
    """
    # Determine number of days in the month
    if month == 12:
        days_in_month = 31
    else:
        days_in_month = (datetime(year, month + 1, 1) - timedelta(days=1)).day
    day = random.randint(1, days_in_month)
    hour = random.randint(start_hour, end_hour)
    minute = random.randint(0, 59)
    second = random.randint(0, 59)
    return datetime(year, month, day, hour, minute, second)


# ============================================
# 1. TẠO DỮ LIỆU SAP_DATA.XLSX
# ============================================

def pick_revision_count(level: str) -> int:
    r = random.random()
    if level == "HIGH":
        # avg ~1.3
        return 1 if r < 0.60 else (2 if r < 0.90 else 3)
    if level == "MEDIUM":
        # avg ~2.0
        return 1 if r < 0.25 else (2 if r < 0.70 else (3 if r < 0.95 else 4))
    # LOW
    # avg ~4.5
    if r < 0.10: return 2
    if r < 0.35: return 3
    if r < 0.60: return 4
    if r < 0.80: return 5
    return random.choice([6, 7])

def pick_stage(level: str) -> str:
    # stage1: no delivery (chưa có delivery)
    # stage2: delivery, no bill
    # stage3: delivery + bill (complete)
    r = random.random()
    if level == "HIGH":
        return "stage3" if r < 0.90 else ("stage2" if r < 0.97 else "stage1")
    if level == "MEDIUM":
        return "stage3" if r < 0.75 else ("stage2" if r < 0.93 else "stage1")
    return "stage3" if r < 0.55 else ("stage2" if r < 0.85 else "stage1")

def generate_reality_data(employee, year, month):
    level = EMPLOYEE_LEVEL[employee]
    config = get_employee_config(employee)

    # số Sales Doc unique / tháng (tổng số đơn)
    if level == "HIGH":
        n_docs = random.randint(120, 160)
        net_rng = (18000, 45000)
        cycle_days_rng = (1, 3)
    elif level == "MEDIUM":
        n_docs = random.randint(90, 120)
        net_rng = (10000, 25000)
        cycle_days_rng = (2, 4)
    else:
        n_docs = random.randint(70, 95)
        net_rng = (6000, 15000)
        cycle_days_rng = (4, 7)

    created_by = CREATED_BY_MAP[employee]
    sales_docs = [str(random.randint(1000, 9999)) for _ in range(n_docs)]
    delivery_pool = [f"8000{random.randint(1000, 9999)}" for _ in range(max(60, n_docs))]
    bill_doc_pool = [str(random.randint(9000000000, 9999999999)) for _ in range(max(60, n_docs))]  # digits only

    # Nếu bạn đang dùng 15 cột (đã bỏ Deliv.Date & Billing Date) thì dùng columns A..O:
    columns = [
        'Sales Doc.', 'Created On', 'Time', 'Created By', 'Delivery',
        'Created By', 'Time', 'Created On',
        'Bill. Doc.', 'Net Value', 'Curr.', 'Created By', 'Created On', 'Time', 'CustRefDat'
    ]

    rows = []
    for sd in sales_docs:
        stage = pick_stage(level)
        k = pick_revision_count(level)

        # tạo “mốc” cho đơn
        base_dt = random_datetime(year, month, 8, 18)
        created_on_b = base_dt.strftime("%Y-%m-%d")
        time_c = base_dt.strftime("%H:%M:%S")

        delivery = random.choice(delivery_pool) if stage in ("stage2", "stage3") else ""
        bill_doc = random.choice(bill_doc_pool) if stage == "stage3" else ""

        # thời điểm xử lý sau khi có delivery (để điền các cột G/H/M/N)
        proc_dt = base_dt + timedelta(days=random.randint(0, 5))
        time_g = proc_dt.strftime("%H:%M:%S")
        created_on_h = proc_dt.strftime("%Y-%m-%d")

        # chu kỳ đơn hàng (CustRefDat - Created On)
        cust_ref = (base_dt + timedelta(days=random.randint(*cycle_days_rng))).strftime("%Y-%m-%d")

        # tạo k dòng: k-1 dòng “đang xử lý/sửa”, 1 dòng “trạng thái cuối”
        # - HIGH: đa số sửa ít -> các dòng trước thường stage1 hoặc stage2
        # - MED/LOW: sửa nhiều hơn
        for i in range(k):
            is_last = (i == k - 1)

            if stage == "stage1":
                # Delivery rỗng -> E..O trống, A..D có dữ liệu
                row = [sd, created_on_b, time_c, created_by] + [""] * (len(columns) - 4)
                rows.append(row)
                continue

            if stage == "stage2":
                # A..H có dữ liệu, I..O trống
                row = [
                    sd, created_on_b, time_c, created_by,
                    delivery, created_by, time_g, created_on_h
                ] + [""] * (len(columns) - 8)
                rows.append(row)
                continue

            # stage3
            if not is_last:
                # dòng sửa trước khi hoàn tất: cho về stage2 để tạo “sửa đổi”
                row = [
                    sd, created_on_b, time_c, created_by,
                    delivery, created_by, time_g, created_on_h
                ] + [""] * (len(columns) - 8)
                rows.append(row)
            else:
                # dòng hoàn tất: full A..O
                net_value = round(random.uniform(*net_rng), 2)
                row = [
                    sd, created_on_b, time_c, created_by,
                    delivery, created_by, time_g, created_on_h,
                    bill_doc, net_value, "USD",
                    created_by, created_on_h, time_g, cust_ref
                ]
                rows.append(row)

    df = pd.DataFrame(rows, columns=columns)
    return df


def generate_kpi_data(employee: str) -> pd.DataFrame:
    """
    Generate a single-row DataFrame for the KPI sheet.

    Each KPI value is randomly chosen within the configured range for the
    employee's level.  The DataFrame has a single column `KPI_NUM`.
    """
    config = get_employee_config(employee)
    kpi_value = random.randint(*config["kpi_range"])
    return pd.DataFrame({'KPI_NUM': [kpi_value]})


# ============================================
# 2. TẠO DỮ LIỆU WORK_LOGS (giữ nguyên mẫu)
# ============================================

def generate_fraud_events_data(employee: str, year: int, month: int) -> pd.DataFrame:
    config = get_employee_config(employee)
    num_events = random.randint(*config["fraud_events_range"])

    modules = ["Browser", "Mouse", "Face"]
    event_types = {
        "Browser": ["BROWSER_OPEN", "SESSION_START", "RAPID_PAUSE", "TAB_SWITCH", "INACTIVITY_ALERT"],
        "Mouse": ["MOUSE_SESSION", "ANOMALY_DETECTED", "RAPID_PAUSE_DETECTED", "BEHAVIOR_ANOMALY"],
        "Face": ["FACE_VERIFICATION", "LIVENESS_CHECK", "SPOOFING_DETECTED", "FACE_MATCH", "FACE_MISMATCH"],
    }

    columns = [
        'Timestamp', 'Event_Type', 'Details', 'User', 'Session_ID',
        'Severity', 'IsFraud', 'Date', 'Time', 'Module',
    ]

    rows = []
    for i in range(num_events):
        ts = random_datetime(year, month, 7, 22)
        module = random.choice(modules)
        event_type = random.choice(event_types[module])

        if module == "Mouse":
            details = f"Mouse anomaly detected - Score: {random.uniform(0.7, 0.95):.3f}"
            severity = "CRITICAL"
        elif module == "Face":
            details = f"Face verification failed - Similarity: {random.uniform(0.2, 0.5):.3f}"
            severity = "WARNING"
        else:
            details = "Browser suspicious activity detected"
            severity = random.choice(["WARNING", "CRITICAL"])

        session_id = f"SESS_{year}{month:02d}{ts.day:02d}_{i:03d}"

        rows.append({
            'Timestamp': ts.strftime("%Y-%m-%d %H:%M:%S"),
            'Event_Type': event_type,
            'Details': details,
            'User': employee,
            'Session_ID': session_id,
            'Severity': severity,
            'IsFraud': 1,
            'Date': ts.strftime("%Y-%m-%d"),
            'Time': ts.strftime("%H:%M:%S"),
            'Module': module,
        })
    return pd.DataFrame(rows, columns=columns)


def generate_mouse_details_data(employee: str, year: int, month: int) -> pd.DataFrame:
    config = get_employee_config(employee)
    num_sessions = random.randint(*config["mouse_sessions_per_month"])

    columns = [
        'Timestamp', 'Event_Type', 'Details', 'User', 'Session_ID', 'Severity', 'IsFraud',
        'Date', 'Time', 'Module', 'TotalEvents', 'TotalMoves', 'TotalDistance',
        'XAxisDistance', 'YAxisDistance', 'XFlips', 'YFlips', 'MovementTimeSpan',
        'Velocity', 'Acceleration', 'XVelocity', 'YVelocity', 'XAcceleration',
        'YAcceleration', 'DurationSeconds', 'AnomalyScore',
    ]

    rows = []
    for i in range(num_sessions):
        ts = random_datetime(year, month, 8, 18)
        is_fraud = 1 if random.random() < 0.08 else 0
        if is_fraud:
            anomaly_score = random.uniform(0.7, 0.95)
            severity = "CRITICAL"
        else:
            anomaly_score = random.uniform(*config["mouse_anomaly_score"])
            severity = "INFO"

        total_events = random.randint(5000, 30000)
        total_moves = total_events
        total_distance = random.uniform(5000, 40000)
        x_dist = total_distance * 0.6
        y_dist = total_distance * 0.4
        x_flips = random.randint(0, 50)
        y_flips = random.randint(0, 30)
        movement_time = random.uniform(30, 180)
        velocity = total_distance / movement_time
        acceleration = random.uniform(5, 50)
        x_vel = x_dist / movement_time
        y_vel = y_dist / movement_time
        x_acc = random.uniform(2, 30)
        y_acc = random.uniform(2, 30)

        session_id = f"MOUSE_{year}{month:02d}{ts.day:02d}_{i:03d}"

        rows.append({
            'Timestamp': ts.strftime("%Y-%m-%d %H:%M:%S"),
            'Event_Type': "MOUSE_SESSION",
            'Details': f"Mouse session - Score: {anomaly_score:.3f}",
            'User': employee,
            'Session_ID': session_id,
            'Severity': severity,
            'IsFraud': is_fraud,
            'Date': ts.strftime("%Y-%m-%d"),
            'Time': ts.strftime("%H:%M:%S"),
            'Module': "Mouse",
            'TotalEvents': total_events,
            'TotalMoves': total_moves,
            'TotalDistance': round(total_distance, 2),
            'XAxisDistance': round(x_dist, 2),
            'YAxisDistance': round(y_dist, 2),
            'XFlips': x_flips,
            'YFlips': y_flips,
            'MovementTimeSpan': round(movement_time, 2),
            'Velocity': round(velocity, 2),
            'Acceleration': round(acceleration, 2),
            'XVelocity': round(x_vel, 2),
            'YVelocity': round(y_vel, 2),
            'XAcceleration': round(x_acc, 2),
            'YAcceleration': round(y_acc, 2),
            'DurationSeconds': round(movement_time, 2),
            'AnomalyScore': round(anomaly_score, 3),
        })
    return pd.DataFrame(rows, columns=columns)


def generate_browser_sessions_data(employee: str, year: int, month: int) -> pd.DataFrame:
    config = get_employee_config(employee)
    work_days = config["work_sessions"]

    rows = []
    if month == 12:
        days_in_month = 31
    else:
        days_in_month = (datetime(year, month + 1, 1) - timedelta(days=1)).day

    work_day_count = 0
    for day in range(1, days_in_month + 1):
        date = datetime(year, month, day)
        # Skip weekends unless 20% chance of weekend work
        if date.weekday() >= 5 and random.random() > 0.2:
            continue
        if work_day_count >= work_days:
            break
        work_day_count += 1

        num_sessions = random.randint(*config["browser_sessions_per_day"])
        for s in range(num_sessions):
            start_hour = random.randint(8, 15)
            start_minute = random.randint(0, 59)
            start_time = datetime(year, month, day, start_hour, start_minute, 0)

            hours_worked = random.uniform(*config["hours_per_day"]) / num_sessions
            total_seconds = int(hours_worked * 3600)
            end_time = start_time + timedelta(seconds=total_seconds)

            hours = int(hours_worked)
            minutes = int((hours_worked - hours) * 60)
            total_time_str = f"{hours:02d}:{minutes:02d}:00"

            session_id = f"BROWSER_{year}{month:02d}{day:02d}_{s:02d}"

            rows.append({
                'Session_ID': session_id,
                'User': employee,
                'Session_Start': start_time.strftime("%Y-%m-%d %H:%M:%S"),
                'Session_End': end_time.strftime("%Y-%m-%d %H:%M:%S"),
                'Total_Seconds': total_seconds,
                'Total_Time': total_time_str,
                'Date': start_time.strftime("%Y-%m-%d"),
                'Module': "Browser_Session",
            })
    return pd.DataFrame(rows)


# ============================================
# HÀM CHÍNH: TẠO TOÀN BỘ DỮ LIỆU
# ============================================
def generate_all_data() -> None:
    """
    Generate all data files for each employee, year and month.

    This function orchestrates creation of directories, generation of
    SAP and WORK_LOGS files and prints a summary at the end.  It is
    interactive and will prompt the user before generating the files.
    """
    print("=" * 70)
    print("🚀 TẠO DỮ LIỆU HOÀN CHỈNH 2024-2026 - POWER SIGHT SYSTEM")
    print("=" * 70)
    print("👥 Nhân viên: EM001 (Xuất sắc), EM002 (Cần cải thiện), EM003, EM004 (Trung bình)")
    print("📅 Thời gian: 3 năm (2024, 2025, 2026) - 12 tháng mỗi năm")
    print("=" * 70)

    setup_directories()

    total_files = 0
    total_rows = {"sap_reality": 0, "fraud": 0, "mouse": 0, "browser": 0}

    for emp in EMPLOYEES:
        print(f"\n{EMPLOYEE_COLOR[emp]} {emp} ({EMPLOYEE_LEVEL[emp]})")
        for year in YEARS:
            for month in MONTHS:
                month_str = f"{year}_{month:02d}"
                print(f"  📅 {month_str}", end=" ")

                month_dir = os.path.join(BASE_DIR, emp, month_str)

                # ---------- SAP_DATA.XLSX ----------
                reality_df = generate_reality_data(emp, year, month)
                kpi_df = generate_kpi_data(emp)

                sap_file = os.path.join(month_dir, "sap_data.xlsx")
                with pd.ExcelWriter(sap_file, engine='openpyxl') as writer:
                    reality_df.to_excel(writer, sheet_name='Reality', index=False)
                    kpi_df.to_excel(writer, sheet_name='KPI', index=False)

                # ---------- WORK_LOGS_xxx.XLSX ----------
                fraud_df = generate_fraud_events_data(emp, year, month)
                mouse_df = generate_mouse_details_data(emp, year, month)
                browser_df = generate_browser_sessions_data(emp, year, month)

                work_file = os.path.join(month_dir, f"work_logs_{emp}_{year}_{month:02d}.xlsx")
                with pd.ExcelWriter(work_file, engine='openpyxl') as writer:
                    fraud_df.to_excel(writer, sheet_name='Fraud_Events', index=False)
                    mouse_df.to_excel(writer, sheet_name='Mouse_Details', index=False)
                    browser_df.to_excel(writer, sheet_name='Browser_Sessions', index=False)

                total_files += 2
                total_rows["sap_reality"] += len(reality_df)
                total_rows["fraud"] += len(fraud_df)
                total_rows["mouse"] += len(mouse_df)
                total_rows["browser"] += len(browser_df)

                kpi_val = kpi_df.iloc[0, 0]
                print(f"✅ (R:{len(reality_df)} | K:{kpi_val} | F:{len(fraud_df)} | M:{len(mouse_df)} | B:{len(browser_df)})")

    # ========== BÁO CÁO TỔNG KẾT ==========
    print("\n" + "=" * 70)
    print("📊 TỔNG KẾT DỮ LIỆU ĐÃ TẠO")
    print("=" * 70)
    print(f"📁 Thư mục gốc: {BASE_DIR}")
    print(f"📄 Tổng số file Excel: {total_files} (2 file/tháng × 4 nhân viên × 36 tháng = 288 file)")
    print(f"   - sap_data.xlsx: Reality: {total_rows['sap_reality']} dòng")
    print(f"   - work_logs: Fraud_Events: {total_rows['fraud']} dòng")
    print(f"   - work_logs: Mouse_Details: {total_rows['mouse']} dòng")
    print(f"   - work_logs: Browser_Sessions: {total_rows['browser']} dòng")
    print("=" * 70)
    print("🎉 HOÀN THÀNH!")

    try:
        os.startfile(BASE_DIR)
        print("📂 Đã mở thư mục chứa dữ liệu")
    except Exception:
        pass


# ============================================
# KIỂM TRA NHANH
# ============================================
def quick_check() -> None:
    """
    Quickly inspect a generated file to ensure empty‑field rules and date
    formats are respected.

    This check will examine one month for EM001 and report on blank
    behaviour for Delivery and Bill. Doc. columns.  It does not modify any
    data.
    """
    print("\n🔍 KIỂM TRA NHANH QUY TẮC TRỐNG & ĐỊNH DẠNG NGÀY...")
    test_emp = "EM001"
    test_year = 2026
    test_month = 1
    month_dir = os.path.join(BASE_DIR, test_emp, f"{test_year}_{test_month:02d}")
    sap_path = os.path.join(month_dir, "sap_data.xlsx")
    if os.path.exists(sap_path):
        df = pd.read_excel(sap_path, sheet_name='Reality')
        kpi_df = pd.read_excel(sap_path, sheet_name='KPI')
        print(f"\n✅ {sap_path}: {len(df)} dòng Reality, KPI = {kpi_df.iloc[0,0]}")

        # Check Created On format (length 10)
        sample_created_on = df['Created On'].iloc[0]
        if isinstance(sample_created_on, str) and len(sample_created_on) == 10:
            print("   - Created On (cột B) đúng định dạng ngày.")
        else:
            print("   - Created On (cột B) SAI định dạng!")

        # Check Delivery empty rows
        delivery_empty = df[df['Delivery'].isna() | (df['Delivery'] == '')]
        if len(delivery_empty) > 0:
            row = delivery_empty.iloc[0]
            cols_after = df.columns[4:]  # E..O
            all_empty = all(pd.isna(row[col]) or row[col] == '' for col in cols_after)
            print(f"   - Delivery rỗng: {len(delivery_empty)} dòng → all empty after: {all_empty}")

        # Check Bill. Doc. empty rows (with Delivery present)
        bill_empty = df[(df['Delivery'].notna()) & (df['Delivery'] != '') & (df['Bill. Doc.'].isna() | (df['Bill. Doc.'] == ''))]
        if len(bill_empty) > 0:
            row = bill_empty.iloc[0]
            # K..O correspond to index 8..14 (zero-based)
            cols_after = df.columns[8:]
            all_empty = all(pd.isna(row[col]) or row[col] == '' for col in cols_after)
            print(f"   - Bill. Doc. rỗng: {len(bill_empty)} dòng → all empty after: {all_empty}")

        # Ensure Bill. Doc. has no TMP or non‑numeric characters
        bill_values = df['Bill. Doc.'].dropna().astype(str)
        has_tmp = any(not val.isdigit() for val in bill_values)
        print(f"   - Bill. Doc. chỉ chứa số? {not has_tmp}")

    else:
        print("❌ Chưa có file để kiểm tra, hãy chạy generate trước.")
    print("\n✅ Kiểm tra nhanh hoàn tất.")


# ============================================
# CHẠY CHƯƠNG TRÌNH
# ============================================
if __name__ == "__main__":
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        print("❌ Thiếu thư viện openpyxl. Cài đặt: pip install openpyxl")
        exit(1)

    print("⚠️  Bạn sắp tạo dữ liệu cho:")
    print("   • 4 nhân viên (EM001, EM002, EM003, EM004)")
    print("   • 3 năm (2024, 2025, 2026) × 12 tháng = 36 tháng")
    print("   • Mỗi tháng 2 file → Tổng 288 file Excel")
    print(f"   • Đường dẫn lưu: {BASE_DIR}\n")

    confirm = input("⚠️  Tiếp tục? (yes/no): ")
    if confirm.lower() == 'yes':
        generate_all_data()
        quick_check()
    else:
        print("❌ Đã huỷ.")