import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';

export type ColorMap = Record<string, string>;

@Injectable({
  providedIn: 'root',
})
export class ColorService {
  private readonly http = inject(HttpClient);

  async loadColors() {
    try {
      const palette = await firstValueFrom(
        this.http.get<ColorMap>('/assets/color/palette.json'),
      );
      const light = await firstValueFrom(
        this.http.get<ColorMap>('/assets/color/light.json'),
      );

      const paletteLines: string[] = [];
      const lightLines: string[] = [];

      for (const [key, value] of Object.entries(palette)) {
        paletteLines.push(`  --${key}: ${value};`);
        const rgb = this.hexToRgb(value);
        if (rgb.length > 0) {
          paletteLines.push(`  --${key}-rgb: ${rgb};`);
        }
      }

      for (const [key, value] of Object.entries(light)) {
        lightLines.push(`  --${key}: ${value};`);
        if (value.startsWith('#')) {
          const rgb = this.hexToRgb(value);
          if (rgb.length > 0) {
            lightLines.push(`  --${key}-rgb: ${rgb};`);
          }
        } else if (value.startsWith('var(--') && value.endsWith(')')) {
          const referencedKey = value.slice(6, -1);
          const rawHex = palette[referencedKey] || '';
          if (rawHex.length > 0) {
            const rgb = this.hexToRgb(rawHex);
            if (rgb.length > 0) {
              lightLines.push(`  --${key}-rgb: ${rgb};`);
            }
          }
        }
      }

      // Scope light semantic overrides to non-dark mode so `.dark` / `.dark-mode` variables take precedence cleanly.
      const styleId = 'ff-theme-tokens';
      let styleEl = document.getElementById(styleId) as HTMLStyleElement | null;
      if (!styleEl) {
        styleEl = document.createElement('style');
        styleEl.id = styleId;
        document.head.appendChild(styleEl);
      }
      styleEl.textContent = [
        `:root {\n${paletteLines.join('\n')}\n}`,
        `:root:not(.dark):not(.dark-mode) {\n${lightLines.join('\n')}\n}`,
      ].join('\n');
    } catch (_error) {
      // Stylesheet fallback already defined in styles.scss
    }
  }

  hexToRgb(hex: string): string {
    const cleanHex = hex.replace('#', '').trim();
    if (cleanHex.length === 6) {
      const r = parseInt(cleanHex.substring(0, 2), 16);
      const g = parseInt(cleanHex.substring(2, 4), 16);
      const b = parseInt(cleanHex.substring(4, 6), 16);
      if (!isNaN(r) && !isNaN(g) && !isNaN(b)) {
        return `${r}, ${g}, ${b}`;
      }
    } else if (cleanHex.length === 3) {
      const r = parseInt(cleanHex[0] + cleanHex[0], 16);
      const g = parseInt(cleanHex[1] + cleanHex[1], 16);
      const b = parseInt(cleanHex[2] + cleanHex[2], 16);
      if (!isNaN(r) && !isNaN(g) && !isNaN(b)) {
        return `${r}, ${g}, ${b}`;
      }
    }
    return '';
  }
}
