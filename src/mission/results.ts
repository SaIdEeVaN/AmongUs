export interface RunnerRow {
  id: string;
  outcome: string;
  message?: string;
  where?: string;
  ms?: number;
}

export interface KitData {
  round?: number;
  language?: string;
  visible_ids: string[];
  module_map?: Record<string, string | null>;
  files: Record<string, string>;
}

export interface SummarizedTest {
  id: string;
  file: string;
  name: string;
  module: string | null;
  outcome: 'passed' | 'failed' | 'skipped' | 'error';
  message: string;
  where: string;
  ms: number;
  blocked: boolean;
}

export interface ModuleSummary {
  passed: number;
  failed: number;
}

export function summarize(rows: RunnerRow[] | undefined, kit: KitData) {
  const byId = new Map<string, RunnerRow>();
  const collectErrors = new Map<string, RunnerRow>();
  for (const row of rows || []) {
    if (row.outcome === 'collect-error') collectErrors.set(row.id.split('::')[0], row);
    else byId.set(row.id, row);
  }

  const tests: SummarizedTest[] = (kit.visible_ids || []).map((id) => {
    const file = id.split('::')[0];
    const row = byId.get(id);
    const broken = collectErrors.get(file);
    const outcome: SummarizedTest['outcome'] = row
      ? row.outcome === 'passed'
        ? 'passed'
        : row.outcome === 'skipped'
          ? 'skipped'
          : 'failed'
      : 'error';
    let message = row?.message || '';
    const where = (!row && broken ? broken.where : row?.where) || '';
    if (!row && broken) message = broken.message || '';
    else if (!row) message = 'This test did not run.';
    return {
      id,
      file,
      name: id.split('::').slice(1).join('::'),
      module: kit.module_map?.[file] || null,
      outcome,
      message,
      where,
      ms: row?.ms || 0,
      blocked: !row && Boolean(broken),
    };
  });

  const modules: Record<string, ModuleSummary> = {};
  for (const t of tests) {
    if (!t.module) continue;
    const m = (modules[t.module] ||= { passed: 0, failed: 0 });
    if (t.outcome === 'passed') m.passed += 1;
    else m.failed += 1;
  }

  const passed = tests.filter((t) => t.outcome === 'passed').length;
  return { tests, modules, passed, failed: tests.length - passed, total: tests.length };
}

export function sortTests(tests: SummarizedTest[]): SummarizedTest[] {
  const order: Record<SummarizedTest['outcome'], number> = {
    failed: 0,
    error: 0,
    skipped: 1,
    passed: 2,
  };
  return [...tests].sort((a, b) => order[a.outcome] - order[b.outcome]);
}
