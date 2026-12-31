import { expect, test } from "vitest";
import { pairsOf } from "../src/lib/evidence";

const part = (said: string, found: string, closeness: number, ...shared: string[]) => ({
  said,
  found,
  closeness,
  shared: shared.map((word) => ({ said: word, found: word })),
});

test("parts found in the same sentence become one pair, with the text between them", () => {
  const memory = "a teacher has cancer, and he cooks drugs";
  const pairs = pairsOf(
    [
      part("a teacher has cancer", "Walter, a teacher, has cancer.", 0.7, "teacher", "cancer"),
      part("he cooks drugs", "Walter, a teacher, has cancer.", 0.6),
    ],
    memory,
  );
  expect(pairs).toHaveLength(1);
  expect(pairs[0].said).toBe(memory);
  expect(pairs[0].shared.map((word) => word.said)).toEqual(["teacher", "cancer"]);
});

test("a part no closer than unrelated texts is not shown as a match", () => {
  const pairs = pairsOf(
    [part("a fish", "Nemo is a fish.", 0.6, "fish"), part("in space", "Nemo is a fish.", 0.45)],
    "a fish in space",
  );
  expect(pairs.map((pair) => pair.matched)).toEqual([true, false]);
});

test("parts that are missing from the memory are still joined", () => {
  const pairs = pairsOf([part("one", "Same.", 0.6), part("two", "Same.", 0.6)], "another text");
  expect(pairs[0].said).toBe("one, two");
});
