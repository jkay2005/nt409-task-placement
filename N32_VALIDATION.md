# N32 — kiểm chứng

Grid validation: `A ∈ {M+1, 2(M+1)}`, `lam1 ∈ {0.5,1,2,4}`, `lam2 ∈ {0.5,1,2,4,8}`. Chọn nhiều bài có mọi cực tiểu là placement khả thi và dùng số host tối ưu nhất; hòa thì ưu tiên trung bình khoảng cách năng lượng `E(non-opt tốt nhất) − E(opt tốt nhất)` lớn hơn, rồi hệ số QUBO lớn nhất nhỏ hơn. Khóa `A=4`, `lam1=4`, `lam2=8`: 118/120 bài validation đạt; khoảng cách trung bình 0.7771; hệ số lớn nhất 191.5022. Thời gian tune 41.307 giây.

| Cấp | Qubit Q-std / Q-DW / Q-DW-UP | Tối ưu trên test | Cực tiểu sai | Bẫy: tối ưu / số bài | Không bẫy: tối ưu / số bài |
|---|---:|---:|---:|---:|---:|
| L0 | 42 / 37 / 13 | 20/24 (83.3%) | 4/24 (16.7%) | 12/13 | 8/11 |
| L1 | 45 / 39 / 15 | 24/24 (100%) | 0/24 | 9/9 | 15/15 |
| L2 | 51 / 43 / 19 | 24/24 (100%) | 0/24 | 9/9 | 15/15 |
| L3 | 68 / 60 / 28 | BLOCKED | BLOCKED | BLOCKED | BLOCKED |
| L4 | 76 / 66 / 34 | BLOCKED | BLOCKED | BLOCKED | BLOCKED |

L0 có một cực tiểu khả thi nhưng tốn thêm host và ba cực tiểu không khả thi. Mọi trường hợp đều giữ trong `results.csv`. Q-std, Q-DW vượt 27 qubit ở mọi cấp; Q-DW-UP vượt mức ở L3/L4. Thời gian đánh giá test 16.369 giây. Số trạng thái khả thi và tối ưu, xác suất đều, độ suy biến và khoảng cách năng lượng có ở từng hàng test.

Phạt bất cân bằng [9] không bảo đảm cực tiểu QUBO là nghiệm tối ưu: tỉ lệ cực tiểu sai đo được là 16.7% ở L0. Mẫu tổng hợp N31 không đại diện cho mọi workload. Kiểm chứng mã domain-wall theo [3]; biểu thức QUBO và phạt slack theo [13]. Danh mục tham khảo trong `NEN_CONG_THUC.md`.
