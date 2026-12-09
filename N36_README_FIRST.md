# N36 — báo cáo kiểm chứng QAOA trên bộ bài khó mới

Chạy `python -m experiments.hard2_report` từ gốc repo. Lệnh chỉ đọc kết quả đã có, kiểm SHA256 theo manifest N36, tạo một thư mục `data/reference_results/phase7_hard/n36_report/run_<UTC>/` mới và sáu hình PNG 300 dpi cùng SVG trong `figures/n36/`. Nếu đầu ra tồn tại, lệnh từ chối ghi đè.

Nguồn số: `data/reference_results/phase7_hard/n36_report/run_20261209T021504921080Z/summary.json` và `hypotheses.json` cùng thư mục. `per_case.csv` giữ từng bài và các trạng thái pending; `scenarios.csv` chứa bảng kịch bản; `manifest.json` ghi SHA256 đầu vào và đầu ra.

N33c gợi ra giả thuyết QAOA có lợi ở ρ=0,9 với CPU/RAM tương quan nghịch. N36 kiểm chứng xác nhận trên 96 bài mới, seed mới: H1, H2, H4 không đạt; H3 đạt. Kiểm định khóa trước dùng valid_dw p2 COBYLA, trung bình ba seed mỗi bài, ghép cặp theo bài, kiểm định dấu một phía với α=0,05. Kết quả seed 0 là phân tích phụ. Xem `N36_VALIDATION.md` để đọc cả kết quả không đạt.

Đây là mô phỏng cổ điển chính xác trong không gian con domain-wall, đã đối chiếu Aer với sai số ≤1e-10. Số qubit báo cáo vẫn là N(M−1)+M. Không tuyên bố lợi thế lượng tử.
