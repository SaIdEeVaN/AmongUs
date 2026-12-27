import { forwardRef, useEffect, useImperativeHandle, useRef } from 'react';
import * as monaco from 'monaco-editor';
import Editor, { loader, OnMount } from '@monaco-editor/react';
import editorWorker from 'monaco-editor/editor/editor.worker?worker';
import jsonWorker from 'monaco-editor/language/json/json.worker?worker';
import cssWorker from 'monaco-editor/language/css/css.worker?worker';
import htmlWorker from 'monaco-editor/language/html/html.worker?worker';
import tsWorker from 'monaco-editor/language/typescript/ts.worker?worker';

// Bundle Monaco 100% locally so offline venue LANs never request cdn.jsdelivr.net
self.MonacoEnvironment = {
  getWorker(_workerId: string, label: string) {
    if (label === 'json') return new jsonWorker();
    if (label === 'css' || label === 'scss' || label === 'less') return new cssWorker();
    if (label === 'html' || label === 'handlebars' || label === 'razor') return new htmlWorker();
    if (label === 'typescript' || label === 'javascript') return new tsWorker();
    return new editorWorker();
  },
};

loader.config({ monaco });

function languageForPath(path: string): string {
  const lower = String(path || '').toLowerCase();
  if (lower.endsWith('.java')) return 'java';
  if (lower.endsWith('.cpp') || lower.endsWith('.hpp') || lower.endsWith('.cc')) return 'cpp';
  if (lower.endsWith('.c') || lower.endsWith('.h')) return 'c';
  if (lower.endsWith('.json')) return 'json';
  return 'python';
}

export interface MonacoEditorHandle {
  goTo: (line: number) => void;
}

interface MonacoEditorProps {
  path: string;
  value: string;
  readOnly?: boolean;
  patchedLines?: number[];
  height?: string;
  onChange: (value: string, path: string) => void;
  onRun?: () => void;
  onSave?: () => void;
}

const MonacoCodeEditor = forwardRef<MonacoEditorHandle, MonacoEditorProps>(function MonacoCodeEditor(
  { path, value, readOnly = false, patchedLines = [], height = '440px', onChange, onRun, onSave },
  ref,
) {
  const editorRef = useRef<monaco.editor.IStandaloneCodeEditor | null>(null);
  const decorationsRef = useRef<monaco.editor.IEditorDecorationsCollection | null>(null);
  const pathRef = useRef(path);
  const runRef = useRef(onRun);
  const saveRef = useRef(onSave);

  pathRef.current = path;
  runRef.current = onRun;
  saveRef.current = onSave;

  useImperativeHandle(
    ref,
    () => ({
      goTo(line: number) {
        const editor = editorRef.current;
        if (!editor) return;
        const max = editor.getModel()?.getLineCount() || 1;
        const target = Math.max(1, Math.min(max, line || 1));
        editor.revealLineInCenter(target);
        editor.setPosition({ lineNumber: target, column: 1 });
        editor.focus();
      },
    }),
    [],
  );

  useEffect(() => {
    const editor = editorRef.current;
    if (!editor || !decorationsRef.current) return;
    const decs: monaco.editor.IModelDeltaDecoration[] = patchedLines.map((lineNumber) => ({
      range: new monaco.Range(lineNumber, 1, lineNumber, 1),
      options: {
        isWholeLine: true,
        className: 'monaco-patched-line cm-patched-line',
        afterContentClassName: 'monaco-patch-tag cm-patch-tag',
      },
    }));
    decorationsRef.current.set(decs);
  }, [patchedLines, path, value]);

  const handleMount: OnMount = (editor, monacoInstance) => {
    editorRef.current = editor;
    decorationsRef.current = editor.createDecorationsCollection(
      patchedLines.map((lineNumber) => ({
        range: new monacoInstance.Range(lineNumber, 1, lineNumber, 1),
        options: {
          isWholeLine: true,
          className: 'monaco-patched-line cm-patched-line',
          afterContentClassName: 'monaco-patch-tag cm-patch-tag',
        },
      })),
    );

    editor.addCommand(monacoInstance.KeyMod.CtrlCmd | monacoInstance.KeyCode.Enter, () => {
      runRef.current?.();
    });
    editor.addCommand(monacoInstance.KeyMod.CtrlCmd | monacoInstance.KeyCode.KeyS, () => {
      saveRef.current?.();
    });
  };

  return (
    <Editor
      height={height}
      path={path}
      language={languageForPath(path)}
      theme="vs-dark"
      value={value}
      onMount={handleMount}
      onChange={(nextValue) => {
        if (typeof nextValue === 'string') {
          onChange(nextValue, pathRef.current);
        }
      }}
      options={{
        minimap: { enabled: false },
        fontSize: 13,
        fontFamily: 'JetBrains Mono, monospace',
        readOnly,
        automaticLayout: true,
        scrollBeyondLastLine: false,
        padding: { top: 12, bottom: 12 },
      }}
    />
  );
});

export default MonacoCodeEditor;
