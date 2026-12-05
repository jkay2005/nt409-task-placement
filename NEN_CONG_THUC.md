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

*Nguồn:* mô hình gán $x/y$ kinh điển của bin packing [12]. Bản hai tài nguyên CPU/RAM là vector bin packing; bối cảnh xếp VM lên host theo [10].

## 2. Đưa sang QUBO
Máy lượng tử chỉ nhận một hàm năng lượng của các bit, không nhận ràng buộc. Vì vậy mỗi ràng buộc được đổi thành một số hạng phạt.

**Bước 1: thêm slack.** Slack `s[h,r]` là phần tài nguyên còn dư. Nó đổi bất đẳng thức thành đẳng thức:

$$\sum_i d_{i,r}\,x_{i,h} + s_{h,r} - C_{h,r}\,y_h = 0, \qquad 0 \le s_{h,r} \le C_{h,r}$$

*Nguồn:* thêm slack rồi phạt bậc hai $P(Ax-b)^2$ theo "Transformation #1" của [13], mục 5.

**Bước 2: viết slack bằng bit.** Số bit là `L = C.bit_length()`, với trọng số `[1, 2, 4, …, 2^(L-2), C − (2^(L-1) − 1)]`.

| C | Trọng số | Số bit |
|---:|---|---:|
| 2 | [1, 1] | 2 |
| 3 | [1, 2] | 2 |
| 4 | [1, 2, 1] | 3 |

*Nguồn:* đây chính là mẹo mã hóa log của [2], mục 2.4, phương trình (20): $\sum_{n=0}^{M-1}2^n y_n + (N+1-2^M)\,y_M$, với $N=C$, $M=L-1$.

**Bước 3: hàm năng lượng.**

$$E = \underbrace{\sum_h y_h}_{\text{mục tiêu}} + P\underbrace{\sum_i\Big(\sum_h x_{i,h} - 1\Big)^2}_{\text{phạt gán task}} + P\underbrace{\sum_{h,r}\Big(\sum_i d_{i,r}x_{i,h} + s_{h,r} - C_{h,r}y_h\Big)^2}_{\text{phạt dung lượng}}$$

- Nếu mọi ràng buộc được thỏa, hai số hạng phạt bằng 0 và `E` bằng số host bật.
- Nếu có vi phạm, phần phạt ít nhất bằng `P`.
- Chọn **`P = m + 1`** (m là số host). Vì số host bật không vượt quá m, mọi chuỗi bit vi phạm có năng lượng cao hơn mọi nghiệm hợp lệ. Do đó cực tiểu của `E` chính là nghiệm tối ưu của bài gốc.
- Điều này chỉ bảo đảm về mặt toán học. Nó **không bảo đảm** QAOA sẽ tìm ra cực tiểu đó.
- *Nguồn:* `P = m + 1` là lập luận của nhóm, theo cùng nguyên lý với điều kiện `0 < B·max(c) < A` ở [2], mục 5.2, và nhận xét của [13] (luôn chọn được P đủ lớn, nhưng phải kiểm tra lại tính hợp lệ của nghiệm).

## 3. Đưa sang Ising
Mỗi bit được đổi thành một spin theo công thức `x = (1 − z)/2`, với `z ∈ {+1, −1}`. Kết quả là toán tử `H` gồm các số hạng `Z_k` và `Z_k Z_l`, thỏa:

$$E(\text{bits}) = \langle \text{bits}|H|\text{bits}\rangle + \text{offset}$$

*Nguồn:* ánh xạ bit sang spin theo [2], mục 1.1, phương trình (3)–(4). [2] viết $(1+\sigma^z)/2$; dự án dùng $x=(1-z)/2$ theo quy ước bit của Qiskit. Hai cách chỉ khác nhau ở dấu của $z$.

## 4. QAOA
Mạch có độ sâu `p`. Dự án dùng `p = 2`:

$$|\gamma,\beta\rangle = \prod_{k=1}^{p} e^{-i\beta_k H_M}\; e^{-i\gamma_k H}\; |s\rangle$$

- `e^{-iγH}` là lớp chi phí: gắn pha cho mỗi chuỗi bit theo năng lượng của nó.
- `e^{-iβH_M}` là lớp trộn (mixer): chuyển xác suất giữa các chuỗi bit.
- `|s⟩` là trạng thái ban đầu.
- Máy cổ điển chạy COBYLA để chỉnh các góc `γ, β`, sao cho năng lượng trung bình `⟨H⟩` nhỏ nhất. Tối đa 200 lần gọi hàm.
- *Nguồn:* ansatz QAOA [1]; mixer tổng quát [4]; mô phỏng bằng Aer [6]; COBYLA [7].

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

*Nguồn:* mã domain-wall và mixer giữ miền hợp lệ theo [3].

## 5. Thước đo xác suất

$$P_{ground} \le P_{opt} \le P_{valid} \le P_{domain}$$

| Thước đo | Nghĩa |
|---|---|
| `P_domain` | Mã gán task hợp lệ |
| `P_valid` | Xếp được hết task, không host nào quá tải |
| `P_opt` | Hợp lệ và dùng đúng số host tối thiểu |
| `P_ground` | Cả chuỗi bit, kể cả slack, đạt năng lượng nhỏ nhất |

Báo cáo dùng **`P_opt`** làm thước đo chính, vì `P_ground` còn đòi slack phải đúng, nên luôn nhỏ hơn.

*Nguồn:* bốn thước đo này là **định nghĩa của nhóm**, không lấy từ bài báo.

---
## Tài liệu tham khảo

- [1] E. Farhi, J. Goldstone, S. Gutmann (2014). A Quantum Approximate Optimization Algorithm. arXiv:1411.4028. https://arxiv.org/abs/1411.4028
- [2] A. Lucas (2014). Ising formulations of many NP problems. Frontiers in Physics, 2:5. DOI 10.3389/fphy.2014.00005. https://arxiv.org/abs/1302.5843
- [3] N. Chancellor (2019). Domain wall encoding of discrete variables for quantum annealing and QAOA. Quantum Science and Technology, 4, 045004. DOI 10.1088/2058-9565/ab33c2. https://arxiv.org/abs/1903.05068
- [4] S. Hadfield và cộng sự (2019). From the Quantum Approximate Optimization Algorithm to a Quantum Alternating Operator Ansatz. Algorithms, 12(2), 34. https://arxiv.org/abs/1709.03489
- [5] Google OR-Tools. Solving a MIP Problem. https://developers.google.com/optimization/mip/mip_example
- [6] Qiskit Aer. AerSimulator API documentation. https://qiskit.github.io/qiskit-aer/stubs/qiskit_aer.AerSimulator.html
- [7] SciPy. minimize(method="COBYLA"). https://docs.scipy.org/doc/scipy/reference/optimize.minimize-cobyla.html
- [8] P. Kl. Barkoutsos, G. Nannicini, A. Robert, I. Tavernelli, S. Woerner (2020). Improving Variational Quantum Optimization using CVaR. Quantum 4, 256. https://arxiv.org/abs/1907.04769
- [9] J. A. Montañez-Barrera, D. Willsch, A. Maldonado-Romo, K. Michielsen (2024). Unbalanced penalization: a new approach to encode inequality constraints of combinatorial problems for quantum optimization algorithms. Quantum Science and Technology, 9(2). https://arxiv.org/abs/2211.13914
- [10] A. Beloglazov, J. Abawajy, R. Buyya (2012). Energy-aware resource allocation heuristics for efficient management of data centers for Cloud computing. Future Generation Computer Systems, 28(5), 755–768. DOI 10.1016/j.future.2011.04.017
- [11] Z. Zhou, Y. Du, X. Tian, D. Tao (2023). QAOA-in-QAOA: solving large-scale MaxCut problems on small quantum machines. Physical Review Applied, 19, 024027. DOI 10.1103/PhysRevApplied.19.024027
- [12] M. Delorme, M. Iori, S. Martello (2016). Bin packing and cutting stock problems: Mathematical models and exact algorithms. European Journal of Operational Research, 255(1), 1–20. DOI 10.1016/j.ejor.2016.04.030
- [13] F. Glover, G. Kochenberger, Y. Du (2019). Quantum Bridge Analytics I: a tutorial on formulating and using QUBO models. 4OR, 17(4), 335–371. DOI 10.1007/s10288-019-00424-y. https://arxiv.org/abs/1811.11538

[9] và [11] dùng cho kế hoạch mở rộng (phạt capacity không slack, chia bài lớn); code hiện tại chưa có công thức tương ứng. Mục và phương trình của [2], [13] đã đối chiếu với bản arXiv; số trang bản tạp chí có thể khác.

Mã nguồn tương ứng: `docs/problem_spec.md`, `docs/qubo_formulation.md`, `src/qubo.py`, `src/ising.py`, `src/domain_wall_mixer.py`.
