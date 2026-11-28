import { describe, expect, it } from 'vitest';
import { BLINK_GAP, createBlink, type BlinkMood } from '../components/interviewer/blink';

/** Small seeded generator, so a failure repeats. */
function seeded(seed: number) {
    return () => {
        seed = (seed * 1664525 + 1013904223) % 4294967296;
        return seed / 4294967296;
    };
}

/** Run ten minutes at 30 frames a second and return the times at which a blink began. */
function blinkStarts(mood: BlinkMood) {
    const blink = createBlink(seeded(7));
    blink.setMood(mood, 0);
    const starts: number[] = [];
    let previous = 0;
    for (let frame = 0; frame < 600 * 30; frame++) {
        const now = frame / 30;
        const closed = blink.update(now);
        expect(closed).toBeGreaterThanOrEqual(0);
        expect(closed).toBeLessThanOrEqual(1);
        if (closed > 0 && previous === 0) starts.push(now);
        previous = closed;
    }
    return starts;
}

describe('Cue blink', () => {
    it.each(['rest', 'speaking', 'thinking'] as const)(
        'keeps %s blinks inside their interval',
        mood => {
            const starts = blinkStarts(mood);
            const gaps = starts.slice(1).map((time, index) => time - starts[index]);
            const doubles = gaps.filter(gap => gap < 1);
            const singles = gaps.filter(gap => gap >= 1);
            const [shortest, longest] = BLINK_GAP[mood];
            expect(singles.length).toBeGreaterThan(40);
            // A gap is measured start to start, so it also holds one blink (0.19 s) and a frame of rounding.
            expect(Math.min(...singles)).toBeGreaterThanOrEqual(shortest);
            expect(Math.max(...singles)).toBeLessThanOrEqual(longest + 0.3);
            expect(doubles.length).toBeGreaterThan(0);
            expect(doubles.length).toBeLessThan(singles.length / 2);
        }
    );

    it('blinks more often while speaking than while thinking', () => {
        expect(blinkStarts('speaking').length).toBeGreaterThan(
            blinkStarts('thinking').length * 1.5
        );
    });
});
