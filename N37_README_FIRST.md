# N37 — báo cáo bài lớn v1 L3/L4

Chạy `python -m experiments.hard2_report`; đọc `data/reference_results/phase7_hard/n36_report/run_20261209T021504921080Z/summary.json`, `per_case.csv` và `scenarios.csv`. Hình `figures/n36/n37_large.png` và `.svg` so sánh L3 8×4 (28 qubit), L4 10×4 (34 qubit) với N33 FF/BFD/MILP/RL và p=0 K=1024.

L3 có COBYLA p1/p2 và góc chuyển p1/p2. L4 có góc chuyển p1/p2; COBYLA p1 hoàn thành 7/24 bài, 17 bài còn pending; COBYLA p2 chưa chạy. Pending được giữ trong `per_case.csv`, không suy diễn thành kết quả. Xem `N37_VALIDATION.md`.

Đây là mô phỏng cổ điển chính xác trong không gian con domain-wall (đối chiếu Aer ≤1e-10). Số qubit vẫn là N(M−1)+M. Không tuyên bố lợi thế lượng tử.
