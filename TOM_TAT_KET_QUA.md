# Tóm tắt kết quả và cách trả lời khi báo cáo

## 1. Bài toán
Xếp 5 task vào 3 server. Mỗi task cần CPU và RAM, mỗi server có giới hạn CPU và RAM. Mỗi task nằm trên đúng một server, không server nào quá tải. Mục tiêu: bật ít server nhất.

Cốt lõi là bài toán xếp đồ vào thùng hai chiều (2D vector bin packing), một bài NP-khó kinh điển. Bối cảnh ứng dụng là xếp máy ảo hoặc container trong cloud. Bài chỉ xét một lần xếp tĩnh: không có thời gian chạy, di chuyển task, độ trễ mạng hay thứ tự ưu tiên.

Dữ liệu: CPU và RAM của mỗi server được chọn độc lập, nên dữ liệu đa dạng và khó hơn cụm server thật (thường đồng nhất). Đây là chủ ý, để thử thuật toán trên nhiều kiểu bài.

Dung lượng (CPU, RAM) của 4 bài cố định:

| Bài | H0 | H1 | H2 | Tối ưu |
|---|---|---|---|---:|
| `a3_dev_n5` | (2, 2) | (3, 3) | (3, 3) | 2 server |
| `v5x3_1` | (2, 3) | (3, 2) | (3, 3) | 2 server |
| `v5x3_2` | (2, 2) | (3, 3) | (2, 3) | 3 server |
| `v5x3_3` | (3, 3) | (2, 3) | (3, 3) | 2 server |

## 1b. Nền công thức

Nguồn: `docs/problem_spec.md`, `docs/qubo_formulation.md`, `src/qubo.py`, `src/ising.py`, `src/domain_wall_mixer.py`, `experiments/rl_5x3/env.py`.

### Bài toán gốc (dùng cho MILP)
Ký hiệu: task `i`, host `h`, tài nguyên `r ∈ {CPU, RAM}`. `d[i,r]` là nhu cầu, `C[h,r]` là dung lượng.

Biến nhị phân:
- `x[i,h] = 1` nếu task `i` đặt lên host `h`.
- `y[h] = 1` nếu host `h` được bật.

$$\min \sum_h y_h$$

Ràng buộc:

$$\sum_h x_{i,h} = 1 \quad \text{(mỗi task đúng một host)}$$

$$\sum_i d_{i,r}\,x_{i,h} \le C_{h,r}\,y_h \quad \text{(không quá tải; host tắt không nhận task)}$$

MILP (OR-Tools) giải trực tiếp mô hình này.

### Đưa sang QUBO (cho QAOA)
Máy lượng tử chỉ nhận hàm năng lượng của các bit, không nhận ràng buộc. Vì vậy mỗi ràng buộc được đổi thành một số hạng phạt.

**Bước 1, đổi bất đẳng thức thành đẳng thức bằng slack.** Slack `s[h,r]` là phần tài nguyên còn dư:

$$\sum_i d_{i,r}\,x_{i,h} + s_{h,r} - C_{h,r}\,y_h = 0, \qquad 0 \le s_{h,r} \le C_{h,r}$$

**Bước 2, viết slack bằng bit.** Số bit là `L = C.bit_length()`, trọng số là `[1, 2, 4, …, 2^(L-2), C − (2^(L-1) − 1)]`. Ví dụ C=2 cho [1, 1], C=3 cho [1, 2], C=4 cho [1, 2, 1].

**Bước 3, hàm năng lượng:**

$$E(x,y,s) = \sum_h y_h + P\sum_i\Big(\sum_h x_{i,h} - 1\Big)^2 + P\sum_{h,r}\Big(\sum_i d_{i,r}x_{i,h} + s_{h,r} - C_{h,r}y_h\Big)^2$$

- Số hạng đầu là mục tiêu: số host bật.
- Hai số hạng sau là phạt: bằng 0 nếu thỏa ràng buộc, ít nhất bằng `P` nếu vi phạm.
- Chọn `P = m + 1` (m là số host). Vì mục tiêu không vượt quá m, mọi chuỗi vi phạm có năng lượng lớn hơn mọi nghiệm hợp lệ. Cực tiểu của E chính là nghiệm tối ưu của bài gốc.
- Bảo đảm này chỉ nói về cực tiểu toàn cục. Nó không bảo đảm QAOA tìm ra cực tiểu đó.

### Đưa sang Ising
Mỗi bit được đổi sang spin theo `x = (1 − z)/2`, với `z ∈ {+1, −1}`. Kết quả là toán tử `H` gồm các số hạng `Z_k` và `Z_k Z_l`, thỏa `E(bits) = ⟨bits|H|bits⟩ + offset`. Code: `src/ising.py`, gọi `to_ising()` của Qiskit.

### QAOA
Mạch độ sâu `p` (dự án dùng p = 2):

$$|\gamma,\beta\rangle = \prod_{k=1}^{p} e^{-i\beta_k H_M}\, e^{-i\gamma_k H}\, |s\rangle$$

- `e^{-iγH}`: lớp chi phí, đánh dấu chuỗi bit theo năng lượng.
- `e^{-iβH_M}`: lớp trộn (mixer), chuyển xác suất giữa các chuỗi bit.
- `|s⟩`: trạng thái ban đầu.
- Máy cổ điển (COBYLA) chỉnh các góc `γ, β` để giảm năng lượng trung bình `⟨H⟩`, tối đa 200 lần gọi hàm.

**25 qubit cho bài 5×3:**
- 10 qubit gán task: mỗi task dùng 2 bit theo kiểu domain-wall. 3 mã hợp lệ ứng với 3 host, mã còn lại không hợp lệ.
- 3 qubit `y` (bật host).
- 12 qubit slack: 3 host × 2 tài nguyên × 2 bit.

**Ba biến thể:**

| Biến thể | Trạng thái ban đầu | Mixer |
|---|---|---|
| `standard_x` | Chồng chập đều mọi chuỗi bit | X trên từng qubit |
| `valid_x` | Chỉ các mã gán hợp lệ | X trên từng qubit |
| `valid_dw` | Chỉ các mã gán hợp lệ | Domain-wall, giữ mã gán luôn hợp lệ |

`valid_dw` giữ phần gán task luôn hợp lệ (`P_domain ≈ 100%`). Ràng buộc CPU, RAM và slack vẫn chỉ được xử lý qua hàm phạt.

### Thước đo xác suất

$$P_{ground} \le P_{opt} \le P_{valid} \le P_{domain}$$

- `P_domain`: mã gán task hợp lệ.
- `P_valid`: xếp được hết task và không quá tải.
- `P_opt`: hợp lệ và dùng đúng số host tối thiểu.
- `P_ground`: toàn bộ chuỗi bit, kể cả slack, đạt năng lượng nhỏ nhất.

### RL (bài toán quyết định tuần tự, MDP)
- **Trạng thái:** vector 45 số, đã chuẩn hóa. Gồm dung lượng và phần còn lại của từng host, host nào đang bật, nhu cầu của từng task, task nào chưa xếp, và số host còn nhận được mỗi task.
- **Hành động:** 15 lựa chọn, `a = 3·task + host`.
- **Mặt nạ (action mask):** chỉ cho chọn task chưa xếp và host còn đủ CPU lẫn RAM.
- **Phần thưởng:** −1 mỗi lần bật thêm host. Nếu kẹt trước khi xếp hết, phạt thêm −4. Hệ số chiết khấu `γ = 1`.
- **Mục tiêu:** tối đa tổng phần thưởng, tức là bật ít host nhất mà không bị kẹt. Với nghiệm hợp lệ, tổng phần thưởng bằng −(số host).

Khác biệt cốt lõi với QAOA: RL không cần hàm phạt cho dung lượng, vì mặt nạ đã chặn mọi nước đi quá tải.

## 2. Kết quả

### QAOA (lượng tử): chạy đúng nhưng còn yếu
- Mô hình lượng tử được kiểm chứng đúng bằng cách thử hết mọi khả năng.
- Trong 3 cách dựng mạch, `valid_dw` tốt nhất.
- Xác suất ra đáp án tối ưu mỗi lần đo chỉ từ 0.2% đến 4.2%. Mỗi bài mất khoảng 17 phút.
- So với các cách chọn ngẫu nhiên (số liệu N29):

| Bài | QAOA `valid_dw` | Tung bit ngẫu nhiên | Mỗi task chọn bừa 1 server |
|---|---:|---:|---:|
| `a3_dev_n5` | 1.54% | 0.10% | 3.29% |
| `v5x3_1` | 0.85% | 0.05% | 1.65% |
| `v5x3_2` | 0.21% | 0.01% | 0.41% |
| `v5x3_3` | 4.21% | 0.17% | 5.76% |

- QAOA hơn tung bit ngẫu nhiên khoảng 16 đến 25 lần, nhưng thua cách "mỗi task chọn bừa 1 server".
- Kết luận: chưa có lợi thế lượng tử ở quy mô này.

### Cổ điển
- MILP đúng cả 4 bài, mỗi bài vài mili giây.
- FirstFit và BFD chỉ đúng 1 trên 4 bài. Hai bài bật thừa 1 server, bài `v5x3_2` bị kẹt hẳn.

### RL (N30, làm thêm theo góp ý của giảng viên)
- 3 thuật toán: Linear Q, Double DQN, PPO. Mỗi thuật toán train 5 lần với 5 seed khác nhau.
- 4 bài cố định: Linear Q đúng cả 4, kể cả `v5x3_2`. DQN và PPO đúng 2 đến 3 bài.
- 80 bài mới chưa từng thấy (held-out), tỉ lệ ra đáp án tối ưu:

| Phương pháp | Tỉ lệ tối ưu |
|---|---:|
| MILP | 100% |
| Linear Q | 77.5% |
| Double DQN | 76.8% |
| PPO | 72.0% |
| FirstFit | 56.2% |
| BFD | 50.0% |

- RL học một lần, sau đó giải mỗi bài khoảng 4 mili giây.
- Lưu ý: chọn ngẫu nhiên nhưng có chặn nước đi sai (action mask) đã hơn QAOA. Phần lớn khoảng cách giữa RL và QAOA đến từ việc chặn nước đi sai, không chỉ từ việc học.

### Một câu
MILP tốt nhất. RL đứng thứ hai và hơn hẳn các quy tắc tham lam. QAOA chạy đúng nhưng ở quy mô nhỏ này chưa hơn được cách cổ điển.

## 3. Cách trả lời câu hỏi
Đổi câu hỏi trong đầu: không phải "quantum có thắng không?" mà là "mình đã kiểm tra quantum đúng đắn chưa?". Báo cáo đã ghi rõ: không đặt điều kiện QAOA phải thắng phương pháp cổ điển.

Mỗi câu trả lời có 3 bước:
1. Nói thẳng kết quả, kể cả khi xấu.
2. Đưa bằng chứng: con số và nguồn.
3. Nói giới hạn: kết luận đúng trong phạm vi nào.

**QAOA thua vậy làm để làm gì?**
Mục tiêu là xây quy trình đúng và kiểm chứng được. Nhóm đã chứng minh mô hình đúng, đo công bằng với cách cổ điển, và thấy rõ nó đang đứng ở đâu. Kết quả âm có kiểm chứng vẫn là kết quả.

**Sao chỉ 5 task?**
25 qubit đã là mức mô phỏng được trên máy. Mỗi qubit thêm vào làm bộ nhớ tăng gấp đôi. Đổi lại, bài nhỏ cho phép thử hết mọi khả năng để kiểm tra đáp án.

**Bao nhiêu task thì quantum thắng?**
Chưa ai biết và chưa có chứng minh. Nếu có lợi thế thì phải ở quy mô hàng trăm đến hàng nghìn qubit trên phần cứng ít lỗi. Ví dụ 100 task × 20 server đã cần khoảng 2000 qubit trở lên. Đồ án chỉ kiểm tra được tính đúng, không kiểm tra được lợi thế.

**Vì sao QAOA không chạy trên 80 bài held-out?**
Khoảng 23 giờ cho mỗi biến thể, cần hơn 4 GiB RAM trống, và protocol đã cố định. Ngoài ra, server có dung lượng 4 cần 3 bit slack thay vì 2, nên số qubit thay đổi theo từng bài.

**RL thêm vào để làm gì?**
Theo góp ý của giảng viên: heuristic là đối thủ yếu, cần thêm một đối thủ có học để so sánh có ý nghĩa hơn.

Nguyên tắc chung:
- Không biết thì nói không biết, rồi nói mình đã kiểm tra được đến đâu.
- Không bào chữa cho quantum.
- Mỗi khẳng định đi kèm một con số hoặc một file.

## 4. Nguồn số liệu
- QAOA: `data/reference_results/phase5_classical_validation/*/quantum_comparison.csv`
- Mốc ngẫu nhiên: `data/reference_results/phase5_classical_validation/*/control_comparison.csv`
- RL: `data/reference_results/phase6_rl5x3/evaluation/` (`results.json`, `heldout_comparison.csv`, `frozen_comparison.csv`)
- Hình: `data/reference_results/phase6_rl5x3/figures/`
- Chi tiết từng bước RL: `N30_VALIDATION.md`
