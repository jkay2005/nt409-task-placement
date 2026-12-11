# B2 — hướng B: vòng lặp knapsack có thử lại thứ tự host

Branch `feat/b-knapsack`. Thiết kế và luật chọn: `tasks/plan_huong_b.md` mục 6b. Số liệu: `B2_VALIDATION.md`. Bước trước: `B1_README_FIRST.md`.

## Thay đổi so với B1

B2 đổi đúng một thứ trong vòng lặp B1: nếu vòng lặp kết thúc `NOT_PLACED`, chạy lại với thứ tự host xoay vòng (`order[i:] + order[:i]`, tối đa 4 thứ tự), dừng ở lần đầu đặt đủ task. Giữ nguyên QUBO, α=4, p1, 1024 shot, COBYLA, luật chọn shot và fallback. Lần thử đầu dùng cùng luồng ngẫu nhiên với B1; nfev và shot cộng dồn qua các lần thử.

Biến thể `retry` được chọn trên dev, chỉ bằng B-exact, trong ba ứng viên (`lookahead`, `largest`, `retry`) theo luật khóa trước. Người dùng duyệt sau khi xem kết quả dev (`dev_review.json`), rồi protocol test được commit (`769ee54`) trước khi chạy test.

**Kết quả test B1 đã được xem trước khi thiết kế B2.** Kết quả test B2 là phân tích sau khi xem test, không phải xác nhận độc lập.

## Mã và dữ liệu

| Nơi | Nội dung |
|---|---|
| `experiments/knapsack_b2/core.py` | Vòng lặp B2 với `variant` ∈ {`base`, `lookahead`, `largest`, `retry`}; import từ `experiments/knapsack_b`, không sửa nó |
| `experiments/knapsack_b2/campaign.py` | `select-variant`, `freeze`, `run`, `summarize`, `dev-review` |
| `tests/test_b2_knapsack.py` | 6 test: `base` tái lập đúng B1; mỗi biến thể sửa được một bài mà B1 bỏ sót |
| `data/reference_results/phase8_knapsack_b2/variant_selection.json` | B-exact trên dev cho 4 biến thể |
| `data/reference_results/phase8_knapsack_b2/dev/`, `dev_review.json` | Dev với `retry`: 616 run; duyệt của người dùng |
| `data/reference_results/phase8_knapsack_b2/test/` | Test: 96 bài 4 host, 672 run; `per_case.csv` có cột B1 và baseline |
| `tasks/overnight_logs_b1/b2_*.log` | Log chạy |

## Cách kiểm tra lại

```
python -m unittest tests.test_b2_knapsack
python -m experiments.knapsack_b2.campaign summarize --stage test
```

`summarize` kiểm hash của `experiments/knapsack_b2/*.py`, `experiments/knapsack_b/*.py`, `experiments/hard2/campaign.py`, `src/*.py`, benchmark, `per_case.csv` N36 và `phase8_knapsack_b/test/per_case.csv`. `.gitattributes` giữ LF cho mã B và B2. Không chạy lại `freeze`, `select-variant` hay `dev-review`: các lệnh này từ chối ghi đè.

Mô phỏng statevector cổ điển chính xác (≤10 qubit). Không tuyên bố lợi thế lượng tử.
