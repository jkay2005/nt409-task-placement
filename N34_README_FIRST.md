# N34 — giới hạn mô phỏng trên laptop

- Dữ liệu: `data/reference_results/phase7_hard/n34_tractability/run_20261205T200919755287Z/` (`results.csv`, `summary.json`, `manifest.json`). N34 đo Q-DW-UP tại L0–L2, thử synthetic 20–26 qubit, đếm số qubit của ba mã hóa.
- Kết luận đã đo và guard: bài lớn nhất chạy được là L2, 8 task × 3 host, Q-DW-UP 19 qubit, dưới 4 GiB và trần 27 qubit. L3 cần 28 qubit, bị `BLOCKED_QUBITS`. Đây là giới hạn của protocol/máy, không phải định lý bất khả thi.
- Báo cáo gộp đọc N34 vào `data/reference_results/phase7_hard/comparison/run_20261206T024102638094Z/summary.json` qua `python -m experiments.hard_report`. Tham khảo biểu diễn QUBO [13], QAOA [1] và Aer [6]; danh mục ở `NEN_CONG_THUC.md`.
