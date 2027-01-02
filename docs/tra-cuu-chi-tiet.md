---
layout: default
title: "Tra cứu chi tiết"
description: "Tra cứu từng skill và cấu hình của BMAD Planning & Orchestrator cùng các plugin đi kèm dev-runner, bmad-cq-gate và pixi-env."
keywords: "BMAD, hướng dẫn sử dụng, Claude Code plugin, lập kế hoạch, bàn giao story"
---

# Tra cứu chi tiết

> **Mới dùng?** Đọc [Hướng dẫn sử dụng](huong-dan-su-dung.md) trước: ba lệnh là đủ dùng hằng ngày. Trang này để tra cứu từng skill và từng cấu hình.

Marketplace `bmad-method-harness` gồm bốn plugin:

| Plugin | Dùng khi | Việc chính |
|--------|----------|------------|
| `bmad` | Lập kế hoạch | Từ ý tưởng đến story `ready-for-dev` và file bàn giao. **Không viết code.** |
| `dev-runner` | Chạy dev | Code từng story theo bàn giao, review, merge vào nhánh tích hợp, test, gỡ xung đột, sửa lỗi. **Không push.** |
| `bmad-cq-gate` *(tùy chọn)* | Lúc code | Buộc chốt các câu hỏi còn mở trước khi sửa code |
| `pixi-env` *(tùy chọn)* | Lúc code | Giữ mọi runtime và công cụ trong [pixi](https://pixi.sh) |

---

## 1. Cài đặt

**Yêu cầu:** `bash` (trên Windows dùng Git Bash) và Python 3 cho các script kiểm tra (`scripts/py.sh` tự chọn python của môi trường pixi nếu có, không cài gì).

Plugin chạy được ở bốn nơi, cùng skill và cùng hook:

| Nơi dùng | Cài | Gọi skill | Model |
|---|---|---|---|
| Claude Code CLI | lệnh `/plugin …` bên dưới | `/bmad:prd` | sonnet lập kế hoạch, opus soát |
| Claude Code trên VS Code | `/plugins` → *Manage plugins* | `/bmad:prd` | như trên |
| Google Antigravity | `git clone --branch antigravity --single-branch https://github.com/odoowallet/claude-code-bmad-skills.git bmad-antigravity` → `./install.sh` | `/bmad-prd` | xem "Chọn model" |
| GitHub Copilot (VS Code) | `settings.json`: `"chat.plugins.enabled": true`, `"chat.plugins.marketplaces": ["odoowallet/claude-code-bmad-skills#copilot"]` → *Chat: Open Customizations* → *Plugins* | `/bmad:prd` | xem "Chọn model" |

Chỉ trên Antigravity, tên skill dùng dấu gạch ngang (`bmad-prd`) thay cho dấu hai chấm. Gõ `bmad prd` (không có `/`) thì nơi nào cũng hiểu. Các bước dưới đây viết theo Claude Code.

Chạy trong Claude Code:

```text
/plugin marketplace add odoowallet/claude-code-bmad-skills
/plugin install bmad@bmad-method-harness
/reload-plugins
```

Hai plugin đi kèm, chỉ cài nếu cần:

```text
/plugin install bmad-cq-gate@bmad-method-harness
/plugin install pixi-env@bmad-method-harness
/reload-plugins
```

**Dùng extension Claude Code trên VS Code:** gõ `/plugins` (có chữ **s**) để mở màn hình *Manage plugins*. Ở tab *Marketplaces*, thêm `odoowallet/claude-code-bmad-skills`. Ở tab *Plugins*, cài `bmad` (chọn *Install for you* hoặc *Install for this project*). Extension chạy cùng các lệnh như CLI nên kết quả giống nhau.

Chạy thử từ mã nguồn mà không cài (đứng ở thư mục gốc của repo; **chỉ dùng được với CLI**):

```bash
claude --plugin-dir ./bmad-planning-orchestrator
```

### CLI hay extension VS Code: những chỗ khác nhau

Skill, agent, hook và mọi lệnh `/bmad:…` đều chạy giống nhau ở cả hai nơi. Chỉ cách thao tác là khác:

| Việc | CLI (terminal) | Extension VS Code |
|---|---|---|
| Cài, cập nhật plugin | `/plugin …` | `/plugins` → màn hình *Manage plugins* |
| Chọn chế độ quyền | `claude --permission-mode auto` hoặc **Shift+Tab** | Nút chế độ **dưới ô chat** (*Manual*, *Edit automatically*, *Plan*, *Auto*) |
| Chế độ mặc định | `defaultMode` trong `.claude/settings*.json` | `claudeCode.initialPermissionMode` trong user settings của VS Code. Extension **bỏ qua** `defaultMode` của dự án |
| Mở phiên mới (ví dụ phiên dev) | Mở terminal mới, chạy `claude` | Command Palette → *Open in New Tab*. Mỗi tab là một phiên riêng, chạy song song được |
| Bắt đầu lại cho gọn context | `/clear` | Mở tab mới (hoặc `/clear` nếu bản của bạn có) |
| Xem, xóa luật quyền | `/permissions` | Menu `/` → *Customize* → *Permissions* |
| Chạy đêm, chạy dài | Để terminal mở | Để cửa sổ VS Code và tab Claude đó mở. Chấm xanh trên biểu tượng tab nghĩa là đang chờ bạn cấp quyền |
| Chạy thử từ mã nguồn | `claude --plugin-dir …` | Không có, dùng CLI |

`bmad:preflight` tự nhận ra đang chạy trong VS Code hay CLI và đưa lời khuyên theo đúng nơi đó.

Khi bật plugin, bạn có thể đặt ba tùy chọn:

| Tùy chọn | Mặc định | Ý nghĩa |
|----------|----------|---------|
| `outputFolder` | `bmad-output` | Thư mục chứa tài liệu kế hoạch |
| `defaultTrack` | để trống | `quick-flow`, `bmad-method` hoặc `enterprise` |
| `maxParallel` | `3` | Số story tối đa trong một đợt chạy song song |

---

## 2. Cách ra lệnh

Có hai cách:

- **Nói tự nhiên**, ví dụ "Khởi tạo BMAD cho dự án này" hoặc "Bước tiếp theo là gì?". Claude tự chọn skill.
- **Gọi đích danh** khi Claude không tự chọn đúng: `/bmad:<tên-skill>`.

Cụm từ kích hoạt trong các skill chủ yếu là tiếng Anh (`bmad:devops` và `bmad:cq` có thêm một số cụm tiếng Việt). Nếu câu tiếng Việt không kích hoạt đúng skill, hãy gọi đích danh.

> **Chỉ cần nhớ hai lệnh:**
> - `/bmad:help`: đọc trạng thái dự án và đề xuất **một** bước tiếp theo.
> - `/bmad:next`: **chạy luôn** bước tiếp theo. `/bmad:next map` in cả bản đồ quy trình.
>
> Gõ `/bmad` trống hoặc `/bmad làm tiếp` thì **không** chạy được (không có lệnh đó). Hãy gõ `/bmad:next`, hoặc nói tự nhiên *"làm tiếp"*, *"liệt kê quy trình"*.

### Bản đồ quy trình (cả quy trình, không chỉ bước tiếp theo)

Nói *"liệt kê quy trình"*, *"đang ở bước nào"* hoặc *"bản đồ quy trình"*. `bmad:help` in toàn bộ quy trình **theo track** của dự án, mỗi bước có trạng thái và dữ kiện đi kèm, rồi tới tối đa 3 việc nên làm, việc chặn nhiều nhất lên trước. Ví dụ với một dự án Enterprise có sẵn code:

```text
Workflow — track Enterprise · phase: implementation-external
  ── Start ──
  ✓  1  init             track Enterprise
  ✓  2  document-project existing code documented
  ✓  3  adopt-sdd        SDD adopted
  ── Requirements & design ──
  ✓  4  prd
  ⚠  5  ux               frontend exists but no current-ui.md → run Adopt
  ✓  6  architecture … ✓ 9 cybersec
  ── Breakdown ──
  ✓ 10  epics
  ✓ 11  stories          12/12 done
  ── Handoff ──
  ✓ 13  readiness-check  ✓ 14 sprint-planning
  ── After dev (dev tool codes) ──
  ⚠ 15  report           12 done stories without a report
  → 16  retrospective    due for epic 1
  ⚠ 17  consolidate      due after epic 1

Next actions (most blocking first):
  1. /bmad:retrospective  2. /bmad:ux (Adopt)  3. /bmad:report
```

Ký hiệu:
- ✓ xong: tài liệu đã được tạo **và đã qua review đạt** (Validate của `readiness-auditor` hoặc cổng readiness ra PASS), không sửa gì sau đó;
- ◐ đã làm nhưng **chưa review**, hoặc đã sửa sau lần review cuối;
- → bước hiện tại;
- ⚠ cần chú ý;
- ○ chưa tới;
- – bỏ qua (tùy chọn, hoặc không thuộc track này).

Review kết luận CONCERNS hay FAIL thì bước đó là ⚠. Bước không cần review (init, stories, sprint-planning…) được ✓ khi đã có kết quả. Muốn quay về cách cũ (có file là ✓) thì đặt `help.require_review: false`.

Thêm `--write` (hoặc nói *"lưu bản đồ quy trình"*) để ghi ra `bmad-output/workflow-status.md` gửi team. Khi bật `publish.mention_bmad: false`, file này không có tên lệnh BMAD.

### Từ ý tưởng, tài liệu hay BA đến phần mềm

Mọi dự án đi cùng một quy trình; chỉ **điểm vào** là khác nhau:

| Bạn đang có | Bắt đầu bằng | Kết quả |
|---|---|---|
| Chỉ có ý tưởng | `bmad:init` → (tùy chọn) `bmad:brainstorm`, `bmad:planning-research`, `bmad:product-brief`, `bmad:prfaq` | Mô tả sản phẩm: vấn đề, người dùng, mục tiêu |
| Tài liệu lộn xộn (ghi chú, biên bản, email, chat) | `bmad:spec` | `SPEC.md` 5 mục: Vấn đề, Năng lực, Ràng buộc, Không làm, Thước đo |
| PRD hoặc BRD có sẵn | `bmad:prd` (Update / Validate) | PRD chuẩn hóa: FR / NFR có mã; chỗ thiếu thành CQ |
| Tài liệu của BA (BRD, use case, user story, quy trình) | `bmad:spec` hoặc `bmad:prd` từ tài liệu BA, rồi `bmad:bpm` | PRD dẫn nguồn về tài liệu BA, kèm sơ đồ quy trình để BA duyệt |
| Spec-kit / SDD có sẵn | `bmad:adopt-sdd` | Đưa spec cũ vào kế hoạch chung (không sửa file gốc) |
| Code đang chạy | `bmad:document-project` → `bmad:bpm` → `bmad:ux` Adopt | Hệ thống, quy trình và giao diện đúng như đang chạy |

Sau điểm vào, quy trình đi tiếp như sau:
1. Yêu cầu: `bmad:prd` (hoặc `bmad:tech-spec`).
2. Giao diện (nếu có): `bmad:ux`. Plugin hỏi bạn có nguồn gì (code, Figma, ảnh, web, tài liệu nghiệp vụ) và mức làm (Sketch hoặc Full), tham khảo trước khi vẽ, rồi ra UX board theo luồng nghiệp vụ, xem mục 7f.
3. Kiến trúc: `bmad:architecture`; track Enterprise thêm `bmad:devops`, `bmad:threat-model`, `bmad:cybersec`.
4. Chia việc: `bmad:epics-and-stories`.
5. Cổng kiểm tra: `bmad:readiness-check`.
6. Chốt phần thiếu, xếp wave và bàn giao: `bmad:parallel-plan` làm một mạch.
7. Sau khi công cụ dev code xong: `bmad:report` → `bmad:retrospective` → `bmad:consolidate`; khi chính cấu trúc code làm chậm việc thì thêm `bmad:refactor` (mục 7g).

Dùng xuyên suốt: `bmad:cq` cho chỗ chưa rõ, `bmad:elicit` để đào sâu phần còn mỏng, `bmad:correct-course` khi yêu cầu thay đổi.

**Khi có BA:**
- BA chốt các CQ nghiệp vụ. Không có BA thì bạn (hoặc AI) chốt tạm, và thế là xong: không cần ai xác nhận lại, report ghi lại quyết định.
- BA duyệt sơ đồ của `bmad:bpm` trước khi chia story.
- Story trích dẫn tài liệu BA (`[Source: BRD#…]`).
- BA nhận báo cáo `bmad:report`: từng AC xong, chưa xong hay chưa xác minh.

### Tự động gợi ý bước tiếp theo

Bạn không cần gõ `/bmad:help` mỗi lần. Trong dự án BMAD:
- **Sau mỗi lượt trả lời**, hiện một dòng `BMAD next: /bmad:<skill> — <lý do>`. Đây là đúng bước mà `bmad:help` sẽ đề xuất.
- **Claude cũng nhận được dòng này.** Khi một câu trả lời vừa xong hoặc vừa làm thay đổi một bước kế hoạch, nó kết thúc bằng *"Bước tiếp theo: /bmad:… — …"*. Với câu hỏi không liên quan thì bỏ qua.
- Đang chạy đêm thì không hiện (chạy đêm có cơ chế riêng).

Chỉnh trong `bmad-output/config.yaml`:

```yaml
help:
  nudge: always      # always = sau mỗi lượt | on-change = chỉ khi gợi ý đổi | off = tắt
  skip_ux: false     # true = dự án không có giao diện, không bao giờ gợi ý bmad:ux
  ux_depth: ask      # ask = bmad:ux hỏi mỗi lần: sketch (UX board + làm / không làm) hay full (hướng thiết kế + DESIGN.md)
  ux_references: web # web = tham khảo sản phẩm tương tự trên web | user = chỉ nguồn bạn đưa | off = tắt
  ux_design_model: ask # ai vẽ màn (subagent ux-designer): ask = hỏi kèm gợi ý (opus việc mới, sonnet sửa ≤ 3 màn) | opus | sonnet | fable
```

`bmad:ux` là bước tùy chọn. `bmad:help` chỉ gợi ý nó khi chưa có architecture và chưa có story, và nhận ra cả `DESIGN.md` / `EXPERIENCE.md` / `ux/board.json`. Story cha đã tách (`Status: split`) không bị đếm là "chưa sẵn sàng".

---

### Chọn model (tiết kiệm token mà vẫn giữ chất lượng)

> Phần dưới viết cho Claude Code. **Copilot và Antigravity có danh sách model khác, và khác nhau theo tài khoản.**
> Ở đó `sonnet` nghĩa là "vai code", `opus` là "vai review". `bmad dev-handoff` dò model tài khoản bạn dùng được,
> gợi ý rồi lưu cho máy này (`~/.claude/dev-runner/host-models.json`).
>
> | Nơi | Code | Review |
> |---|---|---|
> | Copilot (gói chọn được model) | Claude Sonnet 5.6, hoặc GPT-6.2 Sol | Claude Opus 5.6, hoặc Gemini 4 Carbon |
> | Copilot (chỉ có Auto; gói trả phí mà vẫn thấy dòng này thì gõ `/login` trong `copilot` để đổi đúng tài khoản) | Auto | Auto: review không mạnh hơn code, nên xem kỹ test và diff |
> | Antigravity | Gemini 4 Hydrogen (High) | Gemini 4 Carbon (High) |

- **Chạy phiên bằng sonnet, effort medium** (`/model` → Sonnet). Các skill không khai báo model riêng nên dùng luôn model của phiên. Không đổi model giữa chừng nên không mất cache.
- **Review / Validate chạy bằng opus**: khi bạn nói "kiểm tra PRD", "validate story 2.3"…, skill giao việc cho subagent `readiness-auditor` (opus, context riêng), rồi trả về PASS / CONCERNS / FAIL. `bmad:readiness-check` cũng chạy bằng opus.
- Viết story dùng subagent `story-author` (sonnet); chia epic dùng `epic-scoper` (sonnet).
- **Vẽ giao diện (`bmad:ux`) dùng subagent `ux-designer`**, chạy trên model bạn chọn ở thẻ "Ai vẽ?": Opus (gợi ý cho việc mới), Sonnet (gợi ý khi chỉ sửa ≤ 3 màn), Fable (mạnh nhất, tốn nhất). Phiên chính vẫn là sonnet, nên không mất cache (mục 7f).
- **Code và review của công cụ dev** (ghi trong `delivery.*` của `config.yaml` và trong `handoff-manifest.json`):

  | Việc | Model · effort | Config |
  |---|---|---|
  | Code (agent dev) | **sonnet · medium** | `dev_model`, `dev_effort` |
  | Mọi review, kể cả review lại bản sửa | **opus · medium** | `review_model`, `review_effort` |

  - Một chính sách cho mọi story, **không** đổi model theo điểm rủi ro. Story rủi ro cao được review kỹ hơn, chứ không code bằng model lớn hơn.
  - **Fork luôn chạy bằng model và effort của phiên chính.** Muốn code chạy sonnet · medium thì dùng agent dev có tên, với `model: sonnet` và `effort: medium` trong file agent, hoặc chạy phiên chính bằng sonnet · medium.
  - `bmad:preflight --for dev` đọc `.claude/agents/*.md` và các file lệnh của dự án, rồi báo agent nào lệch chính sách hoặc chỗ nào chọn model theo rủi ro. Plugin chỉ báo, không sửa file của dự án.
  - Dự án tạo trước bản 0.26.0 có `delivery.dev_model: "opus"` (mặc định cũ). Đổi bằng `bmad:init` (Update) nếu bạn theo chính sách mới.
- Sau mỗi phase lớn, gõ `/clear` (VS Code: mở tab Claude mới). Phiên mới đọc `project-brain.md` thay vì kéo theo cả hội thoại dài.

## 3. Bắt đầu một dự án

```text
/bmad:init
```

Claude hỏi sơ bộ về quy mô, số nhóm làm việc và yêu cầu tuân thủ, sau đó đề xuất một **track**. Bạn là người xác nhận.

| Track | Quy mô tham khảo | Tài liệu cần có |
|-------|------------------|-----------------|
| **Quick Flow** | 1–15 story | tech-spec |
| **BMad Method** | 10–50+ story | PRD + kiến trúc (UX nếu có giao diện) |
| **Enterprise** | 30+ story | PRD + kiến trúc + bảo mật + kế hoạch DevOps |

Kết quả:

```text
bmad-output/
├── config.yaml          # tên dự án, track, đường dẫn, ngôn ngữ
├── project-context.md   # bối cảnh dự án, mọi skill sau đều đọc
├── decision-log.md      # nhật ký quyết định
├── cq-log.md            # câu hỏi cần làm rõ (CQ)
└── stories/             # nơi chứa story
```

**Nên làm ngay:**

1. Điền `project-context.md`: mục tiêu, người dùng chính, ràng buộc, những việc **không** làm. File này càng rõ thì các bước sau càng ít phải đoán.
2. Muốn nhận tài liệu tiếng Việt, sửa `config.yaml`:

   ```yaml
   languages:
     communication: "Vietnamese"
     document_output: "Vietnamese"
   ```

> **Lưu ý:** chạy lại script khởi tạo của `bmad:init` **giữ nguyên** `config.yaml`, chỉ cập nhật tên dự án và track. `project-context.md`, `decision-log.md` và `cq-log.md` đã có nội dung cũng được giữ nguyên. Nếu thư mục đích có file không do BMAD tạo, script dừng lại và không ghi gì.

Với **dự án đã có code hoặc tài liệu**, làm theo mục dưới đây.

### Áp dụng vào dự án có sẵn

Nguyên tắc: **phần mới làm theo BMAD**. Phần đã có (code và cách tổ chức spec, plan, task) **giữ nguyên**, việc làm tiếp trên phần đó cũng ghi theo cách cũ.

| Công việc | Cách tổ chức |
|-----------|--------------|
| Tính năng, module mới | BMAD, ghi trong thư mục kết quả (mặc định `bmad-output/`) |
| Sửa lỗi hoặc mở rộng phần cũ | Spec, plan, task theo mẫu cũ, đặt đúng chỗ cũ |
| Tính năng mới có nối vào phần cũ | Lập kế hoạch bằng BMAD; thay đổi ở phía cũ theo quy ước cũ và ghi vào Legacy Touchpoints |

**Các bước:**

1. Commit trước, để còn khôi phục được.
2. Chạy `bmad:document-project`. Skill này chỉ đọc code, ghi lại hiện trạng và quy ước của spec, plan, task (mục *Existing Artifact Conventions*), rồi **đề xuất** các vùng. Hãy kiểm tra lại phần này vì các bước sau dựa vào nó.
3. Chạy `bmad:init` với thư mục kết quả **không trùng** thư mục tài liệu cũ.
4. Xác nhận các vùng. Chúng được ghi vào `config.yaml` (sửa đường dẫn cho đúng dự án):

   ```yaml
   brownfield:
     enabled: true
     legacy_code: ["src/**"]
     legacy_docs: ["specs/**", "plans/**", "tasks/**"]
     new_code: ["src/modules/billing-v2/**"]   # vùng mới, được ưu tiên hơn vùng cũ
   ```

   Mỗi đường dẫn là một file hoặc thư mục, có thể kết thúc bằng `/**`.
5. Điền mục *Existing Project Constraints* trong `project-context.md`.
6. Nên thêm dòng sau vào `CLAUDE.md` của dự án, để quy tắc vẫn được nạp khi bạn không chạy skill BMAD, kể cả lúc code:

   ```text
   Trước khi lập kế hoạch hoặc sửa code, đọc và tuân theo mục
   "Existing Project Constraints" trong bmad-output/project-context.md.
   ```

#### Đưa SDD cũ vào kế hoạch BMAD (`bmad:adopt-sdd`)

Hướng dẫn từng bước đầy đủ: [Áp BMAD vào dự án có sẵn code và SDD](huong-dan-du-an-co-san.md).

Mặc định (`legacy_docs_mode: protect`), spec/plan/task cũ nằm riêng: việc sửa phần cũ vẫn viết theo mẫu SDD, và `bmad:help`, sprint planning, chạy song song, handoff, chạy đêm **không thấy** các task đó. Muốn **một kế hoạch chung cho cả cũ lẫn mới**:

1. Thêm vào khối `brownfield:` của `config.yaml`:
   ```yaml
     legacy_docs_mode: adopt
     sdd_writeback: true      # ghi ngược trạng thái story về task SDD
   ```
2. Nói: *"Áp BMAD vào SDD cũ"*. Claude sẽ:
   - lập `bmad-output/sdd-map.md`: mỗi spec ứng với FR/NFR, mỗi plan ứng với ADR/architecture, mỗi task ứng với story;
   - viết PRD, architecture và story từ SDD, kèm trích dẫn `[Source: specs/...]`;
   - mở CQ cho chỗ SDD thiếu hoặc mâu thuẫn;
   - đặt trạng thái story giống SDD (task đã xong thì story là `done`).
3. Kiểm tra độ phủ: `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/adopt-sdd/scripts/sdd_sync.py" coverage` (hoặc nói "kiểm tra độ phủ SDD").
4. Ghi ngược trạng thái: khi story đổi trạng thái, nói *"đồng bộ trạng thái về SDD"*. Claude chạy thử trước, rồi với `--apply` sẽ sửa **đúng dấu** `[ ]`→`[x]` hoặc dòng `Status:` của task tương ứng, và ghi lại vào `sdd-sync.log`. `bmad:help` tự nhắc khi có trạng thái bị lệch.

Lưu ý:
- **Nội dung SDD không bị sửa, đổi tên hay chuyển đổi**; chỉ dấu trạng thái được cập nhật.
- Sau khi nhận vào, **BMAD là nguồn sự thật**: dấu trạng thái sửa tay trong SDD sẽ bị ghi đè ở lần đồng bộ sau.
- Code cũ vẫn được bảo vệ như trước (Legacy Touchpoints và CQ).
- Ban đêm (`bmad:night`) không ghi ngược trạng thái; việc đó để sáng hôm sau.

**Sửa file thuộc vùng cũ từ một story:** ghi một CQ nêu đúng từng đường dẫn, tự bạn chốt (chốt tạm cũng được), rồi liệt kê file đó trong cả *Owned File/Module Scope* lẫn *Legacy Touchpoints*:

```markdown
## Legacy Touchpoints

- `src/app/router.ts` — CQ-004 — đăng ký route mới
```

Kiểm tra (thường do skill tự chạy; `bmad:readiness-check` báo **FAIL** nếu có vi phạm):

```bash
sh "${CLAUDE_PLUGIN_ROOT}/scripts/brownfield-check.sh" bmad-output
```

**Giới hạn:**

- Script chỉ đọc phạm vi file mà story khai báo. Đường dẫn không thuộc vùng nào sẽ **không** bị báo.
- Các quy tắc còn lại (không di chuyển, không đổi tên, viết theo mẫu cũ) là chỉ dẫn cho Claude, không phải cơ chế chặn. Không có gì ngăn công cụ dev sửa file lúc code. Hãy xem `git status` và `git diff` sau mỗi bước.
- Task ghi theo kiểu cũ không được `bmad:sprint-planning`, `bmad:parallel-plan` và `bmad:dev-handoff` theo dõi.
- Nếu `config.yaml` được tạo bằng phiên bản cũ của plugin, hãy tự thêm khối `brownfield:`.

---

## 4. Quy trình theo từng track

### Quick Flow: tính năng nhỏ

```text
bmad:init → bmad:tech-spec → bmad:epics-and-stories → bmad:sprint-planning → bmad:dev-handoff
```

### BMad Method: sản phẩm hoặc tính năng lớn

```text
bmad:init
  → (tùy chọn) bmad:brainstorm / bmad:planning-research / bmad:product-brief
  → bmad:prd
  → bmad:ux                  (chỉ khi có giao diện)
  → bmad:architecture
  → bmad:devops              (nên làm nếu có triển khai)
  → bmad:epics-and-stories
  → bmad:readiness-check     (cổng kiểm tra)
  → bmad:sprint-planning
  → bmad:parallel-plan       (khi nhiều agent code cùng lúc)
  → bmad:dev-handoff
```

### Enterprise

Giống BMad Method, nhưng `bmad:devops` và `bmad:threat-model` (mô hình mối đe dọa STRIDE/DREAD) là **bắt buộc**, chạy sau `bmad:architecture` và trước khi chia story.

Sau `bmad:threat-model` nên chạy thêm **`bmad:cybersec`**. Skill này có ba việc:
- **Rà soát bảo mật:**
  - đối chiếu 8 nhóm control và chọn mức ASVS (L1/L2/L3);
  - phân tích chéo giữa các thành phần và vẽ đường tấn công tới tài sản quan trọng nhất;
  - soi theo zero-trust, OWASP API và OWASP LLM nếu sản phẩm có dùng AI;
  - đặt SLA vá lỗ hổng, các mức sự cố và yêu cầu ghi log, cảnh báo.
- **Ma trận tuân thủ:** khi PRD nhắc tới một chuẩn hay luật (SOC 2, ISO 27001, PCI DSS, GDPR, luật bảo vệ dữ liệu cá nhân của Việt Nam…). Mỗi nghĩa vụ được chấm P0–P4 và ghi rõ hệ thống phải sinh ra bằng chứng gì, story nào làm.
- **Abuse case:** các kịch bản lạm dụng như đổi ID xem dữ liệu người khác, dùng chồng mã giảm giá, chèn prompt độc… Mỗi kịch bản thành tiêu chí chấp nhận và bài kiểm thử bảo mật **được lên kế hoạch** trong story. Dev tool sẽ chạy các bài này.

Mọi control được chấp nhận đều đổ về bảng SWI trong `threat-model.md`, nên vẫn chỉ có một danh sách công việc bảo mật. Skill này không pentest, không quét, không chạy công cụ bảo mật nào. Kiểm tra nhanh bằng:
`bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/cybersec/scripts/cybersec_check.py"`

---

## 5. Các bước chính

Mỗi skill tạo tài liệu thường có ba chế độ: **Create** (tạo mới), **Update** (cập nhật) và **Validate** (kiểm tra). Một số skill có thêm hoặc bớt chế độ. Hãy nói rõ bạn muốn gì, ví dụ "Kiểm tra lại PRD".

| Bước | Skill | Bạn nói | Kết quả trong `bmad-output/` |
|------|-------|---------|------------------------------|
| Tóm tắt sản phẩm | `bmad:product-brief` | "Tạo product brief" | `product-brief.md` |
| Yêu cầu | `bmad:prd` | "Tạo PRD" | `prd.md`, `addendum.md` |
| Đặc tả gọn | `bmad:tech-spec` | "Viết tech spec" | `tech-spec.md` |
| Trải nghiệm người dùng | `bmad:ux` | "Thiết kế UX", hoặc "xem thử giao diện" | `ux-research.md` + UX board (`ux/ux-board.html`) + `EXPERIENCE.md`. Full: thêm hướng thiết kế và `DESIGN.md` |
| Kiến trúc | `bmad:architecture` | "Thiết kế kiến trúc" | `architecture.md` kèm ADR |
| Triển khai | `bmad:devops` | "Lập kế hoạch triển khai" | `devops-plan.md` |
| Bảo mật | `bmad:threat-model` | "Lập mô hình mối đe dọa" | `threat-model.md` |
| Rà soát bảo mật, tuân thủ | `bmad:cybersec` | "Rà soát bảo mật", "Lập ma trận tuân thủ", "Viết abuse case" | `security/security-review.md`, `compliance-matrix.md`, `abuse-cases.md` |
| Story | `bmad:epics-and-stories` | "Chia epic và story" | `epics.md`, `stories/*.story.md` |
| Cổng kiểm tra | `bmad:readiness-check` | "Đã sẵn sàng để code chưa?" | báo cáo `readiness-report-*.md` |
| Sắp thứ tự | `bmad:sprint-planning` | "Lập sprint plan" | `sprint-status.yaml` |
| Chạy song song | `bmad:parallel-plan` | "Story nào làm song song được?" | `parallelization-plan.md` |
| Bàn giao | `bmad:dev-handoff` | "Tạo file bàn giao" | `handoff-manifest.json` |

### Cấu trúc một story

Tên file: `{epic}.{story}.{slug}.story.md`, ví dụ `2.1.stripe-integration.story.md`.

- **Acceptance Criteria, Dev Notes, Testing** bị **khóa**: công cụ dev làm theo, không được sửa.
- **AC** viết dạng ví dụ Given / When / Then (mặc định), hoặc dạng EARS (*"WHEN … the system shall …"*) nếu đặt `stories.ac_style: ears` trong `config.yaml`. Mỗi AC ghi `FR-NNN` mà nó phục vụ.
- **Invariants & Boundaries**: các luật không được phá (`INV-N`, khai báo trong mục *Invariants* của PRD hoặc kiến trúc) mà story phải giữ, và những gì story không được đổi (API công khai, schema, file của story khác). Ví dụ:
  ```markdown
  ## Invariants & Boundaries
  - Binds: INV-2 — số dư không bao giờ âm [Source: prd.md#invariants]
  - Must not change: định dạng response của `/api/orders`
  ```
  Agent dev nhận các luật này trong brief và đặt tên test theo luật (không ghi mã `INV-` vào code). Reviewer gác story nếu thay đổi có thể phá luật.
- **Truy vết**: trước khi chuyển story sang `ready-for-dev`, `bmad:epics-and-stories` chạy kiểm tra truy vết. Mọi `FR-NNN` (trừ WON'T) phải có ít nhất một story; mọi `INV-N` story nhắc phải có trong PRD / kiến trúc; mọi `[Source: …]` phải trỏ tới file có thật. Tự chạy:
  ```bash
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/trace_check.py" --output bmad-output
  ```
  Thêm `--partial` khi mới viết story cho một vài epic (FR của epic chưa có story chỉ là cảnh báo). `bmad:readiness-check` chạy bản đầy đủ: FR chưa có story là FAIL.
- **Owned File/Module Scope** liệt kê những file story được phép đụng tới. Hai story trùng phạm vi sẽ không được xếp cùng một đợt.
- Mỗi story đủ nhỏ cho một phiên làm việc của agent (khoảng 2–8 giờ). Lớn hơn thì tách. Không dùng story point.
- **Giới hạn kích thước** (chỉnh trong `delivery.story_limits` của `config.yaml`):
  - tối đa **8 route / endpoint / handler / màn hình**;
  - tối đa **10 đường dẫn** trong Owned Scope;
  - tối đa **7 AC**;
  - tối đa khoảng **4.000 từ**.

  Story vượt giới hạn bị đánh dấu **SPLIT** và phải tách trước khi chuyển sang `ready-for-dev`. Lý do: một agent dev phải đọc và sửa 30 handler sẽ phình context lên hàng trăm nghìn token, chạy rất lâu và tốn quota. Tự kiểm tra:
  ```bash
  bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/story_size_check.py" bmad-output/stories/
  ```
  Story đã giao cho dev mà quá to thì tách bằng `bmad:correct-course`. Story cha có `Status: split` và story `done` được bỏ qua.
- Phần **Testing** có dòng **Dev run**, dặn agent dev giữ context gọn:
  - mỗi lần gọi shell chỉ **một lệnh** (không nối `&&`, `;`, `|`; dùng `git -C <thư mục>` thay cho `cd … &&`);
  - chỉ chạy test của story, in tóm tắt (ví dụ một task `pixi run`);
  - chỉ đọc file trong Owned Scope và file được trích dẫn;
  - báo cáo cuối không quá 20 dòng.
- Vòng đời: `backlog → ready-for-dev → in-progress → review → done`.

### Đọc kết quả cổng kiểm tra

| Kết quả | Việc cần làm |
|---------|--------------|
| **PASS** | Sang bước sắp thứ tự và bàn giao |
| **CONCERNS** | Có thể đi tiếp, nhưng ghi các điểm còn mở vào Dev Notes của story |
| **FAIL** | Sửa ở tài liệu nguồn rồi chạy lại |

### Soát lại có giới hạn (không vòng lặp vô tận)

Mọi chế độ **Validate** và cổng kiểm tra đều do agent soát chạy model vai review (Claude Code: opus), nên mỗi lần soát tốn đáng kể. Trước mỗi lần soát, skill chạy `scripts/audit_round.py`, đếm số báo cáo soát đã có trên đĩa cho tài liệu đó trong ngày:

- Lần 1 soát toàn bộ. Lần 2 và 3 **chỉ soát các mục còn mở** và đoạn vừa sửa, đánh dấu FIXED / OPEN / REPEAT.
- Tối đa `audit.max_rounds` lần (mặc định **2**, cả ban đêm; chế độ `/bmad:next go`: 1). Đạt PASS thì dừng ngay.
- Chỉ còn CONCERNS thì không soát lại nữa: bạn chấp nhận hoặc chỉ ra cần sửa gì.
- Một lỗi sửa rồi vẫn quay lại (REPEAT) thành câu hỏi `bmad:cq` cho bạn quyết.
- Muốn soát mới từ đầu, nói *"soát lại từ đầu"* (`--fresh`).

Vì bộ đếm nằm trong file, nó hoạt động giống nhau trên Claude Code, Antigravity và Copilot, kể cả khi cuộc trò chuyện bị nén hay mở lại. Đổi giới hạn trong `config.yaml`:

```yaml
audit:
  max_rounds: 2
```

### Mở trong thư mục con hoặc git worktree

Không cần mở đúng thư mục gốc. Không thấy `bmad-output/` ở thư mục đang mở, plugin tìm lên thư mục cha (không vượt quá gốc repo git), rồi tìm ở bản checkout chính nếu đang ở một git worktree. Đầu phiên có dòng **`BMAD location:`** báo thư mục đang dùng.

---

## 6. Câu hỏi cần làm rõ (CQ)

Dùng khi yêu cầu mơ hồ, thiếu, mâu thuẫn, hoặc có nhiều phương án khác nhau đáng kể, mà dự án không có Lead hay BA để trả lời. **Quyền quyết định là của bạn.** Claude phân tích và đề xuất; với chế độ tự chốt (mặc định, xem bên dưới), Claude chốt tạm thay bạn và bạn xem lại sau.

```text
Open ──chốt (thẻ lựa chọn)──▶ Provisional (chốt tạm = xong, không hỏi lại)
  │                          ├──bạn nói "chốt hẳn"──▶ Confirmed
  │                          └──bạn nói "đảo ngược"──▶ Reversed ─▶ quyết định mới
  └──bạn nói chốt hẳn ngay──▶ Confirmed
```

| Bạn nói | Claude làm |
|---------|------------|
| "Raise a CQ về cách tính phí" | Ghi câu hỏi, 2–3 phương án, chi phí đảo ngược và đề xuất |
| "Chốt CQ-003" | Hiện thẻ quyết định: các phương án (ưu, nhược, chi phí đảo ngược) và **đề xuất của AI** kèm lý do. Bạn chỉ chọn một phương án; Claude ghi là chốt tạm, tự viết giả định và điều kiện xem lại |
| "Review provisional CQs" | Chỉ khi bạn tự yêu cầu: rà các quyết định tạm để chốt hẳn, đảo ngược hoặc gia hạn |
| "Reverse CQ-003" | Đảo quyết định và liệt kê tài liệu, story bị ảnh hưởng |
| "CQ status" | Thống kê và liệt kê story đang bị chặn |

Quy tắc cần nhớ:

- Story còn CQ **Open** thì **không** được chuyển sang `ready-for-dev`.
- **Chốt tạm** là đủ để story đi tiếp, và là xong: không ai hỏi bạn xác nhận lại. Quyết định được ghi vào report (bảng sau khi tự chốt, phần Quyết định trong report epic / PR, báo cáo buổi sáng). Mỗi quyết định tạm vẫn có giả định và **điều kiện xem lại** để ghi nhận, ví dụ "trước khi release bản 1.0".

**Tự chốt CQ trước khi lập kế hoạch** (`cq.preflight` trong `config.yaml`):

| Giá trị | Trước `bmad:sprint-planning`, `bmad:parallel-plan` và khi mở chạy đêm |
|---|---|
| `auto` (mặc định) | AI chọn phương án tốt nhất và **chốt tạm luôn** mọi CQ đang Open, rồi ghi lại một bảng: CQ · các phương án · lựa chọn (đề xuất của AI) · lý do · chi phí đảo ngược · điều kiện xem lại. Bảng chỉ để ghi nhận, không cần xác nhận. Ban đêm, CQ mới phát sinh cũng được chốt tạm ngay, và sáng ra nằm trong mục *DECIDED BY AI OVERNIGHT*. |
| `all` | Bạn giao **hết** cho AI: kể cả câu cần sự thật chỉ bạn biết (AI lấy giá trị hợp lý nhất làm giả định, đánh dấu *user fact — check*, đặt ở một chỗ dễ sửa như config hoặc flag) và câu rủi ro cao. AI chỉ không bao giờ chọn trái quyết định đã chốt hoặc điều bạn đã nói. Đổi lại, mỗi quyết định có **hồ sơ đầy đủ** và được **opus audit** |
| `ask` | Claude hỏi bạn chốt từng CQ |
| `off` | Bỏ qua bước này |

AI chọn theo thứ tự ưu tiên:
1. đúng mục tiêu PRD và NFR;
2. khớp kiến trúc và các quyết định đã chốt;
3. chi phí đảo ngược thấp nhất;
4. ít phạm vi mới nhất;
5. đơn giản hoặc theo chuẩn ngành.

Mỗi quyết định được ghi `Decided by: AI (auto-preflight)` và có mã D-ID.

**Hồ sơ của mỗi quyết định do AI chọn** (trong `cq-log.md`), để dev xem lại là nắm được tình hình:

- **Ở đâu:** epic, story, tính năng (mã FR-/NFR-), luồng (hành trình hoặc quy trình nghiệp vụ, bước nào), tình huống ("khi …"), loại (nghiệp vụ, dữ liệu, UX, kỹ thuật, bảo mật, chi phí);
- **các phương án**, mỗi phương án có ưu điểm, khuyết điểm và chi phí đảo ngược;
- **vì sao chọn**, **vì sao không chọn phương án khác**, **rủi ro nếu sai**;
- **giả định** và loại của nó (*plan* hay *user fact — check*), **chỗ cô lập** (config, interface, flag), điều kiện xem lại;
- **kết quả audit**: `readiness-auditor` chạy opus soát từng quyết định (đúng epic / FR / luồng không, phương án có thật không, chọn có đúng kế hoạch không, lý do có đứng vững không). Rớt audit thì AI sửa hoặc chọn lại một lần; rớt lần hai thì CQ quay về Open.

Sau mỗi lượt tự chốt có **báo cáo quyết định** `bmad-output/reports/decisions-<ngày>.md`: nhóm theo epic → tính năng, đầu báo cáo có ba mục **KIỂM TRA CÁC SỰ THẬT NÀY**, **AUDIT CHƯA ĐẠT**, **HỒ SƠ CÒN THIẾU**. Không cần xác nhận; không đồng ý quyết định nào thì nói "reverse CQ-…".

AI **không tự chốt** (sẽ hỏi bạn; ban đêm thì gác lại) khi:
- phương án tốt nhất đi ngược một quyết định bạn đã chốt hoặc điều bạn đã nói rõ;
- câu hỏi cần thông tin chỉ bạn có: giá, hợp đồng, pháp lý, con người, ngày tháng.

Không cần làm gì với các quyết định AI đã chốt. Chỉ khi bạn không đồng ý một quyết định thì nói *"Reverse CQ-007"*.

---

## 6b. Các công cụ dùng xuyên suốt

| Skill / quy ước | Dùng khi | Kết quả |
|---|---|---|
| **D-ID** (`decision-log.md`) | Mọi quyết định đều có mã `D-NNN`. Quyết định *chiến lược* do bạn chốt (ghi đầy đủ lý do và phạm vi ảnh hưởng); quyết định *chiến thuật* do skill tự chọn (ghi một dòng). PRD, ADR và story trích lại mã này. | Truy được "vì sao" của từng yêu cầu |
| `bmad:advisory` | Claude thấy một cách tốt hơn yêu cầu hoặc quyết định đã ghi. Mỗi đề xuất (`R-NNN`) chỉ được nêu một lần; nếu bạn từ chối, nó chỉ được nêu lại khi điều kiện mở lại xảy ra. Đề xuất đi ngược một D-ID đã chốt thì không bao giờ được âm thầm áp dụng. | `advisory-log.md` |
| `bmad:bpm` | Muốn **vẽ lại quy trình nghiệp vụ** từ code: "vẽ lại quy trình nghiệp vụ", "vòng đời đơn hàng", "sequence diagram tích hợp thanh toán" | `business-processes/`: sơ đồ BPMN 2.0 (BP, file `.bpmn` + `bpmn-viewer.html`), state diagram (LC), sequence diagram (INT), mỗi bước có giải thích và dẫn nguồn code |
| `bmad:elicit` | Một phần tài liệu còn mơ hồ hoặc mỏng: "làm rõ phần NFR", "đào sâu phần này" | Bản viết lại (trước/sau) để bạn duyệt |
| `bmad:retrospective` | Mọi story của một epic đã `done`; hoặc giữa lúc chạy, khi một wave đóng (intent Wave, xem mục 7) | `retrospectives/epic-N-retro.md`, `lessons-learned.md` (`L-NNN`), `lessons-in-flight.md` |
| Claims (`C-NNN`) | Các sự thật mà kế hoạch dựa vào, kèm trạng thái `checked / cited / attested / assumed`. `scripts/claims-lint.sh <file> --decay` báo claim đã cũ khi file mã liên quan thay đổi. | Bảng `## Claims` cuối tài liệu |
| `project-brain.md` | Tệp ngắn mà phiên mới (hoặc sau khi nén ngữ cảnh) đọc đầu tiên. Hook PreCompact giữ nó cập nhật. | Claude tóm tắt lại hiểu biết trong ≤6 dòng để bạn sửa |
| Điểm rủi ro story | Mỗi story có `**Risk:**` 5–15. Mức critical (12–15) cần bạn duyệt trước khi chuyển sang `ready-for-dev`. | Trường `risk` trong `handoff-manifest.json` (schema 1.1) |

## 6c. Chạy đêm (`bmad:night`)

Cho Claude **tiếp tục lập kế hoạch** khi bạn vắng mặt (qua đêm, giờ nghỉ trưa…), và sáng ra bạn nhận một danh sách việc cần quyết, đã xếp hạng. Ban đêm Claude chỉ được viết tài liệu kế hoạch. Không code, không test, không chuyển story sang `ready-for-dev`, và không quyết thay bạn.

1. Bật trong `bmad-output/config.yaml`:
   ```yaml
   night:
     enabled: true
     initiative: "queue-only"   # hoặc "planning": hết việc thì tự chọn việc kế hoạch hữu ích
   ```
2. Mở Claude Code ở chế độ cho phép sửa file (accept edits), rồi nói: *"Chạy đêm đến 7h sáng: viết story epic 3, kiểm tra readiness, làm rõ NFR trong PRD."* Có thể thêm *"rà soát consolidation"* để dọn migration và test qua đêm (xem mục 7b).
3. Claude mở *charter* (`bmad-output/night/charter-<ngày>.md`) và một hook rào chặn được kích hoạt:
   - Chỉ được sửa file trong `bmad-output/`.
   - Không được git commit/push, xóa file, cài gói, build, test, deploy.
   - Không được chuyển story sang `ready-for-dev` và không được tạo file bàn giao.
4. Gặp quyết định, Claude làm theo "thang ban đêm":
   - Lựa chọn đảo ngược được: viết **cả hai phương án** (`night/forks/`).
   - Lựa chọn một chiều nhưng rủi ro thấp: chọn phương án đề xuất và ghi `D-NNN` ở trạng thái **proposed**.
   - Lựa chọn rủi ro cao hoặc đi ngược quyết định đã chốt: **mở CQ và gác lại** (`night/parked/`), rồi chuyển sang việc khác.
5. Sáng ra, chỉ cần gõ bất kỳ tin nhắn nào. Hook sẽ mở khóa, Claude đóng charter và trình bày `night/morning-report-<ngày>.md` theo thứ tự:
   1. Cần trả lời
   2. Chọn một phương án
   3. Duyệt
   4. Đề xuất
   5. Bị gác lại
   6. Nhật ký đêm, gồm cả các lệnh đã bị chặn

Lưu ý:
- Hướng dẫn đầy đủ cho một đêm không dừng (chuẩn bị máy, đêm lập kế hoạch và đêm chạy dev, lịch mẫu, chỗ có thể dừng sớm): [Chạy qua đêm](chay-dem.md).
- Phiên phải để mở thì mới chạy được: terminal (CLI), hoặc cửa sổ VS Code cùng tab Claude đó (extension).
- Chạy đêm dùng chung hạn mức sử dụng với ban ngày.
- Hook rào chặn là lớp bảo vệ chống vượt rào trực tiếp, không phải sandbox tuyệt đối.

## 6d. Chạy thông suốt, không bị hỏi quyền hoài (`bmad:preflight`)

Khi chạy song song (nhiều subagent viết story cùng lúc) hoặc chạy đêm, mỗi hộp hỏi quyền sẽ đứng chờ người bấm. Không ai bấm thì cả lượt chạy dừng lại. Có ba lớp giúp chạy thông suốt mà **không cần tắt hết kiểm tra quyền**.

### Lớp 1: hook tự duyệt (có sẵn, bật mặc định)

Plugin tự duyệt **đúng** những việc an toàn của chính nó:

| Tự duyệt | Vẫn hỏi như thường |
|---|---|
| Sửa hoặc ghi file **bên trong `bmad-output/`** | Sửa code, sửa file ngoài `bmad-output/`, `.claude/`, `.git/` |
| Chạy script của chính plugin, là **một lệnh đơn**, không nối `;`, `&&`, `\|`, `>` | Script lạ, `py.sh` chạy file ngoài plugin hoặc `-c` |
| `git status`, `git log`, `git diff`, `git show`… (chỉ đọc) | `git push`, `commit`, `merge`… |
| `gh run list/view`, `gh pr view/checks/list` (chỉ đọc) | `gh pr create`… |
| | Ba lệnh ghi ra ngoài `bmad-output/`: export docs `--apply`, `sdd_sync --apply`, `mention_check exclude` |

Luật deny và ask bạn đặt trong settings vẫn thắng. Hook rào chặn ban đêm và hook chặn khi publish vẫn chặn được. Muốn tắt hook tự duyệt:

```yaml
# bmad-output/config.yaml
permissions:
  auto_allow_planning: false
```

### Lớp 2: chế độ quyền (tự cài sẵn)

**Mặc định plugin tự lo.** Mỗi lần mở một phiên chat trong dự án BMAD, plugin kiểm tra `.claude/settings.local.json`:
- Chưa có file: tạo mới với `defaultMode: acceptEdits` và các luật cho lệnh chỉ đọc (`git status/log/diff/show`, `ls`, `wc`, `find`, `grep`).
- Có file nhưng còn thiếu: chỉ thêm phần thiếu. Không xóa và không sửa luật cũ. Nếu bạn đã tự đặt `defaultMode` (kể cả `default`), plugin giữ nguyên.
- File bị lỗi JSON: không động vào, chỉ báo để bạn sửa.
- File được thêm vào `.git/info/exclude`, nên không bao giờ bị commit.
- Plugin không bao giờ bật chế độ bỏ qua kiểm tra quyền (bypass).

Khi có thay đổi, đầu phiên hiện một dòng `BMAD permissions: created/updated …`. Chế độ mới **có hiệu lực từ phiên chat sau**, nên lần đầu bạn mở một cuộc chat mới là xong. Muốn tắt:

```yaml
# bmad-output/config.yaml
permissions:
  auto_setup: false
```

Muốn đổi chế độ ngay trong phiên đang mở: trong terminal nhấn **Shift+Tab**. Lệnh `claude --permission-mode acceptEdits` chỉ dùng được khi mở Claude trong **terminal**, không gõ vào ô chat. Các subagent chạy theo chế độ của phiên chính.

**Dùng extension Claude Code trên VS Code:**
- Extension **không đọc** `defaultMode` trong `.claude/settings.local.json` của dự án, và cũng không nhận cờ `--permission-mode`. Vì vậy dù plugin đã ghi `defaultMode: acceptEdits`, phiên VS Code vẫn mở ở chế độ hỏi quyền (Manual).
- Chọn chế độ bằng **nút chế độ dưới ô chat**: *Edit automatically* (= `acceptEdits`) hoặc *Auto*. Chọn **trước** khi dán prompt hay bắt đầu chạy.
- Muốn mặc định luôn: mở Settings của VS Code, đặt `claudeCode.initialPermissionMode` (trong user settings, không phải workspace). Nếu không đặt, extension dùng chế độ bạn chọn lần trước.
- `bmad:preflight` tự nhận ra đang chạy trong VS Code và ghi lời khuyên theo cách chọn chế độ của extension.

**Không** dùng `--dangerously-skip-permissions` trên máy thật. Tài liệu Claude Code khuyên chỉ dùng trong container hoặc VM.

### Lớp 3: kiểm tra quyền trước khi chạy

Nói *"kiểm tra quyền trước khi chạy đêm"*, hoặc chạy:

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/preflight/scripts/preflight.py" --for night
```

| `--for` | Dùng khi |
|---|---|
| `planning` | Lập kế hoạch bình thường |
| `parallel` | Trước khi tách nhiều subagent viết story (`bmad:epics-and-stories` tự gọi) |
| `night` | Trước khi chạy đêm (`bmad:night` tự gọi lúc chuẩn bị) |
| `dev` | Gợi ý quyền cho **phiên code** song song (worktree, merge, `pixi run *`…). Bạn xem rồi tự quyết |

**Khi agent code chạy đêm bị treo "Waiting for your permission to run Bash":**
- `acceptEdits` chỉ tự duyệt việc sửa file. Mọi lệnh Bash không khớp luật allow vẫn bị hỏi, và agent chạy nền đứng chờ cả đêm.
- Luật allow **không khớp lệnh nối** `&&`, `;`, `|`. Agent dev phải chạy từng lệnh một (dòng Dev run trong story đã dặn).
- Chạy `--for dev`, áp luật được đề xuất. Hoặc mở phiên code chạy đêm ở chế độ **Auto** (terminal: `claude --permission-mode auto`; VS Code: chọn *Auto* dưới ô chat): Claude tự đánh giá lệnh an toàn rồi duyệt, không hỏi.
- Hook tự duyệt của bmad **không** duyệt lệnh làm việc của agent dev (sửa code, merge, chạy test), vì bmad chỉ lập kế hoạch. Nó chỉ duyệt lệnh **chỉ đọc**, kể cả khi nối chuỗi, ví dụ `git show … ; git ls-tree … | sort | tail` hay vòng `for … do git ls-tree …; done`, với điều kiện **mọi** đoạn đều chỉ đọc. Chỉ cần một đoạn ghi, xóa hay gọi lệnh khác (`$(…)`, `xargs`, `sed`, ghi ra file) thì vẫn hỏi.

**Khi context của agent quá lớn (vài trăm nghìn token):**
- Tách story to, xem giới hạn kích thước ở mục "Cấu trúc một story".
- Mỗi story một agent mới; test có trọng tâm; báo cáo ngắn.
- Phiên điều phối chính: xong mỗi wave thì mở phiên mới, vì trạng thái đã nằm trong file.

Kết quả gồm:
- ✓ những gì đã sẵn sàng;
- ✗ những gì sẽ làm kẹt lượt chạy, ví dụ chưa bật `acceptEdits`, hoặc có luật deny chặn ghi vào `bmad-output/`;
- ! cảnh báo, ví dụ để máy thức bằng `caffeinate -i` trên macOS;
- một đoạn JSON đề xuất.

Bạn đồng ý thì Claude chạy lại với `--write`. Lệnh này gộp đề xuất vào `.claude/settings.local.json` (chỉ trên máy bạn, không commit) và không xóa luật cũ. `defaultMode` mới có hiệu lực từ phiên sau.

Mẹo thêm:
- Gõ `/permissions` để xem và xóa luật (VS Code: menu `/` → *Customize* → *Permissions*).
- Gõ `/fewer-permission-prompts` để Claude đề xuất danh sách cho phép từ lịch sử các lần bị hỏi.
- Khi bị hỏi một lệnh an toàn, chọn "Yes, and don't ask again".

## 7. Bàn giao và bắt đầu code

`bmad:dev-handoff` gom mọi story `ready-for-dev` vào `handoff-manifest.json`. File này gồm đường dẫn story, phạm vi file, đợt chạy (wave) và các phụ thuộc. Đây là sản phẩm cuối của plugin lập kế hoạch.

Sau đó bạn đưa story cho công cụ dev. Ví dụ ngay trong Claude Code:

```text
Làm story 2.1 trong bmad-output/stories. Chỉ sửa file trong Owned File/Module Scope.
Không sửa Acceptance Criteria, Dev Notes, Testing.
```

Khi chạy song song theo `parallelization-plan.md`:

1. Mỗi story dùng một git worktree, nhánh `story/{epic}.{story}-{slug}`, tách từ nhánh tích hợp `integration/next`.
2. Story nào review xong không còn lỗi chặn thì merge vào `integration/next`, rồi chỉ chạy test vùng xung đột.
3. Khi mọi story xong: chạy một lần các E2E bị ảnh hưởng (mục "Chạy E2E" bên dưới), chạy full test một lần, rồi mở **một** PR `integration/next → main`.

Plugin chỉ **lập kế hoạch** cho các bước này. Nó không tạo worktree và không chạy lệnh `git`.

### Không biết nói gì để chạy nhiều wave?

Không cần nhớ câu lệnh. Trong phiên lập kế hoạch, gõ `/bmad:next` hoặc nói *"chạy nhiều wave"*, *"chạy song song"*, *"bắt đầu code thế nào"*.

1. Gõ `/bmad:parallel-plan`: nó thống kê, chốt câu hỏi treo, viết nốt story, chia wave rồi bàn giao trong một lượt.
2. Bản bàn giao gồm **`bmad-output/dev-run-prompt.md`**. Đây là đoạn văn soạn sẵn đủ luật chạy: duyệt một lần, merge tạm vào nhánh tích hợp, model, test, gác lại việc cần bạn quyết, không push.
3. Bạn mở **một phiên dev mới** ở chế độ **Auto**, rồi gõ **`/dev-runner:run`** nếu đã cài plugin `dev-runner` (mục dưới), hoặc **dán nội dung file đó**. Xong.
   - Terminal: `claude --permission-mode auto`.
   - VS Code: mở cuộc trò chuyện mới, chọn *Auto* ở nút chế độ dưới ô chat **trước khi dán**. Nếu không chọn, mỗi lệnh Bash sẽ bị hỏi quyền.
4. Đang chạy dở, hoặc phiên dev bị tắt: nói *"continue the run"* trong phiên dev, hoặc mở phiên mới rồi dán lại file. Story đã merge vào nhánh tích hợp sẽ được bỏ qua.

Cuối mỗi lượt, dòng nhắc `BMAD: …` cũng ghi đúng việc cần làm, ví dụ *"Open a new dev session … and paste bmad-output/dev-run-prompt.md"*. Bản đồ quy trình ghi ở bước handoff: *"run: paste dev-run-prompt.md into a new dev session"*.

Plugin không tự dán và không tự chạy. Nó chỉ soạn sẵn câu lệnh cho bạn.

### Chạy dev bằng plugin `dev-runner`

`bmad` chỉ lập kế hoạch. Phần chạy dev nằm trong plugin riêng **`dev-runner`**, cùng marketplace. Nó đọc `handoff-manifest.json` và chạy hết các wave.

**Cài:** trên VS Code gõ `/plugins` → tab *Plugins* → cài `dev-runner`. Trên CLI: `/plugin install dev-runner@bmad-method-harness`.

**Chạy:**
1. Mở tab Claude mới (VS Code: Command Palette → *Open in New Tab*), chọn **Auto** ở nút chế độ dưới ô chat.
2. Gõ `/dev-runner:run`. Plugin in kế hoạch: các wave, story nào cần story nào, model, cách test, lệnh test. Nếu chưa biết lệnh test, nó đọc `pixi.toml`, `package.json`… và đề xuất.
3. Bạn trả lời **"ok" một lần**. Từ đó nó chạy đến hết, không hỏi giữa chừng:
   - mỗi story một worktree và một agent **developer (sonnet)**, tối đa `maxParallel` agent cùng lúc;
   - story xong thì giao agent **reviewer (opus)**; có lỗi chặn thì sửa một vòng rồi review lại;
   - review đạt thì merge `--no-ff` vào nhánh tích hợp (trên máy, trong `.worktrees/`), rồi chạy test vùng xung đột;
   - story nào đủ phụ thuộc là chạy ngay, không chờ cả wave;
   - **merge bị xung đột:** agent **resolver (sonnet)** merge nhánh tích hợp vào nhánh `resolve/<story>` rồi gỡ xung đột, giữ ý định của **cả hai** story (đọc cả hai story file). Opus review xong thì merge lại;
   - **test đỏ** sau khi merge: agent **fixer (sonnet)** tái hiện lỗi, tìm nguyên nhân gốc, sửa code (không sửa test cho xanh) trên nhánh `fix/<tên>`. Opus review rồi merge. Story phụ thuộc chờ đến khi bản sửa vào;
   - vẫn hỏng sau `fix_attempts` lần, cần bạn quyết, hoặc review hỏng hai lần thì được **gác lại** kèm ghi chú, các story khác vẫn chạy.
4. Hết hàng đợi:
   - **đồng bộ `main`** vào nhánh tích hợp; xung đột cũng được gỡ và review, nên PR cuối không bị conflict;
   - chạy E2E bị ảnh hưởng một lần, rồi full test một lần; đỏ thì fixer sửa;
   - **soi bug**: agent **bug-hunter (opus)** đọc toàn bộ thay đổi của epic, tìm bug **giữa các story** mà review từng story không thấy;
   - in **báo cáo**: bảng story, xung đột đã gỡ, bản sửa, bug tìm được, câu hỏi của story bị gác, kết quả test.
5. **Tự tay đi thử:** mỗi hành trình bị ảnh hưởng (`journeys.md`) có một tour trong `bmad-output/evidence/tours/`, mỗi bước có ảnh và một ô tick. Thẻ dừng ở `walkthrough` tới khi bạn đi thử xong (`dev_runner.walkthrough`: `before-merge` mặc định, `before-pr`, `off`).
6. **Tới PR** (`dev_runner.finish`): mặc định `pr`, plugin không hỏi thêm: lần duyệt kế hoạch đã gồm push và mở PR, chỉ còn một hộp hỏi quyền của Claude Code lúc push (lần OK duy nhất), rồi push nhánh tích hợp (không force) và mở PR. Với `merged`, plugin còn sửa CI đỏ, comment review, conflict cho tới khi PR được merge; tự merge chỉ khi bật `auto_merge: true`. Với `report`, bạn tự push.

**Các lệnh khác:**

| Lệnh | Dùng khi |
|---|---|
| `/bmad:status` | Bảng story theo đợt, epic, wave: xong, sẵn sàng, chưa chốt, chưa viết. Cũng dùng khi không biết có gì đang chạy: liệt kê tab, agent, việc, thao tác cuối, còn chạy hay đã xong. Có tiến độ %: dev run (story đã merge / tổng, theo wave, ước thời gian còn lại) và chạy đêm (việc trong hàng đợi đã xong / tổng, đã dùng bao nhiêu % thời gian đêm). Báo ⚠ khi có dấu hiệu treo: story ghi là đang chạy mà không agent nào làm, tab điều khiển im lặng 20+ phút, đêm 30+ phút không ghi gì, một việc chạy 90+ phút, hết giờ mà đêm chưa đóng. Chỉ đọc, gõ ở tab nào cũng được |
| `/dev-runner:continue` | Bị ngắt (đóng tab, máy ngủ, hết quota), đã trả lời story bị gác, hoặc muốn làm bước ghi trên thẻ dừng. Story đã merge được bỏ qua |
| `/dev-runner:finish` | Đi từ báo cáo tới PR (và tới khi merge với `finish: merged`) |
| `/dev-runner:status` | Xem tiến độ: story, bản sửa, kết quả đồng bộ `main` |
| `/dev-runner:sync [nhánh]` | PR cuối báo conflict vì `main` đã đổi: merge `main` vào nhánh tích hợp và gỡ xung đột. Ghi tên nhánh (`/dev-runner:sync develop`) để đồng bộ từ nhánh khác; mặc định đặt bằng `dev_runner.sync_from` |
| `/dev-runner:pr-fix <số PR>` | Có comment review trên PR. Plugin đọc comment còn mở, phân loại, bạn duyệt một lần; fixer sửa trên nhánh của PR, opus review; câu trả lời được soạn sẵn trong `bmad-output/.local/dev-run/pr-<số>-replies.md`. Với PR của lượt chạy, bản sửa được push qua `runner.py publish`; PR khác thì bạn push. Chỉ đăng câu trả lời khi bật `dev_runner.post_pr_replies: true` và bạn đồng ý, mỗi lần đăng vẫn bị hỏi quyền |
| `/dev-runner:bugs` | Soi bug toàn bộ epic, chọn bug cần sửa, fixer sửa từng bug |
| `/dev-runner:tour [J-01 …]` | Quay video các hành trình (`journeys.md`) chạy trên app với dữ liệu mẫu: chú thích từng bước, ảnh từng bước, checklist. Không cần lượt chạy dev. Mở `evidence/tours/index.html` |
| `/dev-runner:fix <mô tả>` | Sửa một bug bạn báo, ví dụ `/dev-runner:fix bấm hoàn tiền 2 lần bị trừ 2 lần`. Có case file từ `bmad:investigate` thì đưa kèm |
| `/dev-runner:fix-list <thư mục hoặc file>` | Xử lý cả danh sách bug: đọc hết, phân loại theo code và kế hoạch, hỏi một lần, sửa song song. Bảng kết quả ở `bmad-output/reports/bugs-<tên>.md` |

Cấu hình thêm trong `dev_runner:`: `fix_attempts: 1` (số lần tự gỡ hoặc tự sửa trước khi gác lại), `auto_fix_bugs: false` (`true` thì tự sửa bug mức critical/high, không hỏi), `sync_main: true`.

Khi mở phiên mới, nếu còn lượt chạy dở, Claude sẽ nhắc.

**Bảo mật trong quy trình** (mọi track, không chỉ Enterprise):
- **Lúc chia story:** story đụng đăng nhập, phân quyền, tiền, dữ liệu cá nhân, input từ ngoài, upload file, trang admin, API công khai hay secret được ghi `**Security:** sensitive`, kèm AC bảo mật (ví dụ user A không xem được đơn của user B) và dòng `Security tests`. `bmad:readiness-check` báo **FAIL** nếu story nhạy cảm thiếu AC bảo mật.
- **Mỗi story khi chạy dev:** `dev-runner` quét secret trên diff trước khi merge; thấy khóa thật thì gác lại. Story nhạy cảm được reviewer (opus) soát thêm phần bảo mật, lỗi bảo mật là lỗi chặn.
- **Hết epic:** quét secret toàn epic, kiểm tra thư viện mới thêm bằng công cụ của dự án (`dep_check: auto` tự chọn `npm audit`, `govulncheck`, `pip-audit`…). Thiếu công cụ thì không tự cài, chỉ liệt kê thư viện mới để reviewer duyệt và ghi "chưa quét CVE". Thêm một lượt soi bug riêng cho bảo mật.
- Cấu hình: `security.level: standard | strict` và `security.dep_check: auto | "<lệnh>" | osv-online | off`. `osv-online` gửi tên thư viện lên dịch vụ OSV công khai, nên chỉ bật khi bạn đồng ý.

**Bằng chứng giao diện (ảnh chụp trước/sau):**
- **Lúc chia story:** mỗi story có dòng `**UI affected:**`, ví dụ `` `fe-admin:/orders` [default, empty, error] ref `/customers` ``. Dòng này ghi màn hình nào bị đổi, ở trạng thái nào, và màn hình mẫu để so. `story-author` tự suy ra từ phạm vi file và AC. Repo có nhiều app thì ghi kèm tên app.
- **Lúc chạy dev:** `dev-runner` **tự dò** cách chạy từng app:
  - lệnh chạy lấy từ `webServer` của Playwright, task pixi hoặc script `dev`;
  - URL và port lấy từ `baseURL`, `--port`, config Vite, `PORT` trong `.env` hoặc port mặc định của framework;
  - đăng nhập lấy từ `storageState` hoặc file `.auth`;
  - kích thước màn hình lấy từ `devices` trong config Playwright.

  Kết quả hiện trong kế hoạch để bạn xác nhận. Dò sai thì sửa một lần, chỉ lưu trên máy bạn.
- **Hết epic:** agent `evidence` chụp mọi màn hình theo từng trạng thái và kích thước, ở bản **trước** (nhánh gốc) và **sau** (nhánh tích hợp), bằng Playwright của dự án. Nó dựng trạng thái rỗng hoặc lỗi bằng cách giả lập API trong script chụp, không sửa code. Ảnh và `index.md` nằm ở `bmad-output/evidence/`, không commit.
- `bmad:report` đưa ảnh vào mô tả PR và comment task. Bạn kéo thả ảnh khi đăng; plugin không tự upload.
- Tắt bằng `evidence.ui: off`. Bỏ bản "trước" bằng `evidence.before: off`.

**Giữ context gọn khi chạy dev lâu:**
- Agent ghi báo cáo đầy đủ vào `bmad-output/.local/dev-run/reports/` và chỉ trả về tối đa 5 dòng.
- Phần dặn việc cho agent nằm trong file (`…/briefs/`), không dán vào hội thoại.
- Phiên điều phối mỗi bước chỉ viết một dòng tiến độ.
- (Claude Code) Agent viết code (`developer`, `fixer`, `resolver`) giữ cache 1 giờ, nên chờ test lâu không phải trả lại cả hội thoại, không nạp danh sách skill, và chỉ đọc bộ quy tắc dự án (CLAUDE.md, AGENTS.md…) một lần theo danh sách trong brief. Không cần cấu hình gì. Antigravity và Copilot tự cache và tự nén, không có các tùy chọn này.
- Brief của `fixer` và `reviewer` có sẵn **bản đồ code** (hàm liên quan nằm ở đâu, nơi nào gọi, test nào), runner tìm bằng `git grep` nên không tốn token model. Agent đọc đúng hàm cần đọc, chỉ mở rộng khi có lý do, và ghi lại chỗ đã xem để reviewer khỏi tìm lại.
- Agent không được `sleep` rồi ngó lại khi chờ test: lệnh chạy xong sẽ tự đánh thức nó. Vòng review thứ hai quay lại đúng reviewer cũ và chỉ xem phần vừa đổi.
- Khi phần hội thoại của tab vượt khoảng 150k token (`dev_runner.context_warn`), tab báo (rồi báo lại sau mỗi 50k token thêm) và chạy tiếp; Claude Code tự nén. Plugin không gõ `/clear` thay bạn được.
- Muốn đổi sang tab mới để tiết kiệm thêm: đặt `dev_runner.auto_handoff: true`. Khi đó tab **ngừng bắt đầu story mới**, để các agent đang chạy làm xong (tab mới không thấy agent của tab cũ), rồi hiện thẻ bàn giao: lúc đó mới mở tab mới, chọn Auto và gõ `/dev-runner:continue`. Trạng thái nằm trong file nên không mất gì.

**Làm thêm task giữa chừng.** Lập kế hoạch ở phiên `bmad`, rồi để `dev-runner` chạy tiếp. Không bảo agent dev tự làm thêm ngoài kế hoạch.

| Việc bổ sung | Ở phiên lập kế hoạch |
|---|---|
| Thêm 1 task nhỏ vào epic đang chạy | *"thêm story cho epic N: …"* → `bmad:epics-and-stories` viết story có phạm vi file, AC và dòng E2E, rồi đánh dấu `ready-for-dev` |
| Yêu cầu đổi, ảnh hưởng story đã có | `bmad:correct-course` |
| Chưa rõ nên làm thế nào | `bmad:cq` |
| Bug | Trên nhánh tích hợp đang chạy: `/dev-runner:fix <mô tả>`. Chưa rõ nguyên nhân: `bmad:investigate` |
| Tính năng lớn mới | Epic mới, chạy thành đợt riêng |

Có story mới rồi thì chạy `bmad:parallel-plan` (nó tự bàn giao). Sau đó gõ `/dev-runner:continue` ở tab dev:
- story đã duyệt từ trước vẫn chạy tiếp, không hỏi lại;
- story **mới thêm** được liệt kê riêng (phạm vi, phụ thuộc, wave, rủi ro) và chỉ chạy khi bạn trả lời "ok". Không duyệt thì chúng không chạy và được ghi trong báo cáo cuối.

Không nhớ thứ tự thì gõ `/bmad:next`.

**Cho chạy hết, không hỏi quyền (`allow_all`), kèm log:**

```yaml
# bmad-output/config.yaml
dev_runner:
  allow_all: true     # mặc định false
  log: true
```

- Mọi lệnh và mọi lần sửa file trong dự án được tự duyệt.
- **Sàn an toàn**, luôn hỏi lại kể cả ở chế độ Auto:
  - `git push`, `reset --hard`, `clean -f`, xóa nhánh;
  - `rm -r` ra ngoài dự án, `sudo`, `curl … | sh`;
  - `kubectl`, `terraform apply`, `helm`, `docker push`, publish package, `gh release`;
  - mọi lệnh ghi lên GitHub: comment, review, tạo, merge, sửa, đóng PR hay issue, `gh api` có ghi;
  - sửa file ngoài dự án, trong `.git/` hoặc `.claude/settings*.json`. Muốn mở thêm một thư mục ngoài dự án thì ghi đường dẫn đầy đủ vào `edit_dirs:` (mỗi dòng một `- đường dẫn`) trong `~/.claude/dev-runner.yaml`; `handoff-manifest.json` và `.local/` trong thư mục đó vẫn được hỏi.
- Mọi quyết định (*allow* hoặc *ask*) được ghi vào `bmad-output/.local/dev-run/permission-log.jsonl`, chỉ trên máy bạn, không commit. Muốn xem lại thì gõ `/dev-runner:status` rồi nhờ tóm tắt log.
- Luật deny hoặc ask bạn tự đặt trong settings vẫn được ưu tiên.
- **Bật cho cả máy**, không phải thêm vào từng dự án: tạo file `~/.claude/dev-runner.yaml` với nội dung
  ```yaml
  allow_all: true
  log: true
  ```
  hoặc nhờ Claude *"bật allow_all cho cả máy"*. Dự án nào muốn tắt thì ghi `dev_runner: allow_all: false` trong config của dự án đó; cấu hình của dự án luôn được ưu tiên. Dự án không dùng `bmad` ghi log vào `~/.claude/dev-runner/logs/`.

Trạng thái, báo cáo và log nằm trong `bmad-output/.local/dev-run/`. `sprint-status.yaml` được cập nhật theo: `in-progress` khi story đang chạy, `review` khi đã merge vào nhánh tích hợp, `done` sau khi PR cuối được merge.

### Chạy hết wave này sang wave kia (`parallel.run: roll`, mặc định)

Handoff ghi `runPolicy` để công cụ dev biết cách chạy:

- Bạn duyệt **cả kế hoạch một lần**, không duyệt từng wave.
- Công cụ dev **tự merge** story đã review xong vào `integration/next` (chỉ trên máy, không push).
- Story nào có đủ phụ thuộc đã merge là chạy ngay khi trống chỗ (tối đa `maxParallel` agent). Không chờ cả wave xong.
- Story cần bạn quyết (migration, tiền, contract, env/prod) thì được gác lại kèm brief ngắn, các story khác vẫn chạy.
- Bạn chỉ merge PR cuối.
- Model: mọi story dev **sonnet / medium**, mọi review **opus / medium**. Story rủi ro chỉ có checklist review kỹ hơn, không đổi model.

Muốn dừng sau mỗi wave để tự merge thì đặt `parallel.run: merge-gate`.

### Rút kinh nghiệm ngay trong lúc chạy (retro theo wave)

Không cần chờ hết epic. Wave sau có thể tránh lỗi mà wave trước vừa gặp:

1. Khi mọi story của một wave đã merge, bị gác lại hoặc lỗi, dev-runner ghi `bmad-output/run-notes/wave-N.json`. File này giữ các dữ kiện của wave:
   - lỗi BLOCKING mà reviewer opus tìm ra, giữ trước khi vòng review sau ghi đè;
   - file bị conflict lúc merge, test fail sau merge;
   - nguyên nhân gốc mà fixer tìm ra;
   - story bị gác lại, file bị sửa ngoài Owned Scope.
2. Nếu wave đó có chuyện để học, dev-runner chạy nền `bmad:retrospective` (intent **Wave**, sonnet). Run không dừng lại chờ nó. Skill này rút bài học `L-NNN` và chia làm ba loại:
   - **Cách làm** (không đổi AC hay phạm vi), ví dụ "route mới phải đăng ký ở `routes.go` ngay trong story": ghi vào `bmad-output/lessons-in-flight.md`.
   - **Đổi kế hoạch** (đổi AC, phạm vi, thứ tự hay quyết định): không tự áp dụng, mà thành CQ để bạn quyết.
   - Lỗi chỉ gặp một lần: chỉ ghi lại.
3. Từ đó, brief của developer và reviewer ở các story sau có thêm tối đa 10 bài học "cách làm" khớp với Owned Scope của story. Reviewer coi việc lặp lại lỗi đã học là BLOCKING. Story đã khóa không bị sửa, và mã L-NNN không lọt vào code.
4. Bài học bị phá lại ở wave sau được đưa vào mục **Repeats**. File bị conflict qua nhiều wave được gợi ý cho `bmad:refactor` Prep.
5. Báo cáo cuối đợt chạy có mục "Lessons during the run". Retro cuối epic đóng các bài học này, và chỉ retro đó mới đề xuất nâng một bài học thành quy tắc lâu dài (bạn duyệt).

Bạn cũng có thể tự gọi: "retro wave 2". Xem nhanh trạng thái bằng lệnh `runner.py lessons`. Cấu hình trong `config.yaml` (handoff ghi vào `runPolicy.lessons`, schema 1.11):

```yaml
retrospective:
  wave_lessons: true    # false = tắt
  in_flight_max: 10     # số bài học tối đa trong một brief
```

### Chạy E2E: chạy cái nào, lúc nào (`testing.e2e`)

E2E chậm và dễ chập chờn nên được lên kế hoạch riêng. Mặc định là **chỉ E2E bị ảnh hưởng, chạy một lần khi hết epic**:

```yaml
# bmad-output/config.yaml
testing:
  e2e:
    scope: affected      # affected | epic | full
    when: end-of-epic    # end-of-epic | per-wave | final-pr
    full_on: final-pr    # final-pr | nightly | never
```

| Tùy chọn | Giá trị | Nghĩa |
|---|---|---|
| `scope` | `affected` (mặc định) | Chỉ các spec hoặc route mà story ghi ở dòng **E2E affected** |
| | `epic` | Các spec đó cộng toàn bộ spec cùng thư mục (cả luồng tính năng) |
| | `full` | Toàn bộ bộ E2E của dự án |
| `when` | `end-of-epic` (mặc định) | Chạy **một lần** sau khi wave cuối của epic đã merge, trước PR cuối. Giữa các wave không chạy E2E |
| | `per-wave` | Sau mỗi wave, chỉ E2E của wave đó. Bắt lỗi sớm hơn nhưng tốn thời gian hơn |
| | `final-pr` | Chỉ chạy trong PR cuối |
| `full_on` | `final-pr` (mặc định) | Toàn bộ E2E chạy ở PR cuối lên `main` |
| | `nightly` | Toàn bộ E2E chạy ban đêm qua CI (cần `nightly_ci: true`) |
| | `never` | Không chạy toàn bộ E2E |

Cách plugin lập danh sách E2E:
1. Mỗi story có dòng `**E2E affected:**` trong mục Testing, ví dụ `` `e2e/orders/list.spec.ts`, `route:/orders` ``, hoặc `none` nếu không đụng giao diện hay luồng người dùng. `story-author` tự tìm các spec đang có cho màn hình mà story sửa.
2. `bmad:parallel-plan` gom các dòng đó thành danh sách cho cả epic và ghi vào `parallelization-plan.md` (mục **E2E run**). Story giao diện mà thiếu dòng này sẽ được báo để bổ sung.
3. `bmad:dev-handoff` đưa danh sách vào `testPolicy.e2e` của manifest và vào `dev-run-prompt.md`. Công cụ dev chỉ chạy đúng danh sách đó, đúng thời điểm.

Story nền (wave 1) và story rủi ro cao vẫn chạy test của chính nó, kể cả E2E, ngay khi merge (`own_tests_at_merge`). Nếu dự án hoặc SDD bắt buộc E2E ở chỗ khác (`final_pr_requirements`) thì quy định đó được ưu tiên.

#### Test target: emulator, bản web, thiết bị thật

Có AC mà test thường không chứng minh được, ví dụ app Flutter cần emulator để kiểm quyền camera. Plugin xử lý như sau:

1. **Một lần cho mỗi dự án.** `bmad:epics-and-stories` đọc dự án và đề xuất các mức test, từ rẻ đến đắt, ví dụ `headless` → `web` → `emulator` → `device`. Mỗi mức có lệnh chạy (`run`), lệnh kiểm máy có chạy được không (`check`), và ghi rõ nó chứng minh được gì, không chứng minh được gì. Bạn OK thì nó ghi vào `testing.targets`.
2. **Mỗi story.** AC nào cần thì có dòng **Verify on** trong mục Testing, gán mức rẻ nhất mà vẫn chứng minh được, kèm bước kiểm tay. AC đụng tới phần native không bao giờ được gán cho bản web.
3. **Lúc dev.** Developer viết test cho các AC đó (không chạy) và ghi vào PR notes. Reviewer chặn nếu thiếu test.
4. **Cuối run.** `runner.py test targets` chạy các mức cần dùng. AC chưa kiểm được (máy không có emulator, phải kiểm tay, hoặc chưa có test) **không chặn PR**: PR vẫn mở, kèm mục **Not verified** dạng checklist để người kiểm tay.

Không bao giờ chạy bản web thay cho emulator, và không sửa app chỉ để test chạy được. Muốn app hỗ trợ web thì làm một story riêng.

Nếu wave vẫn dừng hay agent vẫn hỏi quyền hoài, chạy `bmad:preflight --for dev` trong dự án. Nó chỉ báo, không sửa gì:
- lệnh runner nào bắt wave sau chờ người merge vào epic branch (vd. chỉ chế độ đêm mới merge tạm);
- agent nào hay lệnh nào chọn model khác chính sách;
- hook nào chặn nhầm vì bắt `rm|mv` cả khi nằm trong chữ khác (vd. "pe**rm**issions");
- lệnh dev nào chưa có trong danh sách cho phép, và các quy tắc cũ ghi đường dẫn cố định không còn dùng.

Người sở hữu dự án tự sửa runner, hook và settings theo báo cáo đó.

### Vì sao đã lên kế hoạch song song mà story vẫn chạy từng cái một?

Thường có ba lý do, và `bmad:help` giờ báo cả ba:

1. **File chung ("điểm nghẽn").** Nhiều story cùng sửa một file, ví dụ một file danh sách trong `testdata/`, `main.go`, router, file i18n hoặc `package.json`. Kế hoạch buộc phải xếp chúng nối tiếp.
2. **Phụ thuộc giả.** Story ghi "Blocked by: 2.1 (shared testdata files)", tức chỉ trùng file chứ không cần gì do story kia tạo ra. Chuỗi 1→2→3→4 kiểu này làm mất song song.
3. **Story chưa `ready-for-dev`.** Story còn chờ mã Jira, câu trả lời từ production hay người duyệt (`waiting_for` trong `sprint-status.yaml`).

Kiểm tra điểm nghẽn:

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/parallel-plan/scripts/hotspot-check.py" bmad-output/stories
```

Script liệt kê file nằm trong phạm vi của từ 3 story trở lên (`parallel.hotspot_min`), các "Blocked by" chỉ vì trùng file, và mô phỏng số wave **hiện tại** so với **sau khi thêm một story nền**. Ví dụ: bốn story cùng sửa một file danh sách route đang bị xếp **7 wave**; thêm một story nền tách file đó ra thì còn **3 wave**, và bốn story chạy cùng lúc.

Cách xử lý được đề xuất:
- **Một story nền nhỏ, chạy một mình:**
  - tách file danh sách thành mỗi nhóm một file trong một thư mục, cho bộ đọc đọc cả thư mục;
  - đăng ký route theo từng file nhóm, hoặc gắn middleware chung một lần.
- **Bỏ các "Blocked by" chỉ vì trùng file**, qua `bmad:correct-course` (bạn chốt).
- **Story chờ việc bên ngoài:** chốt tạm (Provisional) qua `bmad:cq`, hoặc dùng mã Jira tạm `TMP-` (mục 7d).
- **Đủ từ 3 story `ready-for-dev`** mà chưa có `parallelization-plan.md` thì `bmad:help` gợi ý chạy `bmad:parallel-plan`.

---

## 7b. Dọn migration và test (`bmad:consolidate`)

Qua nhiều sprint, migration và test sẽ dồn lên. Có cột được thêm rồi lại xóa, có bảng bị sửa ở cả chục file, có test bị skip lâu ngày, có test trùng nhau, và có test vẫn kiểm tra code đã bị xóa. `bmad:consolidate` tìm những chỗ này, để bạn quyết cái nào bỏ, rồi lập kế hoạch dọn dẹp thành các story có **kiểm tra trước–sau**.

Plugin không tự sửa, gộp hay xóa migration hoặc test. Nó cũng không chạy test hay migrate database. Công cụ dev làm những việc đó, còn bmad chỉ đọc báo cáo để đối chiếu.

### Khi nào chạy

- Sau khi xong một epic hoặc một đợt phát hành. `bmad:help` tự nhắc khi có epic đã `done` mà chưa có kế hoạch dọn (chỉnh bằng `consolidate.every_epics`, đặt `0` để tắt).
- Khi không có wave tính năng nào đang chạy dở.
- Trước một mốc quan trọng, ví dụ GA.

### Bốn chế độ

| Chế độ | Nói gì | Kết quả |
|---|---|---|
| **Scan** | "Dọn migration và test", "gộp migration", "tìm test dư" | `consolidation/consolidation-plan.md` + `scan.json` |
| **Pre-release** | "Gộp migration của đợt này trước khi release" | Một story trong wave cuối gộp các migration chưa lên môi trường nào |
| **Verify** | "Kiểm tra báo cáo trước–sau" | Kết luận PASS / FAIL, ghi vào kế hoạch |
| **Validate** | "Review kế hoạch dọn dẹp" | Báo cáo của `readiness-auditor` (opus) |

### Các bước

1. **Rà soát (chỉ đọc).** Skill chạy:
   ```bash
   bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/consolidate/scripts/consolidate_check.py" scan --json bmad-output/consolidation/scan.json
   ```
   Script đọc file migration (SQL, Django, Rails, Alembic, Laravel, Knex) và file test (Python, JS/TS, Ruby, Go, Java…), rồi liệt kê:

   | Mã | Nghĩa |
   |---|---|
   | M1 / M2 | Cột hoặc bảng được tạo rồi xóa ở migration sau, gộp lại thì cả hai biến mất |
   | M3 / M6 | Một bảng hoặc một cột bị sửa ở nhiều migration |
   | M4 | Migration dữ liệu: phải giữ hoặc chuyển ra script chạy một lần, không được bỏ lặng lẽ |
   | M5 | Số migration vượt ngưỡng (`consolidate.migration_threshold`) |
   | T1 | Test bị skip hoặc tắt. Skip có điều kiện (thiếu biến môi trường, thiếu công cụ, chế độ short) là chủ ý nên chỉ được đếm, không liệt kê |
   | T2 | Trùng tên test trong một file (Python: chỉ hàm cuối chạy) |
   | T3 | Test import module hoặc file không còn tồn tại |
   | T4 | Thân test giống hệt nhau |
   | T5 | Test không có assertion |

2. **Claude đọc lại từng phát hiện** và ghi thành `CF-NN` với mức bằng chứng A/B/C, hành động đề xuất (gộp, xóa, gộp tham số, bật lại, giữ) và **AC bị ảnh hưởng**. Phát hiện sai được bỏ và ghi lý do.
3. **Bạn chốt** (qua CQ, ghi D-ID):
   - **Mốc gộp migration:** chỉ gộp những migration mà mọi môi trường giữ dữ liệu (production, staging…) đều đã chạy. Chỉ bạn biết điều này.
   - **Xóa test là chốt chặn duy nhất của một AC:** chỉ được xóa khi có test thay thế, hoặc khi bạn đồng ý.
   - **Migration dữ liệu:** giữ hay chuyển ra ngoài.
   - Mọi test sẽ xóa đều nằm trong bảng **Approved removals** của kế hoạch.
4. **Lập story dọn dẹp** thành một epic riêng "Consolidation <ngày>", chạy trên nhánh riêng `integration/consolidate-<ngày>`, không trộn với wave tính năng:
   - Wave 1: story **chụp mốc**. Công cụ dev chạy toàn bộ test một lần và ghi `baseline.json`.
   - Story **gộp migration** chạy một mình trong một wave, `Risk: high`, giữ lại migration cũ trong archive cho tới khi production ổn định.
   - Story **dọn test** chia theo khu vực, phạm vi file không chồng nhau.
5. Chạy tiếp `bmad:epics-and-stories` → `bmad:sprint-planning` → `bmad:parallel-plan` → `bmad:dev-handoff` như bình thường.

### Kiểm tra trước–sau (AC khóa trên mọi story dọn dẹp)

| Kiểm tra | Điều kiện đạt |
|---|---|
| Schema | DB trắng dựng từ migration mới có schema **giống hệt** mốc (hash bằng nhau) |
| Đường nâng cấp | Chạy migration mới trên bản sao production là **no-op** |
| Test | Mọi test pass ở mốc vẫn pass, hoặc nằm trong Approved removals. Test fail sẵn từ mốc được ghi là "có từ trước", không đổ lỗi cho việc dọn |
| AC | Không AC nào mất test bảo vệ |
| Rollback | Migration cũ còn trong archive, bước rollback ghi trong story |

Thời điểm chạy test trong đợt dọn: toàn bộ test lúc chụp mốc → mỗi story chạy test trong phạm vi của nó → PR cuối chạy toàn bộ test và ghi `after.json`.

### Đối chiếu kết quả (Verify)

Công cụ dev ghi `baseline.json` và `after.json` theo mẫu `skills/consolidate/templates/verification-report.template.json`. Sau đó bảo Claude "kiểm tra báo cáo trước–sau", hoặc tự chạy:

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/consolidate/scripts/consolidate_check.py" compare \
  bmad-output/consolidation/baseline.json bmad-output/consolidation/after.json \
  --plan bmad-output/consolidation/consolidation-plan.md
```

- **PASS** (exit 0): đợt dọn được mở PR cuối vào `main`.
- **FAIL** (exit 2): từng dòng FAIL thành CQ (thiếu trong Approved removals) hoặc story sửa qua `bmad:correct-course` (schema lệch, AC mất test).

### Phòng từ đầu

- Khi một story thêm migration cho bảng mà story khác **cùng đợt, chưa phát hành** đã sửa, `story-author` ghi chú vào Dev Notes để chế độ Pre-release gom lại.
- Với `consolidate.prerelease_squash: true` (mặc định), `bmad:parallel-plan` thêm bước "gộp migration chưa phát hành của đợt này" vào checklist PR cuối.

### Chạy đêm

Scan và Verify chạy được ban đêm (`bmad:night`), vì cả hai chỉ đọc file và chỉ ghi vào `bmad-output/consolidation/`, nên hook rào chặn ban đêm cho phép.

- Thêm vào hàng đợi: *"Chạy đêm đến 7h: rà soát consolidation, kiểm tra báo cáo trước–sau."*
- Hoặc đặt `night.initiative: "planning"`: hết việc trong hàng đợi, Claude tự chạy Verify nếu có báo cáo chưa được kết luận, rồi chạy Scan nếu `bmad:help` đang nhắc consolidate.
- Ban đêm Claude chỉ tự quyết việc nhỏ: gộp test giống hệt, xóa test của code đã bị xóa (có ghi nguồn), bật lại test bị skip.
- Ban đêm Claude **không quyết**: mốc gộp migration, gộp migration đã chạy trên môi trường có dữ liệu, xóa test duy nhất của một AC, xử lý migration dữ liệu. Các việc này được gác lại thành CQ và có bản tóm tắt trong `night/parked/`, sáng ra bạn quyết.
- Story dọn dẹp luôn ở `backlog`. Verify ra FAIL thì thành mục trong báo cáo buổi sáng (CQ hoặc bản nháp story sửa), Claude không chạy lại gì.
- Pre-release cần bạn xác nhận môi trường nào đã chạy migration nào, nên để sáng làm, trừ khi CQ đó đã được chốt.

### Cấu hình (`bmad-output/config.yaml`)

```yaml
consolidate:
  every_epics: 1               # nhắc sau bao nhiêu epic xong; 0 = tắt
  migration_dirs: []           # để trống = tự tìm
  test_dirs: []                # để trống = tự tìm
  migration_threshold: 50      # vượt số này = nên gộp mốc (M5)
  table_change_threshold: 4    # một bảng bị sửa ở từng này migration = nên gộp (M3)
  prerelease_squash: true
  legacy: false                # dự án có sẵn: chỉ dọn vùng code cũ khi bật và đã chốt CQ
```

Với dự án có sẵn (protect mode), skill chỉ rà các file do story BMAD tạo ra. Ở chế độ `publish: export`, mã CF/CQ/D không được lọt vào code, tên migration hay commit message.

---

## 7c. Không nhắc tới BMAD ra bên ngoài

Muốn team và repo không thấy dấu hiệu nào cho thấy dự án được lập kế hoạch bằng BMAD thì bật:

```yaml
# bmad-output/config.yaml
publish:
  mention_bmad: false
```

(`brownfield.publish: export` tự bật chế độ này.) `bmad:init` sẽ hỏi bạn một lần lúc khởi tạo, hoặc bạn tự sửa rồi chạy:

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/mention_check.py" exclude
```

Lệnh này thêm `bmad-output/` và `CLAUDE.local.md` vào `.git/info/exclude`. File này chỉ nằm trên máy bạn, không commit, nên `.gitignore` cũng không phải nhắc tới BMAD. Lệnh còn cảnh báo nếu `.gitignore`, `CLAUDE.md` hay `README.md` đang nhắc tới BMAD.

**Những gì thay đổi khi bật**

| Ở đâu | Cách xử lý |
|---|---|
| Thư mục `bmad-output/` | Giữ trên máy, không được `git add` |
| Story | Dev Notes có thêm dòng quy tắc: code, comment, tên test, tên migration, commit, nhánh, PR không nhắc BMAD, tên skill `bmad:…`, thư mục kế hoạch hay mã kế hoạch. Tên gợi ý trong story cũng là chữ thường, ví dụ `feat/order-refund` |
| Đầu mỗi phiên Claude Code | Hook nhắc lại quy tắc này, nên phiên code cũng làm theo |
| Nhánh | Mặc định là `integration/next`. Cấu hình cũ còn `integration/bmad` thì `parallel-plan` tự đổi và báo bạn sửa |
| Tài liệu export cho team (`docs/`) | Bỏ tên skill và đường dẫn `bmad-output/`. Marker dùng `<!-- sync:k… -->`. File nào vẫn còn chữ BMAD thì không được ghi, và bạn được báo dòng nào cần sửa |
| Plugin `bmad-cq-gate` | Comment trong code là `provisional: <câu hỏi>`, không phải `CQ-NNN provisional` |

**Hook chặn (khi làm việc trong Claude Code)**

| Lệnh | Bị chặn khi |
|---|---|
| `git add` | Thêm `bmad-output/` hoặc `CLAUDE.local.md` |
| `git commit` | Dòng code mới, tên file, hoặc commit message có chữ "bmad" (kể cả `bmad:…`, `bmad-output/`) |
| `git checkout -b`, `switch -c`, `branch`, `worktree add -b`, `git push` | Tên nhánh có chữ "bmad". Xóa nhánh cũ thì vẫn được |
| `gh pr / issue / release create / edit / comment` | Tiêu đề hoặc nội dung có chữ "bmad" |

Kiểm tra tay trước khi commit:

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/scripts/mention_check.py" commit --all
```

Lưu ý:
- Hook chỉ chạy trong Claude Code có cài plugin. Nếu bạn hoặc công cụ khác commit ngoài Claude Code thì không có gì chặn. Hãy chạy lệnh kiểm tra ở trên trước khi push.
- Chế độ này chỉ lo chữ "BMAD" và thư mục kế hoạch. Muốn bỏ cả mã kế hoạch (`CQ-`, `D-`…) khỏi code thì dùng `brownfield.publish: export` (xem [hướng dẫn dự án có sẵn](huong-dan-du-an-co-san.md)).
- Tài liệu nội bộ trong `bmad-output/` vẫn ghi BMAD bình thường, vì chỉ bạn thấy.

---

## 7d. Báo cáo công việc và mã Jira tạm (`bmad:report`)

Nhiều khi chưa có, hoặc không có, mã Jira thật, nhưng team vẫn cần biết **chính xác** việc đã làm. `bmad:report` viết báo cáo dán được ngay vào task, epic, nhánh hay PR, chỉ dựa trên bằng chứng.

### Nguồn và quy tắc chính xác

- **Nguồn, chỉ đọc:**
  - file story (AC, Owned Scope);
  - **Dev Agent Record** do công cụ dev ghi;
  - `git log` / `git diff` của nhánh;
  - file kết quả test nếu có (JUnit XML hoặc `go test -json`).
- **Không có bằng chứng thì ghi "chưa xác minh".** Không bao giờ tự nói "test pass". Dev Agent Record trống thì ghi rõ là trống.
- Mỗi AC được đánh dấu ✅ xong, ❌ chưa xong, ⚠️ một phần, hoặc ❔ chưa xác minh, kèm bằng chứng.
- Luôn liệt kê **file sửa ngoài phạm vi** của story và **migration**.
- Báo cáo được lưu ở `bmad-output/reports/`, bạn copy để dán. Plugin **không tự đăng** lên Jira hay GitHub.

### Các loại báo cáo

| Nói | Kết quả |
|---|---|
| *"Viết báo cáo cho story 2.1"* | Comment cho task: mục tiêu, đã làm gì, bảng AC, migration, file ngoài phạm vi, cách kiểm tra, việc còn lại |
| *"Báo cáo epic 1"* | Tóm tắt epic: đã giao gì, còn gì, thay đổi phạm vi, quyết định, rủi ro, bảng story |
| *"Ghi chú wave 2"* | Wave gồm story nào, kết quả merge, vùng xung đột |
| *"Viết mô tả PR cho epic 1"* | Nội dung PR: tóm tắt, ticket, thay đổi theo story, migration, test, rollback |
| *"Release note"* | Thay đổi người dùng thấy được: Mới / Đổi / Sửa |

`bmad:help` tự nhắc khi có story `done` mà chưa có báo cáo. Chạy đêm cũng soạn sẵn được, sáng ra bạn duyệt.

### Mã Jira tạm

- Mỗi story có dòng `**Ticket:**`:
  - mã thật, nếu đã có;
  - hoặc mã tạm `TMP-2.1`;
  - hoặc `none` nếu dự án không dùng Jira.
- Mã tạm **không chặn** `ready-for-dev`, nên các wave chạy liền một mạch.
- Bảng `bmad-output/jira-map.md` đối chiếu story → mã tạm → mã thật.
- Mã ticket (tạm hay thật) **không ghi vào code**, comment, tên test hay tên migration. Chỉ PR mang mã.

Trước PR cuối vào `main`:
1. *"Xuất file import Jira"*: tạo `reports/jira-import-<ngày>.csv`. Bạn import vào Jira (System → External System Import → CSV).
2. Điền mã thật vào cột **Real** của `jira-map.md`, rồi nói *"cập nhật mã Jira vào story"*. Lệnh `tickets.py resolve` ghi mã thật vào từng story.
3. *"Kiểm tra mã tạm còn sót"*: chạy `tickets.py scan --base main`, tìm `TMP-` trong commit và code của nhánh.
4. Viết mô tả PR bằng `bmad:report`. Tiêu đề và nội dung mang mã thật, nên Jira tự gắn PR vào ticket.

Hook chặn **`gh pr create` vào `main`** nếu tiêu đề hoặc nội dung còn `TMP-`. PR vào nhánh tích hợp thì vẫn được.

### Cấu hình (`bmad-output/config.yaml`)

```yaml
report:
  format: "markdown"     # markdown (GitHub) | jira (định dạng wiki của Jira) | both
  language: ""           # để trống = theo languages.document_output
tickets:
  system: "jira"         # jira | none (không dùng Jira: báo cáo dùng tên story)
  temp_prefix: "TMP"
  import_label: "planned"
```

---

## 7e. Giao diện mới phải giống giao diện đang có (`bmad:ux` Adopt)

Dự án đã có giao diện thì **không thiết kế lại từ đầu**. Chạy Adopt trước, rồi phần UX mới sẽ kế thừa.

### 1. Kiểm kê giao diện hiện tại (chỉ đọc)

Nói *"kiểm kê giao diện hiện tại"* hoặc *"làm UX theo giao diện đang có"*. Claude chạy:

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/ux/scripts/ui_inventory.py" --json bmad-output/ux-inventory.json
```

Script tự tìm các app frontend (thư mục có `package.json` dùng React / Next / Vue / Svelte / Angular), rồi đọc ra:

| Phần | Nội dung |
|---|---|
| Công nghệ | framework và phiên bản, Tailwind (file config hoặc `@theme`), CSS Module, thư viện UI |
| Token | các biến màu, font, bo góc… kèm `file:dòng` |
| Thang dùng thực tế | cỡ chữ, khoảng cách, bo góc dùng nhiều nhất, kèm số lần |
| Lệch | mã màu viết cứng thay vì token, kèm số lần dùng |
| Component | component dùng nhiều nhất, số lần dùng, kèm props |
| Mẫu giao diện | bảng, form, modal, drawer, phân trang, trạng thái rỗng / đang tải / lỗi, kèm file ví dụ |
| Trang | danh sách route |
| Ảnh chụp | ảnh Playwright có sẵn, để Claude xem bố cục |

Script bỏ qua test, e2e, script và `node_modules`. Nó không build, không cài gì, không mở trình duyệt.

### 2. Claude xem ảnh và viết `current-ui.md`

- Xem 3–6 ảnh chụp tiêu biểu (danh sách, chi tiết, form, modal, trạng thái rỗng / lỗi) và mã nguồn các component dùng nhiều nhất.
- Viết `bmad-output/current-ui.md` gồm:
  - **token chuẩn**;
  - **component chuẩn** và khi nào dùng;
  - **kiểu màn hình**, mỗi kiểu có một trang mẫu;
  - **giọng văn** của nhãn và thông báo;
  - **chỗ lệch**.
- Mọi ý đều có nguồn. Chỗ lệch **chỉ ghi nhận**: dọn giao diện cũ là quyết định riêng của bạn (CQ), không gộp vào story tính năng.
- Có ít hơn 3 ảnh chụp thì Claude hỏi bạn xin ảnh, hoặc lên một việc nhỏ cho công cụ dev chụp các trang mẫu bằng Playwright có sẵn.

### 3. Phần mới kế thừa

- `DESIGN.md` / `EXPERIENCE.md` chỉ dùng token và component đã có. Mỗi màn hình mới ghi rõ nó giống trang mẫu nào.
- Cần token hoặc component **mới** thì phải có lý do và một CQ để bạn chốt.
- Story giao diện:
  - Dev Notes trích dẫn `current-ui.md`;
  - có AC kiểu *"dùng component panel bên và phân trang chuẩn, bố cục như trang chi tiết mẫu"*;
  - Testing lên kế hoạch so ảnh chụp với trang mẫu (công cụ dev chạy).
- Validate kiểm tra màn hình mới không dùng gì ngoài danh mục, trừ khi có CQ đã chốt.

`bmad:help` tự nhắc chạy Adopt khi dự án có frontend mà chưa có `current-ui.md`.

---

## 7f. Thiết kế giao diện: luồng nghiệp vụ, tham khảo, UX board (`bmad:ux`)

Giao diện vẽ xấu thì app làm theo cũng xấu, vì công cụ dev dựng đúng cái nó thấy. Vì vậy `bmad:ux` **tìm hiểu trước, vẽ sau, tự nhìn lại, rồi mới đưa duyệt**. Kết quả là một **UX board**: một trang HTML trình bày theo luồng nghiệp vụ, mở bằng trình duyệt là xem được.

**Thẻ 1, bạn đang có gì** (chọn nhiều được)

| Nguồn | Cách dùng |
|---|---|
| Giao diện đã có trong code | Chạy Adopt (mục 7e); màn mới bám theo giao diện hiện tại |
| Link Figma | Đọc bằng công cụ Figma: khung, biến màu, chữ |
| Ảnh chụp, mockup | Bạn lưu ảnh vào `bmad-output/design-sources/`; board đặt ảnh cạnh màn vẽ lại để so |
| Trang web tham khảo | `ux_board.py capture <url> --name DS-2` lưu thành ảnh (lệnh này hỏi trước) |
| Tài liệu nghiệp vụ (quy trình, biểu mẫu, quy định) | Đọc để biết người dùng làm gì, nhìn gì trước, ai duyệt |
| Chưa có gì | Tạo từ đầu, dựa trên tham khảo |

Với mỗi nguồn, bạn chọn **Theo đúng** (thiết kế đã duyệt hoặc giao diện phải giữ: màn hình vẽ lại cho giống) hay **Chỉ tham khảo** (học phong cách và cách làm, không chép).

**Thẻ 2, làm tới đâu**

| Mức | Ra gì | Khi nào |
|---|---|---|
| **Sketch** | UX board với các luồng chính, màn chính ở trạng thái Default / Empty / Error, màu trung tính + câu hỏi làm / không làm | Chưa chắc có làm không, cần nhìn thử để quyết |
| **Full** | Thêm 2–3 hướng thiết kế để chọn, token, đủ mọi trạng thái, `DESIGN.md` | Đã quyết làm, sắp tạo story |

**Thẻ 3, ai vẽ (chọn model)**

Phần vẽ (hướng thiết kế, màn hình, board) giao cho subagent `ux-designer`. Phần hỏi đáp với bạn vẫn ở phiên chính, nên phiên không đổi model và không mất cache. Trước khi vẽ, plugin hiện danh sách model, model gợi ý đứng đầu:

| Model | Hợp với | Gợi ý |
|---|---|---|
| **Opus** | Tạo mới, mở rộng Sketch → Full, hướng thiết kế mới, luồng mới, sửa hơn 3 màn | **Recommended** |
| **Sonnet** | Sửa nhỏ tối đa 3 màn, không đổi hướng hay token (chữ, một trạng thái, màu) | Recommended khi sửa nhỏ |
| **Fable** | Muốn đẹp nhất, chấp nhận tốn và chậm hơn | Chỉ khi bạn chọn |

Haiku không có trong danh sách. Cổng duyệt vẫn do `readiness-auditor` (opus) chấm ở context riêng, nên agent vẽ không tự chấm bài mình. Đặt `help.ux_design_model: opus | sonnet | fable` để khỏi hỏi; ban đêm (`bmad:night`) để `ask` thì dùng opus.

**Các bước**

1. **Luồng nghiệp vụ, dữ liệu nền trước.** Lấy luồng từ `journeys.md` (và `system-setup.md` với code có sẵn), chia theo giai đoạn của một ngày làm việc, ví dụ Chuẩn bị dữ liệu nền → Mở ngày → Bán hàng → Cuối ngày. Mỗi luồng chính ghi rõ **cần gì có trước** và luồng nào tạo ra nó. Thứ cần mà do giai đoạn sau tạo, hoặc không ai tạo, là lỗi.
2. **Đọc mọi nguồn** của thẻ 1.
3. **Tham khảo 3–5 sản phẩm hoặc mẫu ngành** làm cùng việc: lấy gì, tránh gì, dùng cho màn nào. Học cách làm, không chép giao diện hay thương hiệu của ai.
4. **Chấm giao diện hiện tại** (nếu có) theo heuristic, có mức độ nặng nhẹ.
5. **Hồ sơ phong cách**: tính cách, màu, chữ, độ dày đặc, bố cục. Tất cả ghi vào `ux-research.md`.
6. **Hướng thiết kế** (Full): 2–3 hướng khác hẳn nhau, vẽ trên màn quan trọng nhất; bạn chọn một, ghi thành D-ID.
7. **Token và `DESIGN.md`** (Full).
8. **Màn hình** (do `ux-designer` vẽ, model của thẻ 3): mỗi màn một file trong `bmad-output/ux/screens/`, dựng từ bộ kit chung (khung app, bảng, form, hộp thoại, icon), chữ thật, dữ liệu mẫu thật, đủ các trạng thái luồng đi qua. Ô nhập liệu là ô nhập thật, không phải chữ tĩnh.
9. **Board**: `ux_board.py check` (bắt lỗi luồng, màn, trạng thái, độ tương phản, `DESIGN.md` lệch board), `shots` chụp ảnh mọi màn và mọi trang của board. `ux-designer` **tự xem ảnh** và sửa chỗ xấu (tối đa 3 vòng), rồi phiên chính xem lại; chỗ còn chưa ổn gửi lại cho `ux-designer`.
10. **Cổng duyệt**: một agent opus xem ảnh và chấm 9 mục: đúng nghiệp vụ, luồng hợp lý, giống nguồn, đẹp, nhất quán, đủ trạng thái, truy cập được, trình bày, có tham khảo.
11. **Quyết**: Sketch thì thẻ **Go / Go kèm chỉnh sửa / No-go**; Full thì bạn duyệt board. Ghi thành D-ID. Chưa Go thì plugin không gợi ý chia story.

**UX board trình bày thế nào** (`bmad-output/ux/ux-board.html`)

- **Tổng quan**: bản đồ nghiệp vụ (các giai đoạn từ trái sang phải, phần chuẩn bị (dữ liệu nền, mở ngày) tô màu riêng, mỗi luồng một thẻ có ảnh màn đầu), bảng "mỗi luồng cần gì có trước", các nguồn thiết kế.
- **Mỗi luồng một trang storyboard**: từng bước là một cột (màn hình, người dùng làm gì, hệ thống hiện gì); nhánh lỗi, rỗng, cần duyệt treo ngay dưới bước của nó.
- **Mỗi màn một trang**: tab trạng thái, ảnh nguồn đặt cạnh để so, màn này dùng ở bước nào.
- **Hướng thiết kế**, **Hệ thống giao diện** (token, cặp màu kèm độ tương phản, chữ, khoảng cách, component), **Kiểm tra** (lỗi, cảnh báo, câu hỏi còn mở, kết quả duyệt).

Dự án lớn có thể vẽ từng lát cắt: các hành trình chưa vẽ ghi vào `outOfScope` trong `board.json` kèm lý do, board hiện danh sách "Ngoài phạm vi board này" và `check` không cảnh báo nữa.

Mở board: nhấp đúp `ux-board.html`, hoặc trong VS Code chuột phải → Reveal in Finder rồi mở bằng trình duyệt. Muốn gửi cho người khác: `ux_board.py render --embed` gói thành một file. Xem ví dụ mẫu: `ux_board.py render --sample`.

**Sau khi duyệt**

- Story giao diện trích màn hình trên board (`ux/board.json#S-05`, trạng thái `cart`), có tiêu chí "giống màn S-05 trên UX board" và kế hoạch so ảnh với `ux/shots/S-05--cart.png` (công cụ dev chạy).
- App dựng bằng component và token của dự án, **không dán HTML prototype vào code**.
- Sửa board sau khi duyệt thì kết quả duyệt thành "cũ"; `bmad:readiness-check` báo story giao diện dựa trên board chưa duyệt hoặc đã cũ.
- Cấu hình: `help.ux_depth: ask | sketch | full`, `help.ux_references: web | user | off` (tham khảo trên web, chỉ nguồn của bạn, hoặc tắt), `help.ux_design_model: ask | opus | sonnet | fable` (ai vẽ).

## 7g. Phân tích source và tái cấu trúc (`bmad:refactor`)

Code lớn dần sẽ có file nghìn dòng, module gì cũng chứa, import vòng tròn, cùng một đoạn code copy ở nhiều nơi, và vài file mà story nào cũng phải sửa nên không chạy song song được. `bmad:refactor` đọc source (chỉ đọc), tìm những chỗ cấu trúc đang tốn công nhất, cùng bạn chốt cấu trúc đích, rồi lập kế hoạch chuyển sang đó thành các story **không đổi hành vi**, xếp sao cho chính việc refactor cũng chạy song song được.

Plugin chỉ lập kế hoạch: không sửa, không di chuyển, không đổi tên file code, không chạy test. Công cụ dev (ví dụ `dev-runner`) làm phần code.

### Khi nào chạy

- Code khó sửa: đổi một chỗ phải sửa cả chục file, bug cũ cứ quay lại.
- `bmad:parallel-plan` báo có file mà nhiều story cùng phải sửa (hotspot) và một story nhỏ không gỡ được.
- Trước một epic rơi vào vùng code rối: dùng **Prep**, chỉ refactor đúng phần epic đó cần.
- Dự án có sẵn: chạy `bmad:document-project` trước.

Nói: **"tái cấu trúc code"**, **"chia lại module"**, **"tách file này"**, **"phụ thuộc vòng"**, hoặc `/bmad:refactor`.

### Năm chế độ

| Chế độ | Làm gì |
|--------|--------|
| Scan | Quét source, đọc lại từng chỗ nghi vấn, ghi các phát hiện RF-NN có mức bằng chứng |
| Target | Đưa 2–3 phương án cấu trúc đích để bạn chọn, rồi lập Move map và các story |
| Prep | Chỉ các refactor mà epic sắp làm cần, thành story nền ở wave 1 của chính epic đó |
| Verify | Quét lại sau khi xong và đối chiếu báo cáo trước–sau của công cụ dev |
| Validate | Soát kế hoạch bằng `readiness-auditor` (opus) |

### Scan tìm gì

```bash
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "${CLAUDE_PLUGIN_ROOT}/skills/refactor/scripts/refactor_check.py" scan --json bmad-output/refactor/scan.json
```

| Mã | Dấu hiệu |
|----|----------|
| R1 | File quá dài (`refactor.file_lines`, mặc định 500 dòng code) |
| R2 | Hàm quá dài (`refactor.function_lines`, mặc định 80) |
| R3 | File "ôm hết": quá nhiều định nghĩa, hoặc vừa bị nhiều nơi import vừa import nhiều nơi |
| R4 | Import vòng tròn: giữa file, giữa module, giữa các addon Odoo (`depends`) |
| R5 | Cùng một đoạn code ở nhiều nơi |
| R6 | Import sai tầng theo bảng Layer rules trong kế hoạch |
| R7 | Điểm nóng: file lớn hoặc rối mà lại bị sửa nhiều nhất (theo `git log`) |
| R8 | Hai file ở hai module khác nhau mà lần nào cũng bị sửa cùng nhau |
| R9 | File đặt sai chỗ: phần lớn quan hệ import của nó nằm ở module khác |
| R10 | File nằm trong Owned Scope của nhiều story (từ `hotspot-check.py`) |
| R11 | Addon Odoo import addon khác mà không khai báo trong `depends` |

Import được phân tích đầy đủ cho Python (kể cả `odoo.addons.*`), JS/TS (kể cả `tsconfig` paths của từng app), Go (theo `go.mod`) và Dart/Flutter (theo `pubspec.yaml`). Các ngôn ngữ khác có R1, R2, R5, R7, R8. Với monorepo, mỗi thư mục có manifest riêng (`package.json`, `go.mod`, `pubspec.yaml`…) là một app, và module được đặt tên bên trong từng app. File test (kể cả `smoke/`, `e2e/`, `*.spec.*`) không bị tính là code cần refactor, nhưng được dùng để biết module nào đã có test. Kết quả quét chỉ là ứng viên: Claude mở từng file để xác nhận, bỏ những chỗ báo nhầm (code sinh tự động, file lớn theo quy ước framework, vòng import chỉ do type hint) và ghi rõ lý do.

### Cấu trúc đích và Move map

Khi cách chia không hiển nhiên, Claude đưa 2–3 phương án (theo tầng, theo tính năng, ports and adapters, modular monolith, hoặc đơn vị của framework như addon Odoo), mỗi phương án có ưu nhược điểm, chi phí chuyển và các RF nó giải quyết, kèm phương án Claude đề xuất. **Bạn chọn** (một D-ID). Kế hoạch có ba bảng mà script đọc được:

- **Layer rules**: tầng nào được import tầng nào. Scan dùng bảng này để đếm R6.
- **Move map**: file hoặc hàm nào chuyển từ đâu sang đâu, và có giữ shim ở đường dẫn cũ không.
- **Approved API changes**: tên public hay interface nào được đổi có chủ đích. Thứ gì không nằm trong hai bảng cuối thì không được đổi.

### Story theo kiểu expand → migrate → contract

| Wave | Story | Ý nghĩa |
|------|-------|---------|
| 1 | Baseline + lưới an toàn | Viết test ghi lại hành vi hiện tại cho phần chưa có test, ghi `baseline.json` |
| 2 | Expand | Tạo module mới; đường dẫn cũ thành shim re-export, nên code đang gọi vẫn chạy |
| 3 | Migrate | Đổi chỗ gọi sang đường dẫn mới, mỗi story một vùng, không đụng file của nhau, chạy song song |
| Cuối | Contract | Xóa shim, thêm luật chặn import sai tầng vào CI (import-linter, dependency-cruiser, ArchUnit…) |

Mỗi story refactor có các AC khóa: test đã pass ở baseline vẫn pass, kết quả ghi lại không đổi, interface không đổi (trừ Approved API changes), không thêm vòng import hay vi phạm tầng. Story refactor không được kèm tính năng hay sửa bug: gặp bug thì ghi lại và mở `bmad:investigate`. Đợt refactor chạy trên nhánh riêng `integration/refactor-<ngày>`, không trộn với wave tính năng.

### Đối chiếu kết quả (Verify)

Khi nhánh integration đã được checkout:

```bash
P="${CLAUDE_PLUGIN_ROOT}/skills/refactor/scripts/refactor_check.py"
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "$P" scan --json bmad-output/refactor/scan-after.json
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "$P" diff bmad-output/refactor/scan.json bmad-output/refactor/scan-after.json --plan bmad-output/refactor/refactor-plan.md
bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" "$P" compare bmad-output/refactor/baseline.json bmad-output/refactor/after.json --plan bmad-output/refactor/refactor-plan.md
```

`diff` kiểm cấu trúc: RF đã xử lý, không có vòng import hay vi phạm tầng mới, không mất tên public nào ngoài Move map / Approved API changes. `compare` kiểm hành vi từ báo cáo của công cụ dev. Cả hai PASS thì đợt refactor mới được mở PR cuối.

### Quyết định

Bạn quyết: cấu trúc đích, mọi thay đổi API, chuyển mà không có shim, xóa code tưởng là không dùng, refactor vùng code cũ, tạm dừng tính năng trên các file đang refactor. Việc nhỏ (tách hàm trong một file, gộp hàm giống hệt trong một module, chuyển file đặt sai chỗ có shim) thì Claude tự chốt tạm được với `cq.preflight: auto`.

### Chạy đêm

Scan, Prep, Verify chạy đêm được. Những quyết định ở mục trên được để lại thành CQ cho buổi sáng, story luôn ở `backlog`.

### Cấu hình (`bmad-output/config.yaml`)

```yaml
refactor:
  paths: []              # để trống = cả repo
  exclude: []
  module_depth: 0        # 0 = tự nhận module; N = N thư mục đầu
  file_lines: 500        # R1
  function_lines: 80     # R2
  top_level_defs: 30     # R3
  fan: 10                # R3
  dup_lines: 8           # R5
  churn_months: 6        # R7, R8
  cochange_min: 5        # R8
  legacy: false          # dự án có sẵn: refactor vùng code cũ chỉ khi bật và đã chốt CQ
```

Ở chế độ `publish: export` hoặc `publish.mention_bmad: false`, mã RF/CQ/D và chữ BMAD không được lọt vào code, comment của shim, tên nhánh hay commit message.

---

## 8. Xử lý tình huống thường gặp

| Tình huống | Skill |
|------------|-------|
| Yêu cầu hoặc phạm vi thay đổi giữa chừng | `bmad:correct-course` (chỉ lập lại kế hoạch) |
| Gặp lỗi, chưa rõ nguyên nhân | `bmad:investigate` (ghi bằng chứng, tạo story sửa lỗi, không sửa code) |
| Migration hoặc test dồn lại, dư thừa sau nhiều sprint | `bmad:consolidate` (xem mục 7b) |
| Có ghi chú lộn xộn cần cô đọng | `bmad:spec` |
| Muốn thử thách ý tưởng trước khi làm | `bmad:prfaq` |
| Muốn tạo skill lập kế hoạch riêng | `bmad:builder` |
| Muốn đổi track | `bmad:init` ở chế độ Update: sửa `config.yaml` và ghi lý do vào `decision-log.md` |
| Truy vết báo `uncovered FR-007` | `bmad:epics-and-stories`: thêm hoặc mở rộng story cho FR đó, hoặc đánh dấu FR là WON'T trong PRD |
| Soát dừng với "round cap reached" | Bình thường: đã soát đủ số lần. Sửa tay hoặc chấp nhận; cần soát mới thì nói *"soát lại từ đầu"* |
| Muốn chạy qua đêm | [Chạy qua đêm](chay-dem.md) |

---

## 9. Plugin `bmad-cq-gate`

Plugin này đưa quy tắc CQ sang giai đoạn code.

- Khi mở phiên: liệt kê CQ Open đang chặn story hiện tại.
- Khi bạn yêu cầu code ("làm story 2.1", "code tiếp", "implement 2.1"): Claude phải cùng bạn chốt CQ **trước**.
- Khi còn CQ Open gây chặn: việc sửa code qua công cụ Edit/Write bị từ chối. File kế hoạch (`bmad-output/`, `docs/`, `.claude/`, `*.md`) vẫn sửa được.

Story hiện tại là story có trạng thái `in-progress` hoặc `review`.

Cột **Affected stories** trong bảng tổng quan của `cq-log.md` quyết định phạm vi chặn:

| Giá trị | Phạm vi |
|---------|---------|
| `2.1, 2.3` | Chỉ các story đó |
| để trống, `all`, `global` | Mọi story |
| `none` | Không chặn story nào (trừ chế độ `strict`) |

| Muốn | Cách làm |
|------|----------|
| Chặn khi có bất kỳ CQ Open nào | `cq.gate_mode: strict` trong `config.yaml`, hoặc biến môi trường `CQ_GATE_MODE=strict` |
| Tắt cho một dự án | Tạo file `.claude/cq-gate.off`, hoặc đặt `CQ_GATE=off` |

---

## 10. Plugin `pixi-env`

Chỉ có tác dụng trong dự án có cấu hình pixi.

- Chặn `pip`, `uv`, `poetry`, `pipx`, `conda`, `nvm`, `pyenv`, `npm/pnpm/yarn -g`, việc cài python hay node ở cấp hệ điều hành, và lệnh `python`/`node`/`npm`/`npx`/`pytest` chạy ngoài `pixi run`.
- Cách đúng: `pixi add <gói>` để thêm thư viện, `pixi run <lệnh>` để chạy.
- Skill `pixi-env` hỗ trợ tạo mới, chuyển đổi từ `requirements.txt`, poetry, uv hoặc nvm, và cấu hình CI.

| Muốn | Cách làm |
|------|----------|
| Tắt cho một dự án | Tạo file `.claude/pixi-guard.off`, hoặc đặt `PIXI_GUARD=off` |
| Cho chạy runtime trực tiếp nhưng vẫn chặn lệnh cài đặt | `PIXI_GUARD_BARE=allow` |

**Dùng cùng plugin `bmad`:** không cần cài gì thêm. Dự án đã có `pixi.toml` (hoặc `[tool.pixi]` trong `pyproject.toml`) thì các script Python của `bmad` tự chạy qua `scripts/py.sh`, theo thứ tự:

1. Biến `BMAD_PYTHON`, nếu bạn đặt.
2. Python có sẵn trong môi trường pixi của dự án (`.pixi/envs/default`). Script dùng thẳng interpreter này nên không kích hoạt `pixi install` và không sửa `pixi.lock`.
3. `python3` của hệ thống (≥ 3.8), khi môi trường pixi không có python.
4. Không có python nào thì script dừng và báo cài bằng pixi trong dự án: `pixi add python`.

**Cần cài thêm gì thì cài bằng pixi trong dự án.** Ở dự án có `pixi.toml`, đầu mỗi phiên plugin `bmad` nhắc Claude rằng mọi thứ cần cài (runtime, thư viện, CLI) đều phải nói và lập kế hoạch dưới dạng `pixi add <gói>` trong dự án (`--pypi` chỉ khi conda-forge không có), còn lệnh chạy thì dùng `pixi run …`. Claude không được đề xuất `pip`, `uv`, `npm -g`, `brew`, `apt` hay cài riêng. Story (subagent `story-author`) và kế hoạch triển khai (`bmad:devops`) cũng theo quy tắc này.

Vì lệnh được gọi dạng `bash …/py.sh …`, hook `pixi-env` không chặn. Khi có cả `pixi-env`, đầu mỗi phiên Claude được báo dự án dùng pixi kèm danh sách `[tasks]`, nên kiến trúc và story sẽ ghi lệnh chạy dạng `pixi run <task>`. Trong chế độ chạy đêm, mọi lệnh `pixi` đều bị chặn.

---

## 11. Khắc phục sự cố

| Hiện tượng | Cách xử lý |
|------------|------------|
| Cài xong không thấy skill | `/reload-plugins`, nếu chưa được thì khởi động lại Claude Code (VS Code: mở tab Claude mới, hoặc *Developer: Reload Window*) |
| Dùng VS Code mà lệnh Bash nào cũng bị hỏi quyền | Extension bỏ qua `defaultMode` của dự án. Chọn *Auto* hoặc *Edit automatically* ở nút chế độ dưới ô chat (mục 1, "CLI hay extension VS Code") |
| Claude không tự chọn skill | Gọi đích danh `/bmad:<skill>` |
| Báo thiếu `project-context.md` | Chạy `bmad:init` |
| `bmad:init` báo `STOP` | Thư mục đích có file không do BMAD tạo. Chọn thư mục khác. Chỉ dùng `--adopt` khi bạn chắc những file đó được phép dùng làm workspace |
| `bmad:help` vẫn đề xuất `bmad:ux` | Đã sửa từ 0.22.0: chỉ gợi ý trước architecture, nhận ra `DESIGN.md` / `EXPERIENCE.md`. Dự án không có giao diện thì đặt `help.skip_ux: true` |
| Không thấy dòng `BMAD next:` sau mỗi lượt | Cập nhật lên 0.22.0, kiểm tra `help.nudge` không phải `off` |
| Dòng `BMAD next:` hiện quá nhiều | Đặt `help.nudge: on-change` |
| `bmad:dev-handoff` không tạo file | Cần ít nhất một story có `**Status:** ready-for-dev` |
| Story không được xếp vào đợt nào | Kiểm tra mục Owned File/Module Scope, không được để trống |
| Sửa code bị `bmad-cq-gate` chặn | Chốt CQ Open liên quan (mục 6) |
| Lệnh bị `pixi-env` chặn | Viết lại bằng `pixi run` hoặc `pixi add` |
| Script của `bmad` bị chặn vì gọi `python3` trực tiếp | Cập nhật lên 0.18.1. Từ bản này mọi script chạy qua `bash "${CLAUDE_PLUGIN_ROOT}/scripts/py.sh" …` |
| Báo `bmad: no Python found` | Thêm python vào dự án bằng `pixi add python`, hoặc đặt `BMAD_PYTHON=<đường dẫn python>` |

Cập nhật plugin:

```text
/plugin marketplace update bmad-method-harness
/plugin update bmad@bmad-method-harness
/reload-plugins
```

Trên VS Code: gõ `/plugins`, ở tab *Marketplaces* cập nhật `bmad-method-harness`, rồi ở tab *Plugins* cập nhật `bmad`. Sau đó mở tab Claude mới để dùng bản mới.

**Chuyển từ bản cũ (trước 0.18.0):** plugin đã đổi tên từ `bmad-planning-orchestrator` thành `bmad`, nên lệnh giờ ngắn hơn, ví dụ `/bmad:prd`, `/bmad:help`, `/bmad:cq`, thay cho `/bmad-planning-orchestrator:bmad-prd`. Lệnh `update` không tự chuyển được, cần gỡ bản cũ rồi cài lại:

```text
/plugin uninstall bmad-planning-orchestrator@bmad-method-harness
/plugin marketplace update bmad-method-harness
/plugin install bmad@bmad-method-harness
/reload-plugins
```

Thư mục `bmad-output/` và mọi tài liệu kế hoạch giữ nguyên, không cần sửa gì.

---

## Ghi nhận bản quyền

**BMAD Method™** do **[BMAD Code Organization](https://github.com/bmad-code-org/BMAD-METHOD)** tạo ra và duy trì. Đây là bản tích hợp độc lập cho Claude Code, không phải sản phẩm chính thức của BMAD. Mọi công lao về phương pháp thuộc về BMAD Code Organization.
