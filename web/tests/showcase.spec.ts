import { test, expect } from '@playwright/test'

// 预览仅使用临时服务、题库原题和示例回答，绝不从真实练习中生成截图。
test('完整专项练习、复盘分数和弱项重练', async ({ page }) => {
  await page.clock.install()
  await page.setViewportSize({ width: 1440, height: 980 })
  async function capture(name: string) {
    if (process.env.ISLAND_SCREENSHOTS !== '1') return
    await page.evaluate(async () => {
      await document.fonts.ready
      await Promise.all(Array.from(document.images, (image) => image.decode()))
    })
    await page.screenshot({ path: '../docs/' + name + '.png', animations: 'disabled', caret: 'hide' })
  }
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  await page.goto('/')
  await expect(page.locator('.hero')).toBeVisible()
  await expect(page.locator('.career-block')).toContainText('22 个方向 · 644 题')
  await capture('home')
  const headers = { 'X-Interview-Island': '1' }
  const response = await page.request.post('/api/runs', {
    headers,
    data: { kind: 'practice', qids: [14, 13, 15] },
  })
  expect(response.ok()).toBe(true)
  const run = await response.json()
  await page.goto('/#session/' + run.id)
  await expect(page.locator('h1')).toContainText('数据库索引')
  await capture('practice')
  const examples = [
    '数据库索引就像目录，可以提高查询速度。我觉得索引不会占用额外空间，索引越多写入越快。',
    'GET 常用于读取，POST 用于提交数据。例如 GET 可用 URL 参数查询订单，POST 可在请求体中提交新订单。GET 具有幂等语义，POST 通常不保证幂等。',
    '2xx 表示成功，例如 200。4xx 通常是客户端问题，404 表示资源没找到。5xx 表示服务端未能正常处理。',
  ]
  for (const [index, answer] of examples.entries()) {
    await page.locator('#answer').fill(answer)
    // 推进浏览器测试时钟，验证答题总时长与跨分钟的显示。
    await page.clock.runFor([42000, 53000, 36000][index])
    await button('提交回答').click()
    await expect(page.locator('.answer-back')).toContainText(answer)
    await button(index === 2 ? '查看本场报告' : '继续下一题').click()
  }
  await expect(page.locator('.report-item')).toHaveCount(3)
  await expect(page.locator('.report-overview')).toContainText('1 题建议再练')
  await expect(page.locator('.report-overview')).toContainText('用时 2 分')
  await expect(page.locator('.coaching')).toContainText('存储空间')
  await capture('report')
  await button('重练 1 道弱项').click()
  await expect(page.locator('h1')).toContainText('数据库索引')
  await expect(page.locator('.qnumber')).toContainText('第 1 / 1 题')
})
