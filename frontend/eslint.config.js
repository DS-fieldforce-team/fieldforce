// @ts-check
const eslint = require('@eslint/js');
const { defineConfig } = require('eslint/config');
const tseslint = require('typescript-eslint');
const angular = require('angular-eslint');

module.exports = defineConfig([
  {
    files: ['**/*.ts'],
    extends: [
      eslint.configs.recommended,
      tseslint.configs.recommended,
      tseslint.configs.stylistic,
      angular.configs.tsRecommended,
    ],
    processor: angular.processInlineTemplates,
    rules: {
      // cookie login only works on relative URLs (CONTRIBUTING §7)
      'no-restricted-syntax': [
        'error',
        {
          selector: 'Literal[value=/^http:\\/\\/(localhost|127\\.0\\.0\\.1)/]',
          message: "Call the API with relative '/api' URLs.",
        },
        {
          selector: 'TemplateElement[value.raw=/^http:\\/\\/(localhost|127\\.0\\.0\\.1)/]',
          message: "Call the API with relative '/api' URLs.",
        },
      ],
      '@angular-eslint/prefer-on-push-component-change-detection': 'error',
      '@angular-eslint/directive-selector': [
        'error',
        {
          type: 'attribute',
          prefix: 'app',
          style: 'camelCase',
        },
      ],
      '@angular-eslint/component-selector': [
        'error',
        {
          type: 'element',
          prefix: 'app',
          style: 'kebab-case',
        },
      ],
    },
  },
  {
    files: ['**/*.html'],
    extends: [angular.configs.templateRecommended, angular.configs.templateAccessibility],
    rules: {},
  },
]);
