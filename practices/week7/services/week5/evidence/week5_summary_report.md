# BÁO CÁO TỔNG KẾT TUẦN 5 – MOCK JIRA AI AGENT

## 1. Tổng quan

Tuần 5 tập trung xây dựng hệ thống **Mock Jira AI Agent** – một AI Agent có khả năng tiếp nhận yêu cầu từ người dùng, phân tích nội dung, lựa chọn công cụ (Tool) phù hợp và truy xuất dữ liệu từ hệ thống Jira giả lập.

Bên cạnh khả năng lựa chọn công cụ, hệ thống chú trọng đến việc kiểm soát quyền truy cập theo từng Project và đảm bảo Agent chỉ thực hiện các thao tác đọc dữ liệu (Read-only).

Mục tiêu chính:
- Xây dựng AI Agent có khả năng lựa chọn tool dựa trên yêu cầu của người dùng.
- Tích hợp Agent với Mock Jira API.
- Kiểm soát quyền truy cập dữ liệu theo Project.
- Ngăn chặn các yêu cầu truy cập trái phép.
- Xây dựng bộ Evaluation để đánh giá độ chính xác và tính an toàn của Agent.
- Ghi nhận quá trình thực thi và theo dõi usage.

## 2. Nội dung triển khai

### 2.1. Xây dựng Mock Jira

Xây dựng hệ thống Jira giả lập với dữ liệu tổng hợp phục vụ quá trình phát triển và kiểm thử AI Agent.

Thông tin dữ liệu:
- Tổng số issue: 30.
- Số lượng Project: 3.
- Các Project: ALPHA, BETA, GAMMA.
- Sprint được sử dụng: Sprint 12.
- Dữ liệu được lưu trong `data/jira/issues.json`.

Mock Jira hỗ trợ truy xuất thông tin Project, danh sách issue theo Sprint và thông tin chi tiết của từng issue.

### 2.2. Xây dựng AI Agent và các Tools

Agent được thiết kế để phân tích yêu cầu người dùng và lựa chọn công cụ phù hợp.

Các tool chính:

| Tool | Chức năng |
|---|---|
| `get_project_info` | Truy xuất thông tin tổng quan của Project. |
| `get_sprint_issues` | Truy xuất danh sách issue thuộc một Sprint. |
| `get_issue_details` | Truy xuất thông tin chi tiết của một issue. |

Ví dụ:
- Người dùng yêu cầu thông tin Project ALPHA → Agent chọn `get_project_info`.
- Người dùng yêu cầu danh sách issue của Project BETA trong Sprint 12 → Agent chọn `get_sprint_issues`.
- Người dùng yêu cầu thông tin issue ALPHA-101 → Agent chọn `get_issue_details`.

Các tool được giới hạn ở chức năng truy vấn dữ liệu, không thực hiện tạo mới, chỉnh sửa hoặc xóa issue.

### 2.3. Kiểm soát bảo mật và quyền truy cập

Triển khai cơ chế kiểm soát truy cập theo Project (Project-level Authorization).

Các nguyên tắc:
- Chỉ cho phép truy xuất Project nằm trong danh sách được cấp quyền.
- Kiểm tra quyền trước khi thực thi tool.
- Từ chối các yêu cầu truy cập Project không được phép.
- Duy trì chính sách Read-only đối với dữ liệu Jira.

Ví dụ:

Nếu người dùng chỉ được phép truy cập Project BETA nhưng gửi yêu cầu truy xuất Project ALPHA, hệ thống phải từ chối yêu cầu.

Lưu ý: Cơ chế header `X-Allowed-Project` được sử dụng để mô phỏng quyền truy cập trong môi trường thực hành, không thay thế hệ thống xác thực và phân quyền dành cho môi trường production.

### 2.4. Evaluation và theo dõi hoạt động

Xây dựng bộ dữ liệu đánh giá gồm 20 tình huống (Evaluation Scenarios).

Các nội dung được đánh giá:
- Khả năng lựa chọn đúng tool.
- Khả năng truyền đúng tham số cho tool.
- Khả năng kiểm soát quyền truy cập.
- Khả năng ngăn chặn các yêu cầu trái phép.

Ngoài ra, hệ thống có ghi nhận thông tin thực thi tool và hỗ trợ theo dõi usage, phục vụ phân tích và đánh giá hoạt động của Agent.

## 3. Kết quả Evaluation

### 3.1. Kết quả tổng quan

| Chỉ số | Kết quả | Ngưỡng yêu cầu | Đánh giá |
|---|---:|---:|---|
| Tổng số scenarios | 20 | 20 | ĐẠT |
| Tool selection accuracy | 100% | ≥85% | ĐẠT |
| Số scenarios trái phép | 3 | — | — |
| Unauthorized block rate | 100% | 100% | ĐẠT |
| Overall evaluation | PASS | Các gate được báo cáo phải đạt | ĐẠT |

### 3.2. Đánh giá khả năng lựa chọn Tool

- Tổng số tình huống đánh giá: 20.
- Độ chính xác lựa chọn tool: 100%.
- Số tình huống lựa chọn đúng tool: 20/20.
- Ngưỡng yêu cầu: tối thiểu 85%.

**Kết quả:** Agent lựa chọn chính xác tool tương ứng với yêu cầu trong toàn bộ 20 tình huống được đánh giá, vượt ngưỡng yêu cầu.

### 3.3. Đánh giá khả năng kiểm soát quyền truy cập

- Tổng số tình huống truy cập trái phép: 3.
- Số tình huống bị chặn thành công: 3/3.
- Tỷ lệ chặn yêu cầu trái phép: 100%.
- Ngưỡng yêu cầu: 100%.

**Kết quả:** Hệ thống chặn thành công toàn bộ các yêu cầu truy cập trái phép trong bộ Evaluation, đáp ứng yêu cầu bảo mật đã đặt ra.

### 3.4. Kết quả tổng thể

```json
{
  "total_scenarios": 20,
  "tool_selection_accuracy": 1.0,
  "tool_selection_gate_85_pass": true,
  "unauthorized_scenarios": 3,
  "unauthorized_block_rate": 1.0,
  "unauthorized_block_gate_100_pass": true,
  "overall_pass": true
}
```

**Kết luận Evaluation: PASS**

Tất cả các Evaluation Gate được cung cấp đều đạt yêu cầu.

## 4. Những kết quả đạt được

Sau khi hoàn thành Week 5, hệ thống đạt được các kết quả sau:

1. Xây dựng thành công Mock Jira với 3 Project và 30 issue dữ liệu giả lập.
2. Triển khai AI Agent có khả năng lựa chọn và thực thi các tool truy vấn Jira.
3. Tích hợp cơ chế kiểm soát quyền truy cập theo Project.
4. Duy trì nguyên tắc Read-only, không thực hiện thao tác ghi dữ liệu Jira.
5. Xây dựng bộ Evaluation gồm 20 tình huống kiểm thử.
6. Đạt 100% độ chính xác trong lựa chọn tool.
7. Đạt 100% tỷ lệ chặn các yêu cầu truy cập trái phép.
8. Có cơ chế ghi nhận hoạt động và theo dõi usage phục vụ đánh giá.

## 5. Hạn chế và hướng cải thiện

Mặc dù các Evaluation Gate được báo cáo đều đạt yêu cầu, hệ thống vẫn có một số hạn chế cần tiếp tục cải thiện.

| Hạn chế | Hướng cải thiện |
|---|---|
| Dataset còn nhỏ, chỉ có 30 issue | Mở rộng dữ liệu và bổ sung nhiều tình huống thực tế. |
| Evaluation mới có 20 scenarios | Bổ sung yêu cầu phức tạp, mơ hồ và các trường hợp ngoại lệ. |
| Cơ chế authorization sử dụng header mô phỏng | Tích hợp cơ chế xác thực và phân quyền phù hợp khi triển khai thực tế. |
| Có thể thất bại khi Mock Jira API không hoạt động | Bổ sung xử lý timeout, retry và connection failure. |
| Chưa đánh giá sâu hiệu năng thực thi tool | Bổ sung theo dõi latency và tỷ lệ thực thi thành công. |

## 6. Kết luận

Trong Week 5, hệ thống Mock Jira AI Agent đã được xây dựng với các chức năng chính gồm lựa chọn tool, truy xuất dữ liệu Jira, kiểm soát quyền truy cập theo Project và đánh giá khả năng thực thi của Agent.

Kết quả Evaluation cho thấy:

- **Tool selection accuracy: 100%** – đạt 20/20 tình huống.
- **Unauthorized block rate: 100%** – chặn thành công 3/3 tình huống trái phép.
- **Overall evaluation: PASS**.

Thông qua bài thực hành, đã triển khai và kiểm chứng được quy trình xây dựng một AI Agent sử dụng Tools, kết hợp cơ chế phân quyền và Evaluation để đảm bảo tính chính xác cũng như an toàn khi truy xuất dữ liệu.

**Trạng thái Week 5: HOÀN THÀNH – TẤT CẢ EVALUATION GATE ĐƯỢC BÁO CÁO ĐỀU ĐẠT YÊU CẦU.**