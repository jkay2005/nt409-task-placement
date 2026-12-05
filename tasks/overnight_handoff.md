# Overnight handoff (N32 -> N34), nhánh `rl_followup`

File này là sổ tiến độ bền. Cập nhật sau mỗi bước. Phiên mới đọc file này trước.

## Quy tắc chạy
- Commit local sau mỗi bước xong (không push). Run dở vẫn commit ledger/checkpoint để không mất.
- Codex build, Claude review. Codex hết token (delegate.py exit 3 / CLAUDE_FALLBACK): thử AGY, rồi Claude tự làm.
- Mỗi task Codex nhỏ (một module + test), để phần xong được commit trước khi token cạn.
- Campaign phải resume được: ledger + hash, chạy lại cùng lệnh là tiếp tục chỗ dừng.
- Không sửa `src/`, dữ liệu frozen, `*_ACTIVE.json`. Protocol freeze trước khi chạy.
- 1 worker, Aer 4 thread, trần 4 GiB, trần 27 qubit. Cắt p=3 trước nếu trễ.

## Trạng thái
| Bước | Trạng thái | Commit | Ghi chú |
|---|---|---|---|
| N31a | xong | fa615c8 | hình cũ vẽ lại |
| N31 | xong | 2a30bba | nt409_hard_v1, 120 test + 200 val |
| N32 | xong | 2546869 | encoding.py, encoding_study.py, phase7_hard/n32_encoding |
| N33b-build | xong | f70982d | rl_hard; smoke ~2-2.7 s/1000 steps; ước 9 run x 300k ≈ 2h |
| Pilot | chờ | - | đo thời gian/eval và RSS Q-DW-UP 13/15/19 qubit |
| N33-build | xong | e88daaa | pilot: tổng ETA 5 tầng ≈ 3.4h |
| N33 | ĐANG CHẠY (chain, 22:21) | - | QAOA p=1,2(,3), 5 seed, L0-L2 |
| N33b | chờ trong chain (sau N33) | - | RL rl_hard, L0-L4 |
| N34 | Codex build (task n34-build); chain tự chạy nếu tractability.py đã commit | - | tractability |

## Prompt Codex
Lưu ở `tasks/codex_prompt_<bước>.md`.

## Ghi chú N32 (quan trọng cho N33)
- Frozen: A=4, lam1=4, lam2=8 (lam1, lam2 nằm ở biên lưới; ghi là hạn chế, không đổi sau khi freeze).
- Test: L0 20/24 ground optimal (4 false minima), L1 24/24, L2 24/24. L3/L4 BLOCKED.
- P_uniform(opt) trên mọi bitstring: 0.015 / 0.010 / 0.0065 (L0/L1/L2).
- P(opt | khả thi) khi lấy mẫu đều: 0.77 / 0.69 / 0.68. Baseline uniform-feasible rất mạnh; QAOA phải vượt mức này mới nói được "hơn random có mask".
- Hệ số QUBO lớn nhất khoảng 191: N33 nên scale Ising (src/ising.scale_ising) trước COBYLA.

## Chuỗi chạy đêm
- Script: `tasks/overnight_chain.ps1`, chạy tách khỏi phiên Claude (Start-Process, PID 19432 lúc 22:21).
- Log: `tasks/overnight_logs/chain.log` và một log cho mỗi stage.
- Mỗi stage xong là tự commit local. Mất điện hoặc lỗi giữa chừng: chạy lại đúng script, các stage resume từ ledger/checkpoint.
- Thứ tự: N33 run (cap 300') -> summarize -> commit -> N33b freeze/run (cap 240') -> evaluate -> commit -> N34 (nếu có) -> commit.
- Sáng mai: gộp results.csv của N33 và N33b, vẽ bộ hình chuẩn, viết N33/N34 README và VALIDATION.
