# Đêm 2026-12-08: N36 (bài khó hơn, 2 tài nguyên) + N37 (L3 8x4, 28 qubit, single precision)

Sổ tiến độ bền. Phiên mới đọc file này trước. Nhánh `rl_followup`, commit local sau mỗi bước, không push.

## Mục tiêu
- N36: kiểm chứng xác nhận (confirmatory) phát hiện N33c trên bộ bài MỚI, seed mới, khó hơn: lớn hơn (21-25 qubit) và chặt hơn (rho 0.9/0.95). Giả thuyết khóa trước khi chạy.
- N37: chạy được L3 8x4 (28 qubit) bằng statevector single precision + góc chuyển (parameter transfer), không cần COBYLA trên bài lớn.
- Không thêm tài nguyên thứ 3. Không làm Quantum LNS.

## Thiết kế
- Dataset `data/benchmarks/nt409_hard_v2/`: kích thước 9x3 (21q), 10x3 (23q), 7x4 (25q), 8x4 (28q); rho {0.9, 0.95}; correlation {anti, pos}; 6 bài/ô -> 24 bài/kích thước, 96 bài. Seed test [5_000_000, 6_000_000), nguồn góc [6_000_000, 7_000_000). Cùng generator N31 (tổng quát hóa theo n, m), chấp nhận khi MILP tối ưu.
- Penalty giữ nguyên N32 (A=4, lam1=4, lam2=8), không tune lại. Đo tỉ lệ cực tiểu sai trên miền domain-wall.
- Góc chuyển: tối ưu COBYLA valid_dw p1/p2 trên bài nguồn nhỏ cùng M (M=3: 6x3 15q; M=4: 5x4 19q; 8 bài mỗi M, seed 0-2). Chọn bộ góc có năng lượng kỳ vọng trung bình thấp nhất trên các bài nguồn (không dùng oracle). Khóa vào protocol.
- Tính xác suất chỉ trên trạng thái domain (Aer save_amplitudes_squared với chỉ số domain), không tạo vector xác suất 2^n.
- Tầng chạy (resume, ledger, guard 4 GiB, --max-minutes):
  1. Góc chuyển, 72 bài 21/23/25q, valid_dw p1,p2, double precision; kèm kiểm tra single vs double ở 21q.
  2. N37: 24 bài 8x4 28q, single precision, góc chuyển p1,p2.
  3. COBYLA đầy đủ trên 9x3 21q, p1,p2, seed 0,1 (đo mất mát do chuyển góc).
  4. COBYLA đầy đủ trên 10x3 23q, p1, seed 0 (nếu còn giờ).
- Baseline: FF, BFD, MILP (oracle), masked random, lấy mẫu p=0 chính xác (domain), RL N33b (9 model, greedy, không train lại; env hỗ trợ N<=10, M<=4).

## Giả thuyết khóa trước (ghi vào protocol trước tầng 1)
- H1: rho>=0.9 và anti: tỉ lệ tối ưu QAOA valid_dw p2 > max(FF,BFD), ghép cặp theo bài, sign test một phía.
- H2: rho>=0.9 và anti: QAOA valid_dw p2 > lấy mẫu p=0.
- H3: pos: QAOA valid_dw p2 không hơn max(FF,BFD).
- H4: rho>=0.9 và anti: QAOA valid_dw p2 > RL tốt nhất theo bài (max của DQN, PPO; trung bình 3 seed), sign test một phía.
Báo cáo mọi kết quả kể cả khi bác bỏ.

## Đổi thiết kế lúc 23:15 (Aer crash)
Aer (Windows build) crash native khi dùng save_amplitudes_squared theo chỉ số và khi precision single, ở mọi cỡ 21-28 qubit (mã 0xC0000005, 0xC0000374).
Thay bằng mô phỏng chính xác trong không gian con domain-wall: valid_dw giữ nguyên miền (P_domain = 1 đã kiểm ở N33),
nên trạng thái là tensor shape (M,)*N x (2,)*M; lớp chi phí là pha chéo theo năng lượng Ising đã scale (giống Evaluator N33);
mixer mỗi task là ma trận M x M (tích các RX(2beta) giữa host k và k+1, đúng thứ tự k=0..M-2), y bit là RX(2beta).
Kiểm chứng với Evaluator Aer N33 (double) trên bài nhỏ, sai số <= 1e-10. Số qubit báo cáo vẫn là N(M-1)+M; ghi rõ là mô phỏng cổ điển chính xác trong không gian con.
Hệ quả: COBYLA đầy đủ chạy được mọi cỡ, kể cả L3 8x4 (1M biên độ) và L4 10x4 (16.7M biên độ). Góc chuyển giữ làm biến thể phụ.
Tầng mới:
  1. v2 96 bài, valid_dw p1,p2, COBYLA đầy đủ, seed 0-2 (giả thuyết dùng p2 COBYLA).
  2. v2 96 bài, góc chuyển p1,p2 (phụ).
  3. v1 (N31) L3 24 bài, p1,p2, seed 0-2.
  4. v1 (N31) L4 24 bài, p1 seed 0, rồi p2 seed 0 nếu còn giờ.
Baseline thêm: lấy mẫu p=0 chính xác cho v1 L3/L4 (FF/BFD/MILP/RL đã có ở N33b).

## Kịch bản và cách so (chốt)
- 16 kịch bản = 4 kích thước (S21 9x3, S23 10x3, S25 7x4, L3 8x4) x rho {0.9, 0.95} x tương quan {anti, pos}; 6 bài mỗi kịch bản. Generator giữ nguyên N31 (host 8-12, không đồng nhất nhẹ).
- Mỗi kịch bản cùng một bảng, cùng bài, cùng metric (tỉ lệ tối ưu, khả thi, gap, thời gian):
  - Lượng tử: QAOA valid_dw p1, p2 góc chuyển; COBYLA đầy đủ ở S21 (và S23 p1 nếu kịp).
  - Cổ điển: FirstFit, BFD, MILP (trần), random có mask, lấy mẫu p=0 chính xác.
  - RL: Linear Q, Double DQN, PPO (3 seed mỗi thuật toán, model N33b, không train lại).
- So sánh ghép cặp theo bài: QAOA với max(FF,BFD), với p=0, với RL tốt nhất. Thắng/hòa/thua theo kịch bản và gộp.

## Trạng thái
| Bước | Trạng thái | Commit |
|---|---|---|
| Build A (dataset + baseline) | Codex | - |
| Build B (QAOA transfer campaign) | Codex | - |
| Review + pilot + freeze | chờ | - |
| Chuỗi đêm | chờ | - |
| Báo cáo + hình | sáng mai | - |
