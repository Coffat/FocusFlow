import { HttpErrorResponse } from '@angular/common/http';
import { TimeoutError } from 'rxjs';
import { parseHttpErrorMessage } from './error-parser.util';

describe('ErrorParserUtil', () => {
  it('should return fallback message when error is null or undefined', () => {
    expect(parseHttpErrorMessage(null, 'Fallback error')).toBe('Fallback error');
    expect(parseHttpErrorMessage(undefined, 'Fallback error')).toBe('Fallback error');
  });

  it('should extract error message from FastAPI 422 detail array and strip Value error prefix', () => {
    const errorResponse = new HttpErrorResponse({
      error: {
        detail: [
          {
            loc: ['body', 'password'],
            msg: 'Value error, Mật khẩu phải chứa ít nhất 1 chữ số.',
            type: 'value_error',
          },
        ],
      },
      status: 422,
      statusText: 'Unprocessable Entity',
    });

    const parsed = parseHttpErrorMessage(errorResponse);
    expect(parsed).toBe('Mật khẩu phải chứa ít nhất 1 chữ số.');
  });

  it('should extract string detail message from HttpErrorResponse', () => {
    const errorResponse = new HttpErrorResponse({
      error: {
        detail: 'Invalid credentials. Please verify your email and password.',
      },
      status: 401,
      statusText: 'Unauthorized',
    });

    const parsed = parseHttpErrorMessage(errorResponse);
    expect(parsed).toBe('Invalid credentials. Please verify your email and password.');
  });

  it('should extract error.message when detail is absent', () => {
    const errorResponse = new HttpErrorResponse({
      error: {
        message: 'Custom server error message',
      },
      status: 500,
    });

    expect(parseHttpErrorMessage(errorResponse)).toBe('Custom server error message');
  });

  it('should return friendly Vietnamese message on 503 without leaking raw Angular Http failure response', () => {
    const errorResponse = new HttpErrorResponse({
      status: 503,
      statusText: 'Service Unavailable',
      url: 'http://localhost:8000/api/v1/roadmaps',
    });

    const parsed = parseHttpErrorMessage(errorResponse, 'Default fallback');
    expect(parsed).not.toContain('Http failure response');
    expect(parsed).toContain('bảo trì');
  });

  it('should return friendly timeout message for RxJS TimeoutError', () => {
    const parsed = parseHttpErrorMessage(new TimeoutError());
    expect(parsed).toContain('quá thời gian chờ');
  });

  it('should return friendly offline message when status is 0', () => {
    const errorResponse = new HttpErrorResponse({
      status: 0,
      statusText: 'Unknown Error',
    });

    const parsed = parseHttpErrorMessage(errorResponse);
    expect(parsed).toContain('Không thể kết nối đến máy chủ');
    expect(parsed).not.toContain('Http failure response');
  });
});
