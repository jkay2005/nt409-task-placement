# Bàn giao báo cáo NT409 (bản cuối 2026-12-11)

Tài liệu này chốt cách kể và số liệu cuối. Mọi lượt N37 L4 COBYLA p1 và seed bổ sung N37b (L3 p1/p2 seed 1–2, L4 p1 seed 1) đã chạy xong, không có lượt pending hay failed. Run báo cáo cuối: `data/reference_results/phase7_hard/n36_report/run_20261210T225426028098Z/`; hình cuối trong `figures/n37/`. Run và hình tạm ngày 2026-12-09 (`run_20261209T021504921080Z`, `figures/n36/`) được giữ nguyên để truy vết. Nguồn trạng thái: `N37_VALIDATION.md`, `tasks/overnight_logs_n37b/chain.log`.

## 1. Bài toán trong 5 dòng

Đầu vào gồm task có nhu cầu CPU/RAM và host có dung lượng CPU/RAM.
Mỗi task đặt nguyên vẹn lên đúng một host; mục tiêu là bật ít host nhất.
Ràng buộc gán và dung lượng được đưa vào QUBO bằng các hạng phạt.
QAOA được đánh giá trên simulator; MILP cung cấp nghiệm chuẩn để chấm sau khi giải.
Đối chứng gồm First Fit (FF), Best Fit Decreasing (BFD), MILP và RL: Linear Q, Double DQN (DDQN), PPO.

Nguồn định nghĩa: `docs/problem_spec.md`, `docs/qubo_formulation.md`, `CLAUDE.md`, `N33b_README_FIRST.md`.

## 2. Kết luận chính

**Điều đã kiểm chứng.** N31 tạo bộ bài có nhãn MILP và mức khó theo mật độ, tương quan CPU/RAM. N32 giảm số bit bằng domain-wall và phạt dung lượng bất cân bằng, nhưng cực tiểu QUBO vẫn có thể sai: L0 sai 4/24 bài. N33 cho thấy QAOA `valid_dw` p2 đạt tỉ lệ quyết định tối ưu 70,8% / 96,7% / 85,8% ở L0/L1/L2; `standard_x` p2 là 46,7% / 81,7% / 77,5%. Đây là kết quả mô phỏng, không phải lợi thế lượng tử. N33c so đúng luật chọn nghiệm có năng lượng thấp nhất sau 1.024 mẫu: `sample_valid_dw` đạt 67,77% / 90,50% / 77,54%; chênh lệch QAOA `valid_dw` p2 là +3,06 / +6,17 / +8,30 điểm phần trăm. Xác suất **một shot** trúng nghiệm tối ưu của QAOA không tăng nhất quán so với p=0. Nguồn: `N31_VALIDATION.md`, `N32_VALIDATION.md`, `N33_VALIDATION.md`, `N33c_VALIDATION.md`.

**Chỗ QAOA thua.** Trên N33c, nhóm không bẫy có FF/BFD tốt nhất đạt 100,0% ở cả L0–L2, còn QAOA lần lượt 60,0% / 98,7% / 96,0%. Ở ρ=0,75, p=0 đạt 99,4%, QAOA 95,8%. N36 là phép kiểm tra trên bài và seed mới: giả thuyết QAOA hơn FF/BFD trên nhóm tương quan nghịch **không đạt**; QAOA kém FF/BFD rõ trên nhóm tương quan cùng chiều. Ở N37 L4 10×4, QAOA COBYLA p1 đạt 41,7%, thấp hơn FF/BFD tốt nhất (75,0%) và RL tốt nhất (68,1%); không bài nào QAOA hơn FF/BFD (0/14/10). Nguồn: `N33c_VALIDATION.md`, `N36_VALIDATION.md`, `N37_VALIDATION.md`.

**Giới hạn quy mô.** N34 đo Q-DW-UP đến L2 (8 task × 3 host, 19 qubit); L3 cần 28 qubit và bị chặn bởi trần protocol 27 qubit / 4 GiB. N36/N37 dùng mô phỏng cổ điển chính xác trong không gian con domain-wall để xét bài lớn hơn; không phải chạy phần cứng lượng tử. Nguồn: `N34_VALIDATION.md`, `N36_README_FIRST.md`, `N37_README_FIRST.md`.

**Kiểm định N36 — quy tắc khóa trước:** QAOA `valid_dw` p2 COBYLA, trung bình ba seed theo bài; kiểm định dấu một phía, α=0,05. Thắng/hòa/thua là theo cặp bài, không phải số shot. CI bootstrap chỉ là mô tả bổ sung.

| Giả thuyết | n | Thắng/hòa/thua | QAOA / đối chứng | p | Kết quả |
|---|---:|---:|---:|---:|---|
| H1: anti, QAOA > FF/BFD | 48 | 8/28/12 | 42,4% / 50,0% | 0,8684 | Không đạt |
| H2: anti, QAOA > p=0 | 48 | 23/0/25 | 42,4% / 25,5% | 0,6673 | Không đạt |
| H3: pos, QAOA ≤ FF/BFD | 48 | 5/27/16 | 46,5% / 66,7% | 0,0133 | Đạt |
| H4: anti, QAOA > RL tốt nhất | 48 | 14/18/16 | 42,4% / 37,5% | 0,7077 | Không đạt |

Nguồn bảng: `N36_VALIDATION.md`; `data/reference_results/phase7_hard/n36_report/run_20261209T021504921080Z/hypotheses.json`. H2 có chênh lệch trung bình dương nhưng số bài thắng ít hơn số bài thua, nên kiểm định dấu không đạt.

**N37 — số cuối, tỉ lệ quyết định tối ưu.** Mỗi cấp có 24 bài. COBYLA lấy trung bình seed theo bài: L3 có 3 seed, L4 p1 có 2 seed.

| Phương pháp | L3 8×4 | L4 10×4 |
|---|---:|---:|
| COBYLA p1 | 45,8% (3 seed) | 41,7% (2 seed) |
| COBYLA p2 | 48,6% (3 seed) | Không chạy |
| Góc chuyển p1 / p2 | 50,0% / 37,5% | 41,7% / 37,5% |
| FF / BFD | 58,3% / 54,2% | 62,5% / 70,8% |
| FF/BFD tốt nhất theo bài | 75,0% | 75,0% |
| RL tốt nhất theo bài | 66,7% | 68,1% |
| MILP | 100,0% | 100,0% |
| p=0, K=1024 | 41,3% | 38,7% |
| Linear Q / DQN / PPO | 55,6% / 58,3% / 51,4% | 48,6% / 61,1% / 55,6% |

Nguồn bảng: `N37_VALIDATION.md`; `data/reference_results/phase7_hard/n36_report/run_20261210T225426028098Z/summary.json` (mục `n37`). So sánh theo bài (mô tả, kiểm định dấu hai phía): L3 QAOA thua FF/BFD 3/13/8 (p=0,23), thua RL 4/12/8 (p=0,39); L3 p1 so với p2 6/11/7 (p=1,0). L4 QAOA p1 thua FF/BFD 0/14/10 (p=0,002), thua RL 1/12/11 (p=0,006).

**Hướng B (B1, branch `feat/b-knapsack`) — lấp từng host bằng knapsack.** Mỗi bước, một mạch QAOA ≤10 qubit chọn tập task cho một host; vòng lặp lấp host theo dung lượng giảm dần. Cấu hình chọn trên 88 bài dev: α=4, p1, 1024 shot; protocol commit trước khi chạy test. Trên 96 bài 4 host của N36/N37: B-QAOA 79,2%, B-exact 81,3%, B-p0 81,3%, FF/BFD tốt nhất 58,3%, RL tốt nhất 50,0%, QAOA trực tiếp N36 p1 25,0%. Giả thuyết khóa trước (dấu một phía, Holm): H1 B-QAOA > B-p0 **không đạt** (0/2/94); H2 > FF/BFD **đạt** (30/10/56, p Holm 0,0022); H3 > RL **đạt** (47/13/36, p Holm 1,8e-5). Lợi thế đến từ cách chia bài cổ điển, không phải từ QAOA: B-exact và B-p0 bằng nhau, QAOA ở 1024 shot không thắng p0 bài nào. Hạn chế: vòng lặp tham lam để 17/96 bài `NOT_PLACED`; năng lượng QUBO và tiêu chí chọn shot lệch nhau (QAOA kém B-exact ở 2 bài). Nguồn: `B1_VALIDATION.md`, `data/reference_results/phase8_knapsack_b/`.

**Hướng B, bước B2 — thử lại thứ tự host.** B2 đổi một thứ trong vòng lặp B1: nếu còn task chưa đặt, chạy lại với thứ tự host xoay vòng (tối đa 4). Biến thể chọn trên dev bằng B-exact trong ba ứng viên (`retry` 98,9%, `lookahead` 96,6%, `largest` 78,4%, B1 92,0%). B2 được thiết kế **sau khi đã xem test B1**, nên kết quả test là phân tích sau khi xem test, không phải xác nhận độc lập. Trên 96 bài: B2-QAOA 94,8%, B2-exact 96,9%, B2-p0 96,9%. H1 B2-QAOA > B1-QAOA đạt (15/0/81), H2 > FF/BFD đạt (38/3/55), H3 > RL đạt (62/3/31), p Holm ≤ 3,1e-5. QAOA vẫn không hơn p0 (0/2/94). nfev tăng 29% so với B1 do thử lại. Nguồn: `B2_VALIDATION.md`, `data/reference_results/phase8_knapsack_b2/`.

**Vì sao QAOA thua ở 4 host.** Trong 230 run trượt ở các nhóm 4 host, 82,6% là lỗi lấy mẫu (trạng thái tối ưu có năng lượng thấp nhất nhưng 1024 shot không trúng), 17,4% là lỗi encoding (trạng thái không tối ưu có năng lượng thấp hơn). Ở 3 host, mọi run trượt là lỗi lấy mẫu. Nguồn: `N36_VALIDATION.md`, mục chẩn đoán; `figures/n37/diagnose_4host.png`.

## 3. Mạch trình bày đề xuất

Mỗi dòng là một slide; giữ lời nói ở cột thông điệp, dùng hình để chỉ vào bằng chứng. Đường dẫn hình đối chiếu qua `figures/*/figure_manifest.json`.

| Slide | Tựa | Thông điệp cần nói | Hình |
|---|---|---|---|
| 1 | Bài toán placement | Đặt đủ task, giữ CPU/RAM, bật ít host. | Không cần hình. |
| 2 | Mô hình gốc | Biến gán `x`, bật host `y`; MILP là chuẩn chấm. | `figures/legacy_restyled/classical.png` |
| 3 | Từ ràng buộc sang QUBO | Phạt gán và dung lượng; cực tiểu QUBO cần kiểm chứng. | `figures/n32/ground_outcomes.png` |
| 4 | Mã hóa và số qubit | Domain-wall giảm bit; Q-DW-UP đổi slack lấy phạt bất cân bằng. | `figures/n31/qubits.png`, `figures/n32/qubits.png` |
| 5 | Bộ benchmark | Mật độ và tương quan tạo độ khó khác nhau; bẫy được biết sau MILP. | `figures/n31/achieved_rho.png`, `figures/n31/trap_rate.png` |
| 6 | Baseline cổ điển | FF/BFD nhanh nhưng có bẫy; MILP dùng làm oracle. | `figures/n31/host_comparison.png` |
| 7 | QAOA trên bài nhỏ | `valid_dw` p2 hơn `standard_x` p2 trong N33; vẫn có nghiệm không khả thi. | `figures/n33/optimal_rate.png`, `figures/n33/feasibility.png` |
| 8 | QAOA, cổ điển và RL | So cùng bộ test, nhìn cả chất lượng lẫn thời gian. | `figures/n33/pareto.png`, `figures/n33/gap_ecdf.png` |
| 9 | Baseline lấy mẫu | So đúng luật chọn mẫu năng lượng thấp; lợi ích p=0 không thể bỏ qua. | `figures/n33c/sampling_baseline.png` |
| 10 | Tín hiệu khám phá N33c | QAOA có vẻ hữu ích ở một số ô; đây là giả thuyết cho N36. | `figures/n33c/where_qaoa_helps.png` |
| 11 | Kiểm định N36 | H1/H2/H4 không đạt, H3 đạt trên bài mới. | `figures/n37/hypotheses.png`, `figures/n37/heatmap_vs_classic.png` |
| 12 | Bài lớn N37 | L3: p2 không hơn p1, QAOA dưới FF/BFD và RL. L4: QAOA thua rõ. | `figures/n37/n37_large.png` |
| 13 | Chi phí và giới hạn | Trần mô phỏng N34; nêu rõ phép mô phỏng không gian con cho N36. | `figures/n34/tractability.png`, `figures/n37/resources.png` |
| 14 | Kết luận và việc tiếp theo | Không có chứng cứ lợi thế lượng tử. Ở 4 host, QAOA trượt chủ yếu do lấy mẫu, khoảng 1/6 do encoding. | `figures/n37/diagnose_4host.png` |

## 4. Mục lục hình

Mỗi hình dưới đây là PNG; SVG cùng tên có trong các thư mục hiện tại. “Không nói” là giới hạn cần giữ khi thuyết trình. Manifest chỉ xác nhận đầu ra và hash; cách đọc trục/màu đối chiếu với mã vẽ `experiments/replot_legacy.py`, `experiments/hard/figures.py`, `experiments/hard/figures_n32.py`, `experiments/hard_report.py`, `experiments/sampling_baseline.py`, `experiments/qaoa_where.py`, `experiments/hard/tractability.py`, `experiments/hard2_report.py`.

### Hình cũ được vẽ lại — bước trước N31

| PNG | Notebook/bước; hình nói gì, đọc trục/màu | Slide; câu nên nói | Không nói |
|---|---|---|---|
| `figures/legacy_restyled/classical.png` | N29, so FF/BFD/MILP trên bài 5×3; trục ngang là case, dọc là gap host; màu theo thuật toán. | 2: “MILP cho mốc tối ưu để so heuristic.” | Không suy rộng bốn case ra toàn bộ benchmark. |
| `figures/legacy_restyled/heldout.png` | N30, RL held-out; cột là tỉ lệ tối ưu tổng thể và theo độ khó, màu theo chính sách. | 8: “Giữ tập kiểm tra tách khỏi tune.” | Không đối chiếu trực tiếp tỉ lệ với N33b khác tập. |
| `figures/legacy_restyled/learning.png` | N30, RL; ngang là bước huấn luyện, dọc là tỉ lệ tối ưu trên tune, màu theo agent. | 8: “Đường học là kiểm tra quá trình train.” | Không coi tune là held-out. |
| `figures/legacy_restyled/pilot.png` | N30, RL pilot; ngang là bước train, dọc là tỉ lệ tối ưu, màu theo agent. | 8: “Pilot chọn cấu hình trước đánh giá.” | Không dùng pilot làm kết quả cuối. |
| `figures/legacy_restyled/qaoa_variants.png` | N29, hai ô là xác suất một mẫu khả thi/tối ưu, màu theo biến thể QAOA. | 7: “Cách khởi tạo và mixer đổi xác suất.” | Không gọi đây là benchmark N33. |
| `figures/legacy_restyled/rl_time.png` | N30, RL; cột thời gian huấn luyện (phút) và suy luận/case (ms), màu theo agent. | 8: “Tách chi phí train và chi phí dùng.” | Không cộng hai thang thời gian. |
| `figures/legacy_restyled/three_families.png` | N30, so ba họ phương pháp; cột tỉ lệ tối ưu theo nhóm khó, màu theo phương pháp. | 8: “So các họ trên cùng tập của hình.” | Không suy ra hơn thua trên bộ hard N31. |
| `figures/legacy_restyled/tuning.png` | N30, RL tune; ngang là chỉ số cấu hình, dọc là tỉ lệ tối ưu, màu theo agent. | 8: “Cấu hình được sàng lọc trên tune.” | Không gọi điểm tune là điểm test. |

**`figures/legacy_restyled/classical.png`**

![classical.png](figures/legacy_restyled/classical.png)

**`figures/legacy_restyled/heldout.png`**

![heldout.png](figures/legacy_restyled/heldout.png)

**`figures/legacy_restyled/learning.png`**

![learning.png](figures/legacy_restyled/learning.png)

**`figures/legacy_restyled/pilot.png`**

![pilot.png](figures/legacy_restyled/pilot.png)

**`figures/legacy_restyled/qaoa_variants.png`**

![qaoa_variants.png](figures/legacy_restyled/qaoa_variants.png)

**`figures/legacy_restyled/rl_time.png`**

![rl_time.png](figures/legacy_restyled/rl_time.png)

**`figures/legacy_restyled/three_families.png`**

![three_families.png](figures/legacy_restyled/three_families.png)

**`figures/legacy_restyled/tuning.png`**

![tuning.png](figures/legacy_restyled/tuning.png)


Nguồn bảng hình cũ: `figures/legacy_restyled/figure_manifest.json` (liệt kê đầu vào từng hình); mã vẽ `experiments/replot_legacy.py`.

### N31 — sinh bài khó

| PNG | Notebook/bước; hình nói gì, đọc trục/màu | Slide; câu nên nói | Không nói |
|---|---|---|---|
| `figures/n31/achieved_rho.png` | N31; ngang là L0–L4, dọc là ρ đạt được; màu là ρ mục tiêu, nét đứt là mục tiêu. | 5: “Mật độ sinh ra bám mục tiêu.” | Không gọi các điểm là workload thực. |
| `figures/n31/trap_rate.png` | N31; ô nhiệt theo cấp và ρ, tách tương quan cùng/ngược chiều; màu đậm là tỉ lệ bẫy cao. | 5: “Bẫy heuristic thay đổi theo cấu trúc bài.” | Không dùng nhãn bẫy để chọn solver trước MILP. |
| `figures/n31/qubits.png` | N31; ngang là cấp, dọc là qubit; màu theo Q-std/Q-DW/Q-DW-UP, đường đỏ là trần protocol. | 4: “Mã hóa quyết định bài nào vừa ngân sách mô phỏng.” | Không hiểu `BLOCKED` là QAOA thua. |
| `figures/n31/host_comparison.png` | N31; cột chồng theo cấp và FF/BFD; dọc là số bài, màu là tối ưu/gap/không đặt được. | 6: “Heuristic vẫn trượt một số bài.” | Không gộp “không đặt được” vào gap hữu hạn. |

**`figures/n31/achieved_rho.png`**

![achieved_rho.png](figures/n31/achieved_rho.png)

**`figures/n31/trap_rate.png`**

![trap_rate.png](figures/n31/trap_rate.png)

**`figures/n31/qubits.png`**

![qubits.png](figures/n31/qubits.png)

**`figures/n31/host_comparison.png`**

![host_comparison.png](figures/n31/host_comparison.png)


Nguồn bảng N31: `figures/n31/figure_manifest.json`, `N31_VALIDATION.md`; mã vẽ `experiments/hard/figures.py`.

### N32 — encoding

| PNG | Notebook/bước; hình nói gì, đọc trục/màu | Slide; câu nên nói | Không nói |
|---|---|---|---|
| `figures/n32/qubits.png` | N32; ngang là cấp, dọc là qubit; màu theo encoding, đường ngân sách qubit. | 4: “Q-DW-UP gọn hơn trên bộ này.” | Không suy ra ít qubit thì tự động giải tốt. |
| `figures/n32/ground_outcomes.png` | N32; cột chồng theo cấp/nhóm bẫy, dọc là số bài; màu là loại cực tiểu đúng/sai. | 3: “Cực tiểu năng lượng có thể là placement sai.” | Không gọi penalty đã bảo đảm nghiệm đúng. |
| `figures/n32/uniform_opt.png` | N32; ngang là cấp, dọc log là xác suất lấy mẫu đều trúng tối ưu; màu theo phân phối/nhóm. | 9: “Cần baseline lấy mẫu trên đúng miền.” | Không coi xác suất một mẫu là tỉ lệ quyết định nhiều shot. |

**`figures/n32/qubits.png`**

![qubits.png](figures/n32/qubits.png)

**`figures/n32/ground_outcomes.png`**

![ground_outcomes.png](figures/n32/ground_outcomes.png)

**`figures/n32/uniform_opt.png`**

![uniform_opt.png](figures/n32/uniform_opt.png)


Nguồn bảng N32: `figures/n32/figure_manifest.json`, `N32_VALIDATION.md`; mã vẽ `experiments/hard/figures_n32.py`.

### N33 — QAOA và đối chứng

| PNG | Notebook/bước; hình nói gì, đọc trục/màu | Slide; câu nên nói | Không nói |
|---|---|---|---|
| `figures/n33/optimal_rate.png` | N33/N33b; ngang là cấp và bẫy/không bẫy, dọc là tỉ lệ tối ưu; màu theo chính sách. | 7: “`valid_dw` thường tốt hơn `standard_x` trên L0–L2.” | Không coi L3/L4 `BLOCKED` là 0%. |
| `figures/n33/win_tie_loss.png` | N33; ngang là cặp QAOA với FF/BFD, dọc là tỉ lệ lượt; màu thắng/hòa/thua. | 8: “So ghép cặp từng bài và seed.” | Không bỏ các lượt không khả thi. |
| `figures/n33/gap_ecdf.png` | N33/N33b; ngang là gap host, dọc là phần tích lũy; ô riêng cho không khả thi, màu theo chính sách. | 8: “Tỉ lệ tối ưu chưa kể hết mức sai.” | Không gán gap số cho nghiệm không khả thi. |
| `figures/n33/feasibility.png` | N33/N33b; ngang là cấp, dọc là tỉ lệ khả thi; màu theo chính sách. | 7: “Quyết định QAOA vẫn có thể không khả thi.” | Không đồng nhất khả thi với tối ưu. |
| `figures/n33/amplification.png` | N33; ngang là ô cấp/ρ/tương quan, dọc log là hệ số khuếch đại; màu theo biến thể/chuẩn so. | 7: “Hệ số phụ thuộc baseline được chọn.” | Không nói mọi lượt đều khuếch đại trên uniform-feasible. |
| `figures/n33/depth.png` | N33; ngang là p, dọc là tỉ lệ tối ưu và xác suất tối ưu, màu theo mixer. | 7: “Tăng độ sâu không luôn tăng mọi thước đo.” | Không suy rộng tập con nghiên cứu độ sâu ra toàn bộ test. |
| `figures/n33/pareto.png` | N33/N33b; ngang log là thời gian giải, vòng rỗng là train; dọc là tỉ lệ tối ưu, màu theo chính sách. | 8: “Nhìn chất lượng cùng chi phí.” | Không so thời gian train như thời gian inference. |
| `figures/n33/difficulty_heatmap.png` | N33; trục là ρ và tương quan, màu là tỉ lệ tối ưu theo chính sách. | 10: “Hiệu quả phụ thuộc ô bài.” | Không dùng ô nhỏ làm kiểm định xác nhận. |

**`figures/n33/optimal_rate.png`**

![optimal_rate.png](figures/n33/optimal_rate.png)

**`figures/n33/win_tie_loss.png`**

![win_tie_loss.png](figures/n33/win_tie_loss.png)

**`figures/n33/gap_ecdf.png`**

![gap_ecdf.png](figures/n33/gap_ecdf.png)

**`figures/n33/feasibility.png`**

![feasibility.png](figures/n33/feasibility.png)

**`figures/n33/amplification.png`**

![amplification.png](figures/n33/amplification.png)

**`figures/n33/depth.png`**

![depth.png](figures/n33/depth.png)

**`figures/n33/pareto.png`**

![pareto.png](figures/n33/pareto.png)

**`figures/n33/difficulty_heatmap.png`**

![difficulty_heatmap.png](figures/n33/difficulty_heatmap.png)


Nguồn bảng N33: `figures/n33/figure_manifest.json`, `N33_VALIDATION.md`, `N33b_VALIDATION.md`; mã vẽ `experiments/hard_report.py`.

### N33c — sampling và nơi QAOA có thể giúp

| PNG | Notebook/bước; hình nói gì, đọc trục/màu | Slide; câu nên nói | Không nói |
|---|---|---|---|
| `figures/n33c/sampling_baseline.png` | N33c; ô A ngang là cấp, ô B ngang log là số mẫu K; dọc là tỉ lệ/xác suất quyết định tối ưu, màu theo sampler và QAOA. | 9: “So cùng số mẫu và cùng luật chọn.” | Không coi sampler chính xác là một lần Monte Carlo. |
| `figures/n33c/where_qaoa_helps.png` | N33c; ô nhiệt theo ρ và tương quan là chênh lệch điểm %, ô C theo ρ/cấp là QAOA trừ p=0; màu phân biệt chênh lệch/cấp. | 10: “Tín hiệu anti và mật độ cao cần kiểm tra trên bài mới.” | Không tuyên bố giả thuyết đã được N33c chứng minh. |

**`figures/n33c/sampling_baseline.png`**

![sampling_baseline.png](figures/n33c/sampling_baseline.png)

**`figures/n33c/where_qaoa_helps.png`**

![where_qaoa_helps.png](figures/n33c/where_qaoa_helps.png)


Nguồn bảng N33c: `figures/n33c/figure_manifest.json`, `N33c_VALIDATION.md`; mã vẽ `experiments/sampling_baseline.py`, `experiments/qaoa_where.py`.

### N34 — khả năng mô phỏng

| PNG | Notebook/bước; hình nói gì, đọc trục/màu | Slide; câu nên nói | Không nói |
|---|---|---|---|
| `figures/n34/tractability.png` | N34; ngang là qubit, dọc log là MiB và giây/lần đánh giá; màu/ký hiệu phân biệt statevector lý thuyết, RSS đo và p. | 13: “L3 vượt guard đã đặt.” | Không gọi guard là giới hạn vật lý chung. |

**`figures/n34/tractability.png`**

![tractability.png](figures/n34/tractability.png)


Nguồn bảng N34: `figures/n34/figure_manifest.json`, `N34_VALIDATION.md`; mã vẽ `experiments/hard/tractability.py`.

### N36/N37 — xác nhận và bài lớn

| PNG | Notebook/bước; hình nói gì, đọc trục/màu | Slide; câu nên nói | Không nói |
|---|---|---|---|
| `figures/n37/scenario_optimal_rate.png` | N36; ngang là kịch bản cỡ/ρ/tương quan, dọc là tỉ lệ tối ưu; màu theo QAOA, FF/BFD, p=0, RL và random. | 11: “Kết quả thay đổi mạnh giữa kịch bản.” | Không coi mỗi ô ít bài là kiểm định riêng. |
| `figures/n37/hypotheses.png` | N36; ngang là số bài, dọc là H1–H4; xanh thắng, xám hòa, đỏ thua; p và trạng thái ghi bên cạnh. | 11: “Chỉ H3 đạt kiểm định đã khóa.” | Không đổi dấu/đuôi kiểm định sau khi xem số. |
| `figures/n37/heatmap_vs_classic.png` | N36; dọc là cỡ bài, ngang là ρ/tương quan; màu PuOr quanh 0 là QAOA trừ FF/BFD hoặc p=0. | 11: “Có ô QAOA thua rõ đối chứng.” | Không chọn ô đẹp thay cho kết quả H1–H4. |
| `figures/n37/transfer_vs_cobyla.png` | N36; ngang là cỡ bài và p, dọc là tỉ lệ tối ưu; màu so góc chuyển với COBYLA. | 12: “Góc chuyển không thay được kiểm tra trên bài đích.” | Không gọi góc chuyển là tối ưu lại. |
| `figures/n37/resources.png` | N36/N37; ngang là qubit, dọc log là thời gian/RSS; màu và đường theo mode/p, vạch đỏ là ngân sách RAM. | 13: “Chi phí tăng khi lên bài lớn.” | Không so trực tiếp với thời gian phần cứng lượng tử. |
| `figures/n37/n37_large.png` | N37; hai ô L3/L4, dọc là tỉ lệ tối ưu, màu theo họ phương pháp; C=COBYLA, T=góc chuyển. | 12: “Ở L4, QAOA thấp hơn rõ FF/BFD và RL.” | L4 p2 không chạy; không suy ra xu hướng theo p ở L4. |
| `figures/n37/diagnose_4host.png` | Chẩn đoán; mỗi nhóm cỡ/p là một cột, chia OK / E (encoding) / S (lấy mẫu); kèm tỉ lệ O và khuếch đại. | 14: “Ở 4 host, đa số lần trượt là do lấy mẫu, không phải encoding.” | Không nói encoding không có lỗi: E vẫn chiếm 17,4% run trượt. |

**`figures/n37/scenario_optimal_rate.png`**

![scenario_optimal_rate.png](figures/n37/scenario_optimal_rate.png)

**`figures/n37/hypotheses.png`**

![hypotheses.png](figures/n37/hypotheses.png)

**`figures/n37/heatmap_vs_classic.png`**

![heatmap_vs_classic.png](figures/n37/heatmap_vs_classic.png)

**`figures/n37/transfer_vs_cobyla.png`**

![transfer_vs_cobyla.png](figures/n37/transfer_vs_cobyla.png)

**`figures/n37/resources.png`**

![resources.png](figures/n37/resources.png)

**`figures/n37/n37_large.png`**

![n37_large.png](figures/n37/n37_large.png)

**`figures/n37/diagnose_4host.png`**

![diagnose_4host.png](figures/n37/diagnose_4host.png)

Bảng và hình trên dùng bản cuối trong `figures/n37/`; bản tạm cùng tên trong `figures/n36/` giữ nguyên. Hash hình cuối nằm trong `manifest.json` của `n36_report/run_20261210T225426028098Z/` và `n36_report/diagnose_20261211T001702494071Z/`. Nguồn số: `N36_VALIDATION.md`, `N37_VALIDATION.md`; mã vẽ `experiments/hard2_report.py`, `experiments/hard2_diagnose.py`.

## 5. Bảng số chính và nguồn

| Mốc | Đơn vị/chỉ số | Kết quả để nhớ |
|---|---|---|
| N31 | Test / validation | 120 / 200 bài; L0–L4; ρ mục tiêu 0,60 / 0,75 / 0,90. |
| N32 | Cực tiểu sai Q-DW-UP trên test | L0 4/24; L1 và L2 0/24. |
| N33 | QAOA hoàn tất / `BLOCKED` | 1.260/1.260 lượt; 1.440 dòng L3/L4 bị chặn. |
| N33b | Tối ưu L2: Linear Q / DQN / PPO / FF / BFD | 34,7% / 69,4% / 77,8% / 75,0% / 70,8%. |
| N33c | `valid_dw` p2 trừ `sample_valid_dw`, K=1024 | L0 +3,06; L1 +6,17; L2 +8,30 điểm %. |
| N34 | Q-DW-UP L2 / L3 | 19 qubit chạy được / 28 qubit `BLOCKED_QUBITS` theo guard. |
| N36 | Kiểm định xác nhận | H1, H2, H4 không đạt; H3 đạt. |
| N37 | L3 COBYLA p1 / p2; L4 p1 | 45,8% / 48,6% (3 seed); L4 p1 41,7% (2 seed), FF/BFD tốt nhất 75,0%. |
| B1 | 96 bài 4 host: B-QAOA / B-exact / FF-BFD tốt nhất / RL tốt nhất | 79,2% / 81,3% / 58,3% / 50,0%; H1 không đạt, H2 và H3 đạt. |
| B2 | 96 bài 4 host, thử lại thứ tự host: B2-QAOA / B2-exact | 94,8% / 96,9%; H1 (> B1), H2, H3 đạt; test đã xem trước khi thiết kế. |

Nguồn bảng: `N31_VALIDATION.md`, `N32_VALIDATION.md`, `N33_VALIDATION.md`, `N33b_VALIDATION.md`, `N33c_VALIDATION.md`, `N34_VALIDATION.md`, `N36_VALIDATION.md`, `N37_VALIDATION.md`; chi tiết N36/N37 tại `data/reference_results/phase7_hard/n36_report/run_20261210T225426028098Z/summary.json`, `hypotheses.json`, `scenarios.csv`.

## 6. Công thức và tài liệu tham khảo

Đọc `NEN_CONG_THUC.md`: mục 1 cho MILP; mục 2 cho slack, mã bit, phạt; mục 3 cho Ising; mục 4 cho QAOA và domain-wall; mục 5 cho `P_domain`, `P_valid`, `P_opt`, `P_ground`. `docs/problem_spec.md` là định nghĩa bài toán; `docs/qubo_formulation.md` giải thích QUBO gốc. N32 Q-DW-UP dùng phạt bất cân bằng riêng, xem `N32_README_FIRST.md` và `N32_VALIDATION.md`, không áp công thức slack của tài liệu nền để diễn giải sai mã này.

Tham khảo theo số đã dùng trong `NEN_CONG_THUC.md`:

- [1] Farhi–Goldstone–Gutmann, QAOA (2014).
- [2] Lucas, Ising formulations (2014).
- [3] Chancellor, domain-wall encoding (2019).
- [4] Hadfield và cộng sự, alternating operator ansatz (2019).
- [5] Google OR-Tools, MIP example.
- [6] Qiskit Aer, AerSimulator API.
- [7] SciPy, COBYLA.
- [8] Barkoutsos và cộng sự, CVaR (2020).
- [9] Montañez-Barrera và cộng sự, unbalanced penalization (2024).
- [10] Beloglazov–Abawajy–Buyya, data-center allocation (2012).
- [11] Zhou và cộng sự, QAOA-in-QAOA (2023).
- [12] Delorme–Iori–Martello, bin packing models (2016).
- [13] Glover–Kochenberger–Du, QUBO tutorial (2019).

Danh mục đầy đủ, DOI/URL và phạm vi dùng từng nguồn: `NEN_CONG_THUC.md`. [9] và [11] được tài liệu nền ghi là hướng mở rộng; không gán công thức chưa triển khai cho kết quả đã chạy.

## 7. Cách kiểm tra lại

Trong môi trường conda `quantumlab`, từ gốc repo: `python -m unittest discover -s tests`. Lệnh này **chưa chạy khi viết bản bàn giao**. Có thể mở notebooks 31–34 để đọc, không chạy lại cell tạo thí nghiệm. Mở Jupyter từ gốc repo và giữ kernel `quantumlab`; repo không khóa giá trị `JUPYTER_PATH`, nên kiểm tra đường dẫn notebook của máy trước khi đặt biến này. Đối chiếu số qua các file VALIDATION/README và JSON/CSV được nêu cạnh bảng; manifest hình cho biết hash hình.

Các CLI báo cáo: `python -m experiments.hard_report`, `python -m experiments.sampling_baseline`, `python -m experiments.qaoa_where`, `python -m experiments.hard2_report`. Đây là chỉ dẫn tham chiếu; **không chạy trong lần viết này**. `hard_report` và `hard2_report` tạo thư mục báo cáo/hình mới và từ chối ghi đè; đọc nguồn hiện có thay vì chạy lại QAOA. Với `sampling_baseline`, xem `N33c_README_FIRST.md` để chọn subcommand `freeze` hoặc `run`; `freeze` khóa protocol và có thể tạo output mới. Nguồn: `CLAUDE.md`, `N33_README_FIRST.md`, `N33c_README_FIRST.md`, `N34_README_FIRST.md`, `N36_README_FIRST.md`.

## 8. Giới hạn bắt buộc nói

- N36/N37 dùng mô phỏng **cổ điển chính xác trong không gian con domain-wall**, đã đối chiếu Aer với sai số ≤1e-10. Số qubit báo cáo vẫn là `N(M−1)+M`; không có run trên phần cứng lượng tử. Nguồn: `N36_VALIDATION.md`, `N37_VALIDATION.md`.
- Penalty N32 được khóa từ validation (`A=4`, `lam1=4`, `lam2=8`), không điều chỉnh theo bài test. Phạt bất cân bằng có cực tiểu sai: L0 16,7%; N36 ghi L3 8,3%, S25 12,5%. Nguồn: `N32_VALIDATION.md`, `N36_VALIDATION.md`.
- “Bẫy” chỉ biết sau khi MILP giải và đối chiếu; không phải nhãn đầu vào để chọn QAOA. Nguồn: `N33c_VALIDATION.md`, `N36_VALIDATION.md`.
- Mỗi ô kịch bản N36 chỉ có 6 bài. N33c là khám phá trên L0–L2; phép xác nhận N36 trên bài/seed mới không đạt H1, H2, H4. Nguồn: `N33c_VALIDATION.md`, `N36_VALIDATION.md`.
- Góc chuyển dùng bài nguồn ρ=0,6/0,75; không thể gọi là tối ưu trực tiếp trên bài đích. S25 chỉ nhận 24/2727 bản sinh. Nguồn: `N36_VALIDATION.md`, `N37_VALIDATION.md`.
- N34 guard 27 qubit / 4 GiB là giới hạn protocol và máy; N37 dùng phép mô phỏng khác. Nguồn: `N34_VALIDATION.md`, `N37_README_FIRST.md`.
- Không tuyên bố lợi thế lượng tử, tốc độ lượng tử, hay hơn hẳn FF/BFD/RL. Nguồn kết quả: `N36_VALIDATION.md`, `N37_VALIDATION.md`.
- B1 hơn FF/BFD và RL nhờ cách chia bài cổ điển; B-exact đạt bằng B-p0 và cao hơn B-QAOA. Không được trình bày B1 như bằng chứng QAOA có đóng góp. Cấu hình (p1, 1024 shot) do người dùng chọn sau khi xem bảng dev, với lý do ghi trong `config_selection.json`; trên dev, QAOA chỉ hơn p0 ở 16 shot với p3. Shot huấn luyện COBYLA không được tính (kỳ vọng chính xác). Nguồn: `B1_VALIDATION.md`.
- B2 được thiết kế sau khi đã xem kết quả test B1; con số test B2 không phải xác nhận độc lập. Lợi ích B2 cũng là cổ điển (B2-exact = B2-p0 > B2-QAOA). Nguồn: `B2_VALIDATION.md`.

## 9. Câu hỏi thường gặp từ hội đồng

**Vì sao dùng QAOA khi MILP đạt tối ưu?** MILP là chuẩn để đo chất lượng. Mục tiêu nghiên cứu là kiểm tra mã hóa, sampler và giới hạn QAOA trên các bài có nhãn; chưa có lợi ích triển khai so với MILP. Nguồn: `docs/problem_spec.md`, `N36_VALIDATION.md`.

**QAOA có hơn lấy mẫu ngẫu nhiên không?** Trên N33c L0–L2, `valid_dw` p2 hơn `sample_valid_dw` khi chọn mẫu tốt nhất sau K=1024, nhưng mức hơn nhỏ ở L0 và xác suất một shot không tăng nhất quán. N36 H2 không đạt kiểm định dấu. Nguồn: `N33c_VALIDATION.md`, `N36_VALIDATION.md`.

**Vì sao H2 không đạt dù trung bình QAOA cao hơn?** Kiểm định dấu đếm bài thắng/thua, bỏ hòa; H2 thắng 23, thua 25. Chênh lệch trung bình và kiểm định dấu trả lời hai câu hỏi khác nhau. Nguồn: `N36_VALIDATION.md`.

**Domain-wall có bảo đảm nghiệm khả thi?** Mixer giữ mã gán task hợp lệ; dung lượng CPU/RAM vẫn chịu phạt. N32 có cực tiểu sai, N33 vẫn có quyết định không khả thi. Nguồn: `NEN_CONG_THUC.md` mục 4, `N32_VALIDATION.md`, `N33_VALIDATION.md`.

**Bẫy heuristic có thể dùng để chọn solver không?** Không trong protocol này. Bẫy xác định sau khi biết nghiệm MILP; chỉ dùng phân tích hậu nghiệm. Nguồn: `N33c_VALIDATION.md`.

**Tại sao N34 chặn L3 mà N37 có số L3/L4?** N34 xét statevector/Aer toàn bộ theo guard; N36/N37 mô phỏng chính xác trong không gian con domain-wall rồi đối chiếu Aer trên bài kiểm tra. Hai cách tính tài nguyên khác nhau. Nguồn: `N34_VALIDATION.md`, `N36_README_FIRST.md`.

**Có thể nói p2 luôn tốt hơn p1?** Không. Với 3 seed, N37 L3 COBYLA p1 đạt 45,8%, p2 đạt 48,6%; theo bài 6 thắng/11 hòa/7 thua, p=1,0. Bản tạm 1 seed (58,3% / 41,7%) đảo chiều, nên khác biệt là nhiễu seed. Nguồn: `N33_VALIDATION.md`, `N37_VALIDATION.md`.

**Kết luận về 4 host đã chốt chưa?** Đã chốt trong phạm vi đã chạy. L4 COBYLA p1 đủ 24 bài × 2 seed và thua FF/BFD 0/14/10. Chẩn đoán: 82,6% run trượt ở 4 host là lỗi lấy mẫu, 17,4% là lỗi encoding. Đây là so sánh mô tả, không phải giả thuyết khóa trước. Nguồn: `N36_VALIDATION.md`, `N37_VALIDATION.md`.

## 10. Bản đồ thư mục

| Nơi | Dùng để tìm |
|---|---|
| `src/` | Mô hình placement, QUBO/Ising, QAOA và baseline cổ điển. |
| `experiments/`, `experiments/hard/`, `experiments/hard2/` | Campaign, benchmark, báo cáo và mã vẽ hình. |
| `notebooks/` | Notebook từng bước; xem đặc biệt N31–N34 dưới dạng chỉ đọc. |
| `data/instances/`, `data/benchmarks/` | Input nhỏ và bộ benchmark đã khóa. |
| `data/reference_results/phase7_hard/` | Kết quả thô, protocol, báo cáo N31–N37. |
| `experiments/knapsack_b/`, `data/reference_results/phase8_knapsack_b/` | Mã, protocol và kết quả hướng B (B1); xem `B1_README_FIRST.md`. |
| `experiments/knapsack_b2/`, `data/reference_results/phase8_knapsack_b2/` | Bước B2 (thử lại thứ tự host); xem `B2_README_FIRST.md`. |
| `figures/legacy_restyled/`, `figures/n31/` đến `figures/n37/` | PNG/SVG và `figure_manifest.json`. |
| `docs/`, `NEN_CONG_THUC.md`, `N*_README_FIRST.md`, `N*_VALIDATION.md` | Đặc tả, công thức, cách chạy và kết luận kiểm chứng. |
| `tests/`, `tasks/` | Test, kế hoạch, script hỗ trợ và lịch N37b. |

Nguồn bản đồ: `CLAUDE.md`, các README N31–N37 và `tasks/overnight_n37b_plan.md`.
