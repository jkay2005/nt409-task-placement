# N33b — RL trên bộ hard test

- Protocol: `data/reference_results/phase7_hard/n33b_rl/protocol.json`. Tập train gồm 600 bài sinh từ dải seed cố định; Linear Q, Double DQN và PPO, mỗi loại ba seed 70–72, mỗi lượt 300.000 bước. Các mô hình chấm trên cùng bộ test L0–L4; 100 lần random có mask cho mỗi bài.
- Kết quả thô: `n33b_rl/results.csv`, JSON train theo agent/seed, và `n33b_rl/train_cases.json` dưới cùng thư mục. Báo cáo gộp: `data/reference_results/phase7_hard/comparison/run_20261206T024102638094Z/combined.csv`, `summary.json`, `manifest.json`.
- Lệnh tạo báo cáo: `C:/Users/dotha/anaconda3/envs/quantumlab/python.exe -m experiments.hard_report`. Chỉ đọc kết quả. Không huấn luyện lại.
- Hình so sánh: `figures/n33/optimal_rate.png`, `feasibility.png`, `gap_ecdf.png`, `pareto.png` và bản SVG. Tham khảo bài toán placement [10], mô hình chuẩn MILP [12] và OR-Tools [5]; danh mục ở `NEN_CONG_THUC.md`.
