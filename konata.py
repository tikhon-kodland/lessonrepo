#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""yarik.py — выводит фотографию в терминале цветными символами.

Каждый символ — это половина блока (U+2580 "▀"): верхняя половина символа
красится в цвет верхнего пикселя, нижняя — в цвет нижнего. Так на одну
строку терминала приходится два ряда пикселей, и картинка получается
вдвое плотнее, чем при обычном ASCII-арте.

Использование:
    python yarik.py                    # ищет yarik.jpg рядом со скриптом,
                                       # иначе берёт картинку из буфера обмена
    python yarik.py photo.jpg          # любая картинка
    python yarik.py photo.jpg --width 60
    python yarik.py photo.jpg --ascii      # без цвета, только символы
    python yarik.py photo.jpg --no-sharpen # без повышения резкости

Картинка занимает весь терминал (чем больше окно и мельче шрифт —
тем она чётче). После уменьшения включается unsharp mask и лёгкая
коррекция контраста/насыщенности, чтобы не мылило.

Если запустить скрипт не в настоящем терминале (например, из панели
вывода VS Code / Code Runner), он сам откроет отдельное окно консоли.
Флаг --here отключает это и печатает прямо в текущий поток.

Требуется Pillow:  pip install pillow
"""

import argparse
import ctypes
import os
import shutil
import subprocess
import sys

try:
    from PIL import Image, ImageEnhance, ImageFilter, ImageGrab
except ImportError:  # pragma: no cover - зависит от окружения
    sys.exit("Нужен Pillow. Установите: pip install pillow")

RESET = "\x1b[0m"
HALF_BLOCK = "\u2580"  # ▀
LOWER_HALF_BLOCK = "\u2584"  # ▄
ASCII_RAMP = " .:-=+*#%@"

TITLE = "БОСС ЛАРПА"

# Трафаретный шрифт 5x7 для заголовка (нужны только буквы из TITLE)
FONT_5X7 = {
    "Б": ("#### ", "#....", "#....", "###..", "#..#.", "#..#.", "###.."),
    "О": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "С": (".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."),
    "Л": (".###.", ".#..#", ".#..#", ".#..#", ".#..#", ".#..#", "#...#"),
    "А": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "Р": ("####.", "#...#", "#...#", "#...#", "####.", "#....", "#...."),
    "П": ("#####", "#...#", "#...#", "#...#", "#...#", "#...#", "#...#"),
    " ": ("...", "...", "...", "...", "...", "...", "..."),
}

# Картинка, которая ищется рядом со скриптом, если путь не указан
DEFAULT_NAMES = ("yarik.jpg", "yarik.jpeg", "yarik.png", "yarik.webp", "yarik.bmp", "konata.png")


def enable_vt():
    """Включает обработку ANSI-кодов в старом cmd.exe и переводит вывод в UTF-8."""
    if os.name == "nt":
        kernel32 = ctypes.windll.kernel32
        for handle_id in (-11, -12):  # stdout, stderr
            handle = kernel32.GetStdHandle(handle_id)
            mode = ctypes.c_uint32()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                # 0x0004 = ENABLE_VIRTUAL_TERMINAL_PROCESSING
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def visible_terminal_size():
    """Размер видимого окна терминала (а не всего буфера прокрутки).

    shutil.get_terminal_size() на Windows может вернуть высоту буфера (например,
    9001 строку), из-за чего вывод уезжает вверх и заголовок не видно.
    """
    if os.name == "nt":
        try:
            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-11)  # stdout

            class COORD(ctypes.Structure):
                _fields_ = [("X", ctypes.c_short), ("Y", ctypes.c_short)]

            class SMALL_RECT(ctypes.Structure):
                _fields_ = [
                    ("Left", ctypes.c_short),
                    ("Top", ctypes.c_short),
                    ("Right", ctypes.c_short),
                    ("Bottom", ctypes.c_short),
                ]

            class CONSOLE_SCREEN_BUFFER_INFO(ctypes.Structure):
                _fields_ = [
                    ("dwSize", COORD),
                    ("dwCursorPosition", COORD),
                    ("wAttributes", ctypes.c_ushort),
                    ("srWindow", SMALL_RECT),
                    ("dwMaximumWindowSize", COORD),
                ]

            info = CONSOLE_SCREEN_BUFFER_INFO()
            if kernel32.GetConsoleScreenBufferInfo(handle, ctypes.byref(info)):
                cols = info.srWindow.Right - info.srWindow.Left + 1
                rows = info.srWindow.Bottom - info.srWindow.Top + 1
                if cols > 0 and rows > 0:
                    return cols, rows
        except Exception:
            pass
    return shutil.get_terminal_size((80, 24))


def find_default_image():
    """Ищет картинку рядом со скриптом."""
    here = os.path.dirname(os.path.abspath(__file__))
    for name in DEFAULT_NAMES:
        path = os.path.join(here, name)
        if os.path.isfile(path):
            return path
    return None


def load_from_clipboard():
    """Пытается достать картинку из буфера обмена (Windows/macOS)."""
    try:
        data = ImageGrab.grabclipboard()
    except Exception:
        return None
    if isinstance(data, Image.Image):
        return data
    if isinstance(data, list) and data:
        # В буфере список файлов — берём первый, который открывается как картинка
        for name in data:
            try:
                return Image.open(name)
            except Exception:
                continue
    return None


def load_image(source):
    """Открывает картинку и убирает прозрачность (кладёт на чёрный фон)."""
    if isinstance(source, Image.Image):
        img = source
    else:
        img = Image.open(source)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        background = Image.new("RGBA", img.size, (0, 0, 0, 255))
        img = Image.alpha_composite(background, img)
    return img.convert("RGB")


def fit_size(img_w, img_h, max_cols, max_rows, ascii_mode):
    """Подбирает размер так, чтобы картинка влезла в терминал и не сплющилась.

    Ячейка терминала примерно в два раза выше, чем шире, поэтому:
      * в режиме блоков один символ = 2 пикселя по вертикали -> h = w * h/w;
      * в режиме ascii один символ = 1 пиксель -> нужно сжатие по высоте в 2 раза.
    """
    width = max_cols
    height = int(round(width * img_h / img_w * (0.5 if ascii_mode else 1.0)))

    if not ascii_mode:
        if height % 2:
            height += 1
        max_px_rows = max_rows * 2
    else:
        max_px_rows = max_rows

    if height > max_px_rows:
        height = max_px_rows
        width = int(round(height * img_w / img_h * (2.0 if ascii_mode else 1.0)))
        width = max(width, 1)

    width = max(width, 1)
    height = max(height, 1)
    return width, height


def prepare_small(img, width, height, sharpen=True):
    """Уменьшает картинку до размера терминала и возвращает резкость.

    При сильном уменьшении (640px -> ~100px) картинка мылится, поэтому после
    ресайза поднимаем резкость (unsharp mask) и чуть добавляем контраст и цвет.
    """
    small = img.resize((width, height), Image.LANCZOS)
    if sharpen:
        small = small.filter(ImageFilter.UnsharpMask(radius=1.0, percent=140, threshold=2))
        small = ImageEnhance.Contrast(small).enhance(1.06)
        small = ImageEnhance.Color(small).enhance(1.10)
    return small


def render_blocks(img, width, height, sharpen=True):
    """Цветной вывод: верхняя половина символа = верхний пиксель, нижняя = нижний."""
    small = prepare_small(img, width, height, sharpen)
    pixels = small.load()
    lines = []

    for y in range(0, height, 2):
        y2 = min(y + 1, height - 1)
        parts = []
        prev_fg = prev_bg = None
        for x in range(width):
            fg = pixels[x, y]
            bg = pixels[x, y2]
            if fg != prev_fg:
                parts.append("\x1b[38;2;%d;%d;%dm" % fg)
                prev_fg = fg
            if bg != prev_bg:
                parts.append("\x1b[48;2;%d;%d;%dm" % bg)
                prev_bg = bg
            parts.append(HALF_BLOCK)
        parts.append(RESET)
        lines.append("".join(parts))

    return "\n".join(lines)


def render_ascii(img, width, height):
    """Запасной вариант без цвета: яркость пикселя -> символ из ASCII_RAMP."""
    small = img.convert("L").resize((width, height), Image.LANCZOS)
    pixels = small.load()
    last = len(ASCII_RAMP) - 1
    lines = []

    for y in range(height):
        row = []
        for x in range(width):
            row.append(ASCII_RAMP[pixels[x, y] * last // 255])
        lines.append("".join(row))

    return "\n".join(lines)


def banner_canvas(text):
    """Собирает трафарет надписи: список строк из '.' и '#'."""
    rows = [""] * 7
    for i, ch in enumerate(text.upper()):
        glyph = FONT_5X7.get(ch, FONT_5X7[" "])
        for r in range(7):
            rows[r] += glyph[r]
        if i < len(text) - 1:
            for r in range(7):
                rows[r] += " "  # зазор между буквами
    return rows


def banner_color(x, y, width):
    """Цвет букв: горизонтальный градиент золото -> оранжевый + тень сверху."""
    t = x / max(width - 1, 1)
    red = 255
    green = 215 - 115 * t
    blue = 20 + 40 * (1 - t)
    shade = 1.0 - 0.22 * (y / 6.0)
    return (
        int(red * shade),
        int(green * shade),
        int(blue * shade),
    )


def render_banner(text, term_cols):
    """Рисует надпись из цветных полублоков по центру терминала."""
    rows = banner_canvas(text)
    base_w = len(rows[0])
    if base_w == 0:
        return []

    # Масштаб: чем шире терминал, тем крупнее буквы (1..3)
    scale = min(3, max(1, (term_cols - 1) // base_w))
    width = base_w * scale

    # Каждый ряд трафарета -> scale одинаковых строк, каждый символ -> scale копий
    pixel_rows = []
    for row in rows:
        wide = "".join(ch * scale for ch in row)
        for _ in range(scale):
            pixel_rows.append(wide)
    if len(pixel_rows) % 2:
        pixel_rows.append("." * width)

    left = max((term_cols - width) // 2, 0)
    pad = " " * left
    lines = []

    for y in range(0, len(pixel_rows), 2):
        top_row = pixel_rows[y]
        bot_row = pixel_rows[y + 1]
        parts = []
        bg_filled = False  # был ли у предыдущей ячейки задан свой фон
        for x in range(width):
            top = top_row[x] == "#"
            bot = bot_row[x] == "#"
            if top and bot:
                fg = banner_color(x, y, width)
                bg = banner_color(x, y + 1, width)
                parts.append("\x1b[38;2;%d;%d;%dm\x1b[48;2;%d;%d;%dm%s" % (fg + bg + (HALF_BLOCK,)))
                bg_filled = True
            elif top:
                if bg_filled:
                    parts.append("\x1b[49m")  # вернуть стандартный фон терминала
                    bg_filled = False
                fg = banner_color(x, y, width)
                parts.append("\x1b[38;2;%d;%d;%dm%s" % (fg + (HALF_BLOCK,)))
            elif bot:
                if bg_filled:
                    parts.append("\x1b[49m")
                    bg_filled = False
                fg = banner_color(x, y + 1, width)
                parts.append("\x1b[38;2;%d;%d;%dm%s" % (fg + (LOWER_HALF_BLOCK,)))
            else:
                if bg_filled:
                    parts.append("\x1b[49m")
                    bg_filled = False
                parts.append(" ")
        lines.append(pad + "".join(parts) + RESET)

    return lines


def relaunch_in_new_console():
    """Открывает отдельное окно консоли и запускает скрипт в нём."""
    command = [sys.executable, os.path.abspath(__file__), "--pause"] + sys.argv[1:]
    flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    subprocess.Popen(command, creationflags=flags, close_fds=True)


def wait_enter():
    """Не даёт окну закрыться сразу после вывода картинки."""
    try:
        input("")
    except EOFError:
        pass


def main():
    parser = argparse.ArgumentParser(
        description="Показывает картинку в терминале цветными символами."
    )
    parser.add_argument("image", nargs="?", help="путь к картинке (по умолчанию yarik.jpg)")
    parser.add_argument("--width", type=int, help="ширина в символах (по умолчанию — по терминалу)")
    parser.add_argument("--ascii", action="store_true", help="без цвета, только символы")
    parser.add_argument("--here", action="store_true", help="не открывать новое окно консоли")
    parser.add_argument("--no-sharpen", action="store_true", help="без повышения резкости")
    parser.add_argument("--pause", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()

    enable_vt()

    # Панель вывода VS Code (Code Runner и т.п.) — не терминал: открываем своё окно
    if os.name == "nt" and not args.here and not args.pause and not sys.stdout.isatty():
        relaunch_in_new_console()
        return

    def fail(message):
        print(message, file=sys.stderr)
        if args.pause:
            wait_enter()
        sys.exit(1)

    source = args.image or find_default_image()
    if source is None:
        # Файла нет — пробуем взять картинку из буфера обмена
        source = load_from_clipboard()
        if source is None:
            fail(
                "Картинка не найдена.\n"
                "Положите фото рядом со скриптом под именем yarik.jpg,\n"
                "скопируйте его в буфер обмена (Ctrl+C) или укажите путь:\n"
                "python yarik.py путь\\к\\фото.jpg"
            )
    elif not os.path.isfile(source):
        fail("Файл не найден: %s" % source)

    img = load_image(source)

    term_cols, term_rows = visible_terminal_size()

    # Заголовок сверху по центру
    banner = render_banner(TITLE, term_cols)
    banner_rows = len(banner) + 1 if banner else 0  # + пустая строка под ним

    # Остаток терминала отдаём картинке: чем больше символов, тем она чётче
    max_cols = args.width or min(term_cols - 1, 300)
    max_rows = max(term_rows - 1 - banner_rows, 5)

    width, height = fit_size(img.width, img.height, max_cols, max_rows, args.ascii)
    if args.ascii:
        picture = render_ascii(img, width, height)
    else:
        picture = render_blocks(img, width, height, sharpen=not args.no_sharpen)

    # Центрируем картинку по горизонтали
    pic_pad = " " * max((term_cols - width) // 2, 0)
    picture_lines = [pic_pad + line if line else line for line in picture.splitlines()]

    output = []
    if banner:
        output.extend(banner)
        output.append("")
    output.extend(picture_lines)
    print("\n".join(output))

    if args.pause:
        wait_enter()


if __name__ == "__main__":
    main()
