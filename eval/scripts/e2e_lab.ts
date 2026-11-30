// End to end on a copy of Yogurt's database: the lab reads a real meeting with every model set up, combines, replaces.
// tsx e2e_lab.ts <copy of yogurt.db> <meeting id> <transcript-lab.json>
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'

// YOGURT_DIR: a Yogurt checkout with the transcript lab applied
const yogurt = (p: string) => pathToFileURL(join(process.env.YOGURT_DIR ?? '', 'app', 'src', p)).href
const { openStore } = await import(yogurt('main/store.ts'))
const { readLab } = await import(yogurt('main/lab/config.ts'))
const { createTranscriptLab } = await import(yogurt('main/lab/index.ts'))
import { readFileSync } from 'node:fs'

const [db, id, cfg] = process.argv.slice(2)
const store = openStore(db)
const before = store.segments(id).map((s) => `${s.track}@${s.startMs}: ${s.text}`)
const file = JSON.parse(readFileSync(cfg, 'utf8')) as { mode?: Record<string, 'vote' | 'pick' | 'best'> }
const lab = createTranscriptLab({
  store, config: () => readLab(cfg), mode: (l) => file.mode?.[l] ?? 'vote',
  dirOf: (m) => join(process.env.APPDATA!, 'Yogurt', 'meetings', m), exts: ['ogg', 'm4a', 'wav'], busy: () => false,
  changed: (_m, t) => { if (t) console.log('-- transcript replaced') }, log: (l) => console.log('lab:', l),
})
const t0 = Date.now()
lab.run(id, true)
const wait = setInterval(() => {
  const s = lab.view(id).status
  if (s.state === 'done' || s.state === 'failed') {
    clearInterval(wait)
    console.log(`state ${s.state}${s.error ? `: ${s.error}` : ''} in ${((Date.now() - t0) / 1000).toFixed(0)} s, showing ${s.using}`)
    const v = lab.view(id)
    for (const w of v.windows) {
      console.log(`\n[${w.key} ${w.language}] live: ${w.texts.join(' ')}`)
      for (const m of v.models) if (v.readings[m.id]?.[w.key] !== undefined) console.log(`  ${m.id.padEnd(18)} ${v.readings[m.id][w.key]}`)
      console.log(`  ${'COMBINED'.padEnd(18)} ${w.combined}`)
    }
    console.log('\nbefore:\n' + before.join('\n') + '\nafter:\n' + store.segments(id).map((s) => `${s.track}@${s.startMs}: ${s.text}`).join('\n'))
    lab.use(id, 'live')
    const back = store.segments(id).map((s) => `${s.track}@${s.startMs}: ${s.text}`)
    console.log('\nback to live identical:', JSON.stringify(back) === JSON.stringify(before))
  }
}, 500)
