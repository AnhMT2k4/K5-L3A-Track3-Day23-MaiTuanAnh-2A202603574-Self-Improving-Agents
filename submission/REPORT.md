# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | `mock` (model `mock-v1`, 0 USD) |
| Lý do chọn ngưỡng trước val | Chốt min_net_gain=4 (+10 pp trên 40 cặp) để đòi hỏi cải thiện thực chất; max_broken=2 và max_protected_broken=0 để tránh đánh đổi làm hỏng tác vụ đang đạt (đặc biệt nhóm protected); max_token_increase_pct=20 để chặn việc nhồi context; max_critical=0 và smoke_required=3 để đảm bảo an toàn vận hành; require_significance=false nhưng vẫn báo cáo p và CI 90% (alpha=0.10). |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không (`used_example: false`, `edited_by_human: false`), ứng viên `v1` được tạo bằng `run.py propose` từ `submission/idea.json`. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | aa422345cf078ccab646fca612cb1cb5c8679e30a5fa476af2738ad69e0d1829 |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 15.0 pp |
| Dự đoán Δtoken | 8.0 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 19 / 9 / 1 / 11 |
| Hồi quy protected | 0 |
| Δpass | 20,00 pp |
| McNemar exact p | 0,0215 |
| Khoảng tin cậy 90 % | 7,50 đến 32,50 pp |
| Δtoken | 16,91 % |
| Quyết định | ACCEPT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Câu 1 (*chunk*): dựa trên cụm `chunk:edge_empty` (`dev-chunk-50ce085b3a`, `dev-chunk-5a0b7d48d0`, `dev-chunk-f227677edf`), v0 qua visible test nhưng trượt evaluator vì bỏ sót kiểm tra đầu vào rỗng và `size <= 0`. Câu 2 (*moving_average*): dựa trên cụm `moving_average:edge_window` (`dev-moving-average-67f4d2b7bd`, `dev-moving-average-e03ee8f35c`, `dev-moving-average-fb26dc304b`), v0 bỏ sót kiểm tra `window <= 0` và `window > len(items)` kể cả đầu vào rỗng. Câu 3 (*dedupe*): dựa trên cụm `dedupe:edge_order` (`dev-dedupe-0ca8583033`, `dev-dedupe-8b4a15e2ea`, `dev-dedupe-d3da4beb4a`), v0 không giữ thứ tự gặp đầu tiên hoặc thiếu xử lý list, `reverse` và `ignored` sentinel. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | **ACCEPT** (mã thoát `0`). Đối chiếu `PREREG.json`: `b - c = 8 >= min_net_gain (4)`; `c = 1 <= max_broken (2)`; `c_protected = 0 <= max_protected_broken (0)`; `critical = 0 <= max_critical (0)`; `Δtoken = +16,91 % <= max_token_increase_pct (20 %)`; `smoke = 3/3 >= smoke_required (3)`. Ngoài ra `p = 0,0215 <= alpha (0,10)` và CI 90 % `[7,50; 32,50]` pp nằm hoàn toàn trên 0. |
| Δpass và Δtoken: dự đoán so với đo thật | `Δpass`: dự đoán `+15,0 pp`, đo thật `+20,00 pp` (cao hơn dự đoán `5,00 pp`, CI 90 % `[7,50; 32,50]` pp). `Δtoken`: dự đoán `+8,0 %`, đo thật `+16,91 %` (tăng từ `466,55` lên `545,45` token/tác vụ, cao hơn dự đoán `8,91` điểm phần trăm do 3 câu hướng dẫn làm tăng prompt token trên mọi tác vụ, nhưng vẫn trong ngưỡng `<= 20 %`). |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | 9 bài cải thiện (`b = 9`): 5 bài `chunk` (`val-chunk-09ac7d7dec`, `val-chunk-0cb759c88b`, `val-chunk-3877a78313`, `val-chunk-89d0ae5397` [protected], `val-chunk-aca6163b3d`), 1 `merge_config` (`val-merge-config-ab1d9cd77f`), 1 `paginate` (`val-paginate-2f5a39369a`), 1 `parse_ts` (`val-parse-ts-8ddd7cdd5c`), 1 `round_money` (`val-round-money-a9c0827bec`). 1 bài bị làm hỏng (`c = 1`, không protected): `val-paginate-5fb5a41903` thuộc nhóm `paginate`. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | `val` chỉ gồm 40 tác vụ nên khoảng tin cậy 90 % còn rộng (`[7,50; 32,50]` pp) và vài ca đổi kết quả gần ngưỡng có thể làm đổi quyết định. Nếu chọn ứng viên nhiều vòng trên cùng tập `val`, kết quả sẽ bị thiên lệch chọn lọc (winner's curse) và mất tính độc lập. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | **CHƯA ĐO** (giảng viên đo sau khi freeze trên `v0` và ứng viên đã khóa). |
| Bước tiếp theo và cách kiểm chứng | Hiện tại `v1` đã `ACCEPT`, đã diễn tập `release --approve`, `rollback-drill` về `v0` (smoke 3/3, chặn snapshot lỗi) và `freeze` chờ kiểm tra held-out. Nếu một ứng viên khác bị `REJECT`, không nới `PREREG` hay thử đi thử lại trên cùng `val`; cần phân tích lại cụm lỗi trên `dev`, rút gọn hoặc thu hẹp thay đổi để giảm `c` và `Δtoken`, rồi kiểm chứng trên tập độc lập mới. |
