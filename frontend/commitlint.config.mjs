// Conventional Commits, header of at most 72 characters (CONTRIBUTING section 1).
export default {
  extends: ['@commitlint/config-conventional'],
  rules: { 'header-max-length': [2, 'always', 72] },
};
