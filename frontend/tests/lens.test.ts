import { expect, test } from "vitest";
import { rubber, springStep, type Spring } from "../src/lib/lens";

function run(steps: number, dt: number, from: Spring = { x: 0, v: 0 }): Spring {
  const spring = { ...from };
  for (let i = 0; i < steps; i++) springStep(spring, 100, dt, 17, 0.74);
  return spring;
}

test("the spring comes to rest at its goal", () => {
  const { x, v } = run(120, 1 / 60);
  expect(x).toBeCloseTo(100, 3);
  expect(v).toBeCloseTo(0, 2);
});

test("dropped frames don't change the movement", () => {
  const smooth = run(12, 1 / 120);
  const choppy = run(2, 6 / 120);
  expect(choppy.x).toBeCloseTo(smooth.x, 6);
  expect(choppy.v).toBeCloseTo(smooth.v, 6);
});

test("a spring that is caught keeps its speed", () => {
  const flick = run(1, 1 / 60, { x: 0, v: 2000 });
  expect(flick.x).toBeGreaterThan(run(1, 1 / 60).x + 20);
});

test("past the end the lens follows less and less", () => {
  expect(rubber(50, 0, 100)).toBe(50);
  const [near, far] = [rubber(120, 0, 100), rubber(400, 0, 100)];
  expect(near).toBeGreaterThan(100);
  expect(near).toBeLessThan(120);
  expect(far).toBeLessThan(146);
  expect(rubber(-20, 0, 100)).toBeCloseTo(100 - near, 6);
});
