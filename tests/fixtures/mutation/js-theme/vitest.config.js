import { defineConfig } from 'vitest/config';

export default defineConfig({
  test: {
    include: ['asset/js/**/*.test.js'],
  },
});
