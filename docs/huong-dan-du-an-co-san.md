---
layout: default
title: "Áp BMAD vào dự án có sẵn code và SDD"
description: "Hướng dẫn từng bước: đưa dự án đã có code và tài liệu spec-driven (spec, plan, task) vào một kế hoạch BMAD chung, đồng bộ trạng thái về SDD, và dùng các công cụ mới của bản 0.9–0.10."
keywords: "BMAD, SDD, spec-kit, brownfield, dự án có sẵn, bmad-adopt-sdd, chạy đêm"
---

# Áp BMAD vào dự án có sẵn code và SDD

Hướng dẫn này dành cho dự án **đã có code** và **đã có tài liệu spec-driven (SDD)**, tức các thư mục spec, plan, task như của spec-kit, Kiro, OpenSpec, Taskmaster hoặc cách tự đặt của nhóm. Sau khi làm theo, bạn có:

- **một kế hoạch BMAD chung** cho cả phần cũ lẫn phần mới;
- tài liệu SDD **giữ nguyên chỗ và nội dung**, chỉ dấu trạng thái của task được cập nhật theo story;
- **code cũ được bảo vệ**: muốn sửa file cũ phải có câu hỏi (CQ) do bạn chốt.

Phần cài đặt và cách dùng chung xem ở [Hướng dẫn sử dụng](huong-dan-su-dung.md).

---

## 1. Chuẩn bị (5 phút)

1. Cập nhật plugin lên **0.10.0** trở lên:
   ```text
   /plugin marketplace update bmad-method-harness
   ```
   Nếu `/plugin` vẫn báo bản cũ, gỡ ra rồi cài lại `bmad-planning-orchestrator@bmad-method-harness`.
2. **Commit toàn bộ dự án** để còn khôi phục được.
3. Mở Claude Code ở thư mục gốc dự án.

## 2. Ghi lại hiện trạng

Nói: **"Document this codebase"** (hoặc gọi `/bmad-planning-orchestrator:bmad-document-project`).

Claude **chỉ đọc**, không sửa gì, rồi viết `bmad-output/project-documentation.md` gồm:
- stack, cấu trúc, luồng chính, quy ước code;
- **Existing Artifact Conventions**: SDD của bạn nằm ở đâu, đặt tên ra sao, ghi trạng thái thế nào (`- [ ] T012`, `Status: Todo`…);
- **đề xuất vùng**: thư mục nào là code cũ, thư mục nào là tài liệu cũ.

👉 **Đọc kỹ bảng *Existing Artifact Conventions***. Các bước sau dựa vào nó; chỗ nào sai thì bảo Claude sửa ngay.

## 2b. Vẽ lại quy trình nghiệp vụ (nên làm)

Nói: **"Vẽ lại quy trình nghiệp vụ"** (hoặc gọi `/bmad-planning-orchestrator:bmad-bpm`).

1. Claude quét code (chỉ đọc), liệt kê các điểm vào: API, cron/job, event, trường trạng thái, lời gọi hệ thống ngoài. Bạn cùng Claude chốt danh sách quy trình cần vẽ.
2. Với mỗi quy trình, Claude tạo trong `bmad-output/business-processes/`:

| File | Sơ đồ | Trả lời câu hỏi |
|---|---|---|
| `BP-NNN-<tên>.md` | Flowchart chia làn theo người/hệ thống | Ai làm gì, theo thứ tự nào, điều gì quyết định nhánh rẽ? |
| `LC-NNN-<thực thể>.md` | State diagram | Đơn/hóa đơn có những trạng thái nào, cái gì làm nó chuyển trạng thái? |
| `INT-NNN-<tên>.md` | Sequence diagram | Trao đổi gì với cổng thanh toán/ERP, lỗi thì sao, có thử lại không? |
| `index.md` | Bản đồ tổng | Các quy trình nối nhau thế nào, quy trình nào nằm ở module nào, ứng với FR nào |

3. Trong mỗi file, các thành phần được trình bày như sau:
   - **Bước:** đánh số khớp với sơ đồ, giải thích bằng lời thường, dẫn nguồn `src/...:dòng`. Chỗ suy đoán ghi `[Inference]`.
   - **Luật nghiệp vụ:** ghi dạng `BR-NN`, kèm giá trị cụ thể và vị trí trong code.
   - **Nhánh ngoại lệ:** lỗi, hủy, hết hạn, chạy lại.
   - **Bảng chênh lệch:** so với PRD/SDD; mỗi chỗ lệch thành một CQ.
4. Kiểm tra: `python3 -I "<thư mục plugin>/skills/bmad-bpm/scripts/bpm_check.py"` (số bước khớp bảng, nguồn tồn tại, sơ đồ đúng dạng), rồi nói "validate các sơ đồ" để subagent opus soát lại.

Sơ đồ là Mermaid nên xem trực tiếp được trên GitHub, VS Code (Markdown Preview) hoặc mermaid.live. Khi code đổi, nói "cập nhật sơ đồ quy trình" để chỉ vẽ lại phần bị ảnh hưởng.

## 3. Khởi tạo và chọn chế độ "adopt"

Nói: **"Initialize BMAD"** rồi chọn track (thường là *BMad Method*; *Enterprise* nếu có yêu cầu tuân thủ hoặc hạ tầng phức tạp).

Sau đó mở `bmad-output/config.yaml` và chỉnh khối `brownfield:` cho đúng dự án:

```yaml
brownfield:
  enabled: true
  legacy_code: ["src/**"]                          # code cũ: được bảo vệ
  legacy_docs: ["specs/**", "plans/**", "tasks/**"] # SDD cũ
  new_code: ["src/modules/billing-v2/**"]          # vùng mới (nếu có), ưu tiên hơn vùng cũ
  legacy_docs_mode: adopt                          # đưa SDD vào kế hoạch BMAD
  sdd_writeback: true                              # ghi ngược trạng thái story về task SDD
```

| Chế độ | Ý nghĩa |
|---|---|
| `protect` (mặc định) | SDD đứng riêng. BMAD chỉ lập kế hoạch cho phần mới. |
| `adopt` | SDD trở thành **nguồn** cho kế hoạch BMAD. Mọi việc (cũ và mới) đều đi qua BMAD. |

Nên thêm dòng sau vào `CLAUDE.md` của dự án, để lúc code Claude vẫn nhớ quy tắc:

```text
Trước khi lập kế hoạch hoặc sửa code, đọc và tuân theo mục
"Existing Project Constraints" trong bmad-output/project-context.md.
```

## 4. Đưa SDD vào BMAD

Nói: **"Áp BMAD vào SDD cũ"** (hoặc gọi `/bmad-planning-orchestrator:bmad-adopt-sdd`).

Claude làm lần lượt:

| Bước | Kết quả |
|---|---|
| Kiểm kê mọi file SDD | danh sách spec, plan, task |
| Lập bảng đối chiếu | `bmad-output/sdd-map.md`: mỗi file hoặc task SDD ứng với một mục BMAD |
| Spec → yêu cầu | FR/NFR trong `prd.md`, mỗi mục ghi `[Source: specs/...]` |
| Plan → kiến trúc | `architecture.md` và các ADR "adopted", mỗi quyết định có mã `D-NNN` |
| Task → story | `stories/{epic}.{story}.{slug}.story.md` với phạm vi file, rủi ro, phụ thuộc. Task đã xong thì story là `done`. |
| Chỗ thiếu hoặc mâu thuẫn | **CQ**. Claude không đoán; bạn chốt (chốt tạm cũng được). |

Ví dụ một dòng trong `sdd-map.md`:

```markdown
| SDD item                  | Kind | Locator | BMAD target | Status style |
|---------------------------|------|---------|-------------|--------------|
| `specs/003-auth/spec.md`  | spec | —       | PRD:FR-014  | none         |
| `specs/003-auth/tasks.md` | task | T021    | Story 2.3   | checkbox     |
| `tasks/ops.md`            | task | TASK-7  | Story 5.1   | status-line  |
```

- **Locator**: đoạn chữ xuất hiện trên **đúng một dòng** của file, thường là mã task.
- **Status style**:
  - `checkbox`: dấu `[ ]` / `[x]`;
  - `status-line`: dòng `Status: …` dưới tiêu đề task;
  - `none`: không đồng bộ.

### Kiểm tra độ phủ

Nói **"kiểm tra độ phủ SDD"**, hoặc tự chạy:

```bash
python3 -I "<thư mục plugin>/skills/bmad-adopt-sdd/scripts/sdd_sync.py" coverage
```

Kết quả liệt kê:
- file SDD chưa được đối chiếu;
- task chưa có story;
- mã FR không có trong PRD;
- story không tồn tại.

Lặp lại đến khi sạch, hoặc đến khi mỗi mục còn lại đã có CQ hoặc lý do ghi trong mục *Gaps and conflicts*.

### Cổng kiểm tra

Nói **"Are we ready to build?"** (`bmad-readiness-check`). Bản này kiểm tra thêm:
- các mã quyết định (D-ID) có được trích đúng chỗ không, và có chỗ nào đi ngược quyết định đã chốt không;
- CQ còn mở;
- story có phạm vi file đi vào code cũ mà chưa có CQ đã chốt.

## 5. Làm việc hằng ngày

### Vòng lặp chính

```text
Có việc mới hoặc sửa việc cũ
  → bmad-prd / bmad-architecture (Update) hoặc bmad-correct-course
  → bmad-epics-and-stories (story mới, trích SDD nếu liên quan)
  → bmad-readiness-check
  → bmad-sprint-planning → bmad-parallel-plan → bmad-handoff
  → (dev tool code)
  → "đồng bộ trạng thái về SDD"
```

Không nhớ bước tiếp theo thì nói **"What's next?"** (`bmad-help`). Nó tự nhắc khi:
- có CQ chặn story;
- trạng thái SDD bị lệch so với story;
- một epic đã xong mà chưa có retrospective;
- có báo cáo chạy đêm đang chờ;
- có đề xuất quan trọng (mức *pause*) cần bạn quyết.

### Đồng bộ trạng thái về SDD

Khi story đổi trạng thái (dev tool đánh `in-progress`, `review`, `done`), nói **"đồng bộ trạng thái về SDD"**:

1. Claude chạy thử và cho bạn xem từng thay đổi:
   ```text
   specs/003-auth/tasks.md:14  story 2.3 is done
       - - [ ] T021 Password reset email
       + - [x] T021 Password reset email
   ```
2. Bạn đồng ý thì Claude chạy `--apply`. Mỗi thay đổi được ghi vào `bmad-output/sdd-sync.log`.

Quy tắc:
- Chỉ **dấu trạng thái** của task đã đối chiếu được sửa. Nội dung SDD không bao giờ bị sửa, đổi tên hay chuyển đổi.
- **BMAD là nguồn sự thật**: dấu trạng thái sửa tay trong SDD sẽ bị ghi đè ở lần đồng bộ sau. Muốn đổi trạng thái thì đổi ở story.
- Locator trùng trên nhiều dòng thì script **báo lỗi, không đoán**. Hãy làm locator dài hơn trong `sdd-map.md`, không sửa file SDD.

### Khi ai đó vẫn viết thêm SDD

Nói **"cập nhật SDD map"** (intent *Update*). Claude đối chiếu các mục mới, bổ sung PRD, architecture và story, không đánh số lại mục cũ. Nếu một spec đã đối chiếu bị đổi nội dung làm thay đổi story, Claude chuyển sang `bmad-correct-course`.

### Muốn sửa một file code cũ

1. Claude ưu tiên thiết kế tránh đụng vào: adapter, module mới, điểm mở rộng.
2. Không tránh được thì Claude mở **CQ** nêu đúng đường dẫn file và thay đổi nhỏ nhất cần làm. Bạn chốt.
3. File đó được ghi vào cả *Owned File/Module Scope* lẫn *Legacy Touchpoints* của story.

Thay đổi "bề mặt dùng chung" như schema DB, API, event, config hay phiên bản thư viện cũng cần CQ, kể cả khi không sửa file code cũ nào.

## 6. Các công cụ đi kèm

| Muốn | Nói | Skill / kết quả |
|---|---|---|
| Biết "vì sao" một yêu cầu tồn tại | "D-007 là gì?" | `decision-log.md`: mỗi quyết định có mã `D-NNN`, PRD/ADR/story trích lại |
| Hỏi một chỗ chưa rõ | "raise a CQ" | `bmad-cq` → `cq-log.md`, chốt tạm hoặc chốt hẳn |
| Nghe Claude phản biện | "có cách nào tốt hơn không?" | `bmad-advisory` → `advisory-log.md` (`R-NNN`). Mỗi ý chỉ nêu một lần. |
| Làm rõ một phần tài liệu mỏng | "làm rõ phần NFR" | `bmad-elicit`: bản viết lại trước/sau để bạn duyệt |
| Lập kế hoạch bảo mật | "lập mô hình mối đe dọa" | `bmad-threat-model` → `threat-model.md` + việc bảo mật thành story |
| Tổng kết sau một epic | "retrospective epic 2" | `bmad-retrospective` → `lessons-learned.md` (`L-NNN`), đưa bài học vào story sau |
| Kiểm tra sự thật kế hoạch dựa vào | "kiểm tra claims" | Bảng `## Claims` (`C-NNN`); `claims-lint.sh --decay` báo claim cũ khi code đổi |
| Mở phiên mới mà không mất ngữ cảnh | (tự động) | `project-brain.md`: Claude đọc đầu tiên rồi tóm tắt ≤6 dòng để bạn sửa |

Mỗi story giờ có **điểm rủi ro 5–15**:
- dưới 8 là bình thường;
- 8–11 cần kiểm tra kỹ hơn;
- 12–15 (critical) cần bạn duyệt trước khi chuyển sang `ready-for-dev`.

Điểm này đo **rủi ro của kết quả**, không đo độ lớn của việc.

## 7. Chạy đêm (tùy chọn)

Để Claude tiếp tục **lập kế hoạch** khi bạn vắng mặt:

1. Bật trong `config.yaml`:
   ```yaml
   night:
     enabled: true
     initiative: "queue-only"   # hoặc "planning"
   ```
2. Để Claude Code ở chế độ cho phép sửa file, rồi nói: *"Chạy đêm đến 7h: viết story epic 3, readiness check, làm rõ NFR."*
3. Ban đêm, hook chặn mọi thứ ngoài việc viết tài liệu trong `bmad-output/`:
   - không code, không test, không git commit/push, không xóa file;
   - không chuyển story sang `ready-for-dev`;
   - không đồng bộ ngược về SDD;
   - không quyết thay bạn: chỗ cần quyết được gác lại thành CQ.
4. Sáng ra, gõ bất kỳ tin nhắn nào. Claude đóng phiên đêm và trình bày `bmad-output/night/morning-report-<ngày>.md`: việc cần trả lời, phương án cần chọn, việc cần duyệt.
5. Sau khi bạn quyết xong, nói **"đồng bộ trạng thái về SDD"** nếu có story đổi trạng thái.

Terminal phải để mở. Chạy đêm dùng chung hạn mức sử dụng với ban ngày.

## 8. Câu hỏi thường gặp

**SDD có bị BMAD viết lại không?**
Không. Chỉ dấu `[ ]`/`[x]` hoặc dòng `Status:` của task đã đối chiếu được cập nhật, và chỉ khi `sdd_writeback: true`.

**Nhóm khác vẫn dùng spec-kit (hoặc tool SDD khác) được không?**
Được. File SDD vẫn ở chỗ cũ, đúng format cũ, và trạng thái được giữ cập nhật. Khi họ thêm spec hoặc task mới, chạy intent *Update* để đưa vào kế hoạch.

**Muốn quay lại chế độ cũ?**
Đặt `legacy_docs_mode: protect`. Artifact BMAD vẫn giữ nguyên, chỉ việc ghi ngược trạng thái dừng lại. Claude ghi việc đổi chế độ thành một D-ID.

**Script báo "locator found 2 times"?**
Hai dòng trong file SDD cùng chứa locator. Sửa locator trong `sdd-map.md` cho dài hơn (ví dụ `T012 [P]` hoặc thêm vài chữ của tiêu đề task). Đừng sửa file SDD.

**Ghi ngược bị từ chối?**
Có ba khả năng:
- chưa đặt `legacy_docs_mode: adopt`;
- `sdd_writeback` chưa là `true`;
- đang có phiên chạy đêm mở.

**`brownfield-check.sh` báo vi phạm?**
Có story nhắm vào file code cũ mà chưa có CQ đã chốt nêu đúng đường dẫn đó. Hãy chốt CQ, hoặc đổi thiết kế để không cần sửa file cũ. Đừng sửa `config.yaml` chỉ để vượt qua kiểm tra.
