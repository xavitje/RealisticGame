import type { Register, ThemeSetArgs } from 'claude-code'

import { MARK, SCENE, tank } from './art'
import { makeColors } from './make-colors.js'
import { counts, parse } from './voortgang'

const PANE = 'voortgang'
// Projectthreads in de cloud lezen de widgetgegevens; elders geldt de kopie in deze map.
const SHARED = '/mnt/project-files/widget/data.json'
// shortcut: herkent een build aan de opdrachtregel, dus ook een zoekopdracht naar deze naam telt mee.
const BUILD = /RunUAT\.(bat|sh)|BatchFiles[\\/]Build\.bat/i

const PROMPTS: Record<string, { description: string; text: string }> = {
  build: {
    description: 'Bouw The Long Way Out in Unreal',
    text: 'Bouw The Long Way Out in Unreal en meld het resultaat.',
  },
  render: {
    description: 'Maak een render in Blender',
    text: 'Maak een Blender-render van het model waar we aan werken en laat hem zien.',
  },
}

const { theme, problems } = makeColors({
  label: 'Lowland Games',
  roles: { accent: '#FF6B1A', danger: '#C93636', success: '#2F8F5B', warning: '#B7791F', pro: '#4F8FD9' },
  light: {
    gray: {
      anchors: {
        'surface-0': '#EAE5DA',
        'surface-1': '#F4F1EA',
        'surface-2': '#FFFDF8',
        'text-primary': '#10203A',
        'text-secondary': '#3A4458',
        'text-muted': '#535D70',
      },
    },
  },
  dark: {
    gray: {
      anchors: {
        'surface-0': '#081731',
        'surface-1': '#0B1E3F',
        'surface-2': '#10274B',
        'surface-3': '#15305A',
        'text-primary': '#F4F1EA',
        'text-secondary': '#CBD7E8',
        'text-muted': '#A9BBD6',
      },
    },
  },
})
const { light, dark } = theme.inputs
const colors = {
  ...theme,
  inputs: {
    ...theme.inputs,
    light: { ...light, 'bg-user-message': '#FFE2C7', 'text-user-message': '#10203A' } as const,
    dark: { ...dark, 'bg-user-message': '#24508C', 'text-user-message': '#FFFFFF' } as const,
  },
}
const LOOK: ThemeSetArgs = { colors, backdrop: { scene: 'water', glass: { blur: 0, opacity: 0.72 } } }
const STYLE: ThemeSetArgs['style'] = {
  UserMessage: {
    backgroundColor: 'bg-user-message',
    color: 'text-user-message',
    radius: [22, 22, 6, 22],
    paddingX: 18,
    paddingY: 12,
  },
  AssistantMessage: { backgroundColor: 'surface-1', radius: 18, paddingX: 14, paddingY: 8 },
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const unpainted = problems.find(line => line.startsWith("Desktop won't paint"))
    if (unpainted !== undefined) $.ui.log(unpainted)

    try {
      await $.theme.set({ ...LOOK, style: STYLE })
    } catch (error) {
      // Een oudere app kent `style` nog niet en weigert dan het hele thema.
      $.ui.log(String(error))
      await $.theme.set(LOOK)
    }

    await $.command.register({ name: 'voortgang', description: 'Toon de voortgang van The Long Way Out' })
    for (const [name, { description }] of Object.entries(PROMPTS)) {
      await $.command.register({ name, description })
    }

    if (/RealisticGame/i.test(e.cwd) || (await $.fs.exists(SHARED))) {
      void $.ui.open({ id: PANE, title: 'The Long Way Out' })
    }

    return next(e)
  })

  on('command.run', { command: 'voortgang' }, async $ => {
    await $.ui.open({ id: PANE, title: 'The Long Way Out' })

    return { text: 'Voortgang geopend.' }
  })

  for (const [command, { text }] of Object.entries(PROMPTS)) {
    on('command.run', { command }, $ => {
      void $.prompt.submit({ text })

      return { text: 'Opdracht gegeven.' }
    })
  }

  on('tool.call', async ($, e, next) => {
    const { command, run_in_background: isBackground } = e as { command?: unknown; run_in_background?: unknown }
    // Een achtergrondbuild keert meteen terug, dus dan is "klaar" nog niet waar.
    if (typeof command !== 'string' || !BUILD.test(command) || isBackground === true) return next(e)

    $.ui.status('Build loopt')
    try {
      const ran = await next(e)
      if (ran.deny === undefined) $.ui.toast(ran.isError === true ? 'Build mislukt' : 'Build klaar')

      return ran
    } finally {
      $.ui.status(undefined)
    }
  }).catch(($, e, next) => next(e)) // een fout in deze mod mag nooit een opdracht tegenhouden

  on('ui.render', { component: 'Backdrop' }, ($, e, next) => {
    if (e.props.plugin !== $.plugin.name || (e.surface !== 'desktop' && e.surface !== 'mobile')) return next(e)
    const { Svg } = $.ui.resolve(e)

    return <Svg source={SCENE} alt="Zon boven rustig water" isInteractive />
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const bundled = `${$.plugin.root}/hooks/voortgang.json`
    const progress = parse(await $.fs.read(SHARED).catch(() => $.fs.read(bundled)))
    const { done, total } = counts(progress.phases.flatMap(phase => phase.items))
    const busy = progress.phases.flatMap(phase => phase.items).filter(([, state]) => state === 'busy')
    const phases = progress.phases.map(phase => ({ name: phase.name, ...counts(phase.items) }))
    const date = progress.at.slice(0, 10).split('-').reverse().join('-')

    if (e.surface === 'terminal') {
      const { Box, Text } = $.ui.resolve(e)

      return (
        <Box flexDirection="column">
          <Text bold>{done} van {total} onderdelen klaar</Text>
          {phases.map(phase => <Text>{phase.name}: {phase.done} van {phase.total}</Text>)}
          <Text bold>Nu bezig</Text>
          {busy.map(([name]) => <Text>{name}</Text>)}
          <Text dimColor>Stand van {date}</Text>
        </Box>
      )
    }

    const { Box, Text, Svg } = $.ui.resolve(e)

    return (
      <Box flexDirection="column" gap="lg">
        <Text dimColor>{done} van {total} onderdelen klaar</Text>
        <Box gap="md">
          {phases.map(phase => (
            <Box flexDirection="column" gap="xs">
              <Svg source={tank(phase.done / phase.total)} alt={`${phase.name}: ${phase.done} van ${phase.total} klaar`} width={80} height={112} />
              <Text bold>{phase.name}</Text>
              <Text dimColor>{phase.done} van {phase.total}</Text>
            </Box>
          ))}
        </Box>
        <Box flexDirection="column" gap="xs">
          <Text bold>Nu bezig</Text>
          {busy.map(([name]) => <Text>{name}</Text>)}
        </Box>
        <Text dimColor>Stand van {date}</Text>
        <Svg source={MARK} alt="Lowland Games" width={180} height={70} />
      </Box>
    )
  })
}
