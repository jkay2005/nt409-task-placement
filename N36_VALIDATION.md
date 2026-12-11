# N36 — kiểm chứng xác nhận trên 96 bài v2

Nguồn duy nhất cho các số trong tài liệu này: `data/reference_results/phase7_hard/n36_report/run_20261209T021504921080Z/summary.json` và `hypotheses.json`. Có 727 lượt QAOA hoàn thành, 0 thất bại, 17 lượt L4 COBYLA p1 đang chờ. Trong v2: 16 kịch bản, mỗi ô 6 bài, 73 bài có bẫy. QAOA p2 là trung bình optimal của seed 0,1,2 trên từng bài. FF/BFD tốt nhất lấy max trên từng bài; RL tốt nhất lấy max của trung bình DQN và PPO. p=0 là `sample_valid_dw`, K=1024, xác suất quyết định tối ưu.

## Giả thuyết khóa trước

| Kiểm định | n | Thắng / hòa / thua | QAOA / đối chứng | p một phía | Kết luận | Chênh lệch ghép cặp, CI bootstrap 95% |
|---|---:|---:|---:|---:|---|---:|
| H1: anti, QAOA > FF/BFD | 48 | 8 / 28 / 12 | 42,4% / 50,0% | 0,8684 | Không đạt | −7,6 điểm % [−21,5; +6,2] |
| H2: anti, QAOA > p=0 | 48 | 23 / 0 / 25 | 42,4% / 25,5% | 0,6673 | Không đạt | +16,9 điểm % [+9,6; +24,3] |
| H3: pos, QAOA ≤ FF/BFD | 48 | 5 / 27 / 16 | 46,5% / 66,7% | 0,0133 | Đạt | −20,1 điểm % [−33,3; −7,6] |
| H4: anti, QAOA > RL tốt nhất | 48 | 14 / 18 / 16 | 42,4% / 37,5% | 0,7077 | Không đạt | +4,9 điểm % [−6,2; +16,0] |

H3 dùng đuôi `less`; các hàng còn lại dùng `greater`. Hòa bị bỏ khỏi mẫu nhị thức, nhưng vẫn có trong n. Phân tích seed 0: H1 5/35/8, p=0,8666; H2 21/0/27, p=0,8438; H3 3/34/11, p=0,0287; H4 16/14/18, p=0,6962. CI là mô tả bổ sung, 10.000 bootstrap ghép cặp, seed 0; không phải kiểm định khóa trước. H2 có chênh lệch trung bình dương nhưng kiểm định dấu không đạt vì số bài thắng ít hơn số bài thua.

## 16 kịch bản v2: tỉ lệ tối ưu (%)

| Cỡ | ρ | Tương quan | n | Bẫy | QAOA p2 | FF/BFD | p=0 | RL tốt nhất | Random mask |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| L3 | 0,90 | anti | 6 | 4 | 11,1 | 66,7 | 7,6 | 38,9 | 21,8 |
| L3 | 0,90 | pos | 6 | 4 | 27,8 | 66,7 | 11,7 | 55,6 | 12,3 |
| L3 | 0,95 | anti | 6 | 5 | 27,8 | 33,3 | 3,4 | 44,4 | 15,7 |
| L3 | 0,95 | pos | 6 | 6 | 5,6 | 50,0 | 2,7 | 44,4 | 2,5 |
| S21 | 0,90 | anti | 6 | 4 | 83,3 | 50,0 | 66,8 | 72,2 | 33,8 |
| S21 | 0,90 | pos | 6 | 1 | 88,9 | 100,0 | 77,0 | 83,3 | 36,8 |
| S21 | 0,95 | anti | 6 | 3 | 94,4 | 83,3 | 43,2 | 44,4 | 23,3 |
| S21 | 0,95 | pos | 6 | 6 | 61,1 | 50,0 | 34,0 | 27,8 | 9,7 |
| S23 | 0,90 | anti | 6 | 5 | 88,9 | 100,0 | 63,2 | 44,4 | 31,0 |
| S23 | 0,90 | pos | 6 | 3 | 94,4 | 100,0 | 80,9 | 94,4 | 41,0 |
| S23 | 0,95 | anti | 6 | 5 | 33,3 | 50,0 | 16,3 | 22,2 | 9,2 |
| S23 | 0,95 | pos | 6 | 4 | 66,7 | 66,7 | 44,1 | 50,0 | 17,5 |
| S25 | 0,90 | anti | 6 | 6 | 0,0 | 16,7 | 2,0 | 16,7 | 4,8 |
| S25 | 0,90 | pos | 6 | 5 | 27,8 | 66,7 | 7,7 | 22,2 | 7,8 |
| S25 | 0,95 | anti | 6 | 6 | 0,0 | 0,0 | 1,0 | 16,7 | 2,5 |
| S25 | 0,95 | pos | 6 | 6 | 0,0 | 33,3 | 1,6 | 22,2 | 1,8 |

Các cột chính sách còn lại, gap số host, tính khả thi, thời gian, năng lượng kỳ vọng và tài nguyên nằm trong CSV/JSON. Mỗi ô chỉ có 6 bài: hàng kịch bản là xu hướng mô tả, không phải kiểm định ý nghĩa. Bẫy chỉ biết sau MILP. Tỉ lệ chấp nhận bài S25 là 24/2727; tỉ lệ cực tiểu sai của penalty không cân bằng là 12,5% ở S25 và 8,3% ở L3. Góc chuyển học từ bài nguồn ρ=0,6/0,75. Mô phỏng là cổ điển chính xác trong không gian con domain-wall (khớp Aer ≤1e-10); qubit vẫn tính N(M−1)+M. Không tuyên bố lợi thế lượng tử.

## Vì sao QAOA thua ở 4 host (chẩn đoán)

Đọc các run đã hoàn tất và cache domain-wall có sẵn; không chạy lại QAOA hoặc tạo cache.
So năng lượng thấp nhất của trạng thái tối ưu (`e_opt`) với trạng thái không tối ưu (`e_bad`): thấp hơn là E, hòa trong 1e-9 là E_tie; các run trượt còn lại là S.
OK là run chọn nghiệm tối ưu. Với mỗi run, O đánh dấu `p_opt` QAOA không vượt `p_opt` của p=0, K=1 trên cùng bài; O có thể đi cùng E hoặc S.
Xác suất trúng nghiệm tối ưu trong 1024 shot là `1-(1-p_opt)^1024`; MILP chỉ dùng làm nhãn oracle. Bảng là nhóm headline COBYLA p2 của v2 và COBYLA p1/p2 của v1.
Bản cuối (2026-12-11, có seed N37b): [groups.json](data/reference_results/phase7_hard/n36_report/diagnose_20261211T001702494071Z/groups.json); [chi tiết từng run](data/reference_results/phase7_hard/n36_report/diagnose_20261211T001702494071Z/per_run.csv); [hình](figures/n37/diagnose_4host.png). Run chẩn đoán tạm `diagnose_20261209T160831889697Z` và hình `figures/n36/diagnose_4host.png` được giữ nguyên.

| Cỡ | Host | Runs | OK | E | E_tie | S | O trong run trượt | Khuếch đại trung vị | Hit trung bình |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| S21 v2 p2 | 3 | 72 | 59 (81,9%) | 0 | 0 | 13 (18,1%) | 0,0% | 2,83 | 80,6% |
| S23 v2 p2 | 3 | 72 | 51 (70,8%) | 0 | 0 | 21 (29,2%) | 23,8% | 3,62 | 71,5% |
| S25 v2 p2 | 4 | 72 | 5 (6,9%) | 9 (12,5%) | 0 | 58 (80,6%) | 47,8% | 1,84 | 6,9% |
| L3 v2 p2 | 4 | 72 | 13 (18,1%) | 5 (6,9%) | 0 | 54 (75,0%) | 49,2% | 2,85 | 13,6% |
| L3 v1 p1 | 4 | 72 | 33 (45,8%) | 9 (12,5%) | 0 | 30 (41,7%) | 33,3% | 1,15 | 47,6% |
| L3 v1 p2 | 4 | 72 | 35 (48,6%) | 9 (12,5%) | 0 | 28 (38,9%) | 51,4% | 3,31 | 54,6% |
| L4 v1 p1 | 4 | 48 | 20 (41,7%) | 8 (16,7%) | 0 | 20 (41,7%) | 32,1% | 1,36 | 47,7% |

Trong nhóm 4 host, E chiếm 40/230 run trượt (17,4%); S chiếm 190/230 (82,6%); không có E_tie. Ở hai nhóm 3 host, 34 run trượt đều là S. Vậy phần lớn lần trượt ở 4 host là do lấy mẫu: trạng thái tối ưu có năng lượng thấp nhất nhưng 1024 shot không trúng. Khoảng 1/6 là do encoding: một trạng thái không tối ưu có năng lượng thấp hơn. Góc QAOA khuếch đại xác suất tối ưu theo trung vị ở mọi nhóm, nhưng O xuất hiện ở 32,1–51,4% run trượt của các nhóm 4 host, so với 0–23,8% ở 3 host.
