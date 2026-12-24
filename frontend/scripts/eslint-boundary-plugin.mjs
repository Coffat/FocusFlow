import path from 'node:path';

const APP_MARKER = '/src/app/';

const PATH_ALIASES = [
  { prefix: '@core/', target: 'core/' },
  { prefix: '@shared/', target: 'shared/' },
  { prefix: '@layout/', target: 'layout/' },
  { prefix: '@features/', target: 'features/' },
];

const REVERSE_RESTRICTED_LAYERS = new Set(['core', 'shared', 'layout']);

const ALLOWED_CROSS_SLICE_EXACT = new Map([
  // Controlled architectural exception (2026-12-24): dashboard may import roadmaps via public-api.ts only
  ['dashboard', new Set(['features/roadmaps/public-api'])],
]);

function toPosix(filePath) {
  return filePath.replace(/\\/g, '/');
}

function getRelToApp(filename) {
  const posix = toPosix(filename);
  const idx = posix.lastIndexOf(APP_MARKER);
  if (idx === -1) return null;
  return posix.slice(idx + APP_MARKER.length);
}

function stripTsExtension(relPath) {
  return relPath
    .replace(/\.d\.ts$/, '')
    .replace(/\.(?:ts|tsx|mts|cts|js|mjs|cjs)$/, '')
    .replace(/\/index$/, '');
}

/**
 * Resolves a module specifier to a normalized POSIX path relative to `src/app/`.
 * Returns `null` for external packages or paths outside `src/app/`.
 */
export function resolveSpecifierToAppPath(fileRelToApp, specifier) {
  if (typeof specifier !== 'string' || specifier.length === 0) return null;

  for (const { prefix, target } of PATH_ALIASES) {
    if (specifier.startsWith(prefix)) {
      const normalized = path.posix.normalize(target + specifier.slice(prefix.length));
      if (normalized.startsWith('..')) return null;
      return stripTsExtension(normalized);
    }
  }

  if (specifier.startsWith('.')) {
    const fileDir = path.posix.dirname(fileRelToApp);
    const normalized = path.posix.normalize(path.posix.join(fileDir, specifier));
    if (normalized.startsWith('..')) return null;
    return stripTsExtension(normalized);
  }

  return null;
}

function extractStaticSpecifier(sourceNode) {
  if (!sourceNode) return null;
  if (sourceNode.type === 'Literal' && typeof sourceNode.value === 'string') {
    return sourceNode.value;
  }
  if (
    sourceNode.type === 'TemplateLiteral' &&
    sourceNode.expressions.length === 0 &&
    sourceNode.quasis.length === 1
  ) {
    return sourceNode.quasis[0].value.cooked ?? sourceNode.quasis[0].value.raw;
  }
  return null;
}

function isLegacyPath(targetRelToApp) {
  return (
    targetRelToApp === 'constant' ||
    targetRelToApp.startsWith('constant/') ||
    targetRelToApp === 'models' ||
    targetRelToApp.startsWith('models/') ||
    targetRelToApp === 'shared/components' ||
    targetRelToApp.startsWith('shared/components/')
  );
}

const enforceBoundariesRule = {
  meta: {
    type: 'problem',
    docs: {
      description:
        'Enforce FocusFlow frontend layer, legacy-path, and feature-slice boundaries using resolved paths for static imports, re-exports, and dynamic import().',
    },
    schema: [],
    messages: {
      forbiddenLegacyPath:
        "Đường dẫn legacy '{{specifier}}' (đích '{{target}}') đã bị gỡ bỏ; dùng @core/*, @shared/ui/* hoặc @layout/*.",
      forbiddenReverseLayer:
        "Tầng '{{sourceLayer}}' không được phụ thuộc ngược vào '{{target}}' (via '{{specifier}}').",
      forbiddenCrossSlice:
        "Feature '{{ownSlice}}' không được import xuyên nội bộ sang '{{targetSlice}}' ('{{target}}'); dùng @core/*, @shared/* hoặc public-api được phép.",
    },
  },
  create(context) {
    const fileRelToApp = getRelToApp(context.filename);
    if (!fileRelToApp) return {};

    const sourceParts = fileRelToApp.split('/');
    const sourceTop = sourceParts[0];
    const ownSlice = sourceTop === 'features' && sourceParts.length >= 2 ? sourceParts[1] : null;

    function checkSourceNode(sourceNode) {
      const specifier = extractStaticSpecifier(sourceNode);
      if (!specifier) return;

      const target = resolveSpecifierToAppPath(fileRelToApp, specifier);
      if (!target) return;

      // 1. Legacy paths forbidden everywhere under src/app
      if (isLegacyPath(target)) {
        context.report({
          node: sourceNode,
          messageId: 'forbiddenLegacyPath',
          data: { specifier, target },
        });
        return;
      }

      // 2. core / shared / layout must not depend on features/*
      if (REVERSE_RESTRICTED_LAYERS.has(sourceTop) && target.startsWith('features/')) {
        context.report({
          node: sourceNode,
          messageId: 'forbiddenReverseLayer',
          data: { sourceLayer: sourceTop, target, specifier },
        });
        return;
      }

      // 3. Cross-feature boundary check
      if (ownSlice && target.startsWith('features/')) {
        const targetParts = target.split('/');
        const targetSlice = targetParts[1];
        if (targetSlice && targetSlice !== ownSlice) {
          const allowedTargets = ALLOWED_CROSS_SLICE_EXACT.get(ownSlice);
          if (allowedTargets && allowedTargets.has(target)) {
            return;
          }
          context.report({
            node: sourceNode,
            messageId: 'forbiddenCrossSlice',
            data: { ownSlice, targetSlice, target },
          });
        }
      }
    }

    return {
      ImportDeclaration(node) {
        checkSourceNode(node.source);
      },
      ExportNamedDeclaration(node) {
        if (node.source) checkSourceNode(node.source);
      },
      ExportAllDeclaration(node) {
        checkSourceNode(node.source);
      },
      ImportExpression(node) {
        checkSourceNode(node.source);
      },
    };
  },
};

export const focusflowBoundaryPlugin = {
  rules: {
    'enforce-boundaries': enforceBoundariesRule,
  },
};
