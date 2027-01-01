---
layout: default
title: "Hướng dẫn sử dụng"
description: "Từ danh sách việc đến code đang chạy bằng hai lệnh: /bmad:parallel-plan để ra kế hoạch, /dev-runner:run để chạy."
keywords: "BMAD, hướng dẫn sử dụng, Claude Code plugin, lập kế hoạch, chạy song song, dev-runner"
---

# Hướng dẫn sử dụng

## 1. Chỉ cần nhớ ba lệnh

| Lệnh | Gõ ở đâu | Kết quả |
|---|---|---|
| `/bmad:status` | Tab nào cũng được | Bảng: story nào xong, đang chạy, sẵn sàng, chưa chốt, chưa viết |
| `/bmad:parallel-plan` | Tab kế hoạch | Bù hết phần thiếu, chia wave, bàn giao. **Làm một mạch** |
| `/dev-runner:run` | Tab dev (tab mới) | Code, review, merge, test, mở PR |

Dự án đã có danh sách story thì làm đúng hai bước:

```text
/bmad:parallel-plan đợt 2
/dev-runner:run
```

Hai plugin chia việc rõ ràng: `bmad` chỉ lập kế hoạch, không viết code. `dev-runner` viết code theo bản bàn giao của `bmad`.

> Lệnh viết theo Claude Code và Copilot. Trên Antigravity, thay dấu `:` bằng `-`, ví dụ `/bmad-parallel-plan`. Gõ `bmad parallel-plan` không có dấu gạch chéo thì nơi nào cũng hiểu.

## 2. Cài đặt (mỗi máy một lần)

**VS Code:** gõ `/plugins`, tab *Marketplaces* thêm `odoowallet/claude-code-bmad-skills`, rồi tab *Plugins* cài `bmad` và `dev-runner`.

**Terminal:**

```text
/plugin marketplace add odoowallet/claude-code-bmad-skills
/plugin install bmad@bmad-method-harness
/plugin install dev-runner@bmad-method-harness
/reload-plugins
```

Máy cần có `bash` (Windows dùng Git Bash) và Python 3. Cài xong, mở tab mới rồi gõ `/bmad`: thấy danh sách lệnh là được.

Antigravity và Copilot: xem [Quy trình chuẩn, mục 1](quy-trinh-chuan.md).

**Cập nhật:** trên VS Code, gõ `/plugins`, cập nhật *Marketplaces* **trước**, rồi cập nhật từng plugin. Trên terminal:

```text
/plugin marketplace update bmad-method-harness
/plugin update bmad@bmad-method-harness
/plugin update dev-runner@bmad-method-harness
```

Sau đó mở tab mới, vì tab cũ vẫn dùng bản cũ.

## 3. Xem còn thiếu gì

```text
/bmad:status
```

Hoặc nói *"thống kê wave"*, *"cái nào chưa chạy"*, *"cái nào chưa chốt"*. Lệnh này chỉ đọc. Mỗi story nằm đúng một cột, nên cộng lại là đủ số:

| Cột | Nghĩa | Làm gì |
|---|---|---|
| Xong | Đã merge hoặc đã `done` | Không cần làm gì |
| Đang chạy | Agent dev đang làm | Chờ |
| Kẹt | Lượt chạy gác lại, có ghi lý do | Xử lý lý do đó, rồi `/dev-runner:continue` |
| Đã giao, chưa chạy | Có trong bản bàn giao | `/dev-runner:run` |
| Sẵn sàng | Viết đủ, chưa bàn giao | `/bmad:parallel-plan` |
| Chờ story khác | Đứng sau một story chưa viết xong | `/bmad:parallel-plan` |
| Cần kiểm tra | Đã tick task nhưng không thấy merge | Xem lại, đã làm rồi thì đánh dấu `done` |
| Chưa chốt | Còn câu hỏi treo (CQ) | `/bmad:parallel-plan` |
| Viết dở, chưa viết | Story chưa đủ hoặc chưa có file | `/bmad:parallel-plan` |

**Đã merge là xong.** Trạng thái trong file chưa kịp cập nhật thì bảng vẫn tính là xong và không đưa vào kế hoạch lại.

Xem một phần: *"thống kê đợt 2"*, *"thống kê epic 3"*.

## 4. Ra kế hoạch một mạch

```text
/bmad:parallel-plan
```

Ghi kèm phạm vi nếu muốn: `đợt 2`, `đợt 2-12`, `epic 3`. Lệnh này tự đi hết bốn việc, không dừng lại hỏi "làm tiếp không":

1. **Thống kê** phạm vi đó và bỏ qua cái đã xong.
2. **Chốt** mọi câu hỏi treo theo phương án đề xuất, có ghi lại lý do.
3. **Viết nốt** story còn dở hoặc chưa có.
4. **Chia wave và bàn giao**, rồi báo bạn gõ `/dev-runner:run`.

Story nào thật sự không hoàn thành được thì ở lại backlog kèm lý do. Các story khác vẫn đi tiếp.

**Khi nào nó cần bạn?**

- Dự án đặt `cq.preflight: ask`: bạn trả lời một bảng câu hỏi, một lần.
- Thiếu thứ không ai chốt thay được, như hợp đồng với bên thứ ba hoặc duyệt pháp lý. Story liên quan bị để lại, và nó nói rõ cần ai.

Không đồng ý với một quyết định? Nói *"đảo ngược CQ-003"*.

### Chia việc theo đợt

Đợt là một danh sách story cố định, ghi trong `bmad-output/batches.md`:

```text
| Đợt | Nội dung               | Story            |
|-----|------------------------|------------------|
| 2   | Giao ca, đóng cửa đêm  | 2.1, 2.4, epic 5 |
| 3   | Bán hàng đủ bước       | 3.1, 3.2, 3.3    |
```

Chưa có file này thì dán bảng đợt của bạn vào cùng lệnh, nó sẽ tự ghi. Việc phát sinh đưa vào đợt sau, không chen vào đợt đã chốt.

Với nhiều đợt (`đợt 2-12`):

1. Đợt 2 được bàn giao trước, bạn chạy code ngay.
2. Trong lúc đó, nó chốt câu hỏi và viết story cho các đợt sau.
3. Đợt 2 merge xong thì gõ `/bmad:parallel-plan đợt 3`. Lúc này chủ yếu chỉ còn chia wave và bàn giao.

Mỗi đợt là một lượt chạy và một PR.

## 5. Chạy code

1. Mở **tab mới** và chọn chế độ **Auto** (VS Code: nút dưới ô chat; terminal: `claude --permission-mode auto`).
2. Gõ `/dev-runner:run`.
3. Xem kế hoạch nó in ra và trả lời **"ok" một lần**.

Từ đó nó tự chạy: mỗi story một agent code, một agent review, đạt thì merge vào nhánh tích hợp, rồi test. Cuối cùng nó push và mở một PR. Claude Code hỏi quyền **một lần** lúc push. Mặc định bạn là người merge PR.

| Bạn cần | Gõ |
|---|---|
| Xem chạy tới đâu | `/dev-runner:status` |
| Chạy tiếp sau khi tắt tab, máy ngủ, hết quota | `/dev-runner:continue` |
| Dừng tạm | Nói *"dừng lại"* |
| Sửa một bug | `/dev-runner:fix <mô tả>` |
| Xử lý cả thư mục bug của QA | `/dev-runner:fix-list <thư mục>` |
| Sửa theo comment trên PR | `/dev-runner:pr-fix <số PR>` |
| PR bị conflict với `main` | `/dev-runner:sync` |

Trong lúc dev chạy, tab kế hoạch vẫn làm đợt sau được.

## 6. Bắt đầu dự án mới

Chưa có story nào thì đi từ đầu:

1. `/bmad:init`: chọn quy mô dự án (track).
2. Điền `bmad-output/project-context.md`: mục tiêu, người dùng, ràng buộc, việc **không** làm.
3. `/bmad:next`: chạy bước kế tiếp. Gõ lại cho tới khi có danh sách epic.
4. `/bmad:parallel-plan`, rồi `/dev-runner:run`.

| Track | Khi nào | Tài liệu cần có |
|---|---|---|
| Quick Flow | 1–15 story | tech-spec |
| BMad Method | Tính năng lớn, 10–50+ story | PRD, kiến trúc |
| Enterprise | Có yêu cầu bảo mật, tuân thủ | Thêm kế hoạch DevOps và bảo mật |

Muốn đi nhanh nhất cho **một** tính năng: `/bmad:next go <tên tính năng>`. Nó làm mọi bước tới bàn giao theo phương án đề xuất.

**Đã có code sẵn:** xem [Dự án có sẵn](huong-dan-du-an-co-san.md).

**Muốn tài liệu tiếng Việt:** sửa `bmad-output/config.yaml`:

```yaml
languages:
  communication: "Vietnamese"
  document_output: "Vietnamese"
```

## 7. Khi có chuyện

| Tình huống | Làm gì |
|---|---|
| Hỏi mãi không ra kế hoạch | `/bmad:parallel-plan <phạm vi>`. Vẫn bị hỏi lại thì plugin đang là bản cũ: cập nhật rồi mở tab mới |
| Story cứ chạy từng cái một | Nhiều story cùng sửa một file. Nói *"kiểm tra điểm nghẽn"* để biết file nào |
| Yêu cầu thay đổi giữa chừng | `/bmad:correct-course` |
| Thêm một story vào lượt đang chạy | *"thêm story cho epic N: …"*, rồi `/bmad:parallel-plan`. Ở tab dev gõ `/dev-runner:continue` và "ok" cho story mới |
| Lỗi chưa rõ nguyên nhân | `/bmad:investigate` |
| Không biết có gì đang chạy không | *"đang chạy gì"* |
| Lệnh nào cũng bị hỏi quyền | Chọn lại chế độ **Auto** trong tab đó |
| Không thấy lệnh `/bmad…` | `/reload-plugins`, hoặc mở tab mới |

## 8. Đọc thêm

- [Quy trình chuẩn](quy-trinh-chuan.md): cả nhóm làm theo, có ví dụ từng bước.
- [Theo vai trò](huong-dan-theo-vai-tro.md): BA, Tech lead, QA, DevOps, Bảo mật.
- [Sửa bug](huong-dan-sua-bug.md) và [Chạy qua đêm](chay-dem.md).
- [Tra cứu chi tiết](tra-cuu-chi-tiet.md): mọi skill, mọi cấu hình, giao diện, báo cáo, Jira, dọn migration, tái cấu trúc.

---

**BMAD Method™** do [BMAD Code Organization](https://github.com/bmad-code-org/BMAD-METHOD) tạo ra và duy trì. Đây là bản tích hợp độc lập, không phải sản phẩm chính thức của BMAD.
