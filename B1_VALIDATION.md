# B1 — kiểm chứng hướng B (knapsack từng host)

Nguồn số: `data/reference_results/phase8_knapsack_b/` — `alpha_selection.json`, `dev/summary.json`, `config_selection.json`, `test/protocol.json`, `test/summary.json`, `test/per_case.csv`, `test/results.csv`. Baseline FF/BFD/RL và QAOA N36 đọc từ `data/reference_results/phase7_hard/n36_report/run_20261210T225426028098Z/per_case.csv`. Tỉ lệ là tỉ lệ đạt số host MILP theo bài; với phương pháp có seed, mỗi bài lấy trung bình 3 seed (0, 1, 2) trước. Run `NOT_PLACED` hay failed tính là không đạt.

Trạng thái: dev 3520/3520 run `done`, test 2112/2112 run `done`, không có run failed hay pending. Mọi nghiệm `PLACED` đều qua `src.placement.evaluate_placement`.

## 1. Chọn cấu hình trên dev (88 bài)

**α (Q1)**, không dùng QAOA hay nhãn MILP. Tiêu chí: trên quỹ đạo B-exact, ground state QUBO khả thi và có độ lấp bằng nghiệm knapsack tối ưu. 308 bước.

| α | 2 | 3 | **4** | 5 | 6 |
|---|---:|---:|---:|---:|---:|
| Ground state đúng | 46,8% | 55,5% | **72,4%** | 34,7% | 29,5% |
| Ground state khả thi | 97,1% | 89,9% | 75,6% | 36,0% | 29,5% |

Chọn α=4. Ở 24,4% số bước, ground state QUBO quá tải; bộ lọc CPU/RAM cổ điển là bắt buộc.

**p × shot (Q3, Q3b)**, α=4:

| Shot mỗi bước | p0 | QAOA p1 | QAOA p2 | QAOA p3 |
|---|---:|---:|---:|---:|
| 16 | 61,4% | 60,2% | 68,9% | 70,5% |
| 64 | 84,8% | 83,7% | 85,6% | 86,7% |
| 1024 | 92,8% | 92,8% | 90,9% | 91,3% |

B-exact và p0_cap (205.824 shot mỗi bước) đạt 92,0%. QAOA so với p0 cùng shot, thắng/thua/hòa theo bài, dấu một phía: 16 shot p3 25/10/53 (p=0,008), p2 22/11/55 (p=0,040), p1 14/15/59; 64 shot p3 13/6/69 (p=0,084); 1024 shot p1 hòa 88/88, p2 và p3 0/2/86.

Người dùng chọn **p1, 1024 shot** (`config_selection.json`): tỉ lệ dev cao nhất, cho H2/H3 nhiều cơ hội nhất. Đã biết trước khi chạy test rằng H1 gần như chắc chắn không đạt. Protocol test được commit (`372f359`) trước run test đầu tiên.

## 2. Giả thuyết khóa trước trên test (96 bài 4 host)

B-QAOA = p1, 1024 shot. Kiểm định dấu một phía theo cặp bài, bỏ hòa, α=0,05, Holm trên H1–H3.

| Giả thuyết | Thắng/thua/hòa | B-QAOA / đối chứng | p | p Holm | Kết quả |
|---|---:|---:|---:|---:|---|
| H1: B-QAOA > B-p0 (1024 shot) | 0/2/94 | 79,2% / 81,3% | 1,0 | 1,0 | Không đạt |
| H2: B-QAOA > max(FF, BFD) | 30/10/56 | 79,2% / 58,3% | 0,0011 | 0,0022 | **Đạt** |
| H3: B-QAOA > RL tốt nhất | 47/13/36 | 79,2% / 50,0% | 6,1e-6 | 1,8e-5 | **Đạt** |

## 3. Số mô tả trên test

| Phương pháp | Tỉ lệ |
|---|---:|
| B-exact (duyệt hết 2ⁿ mỗi bước) | 81,3% |
| B-p0_cap (205.824 shot mỗi bước) | 81,3% |
| B-p0, 1024 shot | 81,3% |
| **B-QAOA p1, 1024 shot** | **79,2%** |
| B-p0 / B-QAOA p1, 64 shot | 67,0% / 64,6% |
| B-p0 / B-QAOA p1, 16 shot | 34,4% / 42,0% |
| FirstFit / BFD / FF-BFD tốt nhất | 38,5% / 50,0% / 58,3% |
| Linear Q / DQN / PPO / RL tốt nhất | 33,7% / 40,6% / 36,5% / 50,0% |
| QAOA trực tiếp N36, COBYLA p1 (96 bài) | 25,0% |
| QAOA trực tiếp N36, COBYLA p2 (72 bài, L4 không chạy) | 24,5% |

Mô tả, không phải giả thuyết: B-exact so với FF/BFD tốt nhất 30/8/58 (p=0,0002); B-exact so với RL tốt nhất 47/11/38 (p=1,0e-6). B-QAOA so với B-p0 ở 16 shot 25/15/56 (p=0,077), ở 64 shot 15/24/57 (p=0,95).

**Theo cỡ bài** (B-exact / B-QAOA / B-p0 / FF-BFD tốt nhất / RL tốt nhất; thắng/hòa/thua của B-QAOA):

| Cỡ | n | Tỉ lệ | B-QAOA vs FF/BFD | B-QAOA vs RL |
|---|---:|---|---:|---:|
| v2 S25 4×7 | 24 | 79,2 / 79,2 / 79,2 / 29,2 / 19,4 | 14/8/2 | 19/1/4 |
| v1 L3 4×8 | 24 | 87,5 / 79,2 / 87,5 / 75,0 / 66,7 | 6/13/5 | 8/13/3 |
| v2 L3 4×8 | 24 | 66,7 / 66,7 / 66,7 / 54,2 / 45,8 | 5/17/2 | 11/8/5 |
| v1 L4 4×10 | 24 | 91,7 / 91,7 / 91,7 / 75,0 / 68,1 | 5/18/1 | 9/14/1 |

**Theo nhóm** (B-exact / B-QAOA / FF-BFD tốt nhất / RL tốt nhất; bẫy chỉ biết sau MILP, dùng để phân tích hậu nghiệm):

| Nhóm | n | Tỉ lệ |
|---|---:|---|
| Tương quan nghịch (anti) | 48 | 77,1 / 77,1 / 54,2 / 47,2 |
| Tương quan cùng chiều (pos) | 48 | 85,4 / 81,2 / 62,5 / 52,8 |
| Có bẫy FF/BFD | 67 | 73,1 / 73,1 / 40,3 / 33,3 |
| Không bẫy | 29 | 100,0 / 93,1 / 100,0 / 88,5 |
| ρ=0,60 | 16 | 100,0 / 87,5 / 93,8 / 97,9 |
| ρ=0,75 | 16 | 93,8 / 93,8 / 56,2 / 54,2 |
| ρ=0,90 | 40 | 75,0 / 75,0 / 62,5 / 40,0 |
| ρ=0,95 | 24 | 70,8 / 70,8 / 29,2 / 31,9 |

## 4. Phân tích trượt

- **B-exact trượt 18/96 bài**: 17 `NOT_PLACED`, 1 bài đặt đủ nhưng dùng thừa host. 17/18 bài có nghiệm MILP cần đủ 4 host. Lấp đầy host đầu theo độ đầy tổng để lại nhóm task lệch tài nguyên, không vừa các host sau. Trên dev, B-exact trượt 6/88 bài.
- **B-QAOA**: 288 run, 51 `NOT_PLACED` (đúng 17 bài trên × 3 seed), 9 run đặt đủ nhưng thừa host. Fallback trung bình 0,00 lần/run ở 1024 shot, 0,11 ở 16 shot.
- **QAOA kém B-exact ở 2 bài** (`L3_0.6_pos_1180003`, `L3_0.6_pos_1180005`): 0/3 seed so với B-exact và B-p0 đạt. QAOA dồn xác suất về năng lượng thấp của QUBO, nhưng shot được chọn theo độ lấp; ở α=4 hai tiêu chí này trùng nhau ở 72% số bước trên dev.
- **FF/BFD hơn B-QAOA ở 10 bài**, trong đó 8 bài B-exact cũng trượt: giới hạn của vòng lặp tham lam, không phải của QAOA.

## 5. Tài nguyên

QAOA p1 trên test: trung bình 0,15 s/run, tối đa 0,36 s (CPU, statevector 2ⁿ, n ≤ 10). Trung bình 223 lần đánh giá năng lượng mỗi run (cộng mọi bước). Các lần đánh giá dùng kỳ vọng chính xác, không tốn shot; trên phần cứng, mỗi lần sẽ cần thêm shot. Vì vậy "1024 shot" chỉ là ngân sách lấy mẫu cuối.

## 6. Kết luận

- Chia bài min-host thành chuỗi knapsack từng host cho kết quả tốt hơn FF/BFD và RL tốt nhất trên 96 bài 4 host khó (H2, H3 đạt), và hơn QAOA trực tiếp N36/N37 (79,2% so với 25,0%).
- Lợi thế này đến từ **cách chia bài cổ điển**. B-exact và B-p0 đạt đúng bằng nhau (81,3%); ở 1024 shot QAOA không thắng p0 bài nào (H1 không đạt). QAOA chỉ là bộ lấy mẫu đủ dùng trong vòng lặp.
- Ở ít shot, QAOA có tín hiệu hơn p0 (dev p3/16 shot: 25/10/53; test p1/16 shot: 25/15/56, mô tả), nhưng tỉ lệ tuyệt đối thấp và không được kiểm định trên test.
- Hạn chế chính: tham lam theo host (17/96 bài `NOT_PLACED`), lệch giữa năng lượng QUBO và tiêu chí chọn shot, chi phí huấn luyện không tính vào shot.

Mô phỏng statevector cổ điển chính xác, đối chiếu Qiskit `Statevector` ≤1e-10 trong `tests/test_b_knapsack.py`. Không có run trên phần cứng lượng tử. Không tuyên bố lợi thế lượng tử.
