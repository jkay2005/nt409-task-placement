# N32 — mã hóa gọn và kiểm chứng vét cạn

- `experiments/hard/encoding.py`: Q-std, Q-DW và Q-DW-UP. Q-DW giữ quy ước 3 host của mã cũ. Dung lượng Q-DW dùng slack; Q-DW-UP dùng phạt bất cân bằng, không dùng slack.
- `python -m experiments.hard.encoding_study tune`: chỉ đọc 120 bài validation L0–L2. Grid được ghi trước khi tính; lựa chọn được khóa trong `data/reference_results/phase7_hard/n32_encoding/protocol.json`.
- `python -m experiments.hard.encoding_study evaluate`: đọc bộ test một lần với tham số đã khóa; tạo thư mục run mới, `results.csv`, `summary.json`, `manifest.json`.
- `python -m experiments.hard.figures_n32 <run>`: tạo ba hình tại `figures/n32/`.

Chạy bằng `C:/Users/dotha/anaconda3/envs/quantumlab/python.exe` từ gốc repo. Nghiệm MILP chỉ dùng làm chuẩn đối chiếu sau khi xây và giải QUBO. Không có dữ liệu test trong bước chọn tham số.

Tham khảo: [3] Chancellor (2019), mã domain-wall; [9] Montañez-Barrera et al. (2024), phạt bất cân bằng; [13] Glover et al. (2019), QUBO và phạt bình phương. Thông tin thư mục đầy đủ trong `NEN_CONG_THUC.md`.
