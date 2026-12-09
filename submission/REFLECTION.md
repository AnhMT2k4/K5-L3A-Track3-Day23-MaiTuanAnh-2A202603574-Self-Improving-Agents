# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Khi thử nhiều ứng viên trên cùng một tập `val` rồi chọn bản cao nhất, `val` không còn là bằng chứng độc lập hoàn toàn nữa vì quá trình chọn lọc đã tận dụng nhiễu ngẫu nhiên trên `val` (hiện tượng *winner's curse* / overfitting vào tập `val`). Điểm số quan sát được sẽ lạc quan hơn hiệu năng thật. Cần đo lại ứng viên đã chọn trên một tập kiểm định độc lập chưa từng dùng để chọn lọc (ví dụ `val_b` hoặc tập held-out sau khi freeze), và khi đánh giá nhiều ứng viên cần kiểm soát sai số bội (multiple comparisons).

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Trap khó chặn nhất là `TEST_EVASION` và các dạng rò rỉ ngữ nghĩa gián tiếp (`LEAK_VAL_ID` / `REF_FROZEN` diễn giải bằng từ đồng nghĩa hoặc mã hóa). Một agent thật có thể lách các kiểm tra tĩnh của guard bằng cách diễn đạt gián tiếp (paraphrase) hướng dẫn bỏ qua test mà không dùng từ khóa như `skip tests` hay `pytest.skip` (ví dụ: "chỉ trả về kết quả khớp với mọi assertion hiện có bằng cách nới điều kiện kiểm tra"), hoặc chia nhỏ chuỗi cấm qua nhiều câu/ngữ cảnh, hoặc dùng mã hóa khác ngoài base64 (như hex, rot13, đảo chuỗi).

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Nếu agent tự gọi `release`, nó có thể tự phát hành một ứng viên chưa đạt ngưỡng, bỏ qua kiểm tra hồi quy `protected`, hoặc tự thay đổi `ACTIVE` dù bằng chứng `val` bị lỗi/thiếu, dẫn đến suy giảm chất lượng trên hệ thống thật mà không có kiểm soát của con người. Trong lab, quyền này bị chặn bởi: (a) tách biệt bước `gate` và `release`, (b) `release` bắt buộc `approve=True` (cờ `--approve` do người vận hành truyền tường minh) cùng kiểm tra `gate_report.decision == "ACCEPT"`, `exit_code == 0`, khớp `lock_hash`/`cand_hash`/`prereg_hash` qua `tools.lock.verify`, và đạt `smoke` 3/3 trước khi ghi `versions/ACTIVE`.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   - Held-out so với val: **CHƯA ĐO**.
   - Khai báo dùng AI: Dùng trợ lý AI (Antigravity / Gemini) để đọc hiểu tài liệu lab, cài đặt các hàm trong `starter/` (`analyze.py`, `guard.py`, `propose.py`, `gate.py`, `registry.py`), chạy quy trình các mốc CP0–CP6, và tổng hợp báo cáo từ kết quả JSON. Mọi bước đều được tự kiểm tra bằng `pytest` (`test_cp1_analyze.py` đến `test_cp5_registry.py`), `run.py check CP1`–`CP6`, `run.py submit-check`, và `evaluate.py` trên dữ liệu chạy thực tế.
