"""Koyu tema CSS üreticisi:  python scripts/tema_css.py   ->  static/theme.css

Şablonlardaki Tailwind renk sınıflarını (bg-white, text-slate-800, border-teal-200, hover:bg-slate-50 ...) tarar ve
her biri için `html.dark` altında koyu karşılığını yazar. Böylece şablonlara tek tek `dark:` sınıfı eklemek gerekmez;
yeni sayfalar da kendiliğinden koyu temaya uyar. Yeni bir renk sınıfı kullandıysanız bu betiği tekrar çalıştırın
(test paketi unutulursa uyarır).

Kurallar (özet):
  - Açık yüzeyler (bg-white, bg-slate-50..300, bg-<renk>-50..200) koyulaşır; renkli olanlar yarı saydam renk tonu olur.
  - Koyu yazılar (text-slate-500..950) açılır; renkli koyu yazılar (text-teal-700..950) aynı rengin açık tonuna döner.
  - Açık kenarlıklar koyulaşır. Doygun renkler (bg-teal-600 düğmeler, koyu bölümler) olduğu gibi kalır.
  - Yarı saydam beyaz (bg-white/10 gibi, koyu zemin üstündeki katmanlar) ve beyaz yazı dokunulmaz.
  - hover:/focus:/group-hover: varyantları her zaman yeniden yazılır (temel kural onları ezmesin diye).
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "theme.css"
SCAN = [("templates", "*.html"), ("static", "*.js"), ("app", "*.py")]

PALETTE = {"slate":{"50":"#f8fafc","100":"#f1f5f9","200":"#e2e8f0","300":"#cbd5e1","400":"#94a3b8","500":"#64748b","600":"#475569","700":"#334155","800":"#1e293b","900":"#0f172a","950":"#020617"},"gray":{"50":"#f9fafb","100":"#f3f4f6","200":"#e5e7eb","300":"#d1d5db","400":"#9ca3af","500":"#6b7280","600":"#4b5563","700":"#374151","800":"#1f2937","900":"#111827","950":"#030712"},"zinc":{"50":"#fafafa","100":"#f4f4f5","200":"#e4e4e7","300":"#d4d4d8","400":"#a1a1aa","500":"#71717a","600":"#52525b","700":"#3f3f46","800":"#27272a","900":"#18181b","950":"#09090b"},"neutral":{"50":"#fafafa","100":"#f5f5f5","200":"#e5e5e5","300":"#d4d4d4","400":"#a3a3a3","500":"#737373","600":"#525252","700":"#404040","800":"#262626","900":"#171717","950":"#0a0a0a"},"stone":{"50":"#fafaf9","100":"#f5f5f4","200":"#e7e5e4","300":"#d6d3d1","400":"#a8a29e","500":"#78716c","600":"#57534e","700":"#44403c","800":"#292524","900":"#1c1917","950":"#0c0a09"},"red":{"50":"#fef2f2","100":"#fee2e2","200":"#fecaca","300":"#fca5a5","400":"#f87171","500":"#ef4444","600":"#dc2626","700":"#b91c1c","800":"#991b1b","900":"#7f1d1d","950":"#450a0a"},"orange":{"50":"#fff7ed","100":"#ffedd5","200":"#fed7aa","300":"#fdba74","400":"#fb923c","500":"#f97316","600":"#ea580c","700":"#c2410c","800":"#9a3412","900":"#7c2d12","950":"#431407"},"amber":{"50":"#fffbeb","100":"#fef3c7","200":"#fde68a","300":"#fcd34d","400":"#fbbf24","500":"#f59e0b","600":"#d97706","700":"#b45309","800":"#92400e","900":"#78350f","950":"#451a03"},"yellow":{"50":"#fefce8","100":"#fef9c3","200":"#fef08a","300":"#fde047","400":"#facc15","500":"#eab308","600":"#ca8a04","700":"#a16207","800":"#854d0e","900":"#713f12","950":"#422006"},"lime":{"50":"#f7fee7","100":"#ecfccb","200":"#d9f99d","300":"#bef264","400":"#a3e635","500":"#84cc16","600":"#65a30d","700":"#4d7c0f","800":"#3f6212","900":"#365314","950":"#1a2e05"},"green":{"50":"#f0fdf4","100":"#dcfce7","200":"#bbf7d0","300":"#86efac","400":"#4ade80","500":"#22c55e","600":"#16a34a","700":"#15803d","800":"#166534","900":"#14532d","950":"#052e16"},"emerald":{"50":"#ecfdf5","100":"#d1fae5","200":"#a7f3d0","300":"#6ee7b7","400":"#34d399","500":"#10b981","600":"#059669","700":"#047857","800":"#065f46","900":"#064e3b","950":"#022c22"},"teal":{"50":"#f0fdfa","100":"#ccfbf1","200":"#99f6e4","300":"#5eead4","400":"#2dd4bf","500":"#14b8a6","600":"#0d9488","700":"#0f766e","800":"#115e59","900":"#134e4a","950":"#042f2e"},"cyan":{"50":"#ecfeff","100":"#cffafe","200":"#a5f3fc","300":"#67e8f9","400":"#22d3ee","500":"#06b6d4","600":"#0891b2","700":"#0e7490","800":"#155e75","900":"#164e63","950":"#083344"},"sky":{"50":"#f0f9ff","100":"#e0f2fe","200":"#bae6fd","300":"#7dd3fc","400":"#38bdf8","500":"#0ea5e9","600":"#0284c7","700":"#0369a1","800":"#075985","900":"#0c4a6e","950":"#082f49"},"blue":{"50":"#eff6ff","100":"#dbeafe","200":"#bfdbfe","300":"#93c5fd","400":"#60a5fa","500":"#3b82f6","600":"#2563eb","700":"#1d4ed8","800":"#1e40af","900":"#1e3a8a","950":"#172554"},"indigo":{"50":"#eef2ff","100":"#e0e7ff","200":"#c7d2fe","300":"#a5b4fc","400":"#818cf8","500":"#6366f1","600":"#4f46e5","700":"#4338ca","800":"#3730a3","900":"#312e81","950":"#1e1b4b"},"violet":{"50":"#f5f3ff","100":"#ede9fe","200":"#ddd6fe","300":"#c4b5fd","400":"#a78bfa","500":"#8b5cf6","600":"#7c3aed","700":"#6d28d9","800":"#5b21b6","900":"#4c1d95","950":"#2e1065"},"purple":{"50":"#faf5ff","100":"#f3e8ff","200":"#e9d5ff","300":"#d8b4fe","400":"#c084fc","500":"#a855f7","600":"#9333ea","700":"#7e22ce","800":"#6b21a8","900":"#581c87","950":"#3b0764"},"fuchsia":{"50":"#fdf4ff","100":"#fae8ff","200":"#f5d0fe","300":"#f0abfc","400":"#e879f9","500":"#d946ef","600":"#c026d3","700":"#a21caf","800":"#86198f","900":"#701a75","950":"#4a044e"},"pink":{"50":"#fdf2f8","100":"#fce7f3","200":"#fbcfe8","300":"#f9a8d4","400":"#f472b6","500":"#ec4899","600":"#db2777","700":"#be185d","800":"#9d174d","900":"#831843","950":"#500724"},"rose":{"50":"#fff1f2","100":"#ffe4e6","200":"#fecdd3","300":"#fda4af","400":"#fb7185","500":"#f43f5e","600":"#e11d48","700":"#be123c","800":"#9f1239","900":"#881337","950":"#4c0519"}}
NEUTRAL = {"slate", "gray", "zinc", "neutral", "stone"}
PROPS = {"bg", "text", "border", "divide", "ring", "outline", "from", "via", "to"}
TOKEN = re.compile(r"(?<![\w-])((?:[a-z-]+:)*)(bg|text|border|divide|ring|outline|from|via|to)(-[trblxy])?-(white|black|"
                   + "|".join(PALETTE) + r")(?:-(\d{2,3}))?(?:/(\d{1,3}))?(?![\w-])")
PSEUDO = {"hover": ":hover", "focus": ":focus", "active": ":active", "focus-within": ":focus-within",
          "focus-visible": ":focus-visible", "disabled": ":disabled", "visited": ":visited",
          "before": "::before", "after": "::after"}
RESPONSIVE = {"sm", "md", "lg", "xl", "2xl", "max-sm", "max-md", "max-lg", "max-xl"}
KNOWN = set(PSEUDO) | RESPONSIVE | {"group-hover", "placeholder"}

SURFACE = "#141f36"      # kart / menü zemini (bg-white karşılığı)
PAGE = "#090f1d"         # sayfa zemini
TEXT_N = {"950": "#f8fafc", "900": "#f1f5f9", "800": "#e2e8f0", "700": "#cbd5e1", "600": "#aab6c8", "500": "#94a3b8"}
BG_N = {"50": .05, "100": .09, "200": .16, "300": .26}          # açık gri yüzeyler -> şeffaf gri katman
BG_C = {"50": .10, "100": .15, "200": .22}                     # açık renkli yüzeyler -> şeffaf renk tonu
BORDER_N = {"50": "#1e293b", "100": "#1e293b", "200": "#26334a", "300": "#334155", "400": "#475569"}


def rgb(hexv):
    h = hexv.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def rgba(hexv, a):
    r, g, b = rgb(hexv)
    return f"rgba({r}, {g}, {b}, {round(a, 3)})"


def with_alpha(value, alpha):
    if alpha is None:
        return value
    a = int(alpha) / 100
    if value.startswith("#"):
        return rgba(value, a)
    if value.startswith("rgba("):
        *c, old = value[5:-1].split(",")
        return f"rgba({','.join(c)}, {round(float(old) * a, 3)})"
    return value


def original(color, shade):
    if color == "white":
        return "#ffffff"
    if color == "black":
        return "#000000"
    return PALETTE[color].get(shade or "500")


def dark_value(prop, color, shade, alpha):
    """Koyu temadaki değer; değişmeyecekse None."""
    if color == "black":
        return None
    kind = "bg" if prop in ("bg", "from", "via", "to") else "text" if prop == "text" else "line"
    if color == "white":
        if kind == "bg":
            return None if alpha is not None and int(alpha) <= 30 else with_alpha(SURFACE, alpha)
        if prop == "ring" and alpha is None:  # kart zemininden ayıran beyaz halka -> kart rengi
            return SURFACE
        return None
    s = shade or "500"
    neutral = color in NEUTRAL
    c500 = PALETTE[color]["500"]
    if kind == "bg":
        if neutral and s in BG_N:
            return with_alpha(rgba("#94a3b8", BG_N[s]), alpha)
        if not neutral and s in BG_C:
            return with_alpha(rgba(c500, BG_C[s]), alpha)
        return None
    if kind == "text":
        if neutral and s in TEXT_N:
            return with_alpha(TEXT_N[s], alpha)
        if not neutral and s in ("700", "800", "900", "950"):
            return with_alpha(PALETTE[color]["300"], alpha)
        if not neutral and s == "600":
            return with_alpha(PALETTE[color]["400"], alpha)
        return None
    if neutral and s in BORDER_N:
        return with_alpha(BORDER_N[s], alpha)
    if not neutral and s in ("50", "100", "200", "300"):
        return with_alpha(rgba(c500, .35), alpha)
    return None


def esc(cls):
    return re.sub(r"([:/.\[\]%#])", r"\\\1", cls)


def declarations(prop, side, value):
    if prop == "bg":
        return f"background-color: {value}"
    if prop == "text":
        return f"color: {value}"
    if prop in ("border", "divide"):
        sides = {"-t": "top", "-b": "bottom", "-l": "left", "-r": "right"}
        if side in sides:
            return f"border-{sides[side]}-color: {value}"
        if side == "-x":
            return f"border-left-color: {value}; border-right-color: {value}"
        if side == "-y":
            return f"border-top-color: {value}; border-bottom-color: {value}"
        return f"border-color: {value}"
    if prop == "ring":
        return f"--tw-ring-color: {value}"
    if prop == "outline":
        return f"outline-color: {value}"
    if prop == "from":
        return (f"--tw-gradient-from: {value} var(--tw-gradient-from-position); --tw-gradient-to: transparent "
                "var(--tw-gradient-to-position); --tw-gradient-stops: var(--tw-gradient-from), var(--tw-gradient-to)")
    if prop == "via":
        return (f"--tw-gradient-to: transparent var(--tw-gradient-to-position); --tw-gradient-stops: var(--tw-gradient-from), "
                f"{value} var(--tw-gradient-via-position), var(--tw-gradient-to)")
    if prop == "to":
        return f"--tw-gradient-to: {value} var(--tw-gradient-to-position)"
    return None


def selector(full, variants, prop):
    group = any(v == "group-hover" for v in variants)
    pseudo = "".join(PSEUDO.get(v, "") for v in variants if v not in ("before", "after"))
    pseudo += "".join(PSEUDO[v] for v in variants if v in ("before", "after"))
    base = f".{esc(full)}"
    if "placeholder" in variants:
        base += "::placeholder"
    if prop == "divide":
        base += " > :not([hidden]) ~ :not([hidden])"
    return f"html.dark {'.group:hover ' if group else ''}{base.replace('::placeholder', pseudo + '::placeholder') if 'placeholder' in variants else base + pseudo}"


def scan():
    """-> {sınıf: (varyantlar, prop, yan, renk, ton, alfa)} ve parlak zeminle aynı öğede geçen yazı sınıfları"""
    found, cooccur = {}, {}
    for folder, pattern in SCAN:
        for path in (ROOT / folder).rglob(pattern):
            if path.name == "tema_css.py":
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for m in TOKEN.finditer(text):
                variants = [v for v in m.group(1).split(":") if v]
                found[m.group(0)] = (variants, m.group(2), m.group(3) or "", m.group(4), m.group(5), m.group(6))
            for attr in re.findall(r'class="([^"]*)"', text):
                toks = [t.group(0) for t in TOKEN.finditer(attr)]
                bright = [t for t in toks if re.fullmatch(r"bg-(?!slate|gray|zinc|neutral|stone|white|black)[a-z]+-(300|400|500)", t)]
                for t in toks:
                    if bright and t.startswith("text-"):
                        cooccur.setdefault(t, set()).update(bright)
    return found, cooccur


def build():
    found, cooccur = scan()
    rules = []
    for full in sorted(found):
        variants, prop, side, color, shade, alpha = found[full]
        if prop in ("from", "via", "to") and side:
            continue
        if any(v not in KNOWN for v in variants):  # bilinmeyen varyant (dark:, peer-* ...): dokunma
            continue
        value = dark_value(prop, color, shade, alpha)
        if value is None:
            if not variants or all(v in RESPONSIVE for v in variants):
                continue
            value = with_alpha(original(color, shade), alpha)  # varyantı yeniden yaz ki temel kural ezmesin
            if value is None:
                continue
        decl = declarations(prop, side, value)
        if not decl:
            continue
        sel = selector(full, variants, prop)
        if prop == "text" and full in cooccur:  # parlak renkli rozet üstündeki koyu yazı aynen kalsın
            sel += "".join(f':not([class*="{b}"])' for b in sorted(cooccur[full]))
        rules.append(f"{sel} {{ {decl} }}")
    head = f"""/* Bu dosya scripts/tema_css.py tarafından üretildi; elle düzenlemeyin. */
html.dark {{ color-scheme: dark; }}
html.dark body {{ background: {PAGE} !important; color: #e2e8f0; }}
html.dark .glass-card {{ background: rgba(20, 31, 54, 0.92); }}
html.dark .site-logo {{ background: #ffffff; border-radius: 0.75rem; padding: 0.3rem 0.5rem; }}
html.dark .ap-footer {{ background: #020617; }}
html.dark input:not([type=checkbox]):not([type=radio]):not([type=range]):not([type=file]), html.dark select, html.dark textarea {{
    background-color: {PAGE}; color: #e2e8f0; border-color: #334155; }}
html.dark input::placeholder, html.dark textarea::placeholder {{ color: #64748b; }}
html.dark [class*="shadow"] {{ --tw-shadow-color: rgba(0, 0, 0, 0.45); }}
html.dark ::-webkit-scrollbar-thumb {{ background: #334155; }}
"""
    tail = """
/* Doygun düğmeler koyu zeminde beyaz yazıyla yeterli kontrast versin diye bir ton koyulaştırılır. */
html.dark .bg-teal-600 { background-color: #0f766e; }
html.dark .hover\\:bg-teal-700:hover, html.dark .bg-teal-700 { background-color: #115e59; }
html.dark .bg-emerald-600 { background-color: #047857; }
html.dark .hover\\:bg-emerald-700:hover { background-color: #065f46; }
html.dark input[type=file]::file-selector-button { background: #1e293b; color: #e2e8f0; border: 0; border-radius: 0.5rem; padding: 0.35rem 0.75rem; margin-right: 0.75rem; }
html.dark .text-rose-600, html.dark .text-rose-700, html.dark .deadline-badge.text-rose-500, html.dark .deadline-badge.text-red-600 { color: #fda4af; }
"""
    return head + "\n".join(rules) + "\n" + tail, len(rules)


def missing():
    """Test için: şablonlarda olup theme.css'te kuralı bulunmayan (ama koyu karşılığı gereken) sınıflar."""
    css = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
    expected, _ = build()
    return [] if css == expected else ["theme.css güncel değil: python scripts/tema_css.py"]


if __name__ == "__main__":
    css, n = build()
    OUT.write_text(css, encoding="utf-8")
    print(f"{OUT.relative_to(ROOT)}: {n} kural yazıldı.")
    sys.exit(0)
