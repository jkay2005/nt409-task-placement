# Kế hoạch 2026-12-09 22:50 đến 2026-12-10 09:00: hoàn tất N37, N37b, chẩn đoán 4 host

Nhánh `rl_followup`, chỉ commit local, không push. Viết trước khi chạy và chờ duyệt.

## Mục tiêu
1. **Hoàn tất N37 L4.** Chạy 17 run L4 10×4 (34 qubit) COBYLA p1 còn pending. Các run này đã có trong protocol N36 đã khóa, nên không sửa gì.
2. **N37b: thêm seed.** Chạy v1 L3 8×4 (28 qubit) COBYLA p1 và p2 với seed 1 và 2; nếu còn giờ thì thêm L4 p1 seed 1. Mục đích là để hai kết luận "p2 không hơn p1" và "QAOA thua FF/BFD ở 4 host" có 3 seed, không phải chỉ 1 seed.
3. **Chẩn đoán 4 host**, chỉ dùng dữ liệu có sẵn, không chạy QAOA. Khi QAOA trượt nghiệm tối ưu, xác định nguyên nhân thuộc loại nào: do encoding, do lấy mẫu, hay do tối ưu góc.

Không làm: L4 seed 2, L4 COBYLA p2 (khoảng 45 phút mỗi run), p3, đổi penalty, đổi số shot, đổi luật quyết định.

## Ràng buộc repo
- Không sửa `src/`, `experiments/hard/`, `experiments/hard2/*.py` hiện có, `data/benchmarks/`, các run cũ, `*_ACTIVE.json`.
- Lý do: `n36_qaoa/protocol.json` có ghi `source_sha256`. Nếu sửa `campaign.py`, việc resume tier 8 sẽ bị chặn.
- Code mới KHÔNG đặt trong `experiments/hard2/`, vì `campaign.source_hashes()` hash mọi `experiments/hard2/*.py`; thêm file vào đó sẽ khóa campaign N36. Code mới đặt ở gốc `experiments/`. Code mới đặt trong module mới. N37b có protocol riêng, khóa trước khi chạy, và thư mục output riêng.
- Giữ mọi run failed hoặc pending trong kết quả.

## Lịch (bây giờ 22:50, hạn bàn giao 09:00)

Nguyên tắc: máy chạy QAOA liên tục, chỉ một tiến trình QAOA nặng tại một thời điểm. Việc build và review chạy song song vì gần như không tốn CPU.

| Giờ | Máy chạy (QAOA) | Song song (build, review) |
|---|---|---|
| 22:55 | **Bắt đầu ngay L4 tier 8** (17 run, protocol N36 đã khóa, không sửa code): `noerrbox.py -m experiments.hard2.campaign run --tier 8 --max-minutes 540` | Codex build `n37b_extend.py` + test (B1) |
| khoảng 23:40 | L4 vẫn đang chạy | Claude review B1, `extend freeze`, commit protocol N37b |
| khoảng 23:50 | L4 vẫn đang chạy | Claude viết `overnight_chain_n37b.ps1` (B4) và chạy script này. Script chờ tiến trình L4 kết thúc rồi mới chạy N37b. |
| 00:00–01:00 | L4 vẫn đang chạy | Codex build `diagnose.py` (B3, chỉ đọc dữ liệu, CPU nhẹ). Claude kiểm số rồi commit. |
| khoảng 01:30–02:30 (tối đa 06:00) | L4 xong, commit. Sau đó N37b tier 1: L3 p1 seed 1–2 (48 run, khoảng 30') | |
| khoảng 02:00–03:00 | N37b tier 2: L3 p2 seed 1–2 (48 run, khoảng 1 h 55) | |
| khoảng 04:00–05:00 | N37b tier 3 (tận dụng giờ trống): L4 COBYLA p1 seed 1 (24 run, khoảng 8 phút mỗi run). Chạy tới hạn, phần chưa chạy ghi pending. | |
| **07:45** | Hạn cứng: dừng run mới, chạy status + summarize, commit | |
| 07:45–08:40 | | Codex cập nhật report (gộp N37b, hình có thanh sai số theo seed). Claude kiểm số, cập nhật N37 README/VALIDATION, commit. |
| 08:40–09:00 | | Giải thích cho bạn kèm hình |

- Không pilot riêng cho N37b: run đầu của tier 1 là pilot. Claude xem thời gian, RSS và leakage của run đó trong log trước khi đi ngủ, tức trước khoảng 02:00 nếu còn thức. Nếu không thì xem buổi sáng.
- L3 seed chạy trước L4 seed 1, vì L3 có thời gian ổn định và quan trọng hơn cho kết luận.

## Matrix N37b (protocol mới, khóa trước khi chạy)

| tier | bài | p | seed | số run | ước tính |
|---|---|---|---|---|---|
| 1 | v1 L3 8×4 (24 bài) | 1 | 1, 2 | 48 | khoảng 30' (35 s/run) |
| 2 | v1 L3 8×4 | 2 | 1, 2 | 48 | khoảng 1 h 55 (141 s/run) |
| 3 | v1 L4 10×4 (24 bài) | 1 | 1 | 24 | khoảng 3,4 h (8,4 phút/run). Chạy phần còn kịp, còn lại pending. |

## Build

### B1. `experiments/n37b_extend.py` (Codex build, Claude review)
- Dùng lại `campaign.run_one`, `domain`, `recorded`, lock, ledger và `guard` bằng import. Không copy code, không sửa `campaign.py`.
- Output: `data/reference_results/phase7_hard/n37b_seeds/`, gồm `protocol.json`, `ledger.json`, `runs/`, `results.csv`, `summary.json`, `manifest.json`.
- Mọi tham số chép nguyên từ `n36_qaoa/protocol.json`: penalty A=4, λ1=4, λ2=8; 1024 shot; maxiter 200, rhobeg 1, tol 1e-4; luật điểm khởi đầu theo seed; double precision; mô phỏng không gian con; trần RAM 4 GiB. Protocol N37b lưu hash của protocol N36.
- CLI: `python -m experiments.n37b_extend freeze|run --tier t --max-minutes m|status|summarize`.
- Test `tests/test_hard2_extend.py` (dưới 60 s):
  - Matrix có đúng 120 dòng.
  - Tham số khớp protocol N36.
  - Từ chối chạy khi source đổi sau freeze.
  - Bỏ qua run đã xong khi resume.
  - Có 1 run nhỏ thật (L3 maxiter thấp, chạy vào thư mục tạm) hoặc mock.
- Không chạy QAOA nặng trong lúc build, vì L4 đang chạy. Test nhỏ thì được.

### B3. Chẩn đoán 4 host: `experiments/hard2_diagnose.py` (Codex build, Claude kiểm số)
- Input:
  - Các run N36 đã có (`runs/*/*.json`: `energy`, `p_opt`, `p_feasible`, `optimal`, `placement`).
  - Domain cache npz (gitignored, có trên máy). Cache nào thiếu thì ghi `NOT_AVAILABLE`, không tạo lại đêm nay để tránh tranh CPU với L4.
  - MILP chỉ dùng làm oracle để chấm.
- Với mỗi run trượt tối ưu, phân loại:
  - **E, encoding**: cực tiểu năng lượng trong miền hợp lệ không phải nghiệm tối ưu MILP. Với luật chọn shot năng lượng nhỏ nhất, QAOA hoàn hảo vẫn trượt.
  - **S, lấy mẫu**: ground state là nghiệm tối ưu, nhưng 1024 shot không trúng. Ghi `1-(1-p_opt)^1024`.
  - **O, tối ưu góc**: `p_opt` của QAOA ≤ `p_opt` của p=0 trên cùng bài, tức góc không khuếch đại. Nhãn O ghi kèm với S.
- Bảng theo size (S21, S23, S25, L3 v2, L3 v1, L4 v1) và theo số host (3 hoặc 4): tỉ lệ E/S/O, `p_opt` QAOA so với p=0, độ khuếch đại.
- Hình `figures/n36/diagnose_4host.{png,svg}` gồm:
  - A: stacked bar E/S/O theo size.
  - B: scatter `p_opt` QAOA theo `p_opt` p=0 (log-log, đường y=x), tô màu theo 3 hoặc 4 host.
- Output `data/reference_results/phase7_hard/n36_report/diagnose_<UTC>/` gồm `per_run.csv`, `groups.json`, `manifest.json`.
- Thêm mục "Vì sao QAOA thua ở 4 host" vào cuối `N36_VALIDATION.md` (giữ nguyên nội dung cũ).
- Claude kiểm độc lập tỉ lệ E trên 3 bài từ domain cache.

### B4. `tasks/overnight_chain_n37b.ps1` (Claude)
- Chờ tiến trình L4 tier 8 kết thúc. Theo dõi bằng PID, ghi PID vào log. Sau đó commit kết quả L4.
- Chạy N37b tier 1 → 2 → 3, commit sau mỗi tier, cuối cùng status + summarize cả hai campaign.
- Dùng wrapper `tasks/scripts/noerrbox.py`, log trong `tasks/overnight_logs_n37b/`.
- Hạn cứng 07:45. `--max-minutes` = số phút còn lại trừ 25 phút dự phòng (một run L4 có thể mất tới 25 phút).

## Tiêu chí xong
- Không còn run pending, hoặc số pending ghi rõ.
- Test mới và test cũ liên quan đều OK.
- Hash `src/`, `experiments/hard/` và protocol N36 không đổi.
- Mọi số trong tài liệu truy được về JSON hoặc CSV của run.

## Rủi ro
- L4 tier 8 chậm (tối đa khoảng 7 h): N37b bị đẩy lùi, tier 3 có thể không chạy, tier 2 có thể chỉ chạy một phần. Phần thiếu ghi pending.
- Codex hết token: Claude tự build `n37b_extend.py` (nhỏ) và `diagnose.py` theo luật fallback.
- Crash native của Aer: không còn dùng Aer, mô phỏng là numpy thuần.
