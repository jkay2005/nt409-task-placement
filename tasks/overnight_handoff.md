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
| N32 | xong | (commit N32) | encoding.py, encoding_study.py, phase7_hard/n32_encoding |
| N33b-build | Codex đang build (task n33b-build) | - | experiments/rl_hard, smoke timing |
| Pilot | chờ | - | đo thời gian/eval và RSS Q-DW-UP 13/15/19 qubit |
| N33 | chờ | - | QAOA p=1,2(,3), 5 seed, L0-L2 |
| N33b | chờ | - | RL rl_hard, L0-L4 |
| N34 | chờ | - | tractability |

## Prompt Codex
Lưu ở `tasks/codex_prompt_<bước>.md`.

## Ghi chú N32 (quan trọng cho N33)
- Frozen: A=4, lam1=4, lam2=8 (lam1, lam2 nằm ở biên lưới; ghi là hạn chế, không đổi sau khi freeze).
- Test: L0 20/24 ground optimal (4 false minima), L1 24/24, L2 24/24. L3/L4 BLOCKED.
- P_uniform(opt) trên mọi bitstring: 0.015 / 0.010 / 0.0065 (L0/L1/L2).
- P(opt | khả thi) khi lấy mẫu đều: 0.77 / 0.69 / 0.68. Baseline uniform-feasible rất mạnh; QAOA phải vượt mức này mới nói được "hơn random có mask".
- Hệ số QUBO lớn nhất khoảng 191: N33 nên scale Ising (src/ising.scale_ising) trước COBYLA.
