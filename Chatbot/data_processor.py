# data_processor.py - Xử lý dữ liệu cho quản lý (dùng 8 chỉ số chuẩn + monthly aggregates)
# Tổng hợp nhiều nhân viên, tính toán đúng 8 chỉ số hiệu suất, cung cấp dữ liệu tháng

import pandas as pd
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any
import traceback

from Chatbot.config import Config


class DataProcessor:
    """Xử lý dữ liệu cho quản lý – tổng hợp nhiều nhân viên với 8 chỉ số."""

    def __init__(self, employee_name: str = None):
        self.employee_name = employee_name
        self.base_path = Path(Config.BASE_DATA_PATH)
        # Dữ liệu tháng hiện tại / kỳ hiện tại (cho một nhân viên)
        self.reality_df = pd.DataFrame()
        self.kpi_df = pd.DataFrame()
        self.browser_df = pd.DataFrame()
        self.fraud_df = pd.DataFrame()
        # Dữ liệu năm (cho một nhân viên)
        self.reality_year_df = pd.DataFrame()
        self.kpi_year_df = pd.DataFrame()
        self.browser_year_df = pd.DataFrame()
        self.fraud_year_df = pd.DataFrame()
        # Metrics
        self.metrics = None
        self.monthly_metrics = {}
        self.yearly_metrics = {}
        # Dữ liệu tổng hợp theo tháng cho manager
        self.monthly_aggregates = {}  # key: year, value: dict với monthly lists
        print(f"🚀 Khởi tạo DataProcessor cho: {employee_name or 'TẤT CẢ NHÂN VIÊN'}")

    # ------------------------------------------------------------------
    # 1. TÍNH TOÁN 8 CHỈ SỐ (GIỐNG FILE NHÂN VIÊN)
    # ------------------------------------------------------------------
    def _compute_8_metrics(self,
                           reality_df: pd.DataFrame,
                           kpi_df: pd.DataFrame,
                           browser_df: pd.DataFrame,
                           fraud_df: pd.DataFrame) -> Dict[str, float]:
        """
        Đầu vào: DataFrame của các sheet tương ứng.
        Đầu ra: dict chứa 8 chỉ số (đã làm tròn) + thông tin phụ.
        """
        metrics = self._empty_metrics()

        if reality_df.empty:
            return metrics

        # --- Xác định tên cột (xử lý trùng lặp) ---
        cols = reality_df.columns.tolist()
        sales_doc_col = 'Sales Doc.' if 'Sales Doc.' in cols else None
        created_cols = sorted([c for c in cols if c.startswith('Created On')])
        time_cols = sorted([c for c in cols if c.startswith('Time')])
        start_created = created_cols[0] if len(created_cols) > 0 else None
        start_time = time_cols[0] if len(time_cols) > 0 else None
        end_created = created_cols[1] if len(created_cols) > 1 else None
        end_time = time_cols[1] if len(time_cols) > 1 else None
        net_value_col = 'Net Value' if 'Net Value' in cols else None
        custrefdat_col = 'CustRefDat' if 'CustRefDat' in cols else None
        os_col = 'OS' if 'OS' in cols else None
        ds_col = 'DS' if 'DS' in cols else None

        # --------------------------------------------------------------
        # CHỈ SỐ 2 + 6: Tổng số đơn & đơn hoàn thành
        # --------------------------------------------------------------
        if sales_doc_col is not None:
            total_orders = reality_df[sales_doc_col].nunique()
            metrics['total_orders'] = total_orders

            if os_col is not None and ds_col is not None:
                mask = (reality_df[os_col] == 'C') & (reality_df[ds_col] == 'C')
                completed_docs = reality_df.loc[mask, sales_doc_col].unique()
                completed_orders = len(completed_docs)
            else:
                completed_orders = 0
            metrics['completed_orders'] = completed_orders
            metrics['order_completion_rate'] = round(
                (completed_orders / total_orders * 100) if total_orders > 0 else 0, 2
            )

        # --------------------------------------------------------------
        # CHỈ SỐ 3: Lợi nhuận ròng bình quân / đơn (chỉ trên đơn hoàn thành)
        # --------------------------------------------------------------
        if (sales_doc_col and net_value_col and os_col and ds_col and
                metrics['completed_orders'] > 0):
            completed_rows = reality_df[(reality_df[os_col] == 'C') & (reality_df[ds_col] == 'C')]
            net_per_order = completed_rows.groupby(sales_doc_col)[net_value_col].first()
            total_net = net_per_order.sum()
            metrics['avg_net_profit_per_order'] = round(total_net / metrics['completed_orders'], 2)
        else:
            metrics['avg_net_profit_per_order'] = 0

        # --------------------------------------------------------------
        # CHỈ SỐ 4: Tỷ lệ sửa đổi trung bình / đơn (trên đơn hoàn thành)
        # --------------------------------------------------------------
        if sales_doc_col and metrics['completed_orders'] > 0:
            mod_counts = reality_df.groupby(sales_doc_col).size()
            completed_docs_set = set(
                reality_df.loc[(reality_df[os_col] == 'C') & (reality_df[ds_col] == 'C'), sales_doc_col])
            total_mods = 0
            for doc, count in mod_counts.items():
                if doc in completed_docs_set:
                    total_mods += (count - 1)
            metrics['avg_modification_rate'] = round(total_mods / metrics['completed_orders'], 2)
        else:
            metrics['avg_modification_rate'] = 0

        # --------------------------------------------------------------
        # CHỈ SỐ 7: Thời gian xử lý đơn hàng (B,C) -> (M,N)
        # --------------------------------------------------------------
        if sales_doc_col and start_created and start_time and end_created and end_time:
            try:
                temp_df = reality_df.copy()
                temp_df['_start'] = pd.to_datetime(
                    temp_df[start_created].astype(str) + ' ' + temp_df[start_time].astype(str),
                    format='%Y-%m-%d %H:%M:%S',
                    errors='coerce'
                )
                temp_df['_end'] = pd.to_datetime(
                    temp_df[end_created].astype(str) + ' ' + temp_df[end_time].astype(str),
                    format='%Y-%m-%d %H:%M:%S',
                    errors='coerce'
                )
                start_min = temp_df.groupby(sales_doc_col)['_start'].min()
                end_max = temp_df.groupby(sales_doc_col)['_end'].max()
                diff_hours = (end_max - start_min).dt.total_seconds() / 3600
                metrics['total_order_processing_hours'] = diff_hours.sum()
            except Exception as e:
                print(f"⚠️ Lỗi tính thời gian xử lý: {e}")
                metrics['total_order_processing_hours'] = 0
        else:
            metrics['total_order_processing_hours'] = 0

        # --------------------------------------------------------------
        # CHỈ SỐ 8: Thời gian chu kỳ đơn hàng (CustRefDat - Created On gần nhất)
        # --------------------------------------------------------------
        if sales_doc_col and custrefdat_col and start_created:
            try:
                reality_df_sorted = reality_df.sort_values(by=[start_created, start_time])
                last_rows = reality_df_sorted.groupby(sales_doc_col).last()
                cust_ref = pd.to_datetime(last_rows[custrefdat_col])
                created = pd.to_datetime(last_rows[start_created])
                cycle_hours = (cust_ref - created).dt.total_seconds() / 3600
                metrics['total_cycle_hours'] = cycle_hours.abs().sum()
            except Exception:
                metrics['total_cycle_hours'] = 0
        else:
            metrics['total_cycle_hours'] = 0

        # --------------------------------------------------------------
        # B. TÍNH TỪ WORK LOG
        # --------------------------------------------------------------
        if not browser_df.empty and 'Session_Start' in browser_df.columns and 'Total_Seconds' in browser_df.columns:
            session_starts = pd.to_datetime(browser_df['Session_Start'])
            first_day = session_starts.min()
            last_day = session_starts.max()
            session_days = (last_day - first_day).days + 1
            total_hours = browser_df['Total_Seconds'].sum() / 3600
            metrics['total_session_hours'] = total_hours
            metrics['session_days'] = session_days
        else:
            metrics['total_session_hours'] = 0
            metrics['session_days'] = 1

        if not fraud_df.empty:
            metrics['fraud_events_count'] = len(fraud_df)
        else:
            metrics['fraud_events_count'] = 0

        # --------------------------------------------------------------
        # C. TÍNH 8 CHỈ SỐ HOÀN CHỈNH
        # --------------------------------------------------------------
        # 1. Thời gian làm việc trung bình trên hệ thống
        avg_work_time = metrics['total_session_hours'] / metrics['session_days'] if metrics['session_days'] > 0 else 0
        metrics['avg_working_time_hours'] = round(avg_work_time, 2)

        # 5. Tần suất vi phạm trên một đơn vị thời gian
        viol_freq = metrics['fraud_events_count'] / metrics['total_session_hours'] if metrics[
                                                                                          'total_session_hours'] > 0 else 0
        metrics['violation_frequency_per_hour'] = round(viol_freq, 4)

        # 6. Tỷ lệ hoàn thành KPI (lấy từ sheet KPI)
        kpi_target = self._get_kpi_value(kpi_df)
        if kpi_target is not None and kpi_target > 0:
            metrics['kpi_completion_rate'] = round((metrics['completed_orders'] / kpi_target) * 100, 2)
        else:
            metrics['kpi_completion_rate'] = 0.0

        # 7. Thời gian làm việc hiệu quả trên hệ thống
        eff_ratio = metrics['total_order_processing_hours'] / metrics['total_session_hours'] if metrics[
                                                                                                    'total_session_hours'] > 0 else 0
        metrics['effective_work_time_ratio'] = round(eff_ratio, 4)

        # 8. Thời gian chu kỳ đơn hàng
        cycle_time = metrics['total_cycle_hours'] / metrics['completed_orders'] if metrics[
                                                                                       'completed_orders'] > 0 else 0
        metrics['order_cycle_time_hours'] = round(cycle_time, 2)

        return metrics

    def _get_kpi_value(self, kpi_df: pd.DataFrame) -> Optional[float]:
        """Đọc giá trị KPI_NUM từ sheet KPI, trả về None nếu không có."""
        if kpi_df.empty or 'KPI_NUM' not in kpi_df.columns:
            return None
        try:
            return float(kpi_df.iloc[0]['KPI_NUM'])
        except:
            return None

    def _empty_metrics(self) -> Dict[str, float]:
        """Trả về dict rỗng cho 8 chỉ số."""
        return {
            'total_orders': 0,
            'completed_orders': 0,
            'order_completion_rate': 0.0,
            'avg_net_profit_per_order': 0.0,
            'avg_modification_rate': 0.0,
            'total_order_processing_hours': 0.0,
            'total_cycle_hours': 0.0,
            'total_session_hours': 0.0,
            'session_days': 1,
            'fraud_events_count': 0,
            'avg_working_time_hours': 0.0,
            'violation_frequency_per_hour': 0.0,
            'kpi_completion_rate': 0.0,
            'effective_work_time_ratio': 0.0,
            'order_cycle_time_hours': 0.0,
        }

    # ------------------------------------------------------------------
    # 2. TẢI DỮ LIỆU CHO MỘT NHÂN VIÊN (GIỮ NGUYÊN)
    # ------------------------------------------------------------------
    def load_all_data(self) -> bool:
        """Tải toàn bộ dữ liệu của nhân viên (tất cả các năm)."""
        try:
            if not self.base_path.exists():
                return False
            self.reality_df, self.kpi_df, self.browser_df, self.fraud_df = pd.DataFrame(), pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
            for folder in sorted(self.base_path.iterdir()):
                if not folder.is_dir():
                    continue
                try:
                    year, month = map(int, folder.name.split('_'))
                except:
                    continue
                self._load_month_data(folder, year, month)
            self.calculate_metrics()
            return True
        except Exception as e:
            print(f"❌ load_all_data error: {e}")
            traceback.print_exc()
            return False

    def _load_month_data(self, folder: Path, year: int, month: int):
        """Đọc dữ liệu của một tháng và gộp vào dataframe chính."""
        sap_file = folder / "sap_data.xlsx"
        if sap_file.exists():
            try:
                df_reality = pd.read_excel(sap_file, sheet_name='Reality')
                df_reality['Year'] = year
                df_reality['Month'] = month
                self.reality_df = pd.concat([self.reality_df, df_reality], ignore_index=True)

                try:
                    df_kpi = pd.read_excel(sap_file, sheet_name='KPI')
                    df_kpi['Year'] = year
                    df_kpi['Month'] = month
                    self.kpi_df = pd.concat([self.kpi_df, df_kpi], ignore_index=True)
                except:
                    pass
            except Exception as e:
                print(f"⚠️ Lỗi đọc SAP {folder.name}: {e}")

        wl_file = folder / f"work_logs_{self.employee_name}_{folder.name}.xlsx"
        if wl_file.exists():
            try:
                excel = pd.ExcelFile(wl_file)
                for sheet in excel.sheet_names:
                    norm = sheet.lower().replace(' ', '_')
                    df = pd.read_excel(wl_file, sheet_name=sheet)
                    df['Year'] = year
                    df['Month'] = month
                    if 'fraud_events' in norm:
                        self.fraud_df = pd.concat([self.fraud_df, df], ignore_index=True)
                    elif 'browser_sessions' in norm or 'session' in norm:
                        self.browser_df = pd.concat([self.browser_df, df], ignore_index=True)
            except Exception as e:
                print(f"⚠️ Lỗi đọc work log {folder.name}: {e}")

    def calculate_metrics(self):
        """Tính metrics từ dữ liệu hiện tại."""
        self.metrics = self._compute_8_metrics(
            self.reality_df, self.kpi_df, self.browser_df, self.fraud_df
        )

    def load_period_data(self, year=None, month=None):
        """Tải dữ liệu cho một nhân viên trong khoảng thời gian."""
        try:
            self.reality_df = pd.DataFrame()
            self.kpi_df = pd.DataFrame()
            self.browser_df = pd.DataFrame()
            self.fraud_df = pd.DataFrame()

            if year is None:
                current = datetime.now().year
                years = list(range(current - 3, current + 1))
            else:
                years = [int(year)]

            for y in years:
                year_path = self.base_path / self.employee_name
                if not year_path.exists():
                    continue
                for m in range(1, 13):
                    if month is not None and m != int(month):
                        continue
                    month_folder = year_path / f"{y}_{m:02d}"
                    if month_folder.exists():
                        self._load_month_data(month_folder, y, m)

            self.calculate_metrics()
            return not self.reality_df.empty
        except Exception as e:
            print(f"❌ load_period_data error: {e}")
            traceback.print_exc()
            return False

    # ------------------------------------------------------------------
    # 3. LẤY METRICS CHO MỘT NHÂN VIÊN (KÈM KPI TARGET VÀ FRAUD BREAKDOWN)
    # ------------------------------------------------------------------
    def get_employee_performance_metrics(self, employee_id, year=None, month=None):
        """Lấy metrics của một nhân viên cụ thể, kèm KPI target và fraud breakdown.
        - Nếu month=None: trả về metrics cả năm, kpi_target là tổng các KPI_NUM của tất cả các tháng.
        - Nếu month xác định: trả về metrics tháng đó, kpi_target là KPI_NUM của tháng đó.
        """
        try:
            emp_proc = DataProcessor(employee_id)
            if emp_proc.load_period_data(year, month):
                metrics = emp_proc.metrics.copy() if emp_proc.metrics else {}

                # Tính KPI target phù hợp
                if month is None:
                    # Cả năm: tổng KPI_NUM của tất cả các tháng
                    if not emp_proc.kpi_df.empty and 'KPI_NUM' in emp_proc.kpi_df.columns:
                        kpi_target = emp_proc.kpi_df['KPI_NUM'].sum()
                    else:
                        kpi_target = 0.0
                else:
                    # Tháng cụ thể: lấy dòng đầu (vì chỉ có một dòng cho tháng đó)
                    kpi_target = emp_proc._get_kpi_value(emp_proc.kpi_df) or 0.0

                metrics['kpi_target'] = kpi_target

                # Fraud breakdown
                fraud_df = emp_proc.fraud_df
                critical = 0
                warning = 0
                if not fraud_df.empty and 'Severity' in fraud_df.columns:
                    critical = len(fraud_df[fraud_df['Severity'] == 'CRITICAL'])
                    warning = len(fraud_df[fraud_df['Severity'] == 'WARNING'])
                metrics['fraud_critical'] = critical
                metrics['fraud_warning'] = warning

                return metrics
            return None
        except Exception as e:
            print(f"❌ get_employee_performance_metrics error: {e}")
            return None

    def get_employee_detailed_performance(self, employee_id, year=None, month=None):
        """Lấy thông tin chi tiết của một nhân viên."""
        try:
            emp_proc = DataProcessor(employee_id)
            if not emp_proc.load_period_data(year, month):
                return None
            return {
                'employee_id': employee_id,
                'metrics': emp_proc.metrics,
                'summary': emp_proc.get_summary_data()
            }
        except Exception as e:
            print(f"❌ detailed performance error: {e}")
            return None

    # ------------------------------------------------------------------
    # 4. TỔNG HỢP NHIỀU NHÂN VIÊN (8 CHỈ SỐ TỔNG HỢP + MONTHLY AGGREGATES)
    # ------------------------------------------------------------------
    def load_aggregate_data(self, year=None, month=None):
        """
        Tổng hợp dữ liệu từ tất cả nhân viên.
        Trả về dict chứa 8 chỉ số tổng hợp, monthly_data (orders, completed, profit, fraud, hours,
        fraud_critical, fraud_warning) và fraud breakdown.
        """
        try:
            employees = self.get_all_employees()
            if not employees:
                return {}

            # Khởi tạo các biến tổng
            total_orders = 0
            total_completed = 0
            total_net_profit = 0.0
            total_modifications = 0
            total_processing_hours = 0.0
            total_cycle_hours = 0.0
            total_session_hours = 0.0
            total_session_days = 0
            total_fraud = 0
            total_fraud_critical = 0
            total_fraud_warning = 0
            total_kpi_target = 0.0
            employees_with_data = 0

            # Monthly aggregates
            months_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
                            'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
            monthly_orders = [0] * 12
            monthly_completed = [0] * 12
            monthly_profit = [0] * 12
            monthly_fraud = [0] * 12
            monthly_fraud_critical = [0] * 12
            monthly_fraud_warning = [0] * 12
            monthly_hours = [0] * 12

            if year is None:
                year = datetime.now().year

            for emp in employees:
                if not emp['has_data']:
                    continue

                # Metrics cả năm
                metrics = self.get_employee_performance_metrics(emp['name'], year=year, month=None)
                if not metrics:
                    continue

                employees_with_data += 1

                # Cộng dồn các chỉ số tổng
                total_orders += metrics.get('total_orders', 0)
                total_completed += metrics.get('completed_orders', 0)
                total_net_profit += metrics.get('avg_net_profit_per_order', 0) * metrics.get('completed_orders', 0)
                total_modifications += metrics.get('avg_modification_rate', 0) * metrics.get('completed_orders', 0)
                total_processing_hours += metrics.get('total_order_processing_hours', 0)
                total_cycle_hours += metrics.get('total_cycle_hours', 0)
                total_session_hours += metrics.get('total_session_hours', 0)
                total_session_days += metrics.get('session_days', 1)
                total_fraud += metrics.get('fraud_events_count', 0)
                total_fraud_critical += metrics.get('fraud_critical', 0)
                total_fraud_warning += metrics.get('fraud_warning', 0)
                total_kpi_target += metrics.get('kpi_target', 0)

                # Dữ liệu theo tháng
                for m in range(1, 13):
                    m_metrics = self.get_employee_performance_metrics(emp['name'], year=year, month=m)
                    if m_metrics:
                        monthly_orders[m - 1] += m_metrics.get('total_orders', 0)
                        monthly_completed[m - 1] += m_metrics.get('completed_orders', 0)
                        monthly_profit[m - 1] += m_metrics.get('avg_net_profit_per_order', 0) * m_metrics.get(
                            'completed_orders', 0)
                        monthly_fraud[m - 1] += m_metrics.get('fraud_events_count', 0)
                        monthly_fraud_critical[m - 1] += m_metrics.get('fraud_critical', 0)
                        monthly_fraud_warning[m - 1] += m_metrics.get('fraud_warning', 0)
                        monthly_hours[m - 1] += m_metrics.get('total_session_hours', 0)

            if employees_with_data == 0:
                return {}

            # Tính các chỉ số tổng hợp
            agg = self._empty_metrics()
            agg['total_employees'] = len(employees)
            agg['employees_with_data'] = employees_with_data
            agg['total_orders'] = total_orders
            agg['completed_orders'] = total_completed
            agg['fraud_events_count'] = total_fraud
            agg['fraud_critical'] = total_fraud_critical
            agg['fraud_warning'] = total_fraud_warning
            agg['total_order_processing_hours'] = round(total_processing_hours, 2)
            agg['total_cycle_hours'] = round(total_cycle_hours, 2)
            agg['total_session_hours'] = round(total_session_hours, 2)
            agg['session_days'] = total_session_days

            # Tỷ lệ hoàn thành đơn hàng
            if total_orders > 0:
                agg['order_completion_rate'] = round((total_completed / total_orders) * 100, 2)

            # Lợi nhuận ròng trung bình trên đơn
            if total_completed > 0:
                agg['avg_net_profit_per_order'] = round(total_net_profit / total_completed, 2)

            # Tỷ lệ sửa đổi trung bình
            if total_completed > 0:
                agg['avg_modification_rate'] = round(total_modifications / total_completed, 2)

            # Thời gian làm việc trung bình trên hệ thống
            if total_session_days > 0:
                agg['avg_working_time_hours'] = round(total_session_hours / total_session_days, 2)

            # Tần suất vi phạm
            if total_session_hours > 0:
                agg['violation_frequency_per_hour'] = round(total_fraud / total_session_hours, 4)

            # Tỷ lệ hoàn thành KPI tổng thể
            if total_kpi_target > 0:
                agg['kpi_completion_rate'] = round((total_completed / total_kpi_target) * 100, 2)

            # Tỷ lệ thời gian làm việc hiệu quả
            if total_session_hours > 0:
                agg['effective_work_time_ratio'] = round(total_processing_hours / total_session_hours, 4)

            # Thời gian chu kỳ đơn hàng trung bình
            if total_completed > 0:
                agg['order_cycle_time_hours'] = round(total_cycle_hours / total_completed, 2)

            # Các chỉ số bổ sung cho dashboard
            agg['total_profit'] = total_net_profit
            agg['avg_profit_per_order'] = agg['avg_net_profit_per_order']  # alias
            agg['orders_per_hour'] = total_completed / total_session_hours if total_session_hours > 0 else 0
            agg['total_kpi_target'] = total_kpi_target  # để dùng cho mô tả KPI

            agg['monthly_data'] = {
                'months': months_names,
                'orders': monthly_orders,
                'completed': monthly_completed,
                'profit': monthly_profit,
                'fraud': monthly_fraud,
                'fraud_critical': monthly_fraud_critical,
                'fraud_warning': monthly_fraud_warning,
                'hours': monthly_hours
            }

            return agg

        except Exception as e:
            print(f"❌ load_aggregate_data error: {e}")
            traceback.print_exc()
            return {}

    # ------------------------------------------------------------------
    # 5. CÁC HÀM TIỆN ÍCH (cho chatbot, v.v.)
    # ------------------------------------------------------------------
    def get_all_employees(self):
        """Lấy danh sách tất cả nhân viên từ thư mục dữ liệu."""
        try:
            if not self.base_path.exists():
                return []
            employees = []
            for d in self.base_path.iterdir():
                if d.is_dir() and not d.name.startswith('.'):
                    employees.append({
                        'name': d.name,
                        'has_data': self.check_employee_has_data(d.name),
                        'path': str(d)
                    })
            return employees
        except:
            return []

    def check_employee_has_data(self, employee_name):
        """Kiểm tra nhân viên có thư mục dữ liệu tháng nào không."""
        path = self.base_path / employee_name
        if not path.exists():
            return False
        return any(d.is_dir() and '_' in d.name for d in path.iterdir())

    def get_employee_contact_info(self):
        """Đọc file employee_ids.xlsx để lấy thông tin liên hệ nhân viên."""
        try:
            root_path = Path(__file__).resolve().parent.parent
            excel_path = root_path / "employee_ids.xlsx"
            if not excel_path.exists():
                return []

            df = pd.read_excel(excel_path)
            # Chuẩn hóa tên cột
            df.columns = [str(col).strip().lower() for col in df.columns]

            # Tìm cột ID
            id_col = None
            for col in df.columns:
                if col == 'id' or 'employee' in col or 'mã' in col:
                    id_col = col
                    break
            if id_col is None:
                return []

            employees = []
            for _, row in df.iterrows():
                emp_id = str(row[id_col]).strip().upper() if not pd.isna(row[id_col]) else ""
                if not emp_id:
                    continue
                emp = {
                    'id': emp_id,
                    'name': str(row.get('full_name', '')) if 'full_name' in df.columns else '',
                    'email': str(row.get('email', '')) if 'email' in df.columns else '',
                    'sap': str(row.get('sap', '')) if 'sap' in df.columns else '',
                    'client': str(row.get('client', '')) if 'client' in df.columns else ''
                }
                employees.append(emp)
            return employees
        except Exception as e:
            print(f"⚠️ Error reading employee_ids.xlsx: {e}")
            return []

    def get_summary_data(self):
        """Tóm tắt nhanh cho tháng hiện tại (dành cho một nhân viên)."""
        m = self.metrics if self.metrics else {}
        return {
            'employee_name': self.employee_name,
            'metrics': m
        }

    def get_context_data(self) -> Dict[str, Any]:
        """Cung cấp dữ liệu cho AI (dành cho một nhân viên)."""
        return {'metrics': self.metrics}

    def get_all_data(self):
        """Trả về toàn bộ DataFrame (dành cho một nhân viên)."""
        return {
            'reality': self.reality_df,
            'kpi': self.kpi_df,
            'browser': self.browser_df,
            'fraud': self.fraud_df,
            'metrics': self.metrics
        }


# ------------------------------------------------------------------
# 6. HÀM MAIN TEST (dành cho quản lý)
# ------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 60)
    print("TEST DATA PROCESSOR CHO QUẢN LÝ (8 CHỈ SỐ)")
    print("=" * 60)

    manager = DataProcessor()
    agg = manager.load_aggregate_data(year=datetime.now().year)
    if agg and agg.get('employees_with_data', 0) > 0:
        print(f"Số nhân viên có dữ liệu: {agg['employees_with_data']} / {agg['total_employees']}")
        print(f"1. Thời gian làm việc TB         : {agg['avg_working_time_hours']:>8.2f} giờ/ngày")
        print(f"2. Tỷ lệ hoàn thành đơn         : {agg['order_completion_rate']:>8.2f} %")
        print(f"3. LN ròng TB/đơn               : {agg['avg_net_profit_per_order']:>8.2f} VND")
        print(f"4. Tỷ lệ sửa đổi TB             : {agg['avg_modification_rate']:>8.2f} lần/đơn")
        print(f"5. Tần suất vi phạm             : {agg['violation_frequency_per_hour']:>8.4f} lần/giờ")
        print(f"6. Tỷ lệ hoàn thành KPI         : {agg['kpi_completion_rate']:>8.2f} %")
        print(f"7. Thời gian LV hiệu quả        : {agg['effective_work_time_ratio']:>8.4f}")
        print(f"8. Chu kỳ đơn hàng              : {agg['order_cycle_time_hours']:>8.2f} giờ")
    else:
        print("Không có dữ liệu tổng hợp.")