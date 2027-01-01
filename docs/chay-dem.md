---
layout: default
title: "Chạy qua đêm"
description: "Quy trình và hướng dẫn để plugin làm việc qua đêm không dừng giữa chừng và không tốn phí vô ích: đêm lập kế hoạch (bmad:night) hoặc đêm chạy dev (dev-runner), trên Claude Code, Antigravity và GitHub Copilot."
keywords: "BMAD, dev-runner, chạy đêm, night mode, unattended, Claude Code, Antigravity, Copilot"
---

# Chạy qua đêm: không dừng giữa chừng, không tốn phí vô ích

Tối dành 15 phút chuẩn bị, sáng dành 20–30 phút quyết định. Phần còn lại plugin tự làm. Tài liệu này nói cách chuẩn bị để đêm **không bị kẹt** (hỏi quyền, máy ngủ, chờ câu trả lời) và **không chạy vòng vô ích**. Quy trình ban ngày: xem [Quy trình chuẩn](quy-trinh-chuan.md).

> Bản trực quan, có sơ đồ hai kiểu đêm và checklist trước khi đi ngủ: mở [chay-dem.html](chay-dem.html) trên trình duyệt.

## 1. Hai kiểu đêm. Mỗi đêm chọn một kiểu cho một dự án

| | **Đêm lập kế hoạch** | **Đêm chạy dev** |
|---|---|---|
| Lệnh | `bmad:night` ("chạy qua đêm tới 7 giờ") | `dev-runner:run` (hoặc `dev-runner:continue`), duyệt "ok" rồi để chạy |
| Làm gì | Viết và soát story, đào sâu yêu cầu, nghiên cứu, mô hình mối đe dọa, retro, soát tài liệu… **chỉ trong `bmad-output/`** | Code từng story, review, merge vào nhánh tích hợp trên máy, test, sửa lỗi |
| Không bao giờ làm | Code, test, build, cài đặt, git ghi, đặt `ready-for-dev`, chốt câu hỏi thay người | Force push, deploy, merge PR (trừ khi bật `auto_merge`); push lần đầu luôn chờ bạn OK |
| Cần có trước | `night.enabled: true` và một hàng việc (queue) | Story `ready-for-dev` + `handoff-manifest.json` (đã qua `bmad:dev-handoff`) |
| Sáng ra có | `night/morning-report-<ngày>.md`: việc cần trả lời, phương án để chọn, đề xuất để duyệt | Thẻ trạng thái: story đã merge, story bị gác, test, PR, bước tiếp |

**Vì sao không chạy cả hai cùng lúc trong một dự án:** khi đêm lập kế hoạch đang mở, "sàn an toàn" (night floor) chặn code, test và git ghi cho **mọi tab** của dự án đó. Một tin nhắn bạn gõ ở bất kỳ tab nào cũng **đánh thức** và kết thúc đêm. Muốn có cả hai thì làm nối tiếp: đêm nay lập kế hoạch, sáng quyết định, tối mai chạy dev.

Chọn nhanh:
- Còn câu hỏi mở, story chưa đủ, chưa qua `bmad:readiness-check` → **đêm lập kế hoạch**.
- Đã có `handoff-manifest.json`, kế hoạch chạy đã duyệt → **đêm chạy dev**.

## 2. Chuẩn bị máy (cả hai kiểu, mọi nơi dùng)

| Việc | Làm thế nào |
|---|---|
| Máy không ngủ | macOS: mở Terminal, chạy `caffeinate -dimsu` và để đó (Ctrl+C khi dậy). Windows: Settings → System → Power → *Sleep: Never* khi cắm sạc (hoặc `powercfg /change standby-timeout-ac 0`). Linux: `systemd-inhibit --what=sleep:idle sleep 12h`. Cắm sạc, tắt khóa màn hình tự động nếu nó làm ngắt mạng |
| Không bị hỏi quyền | Claude Code VS Code: nút chế độ dưới ô chat → **Auto** (đêm lập kế hoạch: tối thiểu *Edit automatically*). CLI: `claude --permission-mode auto`. Antigravity: preset **Auto**. Copilot: chế độ **Agent**, bật tự duyệt lệnh terminal (`chat.tools.terminal.autoApprove`) cho lệnh của plugin |
| Kiểm tra quyền trước | Claude Code: `bmad:preflight --for night` (đêm lập kế hoạch) hoặc `bmad:preflight --for dev` (đêm chạy dev), sửa mọi dấu ✗ |
| Giữ cửa sổ mở | Không đóng VS Code / Antigravity / terminal, không đóng tab đang chạy |
| Không gõ gì vào dự án | Một tin nhắn ở bất kỳ tab nào của dự án là "tôi đã dậy" (đêm lập kế hoạch) |
| Quota | Đêm dùng chung hạn mức với ban ngày. Hết quota thì dừng; sáng gõ `dev-runner:continue` (dev) hoặc đọc báo cáo (kế hoạch). Muốn chắc đủ cho cả đêm: một epic mỗi đêm, tab điều phối dùng sonnet / Flash |
| Mạng | Ổn định. Rớt mạng lâu thì phiên dừng; sáng tiếp tục như khi hết quota |

## 3. Đêm lập kế hoạch (`bmad:night`)

### Buổi tối, khoảng 15 phút, tab lập kế hoạch

1. Bật một lần trong `bmad-output/config.yaml`:

   ```yaml
   night:
     enabled: true
     initiative: queue-only     # hết hàng việc thì dừng; "planning" = tự tìm việc lập kế hoạch có giá trị
   cq:
     preflight: auto            # câu hỏi mở được AI chốt tạm trước khi đi ngủ
                                # all = giao hết cho AI chọn, có hồ sơ + opus audit, không gác lại
   audit:
     max_rounds: 2              # ban đêm không bao giờ quá 2
   ```

2. Gõ: *"chạy qua đêm tới 7 giờ sáng"*. Claude sẽ:
   - thống nhất **hàng việc** theo thứ tự với bạn, ví dụ "viết story cho epic 3; soát readiness; đào sâu NFR của PRD; nghiên cứu cổng thanh toán";
   - chốt tạm các câu hỏi mở (`cq.preflight: auto`), và **hỏi ngay bây giờ** những câu chỉ bạn trả lời được (sự thật nghiệp vụ, mâu thuẫn với quyết định đã chốt). Câu nào bạn không trả lời thì việc phụ thuộc vào nó bị gác, không làm cả đêm bị kẹt;
   - kiểm tra quyền, nhắc bạn bật chế độ đúng;
   - mở charter, tức hợp đồng của đêm: giờ dậy, hàng việc, sàn an toàn. Rồi bắt đầu.
   - hỏi bạn có **duyệt trước** không (mặc định: không). Nếu có: những story đủ mọi tiêu chí được lên `ready-for-dev` ngay trong đêm, để sáng ra chạy dev được luôn. Bạn chỉ chọn phạm vi: epic nào (`3,4` hoặc `all`), có viết luôn handoff manifest không, có chấp nhận các CQ do AI chọn (đã qua audit) không. Tiêu chí thì cố định: story đang `backlog`, Risk không phải `critical`, đủ các mục, không còn CQ Open, opus audit story ra PASS sau lần sửa cuối, kiểm tra kích thước và truy vết sạch. Charter bị khoá cả đêm nên AI không nới được phạm vi;
3. Đi ngủ. Không gõ gì nữa.

### Trong đêm

- Làm hàng việc từ trên xuống, chia agent cho các việc độc lập.
- Mỗi lựa chọn đi theo **thang đêm**:

  | Loại quyết định | Ban đêm làm |
  |---|---|
  | Chiến thuật, nhỏ | Quyết luôn, ghi D-ID |
  | Chiến lược, đảo ngược được | Viết **cả hai phương án** (`night/forks/<tên>/A-…`, `B-…`), sáng bạn chọn |
  | Một chiều, rủi ro thấp | Làm theo phương án khuyến nghị, ghi **đề xuất** (D-ID `proposed`) kèm cách quay lại |
  | Một chiều, rủi ro cao (bảo mật, dữ liệu, chi phí) hoặc trái quyết định đã chốt | **Gác lại**: tạo CQ và một tóm tắt ≤10 dòng trong `night/parked/` |

- Với `cq.preflight: all`, bảng trên gộp lại thành **chọn luôn và ghi hồ sơ**: mỗi lựa chọn chiến lược thành một CQ ghi rõ epic, story, tính năng, luồng, tình huống, các phương án (ưu, khuyết điểm), vì sao chọn, rủi ro nếu sai. AI chọn ngay rồi làm tiếp, không viết hai phương án, không gác lại. Opus audit từng đợt; chỉ khi mọi phương án đều trái quyết định đã chốt của bạn thì mới gác. Sáng ra đọc `bmad-output/reports/decisions-<ngày>.md`.
- **Không hộp thoại nào phải chờ người.** Khi đêm đang mở, mỗi hộp xin quyền được trả lời ngay: sửa file trong `bmad-output/`, tìm và đọc web, gọi agent thì cho phép; lệnh shell lạ, MCP tool và mọi thứ khác thì từ chối, kèm lời nhắn "gác việc này lại, làm việc khác". Claude cũng không được hỏi bạn (`AskUserQuestion` bị chặn) mà phải tự quyết theo thang đêm hoặc gác lại. Mọi câu trả lời được ghi vào `night/permission-answers.log` và hiện trong NIGHT LEDGER buổi sáng. Mặc định (`night.allow_web: search`) Claude được tìm web, nhưng chỉ được mở trang thuộc các domain bạn liệt kê trong `night.web_domains`: một URL có thể mang dữ liệu dự án ra ngoài mà ban đêm không ai xem. `true` cho mở mọi URL, `false` tắt hẳn web.
- Soát tài liệu tối đa **2 lần** cho mỗi tài liệu (lần 2 chỉ soát mục còn mở). Chỉ còn lưu ý (CONCERNS) thì để sáng.
- Không có việc nào đáng làm nữa thì **dừng là đúng**: hai lần dừng liên tiếp không có tiến triển thì đêm tự dừng. Một việc thử ~3 lần không ra kết quả thì bị gác kèm lý do.
- 30 phút cuối: viết báo cáo buổi sáng, rồi dừng.

### Buổi sáng, 20–30 phút

1. Gõ bất kỳ tin nhắn nào: đêm kết thúc, Claude trình bày **hàng quyết định**, không phải nhật ký:
   - **ANSWER THESE**: câu hỏi chỉ bạn trả lời được;
   - **PICK ONE**: chọn A hay B;
   - **APPROVE THESE**: đề xuất chờ duyệt;
   - **READY-FOR-DEV UNDER YOUR PRE-APPROVAL** (khi có duyệt trước): story nào đã lên `ready-for-dev`, story nào bị giữ lại và vì sao (`night/ready-log.md`). Không ưng story nào thì đưa nó về `backlog` trước khi chạy dev;
   - **DECIDED BY AI OVERNIGHT**: các chốt tạm (không cần xác nhận lại; muốn đổi thì Reverse), kèm đường dẫn báo cáo quyết định, các sự thật cần bạn kiểm tra và các quyết định chưa qua audit;
   - **PARKED / TRIPWIRED**: việc bị gác và vì sao.
2. Trả lời từng mục. Sau đó Claude đưa phương án đã chọn vào tài liệu thật, chuyển đề xuất thành quyết định, chạy kiểm tra truy vết và **chỉ lúc đó** mới cho story lên `ready-for-dev`.
3. Đã đủ story: `bmad:readiness-check` → `bmad:sprint-planning` → `bmad:parallel-plan` → `bmad:dev-handoff`. Tối nay có thể chạy dev.

## 4. Đêm chạy dev (`dev-runner`)

### Buổi tối, khoảng 15 phút

1. Tab lập kế hoạch đã có `handoff-manifest.json` (`bmad:dev-handoff`).
2. Cấu hình đêm khuyến nghị trong `bmad-output/config.yaml`:

   ```yaml
   dev_runner:
     allow_all: true            # không hỏi quyền, trừ sàn an toàn (push, reset --hard, deploy, sudo…)
     log: true
     fix_attempts: 1            # mỗi lỗi tự sửa 1 lần, sau đó gác lại; không quay vòng cả đêm
     auto_handoff: false        # Claude Code: tab dài không tự "bàn giao sang tab mới" (cần người) mà
                                #   tiếp tục và tự nén; đổi lại mỗi lượt đắt hơn một chút
     test_failed: "…"           # chỉ chạy lại test lỗi sau khi sửa
     test_env: "TEST_DB=app_test_{run}"
     finish: pr                 # chạy tới lúc push; push đầu tiên luôn chờ bạn OK (sáng)
   ```

3. Mở **tab mới**, chọn chế độ (**Auto**; Copilot: **Agent**), tab dùng **sonnet** (Copilot, Antigravity: model vai code), gõ `dev-runner:run`.
4. Đọc kế hoạch chạy và trả lời **"ok" một lần**. Kế hoạch có lệnh test, lệnh chạy app để chụp bằng chứng, database test. Mọi câu hỏi phải được trả lời **trước** khi ok, vì đêm không có ai trả lời.
5. Đợi tới khi story đầu tiên bắt đầu chạy. Không còn hộp hỏi quyền nào hiện ra thì đi ngủ.

### Trong đêm

- Mỗi story một worktree, developer (sonnet) code, reviewer (opus) soát theo AC, phạm vi file và invariant; đạt thì merge vào nhánh tích hợp trên máy, chạy test vùng xung đột.
- **Không chờ người:** story cần quyết định (đổi AC, tiền, migration, hợp đồng công khai, secret nghi thật) bị **gác lại**; các story khác vẫn chạy.
- **Không quay vòng:** review chặn sau 1 vòng sửa thì gác; xung đột / test đỏ được sửa tối đa `fix_attempts` lần; tác vụ nền không được tự chế vòng chờ (`until … sleep`).
- Hết các story: đồng bộ `main`, E2E và full test một lần, quét secret, soi bug, báo cáo. Rồi tới **push**: dừng ở hộp hỏi quyền. Đây là điểm dừng có chủ đích.

### Buổi sáng

1. Đọc thẻ trạng thái. Trả lời các story bị gác, gõ `dev-runner:continue`.
2. Bấm OK ở hộp hỏi push: plugin push nhánh tích hợp và mở PR.
3. **Tự tay đi thử** các tour (`bmad-output/evidence/tours/`), như ban ngày.

## 5. Làm cho đêm hiệu quả

| Thói quen | Vì sao |
|---|---|
| **Một epic mỗi đêm** | Vừa quota, sáng dễ duyệt, test không giẫm nhau |
| Xếp hàng việc **có giá trị cao trước** (đêm lập kế hoạch) | Hết giờ hay hết quota giữa chừng thì việc quan trọng đã xong |
| Hỏi hết câu "chỉ bạn biết" **trước khi ngủ** | Câu hỏi mở là lý do số một khiến việc bị gác |
| Tab điều phối dùng **sonnet** (Copilot, Antigravity: model vai code) | Chỉ agent review mới cần model mạnh. Tab chạy opus tốn gấp nhiều lần |
| Giữ `audit.max_rounds` và `fix_attempts` mặc định | Đây là giới hạn chống vòng lặp, không phải giới hạn chất lượng: phần còn lại sáng ra người quyết nhanh hơn AI đoán |
| `maxParallel` vừa phải (mặc định 3) | Nhiều agent cùng lúc tiêu quota theo đợt; hết quota lúc 2 giờ sáng là mất nửa đêm |
| Đặt `test_failed` và `test_env` | Không chạy lại full test hàng giờ sau mỗi lần sửa; không đụng database của epic khác |
| Tối trước chạy `bmad:preflight` | Một hộp hỏi quyền lúc 23 giờ là cả đêm đứng yên |

## 6. Đêm có thể dừng sớm ở đâu, và làm gì

| Dừng vì | Có chủ đích? | Sáng ra làm |
|---|---|---|
| Hết hàng việc / không còn việc đáng làm (kế hoạch) | Có | Đọc báo cáo buổi sáng |
| Tới hộp hỏi push (dev) | Có | Bấm OK |
| Tất cả story còn lại đều bị gác | Có | Trả lời, `dev-runner:continue` |
| Một hộp hỏi quyền | Không: thiếu chế độ Auto hoặc quyền | Chọn Allow, rồi tối sau chạy `bmad:preflight` |
| Hết quota | Không | Đợi hạn mức mới, `dev-runner:continue` (dev); kế hoạch: báo cáo vẫn được tạo từ file, gõ "báo cáo buổi sáng" |
| Máy ngủ / rớt mạng / đóng cửa sổ | Không | Mở tab mới, `dev-runner:continue`; story đã merge được bỏ qua |
| Tab dev báo "hand-over" (Claude Code, context lớn) | Có, khi `auto_handoff` bật | Mở tab mới, `dev-runner:continue`. Đêm sau đặt `auto_handoff: false` |
| Bạn lỡ gõ vào một tab của dự án (kế hoạch) | Có: đó là "đã dậy" | Đêm kết thúc, đọc báo cáo |

## 7. Khác nhau theo nơi dùng

| | Claude Code (CLI, VS Code) | Antigravity | GitHub Copilot |
|---|---|---|---|
| Lệnh | `/bmad:night`, `/dev-runner:run` | `/bmad-night`, `/dev-runner-run` | `/bmad:night`, `/dev-runner:run` (giống Claude Code) |
| Giữ phiên chạy tiếp khi định dừng (kế hoạch và `dev-runner`) | hook Stop | cùng hook, qua adapter | cùng hook, qua adapter |
| Sàn an toàn ban đêm | có | có (qua adapter) | có (qua adapter) |
| Giữ charter qua lúc nén hội thoại | hook PreCompact | không có hook này; charter vẫn là file nên không mất | như Antigravity |
| Cảnh báo context / tự bàn giao tab dev | có (`auto_handoff`, mặc định tắt) | không có | không có |
| Worktree cho developer | host tự tạo | dev-runner tự tạo (`.worktrees/dev-<id>`) | dev-runner tự tạo |
| Windows | Git Bash; PowerShell bị chặn khi đêm đang mở | như bên trái | như bên trái |

## 8. Lịch mẫu cho một epic

| Khi nào | Ai | Việc |
|---|---|---|
| Tối ngày 1 (15 phút) | bạn | Tab kế hoạch: `bmad:night` với hàng việc "story epic 3; readiness; elicit NFR" |
| Đêm 1 | plugin | Viết và soát story, gác câu cần bạn |
| Sáng ngày 2 (30 phút) | bạn | Trả lời ANSWER / PICK / APPROVE → story `ready-for-dev` → readiness → handoff |
| Tối ngày 2 (15 phút) | bạn | Tab dev: `dev-runner:run` → "ok" → đợi story đầu chạy |
| Đêm 2 | plugin | Code, review, merge, test, soi bug, báo cáo, dừng ở push |
| Sáng ngày 3 (30 phút) | bạn | Trả lời story bị gác, OK push, PR mở; tự đi thử các tour |
