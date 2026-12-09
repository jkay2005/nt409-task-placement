# Task handoff: team handoff document (repo E:/nt409-task-placement, branch rl_followup)

Write `HANDOFF_REPORT.md` (repo root, Vietnamese, plain clear prose, no hype) so team members can understand the project and start presenting the report.
Read first: CLAUDE.md, NEN_CONG_THUC.md, docs/problem_spec.md, docs/qubo_formulation.md, N31..N37 *_README_FIRST.md and *_VALIDATION.md (N31, N32, N33, N33b, N33c, N34, N36, N37), N30_README_FIRST.md if present, tasks/overnight_n37b_plan.md, figures/*/figure_manifest.json, data/reference_results/phase7_hard/n36_report/run_20261209T021504921080Z/{summary.json,hypotheses.json,scenarios.csv}.

## Rules
- Only create HANDOFF_REPORT.md. Edit nothing else. No commit/push. No experiment runs.
- Every number must come from an existing VALIDATION/README/JSON file; cite the file next to each table. Do not invent numbers. If unsure, omit.
- Never claim quantum advantage. State plainly where QAOA loses.
- Mark clearly as "BẢN NHÁP 2026-12-09": N37 L4 COBYLA p1 has 17 runs running tonight; N37b (extra seeds L3 p1/p2 seeds 1-2, L4 p1 seed 1) and a 4-host diagnosis figure (figures/n36/diagnose_4host.png) arrive by 2026-12-10 09:00; those slots say "sẽ cập nhật".

## Structure
1. Bài toán trong 5 dòng (đặt task CPU/RAM lên host, tối thiểu số host; QUBO; QAOA trên simulator; so với FF/BFD/MILP và RL Linear Q/DDQN/PPO).
2. Kết luận chính (1 trang): điều đã chứng minh, điều chưa đạt, chỗ QAOA thua. Include N33/N33c findings, N34 tractability limit, N36 H1-H4 table (H1/H2/H4 fail, H3 pass), N37 L3/L4 numbers (draft).
3. Mạch trình bày đề xuất: thứ tự slide (khoảng 12-16 slide) từ bài toán -> công thức -> encoding -> benchmark -> QAOA vs cổ điển vs RL -> sampling baseline -> kiểm định N36 -> bài lớn N37 -> giới hạn -> kết luận. Each slide: title, 1-2 key messages, figure path(s).
4. Mục lục hình (bảng): every figure in figures/legacy_restyled, n31, n32, n33, n33c, n34, n36 (png path, which notebook/step, what it shows, how to read axes/colors, which slide, the one sentence to say, what NOT to claim from it). Group by step.
5. Bảng số chính với file nguồn.
6. Công thức và tài liệu tham khảo: point to NEN_CONG_THUC.md sections and docs/; list references [1]-[13] by short name.
7. Cách kiểm tra lại: `python -m unittest discover -s tests` (env quantumlab), notebooks 31-34 read-only, JUPYTER_PATH note, report CLIs (experiments.hard_report, experiments.sampling_baseline, experiments.qaoa_where, experiments.hard2_report).
8. Giới hạn phải nói khi trình bày (exact classical domain-subspace simulation, qubit count N(M-1)+M, penalties frozen, false minima rates, trap known only after MILP, small n per scenario, source cases rho 0.6/0.75, S25 acceptance 24/2727, no hardware runs, no quantum advantage).
9. Câu hỏi thường gặp từ hội đồng và câu trả lời ngắn (5-8 Q&A, honest).
10. Bản đồ thư mục: where code, data, results, figures, docs live.

Final report: section list and line count.
