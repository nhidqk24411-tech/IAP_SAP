#!/usr/bin/env python3
"""
Employee Chatbot - PowerSight Employee Assistant
Đã tích hợp 8 chỉ số, 3 bối cảnh hỏi đáp, 3 bối cảnh email.
"""

import sys
import os
import traceback
from datetime import datetime
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

try:
    from config import Config
    config_available = True
except ImportError:
    config_available = False
    Config = None

try:
    from gemini_analyze import GeminiAnalyzer
    gemini_available = True
except ImportError:
    gemini_available = False

try:
    from data_processor import DataProcessor
    dataprocessor_available = True
except ImportError:
    dataprocessor_available = False

try:
    from employee_email_dialog import EmployeeEmailDialog
    email_dialog_available = True
except ImportError:
    email_dialog_available = False


class EmployeeChatbotGUI(QMainWindow):
    def __init__(self, user_name=None, parent=None):
        super().__init__(parent)
        self.parent_window = parent
        self.setWindowState(Qt.WindowState.WindowMaximized)

        if config_available and Config:
            self.employee_name = user_name if user_name else Config.DEFAULT_EMPLOYEE_NAME
            app_name = Config.APP_NAME
        else:
            self.employee_name = user_name if user_name else "EM001"
            app_name = "PowerSight Assistant"

        print(f"🤖 Khởi tạo chatbot cho: {self.employee_name}")

        self.gemini = self._init_gemini()
        self.data_processor = self._init_data_processor()

        self.email_request_state = {
            'waiting_confirmation': False,
            'original_command': '',
            'email_type': 'complaint'
        }
        self.current_email_description = ""

        self.init_ui(app_name)
        self.show_welcome_sequence()
        QTimer.singleShot(1000, self.load_initial_data)

    def _init_gemini(self):
        if gemini_available:
            try:
                return GeminiAnalyzer()
            except Exception as e:
                print(f"⚠️ Lỗi Gemini: {e}")
        return None

    def _init_data_processor(self):
        if dataprocessor_available:
            try:
                return DataProcessor(self.employee_name)
            except Exception as e:
                print(f"⚠️ Lỗi DataProcessor: {e}")
        return None

    def init_ui(self, app_name):
        self.setWindowTitle(f"💬 {app_name} - Employee Chat")
        self.setGeometry(200, 200, 700, 600)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(10, 10, 10, 10)

        # Header
        header = QWidget()
        hlayout = QHBoxLayout(header)
        self.status_indicator = QLabel("●" if self.gemini else "○")
        self.status_indicator.setStyleSheet(f"color: {'#10b981' if self.gemini else '#ef4444'}; font-size: 20px;")
        title = QLabel(f"💬 EMPLOYEE SUPPORT CHATBOT - {app_name}")
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: #1e40af;")
        home_btn = QPushButton("Home")
        home_btn.setFixedSize(100, 35)
        home_btn.setStyleSheet("background-color: #3b82f6; color: white; border-radius: 8px;")
        home_btn.clicked.connect(self.go_back_to_home)

        hlayout.addWidget(self.status_indicator)
        hlayout.addWidget(title)
        hlayout.addStretch()
        hlayout.addWidget(home_btn)
        layout.addWidget(header)

        # Chat display
        self.chat_display = QTextEdit()
        self.chat_display.setReadOnly(True)
        self.chat_display.setStyleSheet("background-color: #f8fafc; border: 1px solid #e2e8f0; "
                                        "border-radius: 8px; padding: 15px;")
        layout.addWidget(self.chat_display, 1)

        # Input
        input_widget = QWidget()
        input_layout = QHBoxLayout(input_widget)
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Nhập câu hỏi về hiệu suất, đơn hàng, vi phạm, đề xuất phát triển...")
        self.input_field.returnPressed.connect(self.send_message)
        self.send_button = QPushButton("Gửi")
        self.send_button.setFixedSize(100, 40)
        self.send_button.setStyleSheet("background-color: #3b82f6; color: white; border-radius: 8px;")
        self.send_button.clicked.connect(self.send_message)
        self.send_button.setEnabled(False)
        input_layout.addWidget(self.input_field, 1)
        input_layout.addWidget(self.send_button)
        layout.addWidget(input_widget)

        # Quick actions
        quick = QWidget()
        qlayout = QHBoxLayout(quick)
        buttons = [
            ("📊 Hiệu suất của tôi", "phân tích hiệu suất làm việc của tôi"),
            ("🎯 Mục tiêu tháng", "mục tiêu phát triển của tôi trong tháng này là gì"),
            ("📚 Khóa học đề xuất", "những khóa học nào phù hợp để tôi cải thiện kỹ năng"),
            ("💰 Lợi nhuận đơn hàng", "lợi nhuận ròng trung bình mỗi đơn của tôi"),
            ("📧 Gửi khiếu nại", self.open_complaint_email),
            ("⚠️ Đơn hàng tồn", "danh sách đơn hàng chưa hoàn thành của tôi"),
            ("🔄 Tải lại dữ liệu", self.load_initial_data)
        ]
        for text, cmd in buttons:
            btn = QPushButton(text)
            btn.setStyleSheet("background-color: #f1f5f9; color: #475569; border: 1px solid #e2e8f0; "
                              "border-radius: 6px; padding: 8px 12px; font-size: 11px;")
            if callable(cmd):
                btn.clicked.connect(cmd)
            else:
                btn.clicked.connect(lambda _, c=cmd: self.quick_command(c))
            qlayout.addWidget(btn)
        layout.addWidget(quick)

        # Status bar
        self.status_bar = QLabel("Trạng thái: Đang khởi tạo...")
        self.status_bar.setStyleSheet("color: #64748b; font-size: 11px; padding: 8px; "
                                      "background-color: #f8fafc; border-radius: 5px;")
        self.status_bar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status_bar)

    def show_welcome_sequence(self):
        self.add_bot_message(f"Xin chào **{self.employee_name}**! Tôi là PowerSight AI – trợ lý hỗ trợ riêng cho bạn.")
        self.add_bot_message(
            "Tôi có thể giúp bạn:\n"
            "• Phân tích 8 chỉ số hiệu suất cá nhân\n"
            "• Xem đơn hàng chưa hoàn thành, thiếu Delivery/Billing\n"
            "• Giải thích vi phạm Work Log và cách khắc phục\n"
            "• Đề xuất khóa học, hướng phát triển nghề nghiệp\n"
            "• Giải quyết khiếu nại về dữ liệu\n"
            "• Gửi email khiếu nại/đề xuất/yêu cầu hỗ trợ đến quản lý"
        )
        if not self.gemini:
            self.add_bot_message("⚠️ **Lưu ý**: Hệ thống đang chạy ở chế độ **DEMO** (AI chưa kết nối).")

    def add_bot_message(self, msg):
        ts = datetime.now().strftime("%H:%M")
        html = msg.replace('\n', '<br>')
        self.chat_display.append(
            f"<div style='margin:5px 0; padding:10px; background:#f1f5f9; border-radius:8px;'>"
            f"<b>🤖 PowerSight AI:</b> {html}<br><small style='color:#64748b;'>{ts}</small></div>")
        self.scroll_to_bottom()

    def add_user_message(self, msg):
        ts = datetime.now().strftime("%H:%M")
        html = msg.replace('\n', '<br>')
        self.chat_display.append(
            f"<div style='margin:5px 0; padding:10px; background:#dbeafe; border-radius:8px; text-align:right;'>"
            f"<b>👤 {self.employee_name}:</b> {html}<br><small style='color:#64748b;'>{ts}</small></div>")
        self.scroll_to_bottom()

    def scroll_to_bottom(self):
        self.chat_display.verticalScrollBar().setValue(self.chat_display.verticalScrollBar().maximum())

    def quick_command(self, cmd):
        self.input_field.setText(cmd)
        self.send_message()

    def go_back_to_home(self):
        if self.parent_window:
            try:
                self.parent_window.showNormal()
                self.parent_window.raise_()
                self.parent_window.activateWindow()
                # Notify parent that  is closed
                if hasattr(self.parent_window, 'on_chatbot_closed'):
                    self.parent_window.on_chatbot_closed()
            except Exception as e:
                print(f"Error restoring home window: {e}")
        self.close()

    # ---------- LOAD DỮ LIỆU & HIỂN THỊ 8 CHỈ SỐ ----------
    def load_initial_data(self):
        self.status_indicator.setText("🔄")
        self.status_bar.setText("📂 Đang tải dữ liệu cá nhân...")
        self.send_button.setEnabled(False)

        if not self.data_processor:
            self.status_bar.setText("❌ Không có bộ xử lý dữ liệu")
            self.send_button.setEnabled(True)
            return

        try:
            success = self.data_processor.load_all_data()
            if success:
                self.status_indicator.setText("●")
                self.status_indicator.setStyleSheet("color: #10b981; font-size: 20px;")
                self.send_button.setEnabled(True)

                m = self.data_processor.metrics or {}
                self.status_bar.setText(
                    f"📊 Hoàn thành: {m.get('order_completion_rate', 0):.1f}% | "
                    f"💰 LN/đơn: {m.get('avg_net_profit_per_order', 0):,.0f} VND | "
                    f"⚠️ VP: {m.get('violation_frequency_per_hour', 0):.3f}/h | "
                    f"🎯 KPI: {m.get('kpi_completion_rate', 0):.1f}%"
                )
                self._show_performance_summary(m)
            else:
                self.status_bar.setText("⚠️ Dữ liệu trống hoặc lỗi file")
                self.send_button.setEnabled(True)
        except Exception as e:
            traceback.print_exc()
            self.status_bar.setText(f"❌ Lỗi: {str(e)[:40]}")
            self.send_button.setEnabled(True)

    def _show_performance_summary(self, m):
        if not m:
            return
        summary = f"""📊 **8 CHỈ SỐ HIỆU SUẤT CỦA BẠN**

1. Thời gian làm việc TB: {m.get('avg_working_time_hours', 0):.2f} giờ/ngày
2. Tỷ lệ hoàn thành đơn: {m.get('order_completion_rate', 0):.2f}%
3. Lợi nhuận ròng TB/đơn: {m.get('avg_net_profit_per_order', 0):,.0f} VND
4. Sửa đổi TB/đơn: {m.get('avg_modification_rate', 0):.2f} lần
5. Tần suất vi phạm: {m.get('violation_frequency_per_hour', 0):.4f} lần/giờ
6. Tỷ lệ hoàn thành KPI: {m.get('kpi_completion_rate', 0):.2f}%
7. Thời gian LV hiệu quả: {m.get('effective_work_time_ratio', 0):.3f}
8. Chu kỳ đơn hàng: {m.get('order_cycle_time_hours', 0):.2f} giờ

Tổng đơn: {m.get('total_orders', 0)} | Đã hoàn thành: {m.get('completed_orders', 0)}
"""
        self.add_bot_message(summary)

    # ---------- XỬ LÝ EMAIL ----------
    def check_email_intent(self, text):
        kw = ['gửi mail', 'gửi email', 'email', 'khiếu nại', 'đề xuất', 'yêu cầu hỗ trợ']
        return any(k in text.lower() for k in kw)

    def detect_email_type_and_description(self, text):
        low = text.lower()
        if 'khiếu nại' in low:
            return 'complaint', text[text.lower().find('khiếu nại') + len('khiếu nại'):].strip()
        if 'đề xuất' in low:
            return 'suggestion', text[text.lower().find('đề xuất') + len('đề xuất'):].strip()
        if 'yêu cầu hỗ trợ' in low or 'hỗ trợ' in low:
            return 'support', text[text.lower().find('yêu cầu' if 'yêu cầu' in low else 'hỗ trợ'):].strip()
        return 'complaint', text

    def handle_email_confirmation(self, user_input):
        if not self.email_request_state['waiting_confirmation']:
            return False
        low = user_input.lower()
        if any(k in low for k in ['có', 'yes', 'ok', 'đồng ý', 'được']):
            self.add_bot_message("✅ Đã xác nhận. Đang mở cửa sổ soạn email...")
            self.email_request_state['waiting_confirmation'] = False
            QTimer.singleShot(500, self.open_complaint_email_with_description)
            return True
        if any(k in low for k in ['không', 'no', 'cancel', 'hủy']):
            self.add_bot_message("❌ Đã hủy yêu cầu gửi email.")
            self.email_request_state['waiting_confirmation'] = False
            self.send_button.setEnabled(True)
            return True
        return False

    def prompt_email_confirmation(self, user_input, description):
        self.add_bot_message(f"""⚠️ **XÁC NHẬN GỬI EMAIL**

Bạn muốn gửi email với nội dung:
"{description[:100]}..."

Gửi email này đến quản lý? (Trả lời: 'Có' hoặc 'Không')""")
        self.email_request_state['waiting_confirmation'] = True
        self.email_request_state['original_command'] = user_input
        self.current_email_description = description

    def open_complaint_email_with_description(self):
        try:
            if not email_dialog_available:
                self.add_bot_message("❌ Chức năng gửi email chưa khả dụng")
                return
            email_type = self.email_request_state.get('email_type', 'complaint')
            desc = self.current_email_description
            metrics = self.data_processor.metrics if self.data_processor else {}
            dialog = EmployeeEmailDialog(
                self, self.employee_name, self.gemini,
                initial_description=desc, email_type=email_type,
                employee_metrics=metrics
            )
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.add_bot_message("✅ Đã gửi email thành công!")
            self.email_request_state['waiting_confirmation'] = False
            self.current_email_description = ""
        except Exception as e:
            traceback.print_exc()
            self.add_bot_message(f"❌ Lỗi: {str(e)}")

    def open_complaint_email(self):
        try:
            if not email_dialog_available:
                self.add_bot_message("❌ Chức năng gửi email chưa khả dụng")
                return
            metrics = self.data_processor.metrics if self.data_processor else {}
            dialog = EmployeeEmailDialog(
                self, self.employee_name, self.gemini,
                initial_description="", email_type="complaint",
                employee_metrics=metrics
            )
            if dialog.exec() == QDialog.DialogCode.Accepted:
                self.add_bot_message("✅ Đã gửi email thành công!")
        except Exception as e:
            traceback.print_exc()
            self.add_bot_message(f"❌ Lỗi: {str(e)}")

    # ---------- XỬ LÝ CÂU HỎI ----------
    def send_message(self):
        user_input = self.input_field.text().strip()
        if not user_input:
            return

        self.add_user_message(user_input)
        self.input_field.clear()

        if self.email_request_state['waiting_confirmation']:
            if self.handle_email_confirmation(user_input):
                return

        if self.check_email_intent(user_input):
            etype, desc = self.detect_email_type_and_description(user_input)
            self.email_request_state['email_type'] = etype
            self.current_email_description = desc
            self.prompt_email_confirmation(user_input, desc)
            return

        self.send_button.setEnabled(False)
        self.status_bar.setText("🤔 AI đang suy nghĩ...")

        context = self.data_processor.get_context_data() if self.data_processor else {
            'employee_name': self.employee_name,
            'current_month_metrics': {}
        }

        self.chat_thread = EmployeeChatThread(self.gemini, user_input, context, self.employee_name)
        self.chat_thread.response_ready.connect(self.on_ai_response)
        self.chat_thread.error_occurred.connect(self.on_ai_error)
        self.chat_thread.start()

    def on_ai_response(self, resp):
        self.add_bot_message(resp)
        self.send_button.setEnabled(True)
        self.status_bar.setText("✅ Sẵn sàng")

    def on_ai_error(self, err):
        self.add_bot_message(f"❌ Lỗi AI: {err}\n\nĐang dùng phản hồi mẫu.")
        self.send_button.setEnabled(True)
        self.status_bar.setText("⚠️ Có lỗi xảy ra")


class EmployeeChatThread(QThread):
    response_ready = pyqtSignal(str)
    error_occurred = pyqtSignal(str)

    def __init__(self, gemini, question, context, emp_name):
        super().__init__()
        self.gemini = gemini
        self.question = question
        self.context = context
        self.emp_name = emp_name

    def run(self):
        try:
            if not self.gemini:
                m = self.context.get('current_month_metrics', {})
                if m:
                    resp = f"""Chào {self.emp_name}, tôi đang ở chế độ demo.

Dữ liệu thực tế của bạn:
- Tỷ lệ hoàn thành: {m.get('order_completion_rate', 0)}%
- Lợi nhuận ròng TB/đơn: {m.get('avg_net_profit_per_order', 0):,.0f} VND
- Tần suất vi phạm: {m.get('violation_frequency_per_hour', 0)} lần/giờ
- Chu kỳ đơn hàng: {m.get('order_cycle_time_hours', 0)} giờ

Vui lòng cấu hình Gemini API Key để nhận phân tích chi tiết."""
                else:
                    resp = f"Chào {self.emp_name}, tôi đang ở chế độ demo. Vui lòng cấu hình API Key."
                self.response_ready.emit(resp)
                return

            resp = self.gemini.analyze_question(self.question, self.context)
            self.response_ready.emit(resp)
        except Exception as e:
            self.error_occurred.emit(str(e))


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    w = EmployeeChatbotGUI()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()