# B2 — kiểm chứng vòng lặp có thử lại thứ tự host

Nguồn số: `data/reference_results/phase8_knapsack_b2/` — `variant_selection.json`, `dev/summary.json`, `dev_review.json`, `test/protocol.json`, `test/summary.json`, `test/per_case.csv`, `test/results.csv`. Cột B1 đọc từ `data/reference_results/phase8_knapsack_b/test/per_case.csv`; FF/BFD/RL từ `data/reference_results/phase7_hard/n36_report/run_20261210T225426028098Z/per_case.csv`. Tỉ lệ là tỉ lệ đạt số host MILP theo bài, mỗi bài trung bình 3 seed (0, 1, 2). Run `NOT_PLACED` tính là không đạt.

Trạng thái: dev 616/616, test 672/672 run `done`; không có run failed hay pending. Mọi nghiệm `PLACED` đều qua `src.placement.evaluate_placement`.

**Lưu ý phương pháp.** B2 được thiết kế sau khi đã xem kết quả test B1 (17/96 bài `NOT_PLACED`). Mọi lựa chọn chỉ dùng dev, nhưng bộ test không còn "chưa thấy". Kết quả test dưới đây là phân tích sau khi xem test, không phải xác nhận độc lập.

## 1. Chọn biến thể trên dev (88 bài, B-exact, không QAOA)

| Biến thể | Tỉ lệ | `NOT_PLACED` |
|---|---:|---:|
| `base` (B1) | 92,0% | 6 |
| `lookahead` | 96,6% | 2 |
| `largest` | 78,4% | 15 |
| **`retry`** | **98,9%** | **0** |

Chọn `retry` theo luật khóa trước (cao nhất, phải hơn hẳn `base`). Dev với `retry`, α=4, p1, 1024 shot: B2-exact, B2-p0 và B2-QAOA đều 98,9%; B2-QAOA so với B1-QAOA 6/0/82; trung bình 1,08 lần thử/run.

## 2. Giả thuyết trên test (96 bài 4 host)

Kiểm định dấu một phía theo cặp bài, bỏ hòa, α=0,05, Holm trên H1–H3.

| Giả thuyết | Thắng/thua/hòa | B2-QAOA / đối chứng | p | p Holm | Kết quả |
|---|---:|---:|---:|---:|---|
| H1: B2-QAOA > B1-QAOA | 15/0/81 | 94,8% / 79,2% | 3,1e-5 | 3,1e-5 | Đạt |
| H2: B2-QAOA > max(FF, BFD) | 38/3/55 | 94,8% / 58,3% | 5,2e-9 | 1,0e-8 | Đạt |
| H3: B2-QAOA > RL tốt nhất | 62/3/31 | 94,8% / 50,0% | 1,2e-15 | 3,7e-15 | Đạt |

## 3. Số mô tả trên test

| Phương pháp | Tỉ lệ | `NOT_PLACED` (run) |
|---|---:|---:|
| B2-exact | 96,9% | 2 / 96 |
| B2-p0, 1024 shot | 96,9% | 6 / 288 |
| **B2-QAOA p1, 1024 shot** | **94,8%** | 6 / 288 |
| B1-exact / B1-p0 / B1-QAOA | 81,3% / 81,3% / 79,2% | B1-QAOA 51 / 288 |
| FF-BFD tốt nhất / RL tốt nhất | 58,3% / 50,0% | |

B2-QAOA so với B2-p0: 0/2/94 (mô tả). B2-exact so với B1-exact: 15/0/81. B2-exact so với FF/BFD tốt nhất: 38/1/57.

| Cỡ | n | B2-exact / B2-QAOA / B2-p0 / B1-QAOA / FF-BFD tốt nhất / RL tốt nhất |
|---|---:|---|
| v2 S25 4×7 | 24 | 95,8 / 95,8 / 95,8 / 79,2 / 29,2 / 19,4 |
| v1 L3 4×8 | 24 | 100,0 / 91,7 / 100,0 / 79,2 / 75,0 / 66,7 |
| v2 L3 4×8 | 24 | 95,8 / 95,8 / 95,8 / 66,7 / 54,2 / 45,8 |
| v1 L4 4×10 | 24 | 95,8 / 95,8 / 95,8 / 91,7 / 75,0 / 68,1 |

Theo bẫy (chỉ biết sau MILP; B2-exact / B2-QAOA / B1-QAOA / FF-BFD tốt nhất / RL tốt nhất): có bẫy, 67 bài: 95,5 / 95,5 / 73,1 / 40,3 / 33,3; không bẫy, 29 bài: 100,0 / 93,1 / 93,1 / 100,0 / 88,5.

## 4. Bài B2-QAOA còn trượt (5 bài, 0/3 seed)

- `L3_0.6_pos_1180003`, `L3_0.6_pos_1180005`: B2-exact và B2-p0 đạt; QAOA trượt như ở B1. Nguyên nhân: QAOA dồn xác suất theo năng lượng QUBO, còn shot được chọn theo độ lấp; `retry` không chạy vì run đã `PLACED` (thừa host).
- `L4_0.75_pos_1260006`: mọi phương pháp B2 đặt đủ nhưng dùng 4 host (MILP 3); FF/BFD tốt nhất cũng trượt.
- `S25_0.9_anti_5080017`: `NOT_PLACED` sau 4 lần thử ở mọi phương pháp B2; FF/BFD tốt nhất cũng trượt.
- `L3_0.95_pos_5150006`: `NOT_PLACED` sau 4 lần thử; FF/BFD đạt. Đây là bài duy nhất FF/BFD hơn B2-exact.

`retry` chỉ sửa được `NOT_PLACED`. Bài đã đặt đủ nhưng thừa host (B2-QAOA: 9 run) không được thử lại.

## 5. Ngân sách và tài nguyên

- Trung bình 1,28 lần thử/run trên test (dev 1,08), tối đa 4.
- nfev trung bình mỗi run QAOA: 287 (B1: 223, tăng 29%); tối đa 1136.
- Thời gian: 0,20 s/run QAOA trung bình (CPU, statevector ≤10 qubit).
- Như B1, nfev là số lần tính kỳ vọng chính xác; trên phần cứng mỗi lần sẽ tốn thêm shot.

## 6. Kết luận

- Thử lại với thứ tự host xoay vòng sửa gần hết lỗi tham lam của B1: `NOT_PLACED` của QAOA giảm từ 51 xuống 6 run trên 288, tỉ lệ từ 79,2% lên 94,8%, không bài nào kém đi (15/0/81).
- B2 hơn FF/BFD tốt nhất và RL tốt nhất rõ rệt, nhất là trên bài có bẫy FF/BFD (95,5% so với 40,3%).
- Như B1, phần đóng góp là cổ điển: B2-exact và B2-p0 bằng nhau (96,9%) và cao hơn B2-QAOA; QAOA không thắng p0 bài nào. QAOA chỉ là bộ lấy mẫu đủ dùng.
- Giới hạn: test đã được xem trước khi thiết kế; ngân sách tăng khi phải thử lại; vẫn còn lệch giữa năng lượng QUBO và tiêu chí chọn shot.

Mô phỏng statevector cổ điển chính xác. Không có run trên phần cứng lượng tử. Không tuyên bố lợi thế lượng tử.
