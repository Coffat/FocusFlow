// Chạy sau `ng build`: sinh HTML riêng cho từng trang công khai, app-shell (noindex),
// robots.txt và sitemap.xml từ src/app/core/constants/seo-pages.json.
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const dist = join(root, 'dist/focusflow-frontend/browser');
const seo = JSON.parse(readFileSync(join(root, 'src/app/core/constants/seo-pages.json'), 'utf8'));
const source = readFileSync(join(dist, 'index.html'), 'utf8');

const escapeHtml = (text) =>
  text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const absolute = (path) => seo.siteUrl + path;

const MARKER = 'data-seo-generated';
const TITLE = /<title>[^<]*<\/title>/;
const APP_ROOT = '<app-root></app-root>';
if (source.includes(MARKER)) {
  throw new Error('dist đã được xử lý; chạy lại `ng build` trước khi sinh trang SEO.');
}
if (!TITLE.test(source) || !source.includes(APP_ROOT)) {
  throw new Error('index.html thiếu <title> hoặc <app-root></app-root>.');
}

function structuredData() {
  const home = seo.pages.find((page) => page.path === '/');
  const organizationId = absolute('/#organization');
  const graph = [
    {
      '@type': 'Organization',
      '@id': organizationId,
      name: seo.siteName,
      url: absolute('/'),
      logo: absolute('/logo-512.png'),
    },
    {
      '@type': 'WebSite',
      name: seo.siteName,
      url: absolute('/'),
      inLanguage: 'vi',
      publisher: { '@id': organizationId },
    },
    {
      '@type': 'WebApplication',
      name: seo.siteName,
      url: absolute('/'),
      description: home.description,
      applicationCategory: 'EducationalApplication',
      operatingSystem: 'Web',
      inLanguage: 'vi',
      offers: { '@type': 'Offer', price: '0', priceCurrency: 'VND' },
    },
  ];
  const json = JSON.stringify({ '@context': 'https://schema.org', '@graph': graph });
  return `<script type="application/ld+json">${json.replace(/</g, '\\u003c')}</script>`;
}

function render(title, headTags, body = '') {
  // Dùng hàm thay thế để ký tự `$` trong nội dung không bị hiểu là mẫu.
  return source
    .replace(TITLE, () => [`<title>${escapeHtml(title)}</title>`, ...headTags].join('\n  '))
    .replace(APP_ROOT, () => APP_ROOT + body);
}

function renderPage(page) {
  const title = escapeHtml(page.title);
  const description = escapeHtml(page.description);
  const url = absolute(page.path);
  const image = absolute(seo.ogImage);
  const head = [
    `<meta name="description" content="${description}" ${MARKER}>`,
    '<meta name="robots" content="index, follow, max-image-preview:large">',
    `<link rel="canonical" href="${url}">`,
    '<meta property="og:type" content="website">',
    `<meta property="og:site_name" content="${seo.siteName}">`,
    '<meta property="og:locale" content="vi_VN">',
    `<meta property="og:title" content="${title}">`,
    `<meta property="og:description" content="${description}">`,
    `<meta property="og:url" content="${url}">`,
    `<meta property="og:image" content="${image}">`,
    '<meta property="og:image:width" content="1200">',
    '<meta property="og:image:height" content="630">',
    `<meta property="og:image:alt" content="${escapeHtml(seo.ogImageAlt)}">`,
    '<meta name="twitter:card" content="summary_large_image">',
    ...(page.path === '/' ? [structuredData()] : []),
  ];
  const links = seo.pages
    .map((item) => `<li><a href="${item.path}">${escapeHtml(item.label)}</a></li>`)
    .join('');
  const noscript =
    `\n  <noscript><main><h1>${escapeHtml(page.heading)}</h1><p>${description}</p>` +
    `<p>Hãy bật JavaScript để sử dụng FocusFlow.</p><nav><ul>${links}</ul></nav></main></noscript>`;
  return render(page.title, head, noscript);
}

for (const page of seo.pages) {
  const file = page.path === '/' ? 'index.html' : `${page.path.slice(1)}.html`;
  writeFileSync(join(dist, file), renderPage(page));
}
writeFileSync(
  join(dist, 'app-shell.html'),
  render(seo.defaultTitle, [`<meta name="robots" content="noindex" ${MARKER}>`]),
);

// Không Disallow các route riêng tư: Google phải tải được trang mới đọc được `noindex`.
writeFileSync(join(dist, 'robots.txt'), `User-agent: *\nAllow: /\n\nSitemap: ${absolute('/sitemap.xml')}\n`);

const urls = seo.pages.map((page) => `  <url><loc>${absolute(page.path)}</loc></url>`).join('\n');
writeFileSync(
  join(dist, 'sitemap.xml'),
  `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls}\n</urlset>\n`,
);
console.log(`Đã sinh ${seo.pages.length} trang công khai, app-shell.html, robots.txt và sitemap.xml.`);
