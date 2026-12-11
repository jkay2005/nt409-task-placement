# N38 — QAOA cho bài toán quyết định "vừa k host?"

N38 đổi cách đặt bài toán cho QAOA. QAOA không còn tối ưu trực tiếp số host. Một vòng lặp cổ điển tăng k bắt đầu từ cận dưới LB, và với mỗi k, QAOA chỉ trả lời câu hỏi "các task có xếp vừa tập k host này không?". LB chỉ tính từ input: là k nhỏ nhất sao cho k host lớn nhất đủ tổng CPU và đủ tổng RAM. Với mỗi k, vòng lặp thử mọi tập k host có tổng dung lượng đủ, tập lớn trước. Một shot chỉ được nhận sau khi qua phép kiểm CPU/RAM cổ điển. Vòng lặp dừng ở tập đầu tiên có shot đạt.

- Mã: `experiments/hard3/decision.py` (lõi), `experiments/hard3/campaign.py` (freeze/run/status/summarize).
- Test: `python -m unittest tests.test_n38_decision`. Bộ mô phỏng không gian con được đối chiếu với statevector Qiskit, sai số ≤1e-10.
- Protocol khóa trước khi chạy: `data/reference_results/phase8_decision/n38_qaoa/protocol.json`.
- Kết quả: cùng thư mục, gồm `results.csv`, `summary.json`, `hypotheses.json`, `manifest.json`. Log chạy: `tasks/overnight_logs_n38/run.log`.
- Kết luận và giới hạn: `N38_VALIDATION.md`.

Chạy từ gốc repo, trong env `nt409-khiem`:

```
python -m experiments.hard3.campaign freeze      # chỉ một lần; từ chối nếu thư mục đã tồn tại
python -m experiments.hard3.campaign run --tier 4
python -m experiments.hard3.campaign status
python -m experiments.hard3.campaign summarize   # bước duy nhất đọc nhãn MILP
```

Bộ bài gồm 96 bài 4 host: v2 S25 (7×4), v2 L3 (8×4), v1 L3 (8×4), v1 L4 (10×4), mỗi nhóm 24 bài. Không sửa `src/`, không sửa kết quả N31–N37.
