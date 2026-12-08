# N33c — lấy mẫu cổ điển theo quy tắc quyết định của QAOA

Chạy `python -m experiments.sampling_baseline freeze`, rồi `python -m experiments.sampling_baseline run`. Protocol đã khóa; `freeze` lần hai từ chối ghi đè. Kết quả hiện tại: `data/reference_results/phase7_hard/n33c_sampling_baseline/run_20261208T032151668063Z/`; hình: `figures/n33c/sampling_baseline.png` và `.svg`.

Hai sampler lấy K mẫu độc lập rồi chọn mẫu có năng lượng QUBO thấp nhất. `sample_uniform` lấy đều trên mọi bitstring Q-DW-UP. `sample_valid_dw` lấy đều trên trạng thái có mã domain-wall hợp lệ, với bit `y` độc lập và đều; đó là phân phối khởi tạo `valid_dw` khi mọi góc bằng 0 [3]. Năng lượng bằng nhau trong `1e-9` được chọn theo khối lượng xác suất, tương đương mẫu xuất hiện trước. K gồm 1, 8, 64, 256, 1024; 1024 trùng số shots QAOA N33 [1]. Không chạy lại QAOA.

Với nhóm năng lượng g, gọi `S_g` là khối lượng ở năng lượng thấp hơn và `q_g` là khối lượng nhóm: `P(g)=(1-S_g)^K-(1-S_g-q_g)^K`. Trong nhóm, chia theo khối lượng cờ `optimal`/`feasible` đã lưu. Gap khả thi là kỳ vọng `(hosts − milp_hosts)/milp_hosts` có điều kiện quyết định khả thi. MILP chỉ tham gia qua cờ `optimal` của cache khi chấm tối ưu.

Xem bảng đầy đủ và chênh lệch ghép cặp trong `N33c_VALIDATION.md`. `results.csv` ghi xác suất chính xác từng bài, sampler, K; `summary.json` ghi trung bình từng bài rồi trung bình qua bài cho cả 11 chính sách. `manifest.json` và `figure_manifest.json` ghi SHA256 đầu ra.

- Phân tích QAOA giúp ở đâu: chạy `python -m experiments.qaoa_where`; xem bảng theo ρ, tương quan và bẫy trong `N33c_VALIDATION.md`, dữ liệu trong `where_*/groups.json`, hình `figures/n33c/where_qaoa_helps.png`.
