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
// requestSubmit(). Converting them to UiSelect/UiInput/UiButton would change
// that behavior, which is out of scope for the guardrail. The exemption is
// keyed to the file, not to any attribute on the tag — every bare
// <button>/<select>/<input>/<textarea> in views/ImportView.vue is excused,
// and everywhere else (views/ and components/ alike) a bare element of these
// kinds fails the build regardless of what attributes it carries. src/ui/
// itself is exempt by construction — it's the layer that necessarily wraps
// native elements.
const BARE_ELEMENT_RE = /<(button|select|input|textarea)\b[^>]*>/g
const IMPORT_VIEW_EXEMPT_FILE = 'views/ImportView.vue'

function isExemptBareElement(file) {
  return rel(file) === IMPORT_VIEW_EXEMPT_FILE
}

describe('design system', () => {
  it('defines colors only in tokens.css', () => {
    const COLOR_LITERAL_RE = /#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?)\(/

    const offenders = vueFiles
      .filter((file) => COLOR_LITERAL_RE.test(readFileSync(file, 'utf8')))
      .map(rel)

    expect(
      offenders,
      `Hardcoded colors found in ${offenders.join(', ')}. ` +
        'Add a semantic token to src/styles/tokens.css and reference it with var().',
    ).toEqual([])
  })

  it('builds views and components from ui/ primitives rather than bare elements', () => {
    const offenders = vueFiles
      .filter((file) => rel(file).startsWith('views/') || rel(file).startsWith('components/'))
      .filter((file) => !isExemptBareElement(file))
      .filter((file) => {
        const template = readFileSync(file, 'utf8').split('<style')[0]
        const tags = template.match(BARE_ELEMENT_RE) || []
        return tags.length > 0
      })
      .map(rel)

    expect(
      offenders,
      `Bare <button>, <select>, <input> or <textarea> found in ${offenders.join(', ')}. ` +
        'Views and components compose UiButton/UiSelect/UiInput from src/ui/ instead of styling native elements.',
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
