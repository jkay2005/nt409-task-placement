# Kế hoạch hướng B — QAOA lấp từng host bằng knapsack (lập 2026-12-11)

Tài liệu này dành cho một phiên làm việc mới trong cùng thư mục repo. Đọc hết trước khi làm. Nó có ưu tiên cao hơn các phần lịch sử trong `tasks/plan.md`. Lưu ý: chữ "nhánh A/B/C" trong `tasks/plan.md` cũ nói về một giai đoạn khác (benchmark A tháng 10) và **không** liên quan đến "hướng A/B" ở đây.

## 1. Bối cảnh

Đề tài NT409: đặt task (CPU/RAM) lên host, mỗi task đúng một host, bật ít host nhất. QAOA được so với FF, BFD, RL (Linear Q, DQN, PPO) và MILP. MILP chỉ dùng để chấm điểm sau khi giải. Đặc tả nằm trong `CLAUDE.md`, `docs/problem_spec.md` và `HANDOFF_REPORT.md`.

N37 là ngõ cụt. QAOA giải trực tiếp bài min-host bằng QUBO domain-wall Q-DW-UP, phạt bất cân bằng `A=4, lam1=4, lam2=8`. Ở L4 10×4, QAOA đạt 41,7%, trong khi FF/BFD tốt nhất đạt 75%, và thua FF/BFD 0/14/10. Chẩn đoán trên 230 run trượt ở 4 host: 82,6% là lỗi lấy mẫu (nghiệm tối ưu là ground state nhưng 1024 shot không trúng), 17,4% là lỗi encoding (cực tiểu sai). Nguồn: `N36_VALIDATION.md`, `N37_VALIDATION.md`.

## 2. Quyết định đã chốt với người dùng

- Sau N37 có **hai hướng độc lập, ngang hàng**, không bên nào là chính:
  - **Hướng A**: bài toán quyết định "vừa k host?". Đã làm xong trên branch `feat/n38-decision-k`.
  - **Hướng B**: lấp từng host bằng knapsack. Đây là việc của branch này, `feat/b-knapsack`, tách từ `rl_followup`.
- **B không được dùng gì của A**: không dùng code (`experiments/hard3`–`hard6`), dữ liệu (`nt409_hard_v3`), kết quả hay các lựa chọn thiết kế rút ra từ A (ví dụ "chọn p2", "dùng góc chuyển"). B tự chọn cấu hình trên dữ liệu phát triển của nó. Không merge, không checkout, không đọc kết quả A để thiết kế B.
- Phương pháp lai A+B chỉ làm nếu còn thời gian, và sau khi cả hai hướng có kết quả.
- C (CVaR, hậu xử lý mẫu, khởi tạo góc) và D (phạt Augmented Lagrangian kiểu QAL-BP) là **thành phần**, không phải nhánh. Chúng được thử bằng cách thay đúng một thứ trong một hướng rồi so với chính hướng đó.
- Không warm-start từ FF/BFD, vì FF/BFD là baseline đối chứng.

Lý do tách hai hướng, dùng được khi viết báo cáo: chẩn đoán N37 gợi ra hai nguyên nhân có thể tách riêng. Thứ nhất là xung đột giữa mục tiêu Σy và các hạng phạt trong cùng một Hamiltonian; A nhắm vào nguyên nhân này. Thứ hai là miền tìm kiếm quá lớn khi một mạch gánh toàn bộ bài; B nhắm vào nguyên nhân này. Hai hướng độc lập, cùng bộ test và cùng baseline thì mới tách được đóng góp của từng hướng. Bài học trực tiếp: H1 của N38 (hướng A) đổi hai thứ cùng lúc nên không tách được nguyên nhân. Tài liệu nền cho B: Rehman và cộng sự 2023, QAOA cho knapsack (ICC 2023, DOI 10.1109/ICC45041.2023.10279239); Zhou và cộng sự, QAOA-in-QAOA; Montañez-Barrera và cộng sự 2024, phạt bất cân bằng cho knapsack (mục [9] trong `NEN_CONG_THUC.md`).

## 3. Thiết kế B (bản nháp, chưa khóa)

Vòng lặp chỉ dùng input task/host:

```
còn_lại = mọi task; số_host = 0
for host theo thứ tự cố định (xem quyết định mở Q2):
    nếu còn_lại rỗng: dừng
    dựng QUBO knapsack: chọn tập con của còn_lại để đặt lên host này
    QAOA -> rút shot -> giữ shot qua phép kiểm CPU/RAM cổ điển, có giá trị lớn nhất
    đặt các task được chọn lên host, xóa khỏi còn_lại; số_host += 1
nếu hết host mà còn task: kết quả NOT_PLACED (giữ trong record)
```

QUBO của một bước, với biến `x_i ∈ {0,1}` cho mỗi task còn lại:

```
E(x) = − Σ_i v_i x_i  +  Σ_r [ −lam1·g_r + lam2·g_r² ],   g_r = 1 − (Σ_i d_ir x_i) / C_r
```

- Không có slack, không có one-hot, không có biến y. Số qubit bằng số task còn lại, tối đa 10, tức 2¹⁰ = 1024 trạng thái. Mô phỏng statevector chính xác rất rẻ. Có thể đối chiếu với Aer như N36 đã làm (sai số ≤1e-10).
- Mixer X tiêu chuẩn và trạng thái đầu |+⟩^n: mọi chuỗi bit đều là một lựa chọn hợp lệ về mặt cấu trúc.
- Hệ số phạt đề xuất giữ `lam1=4, lam2=8` như N32 (đã khóa từ trước A). Thang của `v_i` so với phạt là quyết định mở Q1.
- Shot "đạt" là shot không vượt CPU/RAM. Nếu không shot nào đạt và không có task nào được chọn, dùng luật dự phòng (Q4).

Giới hạn cần nói từ đầu: lấp tham lam theo từng host không đảm bảo tối ưu toàn cục. B là một heuristic cùng loại với FF/BFD. Với 2 tài nguyên, một host được lấp "đầy" theo `v_i` vẫn có thể để lại nhóm task lệch.

## 4. Dữ liệu (đề xuất, người dùng chưa xác nhận: hỏi lại trước khi khóa)

- **Test**: 96 bài 4 host đã có từ N36/N37, gồm `nt409_hard_v2` S25 (24) và L3 (24), `nt409_hard_v1` L3 (24) và L4 (24), split `test`. Baseline đã có sẵn theo từng bài trong `data/reference_results/phase7_hard/n36_report/run_20261210T225426028098Z/per_case.csv`: các cột `FirstFit`, `BFD`, `best_ffbfd`, `linear_q`, `dqn`, `ppo`, `best_rl`, `qaoa_p1`, `qaoa_p2`, `p0`, `milp_hosts`. Không cần chạy lại.
- **Phát triển** (chọn p, chọn góc, chọn `v_i`, chọn thứ tự host): `nt409_hard_v1/validation.json` L3 và L4 (40 + 40 bài 4 host), cùng `nt409_hard_v2/source.json` M4 (8 bài 4 host). Tuyệt đối không chỉnh B trên bộ test.
- Nhãn MILP: `labels.json` của từng benchmark. Chỉ đọc trong bước summarize.
- Hướng A sau này có thể đem so trên cùng 96 bài test (A đã chạy N38 trên đúng bộ này). Phép so đó là việc của giai đoạn đối chiếu, không phải của B.

## 5. Đối chứng bắt buộc cho B

1. **p=0**: cùng vòng lặp, thay QAOA bằng lấy mẫu đều, cùng số shot và seed.
2. **Knapsack cổ điển chính xác**: cùng vòng lặp, mỗi bước duyệt hết 2ⁿ ≤ 1024 trạng thái. Đây là trần của chính vòng lặp B. Nếu bản này đã ngang FF/BFD thì QAOA chỉ còn vai trò bộ lấy mẫu.
3. **FF/BFD, RL, MILP**: lấy từ `per_case.csv` ở trên.
4. **Cân ngân sách shot**: tính cả số lần đánh giá năng lượng nếu có huấn luyện góc. So với p=0 được cho cùng tổng số shot.

## 6. Quyết định mở (hỏi người dùng trước khi khóa protocol)

- **Q1** — Giá trị `v_i`: đề xuất `cpu_i/C_cpu + ram_i/C_ram` của host đang lấp, và thang so với phạt.
- **Q2** — Thứ tự lấp host (host không đồng nhất, CPU/RAM từ 8 đến 12): đề xuất host có tổng dung lượng lớn trước, chỉ dựa trên input.
- **Q3** — Cấu hình QAOA: p nào (1, 2, 3), COBYLA từng bài hay góc chung chọn trên bộ phát triển. Phải chọn bằng dữ liệu phát triển của B, không dựa vào kết quả A.
- **Q4** — Luật dự phòng khi không shot nào đạt: ví dụ đặt task lớn nhất còn lại lên host, hoặc dừng và ghi NOT_PLACED.
- **Q5** — Xác nhận bộ test và bộ phát triển ở mục 4.
- **Q6** — Giả thuyết khóa trước. Gợi ý: B-QAOA hơn B-p=0; B-QAOA hơn max(FF, BFD); B-QAOA hơn RL tốt nhất. Kiểm định dấu một phía theo cặp bài, α = 0,05, n = 96.

### Đã chốt với người dùng (2026-12-11)

- **Q1**: `v_i = α·(cpu_i/C_cpu + ram_i/C_ram)` theo host đang lấp. α chọn trong {2, 3, 4, 5, 6} trên dev bằng duyệt hết 2ⁿ, không cần QAOA. Tiêu chí: tỉ lệ bước (trên quỹ đạo của B-exact) mà ground state QUBO khả thi và có giá trị lấp bằng nghiệm knapsack ràng buộc tối ưu. Hòa thì lấy α nhỏ hơn. Lý do: với `lam1=4, lam2=8`, năng lượng mỗi tài nguyên ≈ `−α(1−g) − 4g + 8g²`, cực tiểu tại `g = (4−α)/16`; α=1 kéo host về lấp ~81%.
- **Q2**: lấp host theo `cpu/max_cpu + ram/max_ram` giảm dần (max trên các host của bài), hòa thì theo chỉ số host.
- **Q3**: COBYLA riêng từng bước trên statevector chính xác, maxiter 200, rhobeg 1, tol 1e-4, góc đầu `[0.3]*p + [0.7]*p`, Hamiltonian chia max_abs hệ số Ising. 1024 shot. p chọn trong {1, 2, 3} trên dev theo tỉ lệ đạt MILP trung bình, hòa thì lấy p nhỏ hơn. Ghi nfev.
- **Q3b — quét shot (chốt sau bước 2)**: mỗi bước có tối đa 2¹⁰ = 1024 trạng thái nên 1024 shot gần như duyệt hết, p0 cũng đạt như B-exact. Dev quét shot ∈ {16, 64, 1024} cho cả p0 và QAOA. Cặp (p, shot) được chọn sau khi xem bảng dev, ghi lý do qua `select-config` (lưu hash `dev/summary.json`). Test chạy đủ 3 mức shot với p đã chọn; giả thuyết chỉ dùng mức shot đã chọn, các mức khác là mô tả.
- **Q4**: chọn shot khả thi, không rỗng, có tổng `cpu/C_cpu + ram/C_ram` lớn nhất (hòa: chỉ số nhỏ hơn). Không có shot như vậy thì đặt task còn lại lớn nhất (cùng thước đo) vừa với host, ghi `fallback`. Không task nào vừa host thì bỏ qua host đó. Hết host mà còn task thì `NOT_PLACED`. p=0 dùng cùng luật.
- **Q5**: test 96 bài, dev 88 bài như mục 4 (đã kiểm: không trùng id hay nội dung; nhãn MILP có cho cả hai).
- **Q6**: chỉ số = tỉ lệ đạt số host MILP mỗi bài, trung bình 3 seed (0, 1, 2). H1: B-QAOA > B-p0 (1024 shot). H2: B-QAOA > max(FF, BFD). H3: B-QAOA > RL tốt nhất. Kiểm định dấu một phía theo cặp bài, bỏ cặp hòa, α = 0,05, hiệu chỉnh Holm cho 3 giả thuyết. B-exact và B-p0 ngân sách lớn (`1024·(1+maxiter)` shot mỗi bước) chỉ báo cáo mô tả.

### Trạng thái (2026-12-11)

Bước 1–6 xong. α=4 (dev), người dùng chọn p1/1024 shot, protocol test commit `372f359`, test chạy một lần. H1 không đạt, H2 và H3 đạt. Chi tiết: `B1_README_FIRST.md`, `B1_VALIDATION.md`. Việc mở: giảm tham lam của vòng lặp (17/96 bài `NOT_PLACED`), khớp năng lượng QUBO với tiêu chí chọn shot, đối chiếu A với B, hướng lai A+B.

## 6b. B2 — giảm tham lam của vòng lặp (thiết kế trên dev, chốt 2026-12-11)

Lý do: B1-exact trượt 17/96 bài test (dev 6/88), gần như toàn bài cần đủ 4 host. **Đã xem kết quả test B1 trước khi thiết kế B2**, nên kết quả test B2 là phân tích sau khi xem test, không phải xác nhận độc lập. Mọi lựa chọn của B2 chỉ dùng dev.

Giữ nguyên B1: α=4, p1, 1024 shot, COBYLA, QUBO, thứ tự host, luật fallback. Đổi đúng một thứ, chọn một trong ba biến thể:
- `lookahead`: trong các shot khả thi không rỗng, ưu tiên shot mà phần task còn lại vẫn "có thể vừa" các host chưa dùng: tổng CPU và tổng RAM còn lại không vượt tổng dung lượng các host chưa dùng, và mỗi task còn lại vừa ít nhất một host chưa dùng. Sau đó mới xét độ lấp.
- `largest`: ưu tiên shot có chứa task còn lại lớn nhất (`cpu/max_cpu + ram/max_ram` của bài) nếu task đó vừa host đang lấp. Sau đó mới xét độ lấp.
- `retry`: giữ luật B1; nếu kết thúc `NOT_PLACED` thì chạy lại với thứ tự host xoay vòng (tối đa 4 thứ tự). Ngân sách nfev và shot cộng dồn.

Không dùng FF/BFD, MILP hay duyệt bin packing trong phép nhìn trước.

Luật chọn (khóa trước khi chạy): chạy B-exact cho `base` (B1) và ba biến thể trên 88 bài dev. Chọn biến thể có tỉ lệ đạt MILP cao nhất; hòa thì theo thứ tự `lookahead`, `largest`, `retry`. Nếu không biến thể nào **cao hơn hẳn** `base` trên dev thì dừng B2, không chạy test. Sau đó chạy dev với biến thể đã chọn (exact, p0 1024, QAOA p1 1024, 3 seed) để xác nhận, rồi người dùng duyệt trước khi khóa test.

Giả thuyết test (dấu một phía theo cặp, Holm, α=0,05; B2-QAOA = biến thể đã chọn, p1, 1024 shot, trung bình 3 seed):
- H1: B2-QAOA > B1-QAOA (đọc từ `phase8_knapsack_b/test/per_case.csv`, cột `qaoa`).
- H2: B2-QAOA > max(FF, BFD).
- H3: B2-QAOA > RL tốt nhất.
Mô tả: B2-exact so với B1-exact, B2-p0, số `NOT_PLACED`, ngân sách.

Mã: `experiments/knapsack_b2/` (import từ `experiments/knapsack_b`, không sửa nó). Kết quả: `data/reference_results/phase8_knapsack_b2/`.

Trạng thái B2 (2026-12-11): xong. Dev chọn `retry`; người dùng duyệt; protocol test commit `769ee54`; test chạy một lần. H1–H3 đạt; B2-QAOA 94,8%, B2-exact 96,9%. Chi tiết: `B2_README_FIRST.md`, `B2_VALIDATION.md`. Việc mở: lệch năng lượng QUBO và tiêu chí chọn shot (2 bài), bài thừa host không được thử lại, đối chiếu A với B, lai A+B.

## 7. Các bước

1. Hỏi và chốt Q1–Q6 với người dùng.
2. Viết module mới, ví dụ `experiments/knapsack_b/` (tên tùy chọn, nhưng **không** dùng `hard3`–`hard6` vì A đã dùng trên branch khác). Gồm QUBO một bước, bộ mô phỏng 2ⁿ, vòng lặp, các đối chứng và campaign `freeze/run/status/summarize` theo mẫu `experiments/hard2/campaign.py`. Test `tests/test_b_*.py`, có đối chiếu xác suất với statevector Qiskit.
3. Chạy trên bộ phát triển để chọn cấu hình (Q3), ghi lại quá trình chọn.
4. Khóa protocol: ghi `protocol.json` với hash code, dữ liệu, phiên bản package, giả thuyết, seed, shot. Commit trước khi chạy test.
5. Chạy trên bộ test. Kết quả ghi vào `data/reference_results/phase8_knapsack_b/`.
6. Summarize, kiểm định, viết `B1_README_FIRST.md` và `B1_VALIDATION.md` (hoặc tên bước tương ứng), cập nhật `HANDOFF_REPORT.md` trên branch này.

## 8. Luật của repo (từ `CLAUDE.md`, không được vi phạm)

- Không sửa file nào trong `src/`, không sửa module hay kết quả của các bước trước. Bước mới thêm module mới. Sửa `src/` sẽ làm hỏng kiểm tra hash của mọi campaign cũ.
- Không sinh lại, chọn lại hay di chuyển dữ liệu đã khóa. Không sửa `*_ACTIVE.json`.
- Khóa protocol trước khi chạy và không đổi trong bước đó.
- Solver chỉ nhận input task/host. Nhãn MILP và kết quả duyệt hết chỉ dùng để chấm điểm, không làm input hay warm-start.
- Giữ mọi run thất bại, bị gián đoạn hay không có nghiệm trong record.

## 9. Môi trường

- Python: `C:/Users/Khiem/anaconda3/envs/nt409-khiem/python.exe`, env conda `nt409-khiem`. Env `base` không có numpy.
- Gói chính: numpy 2.5.3, scipy 1.18.1, qiskit 2.5.2, qiskit-aer 0.17.2, qiskit-optimization 0.7.0, ortools 9.15, psutil 7.2.2. Đã cài thêm `torch==2.15.0+cpu` (cùng bản N33b) để chạy policy RL. Không nâng cấp QAOA stack.
- Test chạy từ gốc repo: `python -m unittest tests.<module>`. Cảnh báo DeprecationWarning là nhiễu bình thường. Script nằm ngoài repo cần `PYTHONPATH=.`.
- Campaign dài nên chạy nền và ghi log vào `tasks/overnight_logs_<bước>/`.

## 10. Hướng A ở đâu (chỉ để biết, không dùng cho B)

Branch `feat/n38-decision-k`, gồm các bước N38, N39, N39b, N39c. Tài liệu chính: `N38_VALIDATION.md`, `N39_VALIDATION.md`, `N39b_VALIDATION.md`, `N39c_VALIDATION.md` và `HANDOFF_REPORT.md` trên branch đó. Chỉ xem lại khi đến giai đoạn đối chiếu A với B, sau khi B đã khóa và chạy xong.
