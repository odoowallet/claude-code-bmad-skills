---
layout: default
title: "Hướng dẫn theo vai trò"
description: "Mỗi vai trò làm gì trong quy trình bmad + dev-runner: PO/BA, Tech lead, UX, Dev, QA, DevOps, Bảo mật, người duyệt PR."
keywords: "BMAD, dev-runner, QA, DevOps, bảo mật, vai trò, quy trình"
---

# Hướng dẫn theo vai trò

Bổ sung cho [Quy trình chuẩn](quy-trinh-chuan.md). Quy trình chuẩn nói **làm gì theo thứ tự nào**. Trang này nói **ai làm phần nào**, dùng lệnh nào, ra file gì và quyết định điều gì.

Nhóm nhỏ thì một người có thể kiêm nhiều vai, nhưng mỗi phần vẫn nên có người chịu trách nhiệm. Mọi file kế hoạch nằm trong `bmad-output/`.

## Ai làm gì, ở bước nào

| Bước | PO / BA | Tech lead | UX | Dev | QA | DevOps | Bảo mật |
|---|---|---|---|---|---|---|---|
| 1. Yêu cầu | **Làm** | Góp ý | Góp ý | — | Góp ý: AC có kiểm được không | Góp ý: môi trường, ràng buộc vận hành | Góp ý: dữ liệu nhạy cảm, luật |
| 2. Kiến trúc | Duyệt | **Làm** | **Làm** phần UX | Góp ý | Góp ý: chiến lược test | **Làm** `bmad:devops` | **Làm** threat-model, cybersec |
| 3. Chia story | Duyệt AC | **Làm** / duyệt | Duyệt story giao diện | Góp ý cỡ story | **Duyệt** phần Testing, E2E | Duyệt story hạ tầng | **Duyệt** story `sensitive` |
| 4. Cổng kiểm tra | Ký | **Ký** | — | — | Ký phần test | Ký phần triển khai | Ký phần bảo mật |
| 5. Bàn giao | — | **Làm** | — | — | Chốt lệnh test | Chốt CI, môi trường test | Chốt `security.level` |
| 6. Chạy dev | Trả lời story bị gác | **Duyệt** kế hoạch chạy | — | **Chạy** `dev-runner` | Theo dõi test, E2E, bug | — | Xử lý lỗi bảo mật bị gác |
| PR cuối | Nghiệm thu | **Merge** | Soát giao diện | Push, mở PR | **Ký** test | Deploy | **Ký** bảo mật |

---

## PO / BA: yêu cầu và quyết định

**Vào cuộc:** đầu dự án, đầu mỗi epic, và mỗi khi có câu hỏi cần chốt.

| Việc | Lệnh | Ra file |
|---|---|---|
| Tìm hiểu thị trường, nghiệp vụ | `bmad:planning-research`, `bmad:product-brief`, `bmad:brainstorm` | `research-report.md`, `product-brief.md` |
| Vẽ quy trình nghiệp vụ hiện có | `bmad:bpm` | sơ đồ BPMN (quy trình) + D2 (vòng đời, tích hợp; kèm bản Mermaid cho GitHub) kèm nguồn |
| Đưa tài liệu phân tích luồng có sẵn (HTML / MD / JSON) vào kế hoạch | `bmad:bpm` From doc ("vẽ từ tài liệu phân tích") | BP `as-documented` trích nguồn tài liệu, chỗ chưa nói thành CQ; sau đó `bmad:journeys` |
| Viết yêu cầu | `bmad:prd` (tính năng nhỏ: `bmad:tech-spec`) | `prd.md` / `tech-spec.md` |
| Chốt câu hỏi mở | `bmad:cq`: thẻ các phương án kèm đề xuất của AI; chốt tạm là xong, không hỏi lại | `cq-log.md`, `decision-log.md` |
| Đổi yêu cầu giữa chừng | `bmad:correct-course` | story được sửa, quyết định được ghi lại |

**Quyết định của bạn:** phạm vi, ưu tiên, các CQ về nghiệp vụ, nghiệm thu story.
**Checklist:** mỗi yêu cầu có AC kiểm được; không còn "TBD" (mọi chỗ chưa rõ đã thành CQ).

## Tech lead / Kiến trúc sư: thiết kế và điều phối

| Việc | Lệnh | Ra file |
|---|---|---|
| Hiểu code hiện có | `bmad:document-project`; có sẵn spec thì `bmad:adopt-sdd` | `project-documentation.md`, `sdd-map.md` |
| Kiến trúc | `bmad:architecture` | `architecture.md` (ADR, Shared Surfaces) |
| Chia story, xếp wave | `bmad:epics-and-stories` → `bmad:sprint-planning` → `bmad:parallel-plan` | story, `parallelization-plan.md` |
| Cổng và bàn giao | `bmad:readiness-check` → `bmad:dev-handoff` | báo cáo PASS/CONCERNS/FAIL, `handoff-manifest.json` |
| Sau epic | `bmad:retrospective`, `bmad:consolidate` khi migration hoặc test dồn nhiều | `lessons-learned.md`, `consolidation-plan.md` |

**Quyết định của bạn:** kiến trúc (ADR), phạm vi file của từng story, duyệt kế hoạch chạy, merge PR cuối.
**Checklist:** bảng Shared Surfaces trong kiến trúc đầy đủ, để các story chạy song song không giẫm nhau; story nào cũng nhỏ cỡ một ngày làm.

## UX / UI

| Việc | Lệnh | Ra file |
|---|---|---|
| Đã có giao diện: kiểm kê trước | `bmad:ux` chế độ Adopt | `current-ui.md` |
| Xem thử giao diện, chốt làm hay không | `bmad:ux`, chọn **Sketch** | `ux-research.md`, UX board `ux/ux-board.html` (theo luồng nghiệp vụ), `EXPERIENCE.md` |
| Thiết kế phần mới (đã quyết làm) | `bmad:ux`, chọn **Full** | Như trên + hướng thiết kế đã chọn + `DESIGN.md` |

**Bằng chứng:** mỗi story giao diện có dòng `UI affected` (route, trạng thái, màn hình mẫu). Sau lượt chạy dev, so ảnh *sau* với màn hình mẫu trong `bmad-output/evidence/index.md`.

**Quy tắc:** màn hình mới chỉ dùng token và component trong `current-ui.md`, và mỗi màn hình nêu màn hình mẫu. Thêm token hay component mới phải qua CQ. Story giao diện có dòng E2E và kế hoạch so ảnh chụp với màn hình mẫu.

## Dev

**Cách chính:** chạy bằng `dev-runner` ở tab dev, chế độ Auto.

| Việc | Lệnh |
|---|---|
| Chạy cả epic | `/dev-runner:run` |
| Chạy tiếp, duyệt story mới | `/dev-runner:continue` |
| Sửa một bug | `/dev-runner:fix <mô tả>` |
| Quay video flow chính với dữ liệu mẫu | `/dev-runner:tour` |
| PR cuối bị conflict | `/dev-runner:sync`, hoặc `/dev-runner:sync <nhánh>` khi PR vào `develop` / `release/…` |
| Có comment review trên PR | `/dev-runner:pr-fix <số PR>`: phân loại, duyệt một lần, sửa, soạn câu trả lời |

**Nếu code tay một story:** chỉ sửa file trong *Owned File/Module Scope*. Không sửa AC, Dev Notes, Testing. Chạy test của story. Ghi phần *Dev Agent Record*. Không push lên `main`.
**Bạn làm:** bấm OK ở thẻ dừng để plugin push và mở PR cuối (mô tả viết theo `bmad:report`), rồi merge PR. Hoặc đặt `dev_runner.finish: merged` để plugin theo PR tới khi merge.

## QA

QA vào cuộc **từ lúc lập kế hoạch**, không phải đợi code xong mới test.

| Giai đoạn | QA làm gì | Ở đâu |
|---|---|---|
| Yêu cầu | Soát từng AC: kiểm được không, có đo được không, thiếu trường hợp lỗi hay rỗng không | `prd.md`, AC của story |
| Hành trình | Cùng PO viết 3–7 **hành trình người dùng**, mỗi hành trình có người dùng cụ thể, dữ liệu thật, các bước "làm gì → thấy gì" và các nhánh lỗi. Đây là kịch bản nghiệm thu và là nguồn của E2E. App có sẵn: `bmad:journeys` from code tìm flow chính trong code | `bmad:journeys` → `journeys.md` |
| Xem app chạy | Quay video từng hành trình với dữ liệu mẫu, có chú thích từng bước, rồi tự đi lại bằng tay | `/dev-runner:tour` → `evidence/tours/index.html` |
| Chia story | Duyệt mục **Testing**: cách test từng AC, ca biên, dữ liệu mẫu, dòng **E2E affected**, dòng **Security tests** | file story |
| Chính sách test | Chốt trong `config.yaml`: `testing.e2e` (scope, when, full_on), `testing.final_pr_requirements` (test dự án bắt buộc), `testing.nightly_ci` | `config.yaml` |
| Cổng kiểm tra | Story thiếu dòng Run policy, test policy rỗng trong khi dự án có quy định test → không cho qua | `bmad:readiness-check` |
| Lúc chạy dev | Xem kết quả test vùng xung đột, E2E, full test; bug tìm được | `/dev-runner:status`, báo cáo cuối |
| Hết epic | Cùng dev **tự tay đi thử các tour** (mỗi bước có ảnh và một ô tick), ghi lại chỗ bất ngờ | `bmad-output/evidence/tours/`, thẻ `walkthrough` |
| Tìm và sửa bug | Soi bug toàn epic; báo bug cụ thể để sửa; bug chưa rõ nguyên nhân thì điều tra | `/dev-runner:bugs`, `/dev-runner:fix`, `bmad:investigate` |
| Comment trên PR | Để comment review thẳng trên PR; dev xử lý bằng `/dev-runner:pr-fix`, rồi QA kiểm lại câu trả lời | GitHub PR |
| Nợ test | Test trùng, test không có assert, test bị skip, test của code đã xóa | `bmad:consolidate` |
| Bằng chứng giao diện | Duyệt dòng `UI affected` (đủ màn hình, đủ trạng thái); sau khi chạy dev thì xem ảnh trước/sau trong `bmad-output/evidence/index.md` và đối chiếu màn hình mẫu | file story, `evidence/index.md` |
| Nghiệm thu | Mỗi AC có bằng chứng hoặc ghi rõ "chưa kiểm" | `bmad:report` (mô tả PR, comment task, kèm ảnh) |

**Quyết định của QA:** chính sách E2E, test bắt buộc ở PR cuối, ký phần test trước khi merge.
**Checklist trước PR:** E2E bị ảnh hưởng và full test xanh; không test nào bị sửa cho xanh hoặc bị skip (fixer và reviewer đã kiểm); mọi AC có bằng chứng.

## DevOps

`bmad` chỉ lập kế hoạch hạ tầng, còn `dev-runner` **không deploy, không push**. Triển khai và CI vẫn do DevOps làm.

| Việc | Lệnh | Ra file |
|---|---|---|
| Kế hoạch môi trường: local, dev, staging, production; công cụ; CI/CD; secret và cấu hình; rollback; vận hành | `bmad:devops` (bắt buộc ở Enterprise, nên làm khi có triển khai) | `devops-plan.md`, cùng danh sách việc DevOps để chia thành story |
| Story hạ tầng (pipeline, IaC, Dockerfile…) | Đi qua `bmad:epics-and-stories` như story thường; `dev-runner` viết code | story |
| CI chạy full test hằng đêm (cảnh báo, không chặn) | `testing.nightly_ci: true`; `bmad:night` đọc kết quả mỗi sáng | workflow CI |
| Công cụ kiểm tra thư viện cho dự án | Cài một lần theo gợi ý trong báo cáo, ví dụ `pixi add --pypi pip-audit` | `pixi.toml` / lockfile |
| Quyền chạy agent | `bmad:preflight --for dev`; bật `dev_runner.allow_all` cho dự án | `.claude/settings.local.json`, `config.yaml` |

**Ranh giới an toàn:** khi `allow_all` bật, `kubectl`, `terraform apply/destroy`, `helm`, `docker push`, publish package, `gh pr create/merge`, `gh release` và `git push` gõ trực tiếp **luôn bị hỏi lại**. `dev-runner` chỉ push nhánh tích hợp qua `runner.py publish`, lần đầu cũng hỏi. Agent không tự đẩy gì ra môi trường thật.
**Checklist trước release:** pipeline của PR cuối xanh; kế hoạch rollback có trong `devops-plan.md`; secret không nằm trong code (quét secret sạch).

## Bảo mật (Cybersecurity)

| Giai đoạn | Việc | Lệnh / ra file |
|---|---|---|
| Kiến trúc | Mô hình mối đe dọa STRIDE/DREAD, rủi ro chấp nhận | `bmad:threat-model` → `threat-model.md` |
| Kiến trúc | Rà control (ASVS), đường tấn công, OWASP API/LLM, tuân thủ (SOC 2, ISO 27001, PCI DSS, GDPR, luật dữ liệu cá nhân VN), abuse case | `bmad:cybersec` → `security/security-review.md`, `compliance-matrix.md`, `abuse-cases.md` |
| Chính sách | `security.level`: standard, hoặc strict (mọi story soát kỹ); `security.dep_check` | `config.yaml` |
| Chia story | Duyệt các story `Security: sensitive`: có AC bảo mật, có `Security tests`. Story trông nhạy cảm mà ghi `standard` thì sửa lại | file story |
| Cổng kiểm tra | Story nhạy cảm thiếu AC bảo mật, hoặc threat Critical/High không có biện pháp → **FAIL** | `bmad:readiness-check` |
| Lúc chạy dev | Quét secret trước mỗi merge; reviewer opus soát bảo mật story nhạy cảm; hết epic thì kiểm tra thư viện và soi bug riêng phần bảo mật | `dev-runner` (tự động) |
| Xử lý | Story bị gác vì secret; lỗ hổng thư viện high/critical; phát hiện S-n trong lượt soi bảo mật | sửa bằng `/dev-runner:fix`, hoặc ghi rủi ro chấp nhận qua `bmad:cq` |

**Quyết định của bạn:** mức ASVS, rủi ro được chấp nhận (luôn có người ký, ghi vào decision log), ký phần bảo mật của PR cuối.
**Không thuộc phạm vi plugin:** pentest, quét hệ thống đang chạy, quét hạ tầng. Phần này vẫn do đội bảo mật hoặc CI đảm nhận.

## Người duyệt PR cuối

Dùng checklist ở mục 6 của [Quy trình chuẩn](quy-trinh-chuan.md#6-checklist-trước-khi-mở-pr-cuối). Thêm ba điểm:
- đọc mục **Security** và **Needs you** trong báo cáo của `dev-runner`;
- mỗi story trong PR có trong `handoff-manifest.json`; không có code ngoài kế hoạch;
- commit theo từng story (`merge story X.Y (wave N)`), nên PR cuối hỏng thì lần ra được story nào gây lỗi.
