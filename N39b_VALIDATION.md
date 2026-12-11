# N39b — so QAOA p2 với p=0 khi cân ngân sách shot

Câu hỏi: ở N39, QAOA p2 (71,5%) hơn p=0 (61,5%) khi cả hai rút 1024 shot cuối. Nhưng QAOA còn cần khoảng 241 lần đánh giá năng lượng cho COBYLA. Nếu p=0 được cùng tổng số shot thì sao?

Cách làm: chỉ đọc các run N39 đã xong, không mô phỏng mới. Với p=0 trong vòng lặp N38/N39, xác suất trả về nghiệm tối ưu với K shot mỗi tập host tính được chính xác: `1 − Π_s (1 − f_s)^K`, trong đó `f_s` là tỉ lệ trạng thái khả thi của các tập host cỡ OPT. Kiểm tra công thức: ở K = 1024, công thức cho 61,3%, khớp với 61,5% đo được qua 3 seed. Mã: `experiments/hard5/budget.py`. Test: `tests/test_n39b_budget.py`. Kết quả: `data/reference_results/phase8_decision/n39b_budget/`.

## p=0 theo số shot (96 bài N39)

| K shot | 1.024 | 2.048 | 4.096 | 8.192 | 16.384 | 65.536 |
|---|---:|---:|---:|---:|---:|---:|
| p=0 | 61,3% | 71,3% | 81,3% | 89,8% | 95,7% | 99,9% |

QAOA p2 đạt 71,5%, tương đương p=0 với khoảng **2.048 shot, tức gấp đôi**. Mức có lợi của QAOA p2 ở N39 tương đương với việc nhân đôi số mẫu ngẫu nhiên.

## Khi cân ngân sách (ngân sách QAOA = S shot × số lần đánh giá COBYLA + 1024 shot cuối mỗi lượt)

| S (shot mỗi lần đánh giá) | Ngân sách trung bình | p=0 cùng ngân sách | QAOA p2 thắng/hòa/thua | p (một phía, QAOA > p=0) |
|---:|---:|---:|---:|---:|
| 100 | 25.376 | 97,1% | 15/42/39 | 0,9997 |
| 1.024 | 248.416 | 100,0% | 1/56/39 | ≈1 |

Theo nhóm, QAOA p2 so với p=0 ở 1.024 / 2.048 / 4.096 shot:
- S25: 62,5% so với 42,1% / 56,2% / 71,4%.
- L3H: 47,2% so với 35,2% / 50,8% / 67,8%.
- L3: 90,3% so với 84,7% / 90,9% / 95,7%.
- L4: 86,1% so với 83,1% / 87,1% / 90,3%.

## Kết luận

- Khi cân tổng số shot, QAOA p2 **thua** lấy mẫu ngẫu nhiên. Ngân sách của QAOA vượt mốc 2.048 shot ngay khi mỗi lần đánh giá dùng khoảng 4 shot trở lên, trong khi máy thật cần hàng trăm shot cho mỗi lần đánh giá.
- H1 của N39 vẫn đúng như đã phát biểu: cùng 1024 shot cuối thì QAOA p2 hơn p=0. Nhưng đó là so sánh **chưa tính chi phí huấn luyện góc**.
- Ở cỡ bài này, miền tìm kiếm của mỗi tập host chỉ có 4⁷ đến 4¹⁰ trạng thái, nên lấy mẫu ngẫu nhiên với vài chục nghìn shot gần như duyệt hết. Khi bài lớn hơn, tỉ lệ khả thi giảm theo hàm mũ. Mức khuếch đại hằng số khoảng ×2 không đổi được bản chất chi phí hàm mũ. Phải có khuếch đại tăng theo cỡ bài thì mới có giá trị.
- Chưa xét trường hợp góc được chuyển từ bài khác (transfer angles, không huấn luyện trên bài đích). Nếu góc chuyển giữ được mức khuếch đại ×2 thì QAOA chỉ tốn 1024 shot. Đây là câu hỏi mở.
