import { test, expect, type Page } from '@playwright/test'

async function fits(page: Page) {
  const failures = await page.evaluate(() => {
    const doc = document.documentElement
    const errors = [] as string[]
    if (doc.scrollWidth > doc.clientWidth + 1) errors.push('page ' + doc.scrollWidth + '>' + doc.clientWidth)
    for (const item of document.querySelectorAll<HTMLElement>(
      'header, main, .page-title, .card, .profile, .modal-body, .room-nav, .modal-actions, .hero, .metric-body, .qrow, .hero-form, .report-nav, .bank-choose,.feedback, .tag-group, .row.between',
    )) {
      if (item.offsetWidth && item.scrollWidth > item.clientWidth + 2)
        errors.push(item.className + ' ' + item.scrollWidth + '>' + item.clientWidth)
    }
    const hero = document.querySelector('.hero')?.getBoundingClientRect()
    if (hero) {
      for (const control of document.querySelectorAll('.hero h1,.hero-form button,.hero-input')) {
        const box = control.getBoundingClientRect()
        if (box.x < hero.x || box.right > hero.right || box.bottom > hero.bottom)
          errors.push('首页控件越界 ' + control.className)
      }
    }
    return errors
  })
  expect.soft(failures, page.url() + ' ' + page.viewportSize()?.width).toEqual([])
}

for (const size of [320, 360, 390, 650, 800, 900, 1050, 1280, 1440]) {
  test('界面宽度 ' + size, async ({ page }) => {
    await page.setViewportSize({ width: size, height: size < 650 ? 812 : 896 })
    await page.goto('/')
    await expect(page.locator('.hero')).toBeVisible()
    await fits(page)
    await page.locator('.hero-role').click()
    await page.locator('.role-grid').waitFor()
    await fits(page)
    await page.locator('.role-grid button').filter({ hasText: '机器学习算法' }).click()
    await fits(page)
    for (const route of ['setup', 'resume', 'bank', 'review', 'records']) {
      await page.goto('/#' + route)
      await expect(page.locator('main h1')).toBeVisible()
      await fits(page)
    }
    await page.goto('/#bank')
    await page.locator('.qopen').first().click()
    await page.getByRole('button', { name: '查看参考要点' }).click()
    await fits(page)
    await page.getByRole('button', { name: '练习这道题' }).click()
    await page.waitForSelector('#answer')
    await fits(page)
    await page.fill('#answer', '我的回答包含待验证的问题和数据。'.repeat(7))
    await page.getByRole('button', { name: '提交回答' }).click()
    await page.locator('.feedback').waitFor()
    await fits(page)
    await page.getByRole('button', { name: '查看本场报告' }).click()
    await page.locator('.report').waitFor()
    await fits(page)
    await page.goto('/#records')
    await page.locator('.track-grid').waitFor()
    await fits(page)
    await page.getByRole('button', { name: '数据管理' }).first().click()
    await page.locator('dialog').waitFor()
    await fits(page)
    await page.keyboard.press('Escape')
    await page.goto('/#review')
    await page.locator('.tasks .qrow').first().waitFor()
    await fits(page)
  })
}
