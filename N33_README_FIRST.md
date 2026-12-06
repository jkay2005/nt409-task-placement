# N33 — QAOA trên bộ hard test

- Protocol khóa tại `data/reference_results/phase7_hard/n33_qaoa/protocol.json`: Q-DW-UP, `standard_x` và `valid_dw`, p=1–3, năm seed, 1.024 shots, COBYLA tối đa 200 lượt, Aer statevector. p2 chạy đủ 72 bài L0–L2; p1 `valid_dw` cũng đủ 72 bài; p1/p2/p3 của hai biến thể trên 12 bài chọn trước. Nghiệm MILP chỉ dùng để chấm sau khi giải [1], [3], [5]–[7], [9].
- Chạy báo cáo từ gốc repo: `C:/Users/dotha/anaconda3/envs/quantumlab/python.exe -m experiments.hard_report`. Lệnh đọc kết quả đã khóa, tạo `comparison/run_<UTC>/` và `figures/n33/`; từ chối ghi đè. Không chạy huấn luyện hay QAOA.
- Kết quả: `data/reference_results/phase7_hard/comparison/run_20261206T024102638094Z/summary.json`. CSV gộp giữ cả lượt không khả thi, không tối ưu và BLOCKED. `manifest.json` ghi SHA256 nguồn và đầu ra; N33b không có manifest cho `results.csv`, nên chỉ ghi hash quan sát được.
- Hình PNG/SVG: `figures/n33/optimal_rate`, `win_tie_loss`, `gap_ecdf`, `feasibility`, `amplification`, `depth`, `pareto`, `difficulty_heatmap`. Hash hình: `figures/n33/figure_manifest.json`.

Tham khảo đánh số theo `NEN_CONG_THUC.md`. Bộ mã Q-DW-UP có giới hạn riêng: phạt bất cân bằng không bảo đảm mọi cực tiểu QUBO là nghiệm placement tối ưu [9]; xem N32.
