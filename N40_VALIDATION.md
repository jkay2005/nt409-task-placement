# N40 — xác nhận QAOA p2 với góc chuyển trên 288 bài mới

N39c là thử nghiệm mô tả. N40 khóa giả thuyết trước rồi chạy lại trên bộ bài chưa bước nào dùng. Câu hỏi chính: QAOA p2 dùng **một bộ góc chung**, không huấn luyện trên bài đích, có hơn lấy mẫu đều p=0 ở cùng số shot không?

## Thiết kế đã khóa (commit `2f265b1`, trước khi chạy)

- **Bộ bài**: `data/benchmarks/nt409_hard_v4`, 288 bài 4 host, cùng bộ sinh, luật nhận bài và cơ cấu nhóm như N39 nhưng gấp ba số bài. Seed từ 40.000.000, không trùng bài nào của v1–v3.
- **Cỡ mẫu**: lực kiểm định 0,87 nếu hiệu ứng yếu hơn N39c (22% thắng, 12% thua). Với 96 bài, con số này chỉ là 0,46.
- **Góc**: `[β₁, β₂, γ₁, γ₂] = [1,5457, 1,3836, 0,4925, 0,8570]`, lấy nguyên từ N39c, không chọn lại.
- **Solver**: vòng lặp của N38/N39 giữ nguyên, 1024 shot mỗi tập host, seed 0–2. QAOA và p=0 tốn cùng số shot cho mỗi tập host đã thử.
- **Kiểm định**: kiểm dấu một phía theo cặp bài, bỏ hòa, α = 0,05. Xét theo thứ tự: H2 chỉ tính khi H1 đạt, H3 chỉ tính khi H2 đạt.
- **Mã**: `experiments/hard7/confirm.py`. **Test**: `tests/test_n40_confirm.py`. **Kết quả**: `data/reference_results/phase8_decision/n40_transfer/`.

## Kết quả

288/288 bài chạy xong, không bài nào lỗi.

| Giả thuyết | Thắng/hòa/thua | Góc chuyển / đối chứng | p | Kết quả |
|---|---:|---:|---:|---|
| H1 (chính): > p=0, cùng vòng lặp và số shot | 81/182/25 | 70,1% / 60,9% | 2,2e-8 | Đạt |
| H2: > max(FF, BFD) | 96/163/29 | 70,1% / 55,6% | 7,1e-10 | Đạt |
| H3: > RL tốt nhất, max(DQN, PPO) | 123/149/16 | 70,1% / 49,8% | 6,2e-22 | Đạt |

Tỉ lệ ra đúng số host tối ưu. MILP là chuẩn chấm nên luôn 100%.

| Nhóm | Số bài | MILP | Duyệt hết | p=0 | QAOA p2 góc chuyển | FF/BFD tốt nhất | RL tốt nhất |
|---|---:|---:|---:|---:|---:|---:|---:|
| S25 (7×4) | 72 | 100% | 100% | 35,6% | 51,4% | 30,6% | 20,4% |
| L3H (8×4, ρ 0,9/0,95) | 72 | 100% | 100% | 48,1% | 58,3% | 43,1% | 38,0% |
| L3 (8×4, ρ 0,6–0,9) | 72 | 100% | 100% | 86,1% | 89,8% | 76,4% | 72,7% |
| L4 (10×4) | 72 | 100% | 100% | 73,6% | 81,0% | 72,2% | 68,1% |
| Tất cả | 288 | 100% | 100% | 60,9% | 70,1% | 55,6% | 49,8% |

## Phân tích phụ (mô tả)

- **Bỏ nhiễu lấy mẫu**: xác suất đạt tối ưu tính chính xác là 68,9% với góc chuyển và 60,6% với p=0, khớp số đo.
- **Khuếch đại** xác suất một shot khả thi so với phân bố đều: trung vị ×1,94, khoảng 10–90% là ×1,24–×2,63, lớn hơn 1 ở 97,6% của 502 tập host có nghiệm.
- **Tương đương shot**: p=0 cần 1.815 shot mỗi tập host để bằng góc chuyển với 1.024 shot.
- **Kiểu trượt**: 251/864 lượt NOT_FOUND và 7 lượt thừa một host. Với p=0 là 327 và 11.
- **Encoding**: 13/555 tập host có cực tiểu sai.
- **Khuếch đại theo cỡ bài** (phân tích sau khi thấy kết quả, trên tập k host):

| Số task × k | 7×4 | 8×3 | 8×4 | 10×3 | 10×4 |
|---|---:|---:|---:|---:|---:|
| Trung vị khuếch đại | ×1,81 | ×2,38 | ×1,78 | ×2,15 | ×1,43 |

## Chi phí chọn góc

Bộ góc tốn 32.240 lần đánh giá năng lượng, trả một lần: 21.776 lần của COBYLA p2 ở N38 và 10.464 lần khi chọn ở N39c. Nếu phần cứng cần S shot cho mỗi lần:

| | S = 100 | S = 1.024 |
|---|---:|---:|
| Chi phí một lần (shot) | 3,2 triệu | 33 triệu |
| p=0 nếu được chia thêm chi phí đó trên 288 bài | 91,2% | 99,3% |
| Số bài đích để hoàn vốn so với p=0 | khoảng 3.400 | khoảng 35.000 |

## Kết luận được phép nêu

- **Đã xác nhận**: ở cùng số shot trên bài đích, QAOA p2 với một bộ góc chung, không huấn luyện từng bài, đạt tối ưu nhiều hơn p=0, FF/BFD và RL trên họ bài này.
- **Độ lớn**: khoảng +9 điểm phần trăm so với p=0, tương đương p=0 được khoảng 1,8 lần số shot.

## Không được nêu

- Không phải lợi thế lượng tử. MILP và duyệt hết đều đạt 100% ở cỡ bài này, và rút gấp đôi mẫu ngẫu nhiên trên máy cổ điển gần như miễn phí.
- Nếu tính cả chi phí chọn góc thì trên 288 bài này p=0 vẫn thắng. Góc chuyển chỉ hoàn vốn khi dùng lại cho hàng nghìn bài.
- H2 và H3 so hai quy trình khác chi phí. FF/BFD chạy một lượt, còn vòng lặp rút ít nhất 1.024 mẫu. Riêng p=0 đã cao hơn FF/BFD và RL, nên phần đóng góp của QAOA chỉ đọc từ H1.
- Khuếch đại không tăng theo cỡ bài trong dữ liệu này. Cùng k = 4, nó giảm từ ×1,8 (7–8 task) xuống ×1,43 (10 task). Chưa có căn cứ để ngoại suy có lợi cho bài lớn.
- Nguồn góc và bài đích cùng một bộ sinh. Chưa kiểm tra trên phân phối khác, số host khác, hay có nhiễu phần cứng.
- N40 không chạy lại COBYLA từng bài. Nhận định "góc chuyển gần bằng COBYLA" vẫn chỉ là mô tả từ N39c.

## Ghi chú về hash

Khi checkout lại branch này, `checked()` của N38 và N39 báo `Frozen source changed`. Đã đối chiếu từng file: nội dung không đổi, chỉ khác ký tự xuống dòng, vì lúc khóa có file dùng LF và có file dùng CRLF. Không sửa protocol cũ. N40 đọc CRLF như LF khi tính hash nên không gặp lỗi này.

## Chạy lại

```
python -m unittest tests.test_n40_confirm
python -m experiments.hard7.confirm summarize
```

Các bước `build`, `baselines`, `freeze` từ chối ghi đè thư mục đã có. `run` bỏ qua bài đã có kết quả.
