import angular from 'angular-eslint';
import tseslint from 'typescript-eslint';
import { focusflowBoundaryPlugin } from './scripts/eslint-boundary-plugin.mjs';

export default tseslint.config(
  {
    files: ['src/**/*.ts'],
    extends: [...angular.configs.tsRecommended],
    processor: angular.processInlineTemplates,
    plugins: {
      focusflow: focusflowBoundaryPlugin,
    },
    rules: {
      'focusflow/enforce-boundaries': 'error',
    },
  },
  {
    files: ['src/**/*.html'],
    extends: [...angular.configs.templateRecommended],
  },
);
