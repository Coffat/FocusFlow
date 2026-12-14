import { describe, expect, it } from 'vitest';
import { validateEmail } from './email.validator';

describe('Email validation boundary and normalization matrix', () => {
  it.each([63, 64, 65])('checks local-part length %i at its upper boundary', length => {
    const result = validateEmail(`${'a'.repeat(length)}@example.com`);
    expect(result.valid).toBe(length <= 64);
    if (length === 65) {
      expect(result.errorKey).toBe('validation.emailUsernameLength');
    }
  });

  it.each([253, 254, 255])('checks total email length %i independently of label lengths', length => {
    const domain = `${'b'.repeat(63)}.${'c'.repeat(63)}.${'d'.repeat(length - 197)}.com`;
    const email = `${'a'.repeat(64)}@${domain}`;
    expect(email.length).toBe(length);
    expect(validateEmail(email).valid).toBe(length <= 254);
  });

  it('normalizes before applying the length boundary', () => {
    const result = validateEmail('  LEARNER@EXAMPLE.COM  ');
    expect(result).toEqual({ valid: true, cleanEmail: 'learner@example.com' });
  });

  it('falls back when a translator returns its untranslated key', () => {
    const result = validateEmail('', { get: key => key });
    expect(result.message).toBe('Địa chỉ email không được để trống.');
  });
});
