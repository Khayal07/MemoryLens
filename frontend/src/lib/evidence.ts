import type { Evidence } from "./types";

/** Two unrelated texts already get a closeness of about 0.48. */
const MATCH = 0.5;

export interface Pair {
  matched: boolean;
  said: string;
  found: string;
  shared: Evidence["shared"];
}

/** What to show next to each other. Neighbouring parts of the memory that were found in
 *  the same sentence, or nowhere, become one. */
export function pairsOf(evidence: Evidence[], memory: string): Pair[] {
  const pairs: Pair[] = [];
  for (const part of evidence) {
    const matched = part.closeness >= MATCH;
    const last = pairs.at(-1);
    if (last && last.matched === matched && (!matched || last.found === part.found)) {
      last.said = passage(memory, last.said, part.said);
      last.shared = [...last.shared, ...part.shared];
    } else {
      pairs.push({ matched, said: part.said, found: part.found, shared: part.shared });
    }
  }
  return pairs;
}

/** The memory from the first part to the second, with the punctuation in between. */
function passage(memory: string, first: string, second: string): string {
  const from = memory.indexOf(first);
  const to = memory.indexOf(second, from + first.length);
  return from < 0 || to < 0 ? `${first}, ${second}` : memory.slice(from, to + second.length);
}
