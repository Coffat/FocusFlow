import { ChangeDetectionStrategy, Component, output, signal } from '@angular/core';

@Component({
  selector: 'ff-demo-proof',
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrls: ['../shared/demo.scss', './demo-proof.component.scss'],
  
  templateUrl: './demo-proof.component.html',
})
export class DemoProofComponent {
  readonly next = output<void>();
  readonly index = signal(0);
  readonly confidence = signal(75);
  readonly answers = signal(['', '', '']);
  readonly questions = [
    { prompt: 'Vì sao phần nghiệp vụ không nên phụ thuộc vào cơ sở dữ liệu?', key: 'Có thể thay cách lưu trữ mà vẫn giữ nguyên quy tắc nghiệp vụ.', hint: 'Thử thay PostgreSQL bằng bộ nhớ khi viết kiểm thử.' },
    { prompt: 'Cổng giao tiếp đóng vai trò gì?', key: 'Cổng mô tả thao tác nghiệp vụ cần dùng, độc lập với cách triển khai.', hint: 'Viết giao diện tìm bài học theo mã.' },
    { prompt: 'Bộ chuyển đổi kết nối với cổng như thế nào?', key: 'Bộ chuyển đổi triển khai cổng và chuyển đổi dữ liệu của hệ thống bên ngoài.', hint: 'Phân biệt dữ liệu trả về từ SQL và đối tượng nghiệp vụ.' },
  ];

  update(answer: string): void {
    this.answers.update(items => items.map((value, i) => i === this.index() ? answer : value));
  }
}
