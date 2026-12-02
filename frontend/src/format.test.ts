import { expect, test } from 'vitest'
import { compactVolume } from './format'

test('compactVolume shortens to whole K, or M and B with one decimal', () => {
  expect(compactVolume(850_000)).toBe('850K')
  expect(compactVolume(12_345_678)).toBe('12.3M')
  expect(compactVolume(1_234_000_000)).toBe('1.2B')
  expect(compactVolume(950)).toBe('950')
})
