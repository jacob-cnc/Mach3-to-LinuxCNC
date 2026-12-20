"""Color system for the mill GUI.

Palette from Conversational-Mill convmill/gui/style.py (Jacob 2026-12-20:
the mill CAM palette is the base), layout density from Industry-CAM-Controller
(compact controls, flat bordered buttons). Keys are the ones the GUI already
uses; unused lathe graph keys are kept so older ports stay diff-friendly.
"""

COLORS = {
    # Backgrounds (Conversational-Mill convmill/gui/style.py: BG, PANEL, PANEL_ALT)
    "bg_base": "#1D2024",
    "bg_panel": "#252A30",
    "bg_surface": "#2C3239",
    "bg_status_bar": "#171A1D",

    # Text (TEXT, MUTED)
    "text_primary": "#E6E9EC",
    "text_secondary": "#B9C1C9",
    "text_disabled": "#6C757E",
    "text_subtle": "#9AA4AE",
    "text_on_light": "#0E1513",       # dark text on amber or bright teal fills

    # Borders & Structure (LINE, ACCENT)
    "border_normal": "#3A424C",
    "border_focused": "#3FB6A8",
    "border_error": "#E5625C",

    # Actions. Plain buttons are neutral like the CAM and the lathe
    # controller; the one main action of a panel is teal; stop actions red.
    "btn_primary": "#2C3239",
    "btn_primary_hover": "#343B43",
    "btn_generate": "#2A7F76",
    "btn_danger": "#A9283C",
    "accent": "#3FB6A8",

    # Status (ACCENT_DIM-ish green, WARN, ERROR, path blue)
    "status_ok": "#2E9C8F",
    "status_warning": "#E0B84A",
    "status_error": "#C8413F",
    "status_info": "#3D86C6",

    # Graph (CAM viewport: BG, GRID, PATH colours)
    "graph_bg": "#1D2024",
    "graph_grid": "#2A3036",
    "graph_axis": "#9AA4AE",
    "graph_crosshair": "#9AA4AE80",
    "graph_profile": "#CFD6DD",
    "graph_stock": "#7F8B96",
    "graph_centerline": "#9AA4AE80",
    "graph_feed": "#4CC3FF",
    "graph_rapid": "#D8574F",
    "graph_arc": "#4CC3FF",
    "graph_zone_finished": "#6B8EA850",
    "graph_zone_material": "#C0404060",
    "graph_zone_true_face": "#A0353560",
    "graph_zone_allowance": "#D4A84060",
    "graph_swept_active": "#3FB6A840",
    "graph_warning_region": "#E0B84A33",
    "graph_roundtrip": "#9BE38F80",
    "graph_tool_dot": "#FFFFFF",
    "graph_sec_finished": "#8DA4BC70",
    "graph_sec_face": "#9A7FD045",
    "graph_sec_rough": "#4C7FB845",
    "graph_sec_cleanup": "#D4A84060",
    "graph_sec_finish": "#8FCB6E66",
    "graph_sec_uncut": "#E8934A80",
    "graph_sec_error": "#FF3B5CD0",
    "graph_threading": "#E5B84C",

    # Tabs
    "tab_active": "#3FB6A8",
    "tab_inactive": "#9AA4AE",

    # Purple/Violet Accents (CAM APPROVE is #8FA8FF)
    "purple_pale": "#C7AFF7",
    "purple_light": "#A68CEE",
    "purple_mid": "#8569E4",
    "purple_dark": "#5B4BA8",
    "purple_deep": "#3E2F7A",
}

# Text colour that reads on a filled background of the given COLORS key.
LIGHT_FILLS = frozenset({"status_warning", "accent", "tab_active", "graph_tool_dot"})


def text_on(key: str) -> str:
    return COLORS["text_on_light"] if key in LIGHT_FILLS else COLORS["text_primary"]


# Font configuration
FONTS = {
    "ui_family": "Inter",
    "mono_family": "JetBrains Mono",
    "fallback_sans": "Segoe UI, DejaVu Sans, sans-serif",
    "fallback_mono": "Consolas, DejaVu Sans Mono, monospace",
    "dro_size": 24,
    "ui_size": 10,
    "code_size": 11,
    "small_size": 9,
}

# Control sizes: compact like the lathe controller (Jacob 2026-12-20)
TOUCH = {
    "target_min": 34,       # Minimum control height (px)
    "slider_handle": 22,    # Slider thumb diameter (px)
    "splitter_width": 6,    # Splitter drag handle width (px)
    "scrollbar_width": 12,  # Scrollbar track width (px)
    "row_height": 32,       # Table/list row minimum height (px)
    "button_height": 34,    # Button minimum height (px)
    "margin_between": 6,    # Minimum gap between controls (px)
}


_C, _F, _T = COLORS, FONTS, TOUCH

# Application style sheet: Conversational-Mill's SHEET with the lathe
# controller's flat, bordered controls. Widgets that set their own sheet
# (big_button, Section, Chip) use the same keys.
STYLESHEET = f"""
QMainWindow, QWidget {{
    background-color: {_C['bg_base']};
    color: {_C['text_primary']};
    font-family: {_F['ui_family']}, {_F['fallback_sans']};
    font-size: {_F['ui_size']}pt;
}}
QMainWindow::separator {{ background: {_C['border_normal']}; width: 1px; height: 1px; }}

QTabWidget::pane {{ border: none; background: {_C['bg_base']}; }}
QTabBar::tab {{
    background-color: {_C['bg_base']};
    color: {_C['tab_inactive']};
    padding: 7px 16px;
    min-width: 60px;
    min-height: {_T['target_min'] - 14}px;
    border: none;
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:hover {{ color: {_C['text_primary']}; }}
QTabBar::tab:selected {{
    background-color: {_C['bg_panel']};
    color: {_C['text_primary']};
    border-bottom: 2px solid {_C['tab_active']};
}}

QPushButton {{
    background-color: {_C['btn_primary']};
    color: {_C['text_primary']};
    border: 1px solid {_C['border_normal']};
    border-radius: 4px;
    padding: 5px 12px;
    min-height: {_T['button_height'] - 12}px;
    font-weight: 600;
}}
QPushButton:hover {{ background-color: {_C['btn_primary_hover']}; border-color: {_C['accent']}; }}
QPushButton:pressed, QPushButton:checked {{ background-color: {_C['btn_generate']}; }}
QPushButton:focus {{ border-color: {_C['border_focused']}; }}
QPushButton:disabled {{ color: {_C['text_disabled']}; background-color: {_C['bg_panel']};
    border-color: {_C['bg_surface']}; }}
QPushButton#generateBtn {{ background-color: {_C['btn_generate']}; border-color: {_C['accent']}; }}
QPushButton#dangerBtn {{ background-color: {_C['btn_danger']}; border-color: #F87985; color: white; }}

QToolButton {{ background: transparent; border: 1px solid transparent; border-radius: 4px;
    padding: 4px 8px; }}
QToolButton:hover {{ background: {_C['bg_surface']}; border-color: {_C['border_normal']}; }}
QToolButton:pressed, QToolButton:checked {{ background: {_C['btn_generate']}; }}

QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background-color: {_C['bg_base']};
    color: {_C['text_primary']};
    border: 1px solid {_C['border_normal']};
    border-radius: 4px;
    padding: 3px 6px;
    min-height: {_T['target_min'] - 10}px;
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border-color: {_C['border_focused']};
}}
QLineEdit:read-only {{ color: {_C['text_subtle']}; }}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled {{
    color: {_C['text_disabled']};
}}
QComboBox QAbstractItemView {{ background: {_C['bg_panel']};
    selection-background-color: {_C['btn_generate']}; }}

QLabel {{ color: {_C['text_secondary']}; background: transparent; }}

QGroupBox {{ border: 1px solid {_C['border_normal']}; border-radius: 6px; margin-top: 14px;
    padding: 8px 6px 6px 6px; background: {_C['bg_panel']}; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px;
    color: {_C['text_subtle']}; }}

QTableWidget, QTableView, QTreeWidget, QListWidget, QPlainTextEdit, QTextEdit {{
    background-color: {_C['bg_panel']};
    color: {_C['text_primary']};
    alternate-background-color: {_C['bg_surface']};
    gridline-color: {_C['border_normal']};
    selection-background-color: {_C['btn_generate']};
    border: 1px solid {_C['border_normal']};
    border-radius: 4px;
}}
QTableWidget::item:selected {{ background-color: {_C['btn_generate']}; }}
QHeaderView::section {{
    background-color: {_C['bg_surface']};
    color: {_C['text_subtle']};
    padding: 4px 6px;
    min-height: {_T['row_height'] - 8}px;
    border: none;
    border-bottom: 1px solid {_C['border_normal']};
}}

QScrollArea {{ border: none; }}
QScrollBar:vertical, QScrollBar:horizontal {{
    background-color: {_C['bg_panel']};
    width: {_T['scrollbar_width']}px;
    height: {_T['scrollbar_width']}px;
}}
QScrollBar::handle {{
    background-color: {_C['border_normal']};
    border-radius: 4px;
    min-height: 30px;
    min-width: 30px;
    margin: 2px;
}}
QScrollBar::handle:hover {{ background-color: {_C['text_disabled']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0px; width: 0px; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}

QSplitter::handle {{ background-color: {_C['border_normal']}; }}
QSplitter::handle:horizontal {{ width: {_T['splitter_width']}px; }}
QSplitter::handle:vertical {{ height: {_T['splitter_width']}px; }}
QSplitter::handle:hover {{ background-color: {_C['accent']}; }}

QSlider::groove:horizontal {{
    border: 1px solid {_C['border_normal']};
    height: 6px;
    background: {_C['bg_base']};
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: {_C['accent']};
    border: 1px solid {_C['border_focused']};
    width: {_T['slider_handle']}px;
    height: {_T['slider_handle']}px;
    margin: -9px 0;
    border-radius: {_T['slider_handle'] // 2}px;
}}
QSlider::groove:vertical {{
    border: 1px solid {_C['border_normal']};
    width: 6px;
    background: {_C['bg_base']};
    border-radius: 3px;
}}
QSlider::handle:vertical {{
    background: {_C['accent']};
    border: 1px solid {_C['border_focused']};
    width: {_T['slider_handle']}px;
    height: {_T['slider_handle']}px;
    margin: 0 -9px;
    border-radius: {_T['slider_handle'] // 2}px;
}}

QCheckBox::indicator {{ width: 16px; height: 16px; }}
QMenu {{ background: {_C['bg_panel']}; border: 1px solid {_C['border_normal']}; }}
QMenu::item:selected {{ background: {_C['btn_generate']}; }}
QToolTip {{ background: {_C['bg_surface']}; color: {_C['text_primary']};
    border: 1px solid {_C['border_normal']}; }}
QStatusBar {{ background: {_C['bg_panel']}; color: {_C['text_subtle']};
    border-top: 1px solid {_C['border_normal']}; }}
"""
