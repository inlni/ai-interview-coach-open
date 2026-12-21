import { expect, test } from '@playwright/test'

test('语音输入先征得同意，识别结果可修改，拒绝权限仍可打字', async ({ page }) => {
  // 仅替换识别接口，不访问物理麦克风和浏览器语音服务。
  await page.addInitScript(() => {
    let attempts = 0
    class DummySpeech {
      onerror?: (event: { error: string }) => void
      onresult?: (event: { results: { transcript: string }[][] }) => void
      onend?: () => void
      start() {
        attempts++
        if (attempts === 1) this.onresult?.({ results: [[{ transcript: '补充的示例回答' }]] })
        else this.onerror?.({ error: 'not-allowed' })
        this.onend?.()
      }
      stop() {
        this.onend?.()
      }
      abort() {
        this.onend?.()
      }
    }
    Object.defineProperty(window, 'SpeechRecognition', { value: DummySpeech })
  })
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  await page.goto('/')
  await button('开始面试').click()
  const input = page.locator('#answer')
  await input.fill('先打字')
  await button('语音输入').click()
  await expect(page.locator('dialog')).toContainText('浏览器的语音服务')
  await button('使用文字').click()
  await expect(input).toHaveValue('先打字')
  await button('语音输入').click()
  await button('开启语音').click()
  await expect(input).toHaveValue('先打字\n补充的示例回答')
  await button('语音输入').click()
  await expect(page.getByRole('status')).toContainText('未获得麦克风权限')
  await input.fill('调整后的文字回答')
  await button('提交回答').click()
  await expect(page.locator('.follow-title')).toBeVisible()
  await page.locator('.follow-copy summary').click()
  await expect(page.locator('.follow-copy')).toContainText('调整后的文字回答')
})
