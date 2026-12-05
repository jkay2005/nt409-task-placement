# Nền công thức (chưa gồm RL)

## 1. Bài toán gốc (MILP giải trực tiếp)
Ký hiệu: task `i`, host `h`, tài nguyên `r ∈ {CPU, RAM}`. `d[i,r]` là nhu cầu của task, `C[h,r]` là dung lượng của host.

Biến nhị phân:
- `x[i,h] = 1` nếu task `i` đặt lên host `h`.
- `y[h] = 1` nếu host `h` được bật.

Mục tiêu:

$$\min \sum_h y_h$$

Ràng buộc:

$$\sum_h x_{i,h} = 1 \quad \text{(mỗi task nằm trên đúng một host)}$$

$$\sum_i d_{i,r}\,x_{i,h} \le C_{h,r}\,y_h \quad \text{(không quá tải; host tắt không nhận task)}$$

## 2. Đưa sang QUBO
Máy lượng tử chỉ nhận một hàm năng lượng của các bit, không nhận ràng buộc. Vì vậy mỗi ràng buộc được đổi thành một số hạng phạt.

**Bước 1: thêm slack.** Slack `s[h,r]` là phần tài nguyên còn dư. Nó đổi bất đẳng thức thành đẳng thức:

$$\sum_i d_{i,r}\,x_{i,h} + s_{h,r} - C_{h,r}\,y_h = 0, \qquad 0 \le s_{h,r} \le C_{h,r}$$

**Bước 2: viết slack bằng bit.** Số bit là `L = C.bit_length()`, với trọng số `[1, 2, 4, …, 2^(L-2), C − (2^(L-1) − 1)]`.

| C | Trọng số | Số bit |
|---:|---|---:|
| 2 | [1, 1] | 2 |
| 3 | [1, 2] | 2 |
| 4 | [1, 2, 1] | 3 |

**Bước 3: hàm năng lượng.**

$$E = \underbrace{\sum_h y_h}_{\text{mục tiêu}} + P\underbrace{\sum_i\Big(\sum_h x_{i,h} - 1\Big)^2}_{\text{phạt gán task}} + P\underbrace{\sum_{h,r}\Big(\sum_i d_{i,r}x_{i,h} + s_{h,r} - C_{h,r}y_h\Big)^2}_{\text{phạt dung lượng}}$$

- Nếu mọi ràng buộc được thỏa, hai số hạng phạt bằng 0 và `E` bằng số host bật.
- Nếu có vi phạm, phần phạt ít nhất bằng `P`.
- Chọn **`P = m + 1`** (m là số host). Vì số host bật không vượt quá m, mọi chuỗi bit vi phạm có năng lượng cao hơn mọi nghiệm hợp lệ. Do đó cực tiểu của `E` chính là nghiệm tối ưu của bài gốc.
- Điều này chỉ bảo đảm về mặt toán học. Nó **không bảo đảm** QAOA sẽ tìm ra cực tiểu đó.

## 3. Đưa sang Ising
Mỗi bit được đổi thành một spin theo công thức `x = (1 − z)/2`, với `z ∈ {+1, −1}`. Kết quả là toán tử `H` gồm các số hạng `Z_k` và `Z_k Z_l`, thỏa:

$$E(\text{bits}) = \langle \text{bits}|H|\text{bits}\rangle + \text{offset}$$

## 4. QAOA
Mạch có độ sâu `p`. Dự án dùng `p = 2`:

$$|\gamma,\beta\rangle = \prod_{k=1}^{p} e^{-i\beta_k H_M}\; e^{-i\gamma_k H}\; |s\rangle$$

- `e^{-iγH}` là lớp chi phí: gắn pha cho mỗi chuỗi bit theo năng lượng của nó.
- `e^{-iβH_M}` là lớp trộn (mixer): chuyển xác suất giữa các chuỗi bit.
- `|s⟩` là trạng thái ban đầu.
- Máy cổ điển chạy COBYLA để chỉnh các góc `γ, β`, sao cho năng lượng trung bình `⟨H⟩` nhỏ nhất. Tối đa 200 lần gọi hàm.

**Cách chia 25 qubit cho bài 5×3:**

| Nhóm | Số qubit |
|---|---:|
| Gán task (domain-wall, 2 bit mỗi task; 3 mã hợp lệ ứng với 3 host) | 10 |
| `y`: bật host | 3 |
| Slack: 3 host × 2 tài nguyên × 2 bit | 12 |
| **Tổng** | **25** |

**Ba biến thể:**

| Biến thể | Trạng thái ban đầu | Mixer |
|---|---|---|
| `standard_x` | Chồng chập đều mọi chuỗi bit | X trên từng qubit |
| `valid_x` | Chỉ các mã gán hợp lệ | X trên từng qubit |
| `valid_dw` | Chỉ các mã gán hợp lệ | Domain-wall, giữ mã gán luôn hợp lệ |

`valid_dw` bảo đảm phần gán task luôn hợp lệ. Ràng buộc CPU, RAM và slack thì vẫn chỉ dựa vào hàm phạt.

## 5. Thước đo xác suất

$$P_{ground} \le P_{opt} \le P_{valid} \le P_{domain}$$

| Thước đo | Nghĩa |
|---|---|
| `P_domain` | Mã gán task hợp lệ |
| `P_valid` | Xếp được hết task, không host nào quá tải |
| `P_opt` | Hợp lệ và dùng đúng số host tối thiểu |
| `P_ground` | Cả chuỗi bit, kể cả slack, đạt năng lượng nhỏ nhất |

Báo cáo dùng **`P_opt`** làm thước đo chính, vì `P_ground` còn đòi slack phải đúng, nên luôn nhỏ hơn.

---
Nguồn: `docs/problem_spec.md`, `docs/qubo_formulation.md`, `src/qubo.py`, `src/ising.py`, `src/domain_wall_mixer.py`.
