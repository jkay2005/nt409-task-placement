# N39 — kiểm chứng

Trạng thái: 384/384 run xong (4 tier × 96 bài, mỗi phương pháp ngẫu nhiên 3 seed), không có run failed hay BLOCKED. Nguồn số: `data/reference_results/phase8_decision/n39_qaoa/hypotheses.json`, `summary.json`, `results.csv`.

## Kiểm định khóa trước (QAOA p2, ghép cặp theo bài, kiểm định dấu một phía, α = 0,05, n = 96)

| Giả thuyết | Thắng/hòa/thua | QAOA p2 / đối chứng | p | Kết quả |
|---|---:|---:|---:|---|
| H1: > p=0 trong cùng vòng lặp | 29/60/7 | 71,5% / 61,5% | 1,6e-4 | Đạt |
| H2: > max(FF, BFD) | 27/60/9 | 71,5% / 56,3% | 2,0e-3 | Đạt |
| H3: > RL tốt nhất, max(DQN, PPO) | 46/42/8 | 71,5% / 50,0% | 6,9e-8 | Đạt |

## Tỉ lệ quyết định tối ưu theo nhóm

| Nhóm | Duyệt hết | p=0 | QAOA p1 | QAOA p2 | FF/BFD tốt nhất | RL tốt nhất |
|---|---:|---:|---:|---:|---:|---:|
| S25 (7×4, ρ 0,9/0,95) | 100% | 43,1% | 50,0% | 62,5% | 29,2% | 27,8% |
| L3H (8×4, ρ 0,9/0,95) | 100% | 36,1% | 27,8% | 47,2% | 37,5% | 26,4% |
| L3 (8×4, ρ 0,6–0,9) | 100% | 83,3% | 86,1% | 90,3% | 79,2% | 73,6% |
| L4 (10×4, ρ 0,6–0,9) | 100% | 83,3% | 84,7% | 86,1% | 79,2% | 72,2% |
| Tất cả | 100% | 61,5% | 62,2% | 71,5% | 56,3% | 50,0% |

## Phân tích phụ (mô tả)

- QAOA p2 so với p1: 26/65/5, p = 9,6e-5. QAOA p1 so với p=0: 14/72/10, p = 0,27. Kết quả lặp lại đúng N38: p1 không hơn lấy mẫu ngẫu nhiên, p2 thì hơn.
- Mọi lượt không tối ưu đều là NOT_FOUND, không có lượt nào dư host: p=0 có 111/288, QAOA p1 có 109/288, QAOA p2 có 82/288.
- Chẩn đoán encoding: 5 trong 169 tập host có nghiệm khả thi mang cực tiểu sai. Không ảnh hưởng quyết định.
- Chi phí mỗi bài: trung bình 1,21 lần chạy QAOA; 189 lần đánh giá (p1) và 241 lần đánh giá (p2). Tổng thời gian tier p2 khoảng 39 phút.

## Giới hạn bắt buộc nói

- Phần đóng góp riêng của QAOA là H1: +10 điểm phần trăm so với p=0. Bản thân vòng lặp có phép kiểm cổ điển và 1024 shot cho mỗi tập host đã giúp p=0 (61,5%) vượt FF/BFD (56,3%) và RL (50,0%). Vì vậy H2 và H3 là so sánh giữa hai *quy trình*, không phải bằng chứng QAOA hơn heuristic về chi phí. FF/BFD chạy một lượt; quy trình N39 rút ít nhất 1024 mẫu và có thể chạy QAOA nhiều lần.
- NOT_FOUND nghĩa là không có câu trả lời. FF/BFD và RL luôn trả về một lời giải (đúng, dư host hoặc không xếp được), còn N39 không có phương án dự phòng.
- Duyệt hết đạt 100% ở cỡ bài này. Kết quả chỉ nói về QAOA dùng làm bộ lấy mẫu khả thi, không nói về lợi ích thực tế.
- Mô phỏng cổ điển chính xác trong không gian con domain-wall, N(k−1) qubit mỗi bài con, không có phần cứng lượng tử. Không tuyên bố lợi thế lượng tử.
- RL dùng các policy đã train ở N33b trên bộ v1, không train lại cho các cỡ S25/L3H.
