"""
Email templates for PowerSight – Plain text, consistent format.
Chỉ giữ lại customer feedback và ba mẫu email nhân viên (khiếu nại, đề xuất, yêu cầu hỗ trợ).
"""

from datetime import datetime


class EmailTemplates:
    """Plain text email templates – uniform output style."""

    # ---------- NHÂN VIÊN GỬI QUẢN LÝ (3 BỐI CẢNH) ----------
    @staticmethod
    def employee_complaint(employee_name: str, employee_id: str,
                           manager_email: str, issue_description: str) -> str:
        """Email khiếu nại từ nhân viên."""
        current_date = datetime.now().strftime("%d/%m/%Y %H:%M")
        subject = f"KHIẾU NẠI từ {employee_name} ({employee_id})"
        body = (
            f"Kính gửi Quản lý,\n\n"
            f"Tôi là {employee_name} (Mã: {employee_id}), xin gửi khiếu nại sau:\n\n"
            f"{issue_description}\n\n"
            f"Thời gian gửi: {current_date}\n"
            f"Email phản hồi: {employee_id}@company.com\n\n"
            f"Mong nhận được phản hồi từ Quản lý.\n\n"
            f"Trân trọng,\n"
            f"{employee_name}"
        )
        return f"TIÊU ĐỀ: {subject}\n\n{body}"

    @staticmethod
    def employee_suggestion(employee_name: str, employee_id: str,
                            manager_email: str, issue_description: str) -> str:
        """Email đề xuất từ nhân viên."""
        current_date = datetime.now().strftime("%d/%m/%Y %H:%M")
        subject = f"ĐỀ XUẤT từ {employee_name} ({employee_id})"
        body = (
            f"Kính gửi Quản lý,\n\n"
            f"Tôi là {employee_name} (Mã: {employee_id}), xin đề xuất ý kiến sau:\n\n"
            f"{issue_description}\n\n"
            f"Thời gian gửi: {current_date}\n"
            f"Email phản hồi: {employee_id}@company.com\n\n"
            f"Rất mong Quản lý xem xét.\n\n"
            f"Trân trọng,\n"
            f"{employee_name}"
        )
        return f"TIÊU ĐỀ: {subject}\n\n{body}"

    @staticmethod
    def employee_request(employee_name: str, employee_id: str,
                         manager_email: str, issue_description: str) -> str:
        """Email yêu cầu hỗ trợ từ nhân viên."""
        current_date = datetime.now().strftime("%d/%m/%Y %H:%M")
        subject = f"YÊU CẦU HỖ TRỢ từ {employee_name} ({employee_id})"
        body = (
            f"Kính gửi Quản lý,\n\n"
            f"Tôi là {employee_name} (Mã: {employee_id}), cần hỗ trợ về vấn đề sau:\n\n"
            f"{issue_description}\n\n"
            f"Thời gian gửi: {current_date}\n"
            f"Email phản hồi: {employee_id}@company.com\n\n"
            f"Mong nhận được sự hỗ trợ sớm.\n\n"
            f"Trân trọng,\n"
            f"{employee_name}"
        )
        return f"TIÊU ĐỀ: {subject}\n\n{body}"

    # ---------- KHÁCH HÀNG (GIỮ LẠI) ----------
    @staticmethod
    def customer_feedback(employee_name: str, employee_id: str, customer_email: str) -> str:
        """Email gửi khách hàng lấy phản hồi về nhân viên."""
        current_date = datetime.now().strftime("%d/%m/%Y")
        subject = f"Phản hồi về nhân viên {employee_name} ({employee_id})"
        body = (
            f"Kính gửi Quý khách hàng,\n\n"
            f"Cảm ơn Quý khách đã sử dụng dịch vụ của PowerSight. Để nâng cao chất lượng phục vụ, "
            f"chúng tôi rất mong nhận được phản hồi của Quý khách về nhân viên đã hỗ trợ:\n\n"
            f"👤 Nhân viên: {employee_name}\n"
            f"🆔 Mã số: {employee_id}\n"
            f"📅 Ngày làm việc: {current_date}\n\n"
            f"Vui lòng trả lời email này với đánh giá của Quý khách (thang điểm 1-5) về các tiêu chí:\n"
            f"- Thái độ phục vụ\n"
            f"- Chuyên môn\n"
            f"- Giải quyết vấn đề\n"
            f"- Đúng hẹn\n\n"
            f"Mọi ý kiến đóng góp đều được bảo mật và giúp chúng tôi phục vụ tốt hơn.\n\n"
            f"Trân trọng,\n"
            f"Bộ phận Quản lý Chất lượng\n"
            f"PowerSight"
        )
        return f"TIÊU ĐỀ: {subject}\n\n{body}"