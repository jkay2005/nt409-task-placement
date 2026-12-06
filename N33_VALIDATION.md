# N33 — kiểm chứng QAOA

Nguồn số: `data/reference_results/phase7_hard/comparison/run_20261206T024102638094Z/summary.json`. 1.260/1.260 lượt QAOA hoàn tất; 1.440 dòng L3/L4 là `BLOCKED`, không tính như nghiệm thua hay tỉ lệ 0. Bộ tóm tắt N33 được kiểm bằng `tasks/scripts/n33_summarize_audited.py`: `tractability.py` được thêm sau khi khóa protocol; cả 44 hash nguồn đã khóa giữ nguyên. Phần đánh giá dùng QAOA [1], mixer domain-wall [3], Aer [6], COBYLA [7] và mã hóa phạt [9].

| Cấp | `valid_dw` p2 tối ưu / khả thi | `standard_x` p2 tối ưu / khả thi | `valid_dw` p1 tối ưu |
|---|---:|---:|---:|
| L0 | 70,8% / 75,0% | 46,7% / 50,8% | 70,0% |
| L1 | 96,7% / 96,7% | 81,7% / 82,5% | 91,7% |
| L2 | 85,8% / 89,2% | 77,5% / 78,3% | 84,2% |
| L3–L4 | BLOCKED | BLOCKED | BLOCKED |

| Cấp | `valid_dw` p2 bẫy / không bẫy | `standard_x` p2 bẫy / không bẫy |
|---|---:|---:|
| L0 | 80,0% / 60,0% | 52,3% / 40,0% |
| L1 | 93,3% / 98,7% | 71,1% / 88,0% |
| L2 | 68,9% / 96,0% | 53,3% / 92,0% |

Tỉ lệ lấy trung bình từng bài qua năm seed, rồi trung bình qua bài; khoảng Wilson 95% trong JSON tính trên lượt bài × seed. L0 `valid_dw` p2 vẫn cho 30/120 quyết định không khả thi. So với FirstFit theo cùng bài và seed, thắng/hòa/thua lần lượt L0 `37/48/35`, L1 `22/94/4`, L2 `19/84/17`; so BFD là `44/41/35`, `27/89/4`, `22/83/15`. Không khả thi tính là thua, gap ghi `infeasible`.

Trên 12 bài nghiên cứu độ sâu, `standard_x` giảm tỉ lệ tối ưu từ 65,0% (p1) xuống 61,7% (p2) và 51,7% (p3). `valid_dw` tăng 81,7% → 88,3% → 96,7%, nhưng trung bình `P_opt` không tăng đều (0,049 → 0,038 → 0,045). Đó là tập con, không suy rộng thành 72 bài.

Khuếch đại so với lấy mẫu đều trên mã hóa của `valid_dw` p2 có trung vị L0/L1/L2 là 4,22/6,16/10,45. So với lấy mẫu đều **trong nghiệm khả thi**, trung vị là 1,0 ở cả ba cấp, nhưng không phải mọi lượt bằng 1: 930/1.260 lượt bằng 1; toàn bộ trải từ 0,428 đến 2,505. Vì vậy ghi chú ban đầu “mọi placement khả thi đều tối ưu” sai với dữ liệu đã chạy. `P_feasible` trung bình `valid_dw` p2 là 0,136/0,178/0,223; `P_opt` là 0,061/0,059/0,059. Không có bằng chứng hơn baseline uniform-feasible một cách nhất quán.

Hình: `figures/n33/optimal_rate.png`, `win_tie_loss.png`, `gap_ecdf.png`, `feasibility.png`, `amplification.png`, `depth.png`, `pareto.png`, `difficulty_heatmap.png` (cùng tên `.svg`).
