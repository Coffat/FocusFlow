import { Component } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Title } from '@angular/platform-browser';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { beforeEach, describe, expect, it } from 'vitest';
import seo from '../constants/seo-pages.json';
import { SeoService } from './seo.service';

@Component({ template: '' })
class StubComponent {}

const metaContent = (selector: string): string | null | undefined =>
  document.head.querySelector(selector)?.getAttribute('content');
const canonical = (): string | null | undefined =>
  document.head.querySelector('link[rel="canonical"]')?.getAttribute('href');

describe('SeoService', () => {
  let harness: RouterTestingHarness;

  beforeEach(async () => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([
          { path: 'gia', redirectTo: 'pricing' },
          { path: '**', component: StubComponent },
        ]),
      ],
    });
    TestBed.inject(SeoService).init();
    harness = await RouterTestingHarness.create();
  });

  it('sets title, description and a canonical without query string on public pages', async () => {
    await harness.navigateByUrl('/pricing?utm_source=x#top');
    const pricing = seo.pages.find((page) => page.path === '/pricing');

    expect(document.title).toBe(pricing?.title);
    expect(metaContent('meta[name="description"]')).toBe(pricing?.description);
    expect(metaContent('meta[property="og:url"]')).toBe(`${seo.siteUrl}/pricing`);
    expect(metaContent('meta[name="robots"]')).toContain('index, follow');
    expect(canonical()).toBe(`${seo.siteUrl}/pricing`);
  });

  it('uses the URL after redirects', async () => {
    await harness.navigateByUrl('/gia');
    expect(canonical()).toBe(`${seo.siteUrl}/pricing`);
  });

  it('marks private and unknown routes noindex, then restores indexing', async () => {
    await harness.navigateByUrl('/dashboard');
    expect(document.title).toBe(seo.defaultTitle);
    expect(metaContent('meta[name="robots"]')).toBe('noindex');
    expect(canonical()).toBeUndefined();

    await harness.navigateByUrl('/faq');
    expect(metaContent('meta[name="robots"]')).toContain('index, follow');
    expect(document.head.querySelectorAll('link[rel="canonical"]')).toHaveLength(1);
    expect(document.head.querySelectorAll('meta[name="robots"]')).toHaveLength(1);
  });

  it('keeps a title set by the page when only the query string changes', async () => {
    await harness.navigateByUrl('/workspace');
    TestBed.inject(Title).setTitle('24:59 • FocusFlow');
    await TestBed.inject(Router).navigateByUrl('/workspace?panel=notes');
    expect(document.title).toBe('24:59 • FocusFlow');
  });
});

describe('seo-pages.json', () => {
  it('has unique paths, titles and descriptions of a length search results can show', () => {
    for (const key of ['path', 'title', 'description'] as const) {
      expect(new Set(seo.pages.map((page) => page[key])).size).toBe(seo.pages.length);
    }
    for (const page of seo.pages) {
      expect(page.title.length).toBeLessThanOrEqual(65);
      expect(page.description.length).toBeGreaterThanOrEqual(80);
      expect(page.description.length).toBeLessThanOrEqual(160);
    }
  });
});
