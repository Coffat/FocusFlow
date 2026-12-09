import { HttpErrorResponse } from '@angular/common/http';

export interface NormalizedApiError {
  readonly status: number;
  readonly code: string | null;
  readonly message: string;
  readonly details: unknown;
  readonly correlationId: string | null;
  readonly retryAfterSeconds: number | null;
  readonly isOffline: boolean;
  readonly isTimeout: boolean;
}

export const ERROR_CODE_MESSAGES_VI: Record<string, string> = {
  QUOTA_EXHAUSTED:
    'Bạn đã sử dụng hết hạn mức AI trong chu kỳ này. Vui lòng chờ chu kỳ mới hoặc nâng cấp gói Premium.',
  AI_GATEWAY_TIMEOUT:
    'Hệ thống AI phản hồi quá chậm. Vui lòng thử lại sau ít phút hoặc lập kế hoạch thủ công.',
  AI_RATE_LIMIT_EXCEEDED:
    'Hệ thống AI đang nhận quá nhiều yêu cầu. Vui lòng đợi một lát rồi thử lại.',
  AI_SERVICE_UNAVAILABLE:
    'Dịch vụ AI tạm thời gián đoạn. Vui lòng thử lại sau hoặc tiếp tục thao tác thủ công.',
  AI_SCHEMA_VALIDATION_ERROR:
    'Phản hồi từ AI không đúng định dạng mong đợi. Vui lòng thử tạo lại.',
  VALIDATION_OVERLOAD:
    'Khối lượng học tập vượt quá quỹ thời gian khả dụng. Vui lòng giảm khối lượng hoặc mở rộng khung giờ rảnh.',
  DEPENDENCY_CYCLE_DETECTED:
    'Phát hiện vòng lặp phụ thuộc giữa các công việc. Vui lòng điều chỉnh lại thứ tự phụ thuộc.',
  SOFT_OVERFLOW_CONFIRMATION_REQUIRED:
    'Lịch học vượt nhẹ khung giờ cuối ngày (tối đa 30 phút). Vui lòng xác nhận trước khi áp dụng.',
  STALLED_TASK_REQUIRES_INTERVENTION:
    'Công việc này đã bị dời lịch nhiều lần và cần được can thiệp (cam kết lại, chia nhỏ hoặc đưa vào Hàng chờ).',
  TASK_BLOCKED_BY_PREDECESSOR:
    'Công việc này đang bị chặn bởi công việc tiền đề chưa hoàn thành.',
  TASK_WEEKLY_RESCHEDULE_BUDGET_EXCEEDED:
    'Bạn đã vượt quá giới hạn số lần dời lịch trong tuần cho công việc này.',
  ROADMAP_ALREADY_PAUSED: 'Lộ trình học này hiện đang ở trạng thái tạm dừng.',
  ROADMAP_NOT_PAUSED: 'Lộ trình học này hiện không ở trạng thái tạm dừng.',
  DUPLICATE_WEEKLY_REVIEW: 'Báo cáo tổng kết tuần này đã được tạo trước đó.',
  PAYMENT_METHOD_UNAVAILABLE:
    'Phương thức thanh toán này hiện tạm thời không khả dụng. Vui lòng thử lại sau.',
  PAYMENT_GATEWAY_ERROR:
    'Cổng thanh toán đang gặp sự cố kết nối. Vui lòng thử lại sau ít phút.',
  INVALID_PAYMENT_STATE_TRANSITION:
    'Trạng thái giao dịch thanh toán không hợp lệ để thực hiện thao tác này.',
  BILLING_UNAVAILABLE: 'Dịch vụ thanh toán tạm thời không khả dụng. Vui lòng thử lại sau.',
  BILLING_FORBIDDEN: 'Bạn không có quyền truy cập vào giao dịch thanh toán này.',
  PAYMENT_TRANSACTION_NOT_FOUND: 'Không tìm thấy giao dịch thanh toán yêu cầu.',
  PAYMENT_AMOUNT_MISMATCH:
    'Số tiền thanh toán không khớp với đơn hàng. Vui lòng kiểm tra lại hoặc liên hệ hỗ trợ.',
  REQUEST_TIMEOUT: 'Yêu cầu quá thời gian chờ phản hồi. Vui lòng thử lại.',
  NETWORK_OFFLINE:
    'Không thể kết nối đến máy chủ. Vui lòng kiểm tra kết nối mạng và thử lại.',
  SERVICE_MAINTENANCE:
    'Hệ thống đang bảo trì hoặc tạm quá tải. Vui lòng quay lại sau ít phút.',
};

const HTTP_STATUS_MESSAGES_VI: Record<number, string> = {
  400: 'Yêu cầu không hợp lệ. Vui lòng kiểm tra lại thông tin đã nhập.',
  401: 'Phiên đăng nhập không hợp lệ hoặc đã hết hạn. Vui lòng đăng nhập lại.',
  403: 'Bạn không có quyền thực hiện thao tác này.',
  404: 'Không tìm thấy tài nguyên hoặc dữ liệu yêu cầu.',
  409: 'Dữ liệu đã thay đổi hoặc bị xung đột. Vui lòng tải lại và thử lại.',
  422: 'Dữ liệu nhập chưa hợp lệ. Vui lòng kiểm tra lại các trường thông tin.',
  429: 'Bạn đang gửi quá nhiều yêu cầu. Vui lòng chờ một lát rồi thử lại.',
  500: 'Máy chủ đang gặp sự cố nội bộ. Vui lòng thử lại sau.',
  502: 'Không nhận được phản hồi hợp lệ từ máy chủ. Vui lòng thử lại sau.',
  503: 'Hệ thống tạm thời quá tải hoặc đang bảo trì. Vui lòng thử lại sau.',
  504: 'Hệ thống phản hồi quá thời gian chờ. Vui lòng thử lại sau.',
};

const DEFAULT_FALLBACK_MESSAGE = 'Đã xảy ra lỗi không mong muốn. Vui lòng thử lại.';

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function readNonEmptyString(value: unknown): string | null {
  if (typeof value !== 'string') {
    return null;
  }
  const trimmed = value.trim();
  return trimmed.length > 0 ? trimmed : null;
}

function readNonNegativeNumber(value: unknown): number | null {
  if (typeof value === 'number' && Number.isFinite(value) && value >= 0) {
    return Math.ceil(value);
  }
  if (typeof value === 'string') {
    return parseRetryAfterSeconds(value);
  }
  return null;
}

function isRawAngularHttpMessage(message: string): boolean {
  const trimmed = message.trim();
  return (
    /^Http failure response for /i.test(trimmed) ||
    /^Http failure during parsing for /i.test(trimmed)
  );
}

function isHtmlPayload(value: string): boolean {
  const trimmed = value.trim().toLowerCase();
  return trimmed.startsWith('<!doctype') || trimmed.startsWith('<html');
}

function isRawMachineCode(value: string): boolean {
  return /^[A-Z][A-Z0-9_]{2,}$/.test(value.trim());
}

function extractBodyMessage(
  errorBody: unknown,
  bodyRecord: Record<string, unknown> | null,
  nestedDetail: Record<string, unknown> | null,
): string | null {
  if (bodyRecord) {
    const rawDetail = bodyRecord['detail'];
    if (Array.isArray(rawDetail) && rawDetail.length > 0) {
      const firstError = rawDetail[0];
      const msg =
        typeof firstError === 'string'
          ? firstError
          : isRecord(firstError)
            ? readNonEmptyString(firstError['msg'])
            : null;
      if (msg && !isRawMachineCode(msg)) {
        return msg.replace(/^Value error,\s*/i, '').trim();
      }
    }

    const detailStr = readNonEmptyString(rawDetail);
    if (detailStr && !isRawAngularHttpMessage(detailStr) && !isRawMachineCode(detailStr)) {
      return detailStr;
    }

    if (nestedDetail) {
      const nestedMsg =
        readNonEmptyString(nestedDetail['message']) ??
        readNonEmptyString(nestedDetail['detail']);
      if (nestedMsg && !isRawAngularHttpMessage(nestedMsg) && !isRawMachineCode(nestedMsg)) {
        return nestedMsg;
      }
    }

    const bodyMessage = readNonEmptyString(bodyRecord['message']);
    if (bodyMessage && !isRawAngularHttpMessage(bodyMessage) && !isRawMachineCode(bodyMessage)) {
      return bodyMessage;
    }
  }

  const rawStringBody = readNonEmptyString(errorBody);
  if (
    rawStringBody &&
    !isRawAngularHttpMessage(rawStringBody) &&
    !isHtmlPayload(rawStringBody) &&
    !isRawMachineCode(rawStringBody)
  ) {
    return rawStringBody;
  }

  return null;
}

function appendRetryAfterHint(message: string, retryAfterSeconds: number): string {
  if (retryAfterSeconds <= 0) {
    return message;
  }
  if (/\d+\s*(giây|phút|s\b)/i.test(message)) {
    return message;
  }
  const normalized = message.endsWith('.') ? message : `${message}.`;
  return `${normalized} Vui lòng thử lại sau ${retryAfterSeconds} giây.`;
}

export function parseRetryAfterSeconds(headerValue: string | null): number | null {
  const trimmed = readNonEmptyString(headerValue);
  if (!trimmed) {
    return null;
  }

  if (/^\d+$/.test(trimmed)) {
    const parsedInt = Number.parseInt(trimmed, 10);
    return Number.isFinite(parsedInt) ? Math.max(0, parsedInt) : null;
  }

  const parsedDateMs = Date.parse(trimmed);
  if (!Number.isNaN(parsedDateMs)) {
    const diffSeconds = Math.ceil((parsedDateMs - Date.now()) / 1000);
    return Math.max(0, diffSeconds);
  }

  return null;
}

export function normalizeApiError(
  err: unknown,
  fallback: string = DEFAULT_FALLBACK_MESSAGE,
): NormalizedApiError {
  if (!err) {
    return {
      status: 0,
      code: null,
      message: fallback,
      details: null,
      correlationId: null,
      retryAfterSeconds: null,
      isOffline: false,
      isTimeout: false,
    };
  }

  if (err instanceof Error && err.name === 'TimeoutError') {
    return {
      status: 504,
      code: 'REQUEST_TIMEOUT',
      message: ERROR_CODE_MESSAGES_VI['REQUEST_TIMEOUT'],
      details: null,
      correlationId: null,
      retryAfterSeconds: null,
      isOffline: false,
      isTimeout: true,
    };
  }

  if (err instanceof HttpErrorResponse) {
    const bodyRecord = isRecord(err.error) ? err.error : null;
    const nestedDetail =
      bodyRecord && isRecord(bodyRecord['detail']) ? bodyRecord['detail'] : null;

    const correlationId =
      readNonEmptyString(bodyRecord?.['correlation_id']) ??
      readNonEmptyString(bodyRecord?.['correlationId']) ??
      readNonEmptyString(nestedDetail?.['correlation_id']) ??
      readNonEmptyString(nestedDetail?.['correlationId']) ??
      readNonEmptyString(err.headers?.get('X-Correlation-ID')) ??
      null;

    const retryAfterSeconds =
      parseRetryAfterSeconds(err.headers?.get('Retry-After') ?? null) ??
      readNonNegativeNumber(bodyRecord?.['retry_after_seconds']) ??
      readNonNegativeNumber(bodyRecord?.['retry_after']) ??
      readNonNegativeNumber(nestedDetail?.['retry_after_seconds']) ??
      readNonNegativeNumber(nestedDetail?.['retry_after']) ??
      null;

    if (err.status === 0) {
      return {
        status: 0,
        code: 'NETWORK_OFFLINE',
        message: ERROR_CODE_MESSAGES_VI['NETWORK_OFFLINE'],
        details: null,
        correlationId,
        retryAfterSeconds,
        isOffline: true,
        isTimeout: false,
      };
    }

    let code =
      readNonEmptyString(bodyRecord?.['code']) ??
      readNonEmptyString(nestedDetail?.['code']) ??
      readNonEmptyString(bodyRecord?.['error_code']) ??
      null;

    if (!code && err.status === 503 && err.headers?.get('X-Maintenance-Mode') === 'true') {
      code = 'SERVICE_MAINTENANCE';
    }

    const details: unknown =
      bodyRecord?.['details'] ??
      nestedDetail ??
      (Array.isArray(bodyRecord?.['detail']) ? bodyRecord['detail'] : null);

    const rawBodyMessage = extractBodyMessage(err.error, bodyRecord, nestedDetail);
    const mappedCodeMessage = code ? ERROR_CODE_MESSAGES_VI[code] : undefined;
    const statusMessage = HTTP_STATUS_MESSAGES_VI[err.status];

    let message = rawBodyMessage ?? mappedCodeMessage ?? statusMessage ?? fallback;
    if (err.status === 429 && retryAfterSeconds !== null) {
      message = appendRetryAfterHint(message, retryAfterSeconds);
    }

    return {
      status: err.status,
      code,
      message,
      details,
      correlationId,
      retryAfterSeconds,
      isOffline: false,
      isTimeout: err.status === 504 || code === 'REQUEST_TIMEOUT' || code === 'AI_GATEWAY_TIMEOUT',
    };
  }

  return {
    status: 0,
    code: null,
    message: fallback,
    details: null,
    correlationId: null,
    retryAfterSeconds: null,
    isOffline: false,
    isTimeout: false,
  };
}
