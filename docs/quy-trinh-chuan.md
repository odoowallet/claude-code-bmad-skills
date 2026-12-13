---
layout: default
title: "Quy trình chuẩn"
description: "Quy trình chuẩn cho cả nhóm: cài đặt, thiết lập dự án, lập kế hoạch bằng bmad, chạy dev bằng dev-runner, mở PR."
keywords: "BMAD, dev-runner, quy trình, Claude Code, VS Code"
---

# Quy trình chuẩn: lập kế hoạch → chạy dev → PR

> Bản trực quan, kèm hai ví dụ từng bước (app sổ thu chi, phần mềm tiệm cầm đồ Next.js + Tauri + sidecar): mở [quy-trinh-chuan.html](quy-trinh-chuan.html) trên trình duyệt.

Tài liệu này dành cho mọi người trong nhóm, kể cả người mới. Làm đúng các bước dưới đây là đủ dùng hằng ngày. Mỗi vai trò (PO/BA, Tech lead, UX, Dev, QA, DevOps, Bảo mật) làm phần nào: xem [Hướng dẫn theo vai trò](huong-dan-theo-vai-tro.md). Khi cần chi tiết, xem [Hướng dẫn sử dụng](huong-dan-su-dung.md).

Có hai plugin, mỗi cái một việc:

| Plugin | Làm gì | Không làm gì |
|---|---|---|
| **`bmad`** | Lập kế hoạch: yêu cầu, kiến trúc, chia story, xếp wave, bàn giao | Không viết code, không chạy test |
| **`dev-runner`** | Chạy dev theo bàn giao: code từng story, review, merge vào nhánh tích hợp, test, sửa lỗi | Push và mở PR chỉ sau **một lần OK** của bạn; không force push, không deploy; tự merge PR chỉ khi bật `auto_merge` |

Người trong nhóm làm ba việc: **chốt quyết định**, **duyệt kế hoạch một lần**, **OK cho push / mở PR và merge PR cuối**.

---

## 1. Cài đặt (mỗi máy, một lần)

| | VS Code (extension Claude Code) | Terminal (CLI) |
|---|---|---|
| Thêm marketplace | `/plugins` → tab *Marketplaces* → thêm `odoowallet/claude-code-bmad-skills` | `/plugin marketplace add odoowallet/claude-code-bmad-skills` |
| Cài plugin | tab *Plugins* → cài `bmad` và `dev-runner`, chọn **Install for you** | `/plugin install bmad@bmad-method-harness`, rồi `/plugin install dev-runner@bmad-method-harness` |
| Tùy chọn | `bmad-cq-gate` (bắt chốt câu hỏi mở trước khi code), `pixi-env` (dự án dùng pixi) | như bên trái |
| Cập nhật | `/plugins` → *Marketplaces* → cập nhật **trước** → *Plugins* → cập nhật từng plugin → mở tab mới | `/plugin marketplace update bmad-method-harness` → `/plugin update <plugin>@bmad-method-harness` |

Kiểm tra: mở tab mới, gõ `/bmad:` và `/dev-runner:`. Phải thấy danh sách lệnh của cả hai.

## 2. Thiết lập dự án (mỗi dự án, một lần)

1. Mở dự án, gõ **`/bmad:init`**. Chọn track:

   | Track | Khi nào |
   |---|---|
   | **Quick Flow** | Tính năng nhỏ, khoảng 1–15 story |
   | **BMad Method** | Sản phẩm hoặc tính năng lớn |
   | **Enterprise** | Có yêu cầu bảo mật, tuân thủ, triển khai nhiều môi trường |

   Dự án đã có code: chạy thêm `bmad:document-project` để plugin hiểu code hiện có. Muốn xem flow chính chạy từng bước: xem mục [Dự án đã có code](#dự-án-đã-có-code-xem-flow-chính-chạy-từng-bước-có-video).
2. Mở `bmad-output/config.yaml` và chốt các mục sau **một lần cho cả nhóm**:

   ```yaml
   publish:
     mention_bmad: false          # code, commit, PR không nhắc tới công cụ lập kế hoạch
   testing:
     e2e:
       scope: affected            # chỉ E2E bị ảnh hưởng
       when: end-of-epic          # chạy một lần khi hết epic
   security:
     level: standard              # strict = mọi story đều soát bảo mật kỹ (fintech, y tế…)
     dep_check: auto              # tự chọn công cụ kiểm tra thư viện của dự án; thiếu thì chỉ liệt kê, không tự cài
   dev_runner:
     allow_all: true              # chạy không hỏi quyền, trừ "sàn an toàn"; mọi lệnh được ghi log
     log: true
     test_focused: "pixi run test {paths}"   # lệnh test của dự án; để trống thì được hỏi lúc duyệt
     test_full: "pixi run test"
     test_failed: "pixi run test {targets}"   # chỉ chạy lại test/package lỗi sau khi sửa
     test_env: "TEST_DB=app_test_{run}"       # mỗi epic một database test riêng
   ```

   **Mỗi lượt chạy chỉ làm cho một epic.** Nhiều epic có thể chạy cùng lúc ở các tab hoặc thư mục khác nhau. Mỗi lượt chỉ đụng story, nhánh tích hợp, worktree và dữ liệu test của epic mình. Để test của hai epic không giẫm lên nhau, đặt `test_env` với `{run}`: mỗi epic có một database test riêng (`{run}` là tên epic, ví dụ `app_test_epic_abc_12`). Chưa đặt thì kế hoạch chạy hiện dòng cảnh báo **Isolation** và đề xuất một mẫu (`runner.py test-env detect`).

Muốn bật `allow_all` một lần cho mọi dự án trên máy: tạo `~/.claude/dev-runner.yaml` gồm `allow_all: true` và `log: true`. Dự án nào cần tắt thì ghi `allow_all: false` trong config của dự án đó.
3. Trên VS Code, đặt chế độ mặc định: Settings → tìm `claudeCode.initialPermissionMode`, chọn *acceptEdits*. Khi chạy dev, chọn **Auto** ở nút dưới ô chat.

## 3. Mỗi epic: hai tab, sáu bước

Luôn dùng **hai tab Claude riêng**. Tab lập kế hoạch dùng `bmad`, tab dev dùng `dev-runner`. Không trộn việc của hai tab vào nhau.

### Tab lập kế hoạch

Không nhớ bước nào thì gõ **`/bmad:next`**. Nó chỉ đúng bước kế tiếp và vì sao.

| # | Bước | Lệnh | Ai quyết |
|---|---|---|---|
| 1 | Yêu cầu | `bmad:prd` (Quick Flow: `bmad:tech-spec`) | PO / lead chốt |
| 1b | **Hành trình người dùng** | `bmad:journeys`: 3–7 hành trình chính, có người dùng cụ thể, **dữ liệu thật** (tên, giá, số lượng) và từng bước "làm gì → thấy gì → màn hình nào". Mỗi hành trình có bảng **Cần có trước** (người & quyền, danh mục, trạng thái, hệ thống ngoài, thời gian) lấy từ điều kiện trong code / tài liệu, kèm cái gì tạo ra nó; việc người làm qua màn hình gom thành **hành trình nền** J-00 | PO / lead **duyệt bằng lời**: đây là kịch bản nghiệm thu |
| 2 | Kiến trúc | `bmad:architecture` (Enterprise: thêm `bmad:devops`, `bmad:threat-model`). Có mục **Demo & test data**: một lệnh dựng app kèm dữ liệu mẫu và tài khoản cho từng vai | lead chốt |
| 2b | **Giao diện** (chỉ khi dự án có giao diện) | `bmad:ux` hỏi hai thẻ. **Thẻ 1, giao diện đến từ đâu:** đã có trong code (chạy Adopt, màn mới bám theo giao diện hiện tại) · có thiết kế nơi khác như Figma, ảnh chụp (ghi làm nguồn, không vẽ lại) · chưa có gì. **Thẻ 2, làm tới đâu:** **Sketch** (wireframe đơn giản bằng chữ + file `wireframe.html` bấm thử được + câu hỏi làm / không làm) hoặc **Full** (thêm `DESIGN.md`: token, component, WCAG). Plugin khuyến nghị Sketch khi chưa có PRD duyệt hay chưa có quyết định làm, Full khi đã quyết làm. Sketch xong mà quyết làm thì nâng lên Full, giữ nguyên wireframe | PO / lead **mở `wireframe.html`, bấm thử các màn**, rồi chọn Go / Go kèm chỉnh sửa / No-go. Chưa Go thì chưa chia story |
| 3 | Chia story | `bmad:epics-and-stories`. Mỗi story gồm phạm vi file, AC **dạng ví dụ Given / When / Then với số liệu thật**, dòng **Journey** (story làm được bước nào của hành trình nào), cách test, dòng E2E, dòng **UI affected** (màn hình nào, trạng thái nào, màn hình mẫu) và dòng **Security**. Story nhạy cảm có thêm AC bảo mật và test bảo mật | lead duyệt |
| 4 | Cổng kiểm tra | `bmad:readiness-check` phải **PASS** mới được code. Story nhạy cảm thiếu AC bảo mật thì **FAIL**. Hành trình quan trọng (`critical`) còn bước chưa có story, hoặc chưa có E2E, thì **FAIL** | — |
| 5 | Xếp wave + bàn giao | `bmad:sprint-planning` → `bmad:parallel-plan` → `bmad:handoff` | — |

Câu hỏi chưa rõ thì **không đoán**. Dùng `bmad:cq` để nêu câu hỏi kèm phương án, rồi người có quyền chốt (tạm hoặc chính thức).

### Tab dev

| # | Bước | Lệnh |
|---|---|---|
| 6 | Chạy dev | Mở tab mới → chọn **Auto** → **`/dev-runner:run`** → xem kế hoạch → trả lời **"ok" một lần** |

Sau khi bạn trả lời "ok", `dev-runner` tự làm đến hết:
- mỗi story một worktree, một **developer (sonnet)**; xong thì một **reviewer (opus)** kiểm tra;
- review đạt thì merge vào **nhánh tích hợp** trên máy, rồi chạy test vùng xung đột;
- trước mỗi merge: **quét secret** trên diff; thấy khóa hoặc token thật thì gác story lại. Story nhạy cảm được reviewer soát thêm phần bảo mật (phân quyền, input, lộ dữ liệu), lỗi bảo mật là lỗi chặn;
- **merge bị xung đột** thì tự gỡ; **test đỏ** thì tự tìm nguyên nhân và sửa;
- việc cần người quyết thì **gác lại**, các story khác vẫn chạy;
- **chụp bằng chứng giao diện**: mọi màn hình trong dòng `UI affected` được chụp trước/sau, theo từng trạng thái và kích thước, bằng Playwright của dự án. Cách chạy app (lệnh, port, đăng nhập) được **tự dò** và hiện trong kế hoạch để bạn xác nhận. Ảnh và `index.md` nằm ở `bmad-output/evidence/`;
- cuối cùng: đồng bộ `main`, chạy E2E và full test một lần, quét secret toàn epic, **kiểm tra thư viện mới thêm**, soi bug (một lượt chung, một lượt riêng bảo mật), rồi in **báo cáo**.

### Kết thúc epic (người làm)

Sau báo cáo, `dev-runner` đi tiếp tới PR theo `dev_runner.finish`:

| `finish` | Đi tới đâu |
|---|---|
| `report` | Dừng ở báo cáo. Bạn tự push và mở PR. |
| `pr` (mặc định) | Không hỏi thêm: lần duyệt kế hoạch đã gồm push và mở PR, nên chỉ còn **một hộp hỏi quyền** của Claude Code lúc push (đó là lần OK duy nhất). Sau đó tự push nhánh tích hợp (không force) và mở PR kèm mô tả viết sẵn. |
| `merged` | Như `pr`, rồi tự sửa CI đỏ, comment review, conflict với nhánh đích, push tiếp cho tới khi PR được merge. Bạn bấm merge; hoặc bật `auto_merge: true` để nó tự merge khi đã approve và CI xanh. |

Nhánh và đích của PR lấy theo bàn giao của **từng epic**, nên sang epic khác không phải sửa config. Muốn đổi riêng cho một lượt chạy, nói lúc duyệt kế hoạch.

Muốn **mở PR sớm để có người review**, rồi mới làm phần dính tới nhánh đích (đồng bộ `develop`, gỡ xung đột, test lại): đặt `dev_runner.sync_base: after-pr`. Plugin mở PR trước, trong lúc chờ review thì đồng bộ `develop`, test lại, push. PR tự cập nhật.

Mỗi lần dừng, plugin in **một thẻ** cố định thay vì để bạn phải hỏi "còn thiếu gì":

```
Đã xong:   6/6 story merged; tests pass; PR #45 open
Còn thiếu: story 2.3 parked: cần chốt giá trị mặc định
PR:        PR #45 open · checks 5✓ 1✗ · review: changes requested
Bước tiếp: CI failed (lint): fixer sửa → push
Chọn:      tiếp tục (/dev-runner:continue) · dừng ở đây
```

1. Đọc thẻ. Trả lời các story bị gác, rồi gõ `/dev-runner:continue`. Plugin làm đúng bước ghi trên thẻ.
1b. **Tự tay đi thử (bắt buộc, 20–30 phút).** Thẻ dừng ở bước **walkthrough** và chỉ đi tiếp khi bạn nói đã đi thử. Mở `bmad-output/evidence/tours/index.md`: mỗi hành trình epic này chạm tới có một **tour**, mỗi bước có ảnh và một ô tick. Chạy app bằng lệnh trên thẻ, nạp dữ liệu mẫu, rồi tự làm lại từng bước như người dùng và tick những gì bạn thấy. Chỗ nào bất ngờ thì kể cho Claude:
   - lỗi so với AC: plugin đề xuất sửa (fixer, opus review);
   - không rõ app *nên* làm gì: mang về tab lập kế hoạch (`bmad:cq` / `bmad:correct-course`).

   Mặc định (`dev_runner.walkthrough: before-merge`) PR vẫn được mở, nhưng chưa "sẵn sàng merge" khi bạn chưa đi thử. Muốn đi thử trước cả khi mở PR thì đặt `before-pr`.
2. Muốn chắc hơn trước PR: `/dev-runner:bugs`.
3. PR cuối là nơi duy nhất chạy full test theo quy định của dự án. Lần push đầu tiên luôn hiện hộp hỏi quyền: đó là lần OK duy nhất.
4. Có comment review trên PR (khi `finish: pr`, hoặc PR không phải của lượt chạy): gõ **`/dev-runner:pr-fix <số PR>`**. Plugin phân loại comment, bạn duyệt một lần, fixer sửa, opus review, plugin soạn sẵn câu trả lời. Với PR của lượt chạy, bản sửa được push lên PR luôn.
5. Ở tab lập kế hoạch: `bmad:report` viết mô tả PR và comment cho task; `bmad:retrospective` rút bài học cho epic sau.

---

### Dự án đã có code: xem flow chính chạy từng bước, có video

Nhận một app đang chạy mà không rõ người dùng đi qua những bước nào: năm bước sau quét thiết lập nền, tìm flow chính trong code (chỉ đọc), rồi quay video từng bước kèm trang hướng dẫn và bản đồ tổng hợp.

| # | Tab | Lệnh | Claude làm | Bạn quyết |
|---|---|---|---|---|
| 1 | kế hoạch | `bmad:document-project` | Quét code: stack, module, cách chạy app, dữ liệu mẫu có sẵn (seed, fixture) | — |
| 2 | kế hoạch | `bmad:setup-map` (*"quét setup"*) | Quét thứ tự thiết lập L0–L6 (`system-setup.md`: lệnh chạy, ngôn ngữ UI, bootstrap, vai trò × quyền, cài đặt) và danh mục luồng (`flow-catalog.md`) | Sửa tên luồng, chốt các luồng `critical`, "ok" |
| 3 | kế hoạch | `bmad:bpm` *(tùy chọn)* | Vẽ quy trình BPMN bằng HTML/SVG tự chứa (`business-processes/bpmn-viewer.html`, không cần mạng cho BPMN), vòng đời/tích hợp D2, mỗi bước dẫn nguồn code | Bấm từng bước, chỉ chỗ sai nghiệp vụ |
| 4 | kế hoạch | `bmad:journeys` **from code** (*"flow chính của app là gì?"*) | Đề xuất 3–7 hành trình + hành trình nền `J-00` theo thứ tự `setup-map`; mỗi bước có cột **Say** (lời đọc), bảng **Repeat step N** cho bước lặp nhiều bản ghi, bảng **Cần có trước** (`prereq-discover.sh`) | Chọn flow, sửa tên/lời đọc, "ok" |
| 5 | dev | **`/dev-runner:tour --guide`** (hoặc `/dev-runner:tour J-01`) | In kế hoạch (lệnh chạy app, cổng, ngôn ngữ giao diện, `evidence.bootstrap` trên DB trống hoặc `evidence.seed`). Sau khi OK: đi từng bước bằng Playwright (chậm, tô sáng ô, con trỏ chuột, lồng tiếng), chụp ảnh và cắt clip từng bước | OK lệnh chạy app và bootstrap/seed |

Kết quả nằm trong `bmad-output/`:
- `evidence/tours/guide.html`: **trang hướng dẫn video từng bước** — tổng quan KPI, bộ lọc vai trò, mỗi bước một trang với clip video (16:9), lời đọc (lồng tiếng local hoặc giọng trình duyệt), bảng ô cần nhập & bảng lặp, kết quả phải thấy, và thẻ lỗi + gợi ý sửa nếu kẹt;
- `evidence/tours/index.html`: **trang tổng hợp kỹ thuật** — KPI kết quả, danh sách toàn bộ tour, video cạnh danh sách bước, dữ liệu đã nhập, và mọi thẻ lỗi;
- `map.html`: **bản đồ tổng hợp toàn dự án** nối hai chiều Setup `S-id` ↔ Luồng `F-id` ↔ BPMN `BP-id` ↔ Journey ↔ từng bước trong `guide.html`;
- `evidence/tours/<tên>.md`: checklist từng bước kèm ảnh và link video để tự đi lại bằng tay.

Video ở dạng `.mp4` (tự dùng `ffmpeg` trên máy hoặc bản đi kèm Playwright; nếu không có vẫn phát được `.webm`). Nếu tour bị kẹt ở bất kỳ bước nào (kể cả khi quay chia nhiều phần `--steps`), chạy `R tour triage` để phân tích nguyên nhân + gợi ý sửa (`fix.json`), rồi `R tour fix-all` để sửa hàng loạt các lỗi app sau một lần OK. Config: `evidence.video: tour` (mặc định) · `always` · `off`; `evidence.secrets: mask` (mặc định, che bí mật) · `show`.

---

### Ai điều phối, và làm sao biết có gì đang chạy

Không có tiến trình điều phối chạy ngầm. **Chính tab Claude bạn đang mở là người điều phối.** Nó gọi các agent con (viết story, soát kế hoạch, code, review…), mỗi agent một việc, rồi gom kết quả về.

- Trước khi gọi agent, tab nói một dòng: chạy mấy agent, việc gì, có chạy nền không. Mỗi agent xong thì báo một dòng.
- Agent **chạy nền** vẫn làm tiếp sau khi tab đã trả lời xong. Lúc đó cuối tab có dòng *"⏳ … agent đang chạy nền …"*.
- Gõ **`/bmad:status`** (ở tab nào cũng được) để xem từng tab và từng agent: việc gì, model, bắt đầu lúc nào, thao tác cuối, còn chạy hay đã xong. Nếu một agent *im lặng lâu* thì có thể nó đã dừng: quay lại tab đó và nhờ chạy lại bước ấy.
- Trên VS Code, mỗi agent là một dòng thu gọn (Agent / Task) trong tab đã gọi nó; bấm vào để xem các bước.

## 4. Mười hai quy tắc chung

1. **Kế hoạch trước, code sau.** Chưa có story `ready-for-dev` thì không code.
2. **Không sửa phần đã khóa của story**: Acceptance Criteria, Dev Notes, Testing. Muốn đổi thì quay lại tab lập kế hoạch.
3. **Quyết định có số hiệu.** Mọi lựa chọn quan trọng đi qua `bmad:cq` và được ghi vào decision log.
4. **Duyệt một lần.** Sau khi trả lời "ok", không ai can thiệp giữa các wave. Việc cần quyết được gác lại chứ không dừng cả lượt chạy.
5. **Push có kiểm soát.** Công cụ chỉ push nhánh tích hợp của lượt chạy sau lần OK duy nhất (hộp hỏi quyền lúc push), không bao giờ force push, không deploy. Merge PR cuối là việc của người, trừ khi nhóm bật `auto_merge`.
6. **Model cố định:** code dùng sonnet, mọi review dùng opus. Không đổi model vì story "khó". Tab điều phối (tab dev) cũng nên chạy sonnet: tab chạy opus tốn gấp nhiều lần cho cùng một lượt chạy. **Một lượt chạy = một epic**, có database test riêng.
7. **Test theo kế hoạch:** sau mỗi merge chỉ chạy test vùng xung đột; E2E bị ảnh hưởng chạy khi hết epic; full test chạy ở PR cuối.
8. **Sửa lỗi phải đúng gốc.** Không sửa test cho xanh, không bỏ qua test.
9. **Bảo mật nằm trong kế hoạch, không để cuối mới sửa.** Story đụng đăng nhập, phân quyền, tiền, dữ liệu cá nhân, input từ ngoài, upload, admin, API công khai thì đánh dấu `Security: sensitive`, kèm AC và test bảo mật. Không commit secret.
10. **`allow_all` có sàn an toàn.** Push, `reset --hard`, deploy, `sudo`, sửa file ngoài dự án luôn bị hỏi lại. Mọi lệnh được ghi log.
12. **Người phải hiểu sản phẩm, không chỉ AI.** Hành trình được người duyệt trước khi code; cuối mỗi epic người tự tay đi thử. Báo cáo xanh không thay được việc tự dùng app.
11. **Tab gọn.** Hết một phase lớn thì mở tab mới. Trạng thái đã nằm trong file nên không mất gì.

## 5. Tình huống thường gặp

| Tình huống | Làm gì |
|---|---|
| Thêm task giữa chừng | Tab kế hoạch: *"thêm story cho epic N: …"* → `bmad:parallel-plan` → `bmad:handoff`. Tab dev: `/dev-runner:continue`, rồi trả lời "ok" cho riêng story mới |
| Muốn xem giao diện trước khi quyết làm | `bmad:ux`, chọn **Sketch**: ra wireframe đơn giản và `wireframe.html` để bấm thử, rồi chốt Go / No-go. Go thì nâng lên Full. `wireframe.html` chỉ để xem xét, dev không dùng lại nó làm code |
| Yêu cầu thay đổi | `bmad:correct-course`, rồi như dòng trên |
| Có bug | Đang chạy: `/dev-runner:fix <mô tả>`. Chưa rõ nguyên nhân: `bmad:investigate` |
| Story bị gác vì "possible secret" | Xóa secret khỏi nhánh, đổi khóa nếu là khóa thật. Nếu báo nhầm, xác nhận rồi bảo agent merge với `--skip-secrets` |
| Ảnh chụp sai port hay sai cách chạy app | Sửa một lần: nhờ Claude *"app fe-admin chạy ở port 3005"*. Lệnh tương ứng là `runner.py evidence set fe-admin url http://localhost:3005`, chỉ lưu trên máy bạn |
| Máy không có công cụ kiểm tra thư viện | Không sao: báo cáo liệt kê thư viện mới để duyệt tay, kèm một dòng gợi ý cài (`pixi add …`). Plugin không tự cài |
| PR cuối báo conflict | `/dev-runner:sync`; PR vào nhánh khác thì `/dev-runner:sync develop` (hoặc tên nhánh đó) |
| Có comment review trên PR | `/dev-runner:pr-fix <số PR>`. Comment đòi đổi AC hay quyết định đã chốt thì quay về tab kế hoạch (`bmad:correct-course`) |
| Mở tab mới mà hộp hỏi "tab khác đang điều khiển run" | Tab cũ vẫn còn agent chạy (tab mới hiện 0 agents vì agent thuộc tab cũ). Chọn **Deny** rồi xem `/dev-runner:status`. Chỉ chọn **Allow** khi tab cũ đã dừng hoặc đã đóng. Muốn tắt: `dev_runner.tab_guard: off` |
| Bị ngắt (đóng tab, máy ngủ, hết quota) | Mở tab mới, gõ `/dev-runner:continue`. Story đã merge được bỏ qua |
| Agent hỏi quyền hoài | Kiểm tra chế độ **Auto** dưới ô chat và `dev_runner.allow_all: true` trong config. Vẫn hỏi thì chạy `bmad:preflight --for dev` |
| Muốn biết agent đã chạy lệnh gì | `/dev-runner:status`, rồi nhờ tóm tắt log |
| Được nhắc "context đã …k token" | Đợi xong bước đang chạy, mở tab mới, gõ `/dev-runner:continue`. Không mất gì |
| Đã có tài liệu phân tích luồng (HTML / MD / JSON của BA), muốn làm journeys | `bmad:bpm` "vẽ từ tài liệu phân tích `<đường dẫn>`" (From doc: BP `as-documented`, chỗ chưa nói thành CQ) → `bmad:journeys` |
| Hành trình chạy không được vì thiếu dữ liệu nền (chưa có người, chưa có hàng, chưa mở ca…) | Tab kế hoạch: `bmad:journeys` Update để thêm **Cần có trước** và hành trình nền J-00 (quét điều kiện trong code, chỉ hỏi chỗ code không trả lời). `/dev-runner:tour` tự quay J-00 trước |
| Dự án lớn, nhiều hành trình | `bmad:journeys` tự chia agent: chốt trước bộ nhân vật, chi nhánh demo và tên hành trình, mỗi agent soạn 1–2 hành trình theo brief mẫu, rồi `journeys_assemble.py` gộp và đánh số (dòng "unresolved" thì sửa tay hoặc `--map`) |
| Tour bị kẹt hoặc dừng giữa chừng | Không treo nữa: mỗi bước có hạn (`evidence.step_timeout_ms`). `R tour failures` liệt kê mọi bước kẹt (kể cả qua nhiều lần chạy `--steps`), kèm `failure.md` (request lỗi, response, `request_id`, log server khớp, trace, Need trỏ tới — bí mật được che mặc định). Chạy `R tour triage` để ghi gợi ý sửa (`fix.json`), rồi `R tour fix-all` (sửa hàng loạt lỗi app sau 1 lần OK) hoặc `/dev-runner:fix <tên> --report <failure.md>` |
| Có code sẵn, muốn biết flow chính chạy thế nào | `bmad:document-project` → `bmad:setup-map` → `bmad:bpm` *(tùy chọn)* → `bmad:journeys` from code → `/dev-runner:tour --guide` (ra `guide.html`, `index.html`, `map.html`) |
| Muốn quay lại video sau khi sửa | `/dev-runner:tour` (hoặc `/dev-runner:tour J-01`). Ô tick đã đánh được giữ nguyên |
| Full test chạy hàng giờ, sửa xong lại phải chạy lại | Đặt `test_failed`: sau mỗi lần sửa plugin chỉ chạy lại package/test lỗi (`runner.py test failed`), vài phút. Full suite chạy lại **một lần** trước PR |
| Hai epic chạy cùng lúc, test đè dữ liệu nhau | Đặt `test_env` với `{run}` (database riêng cho mỗi epic). Mỗi lượt chạy chỉ đụng epic của mình |
| Thấy tác vụ nền "Wait for …" chạy hàng giờ | Vòng chờ tự chế, không bao giờ xong. Bản 0.19.0 cấm kiểu này (dùng `runner.py test wait`). Dừng nó trong danh sách tác vụ nền |
| Tác vụ nền không tên (chỉ hiện `cd /Users/…`) chạy gần một giờ | Thường là full test gõ tay. Từ 0.20.0 hook test guard chặn lệnh nền không có mô tả và full suite gõ tay; full suite chỉ qua `runner.py test full` (dùng lại kết quả đã pass trên cùng commit). Tắt bằng `dev_runner.test_guard: off` |
| Đã sửa và push, PR vẫn ghi "chưa làm / chưa kiểm được" | Comment hay mô tả viết trước bản sửa. Từ 0.21.0 `runner.py publish` báo `STALE:` các dòng đã cũ; sửa mô tả bằng `publish --body-file`, đăng comment cập nhật bằng chứng khi bạn OK |
| Không biết làm gì tiếp | Tab kế hoạch: `/bmad:next`. Tab dev: `/dev-runner:status` |

## 6. Checklist trước khi mở PR cuối

- [ ] Báo cáo `dev-runner` không còn story bị gác, hoặc mọi story bị gác đã có người quyết.
- [ ] E2E bị ảnh hưởng và full test trên nhánh tích hợp đều xanh.
- [ ] Đã chạy `/dev-runner:sync`: nhánh tích hợp chứa `main` mới nhất, không conflict.
- [ ] Đã soi bug (`/dev-runner:bugs`); bug critical/high đã sửa hoặc đã có quyết định.
- [ ] **Giao diện:** `bmad-output/evidence/index.md` không còn ảnh *missing* (hoặc đã ghi lý do); QA đã xem ảnh trước/sau; ảnh đã đính kèm vào PR hay task.
- [ ] **Bảo mật:** quét secret sạch; mọi story nhạy cảm qua lượt soát bảo mật; kiểm tra thư viện không còn lỗ hổng high/critical (thiếu công cụ thì danh sách thư viện mới đã được duyệt).
- [ ] **Đã tự tay đi thử** các tour trong `bmad-output/evidence/tours/`; mọi ghi chú bất ngờ đã được sửa hoặc đã chuyển về tab lập kế hoạch.
- [ ] Mỗi hành trình bị ảnh hưởng có E2E riêng (`e2e/journeys/…`) và đang xanh.
- [ ] Mô tả PR viết bằng `bmad:report`, có đủ mã task thật.
- [ ] Code, commit, tên nhánh không nhắc tới công cụ lập kế hoạch hay mã nội bộ (CQ-/D-…).

## 7. Bảng lệnh nhanh

| Lệnh | Tab | Dùng khi |
|---|---|---|
| `/bmad:init` | kế hoạch | Bắt đầu dự án |
| `/bmad:next` | kế hoạch | Không biết bước tiếp |
| `bmad:ux` | kế hoạch | Xem thử giao diện: Sketch (wireframe) hoặc Full |
| `bmad:cq` | kế hoạch | Có câu hỏi cần chốt |
| `bmad:handoff` | kế hoạch | Đã xếp wave, sẵn sàng giao dev |
| `/dev-runner:run` | dev | Chạy cả epic |
| `/dev-runner:continue` | dev | Chạy tiếp, hoặc duyệt story mới thêm |
| `/dev-runner:status` | dev | Xem tiến độ và log |
| `/dev-runner:sync [nhánh]` | dev | Đồng bộ `main` hoặc nhánh chỉ định |
| `/dev-runner:pr-fix <số PR>` | dev | Sửa theo comment review, soạn câu trả lời |
| `/dev-runner:bugs` | dev | Soi bug trước PR |
| `/dev-runner:fix <mô tả>` | dev | Sửa một bug cụ thể |
| `/dev-runner:tour [J-01]` | dev | Quay video hành trình chạy trên app với dữ liệu mẫu |
| `bmad:journeys` from code | kế hoạch | Tìm flow chính của app đã có code |
| `bmad:report` | kế hoạch | Viết mô tả PR, comment task |
