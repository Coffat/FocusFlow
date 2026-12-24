import angular from 'angular-eslint';
import tseslint from 'typescript-eslint';

const FEATURE_SLICES = [
  'admin',
  'analytics',
  'auth',
  'billing',
  'dashboard',
  'errors',
  'marketing',
  'notifications',
  'profile',
  'roadmaps',
  'schedule',
  'settings',
  'tasks',
  'workspace',
];

function buildSliceBoundaryConfigs() {
  return FEATURE_SLICES.map((slice) => {
    const otherSlices = FEATURE_SLICES.filter((s) => s !== slice);
    const forbiddenPatterns = otherSlices.flatMap((other) => {
      // Controlled architectural exception: dashboard may import roadmaps via public-api.ts only
      if (slice === 'dashboard' && other === 'roadmaps') {
        return [
          `@features/roadmaps/*`,
          `!@features/roadmaps/public-api`,
          `**/features/roadmaps/**`,
          `../**/roadmaps/**`,
        ];
      }
      return [
        `@features/${other}`,
        `@features/${other}/*`,
        `**/features/${other}/**`,
        `../${other}/**`,
        `../../${other}/**`,
        `../../../${other}/**`,
        `../../../../${other}/**`,
      ];
    });

    return {
      files: [`src/app/features/${slice}/**/*.ts`],
      rules: {
        'no-restricted-imports': [
          'error',
          {
            patterns: [
              {
                group: forbiddenPatterns,
                message:
                  'Không import xuyên nội bộ giữa các feature slice; dùng @core/*, @shared/* hoặc public-api được phép.',
              },
            ],
          },
        ],
      },
    };
  });
}

export default tseslint.config(
  {
    files: ['src/**/*.ts'],
    extends: [...angular.configs.tsRecommended],
    processor: angular.processInlineTemplates,
    rules: {
      'no-restricted-imports': [
        'error',
        {
          patterns: [
            {
              group: ['**/constant/api.constant*', '**/models/auth.interface*', '**/shared/components/**'],
              message: 'Đường dẫn legacy đã bị gỡ bỏ; dùng @core/*, @shared/ui/* hoặc @layout/*.',
            },
          ],
        },
      ],
    },
  },
  {
    files: ['src/app/core/**/*.ts', 'src/app/shared/**/*.ts', 'src/app/layout/**/*.ts'],
    rules: {
      'no-restricted-imports': [
        'error',
        {
          patterns: [
            {
              group: ['@features/*', '**/features/**'],
              message: 'Tầng core/shared/layout không được phụ thuộc ngược vào features/*.',
            },
          ],
        },
      ],
    },
  },
  ...buildSliceBoundaryConfigs(),
  {
    files: ['src/**/*.html'],
    extends: [...angular.configs.templateRecommended],
  },
);
