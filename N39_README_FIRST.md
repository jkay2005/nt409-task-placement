# N39 — xác nhận tín hiệu p2 của N38 trên bộ bài mới

N38 cho thấy QAOA p2 hơn p=0 và FF/BFD, nhưng p2 được chọn sau khi đã xem số liệu. N39 kiểm tra lại tín hiệu đó trên 96 bài 4 host mới (`data/benchmarks/nt409_hard_v3`). Bộ bài dùng cùng bộ sinh, cùng luật nhận bài và cùng cơ cấu nhóm như N38, nhưng seed bắt đầu từ 9.000.000 (chưa bước nào dùng). Không bài nào trùng với v1/v2. Vòng lặp và solver giống hệt N38: `experiments/hard3`, không sửa. QAOA p2 được khóa trước làm cấu hình chính.

- Mã: `experiments/hard4/data.py` (sinh bộ bài và baseline), `experiments/hard4/campaign.py` (freeze/run/status/summarize).
- Test: `python -m unittest tests.test_n39_confirm`.
- Baseline: `data/reference_results/phase8_decision/n39_baselines/`. Gồm FF, BFD và các policy RL đã train ở N33b (DQN, PPO, Linear Q × seed 70–72), chạy greedy, không train lại. Cần `torch==2.15.0+cpu`, cùng bản N33b dùng.
- Campaign: `data/reference_results/phase8_decision/n39_qaoa/`. Log: `tasks/overnight_logs_n39/run.log`.
- Kết luận: `N39_VALIDATION.md`.

Thứ tự chạy, từ gốc repo, env `nt409-khiem`:

```
python -m experiments.hard4.data build          # một lần; từ chối nếu thư mục đã tồn tại
python -m experiments.hard4.data baselines
python -m experiments.hard4.campaign freeze     # cần baseline có trước
python -m experiments.hard4.campaign run --tier 4
python -m experiments.hard4.campaign summarize  # bước duy nhất đọc nhãn MILP
```
