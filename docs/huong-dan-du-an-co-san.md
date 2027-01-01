---
layout: default
title: "Áp BMAD vào dự án có sẵn code và SDD"
description: "Hướng dẫn từng bước: đưa dự án đã có code và tài liệu spec-driven (spec, plan, task) vào một kế hoạch BMAD chung, đồng bộ trạng thái về SDD, và dùng các công cụ mới của bản 0.9–0.10."
keywords: "BMAD, SDD, spec-kit, brownfield, dự án có sẵn, bmad:adopt-sdd, chạy đêm"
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
   Nếu `/plugin` vẫn báo bản cũ, gỡ ra rồi cài lại `bmad@bmad-method-harness`. Trên VS Code, làm việc này trong màn hình `/plugins`.
2. **Commit toàn bộ dự án** để còn khôi phục được.
3. Mở Claude Code ở thư mục gốc dự án.

## 2. Ghi lại hiện trạng

Nói: **"Document this codebase"** (hoặc gọi `/bmad:document-project`).

Claude **chỉ đọc**, không sửa gì, rồi viết `bmad-output/project-documentation.md` gồm:
- stack, cấu trúc, luồng chính, quy ước code;
- **Existing Artifact Conventions**: SDD của bạn nằm ở đâu, đặt tên ra sao, ghi trạng thái thế nào (`- [ ] T012`, `Status: Todo`…);
- **đề xuất vùng**: thư mục nào là code cũ, thư mục nào là tài liệu cũ.

👉 **Đọc kỹ bảng *Existing Artifact Conventions***. Các bước sau dựa vào nó; chỗ nào sai thì bảo Claude sửa ngay.

## 2b. Vẽ lại quy trình nghiệp vụ (nên làm)

Nói: **"Vẽ lại quy trình nghiệp vụ"** (hoặc gọi `/bmad:bpm`).

1. Claude quét code (chỉ đọc), liệt kê các điểm vào: API, cron/job, event, trường trạng thái, lời gọi hệ thống ngoài. Bạn cùng Claude chốt danh sách quy trình cần vẽ.
2. Với mỗi quy trình, Claude tạo trong `bmad-output/business-processes/`:

| File | Sơ đồ | Trả lời câu hỏi |
|---|---|---|
| `BP-NNN-<tên>.md` + `.bpmn` | Sơ đồ BPMN 2.0: pool, làn theo người/hệ thống, gateway, sự kiện lỗi/hết giờ, hệ thống ngoài | Ai làm gì, theo thứ tự nào, điều gì quyết định nhánh rẽ? |
| `bpmn-viewer.html` | Mọi quy trình BPMN trong một trang | Mở bằng trình duyệt, bấm vào bước để xem giải thích và nguồn code |
| `LC-NNN-<thực thể>.md` | State diagram | Đơn/hóa đơn có những trạng thái nào, cái gì làm nó chuyển trạng thái? |
| `INT-NNN-<tên>.md` | Sequence diagram | Trao đổi gì với cổng thanh toán/ERP, lỗi thì sao, có thử lại không? |
| `index.md` | Bản đồ tổng | Các quy trình nối nhau thế nào, quy trình nào nằm ở module nào, ứng với FR nào |

3. Trong mỗi file, các thành phần được trình bày như sau:
   - **Bước:** đánh số khớp với sơ đồ, giải thích bằng lời thường, dẫn nguồn `src/...:dòng`. Chỗ suy đoán ghi `[Inference]`.
   - **Luật nghiệp vụ:** ghi dạng `BR-NN`, kèm giá trị cụ thể và vị trí trong code.
   - **Nhánh ngoại lệ:** lỗi, hủy, hết hạn, chạy lại.
   - **Bảng chênh lệch:** so với PRD/SDD; mỗi chỗ lệch thành một CQ.
**Đã có tài liệu phân tích luồng** (BA hoặc khách viết: trang HTML chia làn theo vai, file `.md` từng luồng, file `.json`, SOP): nói **"vẽ từ tài liệu phân tích `<đường dẫn>`"** (intent From doc).
- Nên đưa dữ liệu gốc (`.md`, `.json`) thay vì chỉ trang HTML. Tài liệu nằm ngoài dự án thì Claude hỏi rồi chép nguyên vẹn vào `bmad-output/sources/<tên>/`, kèm `SOURCE.md` ghi nguồn và phiên bản. Bản gốc không bị sửa.
- Mỗi luồng thành một BP `Status: as-documented`: làn = vai trong tài liệu, quy tắc thành `BR-NN` trích nguyên văn nguồn của tài liệu (sổ tay, SOP, biên bản), "chờ bước của luồng khác" thành message flow.
- Mỗi chỗ tài liệu ghi "chưa nói / chưa rõ" thành một CQ, không đoán. Có code thì thêm bảng chênh lệch "tài liệu ghi vs code làm".
- Sau đó nói "hành trình người dùng": `bmad:journeys` đọc các BP này để đề xuất 3–7 hành trình.

4. Kiểm tra: `bash "<thư mục plugin>/scripts/py.sh" "<thư mục plugin>/skills/bpm/scripts/bpm_check.py"` (model BPMN hợp lệ, số bước khớp bảng, nguồn tồn tại, file `.bpmn` không cũ hơn `.md`), rồi nói "validate các sơ đồ" để subagent opus soát lại.

Quy trình (BP) là BPMN: mở `bpmn-viewer.html` bằng trình duyệt (cần internet để tải bpmn-js), hoặc mở file `.bpmn` bằng Camunda Modeler, extension VS Code "BPMN Editor" hoặc kéo vào demo.bpmn.io. File `.bpmn` được sinh từ phần *BPMN model* cuối file `.md` bằng `bpmn_build.py`; đừng sửa tay file `.bpmn`. Vòng đời (LC), tích hợp (INT) và bản đồ tổng (index) vẽ bằng D2 (bố cục đẹp, gọn hơn), ngay dưới là bản Mermaid dự phòng cùng số bước. D2 hiện trong `bpmn-viewer.html` khi trang được mở qua http: chạy `bpmn_build.py --serve` rồi mở link localhost, hoặc dùng extension VS Code "Live Preview". Mở thẳng file (`file://`) thì viewer hiện bản Mermaid kèm ghi chú; GitHub cũng chỉ hiện Mermaid. Sơ đồ LC / INT cũ chỉ có Mermaid: nói "chuyển sang D2". Đã có sơ đồ BP dạng Mermaid cũ: nói "chuyển sang BPMN". Khi code đổi, nói "cập nhật sơ đồ quy trình" để chỉ vẽ lại phần bị ảnh hưởng.

## 2c. Xem flow chính chạy từng bước, có video (nên làm)

Thứ tự: **thiết lập hệ thống → đặt tên luồng → hành trình → quay video**. Làm thiết lập trước để lúc quay, tour không dừng vì thiếu người dùng, vai trò hay cài đặt.

0. Tab kế hoạch, nói: **"setup trước khi chạy"** hoặc **"quét setup"** (`/bmad:setup-map`). Claude chỉ đọc code, không chạy app, rồi viết hai file:
   - `bmad-output/system-setup.md`: những gì phải có trước khi dùng được chương trình, theo đúng thứ tự làm.
     - **L0 môi trường:** lệnh chạy, cổng, dịch vụ cần có (DB, Redis, mail). Biến môi trường **chỉ ghi tên**; Claude không đọc file `.env` thật và không ghi giá trị bí mật.
     - **L1 khởi tạo:** admin đầu tiên, migration, lệnh seed. **L2 tổ chức:** công ty, chi nhánh, kho.
     - **L3 vai trò và quyền:** ma trận vai trò × quyền theo phân hệ. **L4 người dùng:** tạo, mời, gán vai trò.
     - **L5 cài đặt:** mỗi cài đặt kèm câu "bật thì luồng nào đổi thế nào". **L6 danh mục:** sản phẩm, bảng giá, thuế, đánh số chứng từ.
     - Mỗi mục ghi ai/cái gì tạo ra nó (màn hình, seed, biến môi trường, lệnh, hệ thống ngoài) và mục nào phải làm trước.
   - `bmad-output/flow-catalog.md`: **danh mục luồng nghiệp vụ** với tên gợi ý theo dạng "Động từ + Đối tượng" (Lập đơn bán, Duyệt hoàn tiền). Tên lấy từ menu, tiêu đề trang, nút bấm, không lấy từ tên class. Mỗi luồng ghi vai trò thực hiện, màn hình bắt đầu, khi nào xong, độ ưu tiên và các mục setup nó cần.
   - Bạn sửa tên, gộp, bỏ, chọn luồng `critical`, rồi "ok" một lần. Đã chạy `bpm` trước thì mỗi quy trình BP là một luồng và giữ nguyên tên. Từ đó `bpm`, `journeys`, tour và tài liệu đều dùng chung tên này.
   - **Chưa có SDD:** vẫn chạy y nguyên, chỉ trích từ code; tên nào không có nhãn giao diện nào làm chứng thì ghi `[Inference]`, và Claude hỏi bạn những tên đó trước. Hai file này trở thành tài liệu mô tả đầu tiên của chương trình. **Có SDD:** tên tính năng trong SDD được ưu tiên; chỗ SDD và code lệch nhau thành CQ.
   - **Bí mật:** mật khẩu, token, key, DSN chỉ ghi tên, kèm "secret, do <ai> đặt". Claude không bao giờ hỏi giá trị, URL được ghi bỏ phần user/mật khẩu. Script kiểm tra báo FAIL nếu thấy giá trị.
   - Cột *Needs setup* của mỗi luồng ghi mục setup nào luồng đó không chạy được nếu thiếu, kèm lý do (`S-02 (guard: file:dòng)` hoặc `[Inference]`). Chính cột này quyết định J-00 có những bước nào.
   - Kiểm tra: `bash "<thư mục plugin>/scripts/py.sh" "<thư mục plugin>/skills/setup-map/scripts/setup_check.py"` in ra toàn bộ thứ tự thiết lập (để dán vào file) và các chỗ thiếu.
1. Tab kế hoạch, nói: **"flow chính của app là gì?"** (`bmad:journeys` **from code**). Claude đọc sơ đồ BPMN ở bước 2b, route, menu, E2E có sẵn và file seed/fixture, rồi đề xuất 3–7 hành trình, flow chính đánh dấu `critical`. Mỗi bước là một màn hình có thật, dẫn nguồn code, kèm dữ liệu mẫu.
   - **Cần có trước:** Claude tự quét điều kiện trong handler của từng bước (kiểm quyền, phạm vi chi nhánh / tenant, "không tìm thấy", kiểm trạng thái, cấu hình, hạn dùng) bằng `prereq-discover.sh`, rồi tìm cái gì tạo ra từng thứ (`--creates <Tên>`): người làm qua màn hình → bước của **hành trình nền J-00**; seed / migration → `seed`; hành trình khác → `J-NN`; hệ thống ngoài → sandbox. Chỉ chỗ code không trả lời mới thành CQ.
   - Có `flow-catalog.md` thì hành trình lấy đúng các luồng `critical` / `important` và giữ nguyên tên; vai trò lấy từ ma trận L3. **Hành trình nền J-00** đi theo thứ tự thiết lập ở bước 0 và gồm các mục làm trên màn hình mà luồng được chọn ghi ở cột *Needs setup* (cần có mới chạy được), kể cả khi code của bước không lộ ra. Mục không luồng nào cần thì chỉ nằm trong bản đồ, để tour ngắn gọn.
   - Bạn chọn, sửa, rồi "ok".
2. Tab dev, gõ **`/dev-runner:tour --guide`** (chế độ hướng dẫn từng bước từ DB trống + `evidence.bootstrap`, chậm, có lồng tiếng) hoặc **`/dev-runner:tour`** (chế độ kiểm thử nhanh với `evidence.seed`). Claude in kế hoạch: lệnh chạy app, cổng, ngôn ngữ giao diện (tự lấy từ `config.yaml` hoặc `system-setup.md`), vai đăng nhập, bootstrap/seed, và các hành trình nền được thêm vào trước (`--only` để quay đúng cái đã chọn; `--steps 5-7` để quay lại riêng một đoạn). Bạn OK, rồi Claude đi từng bước bằng Playwright của dự án, **quay video có chú thích + lồng tiếng**, chụp ảnh và cắt clip từng bước.
3. Mở kết quả bằng trình duyệt:
   - `bmad-output/evidence/tours/guide.html`: **trang hướng dẫn video từng bước** (KPI tổng quan, lọc theo vai trò, mỗi bước 1 trang gồm clip video 16:9, lời đọc, ô cần nhập, bảng lặp, kết quả phải thấy, và thẻ lỗi + gợi ý sửa nếu kẹt).
   - `bmad-output/evidence/tours/index.html`: **trang tổng hợp kỹ thuật** (KPI, bảng kết quả toàn bộ tour, video cạnh danh sách bước, mọi thẻ lỗi).
   - `bmad-output/map.html`: **bản đồ tổng hợp toàn dự án** (tự cập nhật khi `R tour index` chạy xong, nối hai chiều Setup `S-id` ↔ Luồng `F-id` ↔ BPMN ↔ Journey ↔ từng bước trong `guide.html`).
   - `bmad-output/evidence/tours/<tên>.md`: checklist từng bước kèm ảnh để tự đi lại bằng tay.
4. Nếu có bước bị kẹt: chạy **`R tour triage`** để phân tích nguyên nhân + gợi ý sửa (`fix.json`), rồi **`R tour fix-all`** để sửa hàng loạt lỗi app sau một lần OK (lỗi do thiếu dữ liệu/sai hành trình được tách riêng, không tự sửa code).

**Khi code lỗi hoặc dở dang lúc dịch ngược.** Đọc code không cần biên dịch, nên code lỗi không làm Claude dừng. Quy tắc chung cho setup-map, bpm và journeys là *không sửa, không dừng*:
- Bước nào code dở dang (`TODO`, hàm rỗng), trỏ tới code đã xoá, hay không lần ra được (gọi động, kế thừa, event) thì được ghi `[Broken: lý do · file:dòng]` rồi Claude đi tiếp sang bước hoặc luồng khác. File mang trạng thái `as-built (partial)` / `as-is (partial)`.
- Điều gì trông như lỗi (trạng thái không bao giờ đạt tới, quyền không được kiểm) được ghi vào mục **Code findings**. Đó chỉ là nghi ngờ khi đọc; bạn chọn cái nào cần thì mới chuyển sang `bmad:investigate`. Không có gì bị sửa.
- Mỗi luồng có giới hạn đọc (khoảng 40 file); hết giới hạn thì luồng đó dừng với `[Broken: not traced — budget]`. Mỗi luồng được ghi ra file riêng ngay khi xong, nên phiên bị ngắt chỉ mất một luồng; lần cập nhật sau quét lại các luồng `partial` trước.
- Tour sau đó cho biết bước `[Broken]` có thật sự hỏng khi chạy hay không.
Chi tiết: `resources/reading-broken-code.md` trong plugin.

Hành trình dừng giữa chừng là một phát hiện: lỗi thì `bmad:investigate`, app không còn đúng hành trình thì cập nhật `bmad:journeys`. Plugin không tự cài Playwright; lần đầu quay video, Playwright tải bộ ghi hình riêng của nó vào dự án.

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

Nói: **"Áp BMAD vào SDD cũ"** (hoặc gọi `/bmad:adopt-sdd`).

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
bash "<thư mục plugin>/scripts/py.sh" "<thư mục plugin>/skills/adopt-sdd/scripts/sdd_sync.py" coverage
```

Kết quả liệt kê:
- file SDD chưa được đối chiếu;
- task chưa có story;
- mã FR không có trong PRD;
- story không tồn tại.

Lặp lại đến khi sạch, hoặc đến khi mỗi mục còn lại đã có CQ hoặc lý do ghi trong mục *Gaps and conflicts*.

### Cổng kiểm tra

Nói **"Are we ready to build?"** (`bmad:readiness-check`). Bản này kiểm tra thêm:
- các mã quyết định (D-ID) có được trích đúng chỗ không, và có chỗ nào đi ngược quyết định đã chốt không;
- CQ còn mở;
- story có phạm vi file đi vào code cũ mà chưa có CQ đã chốt.

## 4b. Không commit file BMAD — xuất sang đúng chỗ của dự án (chế độ export)

Dùng khi bạn **không muốn đưa thư mục `bmad-output/` lên repo**. Nhóm vẫn làm việc theo SDD và code cũ, và chỉ thấy nội dung đúng định dạng của dự án.

1. Trong `config.yaml`:
   ```yaml
   brownfield:
     publish: export          # commit (mặc định) | export
     export_docs_dir: "docs"  # nơi đặt sơ đồ quy trình và threat model
   ```
2. Nói **"thiết lập chế độ export"**. Claude sẽ:
   - đưa `bmad-output/` và `CLAUDE.local.md` vào `.git/info/exclude`. Đây là danh sách bỏ qua chỉ có trên máy bạn, nên **không cần sửa `.gitignore`** và không để lại dấu vết BMAD trên repo;
   - nhắc nếu repo đã lỡ commit file BMAD, hoặc `CLAUDE.md` có dòng nhắc BMAD (chuyển những dòng đó sang `CLAUDE.local.md`).
3. Mỗi khi chốt CQ, thêm story, hay trước khi bàn giao, nói **"xuất sang SDD"**. Claude cho bạn xem trước, bạn đồng ý rồi mới ghi:

| Nội dung BMAD | Được ghi vào (đúng định dạng dự án) |
|---|---|
| CQ đã chốt | Mục `## Clarifications` của `spec.md`, dạng `- Q: … → A: …` |
| Yêu cầu mới hoặc sửa | `spec.md` của feature, đúng cách đánh số của nó |
| Quyết định kiến trúc | `plan.md`, hoặc thư mục ADR (chỉ khi repo đã có) |
| Story mới | Dòng task trong `tasks.md` với **mã SDD kế tiếp** (`T0xx`) |
| Sơ đồ quy trình | `docs/business-processes/` |
| Threat model | `docs/security/threat-model.md` |

4. Ba quy tắc giữ cho repo sạch:
   - **Không có mã BMAD trong file commit hay trong code.** `CQ-013` được viết thành «Approval threshold (provisional: 10 triệu)». Ghi chú trong code dùng mã task SDD (`T021 provisional`).
   - **Không đụng chữ người khác viết.** Mỗi đoạn do Claude xuất được bọc bằng dấu ẩn `<!-- bmad:k… -->`. Lần xuất sau chỉ cập nhật đúng đoạn đó.
   - **Hook tự chặn** `git add` thư mục `bmad-output/` và `git commit` có mã BMAD. Có thể tự kiểm tra trước bằng `sdd_export.py leak-check --all`.

Lưu ý:
- Kế hoạch đầy đủ (story chi tiết, quyết định, CQ) chỉ nằm trên máy bạn. Nên sao lưu `bmad-output/`, ví dụ biến nó thành một repo riêng tư.
- Dev tool cần chạy trên máy có `bmad-output/` mới đọc được story đầy đủ.

## 5. Làm việc hằng ngày

### Vòng lặp chính

```text
Có việc mới hoặc sửa việc cũ
  → bmad:prd / bmad:architecture (Update) hoặc bmad:correct-course
  → bmad:epics-and-stories (story mới, trích SDD nếu liên quan)
  → bmad:readiness-check
  → bmad:sprint-planning → bmad:parallel-plan → bmad:dev-handoff
  → (dev tool code)
  → "đồng bộ trạng thái về SDD"
```

Không nhớ bước tiếp theo thì nói **"What's next?"** (`bmad:help`). Nó tự nhắc khi:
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

Nói **"cập nhật SDD map"** (intent *Update*). Claude đối chiếu các mục mới, bổ sung PRD, architecture và story, không đánh số lại mục cũ. Nếu một spec đã đối chiếu bị đổi nội dung làm thay đổi story, Claude chuyển sang `bmad:correct-course`.

### Muốn sửa một file code cũ

1. Claude ưu tiên thiết kế tránh đụng vào: adapter, module mới, điểm mở rộng.
2. Không tránh được thì Claude mở **CQ** nêu đúng đường dẫn file và thay đổi nhỏ nhất cần làm. Bạn chốt.
3. File đó được ghi vào cả *Owned File/Module Scope* lẫn *Legacy Touchpoints* của story.

Thay đổi "bề mặt dùng chung" như schema DB, API, event, config hay phiên bản thư viện cũng cần CQ, kể cả khi không sửa file code cũ nào.

### Muốn tái cấu trúc code cũ

Ở protect mode, `bmad:refactor` không quét vùng code cũ. Muốn refactor vùng đó thì bật `refactor.legacy: true` và chốt một CQ nêu rõ các đường dẫn; mỗi file khi đó là một Legacy Touchpoint. Xem mục 7g của [Hướng dẫn sử dụng](huong-dan-su-dung.html).

## 5b. Chính sách test: test xung đột trong lúc làm, test đầy đủ ở PR cuối

Plugin **lập kế hoạch** test, còn **dev tool chạy**. Mặc định trong `config.yaml`:

```yaml
testing:
  during_epic: "conflict"            # trong lúc làm: chỉ test vùng xung đột
  full_suite: "final-pr"             # test đầy đủ chỉ ở PR cuối
  integration_branch: "integration/next"
  final_pr_requirements: []          # yêu cầu test của dự án/SDD, Claude tự điền kèm nguồn
```

Luồng làm việc:

```text
wave 1: story/1.1, story/2.1 ──merge──▶ integration/next ── kiểm tra merge sạch
wave 2: story/1.2, story/2.2 ──merge──▶ integration/next ── chỉ test VÙNG XUNG ĐỘT
...                                                           (file/module wave này
                                                               đụng chung với wave trước,
                                                               + API/schema/event bị đổi)
xong hết ──▶ PR cuối: integration/next → main ── TEST ĐẦY ĐỦ + yêu cầu của SDD
```

- **Vùng xung đột** do `bmad:parallel-plan` tự tính: các story bị tách ra wave khác nhau vì trùng file hoặc trùng module dùng chung. Kế hoạch `parallelization-plan.md` ghi rõ từng wave cần test những gì.
- **Yêu cầu test của SDD**, ví dụ constitution bắt buộc test đầy đủ hay e2e, hoặc `CONTRIBUTING.md` đòi coverage: `bmad:document-project` và `bmad:adopt-sdd` tự ghi vào `final_pr_requirements` kèm nguồn. Các yêu cầu này **chỉ chạy ở PR cuối**.
- Mỗi story vẫn liệt kê test cần viết cho từng tiêu chí chấp nhận (AC), kèm dòng *Run policy*: không chạy riêng; test thuộc vùng xung đột chạy khi merge wave; tất cả chạy ở PR cuối.
- `handoff-manifest.json` (schema 1.3) có `testPolicy`, nên dev tool biết khi nào chạy gì.
- Muốn quay lại kiểu cũ (mỗi wave một PR vào `main`): đặt `full_suite: "per-wave"`.

### Các chốt an toàn (mặc định bật)

```yaml
testing:
  final_pr_scope: "epic"                      # mỗi epic một nhánh integration/epic-N và một PR cuối
  own_tests_at_merge: ["wave-1", "critical"]  # story nền móng & rủi ro 12–15 chạy test của chính nó khi merge
  sync_main_each_wave: true                   # kéo main vào nhánh tích hợp trước mỗi wave, giữ merge commit
  nightly_ci: false                           # bật nếu dự án có CI
  nightly_ci_workflow: "nightly-full-suite"
```

| Chốt | Tác dụng |
|---|---|
| Story nền móng / rủi ro cao chạy test riêng | Lỗi ở schema, auth… lộ ra ngay khi merge, không lan sang các wave sau |
| SDD chỉ ghi `[x]` sau PR cuối | Story `done` được ghi "In Review" trong SDD. Khi PR cuối pass, nói "đồng bộ trạng thái về SDD, PR cuối đã pass" (`--final-pr-passed`) |
| Kéo `main` mỗi wave, giữ merge commit `merge story X.Y (wave N)` | Không lệch xa `main`. Nếu PR cuối fail thì `git bisect` ra ngay wave và story |
| PR cuối theo epic | PR nhỏ, dễ review. Epic phụ thuộc epic khác thì bắt đầu sau khi epic kia merge |
| Bề mặt dùng chung trong `architecture.md` (mục *Shared Surfaces*) | Bảng DB, event, config, API được tính là xung đột dù không trùng file |

### Chạy đêm và test

`bmad:night` **không bao giờ chạy test**. Hai việc nó làm cho chính sách test:

1. **Việc lập kế hoạch**: tính lại vùng xung đột và bảng test cho các wave còn lại; soát mỗi story có test cho từng tiêu chí chấp nhận (AC) và có dòng Run policy; lập danh sách còn thiếu gì trước PR cuối.
2. **Phân loại lỗi từ CI ban đêm** (khi `nightly_ci: true`):
   - CI chạy test đầy đủ trên nhánh tích hợp mỗi đêm, chỉ cảnh báo, không chặn. Plugin đưa ra spec cho workflow CI dưới dạng một việc DevOps; dev tool là bên viết file CI.
   - Trong đêm, Claude **chỉ đọc** kết quả (`gh run list/view`; các lệnh `gh` khác vẫn bị chặn). Script `test-signal-map.py` lần từ file lỗi ra story, wave và vùng xung đột liên quan.
   - Sáng ra, báo cáo có mục **0. TEST SIGNALS**: lỗi nào, nghi story nào, có phải test chập chờn không. Kèm hồ sơ điều tra và story sửa lỗi ở trạng thái `backlog`, chờ bạn duyệt.

## 6. Các công cụ đi kèm

| Muốn | Nói | Skill / kết quả |
|---|---|---|
| Biết "vì sao" một yêu cầu tồn tại | "D-007 là gì?" | `decision-log.md`: mỗi quyết định có mã `D-NNN`, PRD/ADR/story trích lại |
| Hỏi một chỗ chưa rõ | "raise a CQ" | `bmad:cq` → `cq-log.md`, chốt tạm hoặc chốt hẳn |
| Nghe Claude phản biện | "có cách nào tốt hơn không?" | `bmad:advisory` → `advisory-log.md` (`R-NNN`). Mỗi ý chỉ nêu một lần. |
| Làm rõ một phần tài liệu mỏng | "làm rõ phần NFR" | `bmad:elicit`: bản viết lại trước/sau để bạn duyệt |
| Lập kế hoạch bảo mật | "lập mô hình mối đe dọa" | `bmad:threat-model` → `threat-model.md` + việc bảo mật thành story |
| Tổng kết sau một epic | "retrospective epic 2" | `bmad:retrospective` → `lessons-learned.md` (`L-NNN`), đưa bài học vào story sau |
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

Phiên phải để mở (terminal, hoặc cửa sổ VS Code cùng tab Claude đó). Chạy đêm dùng chung hạn mức sử dụng với ban ngày.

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
