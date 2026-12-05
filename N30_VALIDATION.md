# Notebook 30: nhật ký kiểm chứng RL 5×3

## B0. Môi trường

- Env conda `quantumlab`, Python 3.12.15. Đã thêm pandas 3.0.6, qiskit-optimization 0.7.0, ortools 9.15.6755, torch 2.15.0+cpu. Không gói có sẵn nào đổi version.
- Full test trước khi viết code RL: 211 test, 198 đạt, 13 không đạt.
  - 1 test lỗi encoding của console, đạt khi đặt `PYTHONUTF8=1`.
  - 6 test shot-noise bị chốt RAM 4 GiB chặn (máy còn khoảng 3.5 GiB).
  - 6 test domain-wall: đọc code thấy cũng đi qua chốt RAM này. Chưa chạy lại với đủ RAM nên chưa xác nhận.
- Runtime khác lock của N29 (qiskit 2.6.0 so với 2.5.2, aer 0.18.0 so với 0.17.2).

## B1. Môi trường MDP

Code: `experiments/rl_5x3/env.py`. Test: `tests/test_rl_5x3.py` (5 test đạt). Hình: `data/reference_results/phase6_rl5x3/figures/b1_episode.png`.

**Làm gì.** Biến bài toán thành trò chơi tối đa 5 bước. Mỗi bước chọn một cặp (task, host) trong 15 cặp. Cặp không đủ CPU/RAM hoặc task đã đặt bị chặn. Bật host mới bị trừ 1 điểm, kẹt giữa chừng bị trừ thêm 4 điểm.

**Vì sao thưởng như vậy.** Xếp đủ 5 task thì tổng điểm bằng đúng âm số host đã bật, nên điểm cao nhất là dùng ít host nhất. Kẹt luôn nhận tối đa -5, thấp hơn nghiệm hợp lệ tệ nhất (-3).

**Vì sao chọn cả task lẫn host.** Trên `v5x3_2`, tổng RAM cần là 8 và tổng RAM có cũng là 8, nên không được lãng phí đơn vị RAM nào.
- FirstFit đặt T0 (1 CPU, 3 RAM) vào H1. H1 hết RAM khi còn thừa 2 CPU, nên CPU còn lại không đủ cho các task sau.
- BFD đặt T1 (2 CPU, 1 RAM) vào H0. H0 hết CPU khi còn thừa 1 RAM, nên RAM còn lại không đủ.

**Kiểm chứng.** Với cả 4 frozen case, env khớp `evaluate_placement` trên đủ 243 assignment, và tập nghiệm tới được qua mọi chuỗi hành động hợp lệ bằng đúng tập nghiệm khả thi.

**Mốc ngẫu nhiên (tính chính xác, không lấy mẫu).** Policy chọn đều trong các hành động hợp lệ:

| Case | P_valid | P_opt |
|---|---:|---:|
| a3_dev_n5 | 1.0000 | 0.0682 |
| v5x3_1 | 1.0000 | 0.0341 |
| v5x3_2 | 0.0651 | 0.0651 |
| v5x3_3 | 0.5700 | 0.5700 |

Action mask tự nó đã cho P_valid cao. Chỉ phần vượt mốc này mới là thứ RL học được.

## B2. Dữ liệu huấn luyện và đánh giá

Code: `experiments/rl_5x3/data.py`. Dữ liệu: `data/benchmarks/nt409_rl5x3_v1/splits.json` (khóa bằng hash). Hình: `data/reference_results/phase6_rl5x3/figures/b2_data.png`.

**Làm gì.** Liệt kê mọi bài 5×3 với nhu cầu 1 đến 3 và dung lượng 2 đến 4, rồi chia thành: train 1.600, tune 80 (chỉnh tham số), held-out 80 (chấm cuối), negative 2 (vô nghiệm). Ba tập đầu chia đều 4 nhóm: optimum 2 hoặc 3, chặt hoặc lỏng.

**Vì sao dung lượng đến 4.** Với dung lượng 2 đến 3 chỉ còn 397 bài khác nhau, trong đó 17 bài có optimum 2.

**Lỗi đã phát hiện và sửa.** Bản chia đầu tiên chỉ loại bài trùng con số. Khi kiểm lại, 63/80 bài held-out có cùng tập nghiệm khả thi với một bài train (sau khi đổi tên task/host), và train chứa 53 bài cùng cấu trúc với `v5x3_2`. Bản hiện tại chia theo cấu trúc: không cấu trúc nào chung giữa train, tune, held-out và 7 bài lịch sử (4 frozen case, `a3_test_n5_1..3`). Đã đo lại bằng code độc lập với `data.py`.

**Hệ quả cần nói rõ.** Mọi bài chỉ có một nghiệm dạng 2-2-1 đều cùng cấu trúc với `v5x3_2` nên bị loại. Train chỉ còn 1 bài có đúng một nghiệm. `v5x3_2` vì vậy là phép thử ngoài phân bố, RL có thể không giải được. Luật này chốt trước khi train và không đổi sau khi xem kết quả.

**Heuristic trên tập tune (80 bài).** FirstFit: 75 hợp lệ, 52 tối ưu. BFD: 72 hợp lệ, 40 tối ưu. Nhóm optimum 2 chặt là chỗ yếu nhất (FirstFit 4/20, BFD 0/20).

## B3. Ba thuật toán RL

Code: `experiments/rl_5x3/agents.py`, `experiments/rl_5x3/pilot.py`. Kết quả chạy thử: `data/reference_results/phase6_rl5x3/pilot/pilot.json`. Hình: `data/reference_results/phase6_rl5x3/figures/b3_pilot.png`.

**Ba cách học.**
- Linear Q: chấm điểm mỗi cặp (task, host) bằng tổng có trọng số của 14 đặc trưng, học trọng số từ phần thưởng.
- Double DQN: mạng nơ-ron nhận 45 số mô tả trạng thái, dự đoán điểm của 15 hành động.
- PPO: mạng nơ-ron xuất xác suất cho 15 hành động, tăng xác suất của hành động cho kết quả tốt hơn dự kiến.

**Khác plan gốc.** Hệ số chiết khấu là 1.0 thay vì 0.99, để tổng thưởng đúng bằng âm số host. Linear Q có đặc trưng nhìn trước một bước, hai mạng nơ-ron thì không, nên đây không phải so sánh thuần về thuật toán học.

**Chạy thử (1 seed, 100.000 bước, tham số mặc định, 80 bài tune).**

| Phương pháp | Hợp lệ | Tối ưu | Tối ưu theo nhóm (2 chặt / 2 lỏng / 3 chặt / 3 lỏng, mỗi nhóm 20) |
|---|---:|---:|---|
| Linear Q | 92.5% | 77.5% | 10 / 18 / 14 / 20 |
| Double DQN | 93.75% | 77.5% | 10 / 17 / 15 / 20 |
| PPO | 85% | 60% | 5 / 12 / 11 / 20 |
| FirstFit | 93.75% | 65% | 4 / 13 / 16 / 19 |
| BFD | 90% | 50% | 0 / 8 / 14 / 18 |
| Ngẫu nhiên có mask | 77.4% | 34.4% | |

**Linear Q học được gì.** Trọng số âm lớn nhất (-9.49) là "nước đi này làm task khác hết chỗ", trọng số dương lớn nhất (+5.86) là "còn dư dung lượng sau nước đi".

**Lỗi đã phát hiện và sửa.** Bản đầu ghi tham số vào file kết quả nhưng không dùng chúng khi train. Đã sửa. 60 dòng kết quả sau khi sửa giống hệt trước.

**Chưa kết luận được.** Mới 1 seed và chưa chỉnh tham số. Thời gian trong `pilot.json` tính cả lúc chấm điểm, nên chưa dùng để so tốc độ.

## B4. Chỉnh tham số

Code: `experiments/rl_5x3/tune.py`. Kết quả: `data/reference_results/phase6_rl5x3/tuning/tuning.json` và `tuning/runs/` (42 lượt). Tham số đã khóa: `data/benchmarks/nt409_rl5x3_v1/protocol.json`. Hình: `data/reference_results/phase6_rl5x3/figures/b4_tuning.png`.

**Làm gì.** Mỗi thuật toán thử 8 bộ tham số (3 tham số, mỗi tham số 2 giá trị), mỗi lượt 300.000 bước.
- Vòng 1: seed 70, cả 8 bộ.
- Vòng 2: bộ mặc định và 2 bộ tốt nhất còn lại, chạy thêm seed 60 và 61. Chỉ hai seed này quyết định bộ thắng, vì seed 70 đã dùng để chọn vào vòng 2.

Lưới tham số và luật chọn được viết trước khi chạy. Học trên `train`, chấm trên 80 bài `tune`, luôn chấm model cuối. Không dùng `heldout`, `negative`, `v5x3_*`.

**Kết quả (số bài tối ưu trên 80, seed 60 / 61).**

| Thuật toán | Mặc định | Bộ được chọn | Tham số được chọn |
|---|---:|---:|---|
| Linear Q | 54 / 58 | 57 / 60 | `linear_lr` 0.01, `epsilon_end` 0.2 |
| Double DQN | 60 / 64 | 67 / 65 | `dqn_lr` 0.0003, `dqn_update_every` 1 |
| PPO | 49 / 51 | 63 / 54 | `ppo_lr` 0.001, `ppo_entropy` 0.001, `ppo_epochs` 10 |
| FirstFit | 52 | | |

**Đọc kết quả.**
- PPO được lợi nhiều nhất (tổng 100 lên 117), nhưng hai seed lệch nhau 9 bài, nên PPO còn thiếu ổn định.
- Linear Q chỉ tăng từ 112 lên 117. Chênh lệch này nhỏ so với dao động giữa các seed.
- Linear Q học lâu hơn không tốt hơn: bộ được chọn, seed 61, đạt 66 bài ở bước 175.000 rồi còn 60 ở bước 300.000. Vẫn giữ luật chấm model cuối đã chốt, không chọn điểm cao nhất sau khi xem kết quả.
- `a3_dev_n5` chỉ được ghi lại, không dùng để chọn.

**Chưa kết luận được.** Các số này đo trên tập đã dùng để chọn tham số nên hơi lạc quan. So sánh chính thức là B6, trên `heldout`. Hai seed cho mỗi bộ ở vòng 2 là ít.

**Sự cố.** Máy bị khởi động lại giữa chừng khi đã xong 10 lượt. 10 lượt này được dùng lại, 32 lượt còn lại chạy tiếp. Hash của code, dữ liệu và tham số được kiểm trước khi dùng lại.

## B5. Huấn luyện chính thức

Code: `experiments/rl_5x3/official.py`. Kết quả: `data/reference_results/phase6_rl5x3/official/` (`training.json`, 15 file JSON và 15 model `.pt`). Hình: `data/reference_results/phase6_rl5x3/figures/b5_learning.png`.

**Làm gì.** Train 3 thuật toán với tham số đã khóa ở B4, mỗi thuật toán 5 seed (70 đến 74), mỗi lượt 300.000 bước. Lưu model cuối của từng lượt để dùng ở B6.

**Vì sao 5 seed.** Kết quả RL phụ thuộc số ngẫu nhiên ban đầu. Chạy 5 lần cho thấy kết quả dao động bao nhiêu, thay vì chỉ báo lần may mắn nhất.

**Kết quả trên 80 bài `tune` (FirstFit: 52 tối ưu).**

| Thuật toán | Số bài tối ưu, seed 70 đến 74 | Trung vị | Thời gian train mỗi lượt |
|---|---|---:|---:|
| Double DQN | 65, 65, 62, 70, 66 | 65 (81.25%) | khoảng 22 phút |
| PPO | 62, 65, 63, 59, 59 | 62 (77.5%) | khoảng 6 phút |
| Linear Q | 60, 58, 57, 57, 60 | 58 (72.5%) | khoảng 11 phút |

Cả 15 lượt đều hơn FirstFit trên tập này. Thời gian đo khi chạy 4 tiến trình song song, đã trừ thời gian chấm điểm.

**Đọc đường học.** PPO bắt đầu dưới FirstFit, đuổi kịp ở khoảng 75.000 bước. Double DQN tăng dần. Linear Q gần như đạt mức của nó ngay từ 25.000 bước, vì 14 đặc trưng cho sẵn phần lớn thông tin cần thiết, rồi không tiến thêm.

**Kiểm chứng.** Cả ba lượt seed 70 cho đường học giống hệt B4. Nạp lại 15 model đã lưu và chấm lại cho đúng số bài tối ưu đã ghi.

**Chưa kết luận được.** Tập `tune` đã dùng để chọn tham số. So sánh chính thức với FirstFit, BFD, MILP và QAOA là B6.

## B6. Đánh giá cuối

Code: `experiments/rl_5x3/evaluate.py`. Kết quả: `data/reference_results/phase6_rl5x3/evaluation/` (`results.json`, `heldout_comparison.csv`, `frozen_comparison.csv`). Hình: `figures/b6_heldout.png`, `b6_frozen.png`, `b6_probability.png`, `b6_v5x3_2_trace.png`, `b6_time.png`.

**Làm gì.** Chấm 15 model đã train (không train lại) trên ba nhóm bài:
- 80 bài held-out, chưa từng dùng khi train hay chỉnh tham số.
- 4 bài cố định của N26 đến N29, đặt cạnh QAOA.
- 2 bài vô nghiệm.

Trước khi chấm, hash của model và protocol được kiểm. Mọi nghiệm được kiểm lại bằng `evaluate_placement`. Kết quả FirstFit/BFD/MILP trên 4 bài khớp file của N29. Các con số chính được tính lại bằng một script độc lập và khớp.

**Held-out (80 bài).**

| Phương pháp | Tối ưu | Hợp lệ | Khoảng tin cậy 95% | Tối ưu theo nhóm (2 chặt / 2 lỏng / 3 chặt / 3 lỏng, mỗi nhóm 20) |
|---|---:|---:|---|---|
| MILP | 80 | 80 | | 20 / 20 / 20 / 20 |
| Linear Q (trung bình 5 seed) | 62.0 (77.5%) | 74.0 | 68.8 đến 85.7% | 8.6 / 18.4 / 16.2 / 18.8 |
| Double DQN | 61.4 (76.8%) | 76.0 | 70.3 đến 82.8% | 9.6 / 15.6 / 16.2 / 20 |
| PPO | 57.6 (72.0%) | 74.2 | 64.8 đến 79.0% | 8.2 / 14.8 / 14.8 / 19.8 |
| FirstFit | 45 (56.2%) | 70 | 45.3 đến 66.6% | 5 / 10 / 11 / 19 |
| BFD | 40 (50%) | 75 | 39.3 đến 60.7% | 0 / 4 / 16 / 20 |
| Ngẫu nhiên có mask (tính chính xác) | 27.3 (34.1%) | 62.6 | | |

Chênh lệch so với FirstFit trên cùng bài (bootstrap 10.000 lần), tính bằng điểm phần trăm:

| Thuật toán | Hơn FirstFit | Khoảng tin cậy 95% | Số bài chỉ RL tối ưu / chỉ FirstFit tối ưu |
|---|---:|---|---|
| Linear Q | +21.2 | 8.5 đến 34.0 | 25 / 6 |
| Double DQN | +20.5 | 10.2 đến 30.5 | 24 / 4 |
| PPO | +15.8 | 6.7 đến 25.0 | 18 / 2 |

Cả ba khoảng tin cậy đều không chứa 0. Thứ hạng giữa ba thuật toán RL thì không phân biệt được. RL vẫn bị kẹt ở khoảng 4 đến 6 bài trong 80.

**4 bài cố định (chọn nước tốt nhất, 5 seed).**

| Bài | Optimum | FirstFit / BFD | Linear Q | Double DQN | PPO |
|---|---:|---|---|---|---|
| a3_dev_n5 | 2 | 3 / 3 | 5/5 tối ưu | 5/5 | 5/5 |
| v5x3_1 | 2 | 3 / 3 | 5/5 | 4/5 | 0/5 (dùng 3 host) |
| v5x3_2 | 3 | kẹt / kẹt | 5/5 | kẹt cả 5 | kẹt cả 5 |
| v5x3_3 | 3 | 3 / 3 | 5/5 | 5/5 | 5/5 |

`b6_frozen.png` có thêm cột QAOA valid_dw p=2, lấy từ N27/N28 và không chạy lại. Ô QAOA ghi xác suất ra nghiệm tối ưu và nghiệm hợp lệ trong mỗi shot, không ghi "giải được hay không". Lý do: N27/N28 tính xác suất chính xác từ statevector, không lưu kết quả từng shot. QAOA không được chạy trên 80 bài held-out, vì mỗi bài mất khoảng 17 phút và cần hơn 4 GiB RAM trống.

**Vì sao Linear Q giải được `v5x3_2`.** Linear Q đặt trước các task có ít chỗ đặt (T3, T4 vào H0, lấp vừa khít 2/2), để lại chỗ cho các task còn lại. FirstFit và BFD đặt theo thứ tự cố định nên làm dư CPU ở host này và dư RAM ở host kia, tới T4 thì hết chỗ. Đặc trưng "nước đi này làm task khác hết chỗ" là lời giải thích hợp lý nhất cho khác biệt này. Hai mạng nơ-ron không có đặc trưng đó và đều kẹt.

**Xác suất ra tối ưu trong một lần lấy mẫu (1 mẫu = 1 shot QAOA = 1 lượt PPO lấy mẫu).**

| Bài | QAOA valid_dw p=2 | QAOA standard_x p=2 | PPO lấy mẫu (trung bình 5 seed) | Ngẫu nhiên có mask |
|---|---:|---:|---:|---:|
| a3_dev_n5 | 1.54% | 0.84% | 99.0% | 6.82% |
| v5x3_1 | 0.85% | 0.28% | 7.27% | 3.41% |
| v5x3_2 | 0.21% | 0.037% | 11.3% (theo seed: 1.0 đến 28.3%) | 6.51% |
| v5x3_3 | 4.21% | 3.05% | 99.5% | 57.0% |

Chọn ngẫu nhiên có mask đã hơn QAOA ở cả 4 bài. Vì vậy phần lớn khoảng cách giữa RL và QAOA đến từ action mask, tức là không bao giờ chọn nước vi phạm dung lượng, chứ không phải từ việc học. Phần RL học được là phần vượt mốc ngẫu nhiên có mask. PPO greedy dùng 3 host trên `v5x3_1`, nhưng khi lấy mẫu thì 7% số lượt ra 2 host.

**Bài vô nghiệm.** Cả 15 model, FirstFit và BFD đều không tìm ra nghiệm. MILP báo vô nghiệm.

**Thời gian.** RL chỉ train một lần: khoảng 5.5 phút với PPO, 11 phút với Linear Q, 22 phút với Double DQN, đo khi chạy 4 lượt song song. Sau đó mỗi bài mới mất khoảng 3 đến 5 ms. QAOA phải train lại cho từng bài, khoảng 17 phút mỗi bài. MILP mất khoảng 4 ms mỗi bài và luôn tối ưu.

**Giới hạn.**
- Ở kích thước 5×3, MILP vừa nhanh vừa chính xác, nên RL chưa có lợi thế thực tế. Câu hỏi đúng ở kích thước này là RL nằm ở đâu giữa heuristic và solver chính xác.
- Dữ liệu QAOA đọc lại từ N27/N28 trên simulator, với runtime khác `quantumlab`.
- Chỉ có 4 bài cố định, nên không rút ra thống kê từ chúng.
