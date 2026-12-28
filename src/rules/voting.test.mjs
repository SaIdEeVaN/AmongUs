// Run with `npm test` (Node 22.18 or newer strips the types itself). The cases match server/tests/test_rules.py.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { SKIP, describeTally, tallyVotes, votesNeeded } from './voting.ts';

const votes = ({ skip = 0, ...teams }) => [
  ...Object.entries(teams).flatMap(([team, count]) => Array(count).fill(team)),
  ...Array(skip).fill(SKIP),
];
const outcome = (ballots) => {
  const { ejected, reason } = tallyVotes(votes(ballots));
  return [ejected, reason];
};

test('the team with the most votes is ejected without needing more than half', () => {
  assert.deepEqual(outcome({ A: 5, B: 3, C: 2, skip: 2 }), ['A', 'ejected']);
  assert.deepEqual(outcome({ X: 5, Y: 3, skip: 4 }), ['X', 'ejected']);
});

test('a tie for the lead ejects nobody', () => {
  assert.deepEqual(outcome({ A: 4, B: 4, skip: 1 }), [null, 'tie']);
});

test('the leader needs at least one third of the valid votes', () => {
  assert.deepEqual(outcome({ A: 3, B: 2, C: 2, D: 2, E: 2 }), [null, 'floor']); // 3 of 11
  assert.deepEqual(outcome({ A: 4, B: 2, C: 2, D: 2, E: 2 }), ['A', 'ejected']); // 4 of 12, exactly a third
});

test('Skip counts as a valid vote but never ejects', () => {
  assert.deepEqual(outcome({ A: 4, skip: 5 }), [null, 'skip']);
  assert.deepEqual(outcome({ A: 4, skip: 4 }), [null, 'tie']);
  assert.deepEqual(outcome({ skip: 3 }), [null, 'skip']);
});

test('no ballots means no ejection', () => {
  assert.deepEqual(outcome({}), [null, 'no_votes']);
});

test('votesNeeded is the smallest count that passes the floor', () => {
  assert.deepEqual([1, 3, 4, 11, 12, 13].map(votesNeeded), [1, 1, 2, 4, 4, 5]);
});

test('every outcome has a sentence, and none of them states the old rule', () => {
  for (const ballots of [{ A: 5, B: 2 }, { A: 2, B: 2 }, { A: 1, skip: 2 }, { A: 3, B: 2, C: 2, D: 2, E: 2 }, {}]) {
    const text = describeTally(tallyVotes(votes(ballots)));
    assert.match(text, /\.$/);
    assert.doesNotMatch(text, /majority|50%/i);
  }
});
