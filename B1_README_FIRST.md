# B1 — hướng B: QAOA lấp từng host bằng knapsack

Branch `feat/b-knapsack`. Kế hoạch và các quyết định Q1–Q6 đã chốt: `tasks/plan_huong_b.md`. Số liệu và kiểm định: `B1_VALIDATION.md`.

## Ý tưởng

Thay vì một mạch QAOA giải cả bài min-host (N36/N37), B lấp lần lượt từng host. Mỗi bước là một bài knapsack trên các task còn lại: chọn tập con không vượt CPU/RAM của host và lấp đầy nhất. Mỗi task còn lại là một qubit (tối đa 10), không có slack, one-hot hay biến y.

QUBO một bước, với `g_r = 1 − Σ_i d_ir x_i / C_r`:

```
E(x) = − α Σ_i (cpu_i/C_cpu + ram_i/C_ram) x_i  +  Σ_r [ −4·g_r + 8·g_r² ]
```

Vòng lặp: lấp host theo `cpu/max_cpu + ram/max_ram` giảm dần. Ở mỗi host, QAOA (mixer X, COBYLA trên statevector chính xác) cho phân bố, rút shot, giữ shot khả thi không rỗng có độ lấp lớn nhất. Không shot nào đạt thì đặt task lớn nhất còn vừa (`fallback`). Hết host mà còn task thì `NOT_PLACED`. Solver chỉ đọc input task/host; nhãn MILP chỉ dùng khi chấm.

## Mã và dữ liệu

| Nơi | Nội dung |
|---|---|
| `experiments/knapsack_b/core.py` | QUBO một bước, bộ mô phỏng 2ⁿ, vòng lặp `solve` (`qaoa`, `p0`, `exact`), `ground_state_match` |
| `experiments/knapsack_b/campaign.py` | `select-alpha`, `freeze`, `run`, `status`, `summarize`, `select-config` |
| `tests/test_b_knapsack.py` | 11 test, gồm đối chiếu xác suất với Qiskit `Statevector` (≤1e-10) |
| `data/reference_results/phase8_knapsack_b/alpha_selection.json` | Chọn α=4 trên dev |
| `data/reference_results/phase8_knapsack_b/dev/` | Dev: 88 bài, p∈{1,2,3} × shot∈{16,64,1024} × 3 seed, 3520 run |
| `data/reference_results/phase8_knapsack_b/config_selection.json` | Chọn p1, 1024 shot, kèm lý do và hash `dev/summary.json` |
| `data/reference_results/phase8_knapsack_b/test/` | Test: 96 bài 4 host, 2112 run; `protocol.json`, `results.csv`, `per_case.csv`, `summary.json`, `manifest.json` |
| `tasks/overnight_logs_b1/` | Log chạy dev và test |

Bộ test là 96 bài 4 host của N36/N37 (`nt409_hard_v2` S25, L3; `nt409_hard_v1` L3, L4). Bộ dev: `nt409_hard_v1/validation.json` L3, L4 và `nt409_hard_v2/source.json` M4. Baseline FF/BFD/RL đọc từ `data/reference_results/phase7_hard/n36_report/run_20261210T225426028098Z/per_case.csv`.

Thứ tự thời gian: α chọn trên dev → dev chạy → người dùng chọn (p1, 1024 shot) → protocol test freeze và commit (`372f359`) → test chạy một lần.

## Cách kiểm tra lại

Từ gốc repo, env `nt409-khiem`:

```
python -m unittest tests.test_b_knapsack
python -m experiments.knapsack_b.campaign status --stage test
python -m experiments.knapsack_b.campaign summarize --stage test
```

`status` và `summarize` kiểm hash của `experiments/knapsack_b/*.py`, `experiments/hard2/campaign.py`, `src/*.py`, dữ liệu benchmark và `per_case.csv` N36. `.gitattributes` giữ LF cho `experiments/knapsack_b/*.py` vì hash được tính trên bản LF. Một số file `src/*.py` (ví dụ `src/placement.py`) và `experiments/hard2/campaign.py` được hash ở dạng CRLF của working copy Windows hiện tại (`core.autocrlf=true`). Máy checkout chúng bằng LF sẽ thấy lệch hash; không thêm luật `.gitattributes` cho các file này vì sẽ làm lệch hash của các campaign cũ. Không chạy lại `freeze` hay `select-*`: các lệnh này từ chối ghi đè.

Mô phỏng là statevector cổ điển chính xác (tối đa 10 qubit). Không tuyên bố lợi thế lượng tử.
