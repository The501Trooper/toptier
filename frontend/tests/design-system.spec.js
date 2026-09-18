import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { fileURLToPath, URL as NodeURL } from 'node:url'

import { describe, expect, it } from 'vitest'

// fileURLToPath (rather than the raw .pathname), and node:url's own URL
// aliased as NodeURL (the bare global `URL` identifier resolves to the
// jsdom-shimmed one under the "jsdom" test environment, which silently
// resolves a "file:" base against http://localhost:3000/ instead), so this
// resolves correctly on Windows, where a bare pathname keeps a leading
// slash before the drive letter (e.g. "/P:/...") that node:fs cannot open.
const SRC = fileURLToPath(new NodeURL('../src', import.meta.url))

function walk(dir, predicate) {
  return readdirSync(dir).flatMap((entry) => {
    const full = join(dir, entry)
    if (statSync(full).isDirectory()) return walk(full, predicate)
    return predicate(full) ? [full] : []
  })
}

const vueFiles = walk(SRC, (f) => f.endsWith('.vue'))
const rel = (f) => f.slice(SRC.length + 1).replace(/\\/g, '/')

// ImportView.vue deliberately keeps a handful of native, name-addressed form
// controls because its submit handlers read fields directly off the form
// element (form.media_type.value, form.default_media_type.value,
// form.file.files[0]) and rely on native form submission via
// requestSubmit(). Converting them to UiSelect/UiButton would change that
// behavior, which is out of scope for the guardrail. The exemption below is
// narrow: it only excuses a <select> that carries a name= attribute (i.e. is
// read back off the form by name) and the single hidden native submit
// <button class="hidden-submit"> that requestSubmit() targets in the
// dropzone form — every other bare <button>/<select> in views/ still fails
// the build.
const BARE_ELEMENT_RE = /<(button|select)\b[^>]*>/g

function isExemptBareElement(tag) {
  if (/^<select\b[^>]*\sname=/.test(tag)) return true
  if (/^<button\b[^>]*\bclass="hidden-submit"/.test(tag)) return true
  return false
}

describe('design system', () => {
  it('defines colors only in tokens.css', () => {
    const offenders = vueFiles
      .filter((file) => /#[0-9a-fA-F]{3,8}\b/.test(readFileSync(file, 'utf8')))
      .map(rel)

    expect(
      offenders,
      `Hardcoded colors found in ${offenders.join(', ')}. ` +
        'Add a semantic token to src/styles/tokens.css and reference it with var().',
    ).toEqual([])
  })

  it('builds views from ui/ primitives rather than bare elements', () => {
    const offenders = vueFiles
      .filter((file) => rel(file).startsWith('views/'))
      .filter((file) => {
        const template = readFileSync(file, 'utf8').split('<style')[0]
        const tags = template.match(BARE_ELEMENT_RE) || []
        return tags.some((tag) => !isExemptBareElement(tag))
      })
      .map(rel)

    expect(
      offenders,
      `Bare <button> or <select> found in ${offenders.join(', ')}. ` +
        'Views compose UiButton/UiSelect from src/ui/ instead of styling native elements.',
    ).toEqual([])
  })

  it('imports every ui/ primitive somewhere', () => {
    const primitives = readdirSync(join(SRC, 'ui')).filter((f) => f.endsWith('.vue'))
    const allSource = vueFiles.map((f) => readFileSync(f, 'utf8')).join('\n')

    const orphans = primitives.filter((name) => !allSource.includes(`ui/${name}`))

    expect(
      orphans,
      `Unused components in src/ui/: ${orphans.join(', ')}. ` +
        'Adopt them or delete them — SegmentedControl sat unused for seven commits this way.',
    ).toEqual([])
  })
})
