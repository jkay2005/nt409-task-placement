# N33c — kiểm chứng baseline lấy mẫu

Nguồn số: `data/reference_results/phase7_hard/n33c_sampling_baseline/run_20261208T032151668063Z/summary.json`. Có 72 bài L0–L2; 24 bài mỗi cấp. Mỗi cache NPZ được tìm bằng chính khóa của `qaoa_campaign.classification` và kiểm SHA256 theo manifest N33. `sample_uniform` và `sample_valid_dw` là xác suất quyết định chính xác, không phải ước lượng Monte Carlo. QAOA là trung bình tỉ lệ quyết định qua 5 seed từng bài từ `combined.csv`; các chính sách khác cũng lấy trung bình từng bài trước khi lấy trung bình theo cấp. QAOA dùng QAOA [1], mã domain-wall [3].

## Tỉ lệ quyết định tối ưu, K=1024

| Chính sách | L0 | L1 | L2 |
|---|---:|---:|---:|
| sample_uniform | 44,80% | 54,69% | 38,62% |
| sample_valid_dw | 67,77% | 90,50% | 77,54% |
| qaoa_valid_dw p2 | 70,83% | 96,67% | 85,83% |
| qaoa_standard_x p2 | 46,67% | 81,67% | 77,50% |
| qaoa_valid_dw p1 | 70,00% | 91,67% | 84,17% |
| FirstFit | 62,50% | 79,17% | 75,00% |
| BFD | 54,17% | 75,00% | 70,83% |
| dqn | 58,33% | 72,22% | 69,44% |
| ppo | 55,56% | 66,67% | 77,78% |
| linear_q | 44,44% | 44,44% | 34,72% |
| random | 36,04% | 40,75% | 39,54% |

`qaoa_valid_dw p2` vượt `sample_valid_dw` ở cả L0, L1, L2; chênh lệch trung bình lần lượt +3,06, +6,17, +8,30 điểm phần trăm. `qaoa_standard_x p2` cũng vượt `sample_uniform` ở cả ba cấp. Đây là so sánh xác suất kỳ vọng sampler với kết quả 5 seed QAOA đã quan sát, không phải kiểm định ý nghĩa thống kê.

## Bẫy / không bẫy

| Cấp | Nhóm | sample_uniform | sample_valid_dw | qaoa_valid_dw p2 | qaoa_standard_x p2 |
|---|---|---:|---:|---:|---:|
| L0 | bẫy | 45,36% | 76,89% | 80,00% | 52,31% |
| L0 | không bẫy | 44,13% | 57,00% | 60,00% | 40,00% |
| L1 | bẫy | 40,87% | 83,90% | 93,33% | 71,11% |
| L1 | không bẫy | 62,99% | 94,46% | 98,67% | 88,00% |
| L2 | bẫy | 16,19% | 53,47% | 68,89% | 53,33% |
| L2 | không bẫy | 52,08% | 91,98% | 96,00% | 92,00% |

`qaoa_valid_dw p2` vượt `sample_valid_dw` theo trung bình ở từng nhóm bẫy và không bẫy của cả ba cấp. `qaoa_standard_x p2` thấp hơn `sample_uniform` ở L0 không bẫy; vượt ở năm nhóm còn lại.

## Ghép cặp từng bài: qaoa_valid_dw p2 trừ sample_valid_dw

| Cấp | Nhóm | Chênh lệch trung bình | QAOA cao hơn / bằng / thấp hơn |
|---|---|---:|---:|
| L0 | tất cả | +3,06 điểm % | 17 / 0 / 7 |
| L0 | bẫy | +3,11 điểm % | 10 / 0 / 3 |
| L0 | không bẫy | +3,00 điểm % | 7 / 0 / 4 |
| L1 | tất cả | +6,17 điểm % | 21 / 1 / 2 |
| L1 | bẫy | +9,44 điểm % | 8 / 0 / 1 |
| L1 | không bẫy | +4,21 điểm % | 13 / 1 / 1 |
| L2 | tất cả | +8,30 điểm % | 21 / 1 / 2 |
| L2 | bẫy | +15,42 điểm % | 8 / 0 / 1 |
| L2 | không bẫy | +4,02 điểm % | 13 / 1 / 1 |

“Bằng” nghĩa là sai khác tuyệt đối dưới `1e-9`. Hai sampler dùng cùng quy tắc chọn năng lượng tối thiểu sau 1024 mẫu; `sample_valid_dw` đã gần QAOA ở L0, nhưng QAOA vẫn cao hơn theo trung bình. `sample_valid_dw` có thể thua trên từng bài dù trung bình nhóm cao. Không suy rộng L3/L4 vì cache phân loại N33 chỉ phục vụ L0–L2.

## Bổ sung kiểm tra (Claude)

- Kiểm tra dấu (sign test hai phía) trên các cặp không hòa, theo thứ tự L0/L1/L2/gộp: p ≈ 0,064, 7·10⁻⁵, 7·10⁻⁵ và dưới 10⁻⁸ (59 cao hơn, 11 thấp hơn). Kiểm tra này chỉ để tham khảo, vì tỉ lệ QAOA của mỗi bài là trung bình 5 seed có nhiễu lấy mẫu, còn sampler được tính chính xác. Ở L0 chưa đủ bằng chứng ở mức 5%.
- Xác suất một shot trúng nghiệm tối ưu không tăng: `P_opt` trung bình của `qaoa_valid_dw` p2 là 0,061/0,059/0,059, còn trạng thái đầu valid_dw với p=0 (K=1) là 0,063/0,058/0,065. Phần hơn của QAOA nằm ở quyết định 1024 shot. QAOA dịch phân phối về phía các trạng thái năng lượng thấp, nên mẫu có năng lượng nhỏ nhất thường là nghiệm tối ưu hơn. QAOA không khuếch đại xác suất trúng nghiệm tối ưu trong một shot.
- Tôi đã tính lại độc lập `sample_uniform` và `sample_valid_dw` cho K=1 và K=1024 từ 72 file NPZ. Kết quả khớp với `summary.json` ở 3 chữ số thập phân.
