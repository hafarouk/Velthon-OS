"""Motivation lines for each mode — VELTHON's own words, used by the message bar and the screensaver.

The message bar shows the same set as the screensaver, so what glides across the top is what fills the screen when
the laptop rests. Your own message (written in the bar) always comes first.
"""
import time

LINES = {
    "everyday": [
        "Small steps every day add up to big changes.",
        "Start where you are. Use what you have. Do what you can.",
        "Today is a good day to begin again.",
        "Be kind to yourself. You are doing better than you think.",
        "Progress, not perfection.",
        "One good choice can change the whole day.",
        "Rest is part of the work.",
        "Make room for what matters.",
        "Your pace is the right pace.",
        "Every finished task makes the next one lighter.",
        "Breathe in calm. Breathe out the rush.",
        "Good things take time. Keep going.",
        "Choose the next right thing.",
        "Light the way for someone today.",
        "You have done hard things before. You can do this too.",
    ],
    "student": [
        "Every expert was once a beginner.",
        "Learn something today that your future self will thank you for.",
        "Mistakes are proof that you are trying.",
        "Focus for 25 minutes. Then breathe. Then again.",
        "Questions are the start of every good answer.",
        "Read a page. Then one more.",
        "Understanding beats memorising.",
        "Your effort today is your grade tomorrow.",
        "Ask for help: it is how the best learn fastest.",
        "One chapter at a time.",
        "Curiosity is your superpower.",
        "Practice makes progress.",
        "Notes now save hours later.",
        "You are not behind. You are learning.",
        "Hard subjects become easy subjects with time.",
    ],
    "work": [
        "Do the most important thing first.",
        "Clear goals, clear mind.",
        "Done is better than perfect. Then make it better.",
        "Great teams are built one honest conversation at a time.",
        "Plan the day, then work the plan.",
        "Every problem is a project waiting for a plan.",
        "Quality is a habit, not an act.",
        "Listen first. Then lead.",
        "Small wins build big results.",
        "Focus on what you can move today.",
        "Keep promises small and keep them all.",
        "Simplify, then add value.",
        "Customers remember how you made them feel.",
        "Measure what matters.",
        "Take a break. Better ideas come back with you.",
    ],
    "web": [
        "Enjoy the moment. You earned it.",
        "Share something that made you smile.",
        "Look up from the screen once in a while.",
        "Good stories are better shared.",
        "Call someone you miss.",
        "Laugh a little today.",
        "Find a song that lifts you up.",
        "Rest your eyes: look far away for 20 seconds.",
        "Be curious. Explore something new.",
        "Kind words travel far.",
        "Make today a little brighter for someone.",
        "Unplug for a walk. The world is beautiful.",
    ],
}


def lines(mode=None):
    from velthon import common as C
    m = mode or C.settings().get("mode", "everyday")
    return LINES.get(m, LINES["everyday"])


def current(mode=None, every=60):
    """The line for now: the message bar and the screensaver show the same one at the same time."""
    ls = lines(mode)
    return ls[int(time.time() // every) % len(ls)]
