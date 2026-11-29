import { HttpErrorResponse } from '@angular/common/http';
import { normalizeApiError } from '../api/error-messages';

export function parseHttpErrorMessage(
  err: HttpErrorResponse | unknown,
  fallback: string = 'Đã có lỗi xảy ra. Vui lòng thử lại.',
): string {
  return normalizeApiError(err, fallback).message;
}
