#!/usr/bin/env python3
"""
Employee Email Dialog – Hỗ trợ gửi email khiếu nại, đề xuất, yêu cầu hỗ trợ.
Tích hợp Gemini & 8 chỉ số, fallback về template.
"""

import sys
import pandas as pd
from datetime import datetime
from PyQt6.QtWidgets import *
from PyQt6.QtCore import *
from PyQt6.QtGui import *

try:
    from gemini_analyze import GeminiAnalyzer
    gemini_available = True
except ImportError:
    gemini_available = False

try:
    from email_templates import EmailTemplates
    templates_available = True
except ImportError:
    templates_available = False


class EmployeeEmailDialog(QDialog):
    def __init__(self, parent=None, employee_name="", gemini=None,
                 initial_description="", email_type="complaint",
                 employee_metrics=None):
        super().__init__(parent)
        self.parent_window = parent
        self.employee_name = employee_name
        self.employee_id = employee_name   # giả sử ID trùng tên
        self.gemini = gemini
        self.initial_description = initial_description
        self.email_type_from_input = email_type
        self.employee_metrics = employee_metrics or {}

        self.manager_email = self.load_manager_email(self.employee_id)

        self.setWindowTitle("📧 Gửi Email")
        self.setMinimumSize(600, 550)
        self.init_ui()

        if self.initial_description:
            self.issue_input.setPlainText(self.initial_description)
            QTimer.singleShot(500, self.generate_email_from_description)

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(15)
        layout.setContentsMargins(20, 20, 20, 20)

        # Title
        title = QLabel("📧 GỬI EMAIL ĐẾN QUẢN LÝ")
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: #1e40af; "
                            "padding: 15px; background-color: #f0f9ff; border-radius: 8px;")
        layout.addWidget(title)

        # Employee info
        info = QLabel(f"👤 Người gửi: {self.employee_name} (ID: {self.employee_id})")
        info.setStyleSheet("font-size: 14px; font-weight: 500;")
        layout.addWidget(info)

        # Manager email
        if self.manager_email:
            mgr = QLabel(f"📧 Email quản lý nhận: {self.manager_email}")
            mgr.setStyleSheet("font-size: 14px; color: #059669; padding: 8px; "
                              "background-color: #f0fdf4; border-radius: 6px; border: 1px solid #a7f3d0;")
            layout.addWidget(mgr)
        else:
            warn = QLabel("⚠️ Không tìm thấy email quản lý! Vui lòng kiểm tra file employee_ids.xlsx")
            warn.setStyleSheet("font-size: 14px; color: #dc2626; padding: 8px; "
                               "background-color: #fef2f2; border-radius: 6px; border: 1px solid #fca5a5;")
            layout.addWidget(warn)

        # Issue description
        issue_label = QLabel("📝 Mô tả chi tiết:")
        issue_label.setStyleSheet("font-weight: bold; font-size: 14px; margin-top: 10px;")
        layout.addWidget(issue_label)

        self.issue_input = QTextEdit()
        self.issue_input.setPlaceholderText(
            "Nhập nội dung khiếu nại, đề xuất hoặc yêu cầu hỗ trợ..."
        )
        self.issue_input.setMinimumHeight(100)
        self.issue_input.setStyleSheet("border: 2px solid #e2e8f0; border-radius: 6px; padding: 10px;")
        layout.addWidget(self.issue_input)

        # Email type
        type_label = QLabel("🏷️ Loại email:")
        type_label.setStyleSheet("font-weight: bold; font-size: 14px; margin-top: 10px;")
        layout.addWidget(type_label)

        type_layout = QHBoxLayout()
        self.type_complaint = QRadioButton("Khiếu nại")
        self.type_suggestion = QRadioButton("Đề xuất")
        self.type_support = QRadioButton("Yêu cầu hỗ trợ")
        self.type_other = QRadioButton("Khác")

        # Set default
        type_map = {
            "complaint": self.type_complaint,
            "suggestion": self.type_suggestion,
            "request": self.type_support,
            "support": self.type_support,
        }
        default = type_map.get(self.email_type_from_input, self.type_complaint)
        default.setChecked(True)

        type_layout.addWidget(self.type_complaint)
        type_layout.addWidget(self.type_suggestion)
        type_layout.addWidget(self.type_support)
        type_layout.addWidget(self.type_other)
        type_layout.addStretch()
        layout.addLayout(type_layout)

        # Email preview
        preview_label = QLabel("📄 Nội dung email (AI tự động tạo):")
        preview_label.setStyleSheet("font-weight: bold; font-size: 14px; margin-top: 10px;")
        layout.addWidget(preview_label)

        self.email_preview = QTextEdit()
        self.email_preview.setReadOnly(False)
        self.email_preview.setMinimumHeight(150)
        self.email_preview.setStyleSheet("border: 1px solid #e2e8f0; border-radius: 6px; "
                                         "padding: 10px; background-color: #f8fafc;")
        layout.addWidget(self.email_preview)

        # Buttons
        btn_layout = QHBoxLayout()
        self.generate_btn = QPushButton("🤖 AI Soạn email")
        self.generate_btn.clicked.connect(self.generate_email_content)
        self.generate_btn.setStyleSheet("background-color: #8b5cf6; color: white; "
                                        "border-radius: 6px; padding: 10px 20px;")
        self.send_btn = QPushButton("📤 Gửi Email")
        self.send_btn.clicked.connect(self.send_email)
        self.send_btn.setStyleSheet("background-color: #3b82f6; color: white; "
                                    "border-radius: 6px; padding: 10px 30px; font-weight: bold;")
        if not self.manager_email:
            self.send_btn.setEnabled(False)
        cancel_btn = QPushButton("Hủy")
        cancel_btn.clicked.connect(self.reject)
        cancel_btn.setStyleSheet("background-color: #ef4444; color: white; "
                                 "border-radius: 6px; padding: 10px 30px;")

        btn_layout.addWidget(self.generate_btn)
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(self.send_btn)
        layout.addLayout(btn_layout)

    # ---------- XỬ LÝ EMAIL ----------
    def _get_selected_email_type(self):
        if self.type_complaint.isChecked():
            return "complaint", "khiếu nại"
        elif self.type_suggestion.isChecked():
            return "suggestion", "đề xuất"
        elif self.type_support.isChecked():
            return "support", "yêu cầu hỗ trợ"
        else:
            return "other", "thông tin"

    def generate_email_from_description(self):
        text = self.issue_input.toPlainText().strip()
        if not text:
            return
        eng_type, vi_type = self._get_selected_email_type()
        self._generate_with_ai(text, eng_type, vi_type)

    def generate_email_content(self):
        text = self.issue_input.toPlainText().strip()
        if not text:
            QMessageBox.warning(self, "Cảnh báo", "Vui lòng nhập mô tả vấn đề!")
            return
        eng_type, vi_type = self._get_selected_email_type()
        self._generate_with_ai(text, eng_type, vi_type)

    def _generate_with_ai(self, text, eng_type, vi_type):
        """Gọi Gemini hoặc fallback template."""
        if self.gemini and hasattr(self.gemini, f"generate_employee_{eng_type}_email"):
            try:
                method = getattr(self.gemini, f"generate_employee_{eng_type}_email")
                content = method(
                    employee_name=self.employee_name,
                    employee_id=self.employee_id,
                    manager_email=self.manager_email,
                    issue_description=text,
                    context_data={"current_month_metrics": self.employee_metrics}
                )
                self.email_preview.setPlainText(content.strip())
                return
            except Exception as e:
                print(f"❌ Gemini error: {e}")

        # Fallback to template
        if templates_available:
            template_map = {
                "complaint": EmailTemplates.employee_complaint,
                "suggestion": EmailTemplates.employee_suggestion,
                "support": EmailTemplates.employee_request,
            }
            func = template_map.get(eng_type, EmailTemplates.employee_complaint)
            content = func(
                self.employee_name,
                self.employee_id,
                self.manager_email,
                text
            )
            self.email_preview.setPlainText(content)
        else:
            # Ultra fallback
            subject = f"{vi_type.upper()} từ {self.employee_name}"
            body = f"Kính gửi Quản lý,\n\nTôi là {self.employee_name}, xin gửi {vi_type}:\n\n{text}\n\nTrân trọng,\n{self.employee_name}"
            self.email_preview.setPlainText(f"TIÊU ĐỀ: {subject}\n\n{body}")

    # ---------- GỬI EMAIL ----------
    def load_manager_email(self, employee_id):
        try:
            excel_path = "C:/Users/legal/PycharmProjects/PythonProject/MG/employee_ids.xlsx"
            df = pd.read_excel(excel_path)
            emp = df[df['ID'].str.upper() == employee_id.upper()]
            if emp.empty:
                return None
            mgid = emp.iloc[0]['MGID']
            if pd.isna(mgid):
                return None
            mgr = df[df['ID'].str.upper() == mgid.upper()]
            if mgr.empty:
                return None
            return mgr.iloc[0]['Email']
        except Exception as e:
            print(f"⚠️ Lỗi đọc email: {e}")
            return None

    def parse_email_content(self, content):
        lines = content.strip().split('\n')
        subject = "Email từ nhân viên"
        body_start = 0
        for i, line in enumerate(lines):
            if line.startswith("TIÊU ĐỀ:"):
                subject = line.replace("TIÊU ĐỀ:", "").strip()
                body_start = i + 1
                break
        body_lines = []
        for i in range(body_start, len(lines)):
            line = lines[i].strip()
            if line or (body_lines and body_lines[-1] != ''):
                body_lines.append(line)
        cleaned = []
        prev_blank = False
        for line in body_lines:
            if line == '':
                if not prev_blank:
                    cleaned.append(line)
                    prev_blank = True
            else:
                cleaned.append(line)
                prev_blank = False
        return subject, '\n'.join(cleaned).strip()

    def send_email(self):
        if not self.manager_email:
            QMessageBox.critical(self, "Lỗi", "Không tìm thấy email quản lý!")
            return
        content = self.email_preview.toPlainText().strip()
        if not content:
            QMessageBox.warning(self, "Cảnh báo", "Vui lòng tạo nội dung email!")
            return
        subject, body = self.parse_email_content(content)
        reply = QMessageBox.question(
            self, "Xác nhận gửi email",
            f"Gửi email đến quản lý ({self.manager_email})?\n\nTiêu đề: {subject}\n\nTiếp tục?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.No:
            return

        email_data = {
            "test_mode": False,
            "timestamp": datetime.now().isoformat(),
            "to_email": self.manager_email,
            "subject": subject,
            "body": body,
            "employee_name": self.employee_name,
            "email_type": "employee_complaint",
            "cc": self.employee_name
        }

        success = self._send_to_n8n(email_data)
        if success:
            QMessageBox.information(self, "Thành công", "✅ Email đã được gửi thành công!")
            self.accept()
        else:
            QMessageBox.critical(self, "Lỗi", "❌ Không thể gửi email. Vui lòng thử lại!")

    def _send_to_n8n(self, email_data):
        try:
            import requests
            url = "http://localhost:5678/webhook/349efadb-fad2-4589-9827-f99d94e3ac31"
            resp = requests.post(url, json=email_data, timeout=30)
            return resp.status_code in [200, 201]
        except Exception as e:
            print(f"❌ Lỗi gửi n8n: {e}")
            return False