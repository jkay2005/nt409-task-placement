# N39c (thử nghiệm) — QAOA p2 với góc chuyển

Thử nghiệm mô tả, không có giả thuyết khóa trước. Câu hỏi: nếu không chạy COBYLA trên bài đích mà dùng một bộ góc p2 chung, QAOA có còn hơn p=0 ở **cùng chi phí trên bài đích** (1024 shot cuối) không?

- **Nguồn**: 109 bộ góc p2 mà COBYLA tìm được trên 96 bài N38. Chọn bộ có năng lượng kỳ vọng trung bình thấp nhất trên các bài N38, đo ở tập host đầu tiên mà vòng lặp thử. Không dùng nhãn. Việc chọn mất 683 giây, chỉ làm một lần.
- **Góc được chọn**: `[β₁, β₂, γ₁, γ₂] = [1,5457, 1,3836, 0,4925, 0,8570]`, lấy từ bài N38 `L3_0.9_pos_1220003`.
- **Đích**: 96 bài N39, cùng vòng lặp, seed 0–2, 1024 shot. Không huấn luyện trên bài đích.
- **Mã**: `experiments/hard6/transfer.py`. **Test**: `tests/test_n39c_transfer.py`. **Kết quả**: `data/reference_results/phase8_decision/n39c_transfer/`.

## Kết quả

| Nhóm | p=0 | QAOA p2 góc chuyển | QAOA p2 COBYLA |
|---|---:|---:|---:|
| S25 | 43,1% | 51,4% | 62,5% |
| L3H | 36,1% | 48,6% | 47,2% |
| L3 | 83,3% | 94,4% | 90,3% |
| L4 | 83,3% | 84,7% | 86,1% |
| Tất cả | 61,5% | 69,8% | 71,5% |

- Góc chuyển so với p=0: thắng/hòa/thua 25/62/9, p = 0,0045 (một phía, mô tả).
- Góc chuyển so với COBYLA: 13/69/14, p = 0,65, không khác biệt rõ.
- Xác suất một shot khả thi chia cho phân bố đều, trên các tập host đã thử: trung vị ×1,93; lớn hơn 1 ở 98% số tập.
- 87/288 lượt NOT_FOUND.

## Cách đọc

- Ở cùng chi phí trên bài đích, QAOA p2 với góc chuyển giữ được gần hết mức có lợi của COBYLA: khoảng +8 điểm so với p=0, khuếch đại khoảng ×1,9. Vì vậy kết luận "thua về chi phí" của N39b chỉ áp dụng cho QAOA huấn luyện riêng từng bài.
- Theo đường cong N39b, 69,8% tương đương p=0 với khoảng 1.900–2.000 shot. Mức có lợi là **hiệu quả mẫu khoảng ×2**, không phải tốc độ. Trên máy tính cổ điển, rút gấp đôi mẫu ngẫu nhiên gần như không tốn gì, còn mỗi shot lượng tử tốn hơn nhiều. Không tuyên bố lợi thế lượng tử.
- Nguồn và đích cùng một bộ sinh và cùng cơ cấu nhóm. Chưa biết góc chuyển có giữ được khi đổi cỡ bài hay đổi phân phối.
- Chưa biết mức khuếch đại có tăng theo cỡ bài không. Nếu nó giữ hằng số khoảng ×2 thì không bù được chi phí tăng theo hàm mũ.
- Đây là phân tích mô tả. Muốn thành kết quả thì phải khóa giả thuyết và chạy trên một bộ bài khác nữa.
