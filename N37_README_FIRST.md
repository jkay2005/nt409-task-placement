# N37 — báo cáo bài lớn v1 L3/L4 (bản cuối)

Bản cuối dùng run `data/reference_results/phase7_hard/n36_report/run_20261210T225426028098Z/`, gồm `summary.json`, `per_case.csv` và `scenarios.csv`. Run này gộp N36/N37 với seed bổ sung N37b từ `data/reference_results/phase7_hard/n37b_seeds/`. Tạo bằng `python -m experiments.hard2_report`. Hash hình nằm trong `manifest.json` của run.

Hình cuối nằm ở `figures/n37/`:
- `n37_large.png` so sánh L3 8×4 (28 qubit) và L4 10×4 (34 qubit) với FF/BFD/MILP/RL và p=0 K=1024.
- `diagnose_4host.png` là hình chẩn đoán nguyên nhân trượt (run `n36_report/diagnose_20261211T001702494071Z/`).

`figures/n36/` và run `run_20261209T021504921080Z` được giữ nguyên làm bản tạm, không sửa.

Phạm vi:
- L3: COBYLA p1/p2 có 3 seed. Có góc chuyển p1/p2.
- L4: COBYLA p1 có 2 seed, góc chuyển p1/p2. COBYLA p2 không chạy.

Số và kiểm định mô tả: xem `N37_VALIDATION.md`.

Đây là mô phỏng cổ điển chính xác trong không gian con domain-wall (đối chiếu Aer ≤1e-10). Số qubit vẫn là N(M−1)+M. Không tuyên bố lợi thế lượng tử.
