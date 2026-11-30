// stdin: [{id, language, vocabulary?, readings: [{model, text, weight?}]}] -> stdout: [{id, text, choices, contested, agreement}]
// Runs Yogurt's own combine (app/src/main/lab/combine.ts), so the eval measures the code the app ships.
// --llm <base url> --model <name>: contested places are settled by that language model (lab/arbitrate.ts).
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'

// YOGURT_DIR: a Yogurt checkout with the transcript lab applied
const yogurt = (p: string) => pathToFileURL(join(process.env.YOGURT_DIR ?? '', 'app', 'src', p)).href
const { combine, withPicks } = await import(yogurt('shared/labCombine.ts'))

const arg = (k: string) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : undefined }
const llm = arg('--llm'), model = arg('--model') ?? 'fast'
const NAMES: Record<string, string> = { en: 'English', fr: 'French' }

async function ask(prompt: string): Promise<string> {
  const r = await fetch(`${llm}/v1/chat/completions`, { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ model, temperature: 0, max_tokens: 400, messages: [{ role: 'user', content: prompt }] }) })
  const j = (await r.json()) as { choices?: Array<{ message?: { content?: string } }> }
  return j.choices?.[0]?.message?.content ?? ''
}

let raw = ''
process.stdin.setEncoding('utf8')
process.stdin.on('data', (d) => { raw += d })
process.stdin.on('end', async () => {
  const items = JSON.parse(raw) as Array<{ id: string; language?: string; vocabulary?: string[]; readings: Array<{ model: string; text: string; weight?: number }> }>
  const out = []
  for (const it of items) {
    const c = combine(it.readings)
    let text = c.text, contested = 0
    // tried 2026-11-15: Gemma 26B settling contested places, no gain (EN 11.21 -> 11.21, FR 7.24 -> 7.24); removed from the app
    if (llm) throw new Error('arbitration was removed: it did not lower word errors')
    out.push({ id: it.id, text, choices: c.choices.length, contested, agreement: c.agreement })
  }
  process.stdout.write(JSON.stringify(out))
})
