export type Item = [name: string, state: 'done' | 'busy' | 'open']
export type Progress = { at: string; phases: { name: string; items: Item[] }[] }

export const parse = (text: string): Progress => JSON.parse(text) as Progress

export const counts = (items: Item[]) => ({
  done: items.filter(([, state]) => state === 'done').length,
  total: items.length,
})
