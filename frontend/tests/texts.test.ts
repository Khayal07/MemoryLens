import { expect, test } from "vitest";
import { az } from "../src/i18n/az";
import { en, type Key } from "../src/i18n/en";

test("every text has the same blanks in both languages", () => {
  const blanks = (text: string) => (text.match(/\{\w+\}/g) ?? []).sort().join();
  const different = (Object.keys(en) as Key[]).filter((key) => blanks(az[key]) !== blanks(en[key]));
  expect(different).toEqual([]);
});
