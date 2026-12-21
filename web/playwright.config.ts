import { defineConfig } from '@playwright/test'
const port = 18612
const baseURL = 'http://127.0.0.1:' + port
const python = process.platform === 'win32' ? '.venv\\Scripts\\python.exe' : '.venv/bin/python'
export default defineConfig({
  testDir: './tests',
  reporter: 'line',
  timeout: 40000,
  expect: { timeout: 6000 },
  workers: 2,
  fullyParallel: true,
  use: {
    baseURL,
    locale: 'zh-CN',
    channel: process.env.PW_BROWSER || (process.platform === 'win32' ? 'msedge' : undefined),
    viewport: { width: 1366, height: 900 },
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  webServer: {
    command: python + ' tests/browser_server.py',
    cwd: '..',
    url: baseURL + '/api/health',
    timeout: 30000,
    reuseExistingServer: false,
  },
})
