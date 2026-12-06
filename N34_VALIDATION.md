# N34 — kiểm chứng khả năng chạy

Nguồn số: `data/reference_results/phase7_hard/comparison/run_20261206T024102638094Z/summary.json`, trường `n34`. Statevector lý thuyết dùng `16 × 2^n` byte; đây chỉ là bộ nhớ vector trạng thái, không gồm Python, circuit, cache và cấu trúc Aer [6].

| Cấp / mẫu | Qubit Q-DW-UP | Vector lý thuyết | Đo p2: giây/eval | RSS đỉnh p2 |
|---|---:|---:|---:|---:|
| L0 | 13 | 0,125 MiB | 0,0154 | 205,1 MiB |
| L1 | 15 | 0,5 MiB | 0,0188 | 208,5 MiB |
| L2 | 19 | 8 MiB | 0,1506 | 220,5 MiB |
| Synthetic | 24 | 256 MiB | 12,3921 | 466,4 MiB |
| Synthetic | 26 | 1.024 MiB | 53,8193 | 1.235,4 MiB |
| L3 | 28 | 4.096 MiB | BLOCKED | BLOCKED |

Q-std có 42/45/51/68/76 qubit ở L0–L4; Q-DW có 37/39/43/60/66. Chỉ Q-DW-UP (13/15/19/28/34) lọt trần 27 qubit ở L0–L2. Đo synthetic 26 qubit không chứng minh bài L3 28 qubit chạy được: vector lý thuyết đã 4 GiB, bằng trần toàn tiến trình. Codex chạy test chồng lên giai đoạn đầu của N33; thời gian N33 ở giai đoạn đó có thể hơi cao. N34 là phép đo riêng, thời gian phụ thuộc tải máy.

Hình liên quan: `figures/n34/tractability.png`, `figures/n33/pareto.png`, `difficulty_heatmap.png` (cùng tên `.svg`); biểu đồ qubit nền ở `figures/n32/qubits.png`.
