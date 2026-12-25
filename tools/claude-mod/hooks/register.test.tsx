import { expect, test } from 'claude-code/testing'

const DATA = JSON.stringify({ at: '2026-12-21T16:33:00Z', phases: [{ name: 'Stad', items: [['Polder', 'done'], ['Gras', 'busy']] }] })

test('het paneel toont de voortgang', async ($, on) => {
  on('fs.read', () => ({ value: DATA }))
  for (const surface of ['terminal', 'desktop', 'mobile'] as const) {
    const ui = await $.ui.mount({
      plugin: 'lowland-games', component: 'Pane', requestId: 'voortgang', surface,
      props: { title: 'x', isFocused: false, bodyColumns: 40, placement: 'dock', scroll: { offset: 0, bodyRows: 20 }, view: {} },
    })
    expect((await ui.find({ type: 'Text', text: /onderdelen klaar/ }))?.text).toBe('1 van 2 onderdelen klaar')
    expect((await ui.find({ type: 'Text', text: /Stand van/ }))?.text).toBe('Stand van 21-12-2026')
    await ui.unmount()
  }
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
