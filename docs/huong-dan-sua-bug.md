---
layout: default
title: "Hướng dẫn sửa bug"
description: "Sửa bug với bmad + dev-runner: chọn đường đi theo tình huống, dùng tài liệu mô tả bug của QA, điều tra khi chưa rõ nguyên nhân, soi bug trước PR, xử lý góp ý trên PR."
keywords: "BMAD, dev-runner, sửa bug, QA, bmad:investigate, dev-runner:fix, dev-runner:bugs, pr-fix"
---

# Hướng dẫn sửa bug

Trang này trả lời câu hỏi: **có một bug, tôi bắt đầu từ đâu?**

Điều cần nhớ trước: `bmad` chỉ lập kế hoạch, **không sửa code**. Việc sửa bug nằm ở plugin `dev-runner`. `bmad` chỉ góp phần điều tra khi chưa rõ nguyên nhân, và lập kế hoạch lại khi bug kéo theo thay đổi phạm vi.

Bổ sung cho [Quy trình chuẩn](quy-trinh-chuan.md) và [Hướng dẫn theo vai trò](huong-dan-theo-vai-tro.md).

---

## 1. Chọn đường đi

| Tình huống | Bắt đầu bằng |
|---|---|
| Bug đã rõ (biết chỗ nào sai, làm sao thấy lỗi) | `/dev-runner:fix <mô tả>` |
| QA gửi **cả thư mục bug**, hoặc một file chứa nhiều bug | `/dev-runner:fix-list <đường dẫn>` (mục 2b) |
| QA đã viết tài liệu mô tả **một** bug (file `.md`) | `/dev-runner:fix` kèm đường dẫn file (mục 2), hoặc qua `bmad:investigate` nếu tài liệu mơ hồ |
| Chưa rõ nguyên nhân, chỉ có triệu chứng hoặc log | `/bmad:investigate <triệu chứng>` rồi `/dev-runner:fix <case file>` |
| Muốn soi bug cả đợt code trước khi mở PR | `/dev-runner:bugs` |
| Người duyệt hoặc QA để lại góp ý trên PR | `/dev-runner:pr-fix` |
| Bug lớn: phải đổi yêu cầu, kiến trúc hoặc thêm story | `/bmad:correct-course`, rồi chạy lại bàn giao như bình thường |

Sửa một bug lẻ **không cần** `bmad:init`, PRD hay story.

---

## 2. Bug đã rõ: `/dev-runner:fix`

```
/dev-runner:fix bấm hoàn tiền hai lần bị trừ hai lần
```

Cũng nhận câu nói thường: "sửa bug …", "fix lỗi …", "test … bị đỏ, sửa giúp".

Chuyện xảy ra theo thứ tự:

1. Bạn mô tả bug. Nếu có test đang đỏ thì nêu tên test. Claude chỉ hỏi thêm một câu khi thật sự không hiểu lỗi nằm ở đâu.
2. `dev-runner` tạo nhánh `fix/<tên>` trong một worktree riêng, cắt từ **nhánh tích hợp** của lần chạy hiện tại.
3. Một **fixer** (sonnet) làm theo quy tắc: tái hiện bug trước bằng một test thất bại, tìm nguyên nhân gốc, sửa code, chạy lại test đó và các test quanh chỗ sửa. Fixer **không được làm yếu hoặc bỏ qua test**. Nếu không tái hiện được, fixer báo lại những gì đã thử rồi dừng.
4. Một **reviewer** (opus) kiểm tra: nguyên nhân nêu ra có đúng là nguyên nhân thật không, thay đổi có loại bỏ nó không, đã có test phủ chưa.
   - PASS: merge cục bộ (`--no-ff`) vào nhánh tích hợp.
   - BLOCKING: fixer sửa thêm một vòng rồi review lại. Vẫn BLOCKING, hoặc reviewer cần bạn quyết định, thì bug bị **gác** kèm câu hỏi cho bạn.
5. Báo cáo cuối: nguyên nhân gốc, file đã đổi, commit, kết quả test trước và sau.

**Điều kiện:** phải có một lần chạy dev (`/dev-runner:run`) để có nhánh tích hợp. Nếu chưa có, skill dừng lại và gợi ý chạy `/dev-runner:run`, hoặc sửa trực tiếp trong một phiên Claude thường.

**Đẩy lên đâu:** `/dev-runner:fix` không bao giờ tự `git push`. Khi PR của lần chạy đã mở, `/dev-runner:finish` đẩy thay đổi lên PR đó. Nếu chưa, bạn tự đẩy.

### Đưa tài liệu của QA vào

Ghi đường dẫn file vào câu lệnh:

```
/dev-runner:fix đọc mô tả bug của QA ở docs/qa/bug-123.md rồi sửa
```

Claude đọc file, rút ra triệu chứng và bước tái hiện, rồi đưa vào bản mô tả cho fixer. Để kết quả tốt:

- File nên nêu rõ: **các bước tái hiện, kết quả thực tế, kết quả mong đợi, môi trường** (trình duyệt, tài khoản, dữ liệu mẫu).
- File có nhiều bug thì dùng `/dev-runner:fix-list` (mục 2b).
- Fixer sẽ làm lại việc tái hiện bằng một test. Bước tái hiện của QA càng cụ thể thì bước này càng nhanh.

Khi tài liệu QA mơ hồ, thiếu bước tái hiện, hoặc chỉ có triệu chứng, đi qua mục 3.

---

## 2b. Cả thư mục bug: `/dev-runner:fix-list`

```
/dev-runner:fix-list ~/Documents/qa-bugs
```

Cũng nhận câu nói thường: "phân tích bug trong <thư mục> rồi fix".

1. **Đọc hết.** Mỗi bug một file, một file lớn có nhiều bug, hoặc cả hai (bug trùng chỉ tính một lần). Đọc được `.md`, `.txt` và ảnh kèm theo. Excel, Word, PDF thì báo tên file để bạn lưu lại thành `.md`.
2. **Phân loại.** Các agent opus đối chiếu từng bug với code và kế hoạch, chỉ đọc, không sửa:

   | Nhóm | Nghĩa là |
   |---|---|
   | Cần sửa | Code sai thật. Có nguyên nhân, file, test cần viết |
   | Thiếu tính năng | "Chưa có màn…". Chuyển về kế hoạch bằng `/bmad:correct-course`, không giao cho fixer |
   | Cần bạn trả lời | Hai cách đều hợp lý, hoặc bug ngược với quy tắc đã chốt. Có sẵn đề xuất |
   | Đã đúng | Code hiện tại đã làm đúng, có dẫn chứng |
   | Dữ liệu, cài đặt | Code đúng, môi trường thử thiếu dữ liệu |

   Nhiều bug cùng một nguyên nhân được gộp thành một lần sửa.
3. **Hỏi bạn một lần** cho cả danh sách. Có thể chọn một phần: theo mã bug hoặc theo mức độ.
4. **Sửa song song.** Mỗi bug có nhánh và worktree riêng, đi qua fixer, reviewer, merge như mục 2. Hai bug đụng cùng file thì chờ nhau. Bug vướng thì gác lại kèm câu hỏi, các bug khác vẫn chạy tiếp.
5. **Bảng kết quả** nằm ở `bmad-output/reports/bugs-<tên>.md`.

**Nhánh:** bản sửa vào nhánh tích hợp của lần chạy. Nếu PR của lần chạy đã merge, bản sửa vào nhánh mới `bugfix/<tên>` để bạn push và mở PR. Bước 1 và 2 không cần lần chạy dev; bước 4 thì cần.

QA gửi thêm bug thì chạy lại đúng lệnh đó: chỉ bug mới hoặc vừa sửa nội dung được xem lại.

---

## 3. Chưa rõ nguyên nhân: `bmad:investigate` rồi `fix`

```
/bmad:investigate đọc docs/qa/bug-123.md
```

`bmad:investigate` chỉ điều tra và ghi lại, **không sửa code**. Nó tạo một **case file** trong `bmad-output/`, gồm:

- triệu chứng;
- bằng chứng, chấm độ tin cậy **A / B / C**;
- các giả thuyết xếp hạng;
- component bị nghi ngờ;
- đề xuất hướng xử lý.

Có ba chế độ: **Create** (case file mới), **Update** (thêm bằng chứng, xếp hạng lại giả thuyết) và **Validate** (kiểm tra case file đủ chưa trước khi bàn giao).

Sau đó đưa case file cho fixer:

```
/dev-runner:fix bmad-output/<case-file>.md
```

`/dev-runner:fix` đọc case file và lấy triệu chứng, bằng chứng, component nghi ngờ từ đó. Fixer có sẵn hướng đi thay vì phải đoán.

---

## 4. Soi bug cả đợt trước khi mở PR: `/dev-runner:bugs`

Dùng khi bạn không có bug cụ thể mà muốn chắc chắn trước PR. `/dev-runner:run` cũng gọi lệnh này trước báo cáo cuối.

1. Hai **bug-hunter** (opus) đọc toàn bộ phần đã merge (`main...nhánh tích hợp`): một lượt tổng quát, một lượt bảo mật (có xét cả thư viện bị đổi). Họ tìm cả lỗi **giữa các story** mà review từng story bỏ sót.
2. Kết quả là danh sách `B<n>` (bug) và `S<n>` (bảo mật) kèm mức độ, `file:line`, cách tái hiện và cách sửa trong một dòng.
3. Bạn chọn bug cần sửa (mặc định: critical và high). Với `dev_runner.auto_fix_bugs: true`, skill tự sửa mọi bug critical và high, phần còn lại chỉ liệt kê.
4. Mỗi bug được chọn đi qua đúng vòng fixer, reviewer, merge như ở mục 2. Các bug không đụng cùng file được sửa song song.

---

## 5. Góp ý trên PR: `/dev-runner:pr-fix`

Khi QA hoặc người duyệt để lại comment trên PR:

1. Skill đọc các thread và comment (chỉ đọc, qua `gh`).
2. Mỗi comment được phân loại: **sửa**, **câu hỏi**, **không đồng ý** hay **đã xong**. Bạn duyệt một lần cho cả danh sách.
3. Các mục cần sửa đi qua vòng fixer, reviewer, merge vào nhánh của PR, rồi chạy lại test liên quan.
4. Skill soạn sẵn câu trả lời cho từng comment. Việc đăng trả lời vẫn thuộc về bạn, trừ khi bật `dev_runner.post_pr_replies`; ngay cả khi bật, mỗi lần đăng vẫn hỏi quyền.

---

## 6. Bug kéo theo đổi kế hoạch: `bmad:correct-course`

Nếu bug lộ ra yêu cầu sai, kiến trúc sai hoặc cần thêm story, đừng ép fixer sửa. Chạy:

```
/bmad:correct-course
```

Nó cập nhật epic và story bị ảnh hưởng, sắp lại `sprint-status.yaml` và ghi lý do vào `decision-log.md`. Sau đó đi tiếp theo luồng thường: story, bàn giao, rồi chạy dev.

---

## 7. Quy tắc chung

- **Tái hiện trước, sửa sau.** Không có test tái hiện thì fix chưa được coi là xong.
- **Không làm yếu test để cho qua.** Reviewer chặn việc này.
- **Mô hình cố định:** fixer là sonnet, mọi review là opus.
- **Không push, không force.** Chỉ `/dev-runner:finish` đẩy lên PR của lần chạy, và lần đẩy đầu tiên luôn hỏi bạn.
- **Bug bị gác** là bug fixer thử hết số lần mà vẫn chưa qua review, hoặc cần bạn quyết. Xem bằng `/dev-runner:status`.

## Lệnh nhanh

| Lệnh | Dùng khi |
|---|---|
| `/dev-runner:fix <mô tả hoặc đường dẫn file>` | Sửa một bug cụ thể |
| `/dev-runner:fix-list <thư mục hoặc file>` | Xử lý cả danh sách bug của QA |
| `/bmad:investigate <triệu chứng>` | Chưa rõ nguyên nhân, cần case file |
| `/dev-runner:bugs` | Soi bug cả đợt trước PR |
| `/dev-runner:pr-fix` | Xử lý comment trên PR |
| `/bmad:correct-course` | Bug đòi đổi phạm vi hoặc thiết kế |
| `/dev-runner:status` | Xem bug nào đã merge, đang sửa, bị gác |
