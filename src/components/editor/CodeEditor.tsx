import React, { useEffect, useRef } from 'react';
import { Annotation, Compartment, EditorState } from '@codemirror/state';
import {
  EditorView,
  drawSelection,
  highlightActiveLine,
  highlightActiveLineGutter,
  keymap,
  lineNumbers,
} from '@codemirror/view';
import {
  defaultKeymap,
  history,
  historyKeymap,
  indentWithTab,
  temporarilySetTabFocusMode,
} from '@codemirror/commands';
import { HighlightStyle, bracketMatching, indentUnit, syntaxHighlighting } from '@codemirror/language';
import { python } from '@codemirror/lang-python';
import { tags as t } from '@lezer/highlight';

// CodeMirror 6, bundled with the app: nothing is fetched from a CDN. Only the lazy pages import it.

interface CodeEditorProps {
  value: string;
  onChange: (value: string) => void;
  readOnly?: boolean;
  label: string;
}

/** Marks a change that came in through `value`, so it is not reported back as an edit. */
const fromOutside = Annotation.define<boolean>();

const palette = HighlightStyle.define([
  { tag: [t.keyword, t.bool, t.null, t.self], color: '#569CD6' },
  { tag: [t.controlKeyword, t.moduleKeyword], color: '#C586C0' },
  { tag: t.string, color: '#CE9178' },
  { tag: t.number, color: '#B5CEA8' },
  { tag: t.comment, color: '#7FB069' },
  { tag: [t.function(t.variableName), t.function(t.definition(t.variableName))], color: '#DCDCAA' },
  { tag: [t.className, t.typeName], color: '#4EC9B0' },
  { tag: [t.variableName, t.propertyName], color: '#9CDCFE' },
]);

const theme = EditorView.theme(
  {
    '&': { height: '100%', color: '#D4D4D4', backgroundColor: '#1E1E1E', fontSize: '13.5px' },
    '&.cm-focused': { outline: 'none' },
    '.cm-scroller': { fontFamily: 'var(--font-mono)', lineHeight: '1.6', overflow: 'auto' },
    '.cm-content': { caretColor: '#00E5FF', padding: '14px 0' },
    '.cm-gutters': { backgroundColor: '#1E1E1E', color: '#858585', border: 'none' },
    '.cm-lineNumbers .cm-gutterElement': { padding: '0 12px 0 16px' },
    '.cm-activeLine': { backgroundColor: 'rgba(255, 255, 255, 0.045)' },
    '.cm-activeLineGutter': { backgroundColor: 'transparent', color: '#E2E8F0' },
    '.cm-cursor, .cm-dropCursor': { borderLeftColor: '#00E5FF', borderLeftWidth: '2px' },
    '&.cm-focused > .cm-scroller > .cm-selectionLayer .cm-selectionBackground, .cm-selectionBackground': {
      backgroundColor: '#264F78',
    },
    '&.cm-focused .cm-matchingBracket': { backgroundColor: 'rgba(0, 229, 255, 0.2)' },
  },
  { dark: true },
);

const lock = (readOnly: boolean) => [
  EditorState.readOnly.of(readOnly),
  EditorView.editable.of(!readOnly),
];

/** One Python file. Give it a `key` per file, so each file starts with its own cursor and undo history. */
export const CodeEditor: React.FC<CodeEditorProps> = ({ value, onChange, readOnly = false, label }) => {
  const host = useRef<HTMLDivElement>(null);
  const view = useRef<EditorView | null>(null);
  const locked = useRef(new Compartment());
  const latestOnChange = useRef(onChange);
  latestOnChange.current = onChange;

  useEffect(() => {
    const editor = new EditorView({
      parent: host.current!,
      state: EditorState.create({
        doc: value,
        extensions: [
          lineNumbers(),
          highlightActiveLine(),
          highlightActiveLineGutter(),
          history(),
          drawSelection(),
          bracketMatching(),
          python(),
          syntaxHighlighting(palette),
          theme,
          indentUnit.of('    '),
          EditorState.tabSize.of(4),
          locked.current.of(lock(readOnly)),
          EditorView.contentAttributes.of({ 'aria-label': label, spellcheck: 'false' }),
          keymap.of([
            // Tab indents. Escape, then Tab, moves the focus out of the editor.
            { key: 'Escape', run: (v) => (temporarilySetTabFocusMode(v), false) },
            indentWithTab,
            ...defaultKeymap,
            ...historyKeymap,
          ]),
          EditorView.updateListener.of((update) => {
            if (update.docChanged && !update.transactions.some((tr) => tr.annotation(fromOutside))) {
              latestOnChange.current(update.state.doc.toString());
            }
          }),
        ],
      }),
    });
    view.current = editor;
    return () => {
      editor.destroy();
      view.current = null;
    };
  }, []);

  useEffect(() => {
    const editor = view.current;
    if (!editor || editor.state.doc.toString() === value) return;
    editor.dispatch({
      changes: { from: 0, to: editor.state.doc.length, insert: value },
      annotations: fromOutside.of(true),
    });
  }, [value]);

  useEffect(() => {
    view.current?.dispatch({ effects: locked.current.reconfigure(lock(readOnly)) });
  }, [readOnly]);

  return <div ref={host} className="h-full" />;
};
