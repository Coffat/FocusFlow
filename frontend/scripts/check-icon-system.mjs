import { readFileSync, readdirSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const sourceRoot = fileURLToPath(new URL('../src/', import.meta.url));
const authenticatedScope =
  /^app\/(?:features\/(?:dashboard|roadmaps|workspace|schedule|tasks|analytics|profile|settings|billing|notifications|admin)|layout\/main-layout)\//;

const globalRules = [
  {
    name: 'no-material-symbols',
    test: (content) =>
      /material-symbols-outlined|fonts\.googleapis\.com\/css2\?family=Material\+Symbols/.test(
        content,
      ),
  },
];

const authenticatedRules = [
  {
    name: 'no-legacy-ff-icon',
    test: (content) => /<ff-icon\b/.test(content),
  },
  {
    name: 'no-primeicons',
    test: (content) => /\bpi\s+pi-[a-z0-9-]+/.test(content),
  },
  {
    name: 'no-absolute-on-lucide-icon',
    test: (content) => {
      const tags = content.match(/<lucide-icon\b[^>]*>/g);
      if (!tags) return false;
      return tags.some((tag) =>
        /\b(?:class|\[class\]|\[ngClass\])\s*=\s*(?:"[^"]*\babsolute\b[^"]*"|'[^']*\babsolute\b[^']*')|\[class\.absolute\]/.test(
          tag,
        ),
      );
    },
  },
];

const failures = [];

function scan(directory) {
  for (const entry of readdirSync(directory, { withFileTypes: true })) {
    const filePath = join(directory, entry.name);
    if (entry.isDirectory()) {
      scan(filePath);
    } else if (/\.(?:html|scss|css|ts)$/.test(entry.name) && !entry.name.endsWith('.spec.ts')) {
      const relPath = relative(sourceRoot, filePath).replaceAll('\\', '/');
      const content = readFileSync(filePath, 'utf8');
      const rules = authenticatedScope.test(relPath)
        ? [...globalRules, ...authenticatedRules]
        : globalRules;

      for (const rule of rules) {
        if (rule.test(content)) {
          failures.push({ file: `src/${relPath}`, rule: rule.name });
        }
      }
    }
  }
}

scan(sourceRoot);
if (failures.length) {
  const details = failures.map(({ file, rule }) => `  [${rule}] ${file}`).join('\n');
  console.error(`Icon system check failed (${failures.length}):\n${details}`);
  process.exitCode = 1;
} else {
  console.log('Icon system check passed.');
}
