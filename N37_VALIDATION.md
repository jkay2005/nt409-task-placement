# N37 — đối chiếu bài lớn v1 (bản cuối, có seed N37b)

Nguồn số: `data/reference_results/phase7_hard/n36_report/run_20261210T225426028098Z/summary.json` (mục `n37`) và `per_case.csv`, lọc `benchmark == v1`. Run báo cáo cũ `run_20261209T021504921080Z` được giữ nguyên làm bản tạm. Mỗi cỡ có 24 bài. Các tỉ lệ dưới đây là trung bình theo bài; với COBYLA, mỗi bài lấy trung bình các seed trước.

Seed: L3 COBYLA p1/p2 có 3 seed (0, 1, 2). L4 COBYLA p1 có 2 seed (0, 1). Không có run pending hoặc failed. L4 COBYLA p2 không chạy.

| Chính sách | L3 8×4 (28 qubit) | L4 10×4 (34 qubit) |
|---|---:|---:|
| COBYLA p1 | 45,8% (72 run) | 41,7% (48 run) |
| COBYLA p2 | 48,6% (72 run) | Không chạy |
| Góc chuyển p1 | 50,0% | 41,7% |
| Góc chuyển p2 | 37,5% | 37,5% |
| FirstFit | 58,3% | 62,5% |
| BFD | 54,2% | 70,8% |
| FF/BFD tốt nhất theo bài | 75,0% | 75,0% |
| MILP | 100,0% | 100,0% |
| p=0, K=1024 | 41,3% | 38,7% |
| Linear Q | 55,6% | 48,6% |
| DQN | 58,3% | 61,1% |
| PPO | 51,4% | 55,6% |
| RL tốt nhất theo bài | 66,7% | 68,1% |
| Random có mask | 24,8% | 21,3% |

So sánh theo bài. Các so sánh này là **mô tả**, không phải giả thuyết khóa trước. Dùng kiểm định dấu hai phía; với L3, QAOA lấy COBYLA tốt hơn giữa p1/p2 theo từng bài.

| So sánh | n | Thắng/hòa/thua | QAOA / đối chứng | p | CI bootstrap 95% của chênh lệch |
|---|---:|---:|---:|---:|---|
| L3: QAOA so với FF/BFD tốt nhất | 24 | 3/13/8 | 61,1% / 75,0% | 0,227 | [−31,9; +4,2] điểm % |
| L3: QAOA so với RL tốt nhất | 24 | 4/12/8 | 61,1% / 66,7% | 0,388 | [−18,1; +8,3] điểm % |
| L3: p1 so với p2 | 24 | 6/11/7 | 45,8% / 48,6% | 1,000 | [−19,4; +13,9] điểm % |
| L4: QAOA p1 so với FF/BFD tốt nhất | 24 | 0/14/10 | 41,7% / 75,0% | 0,002 | [−50,0; −16,7] điểm % |
| L4: QAOA p1 so với RL tốt nhất | 24 | 1/12/11 | 41,7% / 68,1% | 0,006 | Xem `summary.json` |

Tài nguyên (đọc từ run JSON của N37b):
- L3 COBYLA p1: trung bình 39,0 s/run, tối đa 82,7 s, RSS khoảng 237 MiB.
- L3 COBYLA p2: trung bình 147,0 s/run, RSS khoảng 245 MiB.
- L4 COBYLA p1: trung bình 513,7 s/run, tối đa 1525,0 s, RSS khoảng 1722 MiB.
- Số theo seed 0 có trong `summary.json`, mục `resources`.

Kết luận:
- L3: QAOA thấp hơn FF/BFD và RL, nhưng chênh lệch chưa có ý nghĩa thống kê. p2 không hơn p1.
- L4: QAOA p1 thua rõ cả FF/BFD lẫn RL. Không bài nào QAOA hơn FF/BFD.
- Nguyên nhân trượt ở 4 host: xem mục chẩn đoán trong `N36_VALIDATION.md`.

Góc chuyển dùng bài nguồn ρ=0,6/0,75. Bẫy chỉ được xác định sau khi giải MILP. Mô phỏng là cổ điển chính xác trong không gian con domain-wall (khớp Aer ≤1e-10); số qubit vẫn là N(M−1)+M. Không tuyên bố lợi thế lượng tử.
