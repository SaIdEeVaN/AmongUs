import { forwardRef, useEffect, useImperativeHandle, useRef } from 'react'
import { Annotation, EditorState, Transaction, Compartment, RangeSet, StateEffect, StateField } from '@codemirror/state'
import { Decoration, EditorView, GutterMarker, WidgetType, drawSelection, gutterLineClass, highlightActiveLine, highlightActiveLineGutter, keymap, lineNumbers } from '@codemirror/view'
import { defaultKeymap, history, historyKeymap, indentWithTab, temporarilySetTabFocusMode } from '@codemirror/commands'
import { HighlightStyle, bracketMatching, indentUnit, syntaxHighlighting } from '@codemirror/language'
import { python } from '@codemirror/lang-python'
import { languageFor } from './clike.js'
import { tags as t } from '@lezer/highlight'

// The code editor of the Mission console: CodeMirror 6 in the ship's colours, for Python or Java (by the file's extension). Loaded on demand (the other screens never pay for it).
// It owns the text while a person types; the page tells it about outside changes (a patch landed, a save was refused) through `value`.

const outside = Annotation.define()  // marks a change the page made, so it is not echoed back as an edit

const palette = HighlightStyle.define([
  { tag: [t.keyword, t.controlKeyword, t.definitionKeyword, t.moduleKeyword, t.operatorKeyword], color: '#ff7b7b' },
  { tag: [t.string, t.special(t.string), t.regexp], color: '#5ff0a0' },
  { tag: [t.number, t.bool, t.null, t.atom], color: '#ffc83d' },
  { tag: [t.typeName, t.meta], color: '#c3adff' },
  { tag: t.comment, color: '#8da2c4', fontStyle: 'italic' },
  { tag: [t.function(t.variableName), t.function(t.definition(t.variableName)), t.function(t.propertyName)], color: '#2ad8f7' },
  { tag: [t.className, t.definition(t.className)], color: '#ffd873' },
  { tag: [t.self, t.standard(t.variableName)], color: '#c3adff' },
  { tag: [t.operator, t.punctuation, t.bracket], color: '#a9bbd6' },
  { tag: t.propertyName, color: '#eaf3ff' },
])

const theme = EditorView.theme({
  '&': { height: '100%', color: '#eaf3ff', backgroundColor: 'transparent', fontSize: '13px' },
  '&.cm-focused': { outline: 'none' },
  '.cm-scroller': { fontFamily: 'var(--font-mono)', lineHeight: '1.7', overflow: 'auto' },
  '.cm-content': { caretColor: '#2ad8f7', padding: '12px 0 40px' },
  '.cm-line': { padding: '0 16px 0 14px' },
  '.cm-gutters': { backgroundColor: 'rgba(6,13,26,.78)', color: '#7288ab', border: 'none', borderRight: '1px solid rgba(42,216,247,.16)' },
  '.cm-lineNumbers .cm-gutterElement': { padding: '0 10px 0 14px', minWidth: '2.6rem' },
  '.cm-activeLine': { backgroundColor: 'rgba(42,216,247,.055)' },
  '.cm-activeLineGutter': { backgroundColor: 'rgba(42,216,247,.1)', color: '#2ad8f7' },
  '.cm-cursor, .cm-dropCursor': { borderLeftColor: '#2ad8f7', borderLeftWidth: '2px' },
  '&.cm-focused > .cm-scroller > .cm-selectionLayer .cm-selectionBackground, .cm-selectionBackground': { backgroundColor: 'rgba(42,216,247,.26)' },
  '.cm-matchingBracket': { backgroundColor: 'rgba(255,200,61,.22)', outline: '1px solid rgba(255,200,61,.55)' },
  '.cm-patched-line': { backgroundColor: 'rgba(255,59,59,.13)', boxShadow: 'inset 3px 0 0 #ff6b6b' },
  '.cm-patched-gutter': { backgroundColor: 'rgba(255,59,59,.24)', color: '#ffb0b0' },
  '.cm-patch-tag': { marginLeft: '18px', padding: '1px 6px', border: '1px solid rgba(255,107,107,.6)', borderRadius: '3px', background: '#3a0d14', color: '#ff9b9b', fontSize: '10px', fontWeight: 700, letterSpacing: '.08em', verticalAlign: '1px', userSelect: 'none' },
  '.cm-jump-line': { animation: 'jumpflash 1.4s ease-out' },
}, { dark: true })

class PatchTag extends WidgetType {
  eq() { return true }
  toDOM() {
    const tag = document.createElement('span')
    tag.className = 'cm-patch-tag'
    tag.textContent = 'PATCH'
    tag.setAttribute('aria-label', 'This line was changed by a patch')
    return tag
  }
}

class PatchedGutter extends GutterMarker {
  elementClass = 'cm-patched-gutter'
}

const setMarks = StateEffect.define()  // { patched: [line numbers], jump: line number | null }
const marks = StateField.define({
  create: () => ({ patched: [], jump: null }),
  update(value, tr) {
    for (const effect of tr.effects) if (effect.is(setMarks)) return effect.value
    return value
  },
  provide: (field) => [
    EditorView.decorations.compute([field, 'doc'], (state) => {
      const { patched, jump } = state.field(field)
      const lines = new Map()
      for (const n of patched) if (n >= 1 && n <= state.doc.lines) lines.set(n, [Decoration.line({ class: 'cm-patched-line' }), Decoration.widget({ widget: new PatchTag(), side: 1 })])
      if (jump && jump >= 1 && jump <= state.doc.lines) lines.set(jump, [...(lines.get(jump) || []), Decoration.line({ class: 'cm-jump-line' })])
      const ranges = []
      for (const [n, list] of [...lines].sort((a, b) => a[0] - b[0])) {
        const line = state.doc.line(n)
        for (const deco of list) ranges.push(deco.spec.widget ? deco.range(line.to) : deco.range(line.from))
      }
      return Decoration.set(ranges, true)
    }),
    gutterLineClass.compute([field, 'doc'], (state) => {
      const { patched } = state.field(field)
      const marker = new PatchedGutter()
      return RangeSet.of(patched.filter((n) => n >= 1 && n <= state.doc.lines).sort((a, b) => a - b).map((n) => marker.range(state.doc.line(n).from)))
    }),
  ],
})

const Editor = forwardRef(function Editor({ path, value, readOnly, patchedLines, label, onChange, onRun, onSave }, ref) {
  const host = useRef(null)
  const view = useRef(null)
  const states = useRef(new Map())        // one state per file: its own undo history and cursor
  const handlers = useRef({})
  const lock = useRef(new Compartment())
  const current = useRef(path)
  handlers.current = { onChange, onRun, onSave }

  useImperativeHandle(ref, () => ({
    /** Scroll a line into view, put the cursor on it and flash it. */
    goTo(lineNumber) {
      const v = view.current
      if (!v) return
      const line = v.state.doc.line(Math.min(Math.max(1, lineNumber), v.state.doc.lines))
      v.dispatch({ selection: { anchor: line.from }, effects: [EditorView.scrollIntoView(line.from, { y: 'center' }), setMarks.of({ ...v.state.field(marks), jump: line.number })] })
      v.focus()
      setTimeout(() => { const now = view.current; if (now) now.dispatch({ effects: setMarks.of({ ...now.state.field(marks), jump: null }) }) }, 1500)
    },
    focus() { view.current?.focus() },
  }), [])

  const extensions = () => [
    lineNumbers(), highlightActiveLine(), highlightActiveLineGutter(), history(), drawSelection(), bracketMatching(),
    languageFor(path) || python(), syntaxHighlighting(palette), theme, marks,
    indentUnit.of('    '), EditorState.tabSize.of(4),
    lock.current.of([EditorState.readOnly.of(!!readOnly), EditorView.editable.of(!readOnly)]),
    EditorView.contentAttributes.of({ 'aria-label': label || 'Code editor', spellcheck: 'false', autocapitalize: 'off', autocorrect: 'off' }),
    keymap.of([
      { key: 'Mod-Enter', preventDefault: true, run: () => { handlers.current.onRun?.(); return true } },
      { key: 'Mod-s', preventDefault: true, run: () => { handlers.current.onSave?.(); return true } },
      { key: 'Escape', run: (v) => { temporarilySetTabFocusMode(v); return false } },  // Tab indents; Escape, then Tab, leaves the editor
      indentWithTab, ...defaultKeymap, ...historyKeymap,
    ]),
    EditorView.updateListener.of((update) => {
      if (update.docChanged && !update.transactions.some((tr) => tr.annotation(outside))) handlers.current.onChange?.(update.state.doc.toString(), current.current)
    }),
  ]

  // mount once
  useEffect(() => {
    const state = EditorState.create({ doc: value, extensions: extensions() })
    view.current = new EditorView({ state, parent: host.current })
    current.current = path
    return () => { view.current?.destroy(); view.current = null }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // another file: park this one's state, restore (or create) the next
  useEffect(() => {
    const v = view.current
    if (!v || current.current === path) return
    states.current.set(current.current, v.state)
    current.current = path
    const saved = states.current.get(path)
    v.setState(saved && saved.doc.toString() === value ? saved : EditorState.create({ doc: value, extensions: extensions() }))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path])

  // the page changed the text (a patch landed, the server's copy won): replace it without echoing
  useEffect(() => {
    const v = view.current
    if (!v || v.state.doc.toString() === value) return
    // Change only the stretch that differs, so the cursor stays on the line it was on. Kept out of the undo history: Ctrl+Z takes back
    // what was typed here, never a teammate's save or a patch.
    const old = v.state.doc.toString()
    let from = 0
    while (from < old.length && old[from] === value[from]) from++
    let tail = 0
    while (tail < old.length - from && tail < value.length - from && old[old.length - 1 - tail] === value[value.length - 1 - tail]) tail++
    const head = v.state.selection.main.head
    const inside = head > from && head < old.length - tail
    const line = v.state.doc.lineAt(head)
    v.dispatch({ changes: { from, to: old.length - tail, insert: value.slice(from, value.length - tail) }, annotations: [outside.of(true), Transaction.addToHistory.of(false)] })
    if (!inside) return
    // two places changed with the cursor between them: find its line again, the closest one with the same text
    const doc = v.state.doc
    let best = 0
    for (let n = 1; n <= doc.lines; n++) if (doc.line(n).text === line.text && (!best || Math.abs(n - line.number) < Math.abs(best - line.number))) best = n
    if (best) v.dispatch({ selection: { anchor: doc.line(best).from + (head - line.from) } })
  }, [value])

  useEffect(() => {
    view.current?.dispatch({ effects: lock.current.reconfigure([EditorState.readOnly.of(!!readOnly), EditorView.editable.of(!readOnly)]) })
  }, [readOnly, path])  // a restored state carries the lock it was parked with

  useEffect(() => {
    const v = view.current
    if (v) v.dispatch({ effects: setMarks.of({ ...v.state.field(marks), patched: patchedLines || [] }) })
  }, [patchedLines, path, value])

  return <div ref={host} className="h-full min-h-0" data-editor-path={path} />
})

export default Editor
