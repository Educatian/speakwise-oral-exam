/** What Cue is doing, as far as her eyelids care. People blink more while talking and less while thinking. */
export type BlinkMood = 'rest' | 'speaking' | 'thinking';

/** Seconds between blinks, shortest and longest. */
export const BLINK_GAP: Record<BlinkMood, readonly [number, number]> = {
    rest: [3, 6],
    speaking: [2, 4],
    thinking: [5, 8]
};
const CLOSE = .07;
const OPEN = .12;
const DOUBLE_CHANCE = .2;
const DOUBLE_PAUSE = .1;

/**
 * Random blinks. Call `update` once a frame with the time in seconds; it returns how closed the eyelids are, 0 to 1.
 * About one blink in five is a double.
 */
export function createBlink(random: () => number = Math.random) {
    let mood: BlinkMood = 'rest';
    let next = 1 + random() * 2;
    let started = -1;
    let doubled = false;
    const gap = () => BLINK_GAP[mood][0] + random() * (BLINK_GAP[mood][1] - BLINK_GAP[mood][0]);
    return {
        setMood(value: BlinkMood, now: number) {
            if (value === mood) return;
            mood = value;
            // Do not sit out a long thinking gap after she starts to speak.
            if (started < 0) next = Math.min(next, now + gap());
        },
        update(now: number): number {
            if (started < 0) {
                if (now < next) return 0;
                started = now;
            }
            const age = now - started;
            if (age < CLOSE) return age / CLOSE;
            if (age < CLOSE + OPEN) return 1 - (age - CLOSE) / OPEN;
            started = -1;
            if (!doubled && random() < DOUBLE_CHANCE) {
                doubled = true;
                next = now + DOUBLE_PAUSE;
            } else {
                doubled = false;
                next = now + gap();
            }
            return 0;
        }
    };
}
