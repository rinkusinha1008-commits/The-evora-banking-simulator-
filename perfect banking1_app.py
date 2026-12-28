import os
import sqlite3
import hashlib
import secrets
import hmac
from datetime import datetime, timedelta

from kivy.config import Config
Config.set("graphics", "resizable", "1")
# Start with a comfortable desktop landscape window.
Config.set("graphics", "width", "1120")
Config.set("graphics", "height", "700")

from kivy.app import App
from kivy.core.window import Window
from kivy.graphics import Color, Line, Rectangle, RoundedRectangle
from kivy.graphics.texture import Texture
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.stencilview import StencilView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import platform

# ==========================================
# THEME
# ==========================================

BG = (0.035, 0.055, 0.12, 1)
CARD = (1, 1, 1, 0.12)  # translucent glass fill
CARD_LIGHT = (0.08, 0.20, 0.39, 1)
WHITE = (1, 1, 1, 1)
LIGHT = (0.90, 0.94, 1.0, 1)  # brighter secondary text
BLUE = (0.12, 0.38, 0.85, 1)
LIGHT_BLUE = (0.20, 0.48, 0.95, 1)
GREEN = (0.10, 0.65, 0.38, 1)
RED = (0.55, 0.15, 0.20, 1)
TRANSPARENT = (0, 0, 0, 0)
INPUT_BG = (1, 1, 1, 0.16)
INPUT_TEXT = (1, 1, 1, 1)  # pure white text inside every input box

# Colours used by the Home / Register / Sign In pages (from ATM_app.py)
TEXT = (0.08, 0.20, 0.38, 1)
ATM_INPUT_BG = (0.03, 0.08, 0.20, 0.88)  # dark fill so white input text stays visible
ATM_HINT_TEXT = (0.92, 0.95, 1.0, 0.90)  # light placeholder text

# ---- TEXT SETTINGS: change these two knobs to tune all text ----
FONT_SCALE = 1.38  # 1.0 = original size, bigger number = bigger text


def fs(size):
    """Font size helper: every font in the app goes through this."""
    return sp(size * FONT_SCALE)


Window.clearcolor = BG

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
# Dashboard artwork: the glass shapes AND the icons are part of this picture.
def _find_dashboard_bg():
    names = (
        os.path.join(BASE_DIR, "assets", "dashboard_glass_bg.jpg"),
        os.path.join(BASE_DIR, "dashboard_glass_bg.jpg"),
        os.path.join(BASE_DIR, "assets", "dashboard_bg.jpg"),
        os.path.join(BASE_DIR, "dashboard_bg.jpg"),
        os.path.join(BASE_DIR, "IMG-20261215-WA0007.jpg"),
    )
    for path in names:
        if not os.path.isfile(path):
            continue
        try:
            from kivy.core.image import Image as CoreImage
            w, h = CoreImage(path).size
            if 1.5 <= w / float(h) <= 1.7:  # skips screenshots / wrong crops
                return path
        except Exception:
            return path
    return None


BACKGROUND = _find_dashboard_bg()
GLASS_BG = os.path.join(BASE_DIR, "assets", "glass_bg.jpg")
HOME_BACKGROUND = os.path.join(BASE_DIR, "home_background.jpg")
DATABASE = os.path.join(BASE_DIR, "atm.db")

# ==========================================
# SHARED HELPERS
# ==========================================


def rounded(widget, color, radius=18):
    with widget.canvas.before:
        Color(*color)
        shape = RoundedRectangle(
            pos=widget.pos, size=widget.size, radius=[dp(radius)]
        )

    def update(*args):
        shape.pos = widget.pos
        shape.size = widget.size

    widget.bind(pos=update, size=update)


_GRADIENT = None


def _gradient_texture():
    """Purple-blue gradient (like the glass template), built in code."""
    global _GRADIENT
    if _GRADIENT is None:
        rows = [  # bottom row first (Kivy textures start at bottom-left)
            [(0.32, 0.12, 0.70), (0.58, 0.26, 0.95), (0.30, 0.12, 0.78), (0.08, 0.03, 0.28)],
            [(0.52, 0.22, 0.95), (0.46, 0.20, 0.98), (0.32, 0.16, 0.95), (0.20, 0.10, 0.70)],
            [(0.20, 0.12, 0.75), (0.30, 0.18, 0.98), (0.35, 0.20, 0.98), (0.22, 0.10, 0.75)],
            [(0.09, 0.05, 0.38), (0.22, 0.12, 0.75), (0.28, 0.15, 0.88), (0.12, 0.06, 0.45)],
        ]
        data = bytearray()
        for row in rows:
            for r, g, b in row:
                data += bytes((int(r * 255), int(g * 255), int(b * 255), 255))
        tex = Texture.create(size=(4, 4), colorfmt="rgba")
        tex.blit_buffer(bytes(data), colorfmt="rgba", bufferfmt="ubyte")
        tex.mag_filter = "linear"
        tex.min_filter = "linear"
        _GRADIENT = tex
    return _GRADIENT


def screen_background(root, color=BG, source=None):
    """Every screen gets the glass-template gradient (color arg kept for
    compatibility with older calls)."""
    with root.canvas.before:
        Color(1, 1, 1, 1)
        if source:
            rect = Rectangle(pos=root.pos, size=root.size, source=source)
        elif os.path.isfile(GLASS_BG):
            rect = Rectangle(pos=root.pos, size=root.size, source=GLASS_BG)
        else:
            rect = Rectangle(pos=root.pos, size=root.size, texture=_gradient_texture())

    def update(*args):
        rect.pos = root.pos
        rect.size = root.size

    root.bind(pos=update, size=update)


def glass(widget, color=None, radius=18, alpha=None):
    """Frosted-glass look: translucent fill, soft top sheen, thin light border.

    color=None (or a translucent color such as CARD) -> neutral white glass.
    An opaque color (BLUE, GREEN, RED...) -> the same glass, tinted.
    Buttons also get a brighter fill while pressed.
    """
    tinted = color is not None and color[3] >= 1
    rgb = tuple(color[:3]) if tinted else (1, 1, 1)
    base_alpha = alpha if alpha is not None else (0.34 if tinted else 0.14)

    with widget.canvas.before:
        fill_color = Color(rgb[0], rgb[1], rgb[2], base_alpha)
        fill = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[dp(radius)])
        Color(1, 1, 1, 0.045)
        sheen = RoundedRectangle(
            pos=(widget.x, widget.y + widget.height / 2),
            size=(widget.width, widget.height / 2),
            radius=[(dp(radius),) * 2, (dp(radius),) * 2, (0, 0), (0, 0)],
        )
        Color(1, 1, 1, 0.42)
        edge = Line(
            rounded_rectangle=(widget.x, widget.y, widget.width, widget.height, dp(radius)),
            width=dp(1),
        )

    def update(*args):
        rad = min(dp(radius), widget.height / 2, widget.width / 2)
        fill.pos = widget.pos
        fill.size = widget.size
        fill.radius = [rad]
        sheen.pos = (widget.x, widget.y + widget.height / 2)
        sheen.size = (widget.width, widget.height / 2)
        sheen.radius = [(rad, rad), (rad, rad), (0, 0), (0, 0)]
        edge.rounded_rectangle = (widget.x, widget.y, widget.width, widget.height, rad)

    widget.bind(pos=update, size=update)

    if hasattr(widget, "state"):
        widget.bind(
            state=lambda inst, val: setattr(
                fill_color, "a", min(base_alpha + 0.18, 0.7) if val == "down" else base_alpha
            )
        )


def make_label(text, size=16, color=WHITE, bold=False, halign="center"):
    lbl = Label(
        text=text,
        font_size=fs(size),
        color=color,
        bold=bold,
        halign=halign,
        valign="middle",
    )
    lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
    return lbl


def make_button(text, callback=None, color=BLUE, height=52, bold=True, font=16):
    btn = Button(
        text=text,
        font_size=fs(font),
        bold=bold,
        color=WHITE,
        size_hint_y=None,
        height=dp(height),
        background_normal="",
        background_down="",
        background_color=TRANSPARENT,
    )
    glass(btn, color, 16)
    if callback:
        btn.bind(on_release=callback)
    return btn


class WhiteTextInput(TextInput):
    """TextInput that always renders every typed character in pure white."""

    def __init__(self, **kwargs):
        kwargs["foreground_color"] = (1, 1, 1, 1)
        kwargs["cursor_color"] = (1, 1, 1, 1)
        kwargs["disabled_foreground_color"] = (1, 1, 1, 1)
        kwargs["selection_color"] = (0.20, 0.48, 0.95, 0.55)
        super().__init__(**kwargs)
        # Re-apply after construction as well, so no theme/style can override it.
        self.foreground_color = (1, 1, 1, 1)
        self.cursor_color = (1, 1, 1, 1)


def make_input(hint, password=False, numeric=False):
    field = WhiteTextInput(
        hint_text=hint,
        password=password,
        multiline=False,
        input_filter="float" if numeric else None,
        font_size=fs(16),
        hint_text_color=(0.93, 0.95, 1.0, 1),
        selection_color=(0.25, 0.45, 0.85, 0.6),
        background_normal="",
        background_active="",
        background_color=TRANSPARENT,
        padding=[dp(15), dp(15), dp(15), dp(15)],
        size_hint_y=None,
        height=dp(54),
    )
    rounded(field, INPUT_BG, 16)
    return field


def make_card(height=None, padding=18, spacing=12):
    card = BoxLayout(
        orientation="vertical",
        padding=dp(padding),
        spacing=dp(spacing),
        size_hint_y=None,
    )
    if height:
        card.height = dp(height)
    rounded(card, CARD, 20)
    return card


def show_popup(title, message, height=0.30):
    content = BoxLayout(orientation="vertical", padding=dp(15), spacing=dp(12))
    popup = Popup(
        title=title,
        content=content,
        size_hint=(0.85, height),
        separator_color=BLUE,
    )
    content.add_widget(make_label(message, 15, WHITE))
    content.add_widget(make_button("OK", lambda x: popup.dismiss()))
    popup.open()


def go(screen_name):
    App.get_running_app().root.current = screen_name


def fmt_money(value):
    return f"₹{value:,.2f}"


def fmt_signed(value):
    sign = "+" if value >= 0 else "-"
    amount = abs(value)
    text = f"{amount:,.0f}" if float(amount).is_integer() else f"{amount:,.2f}"
    return f"{sign} ₹{text}"


def today():
    return datetime.now().strftime("%d %b %Y")


# ==========================================
# DASHBOARD
# ==========================================


class ClipFloat(StencilView, FloatLayout):
    """FloatLayout that crops anything drawn outside its own area."""

IMG_W, IMG_H = 1600.0, 1000.0  # the design is laid out on a 1600x1000 canvas


def place(widget, x, y, w, h):
    """Position a widget using design pixels (origin = top-left)."""
    widget.size_hint = (w / IMG_W, h / IMG_H)
    widget.pos_hint = {"x": x / IMG_W, "top": 1 - y / IMG_H}
    return widget


def bind_font(label, px, ref):
    """Keep a label's size proportional to the window height."""
    def update(*args):
        label.font_size = max(px * ref.height / IMG_H, sp(9))
    ref.bind(height=update)
    update()


def dash_label(text, px, ref, color=WHITE, bold=False, halign="left"):
    lbl = Label(text=text, color=color, bold=bold, halign=halign, valign="middle")
    lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))
    bind_font(lbl, px, ref)
    return lbl


class BakedButton(ButtonBehavior, BoxLayout):
    """Transparent clickable area over the icons in the dashboard image.

    The background image supplies the glass tiles and icons. This widget
    deliberately draws no button background; its label remains visible.
    """

    def __init__(self, text, px, ref, text_frac=0, radius=38, **kwargs):
        super().__init__(orientation="horizontal", **kwargs)
        self.text_frac = text_frac
        self.radius = radius
        self.padding = [0, 0, 0, 0]
        self.spacing = 0

        with self.canvas.before:
            self.flash = Color(1, 1, 1, 0)
            self.shape = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(radius)]
            )

        self.label = dash_label(text, px, ref, WHITE, True, "center")
        self.label.halign = "center"
        self.label.valign = "middle"
        self.add_widget(self.label)
        self.bind(pos=self.update, size=self.update, state=self.on_state)

    def update(self, *args):
        self.shape.pos = self.pos
        self.shape.size = self.size
        self.shape.radius = [min(dp(self.radius), self.height / 2)]
        self.padding = [self.text_frac * self.width, 0, 0, 0]

    def on_state(self, inst, value):
        # Only a faint press feedback; normal button fill stays invisible.
        self.flash.a = 0.12 if value == "down" else 0


class DashboardScreen(Screen):
    """Dashboard drawn on top of the artwork (1600x1000 proportions).
    The icons are already in the background picture, so only text and
    click areas are added here."""

    SERVICES = [
        ("TRANSACTIONS", "transactions"),
        ("WITHDRAWAL", "withdrawal"),
        ("DEPOSIT", "deposit"),
        ("LOAN CALCULATOR", "loan"),
        ("FIXED DEPOSIT", "fd"),
        ("CARDS", "cards"),
        ("BILL PAYMENTS", "bills"),
        ("INVESTMENTS", "investments"),
        ("TRANSFER", "transfer"),
    ]
    NAV = ["Home", "Insights", "Support", "Profile"]

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        root = FloatLayout()
        baked = BACKGROUND is not None
        screen_background(root)  # wave background fills any leftover window area

        # Everything lives on a 1600x1000-proportion "stage" that stretches to
        # fill the whole window, so positions stay correct at any window size.
        stage = FloatLayout(size_hint=(None, None))
        screen_background(stage, source=BACKGROUND if baked else None)

        def fit_stage(*args):
            # Fill the whole window (like every other page) instead of
            # keeping a fixed 1600x1000 shape with empty bars around it.
            stage.size = root.size
            stage.pos = root.pos

        root.bind(pos=fit_stage, size=fit_stage)
        root.add_widget(stage)
        self.root_layout = stage

        def add(widget, x, y, w, h):
            stage.add_widget(place(widget, x, y, w, h))
            return widget

        # ---- header
        add(dash_label("WELCOME BACK", 21, stage, LIGHT, True), 60, 24, 500, 32)
        self.name_label = add(dash_label("Atiksh", 54, stage, WHITE, True), 60, 50, 800, 66)

        if not baked:  # fallback only: draw the glass shapes ourselves (no icons)
            account = Widget()
            glass(account, None, 30)
            add(account, 1180, 30, 360, 70)
        add(dash_label("MY ACCOUNT", 19, stage, LIGHT, True), 1200, 40, 330, 30)
        add(dash_label("Your Partner for Life", 22, stage, LIGHT), 1200, 66, 330, 32)

        # ---- stacked summary cards (back to front)
        if not baked:
            second_bg = Widget()
            glass(second_bg, (0.22, 0.10, 0.52, 1), 30, alpha=0.55)
            add(second_bg, 108, 118, 1384, 70)

            last_bg = Widget()
            glass(last_bg, (0.10, 0.32, 0.80, 1), 30, alpha=0.60)
            add(last_bg, 84, 174, 1432, 64)

            balance_bg = Widget()
            glass(balance_bg, (0.50, 0.30, 1.0, 1), 40, alpha=0.38)
            add(balance_bg, 60, 230, 1480, 155)

        add(dash_label("SECOND LAST TRANSACTION", 22, stage, WHITE, True), 148, 126, 680, 40)
        self.second_label = add(
            dash_label("No transactions yet", 28, stage, WHITE, True, "right"),
            852, 126, 600, 40)
        add(dash_label("LAST TRANSACTION", 22, stage, WHITE, True), 124, 182, 680, 40)
        self.last_label = add(
            dash_label("No transactions yet", 28, stage, WHITE, True, "right"),
            876, 182, 600, 40)

        # ---- balance card
        add(dash_label("CURRENT BALANCE", 23, stage, LIGHT, True), 104, 238, 600, 34)
        self.balance_label = add(
            dash_label("₹25,000.00", 62, stage, WHITE, True), 104, 268, 1000, 80)
        add(dash_label("Available account balance", 21, stage, LIGHT), 104, 348, 700, 32)

        # ---- quick services
        add(dash_label("QUICK SERVICES", 35, stage, WHITE, True), 60, 410, 800, 52)
        add(dash_label("Choose a service to continue", 21, stage, LIGHT, False, "right"),
            900, 416, 640, 40)

        col_x = (60, 565, 1070)
        row_y = (468, 592, 716)
        for i, (text, target) in enumerate(self.SERVICES):
            btn = BakedButton(text, 31, stage, 0, 38)
            btn.bind(on_release=lambda inst, t=target, n=text: self.service_clicked(n, t))
            add(btn, col_x[i % 3], row_y[i // 3], 470, 108)

        # ---- bottom navigation
        nav_x = (60, 437, 814, 1190)
        for i, name in enumerate(self.NAV):
            btn = BakedButton(name, 28, stage, 0, 40)
            btn.bind(on_release=lambda inst, n=name: self.navigation_clicked(n))
            add(btn, nav_x[i], 888, 350, 80)

        self.add_widget(root)

    def on_pre_enter(self, *args):
        app = App.get_running_app()
        self.balance_label.text = fmt_money(app.balance)
        self.name_label.text = app.profile["name"]

        def describe(tx):
            if tx is None:
                return "No transactions yet"
            return f"{tx['title']}: {fmt_signed(tx['amount'])}"

        txs = app.transactions
        self.last_label.text = describe(txs[0] if len(txs) > 0 else None)
        self.second_label.text = describe(txs[1] if len(txs) > 1 else None)

    def service_clicked(self, name, target):
        if target:
            go(target)
        else:
            show_popup(name, "Service selected.")

    def navigation_clicked(self, name):
        targets = {"Insights": "insights", "Support": "support", "Profile": "profile"}
        if name in targets:
            go(targets[name])
            return
        # Home is already the dashboard, so no popup is needed.
        return


# ==========================================
# TRANSACTIONS
# ==========================================

class RoundedBox(BoxLayout):
    def __init__(self, bg_color=(0.10, 0.13, 0.20, 1), radius=18, **kwargs):
        super().__init__(**kwargs)
        glass(self, None, radius)


class TransactionScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        main = BoxLayout(
            orientation="vertical", padding=dp(16), spacing=dp(14)
        )
        screen_background(main, (0.04, 0.06, 0.11, 1))

        # Header
        header = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10))
        back = Button(
            text="‹",
            size_hint_x=None,
            width=dp(48),
            font_size=fs(32),
            color=WHITE,
            background_normal="",
            background_color=TRANSPARENT,
        )
        glass(back, None, 14)
        back.bind(on_release=lambda x: go("dashboard"))
        header.add_widget(back)
        header.add_widget(make_label("Transaction History", 22, WHITE, True, "left"))
        main.add_widget(header)

        # Balance card
        balance_card = RoundedBox(
            orientation="vertical",
            size_hint_y=None,
            height=dp(115),
            padding=dp(16),
            spacing=dp(6),
            bg_color=(0.12, 0.30, 0.55, 1),
        )
        balance_card.add_widget(
            make_label("Available Balance", 15, (0.85, 0.90, 1, 1), False, "left")
        )
        self.balance_label = make_label("", 28, WHITE, True, "left")
        balance_card.add_widget(self.balance_label)
        main.add_widget(balance_card)

        # Heading
        recent = make_label("Recent Transactions", 18, WHITE, True, "left")
        recent.size_hint_y = None
        recent.height = dp(35)
        main.add_widget(recent)

        # Scrollable list
        scroll = ScrollView(do_scroll_x=False, bar_width=dp(4))
        self.history = BoxLayout(
            orientation="vertical", spacing=dp(10), size_hint_y=None
        )
        self.history.bind(minimum_height=self.history.setter("height"))
        scroll.add_widget(self.history)
        main.add_widget(scroll)

        # Bottom navigation
        nav = BoxLayout(
            orientation="horizontal",
            size_hint_y=None,
            height=dp(55),
            spacing=dp(8),
        )
        for text, target in [("Home", "dashboard"), ("Deposit", "deposit"),
                             ("Withdraw", "withdrawal"), ("Transfer", "transfer")]:
            btn = Button(
                text=text,
                font_size=fs(13),
                bold=True,
                background_normal="",
                background_down="",
                background_color=TRANSPARENT,
                color=WHITE,
            )
            glass(btn, (0.35, 0.55, 1.0, 1), 16)
            btn.bind(on_release=lambda inst, t=target: go(t))
            nav.add_widget(btn)
        main.add_widget(nav)

        self.add_widget(main)

    def on_pre_enter(self, *args):
        app = App.get_running_app()
        self.balance_label.text = fmt_money(app.balance)
        self.refresh(app.transactions)

    def refresh(self, transactions):
        self.history.clear_widgets()

        for tx in transactions:
            item = RoundedBox(
                orientation="horizontal",
                size_hint_y=None,
                height=dp(75),
                padding=[dp(12), dp(8)],
                spacing=dp(8),
                bg_color=(0.10, 0.13, 0.20, 1),
            )

            details = BoxLayout(orientation="vertical", spacing=dp(4))
            details.add_widget(make_label(tx["title"], 16, WHITE, True, "left"))
            details.add_widget(
                make_label(tx["date"], 12, LIGHT, False, "left")
            )

            amount_color = (0.20, 0.85, 0.50, 1) if tx["amount"] >= 0 else (1, 0.35, 0.35, 1)
            amount_label = make_label(fmt_signed(tx["amount"]), 16, amount_color, True, "right")
            amount_label.size_hint_x = 0.45

            item.add_widget(details)
            item.add_widget(amount_label)
            self.history.add_widget(item)


# ==========================================
# DEPOSIT
# ==========================================

class DepositScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        main = BoxLayout(
            orientation="vertical",
            padding=[dp(22), dp(20), dp(22), dp(20)],
            spacing=dp(16),
        )
        screen_background(main)

        # Header
        header = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(10))
        back = Button(
            text="‹",
            size_hint_x=None,
            width=dp(48),
            font_size=fs(32),
            color=WHITE,
            background_normal="",
            background_color=TRANSPARENT,
        )
        glass(back, None, 14)
        back.bind(on_release=lambda x: go("dashboard"))
        header.add_widget(back)
        header.add_widget(make_label("DEPOSIT", 22, WHITE, True))
        main.add_widget(header)

        # Balance card
        balance_card = make_card(115)
        balance_card.add_widget(make_label("AVAILABLE BALANCE", 13, LIGHT, True))
        self.balance_label = make_label("", 28, WHITE, True)
        balance_card.add_widget(self.balance_label)
        main.add_widget(balance_card)

        # Amount
        main.add_widget(make_label("Enter Deposit Amount", 17, WHITE, True))

        self.amount_input = make_input("Enter amount (₹)", numeric=True)
        main.add_widget(self.amount_input)

        # Quick select
        main.add_widget(make_label("Quick Select", 14, LIGHT, True))

        quick = BoxLayout(
            orientation="horizontal", spacing=dp(10), size_hint_y=None, height=dp(48)
        )
        for amount in [500, 1000, 5000, 10000]:
            quick.add_widget(make_button(
                f"₹{amount:,}",
                lambda inst, a=amount: self.set_amount(a),
                CARD,
                48,
            ))
        main.add_widget(quick)

        # Method
        main.add_widget(make_label("Deposit Method", 16, WHITE, True))

        self.method_spinner = Spinner(
            text="Cash",
            values=("Cash", "Bank Transfer", "UPI"),
            size_hint_y=None,
            height=dp(54),
            font_size=fs(16),
            color=WHITE,
            background_normal="",
            background_color=BLUE,
        )
        main.add_widget(self.method_spinner)

        # Message
        self.message_label = make_label("", 13, (0.95, 0.35, 0.35, 1))
        main.add_widget(self.message_label)

        main.add_widget(make_button("Continue", self.continue_deposit, LIGHT_BLUE, 56))
        main.add_widget(make_label("Demo application • No real transaction", 11, LIGHT))

        self.add_widget(main)

    def on_pre_enter(self, *args):
        self.balance_label.text = fmt_money(App.get_running_app().balance)
        self.amount_input.text = ""
        self.message_label.text = ""

    def set_amount(self, amount):
        self.amount_input.text = str(amount)
        self.message_label.text = ""

    def continue_deposit(self, *args):
        text = self.amount_input.text.strip()

        if not text:
            self.message_label.text = "Please enter an amount"
            return

        try:
            amount = float(text)
        except ValueError:
            self.message_label.text = "Enter a valid amount"
            return

        if amount <= 0:
            self.message_label.text = "Amount must be greater than zero"
            return

        app = App.get_running_app()
        app.pending = {"amount": amount, "method": self.method_spinner.text}
        go("deposit_confirm")


class DepositConfirmScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        main = BoxLayout(orientation="vertical", padding=dp(24), spacing=dp(18))
        screen_background(main)

        main.add_widget(make_label("CONFIRM DEPOSIT", 23, WHITE, True))

        card = make_card(210)
        self.amount_label = make_label("", 21, WHITE, True)
        self.method_label = make_label("", 16, LIGHT)
        card.add_widget(self.amount_label)
        card.add_widget(self.method_label)
        main.add_widget(card)

        main.add_widget(make_label("Please review your deposit details.", 14, LIGHT))
        main.add_widget(make_button("Confirm Deposit", self.confirm, GREEN, 56))
        main.add_widget(make_button("Go Back", lambda x: go("deposit"), CARD, 52))

        self.add_widget(main)

    def on_pre_enter(self, *args):
        data = App.get_running_app().pending
        if data:
            self.amount_label.text = f"Amount: {fmt_money(data['amount'])}"
            self.method_label.text = f"Method: {data['method']}"

    def confirm(self, *args):
        app = App.get_running_app()
        data = app.pending
        if not data:
            go("deposit")
            return

        app.balance += data["amount"]
        app.add_transaction(f"Deposit ({data['method']})", data["amount"], "Deposit")
        go("deposit_success")


class DepositSuccessScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        main = BoxLayout(orientation="vertical", padding=dp(25), spacing=dp(20))
        screen_background(main)

        main.add_widget(make_label("✓", 65, GREEN, True))
        main.add_widget(make_label("DEPOSIT SUCCESSFUL", 23, GREEN, True))

        self.amount_label = make_label("", 30, WHITE, True)
        main.add_widget(self.amount_label)

        main.add_widget(make_label("Your demo deposit has been recorded.", 15, LIGHT))

        self.balance_label = make_label("", 18, WHITE, True)
        main.add_widget(self.balance_label)

        self.method_label = make_label("", 14, LIGHT)
        main.add_widget(self.method_label)

        main.add_widget(make_button("Back to Dashboard", lambda x: self.finish(), LIGHT_BLUE, 56))

        self.add_widget(main)

    def on_pre_enter(self, *args):
        app = App.get_running_app()
        data = app.pending or {"amount": 0, "method": ""}
        self.amount_label.text = fmt_money(data["amount"])
        self.balance_label.text = f"Updated Balance: {fmt_money(app.balance)}"
        self.method_label.text = f"Method: {data['method']}"

    def finish(self):
        App.get_running_app().pending = None
        go("dashboard")


# ==========================================
# WITHDRAWAL
# ==========================================

class WithdrawalScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        root = FloatLayout()
        screen_background(root)

        # Back button + heading
        back = Button(
            text="‹",
            font_size=fs(32),
            color=WHITE,
            background_normal="",
            background_color=TRANSPARENT,
            size_hint=(0.12, 0.07),
            pos_hint={"x": 0.03, "top": 0.98},
        )
        glass(back, None, 14)
        back.bind(on_release=lambda x: go("dashboard"))
        root.add_widget(back)

        heading = make_label("WITHDRAWAL", 25, WHITE, True)
        heading.size_hint = (0.9, 0.09)
        heading.pos_hint = {"x": 0.05, "top": 0.98}
        root.add_widget(heading)

        # Balance card
        balance_card = FloatLayout()
        rounded(balance_card, CARD, 22)

        title = make_label("AVAILABLE BALANCE", 14, LIGHT, True)
        title.size_hint = (0.9, 0.3)
        title.pos_hint = {"center_x": 0.5, "top": 0.95}
        balance_card.add_widget(title)

        self.balance_label = make_label("", 30, WHITE, True)
        self.balance_label.size_hint = (0.9, 0.55)
        self.balance_label.pos_hint = {"center_x": 0.5, "center_y": 0.42}
        balance_card.add_widget(self.balance_label)

        balance_card.size_hint = (0.88, 0.15)
        balance_card.pos_hint = {"center_x": 0.5, "top": 0.85}
        root.add_widget(balance_card)

        # Amount
        amount_heading = make_label("Enter Withdrawal Amount", 17, WHITE, True)
        amount_heading.size_hint = (0.9, 0.06)
        amount_heading.pos_hint = {"x": 0.05, "top": 0.66}
        root.add_widget(amount_heading)

        self.amount = make_input("₹  Enter amount", numeric=True)
        self.amount.size_hint = (0.88, 0.075)
        self.amount.pos_hint = {"center_x": 0.5, "top": 0.58}
        root.add_widget(self.amount)

        # Quick select
        quick = make_label("QUICK SELECT", 14, LIGHT, True)
        quick.size_hint = (0.9, 0.05)
        quick.pos_hint = {"x": 0.05, "top": 0.48}
        root.add_widget(quick)

        for index, value in enumerate([500, 1000, 10000]):
            b = make_button(
                f"₹{value:,}",
                lambda inst, v=value: self.set_amount(v),
                CARD_LIGHT,
            )
            b.size_hint = (0.27, 0.065)
            b.pos_hint = {"x": 0.05 + index * 0.32, "top": 0.42}
            root.add_widget(b)

        # Purpose
        purpose_heading = make_label("PURPOSE OF WITHDRAWAL", 16, WHITE, True)
        purpose_heading.size_hint = (0.9, 0.06)
        purpose_heading.pos_hint = {"x": 0.05, "top": 0.32}
        root.add_widget(purpose_heading)

        self.purpose = Spinner(
            text="Select purpose",
            values=("Personal expenses", "Shopping", "Education",
                    "Medical", "Travel", "Other"),
            background_normal="",
            background_down="",
            background_color=TRANSPARENT,
            color=WHITE,
            font_size=fs(16),
        )
        rounded(self.purpose, CARD, 18)
        self.purpose.size_hint = (0.88, 0.075)
        self.purpose.pos_hint = {"center_x": 0.5, "top": 0.25}
        root.add_widget(self.purpose)

        # Withdraw button
        withdraw = make_button("WITHDRAW", self.process_withdrawal)
        withdraw.size_hint = (0.88, 0.085)
        withdraw.size_hint_y = 0.085
        withdraw.pos_hint = {"center_x": 0.5, "top": 0.14}
        root.add_widget(withdraw)

        note = make_label("Secure demo transaction", 12, LIGHT)
        note.size_hint = (0.9, 0.045)
        note.pos_hint = {"center_x": 0.5, "y": 0.015}
        root.add_widget(note)

        self.add_widget(root)

    def on_pre_enter(self, *args):
        self.balance_label.text = fmt_money(App.get_running_app().balance)
        self.amount.text = ""
        self.purpose.text = "Select purpose"

    def set_amount(self, value):
        self.amount.text = str(value)

    def process_withdrawal(self, *args):
        app = App.get_running_app()

        try:
            amount = float(self.amount.text)
        except ValueError:
            show_popup("Withdrawal", "Enter a valid amount.")
            return

        if amount <= 0:
            show_popup("Withdrawal", "Amount must be greater than zero.")
            return

        if amount > app.balance:
            show_popup("Withdrawal", "Insufficient balance.")
            return

        card = app.get_card("debit")
        if card and card["frozen"]:
            show_popup("Withdrawal", "Your debit card is frozen. Unfreeze it from Cards.", 0.34)
            return

        if self.purpose.text == "Select purpose":
            show_popup("Withdrawal", "Select a withdrawal purpose.")
            return

        app.pending = {"amount": amount, "purpose": self.purpose.text}
        go("withdrawal_confirm")


class WithdrawalConfirmScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        root = FloatLayout()
        screen_background(root)

        heading = make_label("CONFIRM WITHDRAWAL", 25, WHITE, True)
        heading.size_hint = (0.9, 0.1)
        heading.pos_hint = {"center_x": 0.5, "top": 0.9}
        root.add_widget(heading)

        card = FloatLayout()
        rounded(card, CARD, 22)
        self.details = make_label("", 19, LIGHT)
        self.details.size_hint = (0.9, 0.8)
        self.details.pos_hint = {"center_x": 0.5, "center_y": 0.5}
        card.add_widget(self.details)
        card.size_hint = (0.88, 0.25)
        card.pos_hint = {"center_x": 0.5, "center_y": 0.58}
        root.add_widget(card)

        confirm = make_button("CONFIRM WITHDRAWAL", self.confirm)
        confirm.size_hint = (0.88, 0.09)
        confirm.pos_hint = {"center_x": 0.5, "center_y": 0.32}
        root.add_widget(confirm)

        cancel = make_button("CANCEL", lambda x: go("withdrawal"), RED)
        cancel.size_hint = (0.88, 0.09)
        cancel.pos_hint = {"center_x": 0.5, "center_y": 0.20}
        root.add_widget(cancel)

        self.add_widget(root)

    def on_pre_enter(self, *args):
        data = App.get_running_app().pending
        if data:
            self.details.text = (
                f"Amount: {fmt_money(data['amount'])}\n\n"
                f"Purpose: {data['purpose']}"
            )

    def confirm(self, *args):
        app = App.get_running_app()
        data = app.pending

        if not data or data["amount"] <= 0 or data["amount"] > app.balance:
            go("withdrawal")
            return

        app.balance -= data["amount"]
        app.add_transaction(f"Withdrawal ({data['purpose']})", -data["amount"], "Withdrawal")
        go("withdrawal_success")


class WithdrawalSuccessScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        root = FloatLayout()
        screen_background(root)

        title = make_label("✓  WITHDRAWAL SUCCESSFUL", 24, (0.25, 0.9, 0.55, 1), True)
        title.size_hint = (0.9, 0.12)
        title.pos_hint = {"center_x": 0.5, "center_y": 0.7}
        root.add_widget(title)

        card = FloatLayout()
        rounded(card, CARD, 22)
        self.details = make_label("", 19, LIGHT)
        self.details.size_hint = (0.9, 0.8)
        self.details.pos_hint = {"center_x": 0.5, "center_y": 0.5}
        card.add_widget(self.details)
        card.size_hint = (0.88, 0.22)
        card.pos_hint = {"center_x": 0.5, "center_y": 0.5}
        root.add_widget(card)

        back = make_button("BACK TO DASHBOARD", lambda x: self.finish())
        back.size_hint = (0.88, 0.09)
        back.pos_hint = {"center_x": 0.5, "center_y": 0.3}
        root.add_widget(back)

        self.add_widget(root)

    def on_pre_enter(self, *args):
        app = App.get_running_app()
        data = app.pending or {"amount": 0}
        self.details.text = (
            f"Withdrawn: {fmt_money(data['amount'])}\n\n"
            f"Remaining balance: {fmt_money(app.balance)}"
        )

    def finish(self):
        App.get_running_app().pending = None
        go("dashboard")


# ==========================================
# TRANSFER
# ==========================================

class TransferScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        root = FloatLayout()
        screen_background(root)

        main = BoxLayout(
            orientation="vertical",
            padding=[dp(22), dp(18)],
            spacing=dp(10),
            size_hint=(1, 1),
        )

        # Header
        header = BoxLayout(size_hint_y=None, height=dp(55), spacing=dp(10))
        back = Button(
            text="‹",
            size_hint_x=None,
            width=dp(48),
            font_size=fs(32),
            color=WHITE,
            background_normal="",
            background_color=TRANSPARENT,
        )
        glass(back, None, 14)
        back.bind(on_release=lambda x: go("dashboard"))
        header.add_widget(back)
        header.add_widget(make_label("TRANSFER MONEY", 25, WHITE, False, "left"))
        main.add_widget(header)

        # Balance card
        balance_card = make_card(85, padding=14, spacing=4)
        balance_card.add_widget(make_label("AVAILABLE BALANCE", 13, LIGHT, False, "left"))
        self.balance_label = make_label("", 24, WHITE, False, "left")
        balance_card.add_widget(self.balance_label)
        main.add_widget(balance_card)

        # Fields
        main.add_widget(make_label("Receiver Name", 14, LIGHT, False, "left"))
        self.name_input = make_input("Enter receiver name")
        main.add_widget(self.name_input)

        main.add_widget(make_label("Account Number", 14, LIGHT, False, "left"))
        self.account_input = make_input("Enter account number")
        main.add_widget(self.account_input)

        main.add_widget(make_label("IFSC Code", 14, LIGHT, False, "left"))
        self.ifsc_input = make_input("Enter IFSC code")
        main.add_widget(self.ifsc_input)

        main.add_widget(make_label("Transfer Amount", 14, LIGHT, False, "left"))
        self.amount_input = make_input("Enter amount", numeric=True)
        main.add_widget(self.amount_input)

        main.add_widget(Label(size_hint_y=0.2))

        main.add_widget(make_button("CONTINUE", self.continue_transfer, BLUE))

        root.add_widget(main)
        self.add_widget(root)

    def on_pre_enter(self, *args):
        self.balance_label.text = fmt_money(App.get_running_app().balance)

    def clear_fields(self):
        self.name_input.text = ""
        self.account_input.text = ""
        self.ifsc_input.text = ""
        self.amount_input.text = ""

    def continue_transfer(self, *args):
        app = App.get_running_app()

        receiver = self.name_input.text.strip()
        account = self.account_input.text.strip()
        ifsc = self.ifsc_input.text.strip().upper()
        amount_text = self.amount_input.text.strip()

        if not receiver:
            show_popup("Error", "Enter receiver name.")
            return

        if not account.isdigit() or len(account) < 9:
            show_popup("Error", "Enter a valid account number.")
            return

        if len(ifsc) != 11:
            show_popup("Error", "Enter a valid 11-character IFSC.")
            return

        if not amount_text:
            show_popup("Error", "Enter transfer amount.")
            return

        try:
            amount = float(amount_text)
        except ValueError:
            show_popup("Error", "Enter a valid amount.")
            return

        if amount <= 0:
            show_popup("Error", "Amount must be greater than zero.")
            return

        if amount > app.balance:
            show_popup("Error", "Insufficient balance.")
            return

        app.pending = {
            "receiver": receiver,
            "account": account,
            "ifsc": ifsc,
            "amount": amount,
        }
        go("pin")


class PinScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        root = FloatLayout()
        screen_background(root)

        box = BoxLayout(
            orientation="vertical",
            padding=dp(24),
            spacing=dp(17),
            size_hint=(0.88, None),
            height=dp(330),
            pos_hint={"center_x": 0.5, "center_y": 0.5},
        )
        rounded(box, CARD, 22)

        box.add_widget(make_label("VERIFY TRANSFER", 24))
        box.add_widget(make_label("Enter your PIN", 14, LIGHT))

        self.pin_input = make_input("Enter PIN", password=True)
        box.add_widget(self.pin_input)

        box.add_widget(make_button("VERIFY PIN", self.verify_pin, GREEN))
        box.add_widget(make_button("BACK", lambda x: go("transfer"), RED))

        root.add_widget(box)
        self.add_widget(root)

    def on_pre_enter(self, *args):
        self.pin_input.text = ""

    def verify_pin(self, *args):
        entered = self.pin_input.text
        self.pin_input.text = ""

        if App.get_running_app().verify_pin(entered):
            go("transfer_confirm")
        else:
            show_popup("Incorrect PIN", "Please try again.")


class TransferConfirmScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        root = FloatLayout()
        screen_background(root)

        box = BoxLayout(
            orientation="vertical",
            padding=dp(24),
            spacing=dp(16),
            size_hint=(0.90, None),
            height=dp(400),
            pos_hint={"center_x": 0.5, "center_y": 0.5},
        )
        rounded(box, CARD, 22)

        box.add_widget(make_label("CONFIRM TRANSFER", 24))

        self.details = make_label("", 15, LIGHT)
        box.add_widget(self.details)

        box.add_widget(make_button("CONFIRM TRANSFER", self.confirm, GREEN))
        box.add_widget(make_button("CANCEL", lambda x: go("transfer"), RED))

        root.add_widget(box)
        self.add_widget(root)

    def on_pre_enter(self, *args):
        data = App.get_running_app().pending
        if data:
            self.details.text = (
                f"Receiver: {data['receiver']}\n\n"
                f"Account: {data['account']}\n\n"
                f"IFSC: {data['ifsc']}\n\n"
                f"Amount: {fmt_money(data['amount'])}"
            )

    def confirm(self, *args):
        app = App.get_running_app()
        data = app.pending

        if not data:
            go("transfer")
            return

        if data["amount"] > app.balance:
            show_popup("Error", "Insufficient balance.")
            go("transfer")
            return

        app.balance -= data["amount"]
        app.add_transaction(f"Transfer to {data['receiver']}", -data["amount"], "Transfer")
        go("transfer_success")


class TransferSuccessScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        root = FloatLayout()
        screen_background(root)

        box = BoxLayout(
            orientation="vertical",
            padding=dp(24),
            spacing=dp(18),
            size_hint=(0.88, None),
            height=dp(350),
            pos_hint={"center_x": 0.5, "center_y": 0.5},
        )
        rounded(box, CARD, 22)

        box.add_widget(make_label("✓", 50, GREEN))
        box.add_widget(make_label("TRANSFER SUCCESSFUL", 23))

        self.details = make_label("", 15, LIGHT)
        box.add_widget(self.details)

        box.add_widget(make_button("DONE", lambda x: self.finish(), GREEN))

        root.add_widget(box)
        self.add_widget(root)

    def on_pre_enter(self, *args):
        data = App.get_running_app().pending
        if data:
            self.details.text = (
                "Demo transfer completed.\n\n"
                f"To: {data['receiver']}\n"
                f"Amount: {fmt_money(data['amount'])}\n"
                f"Account: {data['account']}"
            )

    def finish(self):
        app = App.get_running_app()
        app.root.get_screen("transfer").clear_fields()
        app.pending = None
        go("dashboard")


# ==========================================
# LOAN CALCULATOR
# ==========================================

def parse_float(text):
    try:
        return float(text.strip())
    except (ValueError, AttributeError):
        return None


def calc_emi(principal, annual_rate, years):
    months = max(1, int(round(years * 12)))
    r = annual_rate / 12 / 100
    if r == 0:
        return principal / months, months
    factor = (1 + r) ** months
    return principal * r * factor / (factor - 1), months


class LoanScreen(Screen):

    PURPOSES = ("Home Loan", "Car Loan", "Education Loan",
                "Personal Loan", "Business Loan", "Other")
    EMPLOYMENT = ("Salaried", "Self-employed", "Business owner",
                  "Student", "Other")

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        main = BoxLayout(
            orientation="vertical",
            padding=[dp(22), dp(20), dp(22), dp(20)],
            spacing=dp(12),
        )
        screen_background(main)

        # Header
        header = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(10))
        back = Button(
            text="‹",
            size_hint_x=None,
            width=dp(48),
            font_size=fs(32),
            color=WHITE,
            background_normal="",
            background_color=TRANSPARENT,
        )
        glass(back, None, 14)
        back.bind(on_release=lambda x: go("dashboard"))
        header.add_widget(back)
        header.add_widget(make_label("LOAN CALCULATOR", 22, WHITE, True))
        main.add_widget(header)

        # Scrollable form
        scroll = ScrollView(do_scroll_x=False, bar_width=dp(4))
        form = BoxLayout(
            orientation="vertical",
            spacing=dp(8),
            size_hint_y=None,
            padding=[0, 0, 0, dp(10)],
        )
        form.bind(minimum_height=form.setter("height"))

        self.purpose = self.make_spinner("Select purpose", self.PURPOSES)
        self.employment = self.make_spinner("Select employment type", self.EMPLOYMENT)
        self.amount = make_input("Enter loan amount (₹)", numeric=True)
        self.interest = make_input("Enter interest rate (e.g. 8.5)", numeric=True)
        self.years = make_input("Enter number of years", numeric=True)
        self.income = make_input("Enter monthly income (₹)", numeric=True)
        self.existing = make_input("Existing monthly EMIs (₹, optional)", numeric=True)

        for title, widget in [
            ("Purpose of Loan", self.purpose),
            ("Employment Type", self.employment),
            ("Loan Amount", self.amount),
            ("Interest Rate (% per year)", self.interest),
            ("Loan Tenure (years)", self.years),
            ("Monthly Income", self.income),
            ("Existing Monthly EMIs", self.existing),
        ]:
            lbl = make_label(title, 14, LIGHT, False, "left")
            lbl.size_hint_y = None
            lbl.height = dp(22)
            form.add_widget(lbl)
            form.add_widget(widget)

        scroll.add_widget(form)
        main.add_widget(scroll)

        main.add_widget(make_button("CALCULATE", self.calculate, LIGHT_BLUE, 56))

        self.add_widget(main)

    def make_spinner(self, text, values):
        spinner = Spinner(
            text=text,
            values=values,
            size_hint_y=None,
            height=dp(54),
            font_size=fs(16),
            color=WHITE,
            background_normal="",
            background_down="",
            background_color=TRANSPARENT,
        )
        rounded(spinner, INPUT_BG, 16)
        return spinner

    def on_pre_enter(self, *args):
        self.purpose.text = "Select purpose"
        self.employment.text = "Select employment type"
        for field in (self.amount, self.interest, self.years,
                      self.income, self.existing):
            field.text = ""

    def calculate(self, *args):
        if self.purpose.text == "Select purpose":
            show_popup("Loan Calculator", "Select the purpose of the loan.")
            return

        if self.employment.text == "Select employment type":
            show_popup("Loan Calculator", "Select your employment type.")
            return

        amount = parse_float(self.amount.text)
        rate = parse_float(self.interest.text)
        years = parse_float(self.years.text)
        income = parse_float(self.income.text)
        existing = parse_float(self.existing.text) if self.existing.text.strip() else 0.0

        if amount is None or amount <= 0:
            show_popup("Loan Calculator", "Enter a valid loan amount.")
            return

        if rate is None or rate < 0 or rate > 50:
            show_popup("Loan Calculator", "Enter an interest rate between 0 and 50.")
            return

        if years is None or years <= 0 or years > 40:
            show_popup("Loan Calculator", "Enter tenure between 0 and 40 years.")
            return

        if income is None or income <= 0:
            show_popup("Loan Calculator", "Enter your monthly income.")
            return

        if existing is None or existing < 0:
            show_popup("Loan Calculator", "Enter a valid amount for existing EMIs.")
            return

        emi, months = calc_emi(amount, rate, years)
        total = emi * months

        App.get_running_app().loan = {
            "purpose": self.purpose.text,
            "employment": self.employment.text,
            "amount": amount,
            "rate": rate,
            "years": years,
            "months": months,
            "income": income,
            "existing": existing,
            "emi": emi,
            "total": total,
            "interest": total - amount,
            "ratio": (emi + existing) / income * 100,
        }
        go("loan_result")


class LoanResultScreen(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        main = BoxLayout(
            orientation="vertical",
            padding=[dp(22), dp(20), dp(22), dp(20)],
            spacing=dp(14),
        )
        screen_background(main)

        main.add_widget(make_label("LOAN SUMMARY", 23, WHITE, True))

        # EMI card
        emi_card = make_card(110)
        emi_card.add_widget(make_label("MONTHLY EMI", 13, LIGHT, True))
        self.emi_label = make_label("", 30, WHITE, True)
        emi_card.add_widget(self.emi_label)
        main.add_widget(emi_card)

        # Details card
        details_card = BoxLayout(
            orientation="vertical", padding=dp(18), spacing=dp(6)
        )
        rounded(details_card, CARD, 20)
        self.details = make_label("", 15, LIGHT, False, "left")
        details_card.add_widget(self.details)
        main.add_widget(details_card)

        # Affordability verdict
        self.verdict = make_label("", 15, WHITE, True)
        self.verdict.size_hint_y = None
        self.verdict.height = dp(60)
        main.add_widget(self.verdict)

        main.add_widget(make_label(
            "Demo estimate only. Actual approval depends on the lender.",
            11, LIGHT
        ))

        main.add_widget(make_button("RECALCULATE", lambda x: go("loan"), BLUE, 52))
        main.add_widget(make_button("BACK TO DASHBOARD", lambda x: go("dashboard"), CARD, 52))

        self.add_widget(main)

    def on_pre_enter(self, *args):
        d = App.get_running_app().loan
        if not d:
            return

        self.emi_label.text = fmt_money(d["emi"])

        years = d["years"]
        years_text = f"{years:g} year{'s' if years != 1 else ''}"

        self.details.text = (
            f"Purpose: {d['purpose']}\n"
            f"Employment: {d['employment']}\n"
            f"Loan amount: {fmt_money(d['amount'])}\n"
            f"Interest rate: {d['rate']:g}% per year\n"
            f"Tenure: {years_text} ({d['months']} months)\n"
            f"Total interest: {fmt_money(d['interest'])}\n"
            f"Total repayment: {fmt_money(d['total'])}\n"
            f"Monthly income: {fmt_money(d['income'])}"
        )

        ratio = d["ratio"]
        if ratio <= 40:
            text, color = "Looks comfortable", (0.25, 0.9, 0.55, 1)
        elif ratio <= 50:
            text, color = "Manageable, but watch your budget", (1, 0.85, 0.30, 1)
        else:
            text, color = "Risky: EMIs take a large share of income", (1, 0.40, 0.40, 1)

        self.verdict.color = color
        self.verdict.text = (
            f"{text}\nEMIs (incl. existing) = {ratio:.0f}% of monthly income"
        )


# ==========================================
# SHARED HELPERS FOR THE NEW SCREENS
# ==========================================

def make_spinner(text, values, height=54):
    spinner = Spinner(
        text=text,
        values=values,
        size_hint_y=None,
        height=dp(height),
        font_size=fs(16),
        color=WHITE,
        background_normal="",
        background_down="",
        background_color=TRANSPARENT,
    )
    rounded(spinner, INPUT_BG, 16)
    return spinner


def small_button(text, callback, color=BLUE, width=84, height=40):
    btn = Button(
        text=text,
        font_size=fs(13),
        bold=True,
        color=WHITE,
        size_hint=(None, None),
        width=dp(width),
        height=dp(height),
        pos_hint={"center_y": 0.5},
        background_normal="",
        background_down="",
        background_color=TRANSPARENT,
    )
    glass(btn, color, 12)
    btn.bind(on_release=callback)
    return btn


def section_label(text, size=14, color=LIGHT, bold=False, height=24):
    lbl = make_label(text, size, color, bold, "left")
    lbl.size_hint_y = None
    lbl.height = dp(height)
    return lbl


def empty_label(text):
    return section_label(text, 13, LIGHT, False, 30)


def make_list():
    box = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
    box.bind(minimum_height=box.setter("height"))
    return box


def make_row(text, right_text="", action=None, height=70):
    row = BoxLayout(
        orientation="horizontal",
        size_hint_y=None,
        height=dp(height),
        padding=[dp(12), dp(8)],
        spacing=dp(8),
    )
    rounded(row, CARD, 16)
    row.add_widget(make_label(text, 13, WHITE, False, "left"))
    if right_text:
        right = make_label(right_text, 12, LIGHT, False, "right")
        right.size_hint_x = 0.45
        row.add_widget(right)
    if action:
        row.add_widget(action)
    return row


def stat_card(title, value, color=WHITE):
    card = make_card(78, padding=12, spacing=2)
    card.add_widget(make_label(title, 12, LIGHT, True, "left"))
    card.add_widget(make_label(value, 22, color, True, "left"))
    return card


def bar_row(name, value, share, color=BLUE):
    row = BoxLayout(orientation="horizontal", size_hint_y=None,
                    height=dp(34), spacing=dp(8))
    name_lbl = make_label(name, 12, WHITE, False, "left")
    name_lbl.size_hint_x = 0.32
    track = BoxLayout(orientation="horizontal", size_hint_x=0.40)
    bar = Widget(size_hint_x=max(share, 0.03))
    rounded(bar, color, 8)
    track.add_widget(bar)
    track.add_widget(Widget(size_hint_x=max(1 - share, 0.001)))
    value_lbl = make_label(fmt_money(value), 12, LIGHT, False, "right")
    value_lbl.size_hint_x = 0.28
    row.add_widget(name_lbl)
    row.add_widget(track)
    row.add_widget(value_lbl)
    return row


class BaseScrollScreen(Screen):
    """Screen with a back arrow, a title and a scrollable form area."""

    def __init__(self, title, back_to="dashboard", **kwargs):
        super().__init__(**kwargs)

        self.main = BoxLayout(
            orientation="vertical",
            padding=[dp(22), dp(20), dp(22), dp(20)],
            spacing=dp(12),
        )
        screen_background(self.main)

        header = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(10))
        back = Button(
            text="‹",
            size_hint_x=None,
            width=dp(48),
            font_size=fs(32),
            color=WHITE,
            background_normal="",
            background_color=TRANSPARENT,
        )
        glass(back, None, 14)
        back.bind(on_release=lambda x: go(back_to))
        header.add_widget(back)
        header.add_widget(make_label(title, 22, WHITE, True))
        self.main.add_widget(header)

        scroll = ScrollView(do_scroll_x=False, bar_width=dp(4))
        self.form = BoxLayout(
            orientation="vertical",
            spacing=dp(8),
            size_hint_y=None,
            padding=[0, 0, 0, dp(10)],
        )
        self.form.bind(minimum_height=self.form.setter("height"))
        scroll.add_widget(self.form)
        self.main.add_widget(scroll)

        self.add_widget(self.main)

    def add_field(self, title, widget):
        self.form.add_widget(section_label(title))
        self.form.add_widget(widget)

    def balance_card(self):
        card = make_card(85, padding=14, spacing=4)
        card.add_widget(make_label("AVAILABLE BALANCE", 13, LIGHT, True))
        label = make_label("", 24, WHITE, True)
        card.add_widget(label)
        self.form.add_widget(card)
        return label


# ==========================================
# LOGIN
# ==========================================

# ==========================================
# FIXED DEPOSIT
# ==========================================

# tenure label -> (years, demo interest rate % per year)
FD_PLANS = {
    "6 months": (0.5, 6.0),
    "1 year": (1, 6.5),
    "2 years": (2, 6.8),
    "3 years": (3, 7.0),
    "5 years": (5, 7.0),
}


def fd_maturity(principal, rate, years):
    """Quarterly compounding."""
    return principal * (1 + rate / 100 / 4) ** (4 * years)


class FDScreen(BaseScrollScreen):

    def __init__(self, **kwargs):
        super().__init__("FIXED DEPOSIT", **kwargs)

        self.balance_label = self.balance_card()

        self.amount = make_input("Enter amount (min ₹1,000)", numeric=True)
        self.plan = make_spinner("1 year", tuple(FD_PLANS))
        self.add_field("Deposit Amount", self.amount)
        self.add_field("Tenure", self.plan)

        self.preview = make_label("", 14, LIGHT, False, "left")
        self.preview.size_hint_y = None
        self.preview.height = dp(72)
        self.form.add_widget(self.preview)

        self.amount.bind(text=self.update_preview)
        self.plan.bind(text=self.update_preview)

        self.form.add_widget(section_label("YOUR FIXED DEPOSITS", 15, WHITE, True))
        self.fd_list = make_list()
        self.form.add_widget(self.fd_list)

        self.main.add_widget(
            make_button("OPEN FIXED DEPOSIT", self.open_fd, GREEN, 56)
        )

    def on_pre_enter(self, *args):
        self.balance_label.text = fmt_money(App.get_running_app().balance)
        self.amount.text = ""
        self.plan.text = "1 year"
        self.update_preview()
        self.refresh()

    def update_preview(self, *args):
        years, rate = FD_PLANS[self.plan.text]
        amount = parse_float(self.amount.text)

        if not amount or amount <= 0:
            self.preview.text = (
                f"Interest rate: {rate:g}% per year\n"
                "Demo rates, compounded quarterly."
            )
            return

        maturity = fd_maturity(amount, rate, years)
        self.preview.text = (
            f"Interest rate: {rate:g}% per year\n"
            f"Maturity amount: {fmt_money(maturity)}\n"
            f"Interest earned: {fmt_money(maturity - amount)}"
        )

    def refresh(self):
        self.fd_list.clear_widgets()
        fds = App.get_running_app().fds

        if not fds:
            self.fd_list.add_widget(empty_label("No fixed deposits yet."))
            return

        for fd in fds:
            action = small_button("Break", lambda x, f=fd: self.break_fd(f), RED)
            self.fd_list.add_widget(make_row(
                f"{fmt_money(fd['principal'])} • {fd['label']}\n{fd['rate']:g}% per year",
                f"Matures {fmt_money(fd['maturity'])}\n{fd['date']}",
                action,
                78,
            ))

    def open_fd(self, *args):
        app = App.get_running_app()
        amount = parse_float(self.amount.text)

        if amount is None or amount < 1000:
            show_popup("Fixed Deposit", "Minimum deposit is ₹1,000.")
            return

        if amount > app.balance:
            show_popup("Fixed Deposit", "Insufficient balance.")
            return

        years, rate = FD_PLANS[self.plan.text]
        maturity = fd_maturity(amount, rate, years)
        matures_on = datetime.now() + timedelta(days=int(years * 365))

        app.balance -= amount
        app.fds.insert(0, {
            "principal": amount,
            "rate": rate,
            "label": self.plan.text,
            "maturity": maturity,
            "date": matures_on.strftime("%d %b %Y"),
        })
        app.add_transaction("Fixed Deposit opened", -amount, "Fixed Deposit")

        self.balance_label.text = fmt_money(app.balance)
        self.amount.text = ""
        self.refresh()
        show_popup(
            "Fixed Deposit",
            f"{fmt_money(amount)} locked for {self.plan.text}.\n"
            f"Matures on {matures_on.strftime('%d %b %Y')}.",
        )

    def break_fd(self, fd):
        app = App.get_running_app()
        if fd not in app.fds:
            return

        app.fds.remove(fd)
        app.balance += fd["principal"]
        app.add_transaction("Fixed Deposit closed", fd["principal"], "Fixed Deposit")

        self.balance_label.text = fmt_money(app.balance)
        self.refresh()
        show_popup(
            "Fixed Deposit closed",
            f"{fmt_money(fd['principal'])} returned to your account.\n"
            "No interest is paid on early closure (demo).",
        )


# ==========================================
# CARDS
# ==========================================

class CardsScreen(BaseScrollScreen):

    def __init__(self, **kwargs):
        super().__init__("CARDS", **kwargs)
        self.card_list = make_list()
        self.form.add_widget(self.card_list)

    def on_pre_enter(self, *args):
        self.refresh()

    def refresh(self):
        self.card_list.clear_widgets()
        app = App.get_running_app()

        for card in app.cards:
            is_credit = card["type"] == "credit"

            box = BoxLayout(
                orientation="vertical",
                size_hint_y=None,
                height=dp(230 if is_credit else 170),
                padding=dp(16),
                spacing=dp(8),
            )
            rounded(box, CARD, 20)

            box.add_widget(make_label(
                f"{card['name']}   {card['number']}", 17, WHITE, True, "left"
            ))

            info = (
                f"Status: {'FROZEN' if card['frozen'] else 'ACTIVE'}\n"
                f"Online payments: {'ON' if card['online'] else 'OFF'}"
            )
            if is_credit:
                available = card["limit"] - card["used"]
                info += (
                    f"\nCredit limit: {fmt_money(card['limit'])}"
                    f"\nOutstanding: {fmt_money(card['used'])}"
                    f"\nAvailable: {fmt_money(available)}"
                )
            box.add_widget(make_label(info, 13, LIGHT, False, "left"))

            buttons = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
            buttons.add_widget(make_button(
                "Unfreeze" if card["frozen"] else "Freeze",
                lambda x, c=card: self.toggle_freeze(c),
                GREEN if card["frozen"] else RED, 40, True, 13,
            ))
            buttons.add_widget(make_button(
                "Online: ON" if card["online"] else "Online: OFF",
                lambda x, c=card: self.toggle_online(c),
                BLUE, 40, True, 13,
            ))
            if is_credit:
                buttons.add_widget(make_button(
                    "Pay Dues",
                    lambda x, c=card: self.pay_dues(c),
                    LIGHT_BLUE, 40, True, 13,
                ))
            box.add_widget(buttons)

            self.card_list.add_widget(box)

    def toggle_freeze(self, card):
        card["frozen"] = not card["frozen"]
        self.refresh()
        show_popup(
            card["name"],
            "Card frozen. Withdrawals and payments are blocked."
            if card["frozen"] else "Card is active again.",
        )

    def toggle_online(self, card):
        card["online"] = not card["online"]
        self.refresh()

    def pay_dues(self, card):
        app = App.get_running_app()
        due = card["used"]

        if due <= 0:
            show_popup(card["name"], "No outstanding dues.")
            return

        if due > app.balance:
            show_popup(card["name"], "Insufficient balance to pay the dues.")
            return

        app.balance -= due
        card["used"] = 0.0
        app.add_transaction("Credit card bill paid", -due, "Card Payment")
        self.refresh()
        show_popup(card["name"], f"Paid {fmt_money(due)}. Dues cleared.")


# ==========================================
# BILL PAYMENTS
# ==========================================

BILL_TYPES = ("Electricity", "Water", "Gas", "Mobile Recharge", "Internet", "DTH")


class BillsScreen(BaseScrollScreen):

    def __init__(self, **kwargs):
        super().__init__("BILL PAYMENTS", **kwargs)

        self.balance_label = self.balance_card()

        self.bill_type = make_spinner("Select bill type", BILL_TYPES)
        self.reference = make_input("Consumer / account / mobile number")
        self.amount = make_input("Enter amount (₹)", numeric=True)

        self.add_field("Bill Type", self.bill_type)
        self.add_field("Consumer Number", self.reference)
        self.add_field("Amount", self.amount)

        self.form.add_widget(section_label("RECENT BILLS", 15, WHITE, True))
        self.bill_list = make_list()
        self.form.add_widget(self.bill_list)

        self.main.add_widget(make_button("PAY BILL", self.pay, GREEN, 56))

    def on_pre_enter(self, *args):
        self.balance_label.text = fmt_money(App.get_running_app().balance)
        self.bill_type.text = "Select bill type"
        self.reference.text = ""
        self.amount.text = ""
        self.refresh()

    def refresh(self):
        self.bill_list.clear_widgets()
        bills = App.get_running_app().bills[:5]

        if not bills:
            self.bill_list.add_widget(empty_label("No bills paid yet."))
            return

        for bill in bills:
            self.bill_list.add_widget(make_row(
                f"{bill['type']}\n{bill['ref']}",
                f"{fmt_money(bill['amount'])}\n{bill['date']}",
                height=64,
            ))

    def pay(self, *args):
        app = App.get_running_app()
        amount = parse_float(self.amount.text)
        reference = self.reference.text.strip()

        if self.bill_type.text == "Select bill type":
            show_popup("Bill Payments", "Select a bill type.")
            return

        if len(reference) < 5:
            show_popup("Bill Payments", "Enter a valid consumer number.")
            return

        if amount is None or amount <= 0:
            show_popup("Bill Payments", "Enter a valid amount.")
            return

        card = app.get_card("debit")
        if card and card["frozen"]:
            show_popup("Bill Payments", "Your debit card is frozen. Unfreeze it from Cards.", 0.34)
            return

        if card and not card["online"]:
            show_popup("Bill Payments", "Online payments are off for your debit card. Turn them on from Cards.", 0.38)
            return

        if amount > app.balance:
            show_popup("Bill Payments", "Insufficient balance.")
            return

        app.balance -= amount
        app.add_transaction(f"Bill: {self.bill_type.text}", -amount, "Bills")
        app.bills.insert(0, {
            "type": self.bill_type.text,
            "ref": reference,
            "amount": amount,
            "date": today(),
        })

        paid_for = self.bill_type.text
        self.balance_label.text = fmt_money(app.balance)
        self.bill_type.text = "Select bill type"
        self.reference.text = ""
        self.amount.text = ""
        self.refresh()
        show_popup("Payment successful", f"Paid {fmt_money(amount)} for {paid_for}.")


# ==========================================
# INVESTMENTS
# ==========================================

# Illustrative demo returns, not real or guaranteed
INVEST_OPTIONS = {
    "Mutual Funds": 12.0,
    "Gold": 8.0,
    "Stocks": 14.0,
    "Bonds": 7.0,
}


class InvestmentsScreen(BaseScrollScreen):

    def __init__(self, **kwargs):
        super().__init__("INVESTMENTS", **kwargs)

        self.balance_label = self.balance_card()

        summary = make_card(95, padding=14, spacing=4)
        summary.add_widget(make_label("PORTFOLIO", 13, LIGHT, True, "left"))
        self.summary_label = make_label("", 14, WHITE, False, "left")
        summary.add_widget(self.summary_label)
        self.form.add_widget(summary)

        self.kind = make_spinner("Mutual Funds", tuple(INVEST_OPTIONS))
        self.amount = make_input("Enter amount (min ₹500)", numeric=True)
        self.add_field("Invest In", self.kind)

        self.hint = section_label("", 12, LIGHT, False, 22)
        self.form.add_widget(self.hint)
        self.kind.bind(text=self.update_hint)

        self.add_field("Amount", self.amount)

        self.form.add_widget(section_label("YOUR HOLDINGS", 15, WHITE, True))
        self.holdings = make_list()
        self.form.add_widget(self.holdings)

        self.main.add_widget(make_button("INVEST", self.invest, GREEN, 56))

    def on_pre_enter(self, *args):
        self.balance_label.text = fmt_money(App.get_running_app().balance)
        self.kind.text = "Mutual Funds"
        self.amount.text = ""
        self.update_hint()
        self.refresh()

    def update_hint(self, *args):
        rate = INVEST_OPTIONS[self.kind.text]
        self.hint.text = f"Illustrative return: {rate:g}% per year (demo, not guaranteed)"

    def refresh(self):
        app = App.get_running_app()

        total = sum(app.investments.values())
        expected = sum(
            amt * (1 + INVEST_OPTIONS[k] / 100) for k, amt in app.investments.items()
        )
        self.summary_label.text = (
            f"Total invested: {fmt_money(total)}\n"
            f"Illustrative value in 1 year: {fmt_money(expected)}"
        )

        self.holdings.clear_widgets()
        if not app.investments:
            self.holdings.add_widget(empty_label("No investments yet."))
            return

        for kind, amt in app.investments.items():
            action = small_button("Redeem", lambda x, k=kind: self.redeem(k), RED)
            self.holdings.add_widget(make_row(
                f"{kind}\nInvested {fmt_money(amt)}",
                f"1 yr value\n{fmt_money(amt * (1 + INVEST_OPTIONS[kind] / 100))}",
                action,
                70,
            ))

    def invest(self, *args):
        app = App.get_running_app()
        amount = parse_float(self.amount.text)

        if amount is None or amount < 500:
            show_popup("Investments", "Minimum investment is ₹500.")
            return

        if amount > app.balance:
            show_popup("Investments", "Insufficient balance.")
            return

        kind = self.kind.text
        app.balance -= amount
        app.investments[kind] = app.investments.get(kind, 0.0) + amount
        app.add_transaction(f"Investment: {kind}", -amount, "Investment")

        self.balance_label.text = fmt_money(app.balance)
        self.amount.text = ""
        self.refresh()
        show_popup("Investments", f"Invested {fmt_money(amount)} in {kind}.")

    def redeem(self, kind):
        app = App.get_running_app()
        amount = app.investments.pop(kind, 0.0)
        if amount <= 0:
            return

        app.balance += amount
        app.add_transaction(f"Investment redeemed: {kind}", amount, "Investment")

        self.balance_label.text = fmt_money(app.balance)
        self.refresh()
        show_popup("Investments", f"{fmt_money(amount)} returned to your account.")


# ==========================================
# INSIGHTS
# ==========================================

class InsightsScreen(BaseScrollScreen):

    def __init__(self, **kwargs):
        super().__init__("INSIGHTS", **kwargs)
        self.content = make_list()
        self.form.add_widget(self.content)

    def on_pre_enter(self, *args):
        app = App.get_running_app()
        box = self.content
        box.clear_widgets()

        txs = app.transactions
        money_in = sum(t["amount"] for t in txs if t["amount"] > 0)
        money_out = sum(-t["amount"] for t in txs if t["amount"] < 0)
        net = money_in - money_out

        box.add_widget(stat_card("CURRENT BALANCE", fmt_money(app.balance)))
        box.add_widget(stat_card("MONEY IN", fmt_money(money_in), (0.25, 0.9, 0.55, 1)))
        box.add_widget(stat_card("MONEY OUT", fmt_money(money_out), (1, 0.40, 0.40, 1)))

        if money_in > 0:
            if net >= 0:
                note = f"You kept {net / money_in * 100:.0f}% of the money that came in."
            else:
                note = "Your spending is higher than the money that came in."
            box.add_widget(section_label(note, 13, LIGHT, False, 36))

        # Money in vs out
        top = max(money_in, money_out, 1)
        box.add_widget(section_label("MONEY IN VS MONEY OUT", 15, WHITE, True))
        box.add_widget(bar_row("Money in", money_in, money_in / top, GREEN))
        box.add_widget(bar_row("Money out", money_out, money_out / top, RED))

        # Spending by category
        categories = {}
        for t in txs:
            if t["amount"] < 0:
                cat = t.get("category", "Other")
                categories[cat] = categories.get(cat, 0.0) - t["amount"]

        box.add_widget(section_label("SPENDING BY CATEGORY", 15, WHITE, True))
        if categories:
            biggest = max(categories.values())
            for cat, value in sorted(categories.items(), key=lambda kv: -kv[1]):
                box.add_widget(bar_row(cat, value, value / biggest, BLUE))
        else:
            box.add_widget(empty_label("No spending yet."))

        # Biggest single expense
        expenses = [t for t in txs if t["amount"] < 0]
        if expenses:
            worst = min(expenses, key=lambda t: t["amount"])
            box.add_widget(section_label(
                f"Biggest expense: {worst['title']} ({fmt_money(-worst['amount'])})",
                13, LIGHT, False, 40,
            ))


# ==========================================
# SUPPORT
# ==========================================

FAQS = [
    ("How do I change my PIN?",
     "Open Profile, fill in the Change PIN section with your current PIN and a new 4-digit PIN, then tap Change PIN."),
    ("How do I freeze my card?",
     "Open Cards from the dashboard and tap Freeze on the card you want to block."),
    ("How long do transfers take?",
     "Transfers in this demo app are instant."),
    ("Is this a real bank?",
     "No. This is a demo application and no real money moves."),
]


class SupportScreen(BaseScrollScreen):

    def __init__(self, **kwargs):
        super().__init__("SUPPORT", **kwargs)

        contact = make_card(100, padding=14, spacing=4)
        contact.add_widget(make_label("CONTACT US", 13, LIGHT, True, "left"))
        contact.add_widget(make_label(
            "Helpline: 1800-000-0000 (demo)\nEmail: support@example.com",
            14, WHITE, False, "left",
        ))
        self.form.add_widget(contact)

        self.form.add_widget(section_label("FREQUENTLY ASKED QUESTIONS", 15, WHITE, True))
        for question, answer in FAQS:
            self.form.add_widget(make_button(
                question,
                lambda x, q=question, a=answer: show_popup(q, a, 0.42),
                CARD, 46, False, 13,
            ))

        self.form.add_widget(section_label("RAISE A TICKET", 15, WHITE, True))
        self.category = make_spinner("Select category", (
            "Transaction issue", "Card issue", "Account", "Loan enquiry", "Other"
        ))
        self.message = make_input("Describe your issue")
        self.form.add_widget(self.category)
        self.form.add_widget(self.message)
        self.form.add_widget(make_button("SUBMIT TICKET", self.submit, BLUE, 50))

        self.form.add_widget(section_label("YOUR TICKETS", 15, WHITE, True))
        self.ticket_list = make_list()
        self.form.add_widget(self.ticket_list)

    def on_pre_enter(self, *args):
        self.category.text = "Select category"
        self.message.text = ""
        self.refresh()

    def refresh(self):
        self.ticket_list.clear_widgets()
        tickets = App.get_running_app().tickets

        if not tickets:
            self.ticket_list.add_widget(empty_label("No tickets raised yet."))
            return

        for t in tickets:
            action = None
            if t["status"] == "Open":
                action = small_button("Close", lambda x, tk=t: self.close_ticket(tk), RED, 70)

            text = t["message"] if len(t["message"]) <= 50 else t["message"][:47] + "..."
            self.ticket_list.add_widget(make_row(
                f"{t['id']} • {t['category']}\n{text}",
                t["status"],
                action,
                78,
            ))

    def submit(self, *args):
        app = App.get_running_app()
        message = self.message.text.strip()

        if self.category.text == "Select category":
            show_popup("Support", "Select a category.")
            return

        if len(message) < 10:
            show_popup("Support", "Please describe your issue (at least 10 characters).")
            return

        ticket_id = f"TKT{1001 + len(app.tickets)}"
        app.tickets.insert(0, {
            "id": ticket_id,
            "category": self.category.text,
            "message": message,
            "status": "Open",
        })

        self.category.text = "Select category"
        self.message.text = ""
        self.refresh()
        show_popup("Ticket raised", f"Your ticket ID is {ticket_id}.\nWe will get back to you soon.")

    def close_ticket(self, ticket):
        ticket["status"] = "Closed"
        self.refresh()


# ==========================================
# PROFILE
# ==========================================

class ProfileScreen(BaseScrollScreen):

    def __init__(self, **kwargs):
        super().__init__("PROFILE", **kwargs)

        card = make_card(130, padding=16, spacing=4)
        self.name_title = make_label("", 22, WHITE, True, "left")
        self.info_label = make_label("", 14, LIGHT, False, "left")
        card.add_widget(self.name_title)
        card.add_widget(self.info_label)
        self.form.add_widget(card)

        self.name_input = make_input("Enter new name")
        self.add_field("Edit Name", self.name_input)
        self.form.add_widget(make_button("SAVE NAME", self.save_name, BLUE, 48))

        self.form.add_widget(section_label("CHANGE PIN", 15, WHITE, True))
        self.old_pin = make_input("Current PIN", password=True)
        self.new_pin = make_input("New PIN (4 to 6 digits)", password=True)
        self.confirm_pin = make_input("Confirm new PIN", password=True)
        self.form.add_widget(self.old_pin)
        self.form.add_widget(self.new_pin)
        self.form.add_widget(self.confirm_pin)
        self.form.add_widget(make_button("CHANGE PIN", self.change_pin, GREEN, 48))

        self.form.add_widget(make_button("LOG OUT", lambda x: go("home"), RED, 52))

    def on_pre_enter(self, *args):
        profile = App.get_running_app().profile
        self.name_title.text = profile["name"]
        self.info_label.text = (
            f"Account: {profile['account']}\n"
            f"Email: {profile['email']}\n"
            f"Phone: {profile['phone']}"
        )
        self.name_input.text = ""
        self.old_pin.text = ""
        self.new_pin.text = ""
        self.confirm_pin.text = ""

    def save_name(self, *args):
        app = App.get_running_app()
        name = self.name_input.text.strip()

        if not name:
            show_popup("Profile", "Enter a name.")
            return

        if len(name) > 20:
            show_popup("Profile", "Name must be 20 characters or fewer.")
            return

        app.profile["name"] = name
        self.name_title.text = name
        self.name_input.text = ""
        show_popup("Profile", "Name updated.")

    def change_pin(self, *args):
        app = App.get_running_app()
        old, new, confirm = (self.old_pin.text, self.new_pin.text,
                             self.confirm_pin.text)

        if not app.verify_pin(old):
            show_popup("Change PIN", "Current PIN is incorrect.")
            return

        if not (new.isdigit() and 4 <= len(new) <= 6):
            show_popup("Change PIN", "New PIN must be 4 to 6 digits.")
            return

        if new != confirm:
            show_popup("Change PIN", "New PINs do not match.")
            return

        update_pin(app.username, app.mobile, new)
        self.old_pin.text = ""
        self.new_pin.text = ""
        self.confirm_pin.text = ""
        show_popup("Change PIN", "Your PIN has been changed.")


# ==========================================
# DATABASE
# ==========================================

def create_database():
    con = sqlite3.connect(DATABASE)
    cur = con.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            salt BLOB,
            pin_hash BLOB,
            email TEXT UNIQUE,
            mobile TEXT UNIQUE
        )
    """)

    con.commit()
    con.close()


def hash_pin(pin, salt):
    return hashlib.pbkdf2_hmac(
        "sha256", pin.encode(), salt, 100000
    )


def register_user(username, pin, email, mobile):
    con = sqlite3.connect(DATABASE)
    cur = con.cursor()

    for column, value in [
        ("username", username),
        ("email", email),
        ("mobile", mobile)
    ]:
        cur.execute(
            "SELECT id FROM users WHERE " + column + "=?",
            (value,)
        )

        if cur.fetchone():
            con.close()
            return column + "_exists"

    salt = secrets.token_bytes(16)
    pin_hash = hash_pin(pin, salt)

    try:
        cur.execute("""
            INSERT INTO users
            (username, salt, pin_hash, email, mobile)
            VALUES (?, ?, ?, ?, ?)
        """, (username, salt, pin_hash, email, mobile))

        con.commit()
        result = "success"

    except sqlite3.IntegrityError:
        result = "account_exists"

    con.close()
    return result


def check_account(username, mobile):
    con = sqlite3.connect(DATABASE)
    cur = con.cursor()

    cur.execute("""
        SELECT id FROM users
        WHERE username=? AND mobile=?
    """, (username, mobile))

    result = cur.fetchone()
    con.close()

    return result is not None


def check_user(username, pin, mobile):
    con = sqlite3.connect(DATABASE)
    cur = con.cursor()

    cur.execute("""
        SELECT salt, pin_hash FROM users
        WHERE username=? AND mobile=?
    """, (username, mobile))

    user = cur.fetchone()
    con.close()

    if user is None:
        return False

    salt, saved_hash = user
    entered_hash = hash_pin(pin, salt)

    return hmac.compare_digest(saved_hash, entered_hash)


def get_user_info(username, mobile):
    """Returns (id, email) of a registered user, or None."""
    con = sqlite3.connect(DATABASE)
    cur = con.cursor()

    cur.execute("""
        SELECT id, email FROM users
        WHERE username=? AND mobile=?
    """, (username, mobile))

    row = cur.fetchone()
    con.close()
    return row


def update_pin(username, mobile, new_pin):
    salt = secrets.token_bytes(16)
    pin_hash = hash_pin(new_pin, salt)

    con = sqlite3.connect(DATABASE)
    cur = con.cursor()
    cur.execute("""
        UPDATE users SET salt=?, pin_hash=?
        WHERE username=? AND mobile=?
    """, (salt, pin_hash, username, mobile))
    con.commit()
    con.close()


# ==========================================
# POPUP
# ==========================================

def show_message(title, message, register_callback=None):

    layout = BoxLayout(
        orientation="vertical",
        spacing=dp(15),
        padding=dp(15)
    )

    message_label = Label(
        text=message,
        font_size=dp(18),
        color=TEXT,
        halign="center",
        valign="middle"
    )

    layout.add_widget(message_label)

    buttons = BoxLayout(
        size_hint_y=None,
        height=dp(55),
        spacing=dp(10)
    )

    popup = Popup(
        title=title,
        title_color=TEXT,
        title_size=dp(22),
        content=layout,
        size_hint=(0.85, None),
        height=dp(260),
        auto_dismiss=False
    )

    if register_callback:

        register_btn = Button(
            text="REGISTER",
            font_size=dp(18),
            color=TEXT
        )

        def register_action(instance):
            popup.dismiss()
            register_callback()

        register_btn.bind(on_release=register_action)
        buttons.add_widget(register_btn)

    back_btn = Button(
        text="GO BACK",
        font_size=dp(18),
        color=TEXT
    )

    back_btn.bind(on_release=popup.dismiss)

    buttons.add_widget(back_btn)
    layout.add_widget(buttons)

    popup.open()


# ==========================================
# HOME PAGE
# ==========================================

class HomePage(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        root = FloatLayout()

        background = Image(
            source=HOME_BACKGROUND,
            size_hint=(1, 1),
            pos_hint={"x": 0, "y": 0},
            allow_stretch=True,
            keep_ratio=False
        )
        root.add_widget(background)

        title = Label(
            text="ATM APP",
            font_size=dp(48),
            bold=True,
            color=TEXT,
            size_hint=(0.88, 0.12),
            pos_hint={"x": 0.06, "y": 0.79}
        )
        root.add_widget(title)

        date_label = Label(
            text=datetime.now().strftime("%d-%m-%Y"),
            font_size=dp(25),
            bold=True,
            color=TEXT,
            size_hint=(0.85, 0.09),
            pos_hint={"x": 0.075, "y": 0.68}
        )
        root.add_widget(date_label)

        welcome = Label(
            text="Welcome!",
            font_size=dp(40),
            bold=True,
            color=TEXT,
            size_hint=(0.88, 0.12),
            pos_hint={"x": 0.06, "y": 0.54}
        )
        root.add_widget(welcome)

        signin_button = Button(
            text="SIGN IN",
            font_size=dp(24),
            bold=True,
            color=WHITE,
            size_hint=(0.72, 0.09),
            pos_hint={"x": 0.14, "y": 0.37},
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0)
        )

        with signin_button.canvas.before:
            Color(0.08, 0.30, 0.68, 0.78)
            signin_bg = RoundedRectangle(
                pos=signin_button.pos,
                size=signin_button.size,
                radius=[dp(20)]
            )

        def update_signin(instance, value):
            signin_bg.pos = signin_button.pos
            signin_bg.size = signin_button.size

        signin_button.bind(pos=update_signin, size=update_signin)
        signin_button.bind(on_release=self.open_signin)
        root.add_widget(signin_button)

        register_button = Button(
            text="REGISTER",
            font_size=dp(24),
            bold=True,
            color=WHITE,
            size_hint=(0.72, 0.09),
            pos_hint={"x": 0.14, "y": 0.23},
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0)
        )

        with register_button.canvas.before:
            Color(0.08, 0.30, 0.68, 0.78)
            register_bg = RoundedRectangle(
                pos=register_button.pos,
                size=register_button.size,
                radius=[dp(20)]
            )

        def update_register(instance, value):
            register_bg.pos = register_button.pos
            register_bg.size = register_button.size

        register_button.bind(pos=update_register, size=update_register)
        register_button.bind(on_release=self.open_register)
        root.add_widget(register_button)

        self.add_widget(root)

    def open_signin(self, instance):
        self.manager.current = "signin"

    def open_register(self, instance):
        self.manager.current = "register"


# ==========================================
# REGISTER PAGE
# ==========================================

class RegisterPage(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        root = FloatLayout()

        background = Image(
            source=HOME_BACKGROUND,
            size_hint=(1, 1),
            pos_hint={"x": 0, "y": 0},
            allow_stretch=True,
            keep_ratio=False
        )
        root.add_widget(background)

        title = Label(
            text="REGISTER",
            font_size=dp(42),
            bold=True,
            color=TEXT,
            size_hint=(0.70, 0.09),
            pos_hint={"x": 0.15, "y": 0.83}
        )
        root.add_widget(title)

        username_label = Label(
            text="USERNAME",
            font_size=dp(22),
            bold=True,
            color=TEXT,
            size_hint=(0.60, 0.045),
            pos_hint={"x": 0.20, "y": 0.765}
        )
        root.add_widget(username_label)

        username_frame = FloatLayout(
            size_hint=(0.60, 0.075),
            pos_hint={"x": 0.20, "y": 0.69}
        )

        with username_frame.canvas.before:
            Color(*ATM_INPUT_BG)
            username_bg = RoundedRectangle(
                pos=username_frame.pos,
                size=username_frame.size,
                radius=[dp(18)]
            )
            Color(1, 1, 1, 0.95)
            username_border = Line(
                rounded_rectangle=(
                    username_frame.x,
                    username_frame.y,
                    username_frame.width,
                    username_frame.height,
                    dp(18)
                ),
                width=dp(1.7)
            )

        def update_username_frame(instance, value):
            username_bg.pos = username_frame.pos
            username_bg.size = username_frame.size
            username_border.rounded_rectangle = (
                username_frame.x,
                username_frame.y,
                username_frame.width,
                username_frame.height,
                dp(18)
            )

        username_frame.bind(
            pos=update_username_frame,
            size=update_username_frame
        )

        self.username = WhiteTextInput(
            hint_text="Enter Username",
            font_size=dp(24),
            multiline=False,
            size_hint=(0.96, 0.88),
            pos_hint={"x": 0.02, "y": 0.06},
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            hint_text_color=ATM_HINT_TEXT,
            padding=[dp(16), dp(12), dp(16), dp(12)]
        )

        username_frame.add_widget(self.username)
        root.add_widget(username_frame)

        pin_label = Label(
            text="PIN",
            font_size=dp(22),
            bold=True,
            color=TEXT,
            size_hint=(0.60, 0.045),
            pos_hint={"x": 0.20, "y": 0.615}
        )
        root.add_widget(pin_label)

        pin_frame = FloatLayout(
            size_hint=(0.60, 0.075),
            pos_hint={"x": 0.20, "y": 0.54}
        )

        with pin_frame.canvas.before:
            Color(*ATM_INPUT_BG)
            pin_bg = RoundedRectangle(
                pos=pin_frame.pos,
                size=pin_frame.size,
                radius=[dp(18)]
            )
            Color(1, 1, 1, 0.95)
            pin_border = Line(
                rounded_rectangle=(
                    pin_frame.x,
                    pin_frame.y,
                    pin_frame.width,
                    pin_frame.height,
                    dp(18)
                ),
                width=dp(1.7)
            )

        def update_pin_frame(instance, value):
            pin_bg.pos = pin_frame.pos
            pin_bg.size = pin_frame.size
            pin_border.rounded_rectangle = (
                pin_frame.x,
                pin_frame.y,
                pin_frame.width,
                pin_frame.height,
                dp(18)
            )

        pin_frame.bind(pos=update_pin_frame, size=update_pin_frame)

        self.pin = WhiteTextInput(
            hint_text="Create PIN",
            font_size=dp(24),
            password=True,
            input_filter="int",
            multiline=False,
            size_hint=(0.96, 0.88),
            pos_hint={"x": 0.02, "y": 0.06},
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            hint_text_color=ATM_HINT_TEXT,
            padding=[dp(16), dp(12), dp(16), dp(12)]
        )

        pin_frame.add_widget(self.pin)
        root.add_widget(pin_frame)

        email_label = Label(
            text="EMAIL",
            font_size=dp(22),
            bold=True,
            color=TEXT,
            size_hint=(0.60, 0.045),
            pos_hint={"x": 0.20, "y": 0.465}
        )
        root.add_widget(email_label)

        email_frame = FloatLayout(
            size_hint=(0.60, 0.075),
            pos_hint={"x": 0.20, "y": 0.39}
        )

        with email_frame.canvas.before:
            Color(*ATM_INPUT_BG)
            email_bg = RoundedRectangle(
                pos=email_frame.pos,
                size=email_frame.size,
                radius=[dp(18)]
            )
            Color(1, 1, 1, 0.95)
            email_border = Line(
                rounded_rectangle=(
                    email_frame.x,
                    email_frame.y,
                    email_frame.width,
                    email_frame.height,
                    dp(18)
                ),
                width=dp(1.7)
            )

        def update_email_frame(instance, value):
            email_bg.pos = email_frame.pos
            email_bg.size = email_frame.size
            email_border.rounded_rectangle = (
                email_frame.x,
                email_frame.y,
                email_frame.width,
                email_frame.height,
                dp(18)
            )

        email_frame.bind(pos=update_email_frame, size=update_email_frame)

        self.email = WhiteTextInput(
            hint_text="Enter Email Address",
            font_size=dp(24),
            multiline=False,
            size_hint=(0.96, 0.88),
            pos_hint={"x": 0.02, "y": 0.06},
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            hint_text_color=ATM_HINT_TEXT,
            padding=[dp(16), dp(12), dp(16), dp(12)]
        )

        email_frame.add_widget(self.email)
        root.add_widget(email_frame)

        mobile_label = Label(
            text="MOBILE NUMBER",
            font_size=dp(22),
            bold=True,
            color=TEXT,
            size_hint=(0.60, 0.045),
            pos_hint={"x": 0.20, "y": 0.315}
        )
        root.add_widget(mobile_label)

        mobile_frame = FloatLayout(
            size_hint=(0.60, 0.075),
            pos_hint={"x": 0.20, "y": 0.24}
        )

        with mobile_frame.canvas.before:
            Color(*ATM_INPUT_BG)
            mobile_bg = RoundedRectangle(
                pos=mobile_frame.pos,
                size=mobile_frame.size,
                radius=[dp(18)]
            )
            Color(1, 1, 1, 0.95)
            mobile_border = Line(
                rounded_rectangle=(
                    mobile_frame.x,
                    mobile_frame.y,
                    mobile_frame.width,
                    mobile_frame.height,
                    dp(18)
                ),
                width=dp(1.7)
            )

        def update_mobile_frame(instance, value):
            mobile_bg.pos = mobile_frame.pos
            mobile_bg.size = mobile_frame.size
            mobile_border.rounded_rectangle = (
                mobile_frame.x,
                mobile_frame.y,
                mobile_frame.width,
                mobile_frame.height,
                dp(18)
            )

        mobile_frame.bind(
            pos=update_mobile_frame,
            size=update_mobile_frame
        )

        self.mobile = WhiteTextInput(
            hint_text="Mobile Number (10 digits)",
            font_size=dp(24),
            input_filter="int",
            multiline=False,
            size_hint=(0.96, 0.88),
            pos_hint={"x": 0.02, "y": 0.06},
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            hint_text_color=ATM_HINT_TEXT,
            padding=[dp(16), dp(12), dp(16), dp(12)]
        )

        mobile_frame.add_widget(self.mobile)
        root.add_widget(mobile_frame)

        register_button = Button(
            text="REGISTER",
            font_size=dp(24),
            bold=True,
            color=WHITE,
            size_hint=(0.60, 0.075),
            pos_hint={"x": 0.20, "y": 0.13},
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0)
        )

        with register_button.canvas.before:
            Color(0.02, 0.25, 0.75, 0.95)
            register_bg = RoundedRectangle(
                pos=register_button.pos,
                size=register_button.size,
                radius=[dp(20)]
            )

        def update_register_button(instance, value):
            register_bg.pos = register_button.pos
            register_bg.size = register_button.size

        register_button.bind(
            pos=update_register_button,
            size=update_register_button
        )
        register_button.bind(on_release=self.save_user)
        root.add_widget(register_button)

        back_button = Button(
            text="BACK",
            font_size=dp(24),
            bold=True,
            color=WHITE,
            size_hint=(0.60, 0.075),
            pos_hint={"x": 0.20, "y": 0.035},
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0)
        )

        with back_button.canvas.before:
            Color(0.02, 0.25, 0.75, 0.95)
            back_bg = RoundedRectangle(
                pos=back_button.pos,
                size=back_button.size,
                radius=[dp(20)]
            )

        def update_back_button(instance, value):
            back_bg.pos = back_button.pos
            back_bg.size = back_button.size

        back_button.bind(pos=update_back_button, size=update_back_button)
        back_button.bind(on_release=self.go_back)
        root.add_widget(back_button)

        self.add_widget(root)

    def save_user(self, instance):

        username = self.username.text.strip()
        pin = self.pin.text.strip()
        email = self.email.text.strip().lower()
        mobile = self.mobile.text.strip()

        if not username:
            show_message("Empty Username", "Please enter your username.")
            return

        if not pin:
            show_message("Empty PIN", "Please create your PIN.")
            return

        if not pin.isdigit() or len(pin) < 4 or len(pin) > 6:
            show_message("Invalid PIN", "PIN must contain 4 to 6 digits.")
            return

        if email.count("@") != 1:
            show_message("Invalid Email", "Please enter a valid email address.")
            return

        email_name, domain = email.split("@")

        if not email_name or domain not in ("gmail.com", "yahoo.com"):
            show_message(
                "Invalid Email",
                "Only Gmail and Yahoo addresses are accepted."
            )
            return

        if not mobile.isdigit() or len(mobile) != 10:
            show_message(
                "Invalid Mobile",
                "Mobile number must contain exactly 10 digits."
            )
            return

        result = register_user(username, pin, email, mobile)

        if result == "success":
            show_message("Success", "Your account has been registered!")

            self.username.text = ""
            self.pin.text = ""
            self.email.text = ""
            self.mobile.text = ""

        elif result == "username_exists":
            show_message("Username Exists", "Choose another username.")

        elif result == "email_exists":
            show_message("Email Exists", "This email is already registered.")

        elif result == "mobile_exists":
            show_message(
                "Mobile Exists",
                "This mobile number is already registered."
            )

        else:
            show_message("Registration Failed", "Please try again.")

    def go_back(self, instance):
        self.manager.current = "home"


# ==========================================
# SIGN IN PAGE
# ==========================================

class SignInPage(Screen):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        root = FloatLayout()

        background = Image(
            source=HOME_BACKGROUND,
            size_hint=(1, 1),
            pos_hint={"x": 0, "y": 0},
            allow_stretch=True,
            keep_ratio=False
        )
        root.add_widget(background)

        title = Label(
            text="SIGN IN",
            font_size=dp(42),
            bold=True,
            color=TEXT,
            size_hint=(0.9, 0.09),
            pos_hint={"x": 0.05, "y": 0.85}
        )
        root.add_widget(title)

        username_label = Label(
            text="USERNAME",
            font_size=dp(22),
            bold=True,
            color=TEXT,
            size_hint=(0.72, 0.045),
            pos_hint={"x": 0.14, "y": 0.73}
        )
        root.add_widget(username_label)

        username_frame = FloatLayout(
            size_hint=(0.72, 0.075),
            pos_hint={"x": 0.14, "y": 0.65}
        )

        with username_frame.canvas.before:
            Color(*ATM_INPUT_BG)
            username_bg = RoundedRectangle(
                pos=username_frame.pos,
                size=username_frame.size,
                radius=[dp(18)]
            )
            Color(1, 1, 1, 0.9)
            username_border = Line(
                rounded_rectangle=(
                    username_frame.x,
                    username_frame.y,
                    username_frame.width,
                    username_frame.height,
                    dp(18)
                ),
                width=dp(1.5)
            )

        def update_username_frame(instance, value):
            username_bg.pos = username_frame.pos
            username_bg.size = username_frame.size
            username_border.rounded_rectangle = (
                username_frame.x,
                username_frame.y,
                username_frame.width,
                username_frame.height,
                dp(18)
            )

        username_frame.bind(pos=update_username_frame, size=update_username_frame)

        self.username = WhiteTextInput(
            hint_text="Enter Username",
            font_size=dp(24),
            multiline=False,
            size_hint=(0.96, 0.88),
            pos_hint={"x": 0.02, "y": 0.06},
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            hint_text_color=ATM_HINT_TEXT,
            padding=[dp(16), dp(12), dp(16), dp(12)]
        )
        username_frame.add_widget(self.username)
        root.add_widget(username_frame)

        pin_label = Label(
            text="PIN",
            font_size=dp(22),
            bold=True,
            color=TEXT,
            size_hint=(0.72, 0.045),
            pos_hint={"x": 0.14, "y": 0.55}
        )
        root.add_widget(pin_label)

        pin_frame = FloatLayout(
            size_hint=(0.72, 0.075),
            pos_hint={"x": 0.14, "y": 0.47}
        )

        with pin_frame.canvas.before:
            Color(*ATM_INPUT_BG)
            pin_bg = RoundedRectangle(
                pos=pin_frame.pos,
                size=pin_frame.size,
                radius=[dp(18)]
            )
            Color(1, 1, 1, 0.9)
            pin_border = Line(
                rounded_rectangle=(
                    pin_frame.x,
                    pin_frame.y,
                    pin_frame.width,
                    pin_frame.height,
                    dp(18)
                ),
                width=dp(1.5)
            )

        def update_pin_frame(instance, value):
            pin_bg.pos = pin_frame.pos
            pin_bg.size = pin_frame.size
            pin_border.rounded_rectangle = (
                pin_frame.x,
                pin_frame.y,
                pin_frame.width,
                pin_frame.height,
                dp(18)
            )

        pin_frame.bind(pos=update_pin_frame, size=update_pin_frame)

        self.pin = WhiteTextInput(
            hint_text="Enter PIN",
            font_size=dp(24),
            password=True,
            input_filter="int",
            multiline=False,
            size_hint=(0.96, 0.88),
            pos_hint={"x": 0.02, "y": 0.06},
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            hint_text_color=ATM_HINT_TEXT,
            padding=[dp(16), dp(12), dp(16), dp(12)]
        )
        pin_frame.add_widget(self.pin)
        root.add_widget(pin_frame)

        mobile_label = Label(
            text="MOBILE NUMBER",
            font_size=dp(22),
            bold=True,
            color=TEXT,
            size_hint=(0.72, 0.045),
            pos_hint={"x": 0.14, "y": 0.37}
        )
        root.add_widget(mobile_label)

        mobile_frame = FloatLayout(
            size_hint=(0.72, 0.075),
            pos_hint={"x": 0.14, "y": 0.29}
        )

        with mobile_frame.canvas.before:
            Color(*ATM_INPUT_BG)
            mobile_bg = RoundedRectangle(
                pos=mobile_frame.pos,
                size=mobile_frame.size,
                radius=[dp(18)]
            )
            Color(1, 1, 1, 0.9)
            mobile_border = Line(
                rounded_rectangle=(
                    mobile_frame.x,
                    mobile_frame.y,
                    mobile_frame.width,
                    mobile_frame.height,
                    dp(18)
                ),
                width=dp(1.5)
            )

        def update_mobile_frame(instance, value):
            mobile_bg.pos = mobile_frame.pos
            mobile_bg.size = mobile_frame.size
            mobile_border.rounded_rectangle = (
                mobile_frame.x,
                mobile_frame.y,
                mobile_frame.width,
                mobile_frame.height,
                dp(18)
            )

        mobile_frame.bind(pos=update_mobile_frame, size=update_mobile_frame)

        self.mobile = WhiteTextInput(
            hint_text="Enter Mobile Number",
            font_size=dp(24),
            input_filter="int",
            multiline=False,
            size_hint=(0.96, 0.88),
            pos_hint={"x": 0.02, "y": 0.06},
            background_normal="",
            background_active="",
            background_color=(0, 0, 0, 0),
            hint_text_color=ATM_HINT_TEXT,
            padding=[dp(16), dp(12), dp(16), dp(12)]
        )
        mobile_frame.add_widget(self.mobile)
        root.add_widget(mobile_frame)

        login_button = Button(
            text="LOGIN",
            font_size=dp(24),
            bold=True,
            color=WHITE,
            size_hint=(0.72, 0.075),
            pos_hint={"x": 0.14, "y": 0.15},
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0)
        )

        with login_button.canvas.before:
            Color(0.08, 0.30, 0.68, 0.78)
            login_bg = RoundedRectangle(
                pos=login_button.pos,
                size=login_button.size,
                radius=[dp(20)]
            )

        def update_login_button(instance, value):
            login_bg.pos = login_button.pos
            login_bg.size = login_button.size

        login_button.bind(pos=update_login_button, size=update_login_button)
        login_button.bind(on_release=self.login)
        root.add_widget(login_button)

        back_button = Button(
            text="BACK",
            font_size=dp(24),
            bold=True,
            color=WHITE,
            size_hint=(0.50, 0.065),
            pos_hint={"x": 0.25, "y": 0.055},
            background_normal="",
            background_down="",
            background_color=(0, 0, 0, 0)
        )

        with back_button.canvas.before:
            Color(0.08, 0.30, 0.68, 0.78)
            back_bg = RoundedRectangle(
                pos=back_button.pos,
                size=back_button.size,
                radius=[dp(20)]
            )

        def update_back_button(instance, value):
            back_bg.pos = back_button.pos
            back_bg.size = back_button.size

        back_button.bind(pos=update_back_button, size=update_back_button)
        back_button.bind(on_release=self.go_back)
        root.add_widget(back_button)

        self.add_widget(root)

    def on_pre_enter(self, *args):
        self.username.text = ""
        self.pin.text = ""
        self.mobile.text = ""

    def login(self, instance):

        username = self.username.text.strip()
        pin = self.pin.text.strip()
        mobile = self.mobile.text.strip()

        if not username:
            show_message("Empty Username", "Please enter your username.")
            return

        if not pin:
            show_message("Empty PIN", "Please enter your PIN.")
            return

        if not pin.isdigit() or len(pin) < 4 or len(pin) > 6:
            show_message("Invalid PIN", "PIN must contain 4 to 6 digits.")
            return

        if not mobile.isdigit() or len(mobile) != 10:
            show_message(
                "Invalid Mobile",
                "Enter a valid 10-digit mobile number."
            )
            return

        if not check_account(username, mobile):
            show_message(
                "Account Not Found",
                "No account matches these details. Please register first.",
                register_callback=self.open_register
            )
            return

        if not check_user(username, pin, mobile):
            show_message("Incorrect PIN", "The PIN you entered is incorrect.")
            return

        App.get_running_app().start_session(username, mobile)

    def open_register(self):
        self.manager.current = "register"

    def go_back(self, instance):
        self.manager.current = "home"


# ==========================================
# MAIN APP
# ==========================================

class BankingApp(App):

    def build(self):
        self.title = "Banking App"

        create_database()
        self.username = ""
        self.mobile = ""
        self.reset_state()

        manager = ScreenManager()

        for screen in (
            HomePage(name="home"),
            RegisterPage(name="register"),
            SignInPage(name="signin"),
            DashboardScreen(name="dashboard"),
            TransactionScreen(name="transactions"),
            DepositScreen(name="deposit"),
            DepositConfirmScreen(name="deposit_confirm"),
            DepositSuccessScreen(name="deposit_success"),
            WithdrawalScreen(name="withdrawal"),
            WithdrawalConfirmScreen(name="withdrawal_confirm"),
            WithdrawalSuccessScreen(name="withdrawal_success"),
            TransferScreen(name="transfer"),
            PinScreen(name="pin"),
            TransferConfirmScreen(name="transfer_confirm"),
            TransferSuccessScreen(name="transfer_success"),
            LoanScreen(name="loan"),
            LoanResultScreen(name="loan_result"),
            FDScreen(name="fd"),
            CardsScreen(name="cards"),
            BillsScreen(name="bills"),
            InvestmentsScreen(name="investments"),
            InsightsScreen(name="insights"),
            SupportScreen(name="support"),
            ProfileScreen(name="profile"),
        ):
            manager.add_widget(screen)

        # Desktop-first window size. The dashboard itself is responsive and
        # fills the available landscape area when resized or maximized.
        if platform in ("win", "linux", "macosx"):
            Window.size = (1120, 700)
            Window.minimum_width = 800
            Window.minimum_height = 500

        manager.current = "home"
        return manager

    def reset_state(self):
        """Fresh demo bank data (balance, transactions, cards ...)."""
        # Shared state used by every screen
        self.balance = 25000.00
        self.pending = None
        self.loan = None
        self.profile = {
            "name": "Atiksh",
            "account": "XXXX XXXX 4821",
            "email": "demo@example.com",
            "phone": "+91 00000 00000",
        }
        self.fds = []
        self.bills = []
        self.investments = {}
        self.tickets = []
        self.cards = [
            {"name": "Debit Card", "type": "debit", "number": "•••• 4821",
             "frozen": False, "online": True},
            {"name": "Credit Card", "type": "credit", "number": "•••• 9035",
             "frozen": False, "online": True, "limit": 100000.0, "used": 12500.0},
        ]
        self.transactions = [
            {"title": "Deposit", "amount": 5000, "date": "12 Dec 2026"},
            {"title": "Withdrawal", "amount": -1000, "date": "10 Dec 2026"},
            {"title": "Deposit", "amount": 2500, "date": "08 Dec 2026"},
            {"title": "Withdrawal", "amount": -500, "date": "05 Dec 2026"},
            {"title": "Deposit", "amount": 1000, "date": "02 Dec 2026"},
            {"title": "Withdrawal", "amount": -2000, "date": "28 Nov 2026"},
        ]
        for tx in self.transactions:
            tx["category"] = tx["title"]

    def start_session(self, username, mobile):
        """Called by the Sign In page after a successful login."""
        self.reset_state()
        self.username = username
        self.mobile = mobile

        info = get_user_info(username, mobile)
        user_id, email = info if info else (0, "")

        self.profile = {
            "name": username,
            "account": f"XXXX XXXX {4000 + user_id % 6000:04d}",
            "email": email,
            "phone": f"+91 {mobile}",
        }
        self.root.current = "dashboard"

    def verify_pin(self, pin):
        return check_user(self.username, pin, self.mobile)
    def add_transaction(self, title, amount, category="Other"):
        """Newest transaction goes first."""
        self.transactions.insert(0, {
            "title": title,
            "amount": amount,
            "category": category,
            "date": today(),
        })

    def get_card(self, kind):
        return next((c for c in self.cards if c["type"] == kind), None)


if __name__ == "__main__":
    BankingApp().run()