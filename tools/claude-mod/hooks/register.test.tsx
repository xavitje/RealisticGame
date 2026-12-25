import { expect, test } from 'claude-code/testing'

test('/voortgang geeft de link naar het voortgangsscherm', async $ => {
  const ran = await $.command.run({ command: 'voortgang', args: '' } as never)
  expect(JSON.stringify(ran)).toContain('https://claude.ai/artifact/')
})

test('een build meldt klaar of mislukt, een achtergrondbuild niets', async ($, on) => {
  const toasts: string[] = []
  let isError = false
  on('ui.toast', (_, e) => { toasts.push(String((e as { text?: unknown }).text)); return { value: undefined } })
  on('ui.status', () => ({ value: undefined }))
  on('tool.call', () => ({ result: {}, isError }) as never)
  const command = 'RunUAT.bat BuildCookRun'
  await $.tool.call({ tool: 'Bash', command })
  isError = true
  await $.tool.call({ tool: 'Bash', command })
  await $.tool.call({ tool: 'Bash', command, run_in_background: true })
  await $.tool.call({ tool: 'Bash', command: 'ls' })
  expect(toasts).toEqual(['Build klaar', 'Build mislukt'])
})
