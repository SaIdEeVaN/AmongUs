// Syntax colours for the C family (Java now; C and C++ use the same tokenizer with their own words). A small stream tokenizer, so the
// editor needs no extra package: keywords, types, strings, characters, numbers, comments, annotations and preprocessor lines.
import { StreamLanguage } from '@codemirror/language'

const words = (text) => new Set(text.split(/\s+/).filter(Boolean))

const JAVA = {
  name: 'java',
  keywords: words(`abstract assert break case catch class continue default do else enum extends final finally for if implements import
    instanceof interface native new package private protected public record return static strictfp super switch synchronized this throw
    throws transient try var void volatile while yield`),
  types: words('boolean byte char double float int long short String Integer Long Double Boolean Object List Map Set BigDecimal'),
  atoms: words('true false null'),
  annotations: true,
}

function tokenizer(spec) {
  return {
    name: spec.name,
    startState: () => ({ comment: false }),
    token(stream, state) {
      if (state.comment) {
        if (stream.skipTo('*/')) { stream.next(); stream.next(); state.comment = false } else stream.skipToEnd()
        return 'comment'
      }
      if (stream.eatSpace()) return null
      if (stream.match('//')) { stream.skipToEnd(); return 'comment' }
      if (stream.match('/*')) { state.comment = true; return 'comment' }
      if (spec.preprocessor && stream.sol() && stream.match(/^\s*#\s*\w+/)) { stream.skipToEnd(); return 'meta' }
      const ch = stream.peek()
      if (ch === '"' || ch === "'") {
        stream.next()
        let escaped = false
        for (let next = stream.next(); next != null; next = stream.next()) {
          if (next === ch && !escaped) break
          escaped = !escaped && next === '\\'
        }
        return 'string'
      }
      if (spec.annotations && stream.match(/^@\w+/)) return 'meta'
      if (stream.match(/^(0x[\da-f]+|\d[\d_]*(\.\d+)?(e[+-]?\d+)?)[lfd]?/i)) return 'number'
      if (stream.match(/^[A-Za-z_$][\w$]*/)) {
        const word = stream.current()
        if (spec.keywords.has(word)) return 'keyword'
        if (spec.atoms.has(word)) return 'atom'
        if (spec.types.has(word)) return 'typeName'
        if (stream.match(/^\s*\(/, false)) return 'variableName.function'
        return /^[A-Z]/.test(word) ? 'className' : 'variableName'
      }
      stream.next()
      return /[{}()[\]]/.test(ch) ? 'bracket' : /[;,.]/.test(ch) ? 'punctuation' : 'operator'
    },
    languageData: { commentTokens: { line: '//', block: { open: '/*', close: '*/' } } },
  }
}

const CPP = {
  name: 'cpp',
  keywords: words(`alignas alignof auto break case catch class const constexpr consteval constinit continue co_await co_return
    co_yield decltype default delete do else enum explicit export extern for friend goto if inline mutable namespace new noexcept
    operator private protected public register requires return sizeof static static_assert static_cast dynamic_cast reinterpret_cast
    const_cast struct switch template this throw try typedef typeid typename union using virtual void volatile while`),
  types: words(`bool char double float int long short signed unsigned size_t ssize_t std string vector map set optional pair
    nullopt_t int64_t uint64_t int32_t`),
  atoms: words('true false nullptr NULL nullopt'),
  preprocessor: true,
}

const C = {
  name: 'c',
  keywords: words(`auto break case const continue default do else enum extern for goto if inline register restrict return sizeof
    static struct switch typedef union void volatile while _Bool _Static_assert`),
  types: words('bool char double float int long short signed unsigned size_t FILE int64_t uint64_t int32_t'),
  atoms: words('true false NULL'),
  preprocessor: true,
}

export const java = () => StreamLanguage.define(tokenizer(JAVA))
export const cpp = () => StreamLanguage.define(tokenizer(CPP))
export const c = () => StreamLanguage.define(tokenizer(C))

/** The language support for a file, by its extension; null means Python (the editor's own default). */
export function languageFor(path) {
  if (/\.java$/.test(path || '')) return java()
  if (/\.(cpp|hpp|cc|hh)$/.test(path || '')) return cpp()
  if (/\.[ch]$/.test(path || '')) return c()
  return null
}
