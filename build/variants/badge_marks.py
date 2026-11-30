"""Badge marks shared by every badge style (the owner, 2026-11-29: "pic one should be a chair", the Olympic torch
"underwhelming", "Founder should be something like foundry cast that makes something").

Each mark is drawn filled on a 100 by 100 grid: the body takes the caller's fill, #101A16 cuts the dark details, and
HOT (#F2B04A) is the flame and the molten metal. `mark(name, fill, size)` scales one to a caller's grid.
"""

HOT = "#F2B04A"

MARKS = {
    "chair": ('<path d="M30 54V20q0-8 8-8h24q8 0 8 8v34z"/>'
             + "".join(f'<circle cx="{x}" cy="{y}" r="3.2" fill="#101A16"/>' for x, y in ((42, 26), (58, 26), (42, 40), (58, 40)))
             + '<rect x="16" y="36" width="18" height="7" rx="3"/><rect x="66" y="36" width="18" height="7" rx="3"/>'
               '<rect x="19" y="41" width="7" height="15"/><rect x="74" y="41" width="7" height="15"/>'
               '<rect x="14" y="54" width="72" height="12" rx="3"/><path d="M20 66h8l-2 24h-8z"/><path d="M72 66h8l2 24h-8z"/>'),
    "foundry": ('<g transform="rotate(48 32 26)"><path d="M14 12h36l-7 30H21z"/><path d="M17 15.5h30l-1.3 5.5H18.3z" fill="#F2B04A"/>'
               '<rect x="-2" y="24" width="18" height="6" rx="3"/></g>'
               '<path d="M50 38c8 4 10 12 10 22" fill="none" stroke="#F2B04A" stroke-width="8" stroke-linecap="round"/>'
               '<circle cx="72" cy="40" r="3.4" fill="#F2B04A"/><circle cx="76" cy="50" r="2.4" fill="#F2B04A"/>'
               '<circle cx="44" cy="52" r="2.4" fill="#F2B04A"/>'
               '<path d="M52 62l4-6h8l4 6z"/><rect x="10" y="62" width="80" height="28" rx="3"/>'
               '<rect x="10" y="74.5" width="40" height="3" fill="#101A16" opacity=".6"/>'
               '<rect x="56" y="66" width="28" height="20" rx="2" fill="#101A16"/>'
               '<path d="M70 67.5l3.2 6.6 7.2.9-5.3 5 1.4 7.1-6.5-3.6-6.5 3.6 1.4-7.1-5.3-5 7.2-.9z" fill="#F2B04A"/>'),
    "torch": ('<path d="M50 6C61 19 65 28 58 39c7-4 8-10 7-15 8 11 6 24-8 30H43C30 48 29 35 38 24c0 6 2 10 6 12-4-11 0-20 6-30Z"/>'
             '<path d="M50 26c5 6 7 11 4 17-1 3-3 5-4 5s-3-2-4-5c-3-6-1-11 4-17Z" fill="#F2B04A"/>'
             '<path d="M32 56H68L60 68H40Z"/><rect x="36" y="60" width="28" height="3" fill="#101A16" opacity=".55"/>'
             '<path d="M41 68H59L55 96H45Z"/><rect x="43" y="78" width="14" height="4" fill="#101A16" opacity=".55"/>'
             '<g stroke="#F2B04A" stroke-width="5" stroke-linecap="round"><path d="M18 22l8 6M82 22l-8 6M12 42h9M88 42h-9"/></g>'),
    # All-Weather: a rain cloud (issue #7, the runner who races whatever the sky does)
    "cloud": ('<path d="M26 62a16 16 0 0 1 2-32 22 22 0 0 1 42 6 13 13 0 0 1-2 26z"/>'
              '<g stroke="#8FD0F5" stroke-width="6" stroke-linecap="round"><path d="M34 72l-5 12M52 72l-5 12M70 72l-5 12"/></g>'),
}


def mark(name: str, fill: str = "#F5F1EA", size: float = 100) -> str:
    """One mark on a size-by-size grid, its body in fill."""
    return f'<g fill="{fill}" transform="scale({size / 100:.3f})">{MARKS[name]}</g>'
