# N38 — kiểm chứng

Trạng thái: 384/384 run xong (4 tier × 96 bài), không có run failed hay BLOCKED. Mỗi phương pháp ngẫu nhiên chạy 3 seed. Nguồn số: `data/reference_results/phase8_decision/n38_qaoa/summary.json`, `hypotheses.json`, `results.csv`.

## Tính đúng của cách đặt bài toán

Khi thay QAOA bằng bộ giải duyệt hết, vòng lặp N38 cho đúng số host MILP trên 96/96 bài. Nghiệm trả về khả thi theo `src/placement.py` trên 96/96 bài. Duyệt mọi k từ 1 và mọi tập host, không dùng LB và không lọc, cũng cho cùng kết quả trên 96/96 bài. Nhãn MILP chỉ dùng để chấm sau khi chạy.

Đặc điểm bộ bài: 72/96 bài có tối ưu bằng M = 4. Với các bài này, câu hỏi thực chất là tìm một nghiệm khả thi trên đủ 4 host. Chỉ 32 bài v1 có LB = 3. Mọi bài có tối ưu bằng LB hoặc LB + 1.

## Kiểm định khóa trước (QAOA p1, ghép cặp theo bài, kiểm định dấu một phía, α = 0,05)

| Giả thuyết | Thắng/hòa/thua | N38 / đối chứng | p | Kết quả |
|---|---:|---:|---:|---|
| H1: > `valid_dw` COBYLA p1 của N36/N37 | 62/31/3 | 66,0% / 25,0% | 1,2e-15 | Đạt |
| H2: > p=0 trong cùng vòng lặp | 18/61/17 | 66,0% / 64,2% | 0,50 | Không đạt |
| H3: > max(FF, BFD) | 29/47/20 | 66,0% / 58,3% | 0,13 | Không đạt |

## Tỉ lệ quyết định tối ưu theo nhóm (trung bình 3 seed)

| Nhóm | Duyệt hết | p=0 | QAOA p1 | QAOA p2 | N36/N37 p1 | FF/BFD tốt nhất | RL tốt nhất |
|---|---:|---:|---:|---:|---:|---:|---:|
| v2 S25 | 100% | 34,7% | 44,4% | 55,6% | 0,0% | 29,2% | 19,4% |
| v2 L3 | 100% | 59,7% | 51,4% | 66,7% | 12,5% | 54,2% | 45,8% |
| v1 L3 | 100% | 84,7% | 91,7% | 91,7% | 45,8% | 75,0% | 66,7% |
| v1 L4 | 100% | 77,8% | 76,4% | 91,7% | 41,7% | 75,0% | 68,1% |
| Tất cả | 100% | 64,2% | 66,0% | 76,4% | 25,0% | 58,3% | 50,0% |

Cột N36/N37, FF/BFD và RL lấy từ `data/reference_results/phase7_hard/n36_report/run_20261210T225426028098Z/per_case.csv`. N36 v2 p1 chỉ có seed 0.

## Phân tích mô tả (không khóa trước, cần xác nhận trên bài mới)

- QAOA p2 so với p=0: 31/60/5, p = 6,5e-6. QAOA p2 so với p1: 28/60/8, p = 6,0e-4.
- QAOA p2 so với FF/BFD tốt nhất: 34/52/10, p = 1,9e-4. QAOA p2 so với RL tốt nhất: 47/47/2, p = 2,2e-12.
- Xác suất một shot khả thi, QAOA chia cho phân bố đều trên cùng tập host: trung vị ×1,03 với p1 và ×2,13 với p2. Ở p2, 100% số lượt thử có tỉ số > 1.
- Kiểu trượt trên 288 lượt (96 bài × 3 seed): p1 có 95 NOT_FOUND và 3 dư 1 host; p2 có 67 NOT_FOUND và 1 dư 1 host; p=0 có 99 NOT_FOUND và 4 dư 1 host. S25 khó nhất: p1 có 40/72 lượt NOT_FOUND.
- Chẩn đoán encoding: 6 trong 169 tập host có nghiệm khả thi mang cực tiểu sai. Không ảnh hưởng quyết định, vì mọi shot đều qua phép kiểm cổ điển.
- Chi phí: trung bình 1,14 lần chạy QAOA mỗi bài; 178 lần đánh giá (p1) và 227 lần đánh giá (p2) mỗi bài.

## Giới hạn bắt buộc nói

- H1 thay đổi hai thứ cùng lúc. Thứ nhất là cách đặt bài toán: bỏ qubit y và hạng Σy, tăng k từ LB. Thứ hai là luật nhận nghiệm: N38 nhận bất kỳ shot nào qua phép kiểm cổ điển, còn N36 lấy shot có năng lượng thấp nhất. Bằng chứng: p=0 tăng từ 22,4% (N36) lên 64,2% (N38) mà không có lớp lượng tử nào. Vì vậy phần lớn mức tăng của H1 đến từ vòng lặp và phép kiểm cổ điển, không phải từ QAOA.
- H2 là phép kiểm sạch cho đóng góp của QAOA. Ở p1, H2 không đạt.
- Tín hiệu p2 là phân tích hậu nghiệm, cần một bộ bài và seed mới với giả thuyết khóa trước.
- Đây là mô phỏng cổ điển chính xác trong không gian con domain-wall, không có slack và không có qubit y. Số qubit mỗi bài con là N(k−1). Không tuyên bố lợi thế lượng tử.
