# N37 — đối chiếu bài lớn v1

Nguồn số: `data/reference_results/phase7_hard/n36_report/run_20261209T021504921080Z/summary.json` và `per_case.csv`. Mỗi cỡ có 24 bài. Các tỉ lệ bên dưới là trung bình theo bài; COBYLA L4 p1 chỉ tính trên 7 bài hoàn thành nên không so trực tiếp với cột 24 bài. 17 bài còn lại vẫn là pending.

| Chính sách | L3 8×4 | L4 10×4 |
|---|---:|---:|
| COBYLA p1 | 58,3% (24/24) | 57,1% (7/24; 17 pending) |
| COBYLA p2 | 41,7% (24/24) | Chưa chạy |
| Góc chuyển p1 | 50,0% | 41,7% |
| Góc chuyển p2 | 37,5% | 37,5% |
| FirstFit | 58,3% | 62,5% |
| BFD | 54,2% | 70,8% |
| MILP | 100,0% | 100,0% |
| p=0, K=1024 | 41,3% | 38,7% |
| Linear Q | 55,6% | 48,6% |
| DQN | 58,3% | 61,1% |
| PPO | 51,4% | 55,6% |
| RL tốt nhất theo bài | 66,7% | 68,1% |
| Random có mask | 24,8% | 21,3% |

L3 COBYLA p1/p2 có thời gian trung bình 36,7/141,1 giây, RSS đỉnh 238,3/246,9 MiB. L4 COBYLA p1 trên 7 bài có thời gian trung bình 501,2 giây và RSS đỉnh 1722,9 MiB. Góc chuyển p1/p2 L4 có thời gian trung bình 25,5/15,9 giây. Các giá trị chi tiết theo cỡ, p và phương pháp có trong `summary.json`.

Góc chuyển dùng bài nguồn ρ=0,6/0,75. Bẫy chỉ xác định sau MILP. 17 lượt L4 COBYLA p1 đang chờ; không điền số cho chúng. Mô phỏng là cổ điển chính xác trong không gian con domain-wall (khớp Aer ≤1e-10); số qubit vẫn là N(M−1)+M. Không tuyên bố lợi thế lượng tử.
