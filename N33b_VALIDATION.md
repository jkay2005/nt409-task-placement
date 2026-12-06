# N33b — kiểm chứng RL

Nguồn số: `data/reference_results/phase7_hard/comparison/run_20261206T024102638094Z/summary.json`. 13.440 dòng N33b giữ nguyên trong CSV gộp: cả nghiệm không khả thi và 12.000 lượt random có mask. Tỉ lệ tính theo bài trước khi gộp; do đó 100 lượt random trên một bài không được coi là 100 bài độc lập. Wilson 95% theo lượt bài × seed có trong JSON.

| Cấp | Linear Q tối ưu | Double DQN tối ưu | PPO tối ưu | FirstFit | BFD | Random mask |
|---|---:|---:|---:|---:|---:|---:|
| L0 | 44,4% | 58,3% | 55,6% | 62,5% | 54,2% | 36,0% |
| L1 | 44,4% | 72,2% | 66,7% | 79,2% | 75,0% | 40,8% |
| L2 | 34,7% | 69,4% | 77,8% | 75,0% | 70,8% | 39,5% |
| L3 | 55,6% | 58,3% | 51,4% | 58,3% | 54,2% | 24,8% |
| L4 | 48,6% | 61,1% | 55,6% | 62,5% | 70,8% | 21,3% |

Thời gian train ba seed (giây), RSS đỉnh (MiB): Linear Q `622,5/619,5/624,0`, `539,5/539,5/538,5`; Double DQN `752,9/755,2/759,6`, `659,0/657,5/659,4`; PPO `222,8/222,7/222,9`, `598,8/570,6/558,8`. Mỗi JSON xác nhận 300.000 bước.

Sanity L0 so với N30 B6 held-out 5×3: N33b Linear Q/DQN/PPO `44,4/58,3/55,6%`; N30 `77,5/76,8/72,0%`. FirstFit/BFD trên N33b L0 `62,5/54,2%`, N30 `56,2/50,0%`. Khác tập bài và phân phối; đây là đối chiếu độ lớn, không phải hồi quy cùng dữ liệu. N33b không có manifest SHA256 riêng cho `results.csv`; manifest báo cáo ghi hash quan sát của CSV và protocol.

Hình: `figures/n33/optimal_rate.png`, `feasibility.png`, `gap_ecdf.png`, `pareto.png` (cùng tên `.svg`).
