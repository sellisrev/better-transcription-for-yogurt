// stdin: {windows: [ids], readings: {model: {id: text}}, sets: [[models]]} -> stdout: [[text per window] per set]
// Every set combined with Yogurt's own vote (app/src/shared/labCombine.ts), equal votes, as the app runs it.
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'

// YOGURT_DIR: a Yogurt checkout with the transcript lab applied
const yogurt = (p: string) => pathToFileURL(join(process.env.YOGURT_DIR ?? '', 'app', 'src', p)).href
const { combine } = await import(yogurt('shared/labCombine.ts'))

let raw = ''
process.stdin.setEncoding('utf8')
process.stdin.on('data', (d) => { raw += d })
process.stdin.on('end', () => {
  const { windows, readings, sets } = JSON.parse(raw) as { windows: string[]; readings: Record<string, Record<string, string>>; sets: string[][] }
  const out = sets.map((set) => windows.map((id) => {
    const rs = set.map((m) => ({ model: m, text: readings[m][id] ?? '' })).filter((r) => r.text.trim())
    return rs.length === 1 ? rs[0].text : combine(rs).text
  }))
  process.stdout.write(JSON.stringify(out))
})
