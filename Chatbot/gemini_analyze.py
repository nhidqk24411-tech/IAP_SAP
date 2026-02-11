# gemini_analyzer.py - Gemini API cho nhân viên PowerSight
# Hỗ trợ 3 bối cảnh câu hỏi + 3 bối cảnh email, dựa trên 8 chỉ số từ DataProcessor.
# ĐÃ BỔ SUNG: chi tiết đơn hàng thiếu, vi phạm, lợi nhuận vào prompt.

import re
import sys
import os
from datetime import datetime
from typing import Dict, Any, Optional

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from config import Config


class GeminiAnalyzer:
    """Phân tích câu hỏi và sinh email cho nhân viên – dùng 8 chỉ số + dữ liệu chi tiết."""

    VALID_MODELS = [
        "gemini-3-flash-preview",
        "gemini-3-pro-preview",
        "gemini-2.5-flash",
        "gemini-2.5-pro",
        "gemini-2.5-flash-lite",
        "gemini-2.0-flash",
        "gemini-2.0-flash-lite",
        "gemini-2.0-pro",
    ]

    MODEL_PRIORITY = {
        "gemini-3-flash-preview": 100,
        "gemini-3-pro-preview": 95,
        "gemini-2.5-flash":90,
        "gemini-2.5-pro": 85,
        "gemini-2.5-flash-lite": 80,
        "gemini-2.0-flash": 75,
        "gemini-2.0-flash-lite": 70,
        "gemini-2.0-pro": 65,
    }

    def __init__(self):
        self.genai_client = None
        self.active_model = None
        self.use_demo_mode = True
        self.api_type = "DEMO"
        print("🚀 Khởi tạo Gemini Analyzer (Employee Edition)...")

        if not Config.GEMINI_API_KEY or Config.GEMINI_API_KEY in ("", "YOUR_API_KEY_HERE"):
            print("⚠️ Không có API Key, DEMO mode")
            return

        try:
            from google import genai
            self.genai_client = genai.Client(api_key=Config.GEMINI_API_KEY)
            self._find_best_model()
            if not self.use_demo_mode:
                print(f"✅ Dùng model: {self.active_model}")
            else:
                print("⚠️ Không có model phù hợp, DEMO")
        except Exception as e:
            print(f"❌ Lỗi khởi tạo Gemini: {e}")

    def _find_best_model(self):
        """Chọn model có độ ưu tiên cao nhất."""
        try:
            models = list(self.genai_client.models.list())
            available = []
            for m in models:
                short = m.name.split("/")[-1]
                if short in self.VALID_MODELS:
                    available.append(short)
            if not available:
                return
            available.sort(key=lambda x: self.MODEL_PRIORITY.get(x, 0), reverse=True)
            self.active_model = available[0]
            self.use_demo_mode = False
            self.api_type = "API"
        except Exception as e:
            print(f"❌ Lỗi chọn model: {e}")

    # ------------------------------------------------------------------
    # TRÍCH XUẤT 8 CHỈ SỐ TỪ CONTEXT
    # ------------------------------------------------------------------
    def _extract_metrics_summary(self, context: Any) -> str:
        """Tạo tóm tắt 8 chỉ số từ context (nếu có)."""
        if not isinstance(context, dict):
            return ""
        m = context.get("current_month_metrics", {})
        if not isinstance(m, dict):
            return ""
        return (
            f"- Tỷ lệ hoàn thành đơn: {m.get('order_completion_rate', 0)}%\n"
            f"- Lợi nhuận ròng TB/đơn: {m.get('avg_net_profit_per_order', 0):,.0f} VND\n"
            f"- Số lần sửa đổi TB/đơn: {m.get('avg_modification_rate', 0)} lần\n"
            f"- Tần suất vi phạm: {m.get('violation_frequency_per_hour', 0)} lần/giờ\n"
            f"- Thời gian chu kỳ đơn hàng: {m.get('order_cycle_time_hours', 0)} giờ\n"
            f"- Tỷ lệ hoàn thành KPI: {m.get('kpi_completion_rate', 0)}%\n"
            f"- Thời gian LV hiệu quả: {m.get('effective_work_time_ratio', 0)}\n"
            f"- Thời gian LV trung bình: {m.get('avg_working_time_hours', 0)} giờ/ngày"
        )

    # ------------------------------------------------------------------
    # ĐỊNH DẠNG DỮ LIỆU CHI TIẾT
    # ------------------------------------------------------------------
    def _format_incomplete_orders(self, orders: list) -> str:
        if not orders:
            return "✅ Không có đơn hàng nào thiếu thông tin."
        lines = []
        for o in orders[:10]:  # giới hạn 10 đơn
            missing = []
            if o['missing_delivery']:
                missing.append("Delivery")
            if o['missing_bill']:
                missing.append("Bill")
            lines.append(f"- Đơn {o['sales_doc']}: thiếu {', '.join(missing)} (tạo {o['created_on']})")
        if len(orders) > 10:
            lines.append(f"... và {len(orders)-10} đơn khác.")
        return "\n".join(lines)

    def _format_fraud_events(self, events: list) -> str:
        if not events:
            return "✅ Không có vi phạm nào trong kỳ."
        lines = []
        for e in events[:5]:
            lines.append(
                f"- {e['timestamp']}: {e['event_type']} ({e['severity']}) "
                f"- {e['details']} (Module: {e['module']})"
            )
        if len(events) > 5:
            lines.append(f"... và {len(events)-5} sự kiện khác.")
        return "\n".join(lines)

    def _extract_detailed_context(self, context: Dict, intent: str) -> str:
        """Tạo phần bổ sung cho prompt dựa trên intent."""
        details = []
        if intent in ("support", "complaint"):
            # Luôn cung cấp danh sách đơn thiếu và vi phạm
            incomplete = context.get("incomplete_orders_current", [])
            details.append("📦 ĐƠN HÀNG CHƯA HOÀN THÀNH (thiếu Delivery/Bill):")
            details.append(self._format_incomplete_orders(incomplete))

            fraud = context.get("fraud_events_current", [])
            details.append("\n⚠️ VI PHẠM GẦN ĐÂY:")
            details.append(self._format_fraud_events(fraud))

        if intent == "support":
            # Lợi nhuận tháng hiện tại
            profit = context.get("net_profit_current", 0)
            details.append(f"\n💰 Lợi nhuận ròng tháng này: {profit:,.0f} VND")
            # Lợi nhuận các tháng (tóm tắt)
            monthly_profit = context.get("net_profit_by_month", {})
            if monthly_profit:
                profit_summary = ", ".join([f"T{month}: {val:,.0f}" for month, val in list(monthly_profit.items())[:3]])
                details.append(f"📊 Lợi nhuận 3 tháng gần nhất: {profit_summary} ...")

        if intent == "complaint":
            # Đặc biệt nhấn mạnh các đơn chưa hoàn thành làm bằng chứng
            incomplete = context.get("incomplete_orders_current", [])
            if incomplete:
                docs = [o['sales_doc'] for o in incomplete[:5]]
                details.append(f"\n🔍 BẰNG CHỨNG: Các đơn sau chưa hoàn chỉnh: {', '.join(docs)}")
                details.append("Vui lòng kiểm tra và bổ sung thông tin Delivery/Bill.")

        return "\n".join(details)

    # ------------------------------------------------------------------
    # PHÁT HIỆN LOẠI CÂU HỎI (3 BỐI CẢNH)
    # ------------------------------------------------------------------
    def _detect_intent(self, question: str) -> str:
        q = question.lower()
        # Đề xuất phát triển
        if any(k in q for k in ["khóa học", "kỹ năng", "phát triển", "học", "đào tạo",
                                "cải thiện", "nâng cao", "lộ trình", "điểm yếu"]):
            return "suggestion"
        # Hỗ trợ thông tin
        if any(k in q for k in ["đơn hàng", "chưa xử lý", "tồn đọng", "delivery", "bill",
                                "vi phạm", "lỗi", "work log", "cảnh báo", "lợi nhuận", "doanh thu"]):
            return "support"
        # Khiếu nại / thắc mắc
        if any(k in q for k in ["khiếu nại", "phàn nàn", "sai", "không đúng", "tại sao",
                                "lý do", "giải thích", "bằng chứng", "minh chứng"]):
            return "complaint"
        return "general"

    # ------------------------------------------------------------------
    # TẠO PROMPT CHO TỪNG BỐI CẢNH (ĐÃ NÂNG CẤP)
    # ------------------------------------------------------------------
    def _create_suggestion_prompt(self, question: str, context: Dict) -> str:
        emp_name = context.get("employee_name", "bạn")
        metrics = self._extract_metrics_summary(context)
        return f"""
Bạn là PowerSight AI – trợ lý hỗ trợ nhân viên.
Nhân viên: {emp_name}
{metrics}

Câu hỏi: "{question}"

Dựa trên dữ liệu hiệu suất ở trên, hãy đề xuất các khóa học hoặc hướng phát triển phù hợp.
Trả lời ngắn gọn, thân thiện, không dùng ký tự đặc biệt.
"""

    def _create_support_prompt(self, question: str, context: Dict) -> str:
        emp_name = context.get("employee_name", "bạn")
        metrics = self._extract_metrics_summary(context)
        detailed = self._extract_detailed_context(context, "support")
        return f"""
Bạn là PowerSight AI – trợ lý hỗ trợ nhân viên.
Nhân viên: {emp_name}
{metrics}

{detailed}

Câu hỏi: "{question}"

Hãy trả lời chi tiết, sử dụng các dữ liệu cụ thể bên trên (mã đơn, thời gian, vi phạm, lợi nhuận).
Nếu câu hỏi yêu cầu thông tin của một tháng khác, hãy dùng dữ liệu năm trong context (year_data) và trích xuất phù hợp.
Trình bày rõ ràng, chuyên nghiệp.
"""

    def _create_complaint_prompt(self, question: str, context: Dict) -> str:
        emp_name = context.get("employee_name", "bạn")
        metrics = self._extract_metrics_summary(context)
        detailed = self._extract_detailed_context(context, "complaint")
        return f"""
Bạn là PowerSight AI – trợ lý hỗ trợ nhân viên.
Nhân viên: {emp_name}
{metrics}

{detailed}

Câu hỏi: "{question}"

Giải thích minh bạch, dẫn chứng bằng mã đơn cụ thể, không đổ lỗi.
Hướng dẫn nhân viên cách hoàn thiện các đơn hàng đang thiếu.
"""

    def _create_general_prompt(self, question: str, context: Dict) -> str:
        emp_name = context.get("employee_name", "bạn")
        metrics = self._extract_metrics_summary(context)
        return f"""
Bạn là PowerSight AI – trợ lý hỗ trợ nhân viên.
Nhân viên: {emp_name}
{metrics}

Câu hỏi: "{question}"

Trả lời câu hỏi một cách thân thiện, chính xác dựa trên dữ liệu hiện có.
"""

    # ------------------------------------------------------------------
    # PHÂN TÍCH CÂU HỎI (PUBLIC)
    # ------------------------------------------------------------------
    def analyze_question(self, question: str, context_data: Any) -> str:
        """Nhận câu hỏi và context, trả về phản hồi từ Gemini."""
        if not isinstance(context_data, dict):
            context_data = {}
        if self.use_demo_mode:
            return self._demo_response(question, context_data)

        intent = self._detect_intent(question)
        if intent == "suggestion":
            prompt = self._create_suggestion_prompt(question, context_data)
        elif intent == "support":
            prompt = self._create_support_prompt(question, context_data)
        elif intent == "complaint":
            prompt = self._create_complaint_prompt(question, context_data)
        else:
            prompt = self._create_general_prompt(question, context_data)

        models_to_try = sorted(self.VALID_MODELS,
                               key=lambda x: self.MODEL_PRIORITY.get(x, 0),
                               reverse=True)
        for model in models_to_try:
            try:
                response = self.genai_client.models.generate_content(
                    model=model,
                    contents=prompt
                )
                text = response.text or ""
                self.active_model = model
                return self._format_response(text, question)
            except Exception as e:
                if self._is_quota_error(e):
                    continue
                if self._is_model_not_found(e):
                    continue
                print(f"❌ Lỗi {model}: {str(e)[:100]}...")
                break
        return self._demo_response(question, context_data)

    # ------------------------------------------------------------------
    # SINH EMAIL (3 BỐI CẢNH CHO NHÂN VIÊN)
    # ------------------------------------------------------------------
    def generate_employee_complaint_email(self, employee_name: str, employee_id: str,
                                          manager_email: str, issue_description: str,
                                          context_data: Optional[Dict] = None) -> str:
        """Email khiếu nại."""
        return self._generate_email("khiếu nại", employee_name, employee_id,
                                    manager_email, issue_description, context_data)

    def generate_employee_suggestion_email(self, employee_name: str, employee_id: str,
                                           manager_email: str, issue_description: str,
                                           context_data: Optional[Dict] = None) -> str:
        """Email đề xuất."""
        return self._generate_email("đề xuất", employee_name, employee_id,
                                    manager_email, issue_description, context_data)

    def generate_employee_support_email(self, employee_name: str, employee_id: str,
                                        manager_email: str, issue_description: str,
                                        context_data: Optional[Dict] = None) -> str:
        """Email yêu cầu hỗ trợ."""
        return self._generate_email("yêu cầu hỗ trợ", employee_name, employee_id,
                                    manager_email, issue_description, context_data)

    def _generate_email(self, email_type: str, employee_name: str, employee_id: str,
                        manager_email: str, issue_description: str,
                        context_data: Optional[Dict]) -> str:
        """Hàm chung tạo email."""
        if self.use_demo_mode or not self.genai_client:
            from email_templates import EmailTemplates
            template_func = getattr(EmailTemplates, f"employee_{email_type.replace(' ', '_')}", None)
            if template_func:
                return template_func(employee_name, employee_id, manager_email, issue_description)
            return EmailTemplates.employee_complaint(employee_name, employee_id, manager_email, issue_description)

        metrics_summary = ""
        if isinstance(context_data, dict):
            metrics_summary = self._extract_metrics_summary(context_data)

        prompt = f"""
Bạn là PowerSight AI – trợ lý hỗ trợ nhân viên.
Hãy viết một email {email_type} từ nhân viên gửi quản lý.

Thông tin:
- Nhân viên: {employee_name} (Mã: {employee_id})
- Email quản lý: {manager_email}
- Nội dung {email_type}: {issue_description}
{metrics_summary}

YÊU CẦU ĐỊNH DẠNG:
1. Dòng đầu: "TIÊU ĐỀ: [chủ đề ngắn gọn, tối đa 10 từ]"
2. Một dòng trống.
3. Nội dung email: tiếng Việt, lịch sự, chuyên nghiệp.
   - Lời chào
   - Giới thiệu bản thân (tên, mã nhân viên)
   - Trình bày rõ ràng vấn đề
   - Lời kết, ký tên
4. KHÔNG DÙNG MARKDOWN, KHÔNG DẤU *, -, #.
5. Mỗi đoạn cách nhau một dòng trống.

Chỉ trả về nội dung email, không thêm giải thích.
"""
        models_to_try = sorted(self.VALID_MODELS,
                               key=lambda x: self.MODEL_PRIORITY.get(x, 0),
                               reverse=True)
        for model in models_to_try:
            try:
                response = self.genai_client.models.generate_content(model=model, contents=prompt)
                if response and response.text:
                    return response.text.strip()
            except Exception:
                continue

        # Fallback to template
        from email_templates import EmailTemplates
        template_func = getattr(EmailTemplates, f"employee_{email_type.replace(' ', '_')}", None)
        if template_func:
            return template_func(employee_name, employee_id, manager_email, issue_description)
        return EmailTemplates.employee_complaint(employee_name, employee_id, manager_email, issue_description)

    # ------------------------------------------------------------------
    # TIỆN ÍCH
    # ------------------------------------------------------------------
    def _is_quota_error(self, e: Exception) -> bool:
        s = str(e).lower()
        return any(k in s for k in ["quota", "429", "resource_exhausted", "rate limit"])

    def _is_model_not_found(self, e: Exception) -> bool:
        s = str(e).lower()
        return any(k in s for k in ["not found", "invalid model", "model not available", "404"])

    def _format_response(self, text: str, question: str) -> str:
        clean = text.replace('**', '').replace('*', '').replace('#', '')
        header = f"PowerSight AI • {datetime.now():%d/%m/%Y %H:%M}"
        return f"{header}\n\n{clean.strip()}"

    def _demo_response(self, question: str, context: Dict) -> str:
        name = context.get("employee_name", "bạn")
        return self._format_response(
            f"Chào {name}, hiện AI đang ở chế độ demo.\n\n"
            f"Tôi hiểu bạn hỏi: \"{question}\"\n\n"
            f"Vui lòng cấu hình Gemini API Key để nhận phân tích chi tiết dựa trên 8 chỉ số của bạn.",
            question
        )

    def get_model_info(self) -> Dict:
        """Thông tin model hiện tại."""
        return {
            "active_model": self.active_model,
            "api_type": self.api_type,
            "is_demo": self.use_demo_mode,
            "priority": self.MODEL_PRIORITY.get(self.active_model, "N/A"),
            "valid_models_count": len(self.VALID_MODELS),
        }