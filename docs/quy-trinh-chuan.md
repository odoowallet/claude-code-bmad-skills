---
layout: default
title: "Quy trình chuẩn"
description: "Quy trình chuẩn cho cả nhóm, trên Claude Code (CLI, VS Code), Antigravity và GitHub Copilot: cài đặt, thiết lập dự án, lập kế hoạch bằng bmad, chạy dev bằng dev-runner, mở PR, kiểm soát chi phí."
keywords: "BMAD, dev-runner, quy trình, Claude Code, VS Code, Antigravity, GitHub Copilot"
---

# Quy trình chuẩn: lập kế hoạch → chạy dev → PR

> Bản trực quan, có hai ví dụ đi từng bước (app sổ thu chi; phần mềm tiệm cầm đồ dùng Next.js + Tauri + sidecar): mở [quy-trinh-chuan.html](quy-trinh-chuan.html) trên trình duyệt.

Tài liệu này dành cho mọi người trong nhóm, kể cả người mới. Làm đúng các bước dưới đây là đủ dùng hằng ngày. Mỗi vai trò (PO/BA, Tech lead, UX, Dev, QA, DevOps, Bảo mật) làm phần nào: xem [Hướng dẫn theo vai trò](huong-dan-theo-vai-tro.md). Bản ngắn: [Hướng dẫn sử dụng](huong-dan-su-dung.md). Cần chi tiết từng lệnh: [Tra cứu chi tiết](tra-cuu-chi-tiet.md).

Có hai plugin chính, mỗi cái một việc:

| Plugin | Làm gì | Không làm gì |
|---|---|---|
| **`bmad`** | Lập kế hoạch: yêu cầu, hành trình, kiến trúc, giao diện, chia story, xếp wave, bàn giao | Không viết code, không chạy test |
| **`dev-runner`** | Chạy dev theo bàn giao: code từng story, review, merge vào nhánh tích hợp, test, sửa lỗi, mở PR | Push và mở PR chỉ sau **một lần OK** của bạn; không force push, không deploy; tự merge PR chỉ khi bật `auto_merge` |

Người trong nhóm chỉ làm ba việc: **chốt quyết định**, **duyệt kế hoạch một lần**, **OK cho push / mở PR và merge PR cuối**.

---

## 1. Chọn nơi dùng và cài đặt (mỗi máy, một lần)

Cùng một bộ plugin chạy trên bốn nơi. Quy trình giống nhau, chỉ khác cách cài, tên lệnh và cách chọn quyền.

| | Claude Code — VS Code | Claude Code — Terminal (CLI) | Google Antigravity | GitHub Copilot trong VS Code |
|---|---|---|---|---|
| **Cài** | `/plugins` → *Marketplaces* → thêm `odoowallet/claude-code-bmad-skills` → *Plugins* → cài `bmad`, `dev-runner` (**Install for you**) | `/plugin marketplace add odoowallet/claude-code-bmad-skills` → `/plugin install bmad@bmad-method-harness` → `/plugin install dev-runner@bmad-method-harness` | `git clone --branch antigravity --single-branch https://github.com/odoowallet/claude-code-bmad-skills.git bmad-antigravity` → `cd bmad-antigravity` → `./install.sh` → mở lại Antigravity | `settings.json`: `"chat.plugins.enabled": true`, `"chat.plugins.marketplaces": ["odoowallet/claude-code-bmad-skills#copilot"]` → *Chat: Open Customizations → Plugins* → cài `bmad`, `dev-runner` |
| **Cập nhật** | *Marketplaces* → cập nhật **trước**, rồi *Plugins* → cập nhật từng plugin → mở tab mới | `/plugin marketplace update bmad-method-harness` → `/plugin update <plugin>@bmad-method-harness` | `git pull` → `./install.sh` | cập nhật trong *Plugins* (hoặc `git pull` → `./install.sh` nếu cài bằng clone) |
| **Tên lệnh** | `/bmad:prd`, `/dev-runner:run` | `/bmad:prd`, `/dev-runner:run` | `/bmad-prd`, `/dev-runner-run` | `/bmad:prd`, `/dev-runner:run` |
| **Quyền khi chạy dev** | nút chế độ dưới ô chat → **Auto** | `claude --permission-mode auto` hoặc Shift+Tab | preset trong ô nhập → **Auto** | Copilot Chat ở chế độ **Agent**; tự duyệt lệnh terminal bằng `chat.tools.terminal.autoApprove` nếu muốn |
| **Model** | lập kế hoạch và code: sonnet · mọi review: opus | như bên trái | theo tài khoản: `bmad dev-handoff` dò và gợi ý. Mặc định code **Gemini 4 Hydrogen**, review **Gemini 4 Carbon** | theo tài khoản: `bmad dev-handoff` dò và gợi ý. Mặc định code **Claude Sonnet 5.6**, review **Claude Opus 5.6**; tài khoản chỉ có Auto thì mọi agent chạy bằng Auto |
| **Khác biệt** | — | — | không có hook PreCompact và cảnh báo context của dev-runner; dev-runner tự tạo worktree cho developer | như Antigravity; custom agent nằm trong `com.github.copilot/agents/` |

Tùy chọn trên mọi nơi: `bmad-cq-gate` (bắt chốt câu hỏi mở trước khi sửa code), `pixi-env` (dự án dùng pixi).

**Kiểm tra:** mở tab / cuộc trò chuyện mới, gõ `/bmad` và `/dev-runner`. Phải thấy danh sách lệnh của cả hai.

> Trong tài liệu này lệnh viết theo kiểu Claude Code (`bmad:prd`). Copilot dùng y hệt. Chỉ Antigravity đổi dấu `:` thành `-` (`bmad-prd`), vì nó không có tên plugin đứng trước skill. Gõ không có dấu gạch chéo, ví dụ `bmad prd`, thì nơi nào cũng hiểu. Mọi script và hook chạy giống nhau ở cả bốn nơi, kể cả Windows (qua Git Bash).

## 2. Thiết lập dự án (mỗi dự án, một lần)

1. Mở dự án ở **thư mục gốc**, gõ **`bmad:init`** và chọn track:

   | Track | Khi nào |
   |---|---|
   | **Quick Flow** | Tính năng nhỏ, khoảng 1–15 story |
   | **BMad Method** | Sản phẩm hoặc tính năng lớn |
   | **Enterprise** | Có yêu cầu bảo mật, tuân thủ, triển khai nhiều môi trường |

   Dự án đã có code: chạy thêm `bmad:document-project` để plugin hiểu code hiện có (xem [mục 6](#6-dự-án-đã-có-code-xem-flow-chính-chạy-từng-bước-có-video)).

2. Mở `bmad-output/config.yaml`, chốt các mục sau **một lần cho cả nhóm**:

   ```yaml
   publish:
     mention_bmad: false          # code, commit, PR không nhắc tới công cụ lập kế hoạch
   stories:
     ac_style: gwt                # gwt = Given / When / Then với số liệu thật (mặc định)
                                  # ears = "WHEN … shall …" cho phần API / backend nhiều
   audit:
     max_rounds: 2                # tối đa 2 lần soát cho một tài liệu mỗi ngày (xem mục 5)
   testing:
     e2e:
       scope: affected            # chỉ E2E bị ảnh hưởng
       when: end-of-epic          # chạy một lần khi hết epic
   security:
     level: standard              # strict = mọi story đều soát bảo mật kỹ (fintech, y tế…)
     dep_check: auto              # tự chọn công cụ kiểm tra thư viện; thiếu thì chỉ liệt kê, không tự cài
   dev_runner:
     allow_all: true              # chạy không hỏi quyền, trừ "sàn an toàn"; mọi lệnh được ghi log
     log: true
     fix_attempts: 1              # mỗi lỗi được sửa tự động tối đa 1 lần, sau đó gác lại cho người
     test_focused: "pixi run test {paths}"   # lệnh test của dự án; để trống thì được hỏi lúc duyệt
     test_full: "pixi run test"
     test_failed: "pixi run test {targets}"  # chỉ chạy lại test lỗi sau khi sửa
     test_env: "TEST_DB=app_test_{run}"      # mỗi epic một database test riêng
   ```

   **Mỗi lượt chạy chỉ làm một epic.** Nhiều epic có thể chạy song song ở các tab hoặc thư mục khác nhau; mỗi lượt chỉ đụng story, nhánh tích hợp, worktree và dữ liệu test của epic mình. Đặt `test_env` có `{run}` để test của hai epic không giẫm lên nhau.

   Muốn bật `allow_all` một lần cho mọi dự án trên máy (Claude Code): tạo `~/.claude/dev-runner.yaml` gồm `allow_all: true` và `log: true`. Dự án nào cần tắt thì ghi `allow_all: false` trong config của dự án đó.

3. Đặt chế độ quyền mặc định: VS Code (Claude Code) → Settings → `claudeCode.initialPermissionMode` = *acceptEdits*; CLI → `claude --permission-mode auto` khi chạy dev; Antigravity / Copilot → xem bảng ở mục 1.

## 3. Mỗi epic: hai tab, bảy bước

Luôn dùng **hai tab (cuộc trò chuyện) riêng**: tab lập kế hoạch dùng `bmad`, tab dev dùng `dev-runner`. Không trộn việc của hai tab.

### Tab lập kế hoạch

Không nhớ bước nào thì gõ **`bmad:next`**: nó chỉ đúng một bước kế tiếp, nói vì sao, hỏi bạn có chạy không.

| # | Bước | Lệnh | Ai quyết |
|---|---|---|---|
| 1 | Yêu cầu | `bmad:prd` (Quick Flow: `bmad:tech-spec`). Mỗi yêu cầu có mã `FR-001`, `NFR-001` và mức MoSCoW. Mục **Invariants** ghi các luật không bao giờ được phá (`INV-1 — một booking đã xác nhận không bao giờ bị ghi đè`), hoặc ghi "none" | PO / lead chốt |
| 2 | **Hành trình người dùng** | `bmad:journeys`: 3–7 hành trình chính, có người dùng cụ thể, **dữ liệu thật** (tên, giá, số lượng), từng bước "làm gì → thấy gì → màn hình nào". Bảng **Cần có trước** (người & quyền, danh mục, trạng thái…) lấy từ điều kiện trong code / tài liệu; việc người làm qua màn hình gom thành **hành trình nền** J-00 | PO / lead **duyệt bằng lời**: đây là kịch bản nghiệm thu |
| 3 | Kiến trúc | `bmad:architecture` (Enterprise: thêm `bmad:devops`, `bmad:threat-model`). Có mục **Demo & test data**. Luật kỹ thuật phải đúng ở mọi nơi ("mọi thời gian lưu UTC") được đánh mã `INV-N` tiếp theo | lead chốt |
| 3b | **Giao diện** (khi có giao diện) | `bmad:ux` hỏi bạn có nguồn gì (code · Figma · ảnh · web · tài liệu nghiệp vụ; mỗi nguồn "theo đúng" hay "chỉ tham khảo") và làm tới đâu (**Sketch** hoặc **Full**: thêm hướng thiết kế + `DESIGN.md`). Tham khảo sản phẩm tương tự trước khi vẽ, rồi ra UX board theo luồng nghiệp vụ (dữ liệu nền trước, luồng chính sau), tự xem ảnh và qua cổng duyệt opus | PO / lead mở `ux/ux-board.html`, đi theo bản đồ nghiệp vụ và từng luồng, chọn Go / Go kèm sửa / No-go. Chưa Go thì chưa chia story |
| 4 | Chia story | `bmad:epics-and-stories`. Mỗi story có phạm vi file (**Owned Scope**), AC **có số liệu thật** (kiểu Given / When / Then, hoặc EARS nếu `ac_style: ears`), mục **Invariants & Boundaries** (luật `INV-N` story phải giữ + hành vi bên cạnh không được đổi), cách test, dòng Journey, E2E, UI affected, Security. Trước khi đặt `ready-for-dev`, plugin chạy **kiểm tra truy vết** (`trace_check.py`): FR nào chưa có story, mã nào không tồn tại, trích dẫn `[Source: …]` nào trỏ tới file không có | lead duyệt |
| 5 | Cổng kiểm tra | `bmad:readiness-check` phải **PASS** mới được code. **FAIL** khi: còn FR chưa có story, story nhạy cảm thiếu AC bảo mật, hành trình `critical` còn bước chưa có story hoặc chưa có E2E | — |
| 6 | Xếp wave + bàn giao | `bmad:parallel-plan`, làm một mạch: chốt phần thiếu, chia wave, bàn giao (ra `handoff-manifest.json` và `dev-run-prompt.md`) | — |

Câu hỏi chưa rõ thì **không đoán**: `bmad:cq` nêu câu hỏi kèm phương án và khuyến nghị, người có quyền chốt (tạm hoặc chính thức).

### Tab dev

| # | Bước | Lệnh |
|---|---|---|
| 7 | Chạy dev | Mở tab mới → chọn chế độ **Auto** (Copilot: **Agent**) → **`dev-runner:run`** → đọc kế hoạch → trả lời **"ok" một lần** |

Sau "ok", `dev-runner` tự làm đến hết:
- mỗi story một worktree, một **developer** (sonnet); xong thì một **reviewer** (opus) kiểm tra theo AC, phạm vi file và **từng invariant** của story;
- review đạt thì merge vào **nhánh tích hợp** trên máy, rồi chạy test vùng xung đột;
- trước mỗi merge: **quét secret** trên diff; story nhạy cảm được soát thêm phần bảo mật;
- **merge xung đột** thì tự gỡ, **test đỏ** thì tự tìm nguyên nhân và sửa, **tối đa `fix_attempts` lần**; quá số lần thì gác lại cho người, các story khác vẫn chạy;
- **chụp bằng chứng giao diện** trước/sau cho mọi màn hình trong `UI affected` (`bmad-output/evidence/`);
- cuối cùng: đồng bộ `main`, chạy E2E và full test một lần, quét secret toàn epic, kiểm tra thư viện mới, soi bug, in **báo cáo**.

### Kết thúc epic (người làm)

Sau báo cáo, `dev-runner` đi tiếp theo `dev_runner.finish`:

| `finish` | Đi tới đâu |
|---|---|
| `report` | Dừng ở báo cáo. Bạn tự push và mở PR. |
| `pr` (mặc định) | Lần duyệt kế hoạch đã gồm push và mở PR, nên chỉ còn **một hộp hỏi quyền** lúc push (lần OK duy nhất). Sau đó tự push nhánh tích hợp (không force) và mở PR kèm mô tả viết sẵn. |
| `merged` | Như `pr`, rồi tự sửa CI đỏ, comment review, conflict, push tiếp tới khi PR được merge. Bạn bấm merge, hoặc bật `auto_merge: true`. |

Mỗi lần dừng, plugin in **một thẻ** cố định:

```
Đã xong:   6/6 story merged; tests pass; PR #45 open
Còn thiếu: story 2.3 parked: cần chốt giá trị mặc định
PR:        PR #45 open · checks 5✓ 1✗ · review: changes requested
Bước tiếp: CI failed (lint): fixer sửa → push
Chọn:      tiếp tục (dev-runner:continue) · dừng ở đây
```

1. Đọc thẻ, trả lời các story bị gác, gõ `dev-runner:continue`.
2. **Tự tay đi thử (bắt buộc, 20–30 phút).** Mở `bmad-output/evidence/tours/index.md`, chạy app bằng lệnh trên thẻ, làm lại từng bước như người dùng và tick. Lỗi so với AC → plugin đề xuất sửa; không rõ app *nên* làm gì → mang về tab lập kế hoạch (`bmad:cq` / `bmad:correct-course`).
3. Muốn chắc hơn trước PR: `dev-runner:bugs`.
4. Comment review trên PR: **`dev-runner:pr-fix <số PR>`** (phân loại, bạn duyệt một lần, sửa, soạn sẵn câu trả lời).
5. Tab lập kế hoạch: `bmad:report` viết mô tả PR và comment cho task; `bmad:retrospective` rút bài học cho epic sau.

## 4. Làm trong thư mục con hoặc git worktree

Plugin tự tìm workspace lập kế hoạch (`bmad-output/`), nên bạn không phải lúc nào cũng mở ở thư mục gốc:

| Bạn mở ở | Plugin dùng |
|---|---|
| Thư mục gốc dự án | `bmad-output/` ở đó |
| Một thư mục con (`apps/web`) | `bmad-output/` của thư mục cha gần nhất, không vượt quá gốc của repo git |
| Một **git worktree** chưa có `bmad-output/` riêng (thư mục này thường không commit) | `bmad-output/` của bản checkout chính. Đầu phiên có dòng **`BMAD location:`** báo đường dẫn |

Trong worktree: chặn nhắc tên công cụ (`mention_bmad: false`) vẫn áp dụng cho commit và nhánh. Sửa tài liệu kế hoạch ở bản checkout chính có thể bị hỏi quyền vì nó nằm ngoài thư mục đang mở; muốn làm kế hoạch nhiều thì mở tab ở bản checkout chính.

## 5. Kiểm soát chi phí: không có vòng lặp vô tận

Bước tốn nhất là **soát lại** bằng model mạnh (opus). Mọi vòng lặp đều có giới hạn, và giới hạn được đếm bằng **file trên đĩa**, không dựa vào trí nhớ của AI. Vì vậy nó giống nhau ở cả bốn nơi, kể cả khi cuộc trò chuyện bị nén hay mở lại.

| Vòng lặp | Giới hạn | Khi chạm giới hạn |
|---|---|---|
| Sửa tài liệu → soát lại (Validate) | `audit.max_rounds` = **2** lần soát / tài liệu / ngày. Lần 1 soát toàn bộ; lần 2 **chỉ soát các mục còn mở** và chỗ vừa sửa | Dừng, đưa danh sách còn mở cho bạn: sửa tay, chấp nhận, hoặc yêu cầu soát mới từ đầu |
| Chỉ còn CONCERNS (lưu ý, không phải lỗi) | không soát lại để "xóa" CONCERNS | Bạn chấp nhận hoặc chỉ định cần sửa gì |
| Một lỗi sửa rồi vẫn quay lại | không thử cách cũ lần nữa | Thành câu hỏi `bmad:cq` cho người quyết |
| Kiểm tra tự động (truy vết, phạm vi file, cỡ story, hành trình) | chạy được sau mỗi lần sửa (rẻ); lỗi còn sau **2** lần sửa | Thành CQ, story ở lại `backlog` |
| Chế độ đêm (`bmad:night`) | 2 lần dừng liên tiếp không có tiến triển → dừng; luôn dừng khi hết giờ | Báo cáo buổi sáng |
| Review story / gỡ xung đột / sửa test (dev) | 1 vòng sửa sau review; `fix_attempts` lần cho mỗi lỗi | Story bị gác (`parked`), các story khác vẫn chạy |
| Cuộc trò chuyện quá dài (Claude Code) | cảnh báo mỗi 50k token | Mở tab mới, `dev-runner:continue`; trạng thái nằm trong file |

Thêm vài thói quen tiết kiệm:
- **Tab điều phối chạy sonnet (Copilot, Antigravity: model vai code).** Chỉ agent review mới dùng model mạnh. Tab chạy opus tốn gấp nhiều lần cho cùng một lượt chạy.
- **Hết một phase lớn thì mở tab mới.** Không mất gì: kế hoạch, quyết định, trạng thái chạy đều nằm trong file.
- Muốn soát lại từ đầu sau khi đã sửa nhiều: nói rõ *"soát lại từ đầu"*. Đó là lần soát mới (`--fresh`), không phải vòng sửa lặp.
- Chạy qua đêm cho hiệu quả (một kiểu mỗi đêm, máy không ngủ, chuẩn bị trước): xem [Chạy qua đêm](chay-dem.md).

## 6. Dự án đã có code: xem flow chính chạy từng bước, có video

Nhận một app đang chạy mà không rõ người dùng đi qua những bước nào: năm bước sau quét thiết lập nền, tìm flow chính trong code (chỉ đọc), rồi quay video từng bước.

| # | Tab | Lệnh | Claude làm | Bạn quyết |
|---|---|---|---|---|
| 1 | kế hoạch | `bmad:document-project` | Quét code: stack, module, cách chạy app, dữ liệu mẫu có sẵn | — |
| 2 | kế hoạch | `bmad:setup-map` | Thứ tự thiết lập L0–L6 (`system-setup.md`) và danh mục luồng (`flow-catalog.md`) | Sửa tên luồng, chốt luồng `critical` |
| 3 | kế hoạch | `bmad:bpm` *(tùy chọn)* | Quy trình BPMN (`bpmn-viewer.html`), vòng đời / tích hợp bằng D2, mỗi bước dẫn nguồn code | Chỉ chỗ sai nghiệp vụ |
| 4 | kế hoạch | `bmad:journeys` **from code** | 3–7 hành trình + J-00, cột **Say** (lời đọc), bảng **Repeat step N**, bảng **Cần có trước** | Chọn flow, sửa tên / lời đọc |
| 5 | dev | **`dev-runner:tour --guide`** (hoặc `dev-runner:tour J-01`) | In kế hoạch (lệnh chạy app, cổng, bootstrap / seed), rồi đi từng bước bằng Playwright, chụp ảnh, cắt clip, lồng tiếng | OK lệnh chạy app và dữ liệu |

Kết quả trong `bmad-output/`: `evidence/tours/guide.html` (hướng dẫn video từng bước), `evidence/tours/index.html` (tổng hợp kỹ thuật), `map.html` (bản đồ Setup ↔ Luồng ↔ BPMN ↔ Journey), và checklist `evidence/tours/<tên>.md`. Bước bị kẹt: `R tour triage` ghi gợi ý sửa, `R tour fix-all` sửa hàng loạt sau một lần OK.

## 7. Ai điều phối, và làm sao biết có gì đang chạy

Không có tiến trình điều phối chạy ngầm. **Chính tab bạn đang mở là người điều phối.** Nó gọi agent con (viết story, soát, code, review…), mỗi agent một việc, rồi gom kết quả.

- Trước khi gọi agent, tab nói một dòng: mấy agent, việc gì, có chạy nền không. Mỗi agent xong thì báo một dòng.
- **`bmad:status`** (tab nào cũng được) cho xem từng tab và từng agent: việc gì, model, thao tác cuối, còn chạy hay đã xong; tiến độ % của dev run và của chạy đêm; và báo ⚠ kèm cách xử lý khi có gì đó có vẻ bị treo.
- VS Code (Claude Code): mỗi agent là một dòng thu gọn trong tab đã gọi nó. Antigravity / Copilot: agent con hiện trong khung chat của host; host không chạy song song được thì agent chạy lần lượt, kết quả như nhau.

## 8. Mười ba quy tắc chung

1. **Kế hoạch trước, code sau.** Chưa có story `ready-for-dev` thì không code.
2. **Không sửa phần đã khóa của story** (Acceptance Criteria, Dev Notes, Testing). Muốn đổi thì quay lại tab lập kế hoạch.
3. **Quyết định có số hiệu.** Lựa chọn quan trọng đi qua `bmad:cq` và được ghi vào decision log (`D-NNN`).
4. **Mọi thứ truy vết được.** Yêu cầu `FR-NNN` → story → code; luật `INV-N` → story → review. Kiểm tra truy vết phải sạch trước `ready-for-dev`.
5. **Duyệt một lần.** Sau "ok", không ai can thiệp giữa các wave. Việc cần quyết được gác lại chứ không dừng cả lượt.
6. **Push có kiểm soát.** Chỉ push nhánh tích hợp của lượt chạy sau lần OK duy nhất, không force push, không deploy. Merge PR cuối là việc của người, trừ khi nhóm bật `auto_merge`.
7. **Model cố định:** lập kế hoạch và code dùng sonnet, mọi review dùng opus (Copilot, Antigravity: theo gợi ý của `bmad dev-handoff`). Không đổi model vì story "khó". **Một lượt chạy = một epic**, có database test riêng.
8. **Vòng lặp có giới hạn.** Soát lại tối đa `audit.max_rounds` lần, sửa tự động tối đa `fix_attempts` lần; quá thì trả về cho người quyết (mục 5).
9. **Test theo kế hoạch:** sau mỗi merge chỉ chạy test vùng xung đột; E2E bị ảnh hưởng chạy khi hết epic; full test chạy ở PR cuối.
10. **Sửa lỗi đúng gốc.** Không sửa test cho xanh, không bỏ qua test.
11. **Bảo mật nằm trong kế hoạch.** Story đụng đăng nhập, phân quyền, tiền, dữ liệu cá nhân, input từ ngoài, upload, admin, API công khai thì đánh dấu `Security: sensitive`, kèm AC và test bảo mật. Không commit secret.
12. **`allow_all` có sàn an toàn.** Push, `reset --hard`, deploy, `sudo`, sửa file ngoài dự án luôn bị hỏi lại. Mọi lệnh được ghi log.
13. **Người phải hiểu sản phẩm, không chỉ AI.** Hành trình được người duyệt trước khi code; cuối mỗi epic người tự tay đi thử. Báo cáo xanh không thay được việc tự dùng app.

## 9. Tình huống thường gặp

| Tình huống | Làm gì |
|---|---|
| Không biết làm gì tiếp | Tab kế hoạch: `bmad:next`. Tab dev: `dev-runner:status` |
| Thêm task giữa chừng | Tab kế hoạch: *"thêm story cho epic N: …"* → `bmad:parallel-plan`. Tab dev: `dev-runner:continue`, rồi "ok" cho riêng story mới |
| Yêu cầu thay đổi | `bmad:correct-course`, rồi như dòng trên |
| Muốn xem giao diện trước khi quyết làm | `bmad:ux`, chọn **Sketch** → mở UX board (`ux/ux-board.html`) → Go / No-go. Go thì nâng lên Full |
| Kiểm tra truy vết báo `uncovered FR-007` | Thêm hoặc mở rộng một story cho FR đó, hoặc đánh dấu FR là WON'T trong PRD (nếu không làm nữa) |
| Truy vết báo `unknown-inv INV-9` | Story nhắc một luật chưa khai báo: thêm `INV-9` vào PRD / kiến trúc, hoặc bỏ khỏi story |
| Soát tài liệu dừng với "round cap reached" | Bình thường: đã soát đủ số lần. Đọc các mục còn mở, sửa tay hoặc chấp nhận; cần soát lại từ đầu thì nói *"soát lại từ đầu"* |
| Có bug | Đang chạy: `dev-runner:fix <mô tả>`. Chưa rõ nguyên nhân: `bmad:investigate`. Chi tiết: [Hướng dẫn sửa bug](huong-dan-sua-bug.md) |
| Story bị gác vì "possible secret" | Xóa secret khỏi nhánh, đổi khóa nếu là khóa thật. Báo nhầm thì xác nhận rồi bảo agent merge với `--skip-secrets` |
| Story bị gác vì phá invariant | Reviewer thấy thay đổi có thể phá một `INV-N`. Sửa theo gợi ý, hoặc nếu luật đó cần đổi: về tab kế hoạch (`bmad:correct-course`) |
| PR cuối báo conflict | `dev-runner:sync` (PR vào nhánh khác: `dev-runner:sync develop`) |
| Có comment review trên PR | `dev-runner:pr-fix <số PR>`. Comment đòi đổi AC hay quyết định đã chốt thì về tab kế hoạch |
| Bị ngắt (đóng tab, máy ngủ, hết quota) | Mở tab mới, gõ `dev-runner:continue`. Story đã merge được bỏ qua |
| Agent hỏi quyền hoài | Kiểm tra chế độ **Auto** (Copilot: **Agent**) và `dev_runner.allow_all: true`. Claude Code vẫn hỏi thì chạy `bmad:preflight --for dev` |
| Mở tab mới mà hộp hỏi "tab khác đang điều khiển run" | Tab cũ còn agent chạy. Chọn **Deny** rồi xem `dev-runner:status`; chỉ **Allow** khi tab cũ đã dừng |
| Được nhắc "context đã …k token" | Đợi xong bước đang chạy, mở tab mới, gõ `dev-runner:continue` |
| Mở Claude / Antigravity / Copilot trong thư mục con hay worktree | Không sao: plugin tự tìm `bmad-output/` (mục 4) |
| Hai epic chạy cùng lúc, test đè dữ liệu nhau | Đặt `test_env` có `{run}` |
| Full test chạy hàng giờ, sửa xong lại phải chạy lại | Đặt `test_failed`: chỉ chạy lại test lỗi; full suite chạy lại **một lần** trước PR |
| Tác vụ nền "Wait for …" chạy hàng giờ | Vòng chờ tự chế, không bao giờ xong. Dừng nó; chờ bằng `runner.py test wait` |
| Muốn plugin làm việc qua đêm | Đêm lập kế hoạch (`bmad:night`) hoặc đêm chạy dev (`dev-runner:run`), mỗi đêm một kiểu: [Chạy qua đêm](chay-dem.md) |
| Có code sẵn, muốn biết flow chính chạy thế nào | Mục 6 |
| Đã có tài liệu phân tích luồng của BA | `bmad:bpm` "vẽ từ tài liệu phân tích `<đường dẫn>`" → `bmad:journeys` |

## 10. Checklist trước khi mở PR cuối

- [ ] Báo cáo `dev-runner` không còn story bị gác, hoặc mọi story bị gác đã có người quyết.
- [ ] Kiểm tra truy vết sạch: mọi FR có story, mọi invariant có story giữ.
- [ ] E2E bị ảnh hưởng và full test trên nhánh tích hợp đều xanh.
- [ ] Đã `dev-runner:sync`: nhánh tích hợp chứa `main` mới nhất, không conflict.
- [ ] Đã soi bug (`dev-runner:bugs`); bug critical/high đã sửa hoặc đã có quyết định.
- [ ] **Giao diện:** `bmad-output/evidence/index.md` không còn ảnh *missing* (hoặc đã ghi lý do).
- [ ] **Bảo mật:** quét secret sạch; mọi story nhạy cảm qua lượt soát bảo mật; thư viện không còn lỗ hổng high/critical.
- [ ] **Đã tự tay đi thử** các tour; mọi điều bất ngờ đã sửa hoặc đã chuyển về tab lập kế hoạch.
- [ ] Mô tả PR viết bằng `bmad:report`, có đủ mã task thật.
- [ ] Code, commit, tên nhánh không nhắc tới công cụ lập kế hoạch hay mã nội bộ (CQ-/D-/INV-…).

## 11. Bảng lệnh nhanh

| Claude Code / Copilot | Antigravity | Tab | Dùng khi |
|---|---|---|---|
| `/bmad:init` | `/bmad-init` | kế hoạch | Bắt đầu dự án |
| `/bmad:next` | `/bmad-next` | kế hoạch | Không biết bước tiếp |
| `/bmad:next go` | `/bmad-next go` | kế hoạch | Muốn code nhanh: chạy hết các bước kế hoạch theo khuyến nghị, không hỏi giữa chừng, dừng khi code được |
| `/bmad:prd` · `/bmad:tech-spec` | `/bmad-prd` · `/bmad-tech-spec` | kế hoạch | Viết yêu cầu |
| `/bmad:journeys` | `/bmad-journeys` | kế hoạch | Hành trình người dùng (cả "from code") |
| `/bmad:ux` | `/bmad-ux` | kế hoạch | Thiết kế giao diện theo luồng nghiệp vụ, ra UX board: Sketch hoặc Full |
| `/bmad:epics-and-stories` | `/bmad-epics-and-stories` | kế hoạch | Chia story (kèm kiểm tra truy vết) |
| `/bmad:readiness-check` | `/bmad-readiness-check` | kế hoạch | Cổng trước khi code |
| `/bmad:cq` | `/bmad-cq` | kế hoạch | Có câu hỏi cần chốt |
| `/bmad:dev-handoff` | `/bmad-dev-handoff` | kế hoạch | Đã xếp wave, sẵn sàng giao dev |
| `/bmad:report` | `/bmad-report` | kế hoạch | Mô tả PR, comment task |
| `/bmad:status` | `/bmad-status` | bất kỳ | Xem tab và agent đang chạy |
| `/dev-runner:run` | `/dev-runner-run` | dev | Chạy cả epic |
| `/dev-runner:continue` | `/dev-runner-continue` | dev | Chạy tiếp, hoặc duyệt story mới thêm |
| `/dev-runner:status` | `/dev-runner-status` | dev | Xem tiến độ và log |
| `/dev-runner:sync [nhánh]` | `/dev-runner-sync [nhánh]` | dev | Đồng bộ `main` hoặc nhánh chỉ định |
| `/dev-runner:pr-fix <số PR>` | `/dev-runner-pr-fix <số PR>` | dev | Sửa theo comment review |
| `/dev-runner:bugs` | `/dev-runner-bugs` | dev | Soi bug trước PR |
| `/dev-runner:fix <mô tả>` | `/dev-runner-fix <mô tả>` | dev | Sửa một bug cụ thể |
| `/dev-runner:fix-list <thư mục>` | `/dev-runner-fix-list <thư mục>` | dev | Xử lý cả danh sách bug của QA |
| `/dev-runner:tour [J-01]` | `/dev-runner-tour [J-01]` | dev | Quay video hành trình |
