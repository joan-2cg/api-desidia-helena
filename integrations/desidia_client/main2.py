"""
Sistema de Gestión Jurídica - Alcaldía de Medellín
Versión Definitiva: UI/UX SaaS Moderno, Ordenamiento Cronológico Real, Semaforización, Foco y Gestión de Usuarios.
Ajuste: Lógica estricta de detección de sentencias y mejora de contraste en badges.
Actualización: Integración de Vistas SQL (Vista_Sentencias_Clasificadas y Vista_Archivo) para optimización.
"""

import sys
import logging
import configparser
import os
import subprocess
import webbrowser
import csv
from collections import defaultdict
from contextlib import contextmanager
from datetime import datetime, timedelta, date
from pathlib import Path

import time
from typing import Optional, Dict, Any, List, Tuple
import requests

import api_client

from PySide6.QtCore import (
    Qt, QAbstractTableModel, QModelIndex, QSortFilterProxyModel,
    QTimer, QDate, Signal, QThread, QObject, QSize, QUrl, QDateTime, QTime, QSettings
)
from PySide6.QtGui import (
    QPixmap, QFont, QColor, QCursor, QBrush, QAction, QPainter, QPen, QDesktopServices
)
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QLabel, QTableView, QHeaderView,
    QLineEdit, QSplitter, QFrame, QMessageBox, QAbstractItemView,
    QTabWidget, QGroupBox, QFormLayout, QPushButton, QGridLayout,
    QSizePolicy, QTextEdit, QDialog, QDateEdit, QSpinBox,
    QProgressDialog, QFileDialog, QGraphicsDropShadowEffect,
    QComboBox, QTableWidget, QTableWidgetItem, QStyledItemDelegate,
    QScrollArea, QStyle, QMenu
)

# ---------------------------------------------------------------------------
# IMPORTACIONES DE QTCARTS
# ---------------------------------------------------------------------------
from PySide6.QtCharts import (
    QChart, QChartView, QBarSet, QBarSeries, QBarCategoryAxis, 
    QValueAxis, QPieSeries, QLineSeries
)

# ---------------------------------------------------------------------------
# LOGGING & CONFIG
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(str(Path(sys.executable).parent / "app.log") if getattr(sys, "frozen", False) else "app.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

# Cuando corre como .exe (PyInstaller), __file__ apunta al bundle temporal
# (_MEIPASS). El config.ini siempre vive junto al ejecutable, cuya carpeta
# real es sys.executable cuando está empaquetado.
def _get_base_dir() -> Path:
    """Devuelve la carpeta donde vive el ejecutable (o el script en desarrollo)."""
    if getattr(sys, "frozen", False):
        # Corriendo como .exe generado por PyInstaller
        return Path(sys.executable).parent
    else:
        # Corriendo como script .py normal
        return Path(__file__).parent

_BASE_DIR   = _get_base_dir()
_CONFIG_FILE = _BASE_DIR / "config.ini"

# Valores por defecto para todas las secciones
_DEFAULTS = {
    "database": {
        "backend": "sqlite",
        "path":    str(_BASE_DIR / "gestion_juridica.db"),
    },
    "postgresql": {
        "host": "localhost", "port": "5432",
        "dbname": "gestion_juridica", "user": "juridica_user",
        "password": "", "pool_min": "2", "pool_max": "8",
    },
    "paths": {
        "default_process_path": r"C:\RPA\Inventario",
        "mercurio_html":        str(_BASE_DIR / "Mercurio.html"),
    },
    "scripts": {
        "update_helena_path": str(_BASE_DIR / "Update_Helena_API.exe"),
        "update_rama_path":   str(_BASE_DIR / "Update_Data_Actuaciones.exe"),
    },
    "cache": {"ttl_seconds": "300", "ttl_static": "3600"},
    "logging": {"level": "INFO"},
}

def _load_config() -> configparser.ConfigParser:
    cfg = configparser.ConfigParser()
    dirty = False

    if _CONFIG_FILE.exists():
        cfg.read(_CONFIG_FILE, encoding="utf-8")
        logger.info("Configuración cargada desde %s", _CONFIG_FILE)
    else:
        dirty = True

    # Rellenar claves faltantes con los defaults
    for section, keys in _DEFAULTS.items():
        if section not in cfg:
            cfg[section] = {}
            dirty = True
        for key, value in keys.items():
            if key not in cfg[section]:
                cfg[section][key] = value
                dirty = True

    if dirty:
        with open(_CONFIG_FILE, "w", encoding="utf-8") as f:
            cfg.write(f)
        logger.info("config.ini creado/actualizado en %s", _CONFIG_FILE)

    log_level = cfg.get("logging", "level", fallback="INFO").upper()
    logging.getLogger().setLevel(getattr(logging, log_level, logging.INFO))
    return cfg

_CFG                = _load_config()
DB_BACKEND          = _CFG.get("database", "backend",  fallback="sqlite").lower()
DB_PATH             = _CFG.get("database", "path",     fallback=str(_BASE_DIR / "gestion_juridica.db"))
DEFAULT_PROCESS_PATH = _CFG.get("paths",   "default_process_path", fallback=str(_BASE_DIR))
SCRIPT_HELENA       = _CFG.get("scripts",  "update_helena_path",   fallback=str(_BASE_DIR / "Update_Helena_API.exe"))
SCRIPT_RAMA         = _CFG.get("scripts",  "update_rama_path",     fallback=str(_BASE_DIR / "Update_Data_Actuaciones.exe"))
CACHE_TTL           = int(_CFG.get("cache", "ttl_seconds",  fallback="300"))
CACHE_TTL_STATIC    = int(_CFG.get("cache", "ttl_static",   fallback="3600"))

APP_TITLE = "Control Desidia — Desarrollado por José Milagros Echeverry Sepúlveda - Potenciado por la IA de Gemini"

# ---------------------------------------------------------------------------
# ESTILOS QSS
# ---------------------------------------------------------------------------
STYLESHEET = """
QMainWindow, QWidget#MainBackground { background-color: #f3f4f6; } 
QWidget#DetailWindow { background-color: #f9fafb; } 

QLabel#HeaderTitle { font-size: 16px; font-weight: 800; color: #111827; font-family: "Segoe UI"; letter-spacing: -0.5px; }
QLabel#HeaderSubtitle { font-size: 13px; font-weight: 500; color: #6b7280; font-family: "Segoe UI"; }

QFrame#Card, QGroupBox { background-color: #ffffff; border: 1px solid #e5e7eb; border-radius: 12px; }
QGroupBox { margin-top: 20px; font-weight: normal; }
QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top left; padding: 0 5px; color: #6b7280; font-size: 12px; font-weight: 700; text-transform: uppercase; top: -8px; }

QFrame#FilterGroupFrame { background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; }

QLineEdit#SearchBox, QComboBox { padding: 10px 14px; border: 1px solid #d1d5db; border-radius: 8px; background-color: #ffffff; color: #1f2937; font-size: 13px; }
QLineEdit#SearchBox:focus, QComboBox:focus { border: 2px solid #3b82f6; }

QPushButton#FilterChip { background-color: #e2e8f0; color: #475569; border: 1px solid transparent; border-radius: 14px; padding: 6px 14px; font-size: 12px; font-weight: 600; }
QPushButton#FilterChip:hover { background-color: #cbd5e1; color: #334155; }
QPushButton#FilterChip:checked { background-color: #0ea5e9; color: white; border: 1px solid #0284c7; }

QLabel#HeaderProcess { font-size: 24px; font-weight: 800; color: #111827; font-family: "Segoe UI"; }
QLabel#HeaderDispatch { font-size: 13px; font-weight: 500; color: #6b7280; }
QLabel#HeaderApplicant { font-size: 17px; font-weight: 700; color: #1f2937; }

QLabel#BadgeWarning { background-color: #fee2e2; color: #991b1b; padding: 6px 14px; border-radius: 8px; font-weight: bold; font-size: 12px; }
QLabel#BadgeFirstInstance { background-color: #fef9c3; color: #111827; padding: 6px 14px; border-radius: 8px; font-weight: bold; font-size: 12px; }
QLabel#BadgeSecondInstance { background-color: #bbf7d0; color: #111827; padding: 6px 14px; border-radius: 8px; font-weight: bold; font-size: 12px; }
QLabel#BadgeNoSentence { background-color: #f3f4f6; color: #4b5563; padding: 6px 14px; border-radius: 8px; font-weight: bold; font-size: 12px; }

QTabWidget::pane { border: none; border-top: 1px solid #e5e7eb; background: transparent; }
QTabBar::tab { background: transparent; padding: 12px 18px; margin-right: 4px; color: #6b7280; font-size: 13px; font-weight: 600; border: none; }
QTabBar::tab:selected { color: #2563eb; border-bottom: 3px solid #2563eb; }
QTabBar::tab:hover:!selected { color: #374151; }

QLabel[class="FieldLabel"] { color: #6b7280; font-size: 12px; font-weight: 600; }
QLineEdit[readOnly="true"], QTextEdit[readOnly="true"], QDateEdit[readOnly="true"] { background-color: #f3f4f6; color: #374151; border: 1px solid transparent; font-weight: 600; font-size: 13px; padding: 8px; border-radius: 6px; }
QLineEdit, QTextEdit, QDateEdit, QSpinBox { padding: 8px; border: 1px solid #d1d5db; border-radius: 6px; background-color: white; color: #1f2937; }
QLineEdit:focus, QTextEdit:focus, QDateEdit:focus, QSpinBox:focus { border: 1px solid #3b82f6; }

QLabel#ContextTitle { font-size: 16px; font-weight: 800; color: #111827; }
QLabel#ContextMeta { background-color: #f3f4f6; color: #4b5563; padding: 4px 8px; border-radius: 4px; font-size: 12px; font-weight: 600;}

QPushButton { font-weight: 600; border-radius: 6px; padding: 8px 16px; font-size: 13px; }
QPushButton#BtnPrimary { background-color: #2563eb; color: white; border: none; }
QPushButton#BtnPrimary:hover { background-color: #1d4ed8; }
QPushButton#BtnSecondary { background-color: transparent; color: #374151; border: 1px solid #d1d5db; }
QPushButton#BtnSecondary:hover { background-color: #f3f4f6; color: #111827; }

QPushButton#BtnGuardar { background-color: #10b981; color: white; border: none; padding: 6px 12px; }
QPushButton#BtnGuardar:hover { background-color: #059669; }
QPushButton#BtnLimpiar { background-color: #f59e0b; color: white; border: none; padding: 6px 12px;}
QPushButton#BtnLimpiar:hover { background-color: #d97706; }
QPushButton#BtnDescargar { background-color: #3b82f6; color: white; border: none; font-size: 12px; padding: 6px 12px;}
QPushButton#BtnDescargar:hover { background-color: #2563eb; }
QPushButton#BtnDescargarTodo { background-color: #8b5cf6; color: white; border: none; font-size: 12px; padding: 6px 12px;}
QPushButton#BtnDescargarTodo:hover { background-color: #7c3aed; }
QPushButton#BtnLink { background-color: transparent; border: 1px solid #d1d5db; color: #2563eb; padding: 4px; }
QPushButton#BtnLink:hover { background-color: #eff6ff; border: 1px solid #3b82f6; }
QPushButton#BtnEliminar { background-color: #ef4444; color: white; border: none; padding: 6px 12px;}
QPushButton#BtnEliminar:hover { background-color: #dc2626; }

QTableView, QTableWidget { background-color: white; border: none; font-size: 12px; color: #374151; selection-background-color: rgba(37, 99, 235, 0.15); selection-color: #1d4ed8; outline: 0; border-radius: 6px; }
QHeaderView::section { background-color: #ffffff; padding: 10px; border: none; border-bottom: 2px solid #e5e7eb; font-weight: 700; color: #6b7280; text-transform: uppercase; font-size: 11px; }
QHeaderView::section:hover { background-color: #f3f4f6; } 

QSplitter::handle { background: transparent; }

QFrame#KpiCard { background-color: #ffffff; border: 1px solid #e5e7eb; border-radius: 12px; }
QLabel#KpiValue { font-size: 26px; font-weight: 800; color: #111827; }
QLabel#KpiLabel { font-size: 12px; font-weight: 700; color: #6b7280; text-transform: uppercase; }

/* === FICHA PROCESAL === */
QFrame#AnalyticCard { background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 8px; padding: 5px; }
QLabel#AnalyticTitle { color: #64748b; font-size: 11px; font-weight: bold; text-transform: uppercase; }
QLabel#AnalyticValue { font-size: 16px; font-weight: 800; font-family: "Segoe UI"; }
QFrame#TimelineCard { background-color: #ffffff; border: 1px solid #e2e8f0; border-radius: 6px; padding: 12px; margin-bottom: 8px; margin-top: 4px; }
QFrame#TimelineCard:hover { border: 1px solid #94a3b8; background-color: #f8fafc; }
QLabel#TimelineDate { color: #3b82f6; font-weight: bold; font-size: 12px; }
QLabel#TimelineAct { color: #1e293b; font-weight: 800; font-size: 14px; }
QLabel#TimelineAno { color: #475569; font-size: 12px; margin-top: 4px; }

QLabel#LblCount { color: #6b7280; font-weight: 600; font-size: 12px; }
QLabel#LblActsTitle { color: #6b7280; font-weight: bold; margin-top: 8px; }
QLabel#FilterGroupTitle { font-weight: 700; color: #4b5563; font-size: 13px; }

QMenuBar { background-color: #f3f4f6; color: #111827; }
QMenuBar::item { padding: 8px 14px; }
QMenuBar::item:selected { background-color: #e5e7eb; }
QMenu { background-color: #ffffff; color: #111827; border: 1px solid #e5e7eb; }
QMenu::item { padding: 8px 25px 8px 30px; }
QMenu::item:selected { background-color: #eff6ff; color: #2563eb; }
QMenu::icon { width: 20px; height: 20px; margin-left: 5px; }
"""

DARK_STYLESHEET = """
QMainWindow, QWidget#MainBackground { background-color: #1f2933; }
QWidget#DetailWindow { background-color: #1f2933; }

QLabel#HeaderTitle { font-size: 16px; font-weight: 800; color: #e5e7eb; font-family: "Segoe UI"; letter-spacing: -0.5px; }
QLabel#HeaderSubtitle { font-size: 13px; font-weight: 500; color: #9ca3af; font-family: "Segoe UI"; }

QFrame#Card, QGroupBox { background-color: #273444; border: 1px solid #374151; border-radius: 12px; }
QGroupBox { margin-top: 20px; font-weight: normal; }
QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top left; padding: 0 5px; color: #9ca3af; font-size: 12px; font-weight: 700; text-transform: uppercase; top: -8px; }

QFrame#FilterGroupFrame { background-color: #273444; border: 1px solid #374151; border-radius: 8px; }

QLineEdit#SearchBox, QComboBox { padding: 10px 14px; border: 1px solid #374151; border-radius: 8px; background-color: #273444; color: #e5e7eb; font-size: 13px; }
QLineEdit#SearchBox:focus, QComboBox:focus { border: 2px solid #3b82f6; }

QPushButton#FilterChip { background-color: #374151; color: #d1d5db; border: 1px solid transparent; border-radius: 14px; padding: 6px 14px; font-size: 12px; font-weight: 600; }
QPushButton#FilterChip:hover { background-color: #4b5563; color: #f3f4f6; }
QPushButton#FilterChip:checked { background-color: #0ea5e9; color: white; border: 1px solid #0284c7; }

QLabel#HeaderProcess { font-size: 24px; font-weight: 800; color: #e5e7eb; font-family: "Segoe UI"; }
QLabel#HeaderDispatch { font-size: 13px; font-weight: 500; color: #9ca3af; }
QLabel#HeaderApplicant { font-size: 17px; font-weight: 700; color: #e5e7eb; }

QLabel#BadgeWarning { background-color: #7f1d1d; color: #fca5a5; padding: 6px 14px; border-radius: 8px; font-weight: bold; font-size: 12px; }
QLabel#BadgeFirstInstance { background-color: #78350f; color: #fde68a; padding: 6px 14px; border-radius: 8px; font-weight: bold; font-size: 12px; }
QLabel#BadgeSecondInstance { background-color: #14532d; color: #86efac; padding: 6px 14px; border-radius: 8px; font-weight: bold; font-size: 12px; }
QLabel#BadgeNoSentence { background-color: #374151; color: #d1d5db; padding: 6px 14px; border-radius: 8px; font-weight: bold; font-size: 12px; }

QTabWidget::pane { border: none; border-top: 1px solid #374151; background: transparent; }
QTabBar::tab { background: transparent; padding: 12px 18px; margin-right: 4px; color: #9ca3af; font-size: 13px; font-weight: 600; border: none; }
QTabBar::tab:selected { color: #60a5fa; border-bottom: 3px solid #60a5fa; }
QTabBar::tab:hover:!selected { color: #d1d5db; }

QLabel[class="FieldLabel"] { color: #9ca3af; font-size: 12px; font-weight: 600; }
QLineEdit[readOnly="true"], QTextEdit[readOnly="true"], QDateEdit[readOnly="true"] { background-color: #374151; color: #e5e7eb; border: 1px solid transparent; font-weight: 600; font-size: 13px; padding: 8px; border-radius: 6px; }
QLineEdit, QTextEdit, QDateEdit, QSpinBox { padding: 8px; border: 1px solid #4b5563; border-radius: 6px; background-color: #273444; color: #e5e7eb; }
QLineEdit:focus, QTextEdit:focus, QDateEdit:focus, QSpinBox:focus { border: 1px solid #3b82f6; }

QLabel#ContextTitle { font-size: 16px; font-weight: 800; color: #e5e7eb; }
QLabel#ContextMeta { background-color: #374151; color: #d1d5db; padding: 4px 8px; border-radius: 4px; font-size: 12px; font-weight: 600; }

QPushButton { font-weight: 600; border-radius: 6px; padding: 8px 16px; font-size: 13px; }
QPushButton#BtnPrimary { background-color: #2563eb; color: white; border: none; }
QPushButton#BtnPrimary:hover { background-color: #1d4ed8; }
QPushButton#BtnSecondary { background-color: transparent; color: #d1d5db; border: 1px solid #4b5563; }
QPushButton#BtnSecondary:hover { background-color: #374151; color: #f3f4f6; }

QPushButton#BtnGuardar { background-color: #10b981; color: white; border: none; padding: 6px 12px; }
QPushButton#BtnGuardar:hover { background-color: #059669; }
QPushButton#BtnLimpiar { background-color: #f59e0b; color: white; border: none; padding: 6px 12px; }
QPushButton#BtnLimpiar:hover { background-color: #d97706; }
QPushButton#BtnDescargar { background-color: #3b82f6; color: white; border: none; font-size: 12px; padding: 6px 12px; }
QPushButton#BtnDescargar:hover { background-color: #2563eb; }
QPushButton#BtnDescargarTodo { background-color: #8b5cf6; color: white; border: none; font-size: 12px; padding: 6px 12px; }
QPushButton#BtnDescargarTodo:hover { background-color: #7c3aed; }
QPushButton#BtnLink { background-color: transparent; border: 1px solid #4b5563; color: #60a5fa; padding: 4px; }
QPushButton#BtnLink:hover { background-color: #1e3a5f; border: 1px solid #3b82f6; }
QPushButton#BtnEliminar { background-color: #ef4444; color: white; border: none; padding: 6px 12px; }
QPushButton#BtnEliminar:hover { background-color: #dc2626; }

QTableView, QTableWidget { background-color: #273444; border: none; font-size: 12px; color: #e5e7eb; selection-background-color: rgba(59, 130, 246, 0.25); selection-color: #93c5fd; outline: 0; border-radius: 6px; }
QHeaderView::section { background-color: #1f2933; padding: 10px; border: none; border-bottom: 2px solid #374151; font-weight: 700; color: #9ca3af; text-transform: uppercase; font-size: 11px; }
QHeaderView::section:hover { background-color: #374151; }

QSplitter::handle { background: transparent; }

QFrame#KpiCard { background-color: #273444; border: 1px solid #374151; border-radius: 12px; }
QLabel#KpiValue { font-size: 26px; font-weight: 800; color: #e5e7eb; }
QLabel#KpiLabel { font-size: 12px; font-weight: 700; color: #9ca3af; text-transform: uppercase; }

QFrame#AnalyticCard { background-color: #273444; border: 1px solid #374151; border-radius: 8px; padding: 5px; }
QLabel#AnalyticTitle { color: #9ca3af; font-size: 11px; font-weight: bold; text-transform: uppercase; }
QLabel#AnalyticValue { font-size: 16px; font-weight: 800; font-family: "Segoe UI"; color: #e5e7eb; }
QFrame#TimelineCard { background-color: #273444; border: 1px solid #374151; border-radius: 6px; padding: 12px; margin-bottom: 8px; margin-top: 4px; }
QFrame#TimelineCard:hover { border: 1px solid #4b5563; background-color: #374151; }
QLabel#TimelineDate { color: #60a5fa; font-weight: bold; font-size: 12px; }
QLabel#TimelineAct { color: #e5e7eb; font-weight: 800; font-size: 14px; }
QLabel#TimelineAno { color: #9ca3af; font-size: 12px; margin-top: 4px; }

QScrollBar:vertical { background: #1f2933; width: 8px; border: none; }
QScrollBar:horizontal { background: #1f2933; height: 8px; border: none; }
QScrollBar::handle:vertical, QScrollBar::handle:horizontal { background: #4b5563; border-radius: 4px; }
QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover { background: #6b7280; }
QScrollBar::add-line, QScrollBar::sub-line { background: none; }

QLabel#LblCount { color: #9ca3af; font-weight: 600; font-size: 12px; }
QLabel#LblActsTitle { color: #9ca3af; font-weight: bold; margin-top: 8px; }
QLabel#FilterGroupTitle { font-weight: 700; color: #9ca3af; font-size: 13px; }

QMenuBar { background-color: #1f2933; color: #e5e7eb; border-bottom: 1px solid #374151; }
QMenuBar::item { padding: 8px 14px; }
QMenuBar::item:selected { background-color: #374151; }
QMenu { background-color: #273444; color: #e5e7eb; border: 1px solid #374151; }
QMenu::item { padding: 8px 25px 8px 30px; }
QMenu::item:selected { background-color: #374151; color: #60a5fa; }
QMenu::icon { width: 20px; height: 20px; margin-left: 5px; }

QDialog { background-color: #1f2933; color: #e5e7eb; }
QMessageBox { background-color: #1f2933; color: #e5e7eb; }
QComboBox QAbstractItemView { background-color: #273444; color: #e5e7eb; border: 1px solid #374151; selection-background-color: #374151; }
"""

# ---------------------------------------------------------------------------
# TEMA: TOGGLE Y FUNCIÓN CENTRALIZADA
# ---------------------------------------------------------------------------

def apply_theme(is_dark: bool):
    """Aplica el tema claro u oscuro a toda la aplicación sin reiniciar."""
    app = QApplication.instance()
    if app is None:
        return
    if is_dark:
        app.setStyleSheet(DARK_STYLESHEET)
    else:
        app.setStyleSheet(STYLESHEET)
    settings = QSettings("AlcaldiaMedellin", "GestionJuridica")
    settings.setValue("dark_mode", is_dark)


class ThemeToggle(QWidget):
    """Toggle slider moderno para alternar entre modo claro y oscuro."""
    toggled = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(52, 28)
        self.setCursor(Qt.PointingHandCursor)
        self._is_dark = False
        self._thumb_x = 3.0
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(12)
        self._anim_timer.timeout.connect(self._animate)

    def is_dark(self):
        return self._is_dark

    def set_dark(self, value: bool, emit: bool = True):
        self._is_dark = value
        self._anim_timer.start()
        if emit:
            self.toggled.emit(value)
        self.update()

    def _animate(self):
        target = 25.0 if self._is_dark else 3.0
        diff = target - self._thumb_x
        if abs(diff) < 0.5:
            self._thumb_x = target
            self._anim_timer.stop()
        else:
            self._thumb_x += diff * 0.25
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        track_color = QColor("#3b82f6") if self._is_dark else QColor("#d1d5db")
        painter.setBrush(QBrush(track_color))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(0, 4, 52, 20, 10, 10)
        painter.setPen(QColor("white") if self._is_dark else QColor("#9ca3af"))
        font = QFont("Segoe UI", 8)
        painter.setFont(font)
        if self._is_dark:
            painter.drawText(4, 4, 20, 20, Qt.AlignCenter, "🌙")
        else:
            painter.drawText(28, 4, 20, 20, Qt.AlignCenter, "☀")
        painter.setBrush(QBrush(QColor("white")))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(int(self._thumb_x), 5, 22, 18)
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.set_dark(not self._is_dark)

# ---------------------------------------------------------------------------
# UTILIDADES & HELPERS
# ---------------------------------------------------------------------------
def determinar_instancia_por_radicado(radicacion: str) -> str:
    rad = str(radicacion or "").strip()
    if not rad: return "Sin Sentencia"
    if rad.endswith("00"): return "1ra Instancia"
    if len(rad) >= 2 and rad[-2:].isdigit() and int(rad[-2:]) > 0: return "2da Instancia"
    return "Sin Sentencia"

def clasificar_tipo_proceso(numero_proceso: str, tipo_proceso: str) -> str:
    np = str(numero_proceso or "").strip().lower()
    tp = str(tipo_proceso or "").strip().lower()
    if "tutela" in tp: return "Tutela"
    if np.startswith("m") or "concilia" in tp: return "MASC"
    if np.isdigit(): return "Demandas"
    return "Demandas"

def aplicar_semaforo_fila(estado: dict) -> QBrush:
    p = estado.get("primera", False)
    s = estado.get("segunda", False)
    if p and s: return QBrush(QColor("#bbf7d0")) 
    elif s: return QBrush(QColor("#dcfce7")) 
    elif p: return QBrush(QColor("#fef9c3")) 
    return None

def crear_badge_sentencia(estado: dict) -> QLabel:
    lbl = QLabel()
    lbl.setAlignment(Qt.AlignCenter)
    p = estado.get("primera", False)
    s = estado.get("segunda", False)
    
    if p and s: 
        texto = "1ra y 2da Inst"; color_bg = "#166534"; color_fg = "white"
    elif s: 
        texto = "2da Instancia"; color_bg = "#bbf7d0"; color_fg = "#111827" 
    elif p: 
        texto = "✓ 1ra Instancia"; color_bg = "#fef9c3"; color_fg = "#111827" 
    else: 
        texto = "Sin sentencia"; color_bg = "#f3f4f6"; color_fg = "#4b5563"
        
    lbl.setText(texto)
    lbl.setStyleSheet(f"QLabel {{ background-color: {color_bg}; color: {color_fg}; border-radius: 6px; padding: 2px 8px; font-weight: 700; font-size: 11px; font-family: 'Segoe UI', sans-serif; }}")
    lbl.setAttribute(Qt.WA_TranslucentBackground)
    return lbl

_PIXMAP_CACHE = {}

def obtener_pixmap_badge(estado: dict) -> QPixmap:
    key = (estado.get("primera", False), estado.get("segunda", False))
    if key in _PIXMAP_CACHE: return _PIXMAP_CACHE[key]
    lbl = crear_badge_sentencia(estado)
    lbl.adjustSize(); lbl.ensurePolished()
    pixmap = lbl.grab()
    _PIXMAP_CACHE[key] = pixmap
    return pixmap

class BadgeSentenciaDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        super().paint(painter, option, index)
        estado = index.data(Qt.UserRole + 1)
        if not isinstance(estado, dict): return
        pixmap = obtener_pixmap_badge(estado)
        x = option.rect.x() + 8
        y = option.rect.y() + (option.rect.height() - pixmap.height()) // 2
        painter.drawPixmap(x, y, pixmap)
        
    def sizeHint(self, option, index):
        estado = index.data(Qt.UserRole + 1)
        if isinstance(estado, dict):
            pixmap = obtener_pixmap_badge(estado)
            return QSize(pixmap.width() + 16, pixmap.height() + 8)
        return super().sizeHint(option, index)

class DoubleClickableLineEdit(QLineEdit):
    doubleClicked = Signal()
    def mouseDoubleClickEvent(self, event):
        self.doubleClicked.emit()
        super().mouseDoubleClickEvent(event)

class NullableDateEdit(QWidget):
    """
    Reemplaza QDateEdit para campos opcionales.
    Internamente usa un QLineEdit (texto DD/MM/YYYY) + botón calendario.
    La fecha vacía se representa como None / cadena vacía — nunca como 1900-01-01,
    por lo que jamás dispara QLineEdit::setSelection con posición inválida.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)

        self._line = QLineEdit()
        self._line.setPlaceholderText("DD/MM/YYYY")
        self._line.setFixedWidth(95)
        self._line.textEdited.connect(self._normalizar)

        self._btn = QPushButton("📅")
        self._btn.setFixedSize(26, 26)
        self._btn.setToolTip("Seleccionar fecha")
        self._btn.clicked.connect(self._abrir_calendario)

        lay.addWidget(self._line)
        lay.addWidget(self._btn)

    # ── API pública compatible con el código existente ──────────────────────
    def date(self) -> "QDate | None":
        """Devuelve QDate si hay texto válido, o QDate(1900,1,1) si está vacío."""
        txt = self._line.text().strip()
        if not txt:
            return QDate(1900, 1, 1)
        for fmt in ["%d/%m/%Y", "%Y-%m-%d", "%d/%m/%y"]:
            try:
                d = datetime.strptime(txt[:10], fmt).date()
                return QDate(d.year, d.month, d.day)
            except ValueError:
                continue
        return QDate(1900, 1, 1)

    def setDate(self, qdate: QDate) -> None:
        """Establece la fecha. QDate(1900,1,1) se trata como vacío."""
        if qdate is None or qdate == QDate(1900, 1, 1):
            self._line.setText("")
        else:
            self._line.setText(f"{qdate.day():02d}/{qdate.month():02d}/{qdate.year():04d}")

    def clear(self) -> None:
        self._line.setText("")

    def blockSignals(self, block: bool) -> None:  # type: ignore[override]
        super().blockSignals(block)
        self._line.blockSignals(block)

    # ── Internos ─────────────────────────────────────────────────────────────
    def _normalizar(self, text: str) -> None:
        """Sustituye guiones y puntos por barras mientras el usuario escribe."""
        norm = text.replace("-", "/").replace(".", "/")
        if norm != text:
            pos = self._line.cursorPosition()
            self._line.setText(norm)
            self._line.setCursorPosition(pos)

    def _abrir_calendario(self) -> None:
        from PySide6.QtWidgets import QCalendarWidget, QDialog
        dlg = QDialog(self)
        dlg.setWindowTitle("Seleccionar fecha")
        dlg.setWindowFlags(Qt.Popup)
        vlay = QVBoxLayout(dlg)
        cal = QCalendarWidget(dlg)
        cal.setGridVisible(True)
        qd = self.date()
        if qd and qd != QDate(1900, 1, 1):
            cal.setSelectedDate(qd)
        vlay.addWidget(cal)
        cal.activated.connect(lambda d: (
            self.setDate(d),
            dlg.accept()
        ))
        dlg.exec()


# Alias de compatibilidad — código antiguo que instancie DateEditManual
# seguirá funcionando sin cambios
DateEditManual = NullableDateEdit

class BusinessCalendar:
    def __init__(self, holidays: list):
        self.holidays = set(holidays)
    def add_business_days(self, start_date, days_to_add: int):
        if not start_date: return None
        current_date = start_date.date() if isinstance(start_date, datetime) else start_date
        added = 0; target = int(days_to_add)
        while added < target:
            current_date += timedelta(days=1)
            if current_date.weekday() >= 5 or current_date in self.holidays: continue
            added += 1
        return current_date

# ---------------------------------------------------------------------------
# MOTOR HEURÍSTICO (ANALÍTICA PROCESAL)
# ---------------------------------------------------------------------------
class LegalAnalyticsEngine:
    stage_dictionary = {
        'admision': {'weight': 1.0, 'words': ['admisorio','admite','inadmite','reparto']},
        'notificacion': {'weight': 1.0, 'words': ['notificación','estado','aviso','traslado']},
        'contestacion': {'weight': 1.5, 'words': ['contestación','contesta','excepciones']},
        'audiencia_inicial': {'weight': 1.5, 'words': ['audiencia inicial','fijación del litigio']},
        'pruebas': {'weight': 1.2, 'words': ['pruebas','testimonio','peritaje','decreta']},
        'alegatos': {'weight': 1.8, 'words': ['alegatos','conclusión','juzgamiento']},
        'sentencia': {'weight': 2.0, 'words': ['sentencia','fallo','decide']},
        'apelacion': {'weight': 1.5, 'words': ['apelación','recurso','alzada','concede']},
        'requerimiento': {'weight': 1.0, 'words': ['requerir','requiere']}
    }

    process_graph = {
        'admision': ['notificacion','contestacion'],
        'notificacion': ['contestacion'],
        'contestacion': ['audiencia_inicial'],
        'audiencia_inicial': ['pruebas','sentencia_anticipada'],
        'pruebas': ['alegatos'],
        'alegatos': ['sentencia'],
        'sentencia': ['apelacion','ejecutoria'],
        'apelacion': ['sentencia_segunda_instancia'],
        'requerimiento': ['respuesta_requerimiento']
    }

    @classmethod
    def infer_stage(cls, actuaciones):
        if not actuaciones:
            return "Etapa Desconocida", "Sin Datos"
        
        for act in actuaciones:
            texto_act = str(act[3] or "").lower()
            texto_ano = str(act[4] or "").lower()
            
            scores = defaultdict(float)
            for stage, rules in cls.stage_dictionary.items():
                for word in rules['words']:
                    if word in texto_act: scores[stage] += rules['weight'] * 2
                    if word in texto_ano: scores[stage] += rules['weight'] * 1
            
            if scores:
                etapa_actual = max(scores, key=scores.get)
                proximas = cls.process_graph.get(etapa_actual, ['Indeterminada'])
                proxima = proximas[0] if proximas else "Indeterminada"
                return etapa_actual.replace('_', ' ').title(), proxima.replace('_', ' ').title()
        
        return "Etapa Inicial", "Notificación / Avance"

    @classmethod
    def calcular_semaforo(cls, actuaciones):
        if not actuaciones: return "#9ca3af", "Sin actuaciones registradas" 
        
        ultima_act = actuaciones[0]
        fecha_act = ultima_act[2]
        fecha_fin = ultima_act[6]
        today = date.today()
        
        def to_date(val):
            if isinstance(val, datetime): return val.date()
            if isinstance(val, date): return val
            if isinstance(val, str):
                try:
                    if "-" in val: return datetime.strptime(val[:10], "%Y-%m-%d").date()
                    if "/" in val: return datetime.strptime(val[:10], "%d/%m/%Y").date()
                except: pass
            return None

        d_fin = to_date(fecha_fin)
        if d_fin:
            if d_fin < today: return "#ef4444", f"Vencido el {d_fin.strftime('%d/%m/%Y')}" 
            elif (d_fin - today).days <= 3: return "#f59e0b", f"Vence el {d_fin.strftime('%d/%m/%Y')}" 
            else: return "#10b981", f"En término hasta {d_fin.strftime('%d/%m/%Y')}" 
            
        d_act = to_date(fecha_act)
        if d_act:
            dias_inactivo = (today - d_act).days
            if dias_inactivo > 60: return "#ef4444", f"Inactivo hace {dias_inactivo} días" 
            elif dias_inactivo > 30: return "#f59e0b", f"Inactivo hace {dias_inactivo} días" 
            else: return "#10b981", f"Movimiento reciente ({dias_inactivo} días)" 
            
        return "#9ca3af", "Fechas no válidas"

class TimelineIndicator(QWidget):
    def __init__(self, is_first=False, is_last=False):
        super().__init__()
        self.setFixedWidth(24)
        self.is_first = is_first
        self.is_last = is_last
        
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor("#e2e8f0"), 2); painter.setPen(pen)
        
        w = self.width(); h = self.height(); x_center = w // 2
        y_start = h // 2 if self.is_first else 0
        y_end = h // 2 if self.is_last else h
        painter.drawLine(x_center, y_start, x_center, y_end)
        
        painter.setBrush(QBrush(QColor("#3b82f6"))); painter.setPen(Qt.NoPen)
        radio = 5
        painter.drawEllipse(x_center - radio, (h // 2) - radio, radio * 2, radio * 2)

# ---------------------------------------------------------------------------
# MODELOS DE TABLA
# ---------------------------------------------------------------------------
class TableModel(QAbstractTableModel):
    def __init__(self, data: list, headers: list):
        super().__init__()
        self._data = data; self._headers = headers
    def rowCount(self, p=QModelIndex()) -> int: return len(self._data)
    def columnCount(self, p=QModelIndex()) -> int: return len(self._headers)
    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid(): return None
        val = self._data[index.row()][index.column()]
        if role == Qt.DisplayRole:
            if isinstance(val, (datetime, QDate, date)): return val.strftime("%d/%m/%Y")
            return str(val) if val is not None else ""
        elif role == Qt.UserRole:
            if isinstance(val, (datetime, QDate, date)): return val.strftime("%Y%m%d%H%M%S")
            if isinstance(val, str) and len(val) >= 10:
                if val[2] == "/" and val[5] == "/": return val[6:10] + val[3:5] + val[0:2]
                if val[4] == "-" and val[7] == "-": return val[:10].replace("-", "")
            return str(val) if val is not None else ""
        return None
    def headerData(self, section: int, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal: return self._headers[section]
        return None
    def get_row_data(self, row: int) -> list: return self._data[row]

class AnalisisSentenciasTableModel(TableModel):
    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid(): return None
        row_data = self._data[index.row()]
        
        if role == Qt.BackgroundRole:
            res_fallo = str(row_data[5]).strip().upper() if row_data[5] else ""
            obligado = str(row_data[7]).strip().upper() if row_data[7] else ""
            costas = str(row_data[8]).strip().upper() if row_data[8] else ""
            
            if res_fallo == "DESFAVORABLE":
                return QBrush(QColor("#fee2e2")) 
            elif res_fallo == "FAVORABLE" and costas == "SI":
                return QBrush(QColor("#fef9c3"))
            elif res_fallo == "FAVORABLE" and obligado == "NINGUNO":
                return QBrush(QColor("#dcfce7"))
                
        return super().data(index, role)

class SentenciasDetalleTableModel(TableModel):
    """
    Modelo para la pestaña Sentencias dentro de DetalleProcesoWindow.
    Columnas esperadas (índices):
      0 Número Proceso | 1 Radicado Instancia | 2 Fecha | 3 Instancia
      4 Actuación      | 5 Resultado Fallo     | 6 Obligación | 7 Obligado
      8 Costas         | 9 Valor Costas        | 10 Acción

    Semáforo de colores:
      - Favorable sin costas          → verde suave  (#dcfce7)
      - Favorable CON costas (SI/S)   → amarillo      (#fef9c3)
      - Desfavorable                  → rojo suave    (#fee2e2)
      - Sin datos / en curso          → neutro (sin color)

    Tooltip en cada fila explica el color aplicado.
    """
    # Columnas que contienen los campos de decisión
    _COL_RESULTADO = 5   # Resultado_Fallo
    _COL_COSTAS    = 8   # Costas
    _COL_INSTANCIA = 3   # Instancia

    _COLOR_FAVORABLE_PURO  = QColor("#dcfce7")   # verde — favorable, sin costas
    _COLOR_FAVORABLE_COSTAS = QColor("#fef9c3")  # amarillo — favorable con costas
    _COLOR_DESFAVORABLE     = QColor("#fee2e2")  # rojo — desfavorable
    _COLOR_PRIMERA_INST     = QColor("#eff6ff")  # azul pálido — sin fallo pero 1ra inst.
    _COLOR_SEGUNDA_INST     = QColor("#f0fdf4")  # verde pálido — sin fallo pero 2da inst.

    def _clasificar(self, row_data: list):
        """Devuelve (brush, tooltip_text) según los valores del fallo."""
        resultado = str(row_data[self._COL_RESULTADO] or "").strip().upper()
        costas    = str(row_data[self._COL_COSTAS]    or "").strip().upper()
        instancia = str(row_data[self._COL_INSTANCIA] or "").strip().lower()

        tiene_costas = costas not in ("", "-", "NINGUNA", "NO", "N")

        if resultado == "FAVORABLE":
            if tiene_costas:
                return (
                    QBrush(self._COLOR_FAVORABLE_COSTAS),
                    "⚖️ Fallo FAVORABLE — pero con costas en contra"
                )
            return (
                QBrush(self._COLOR_FAVORABLE_PURO),
                "✅ Fallo FAVORABLE — sin costas"
            )
        if resultado == "DESFAVORABLE":
            return (
                QBrush(self._COLOR_DESFAVORABLE),
                "❌ Fallo DESFAVORABLE"
            )
        # Sin fallo registrado — colorear sutilmente por instancia
        if "segunda" in instancia or "2da" in instancia:
            return (QBrush(self._COLOR_SEGUNDA_INST), "⏳ Segunda instancia — sin resultado registrado")
        if "primera" in instancia or "1ra" in instancia:
            return (QBrush(self._COLOR_PRIMERA_INST), "⏳ Primera instancia — sin resultado registrado")
        return (None, "")

    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        row_data = self._data[index.row()]

        if role == Qt.BackgroundRole:
            brush, _ = self._clasificar(row_data)
            return brush

        if role == Qt.ToolTipRole:
            _, tip = self._clasificar(row_data)
            return tip if tip else None

        if role == Qt.FontRole:
            resultado = str(row_data[self._COL_RESULTADO] or "").strip().upper()
            if resultado in ("FAVORABLE", "DESFAVORABLE"):
                f = QFont()
                f.setBold(True)
                return f

        return super().data(index, role)

class SentenciasListTableModel(TableModel):
    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid(): return None
        if role == Qt.BackgroundRole:
            instancia = str(self._data[index.row()][1]).strip().lower()
            if "primera" in instancia or "1ra" in instancia: return QBrush(QColor("#fef9c3"))
            elif "segunda" in instancia or "2da" in instancia: return QBrush(QColor("#bbf7d0"))
        if role == Qt.ToolTipRole:
            instancia = str(self._data[index.row()][1]).strip().lower()
            if "primera" in instancia or "1ra" in instancia: return "Primera Instancia"
            elif "segunda" in instancia or "2da" in instancia: return "Segunda Instancia"
        return super().data(index, role)

class NovedadesTableModel(TableModel):
    def __init__(self, data: list, headers: list):
        super().__init__(data, headers)
        self.today = date.today()
    def _get_parsed_date(self, val):
        if not val: return None
        try:
            if isinstance(val, datetime): return val.date()
            elif isinstance(val, date): return val
            elif isinstance(val, QDate): return datetime(val.year(), val.month(), val.day()).date()
            elif isinstance(val, str): 
                if "-" in val: return datetime.strptime(val[:10], "%Y-%m-%d").date()
                elif "/" in val: return datetime.strptime(val[:10], "%d/%m/%Y").date()
        except Exception: pass
        return None
    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid(): return None
        row_data = self._data[index.row()]
        if role == Qt.BackgroundRole:
            f_limite = self._get_parsed_date(row_data[4])
            f_enviado = row_data[5]
            if f_enviado is not None and str(f_enviado).strip() != "": return QBrush(QColor("#C6EFCE")) 
            if f_limite is not None:
                if f_limite < self.today: return QBrush(QColor("#FFC7CE")) 
                else: return QBrush(QColor("#FFEB9C")) 
        if role == Qt.ToolTipRole:
            f_limite = self._get_parsed_date(row_data[4])
            f_enviado = row_data[5]
            if f_enviado is not None and str(f_enviado).strip() != "": return "Estado: Enviado"
            if f_limite is not None:
                if f_limite < self.today: return "Estado: Vencido"
                else: return "Estado: Pendiente"
            return "Estado: Desconocido"
        return super().data(index, role)

class DiaHabilTableModel(TableModel):
    _DIAS = {1: "Lunes", 2: "Martes", 3: "Miércoles", 4: "Jueves", 5: "Viernes", 6: "Sábado", 7: "Domingo"}
    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid(): return None
        row_data = self._data[index.row()]
        es_laboral = bool(row_data[4])
        if role == Qt.BackgroundRole:
            if not es_laboral: return QBrush(QColor("#f3f4f6")) 
            return QBrush(QColor("#dcfce7")) 
        if role == Qt.DisplayRole:
            col = index.column()
            if col == 1: return self._DIAS.get(row_data[1], "")
            if col in [2, 4]: return "✅" if row_data[col] else "❌"
        return super().data(index, role)

class MainProcessTableModel(TableModel):
    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid(): return None
        if role == Qt.BackgroundRole:
            row_data = self._data[index.row()]
            estado_dict = row_data[9] if len(row_data) > 9 else {}
            if isinstance(estado_dict, dict):
                color_brush = aplicar_semaforo_fila(estado_dict)
                if color_brush: return color_brush
        if role == Qt.UserRole + 1 and index.column() == 10:
            row_data = self._data[index.row()]
            return row_data[9] if len(row_data) > 9 else {}
        return super().data(index, role)

class ApoderadoTableModel(TableModel):
    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid(): return None
        if role == Qt.BackgroundRole:
            estado = str(self._data[index.row()][3]).strip().lower()
            return QBrush(QColor("#d4efdf")) if estado == "activo" else QBrush(QColor("#fadbd8"))
        return super().data(index, role)

class ActuacionesTableModel(TableModel):
    def __init__(self, data: list, headers: list, date_col_idx: int):
        super().__init__(data, headers)
        self.date_col_idx = date_col_idx
        self.today = date.today()
        self._parsed_dates = [self._get_parsed_date(row[date_col_idx]) if row else None for row in data]
        # Pre-calcular grupos y recencia una sola vez
        self._group_index = self._calcular_grupos()
        self._fecha_mas_reciente = self._calcular_fecha_mas_reciente()

    def _calcular_grupos(self):
        """
        Recorre los datos una vez y asigna a cada fila:
          - group_id  : índice incremental del grupo (0, 1, 2…)
          - es_lider  : True si es la primera fila del grupo
          - conteo    : cuántas filas consecutivas comparten el mismo proceso
        """
        grupos = []
        i = 0
        group_id = 0
        while i < len(self._data):
            proceso_actual = self._data[i][0]
            j = i
            while j < len(self._data) and self._data[j][0] == proceso_actual:
                j += 1
            conteo = j - i
            for k in range(i, j):
                grupos.append({
                    "group_id": group_id,
                    "es_lider": (k == i),
                    "conteo":   conteo,
                })
            group_id += 1
            i = j
        return grupos

    def _calcular_fecha_mas_reciente(self):
        """Devuelve la fecha más reciente presente en el listado (puede ser futura o pasada)."""
        fechas_validas = [d for d in self._parsed_dates if d is not None]
        return max(fechas_validas) if fechas_validas else None

    def _get_parsed_date(self, val):
        if not val: return None
        try:
            if isinstance(val, datetime): return val.date()
            elif isinstance(val, date): return val
            elif isinstance(val, QDate): return datetime(val.year(), val.month(), val.day()).date()
            elif isinstance(val, str):
                if "-" in val: return datetime.strptime(val[:10], "%Y-%m-%d").date()
                elif "/" in val: return datetime.strptime(val[:10], "%d/%m/%Y").date()
        except Exception: pass
        return None

    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid(): return None

        row  = index.row()
        col  = index.column()
        info = self._group_index[row]
        d    = self._parsed_dates[row]
        es_reciente = (d is not None and self._fecha_mas_reciente is not None
                       and d == self._fecha_mas_reciente)

        # ── 1. COLOR DE FONDO: agrupación visual por proceso ───────────────
        #    Sin fondos rojos — el color de agrupación siempre prevalece.
        if role == Qt.BackgroundRole:
            if info["conteo"] > 1:
                # Grupos con múltiples actuaciones: azul/gris alternado
                if info["group_id"] % 2 == 0: return QBrush(QColor("#f0f4ff"))
                else:                          return QBrush(QColor("#f9fafb"))
            # Grupo de una sola fila: fondo blanco limpio (sin color)
            return QBrush(QColor("#ffffff"))

        # ── 2. FUENTE ──────────────────────────────────────────────────────
        if role == Qt.FontRole:
            font = QFont()
            # Negrita en líder de grupo con varias filas (col 0)
            if col == 0 and info["conteo"] > 1 and info["es_lider"]:
                font.setBold(True)
                return font
            # Negrita en la columna de fecha para las actuaciones más recientes
            if col == self.date_col_idx and es_reciente:
                font.setBold(True)
                return font

        # ── 3. COLOR DE TEXTO ──────────────────────────────────────────────
        if role == Qt.ForegroundRole:
            # Fecha más reciente en azul para resaltarla sin usar fondo
            if col == self.date_col_idx and es_reciente:
                return QBrush(QColor("#2563eb"))   # azul — indica "más reciente"
            # Proceso: atenuar continuaciones, resaltar líderes
            if col == 0 and info["conteo"] > 1:
                if info["es_lider"]: return QBrush(QColor("#111827"))
                else:                return QBrush(QColor("#9ca3af"))

        # ── 4. TEXTO: prefijo "↳" en continuaciones / "●" en recientes ────
        if role == Qt.DisplayRole and col == 0:
            proceso_txt = self._data[row][0]
            if info["conteo"] > 1 and not info["es_lider"]:
                # Continuación de un grupo → indentación con flecha
                prefix = "● ↳" if es_reciente else "  ↳"
                return f"{prefix}  {proceso_txt}"
            elif es_reciente:
                # Fila reciente y líder (o única) → punto indicador discreto
                return f"● {proceso_txt}"

        # ── 5. TOOLTIP ─────────────────────────────────────────────────────
        if role == Qt.ToolTipRole:
            partes = []
            if col == 0 and info["conteo"] > 1:
                pos = "1ª actuación" if info["es_lider"] else "continuación"
                partes.append(f"Proceso con {info['conteo']} actuaciones consecutivas ({pos})")
            if es_reciente:
                partes.append("⬤ Actuación más reciente del listado")
            if partes:
                return "\n".join(partes)

        return super().data(index, role)

class ProcessFilterProxyModel(QSortFilterProxyModel):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._filter_estado = ""; self._filter_tipo = ""; self._filter_sentencia = ""; self._text_filter = ""
    def set_filters(self, text, estado, tipo, sentencia):
        self._text_filter = text; self._filter_estado = estado; self._filter_tipo = tipo; self._filter_sentencia = sentencia
        self.invalidate() 
    def filterAcceptsRow(self, source_row, source_parent):
        model = self.sourceModel()
        row = model._data[source_row]
        radicado = str(row[0] or "").strip().upper()
        estado = str(row[4] or "").strip().lower()
        sentencia = str(row[7] or "") if len(row) > 7 else ""
        tipo_clasificado = str(row[8] or "") if len(row) > 8 else ""

        if self._text_filter:
            if not any(self._text_filter.lower() in str(cell).lower() for cell in row if cell is not None): return False
        if self._filter_estado == "Activos" and "gesti" not in estado: return False
        if self._filter_estado == "Finalizados" and "gesti" in estado: return False
        if self._filter_tipo:
            if self._filter_tipo == "Tutela" and tipo_clasificado != "Tutela": return False
            if self._filter_tipo == "MASC" and tipo_clasificado != "MASC": return False
            if self._filter_tipo == "Demandas" and tipo_clasificado != "Demandas": return False
        if self._filter_sentencia == "1ra Instancia" and sentencia != "1ra Instancia": return False
        if self._filter_sentencia == "2da Instancia" and sentencia != "2da Instancia": return False
        if self._filter_sentencia == "Sin Sentencia" and sentencia != "Sin Sentencia": return False
        return True

class VencimientosModel(TableModel):
    def data(self, index: QModelIndex, role=Qt.DisplayRole):
        if not index.isValid(): return None
        row_data = self._data[index.row()]
        try: dias = int(row_data[8]) if row_data[8] is not None else 999; enviado = row_data[6]
        except: dias = 999; enviado = None

        if role == Qt.BackgroundRole:
            if enviado: return None
            if dias < 0: return QBrush(QColor("#fee2e2"))
            if 0 <= dias <= 10: return QBrush(QColor("#fef9c3"))
            return QBrush(QColor("#dcfce7"))
        return super().data(index, role)

# ---------------------------------------------------------------------------
# HILO DE CARGA ASÍNCRONA
# ---------------------------------------------------------------------------
try:
    import psycopg2
    import psycopg2.pool
    _PG_AVAILABLE = True
except ImportError:
    _PG_AVAILABLE = False

try:
    import pyodbc
    _ACCESS_AVAILABLE = True
except ImportError:
    _ACCESS_AVAILABLE = False

import requests

from PySide6.QtCore import (
    Qt, QAbstractTableModel, QModelIndex, QSortFilterProxyModel,
    QTimer, QDate, Signal, QThread, QObject, QSize, QUrl, QDateTime, QTime, QSettings
)
from PySide6.QtGui import (
    QPixmap, QFont, QColor, QCursor, QBrush, QAction, QPainter, QPen, QDesktopServices
)
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QLabel, QTableView, QHeaderView,
    QLineEdit, QSplitter, QFrame, QMessageBox, QAbstractItemView,
    QTabWidget, QGroupBox, QFormLayout, QPushButton, QGridLayout,
    QSizePolicy, QTextEdit, QDialog, QDateEdit, QSpinBox,
    QProgressDialog, QFileDialog, QGraphicsDropShadowEffect,
    QComboBox, QTableWidget, QTableWidgetItem, QStyledItemDelegate,
    QScrollArea, QStyle, QMenu
)
from PySide6.QtCharts import (
    QChart, QChartView, QBarSet, QBarSeries, QBarCategoryAxis,
    QValueAxis, QPieSeries, QLineSeries
)



APP_TITLE = "Control Desidia — Alcaldía de Medellín"

# ---------------------------------------------------------------------------
# CACHÉ CON TTL
# ---------------------------------------------------------------------------
class TTLCache:
    """Caché simple con expiración por tiempo (thread-safe para lectura)."""

    def __init__(self):
        self._store: Dict[str, Tuple[Any, float]] = {}

    def get(self, key: str, ttl: int = CACHE_TTL) -> Optional[Any]:
        entry = self._store.get(key)
        if entry is None:
            return None
        value, ts = entry
        if time.monotonic() - ts > ttl:
            del self._store[key]
            return None
        return value

    def set(self, key: str, value: Any) -> None:
        self._store[key] = (value, time.monotonic())

    def invalidate(self, key: str) -> None:
        self._store.pop(key, None)

    def clear(self) -> None:
        self._store.clear()


# ---------------------------------------------------------------------------
# BACKEND DE BASE DE DATOS — INTERFAZ ABSTRACTA
# ---------------------------------------------------------------------------
class DatabaseBackend:
    """Interfaz común para Access y PostgreSQL."""

    def execute(self, sql: str, params: tuple = ()) -> List:
        raise NotImplementedError

    def execute_write(self, sql: str, params: tuple = ()) -> int:
        raise NotImplementedError

    def executemany_write(self, sql: str, params_list: List[tuple]) -> None:
        raise NotImplementedError

    def close(self) -> None:
        pass


class AccessBackend(DatabaseBackend):
    """Backend para Microsoft Access vía pyodbc con reconexión automática."""

    def __init__(self, db_path: str):
        if not _ACCESS_AVAILABLE:
            raise RuntimeError("pyodbc no está instalado. Instale con: pip install pyodbc")
        self._conn_str = (
            r"DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};"
            f"DBQ={db_path};"
        )
        self._conn = None

    def _get_connection(self):
        try:
            if self._conn:
                # Ping ligero para verificar conexión viva
                self._conn.cursor().execute("SELECT 1 FROM MSysObjects WHERE 1=0")
                return self._conn
        except Exception:
            self._conn = None
        self._conn = pyodbc.connect(self._conn_str, timeout=10)
        return self._conn

    @contextmanager
    def _connection(self):
        conn = self._get_connection()
        try:
            yield conn
        except Exception:
            if conn:
                try:
                    conn.rollback()
                except Exception:
                    pass
            self._conn = None
            raise

    def execute(self, sql: str, params: tuple = ()) -> List:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, params) if params else cursor.execute(sql)
            return [list(row) for row in cursor.fetchall()]

    def execute_write(self, sql: str, params: tuple = ()) -> int:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, params)
            conn.commit()
            return cursor.rowcount

    def executemany_write(self, sql: str, params_list: List[tuple]) -> None:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.executemany(sql, params_list)
            conn.commit()

    def close(self) -> None:
        if self._conn:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None


class PostgreSQLBackend(DatabaseBackend):
    """
    Backend para PostgreSQL con pool de conexiones (psycopg2.pool.ThreadedConnectionPool).

    Ventajas sobre Access:
    - Concurrencia real: múltiples hilos pueden leer simultáneamente.
    - Pool de conexiones: reutiliza conexiones en lugar de abrir una por consulta.
    - Índices avanzados (B-tree, GIN, BRIN) para aceleraciones de 10x-100x en tablas grandes.
    - EXPLAIN ANALYZE disponible para perfilado de queries.
    - Vistas materializadas para reemplazar Vista_Sentencias_Clasificadas y Vista_Archivo.
    - Soporte nativo de JSON, arrays y full-text search.
    """

    def __init__(self, host: str, port: int, dbname: str, user: str,
                 password: str, pool_min: int = 2, pool_max: int = 8):
        if not _PG_AVAILABLE:
            raise RuntimeError(
                "psycopg2 no está instalado. Instale con: pip install psycopg2-binary"
            )
        self._pool = psycopg2.pool.ThreadedConnectionPool(
            minconn=pool_min,
            maxconn=pool_max,
            host=host,
            port=port,
            dbname=dbname,
            user=user,
            password=password,
            connect_timeout=10,
            options="-c statement_timeout=30000",  # 30 s máximo por query
        )
        logger.info("Pool PostgreSQL inicializado (%d-%d conexiones)", pool_min, pool_max)

    @contextmanager
    def _connection(self):
        conn = self._pool.getconn()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            self._pool.putconn(conn)

    def execute(self, sql: str, params: tuple = ()) -> List:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, params or None)
            return [list(row) for row in cursor.fetchall()]

    def execute_write(self, sql: str, params: tuple = ()) -> int:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, params or None)
            return cursor.rowcount

    def executemany_write(self, sql: str, params_list: List[tuple]) -> None:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.executemany(sql, params_list)

    def close(self) -> None:
        if self._pool:
            self._pool.closeall()


class SQLiteBackend(DatabaseBackend):
    """
    Backend SQLite con WAL mode. Reemplaza AccessBackend cuando
    config.ini tiene [database] backend = sqlite.
    Thread-safe: usa check_same_thread=False y busy_timeout=30 s vía PRAGMA.
    """

    def __init__(self, db_path: str):
        import sqlite3 as _sqlite3
        self._sqlite3 = _sqlite3
        self._db_path = db_path
        self._conn: "sqlite3.Connection | None" = None

    def _get_connection(self):
        if self._conn is not None:
            try:
                self._conn.execute("SELECT 1")
                return self._conn
            except Exception:
                self._conn = None
        from db_sqlite import conectar
        self._conn = conectar(self._db_path)
        return self._conn

    @contextmanager
    def _connection(self):
        conn = self._get_connection()
        try:
            yield conn
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass
            self._conn = None
            raise

    def execute(self, sql: str, params: tuple = ()) -> List:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, params) if params else cursor.execute(sql)
            return [list(row) for row in cursor.fetchall()]

    def execute_write(self, sql: str, params: tuple = ()) -> int:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, params) if params else cursor.execute(sql)
            conn.commit()
            return cursor.rowcount

    def executemany_write(self, sql: str, params_list: List[tuple]) -> None:
        with self._connection() as conn:
            cursor = conn.cursor()
            cursor.executemany(sql, params_list)
            conn.commit()

    def close(self) -> None:
        if self._conn:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None


def create_backend() -> DatabaseBackend:
    """Factory: crea el backend apropiado según config.ini."""
    if DB_BACKEND == "postgresql":
        return PostgreSQLBackend(
            host=_CFG.get("postgresql", "host", fallback="localhost"),
            port=int(_CFG.get("postgresql", "port", fallback="5432")),
            dbname=_CFG.get("postgresql", "dbname", fallback="gestion_juridica"),
            user=_CFG.get("postgresql", "user", fallback="juridica_user"),
            password=_CFG.get("postgresql", "password", fallback=""),
            pool_min=int(_CFG.get("postgresql", "pool_min", fallback="2")),
            pool_max=int(_CFG.get("postgresql", "pool_max", fallback="8")),
        )
    else:
        # sqlite es el backend por defecto — Access ya no está en uso
        return SQLiteBackend(DB_PATH)


# ---------------------------------------------------------------------------
# REPOSITORIO DE DATOS — ahora agnóstico al backend
# ---------------------------------------------------------------------------
class DatabaseRepository:
    """
    Capa de negocio sobre el backend de BD.
    Toda la lógica de consultas vive aquí; el backend es intercambiable.
    """

    def __init__(self, backend: Optional[DatabaseBackend] = None):
        self._backend = backend or create_backend()
        self._cache = TTLCache()
        self._is_pg = isinstance(self._backend, PostgreSQLBackend)
        self._is_sqlite = isinstance(self._backend, SQLiteBackend)
        # Integración API Helena (RF-01) — ver fetch_full_detail/fetch_expediente_helena.
        self._api = api_client.ApiClient()

    def _fetch_expediente_api(self, num_proceso: str) -> Optional[Dict[str, Any]]:
        """Consulta GET /api/v1/expediente/{num_proceso}, cacheada por 30s para
        que fetch_full_detail y fetch_expediente_helena reusen la misma llamada
        cuando se piden juntos (panel de detalle). None si la API no responde
        — quien llama debe caer de vuelta a la consulta SQL local."""
        cache_key = f"api_expediente:{num_proceso}"
        cached = self._cache.get(cache_key, ttl=30)
        if cached is not None:
            return cached
        data = self._api.get_expediente(num_proceso)
        if data is not None:
            self._cache.set(cache_key, data)
        return data

    # ------------------------------------------------------------------
    # HELPERS SQL PORTABLES
    # ------------------------------------------------------------------
    @staticmethod
    def _parse_date(val):
        """Convierte un valor de fecha (datetime, date, str ISO, None) a date.
        Necesario porque SQLite devuelve fechas como strings TEXT."""
        if val is None:
            return None
        if isinstance(val, datetime):
            return val.date()
        if isinstance(val, date):
            return val
        if isinstance(val, str) and val:
            try:
                return datetime.strptime(val[:10], "%Y-%m-%d").date()
            except ValueError:
                try:
                    return datetime.strptime(val[:10], "%d/%m/%Y").date()
                except ValueError:
                    return None
        return None

    @staticmethod
    def _to_db_date(val):
        """Convierte cualquier valor de fecha a string ISO-8601 (YYYY-MM-DD) para SQLite.
        Devuelve None si val es None o representa una fecha vacía (1900-01-01)."""
        if val is None:
            return None
        # Fecha sentinel usada como "vacío" en QDateEdit
        if isinstance(val, (datetime, date)):
            d = val.date() if isinstance(val, datetime) else val
            if d == date(1900, 1, 1):
                return None
            return d.isoformat()
        if isinstance(val, QDate):
            if val == QDate(1900, 1, 1):
                return None
            return date(val.year(), val.month(), val.day()).isoformat()
        if isinstance(val, str) and val.strip():
            s = val.strip()
            # Ya es ISO
            try:
                d = datetime.strptime(s[:10], "%Y-%m-%d").date()
                return None if d == date(1900, 1, 1) else d.isoformat()
            except ValueError:
                pass
            # Formato DD/MM/YYYY
            try:
                d = datetime.strptime(s[:10], "%d/%m/%Y").date()
                return None if d == date(1900, 1, 1) else d.isoformat()
            except ValueError:
                pass
        return None

    def _q(self, access_sql: str, pg_sql: str, sqlite_sql: str = None) -> str:
        """Devuelve la versión SQL apropiada al backend activo.
        Si sqlite_sql se pasa explícitamente, se usa directamente sin pasar por el conversor regex."""
        if self._is_pg:
            return pg_sql
        if self._is_sqlite:
            if sqlite_sql is not None:
                return sqlite_sql
            # Convertir sintaxis Access → SQLite automáticamente
            return self._access_to_sqlite(access_sql)
        return access_sql

    @staticmethod
    def _access_to_sqlite(sql: str) -> str:
        """
        Convierte las construcciones Access más comunes a SQLite.
        Cubre los casos presentes en este archivo.
        """
        import re
        s = sql
        # TOP N  →  se mueve al final como LIMIT N
        s = re.sub(r'\bSELECT\s+TOP\s+(\d+)\b', r'SELECT', s, flags=re.IGNORECASE)
        # Capturar el N para agregarlo al final  (simplificado: reemplaza TOP en ORDER BY)
        top_match = re.search(r'\bSELECT\s+TOP\s+(\d+)\b', sql, flags=re.IGNORECASE)
        if top_match:
            n = top_match.group(1)
            if 'LIMIT' not in s.upper():
                s = s.rstrip().rstrip(';') + f' LIMIT {n}'
        # IIf(IsNull(x), a, b)  →  COALESCE(x, b)  (el caso frecuente: a = '-' o 0)
        s = re.sub(
            r"IIf\s*\(\s*IsNull\s*\(([^)]+)\)\s*,\s*(?:'[^']*'|[^,]+)\s*,\s*([^)]+)\)",
            r'COALESCE(\1, \2)',
            s, flags=re.IGNORECASE
        )
        # IIf(cond, a, b) genérico  →  CASE WHEN cond THEN a ELSE b END
        s = re.sub(
            r"IIf\s*\(([^,]+),\s*([^,]+),\s*([^)]+)\)",
            r'CASE WHEN \1 THEN \2 ELSE \3 END',
            s, flags=re.IGNORECASE
        )
        # UCase(  →  UPPER(
        s = re.sub(r'\bUCase\s*\(', 'UPPER(', s, flags=re.IGNORECASE)
        # Trim(   →  TRIM(
        s = re.sub(r'\bTrim\s*\(', 'TRIM(', s, flags=re.IGNORECASE)
        # Date()  →  date('now')
        s = re.sub(r'\bDate\s*\(\s*\)', "date('now')", s, flags=re.IGNORECASE)
        # DateDiff('d', Date(), campo)  →  CAST(julianday(campo)-julianday('now') AS INTEGER)
        s = re.sub(
            r"DateDiff\s*\(\s*'d'\s*,\s*Date\s*\(\s*\)\s*,\s*([^)]+)\)",
            r"CAST(julianday(\1) - julianday('now') AS INTEGER)",
            s, flags=re.IGNORECASE
        )
        # Quitar corchetes de Access en JOINs: (Tabla1 INNER JOIN Tabla2 ON ...)  →  Tabla1 INNER JOIN
        s = re.sub(r'\((\w+\s+(?:INNER|LEFT|RIGHT)\s+JOIN)', r'\1', s, flags=re.IGNORECASE)
        s = re.sub(r'\)\s*(?=WHERE|ORDER|GROUP|LIMIT|$)', '', s)
        # IN (...) con ARRAY[] de PG no aplica aquí (eso es el path pg_sql)
        return s

    def _placeholder(self) -> str:
        """Devuelve el marcador de parámetro correcto."""
        return "%s" if self._is_pg else "?"

    # ------------------------------------------------------------------
    # CARGA PRINCIPAL — CONSOLIDADA (1 query en PG, 3 en Access)
    # ------------------------------------------------------------------
    def _fetch_procesos_helena_sql(self) -> List:
        """Base/fallback: consulta SQL directa a la tabla Helena vieja (RF-01
        del proyecto de integración) — comportamiento previo a la API,
        intacto. Ver fetch_procesos_con_sentencias."""
        return self._backend.execute(
            "SELECT Numero_Proceso, Tipo_Proceso, Solicitante, Despacho, "
            "Estado, Abogado, Fecha FROM Helena ORDER BY Fecha DESC"
        )

    def fetch_procesos_con_sentencias(self) -> List:
        """
        Carga procesos con estado de sentencias en UNA sola consulta (PostgreSQL).
        En Access sigue haciendo 3 queries separados por compatibilidad.

        En PostgreSQL esto supone hasta 3x menos roundtrips vs el código original.
        """
        cache_key = "procesos_completos"
        cached = self._cache.get(cache_key, CACHE_TTL)
        if cached is not None:
            logger.debug("Cache HIT: %s", cache_key)
            return cached

        if self._is_pg:
            sql = """
                SELECT
                    h."Numero_Proceso",
                    h."Tipo_Proceso",
                    h."Solicitante",
                    h."Despacho",
                    h."Estado",
                    h."Abogado",
                    h."Fecha",
                    BOOL_OR(vsc.instancia = '1ra Instancia') AS tiene_primera,
                    BOOL_OR(vsc.instancia = '2da Instancia') AS tiene_segunda
                FROM "Helena" h
                LEFT JOIN vista_sentencias_clasificadas vsc
                    ON h."Numero_Proceso" = vsc.numero_proceso
                GROUP BY
                    h."Numero_Proceso", h."Tipo_Proceso", h."Solicitante",
                    h."Despacho", h."Estado", h."Abogado", h."Fecha"
                ORDER BY h."Fecha" DESC
            """
            rows = self._backend.execute(sql)
            result = []
            for row in rows:
                num_proc = str(row[0] or "").strip()
                tipo_proc = str(row[1] or "").strip()
                tiene_primera = bool(row[7])
                tiene_segunda = bool(row[8])

                estado_sentencia = "Sin Sentencia"
                if tiene_segunda:
                    estado_sentencia = "2da Instancia"
                elif tiene_primera:
                    estado_sentencia = "1ra Instancia"

                tipo_clasificado = clasificar_tipo_proceso(num_proc, tipo_proc)
                estado_dict = {"primera": tiene_primera, "segunda": tiene_segunda}

                result.append(
                    [row[0], row[1], row[2], row[3], row[4], row[5], row[6],
                     estado_sentencia, tipo_clasificado, estado_dict, ""]
                )
        else:
            # Access/SQLite: base = tabla Helena vieja (comportamiento previo,
            # intacto). Se fusiona con la API SOLO para procesos que ya
            # pasaron por un sync real (id_helena no nulo) — los que solo
            # vienen de la migración legacy tienen su `estado` normalizado a
            # "Activo" por ese script, que NO es el vocabulario real de
            # Helena y rompería el filtro Activos/Finalizados si se usara
            # aquí (hallazgo 2026-07-07, ver CLAUDE.md del proyecto de la API).
            procesos_dict = {
                str(row[0] or "").strip(): row for row in self._fetch_procesos_helena_sql()
            }
            api_rows = self._api.get_sabana()
            if api_rows is not None:
                for p in api_rows:
                    if p.get("id_helena") is None:
                        continue
                    numero = str(p.get("numero_proceso") or "").strip()
                    if not numero:
                        continue
                    procesos_dict[numero] = (
                        p.get("numero_proceso"),
                        p.get("tipo_proceso"),
                        None,  # Solicitante — no existe en el contrato real de Helena.
                        p.get("despacho"),
                        p.get("estado"),
                        p.get("nombre_abogado") or p.get("cedula_abogado_activo"),
                        p.get("fecha_radicacion"),
                    )
            else:
                logger.warning(
                    "fetch_procesos_con_sentencias: API no disponible, usando solo BD legacy"
                )

            sentencias_map = self._fetch_all_sentencias_map_access()
            estados_dict = self._fetch_bulk_estados_sentencia_access()

            result = []
            for row in procesos_dict.values():
                num_proc = str(row[0] or "").strip()
                tipo_proc = str(row[1] or "").strip()
                estado_sentencia = sentencias_map.get(num_proc, "Sin Sentencia")
                tipo_clasificado = clasificar_tipo_proceso(num_proc, tipo_proc)
                estado_dict = estados_dict.get(num_proc, {"primera": False, "segunda": False})
                result.append([*row, estado_sentencia, tipo_clasificado, estado_dict, ""])
            result.sort(key=lambda r: str(r[6] or ""), reverse=True)

        self._cache.set(cache_key, result)
        return result

    def _fetch_all_sentencias_map_access(self) -> Dict:
        result = {}
        rows = self._backend.execute(
            "SELECT NumeroProceso, Instancia "
            "FROM Vista_Sentencias_Clasificadas ORDER BY Fecha_Actuacion ASC"
        )
        for row in rows:
            np = str(row[0] or "").strip()
            inst = str(row[1] or "").strip()
            current = result.get(np, "Sin Sentencia")
            if inst == "1ra Instancia" and current == "Sin Sentencia":
                result[np] = "1ra Instancia"
            elif inst == "2da Instancia":
                result[np] = "2da Instancia"
        return result

    def _fetch_bulk_estados_sentencia_access(self) -> Dict:
        estados = {}
        rows = self._backend.execute(
            "SELECT NumeroProceso, Instancia FROM Vista_Sentencias_Clasificadas"
        )
        for row in rows:
            np = str(row[0] or "").strip()
            inst = str(row[1] or "").strip()
            if np not in estados:
                estados[np] = {"primera": False, "segunda": False}
            if inst == "1ra Instancia":
                estados[np]["primera"] = True
            elif inst == "2da Instancia":
                estados[np]["segunda"] = True
        return estados

    # ------------------------------------------------------------------
    # FESTIVOS Y CALENDARIOS
    # ------------------------------------------------------------------

    def festivos_listar(self) -> List[Tuple]:
        """Devuelve [(fecha_date, descripcion), ...] ordenado por fecha."""
        sql = self._q(
            "SELECT FechaFestivo, DescripcionFestivo FROM TablaFestivos ORDER BY FechaFestivo",
            'SELECT "FechaFestivo", "DescripcionFestivo" FROM "TablaFestivos" ORDER BY "FechaFestivo"',
        )
        rows = self._backend.execute(sql)
        return [(self._parse_date(r[0]), str(r[1] or "")) for r in rows if r[0]]

    def festivo_existe(self, fecha: date) -> bool:
        """True si la fecha ya existe en TablaFestivos."""
        ph  = self._placeholder()
        sql = self._q(
            f"SELECT COUNT(*) FROM TablaFestivos WHERE FechaFestivo = {ph}",
            f'SELECT COUNT(*) FROM "TablaFestivos" WHERE "FechaFestivo" = {ph}',
            f"SELECT COUNT(*) FROM TablaFestivos WHERE FechaFestivo = {ph}",
        )
        rows = list(self._backend.execute(sql, (fecha.isoformat(),)))
        return int(rows[0][0]) > 0

    def festivo_insertar(self, fecha: date, descripcion: str) -> bool:
        """Inserta un festivo. Devuelve False si ya existe."""
        if self.festivo_existe(fecha):
            return False
        ph  = self._placeholder()
        sql = self._q(
            f"INSERT INTO TablaFestivos (FechaFestivo, DescripcionFestivo) VALUES ({ph}, {ph})",
            f'INSERT INTO "TablaFestivos" ("FechaFestivo", "DescripcionFestivo") VALUES ({ph}, {ph})',
            f"INSERT INTO TablaFestivos (FechaFestivo, DescripcionFestivo) VALUES ({ph}, {ph})",
        )
        self._backend.execute_write(sql, (fecha.isoformat(), descripcion.strip()))
        self._cache.invalidate("festivos_dict")
        self._cache.invalidate("festivos")
        return True

    def festivo_actualizar(self, fecha_orig: date, fecha_nueva: date, descripcion: str) -> None:
        ph  = self._placeholder()
        sql = self._q(
            f"UPDATE TablaFestivos SET FechaFestivo = {ph}, DescripcionFestivo = {ph} WHERE FechaFestivo = {ph}",
            f'UPDATE "TablaFestivos" SET "FechaFestivo" = {ph}, "DescripcionFestivo" = {ph} WHERE "FechaFestivo" = {ph}',
            f"UPDATE TablaFestivos SET FechaFestivo = {ph}, DescripcionFestivo = {ph} WHERE FechaFestivo = {ph}",
        )
        self._backend.execute_write(sql, (fecha_nueva.isoformat(), descripcion.strip(), fecha_orig.isoformat()))
        self._cache.invalidate("festivos_dict")
        self._cache.invalidate("festivos")

    def festivo_eliminar(self, fecha: date) -> None:
        ph  = self._placeholder()
        sql = self._q(
            f"DELETE FROM TablaFestivos WHERE FechaFestivo = {ph}",
            f'DELETE FROM "TablaFestivos" WHERE "FechaFestivo" = {ph}',
            f"DELETE FROM TablaFestivos WHERE FechaFestivo = {ph}",
        )
        self._backend.execute_write(sql, (fecha.isoformat(),))
        self._cache.invalidate("festivos_dict")
        self._cache.invalidate("festivos")

    def festivos_insertar_lote(self, pares) -> tuple:
        """Inserta lista de (fecha, descripcion) omitiendo duplicados. Devuelve (insertados, omitidos)."""
        insertados = omitidos = 0
        for fecha, desc in pares:
            if self.festivo_insertar(fecha, desc):
                insertados += 1
            else:
                omitidos += 1
        return insertados, omitidos

    def fetch_festivos_dict(self) -> Dict:
        cached = self._cache.get("festivos_dict", CACHE_TTL_STATIC)
        if cached is not None:
            return cached
        sql = self._q(
            "SELECT FechaFestivo, DescripcionFestivo FROM TablaFestivos",
            'SELECT "FechaFestivo", "DescripcionFestivo" FROM "TablaFestivos"',
        )
        res = {}
        for row in self._backend.execute(sql):
            if row[0]:
                d = self._parse_date(row[0])
                res[d] = str(row[1] or "")
        self._cache.set("festivos_dict", res)
        return res

    def fetch_festivos(self) -> List:
        cached = self._cache.get("festivos", CACHE_TTL_STATIC)
        if cached is not None:
            return cached
        sql = self._q(
            "SELECT FechaFestivo FROM TablaFestivos",
            'SELECT "FechaFestivo" FROM "TablaFestivos"',
        )
        holidays = []
        for row in self._backend.execute(sql):
            if row[0]:
                holidays.append(self._parse_date(row[0]))
        self._cache.set("festivos", holidays)
        return holidays

    def fetch_catalogo_actuaciones(self) -> List:
        cached = self._cache.get("catalogo_actuaciones", CACHE_TTL_STATIC)
        if cached is not None:
            return cached
        sql = self._q(
            "SELECT Actuacion, Dias_HabMin, Dias_HabMax, Descripcion "
            "FROM G_Actuaciones ORDER BY Actuacion",
            'SELECT "Actuacion", "Dias_HabMin", "Dias_HabMax", "Descripcion" '
            'FROM "G_Actuaciones" ORDER BY "Actuacion"',
        )
        result = self._backend.execute(sql)
        self._cache.set("catalogo_actuaciones", result)
        return result

    # ------------------------------------------------------------------
    # PROCESOS Y DETALLES
    # ------------------------------------------------------------------
    def fetch_detalles_y_actuaciones(self, num_proceso: str) -> Tuple[Dict, List]:
        ph = self._placeholder()
        detalles = {"Tema": "---", "Subtema": "---", "Dependencia": "---"}
        sql_det = self._q(
            f"SELECT Helena_Tema, Helena_Subtema, Secretaria_Generadora "
            f"FROM Data_Proceso WHERE Numero_Proceso = {ph}",
            f'SELECT "Helena_Tema", "Helena_Subtema", "Secretaria_Generadora" '
            f'FROM "Data_Proceso" WHERE "Numero_Proceso" = {ph}',
        )
        rows_det = self._backend.execute(sql_det, (num_proceso,))
        if rows_det:
            r = rows_det[0]
            detalles = {
                "Tema": r[0] or "---",
                "Subtema": r[1] or "---",
                "Dependencia": r[2] or "---",
            }

        sql_acts = self._q(
            f"SELECT TOP 20 Fecha_Actuacion, Actuacion, Anotacion "
            f"FROM Actuaciones WHERE NumeroProceso = {ph} ORDER BY Fecha_Actuacion DESC",
            f'SELECT "Fecha_Actuacion", "Actuacion", "Anotacion" '
            f'FROM "Actuaciones" WHERE "NumeroProceso" = {ph} '
            f'ORDER BY "Fecha_Actuacion" DESC LIMIT 20',
        )
        acts = []
        for r in self._backend.execute(sql_acts, (num_proceso,)):
            acts.append([r[0], r[1] or "", r[2] or ""])
        return detalles, acts

    def fetch_full_detail(self, num_proceso: str) -> Dict:
        """RF-01: intenta la API de integración (fuente de verdad = Helena real,
        ver CLAUDE.md raíz de api_desidia_helena). Si no responde (API caída,
        red, proceso no sincronizado aún), cae de vuelta a la consulta SQL
        local vieja — nunca rompe el panel de detalle por esto."""
        expediente = self._fetch_expediente_api(num_proceso)
        if expediente is not None:
            return {
                "Helena": [
                    expediente.get("numero_proceso") or num_proceso,
                    expediente.get("despacho") or "",
                    expediente.get("tipo_proceso") or "",
                    expediente.get("solicitante") or "",
                    expediente.get("nombre_abogado") or expediente.get("cedula_abogado_activo") or "",
                    expediente.get("fecha_registro") or "",
                ],
                "Data": [
                    expediente.get("helena_tema") or "",
                    expediente.get("helena_subtema") or "",
                    expediente.get("secretaria_generadora") or "",
                    expediente.get("cuantia") or "",
                    "",  # Link_Exp_Rama — columna muerta, eliminada del schema nuevo.
                    "",  # Link_Litigio — columna muerta, eliminada del schema nuevo.
                    expediente.get("apoderado_contraparte") or "",
                ],
            }
        return self._fetch_full_detail_sql(num_proceso)

    def _fetch_full_detail_sql(self, num_proceso: str) -> Dict:
        """Fallback: consulta SQL local directa (comportamiento previo a la
        integración con la API). Se usa si la API no está disponible."""
        ph = self._placeholder()
        data: Dict[str, List] = {}
        sql_h = self._q(
            f"SELECT Numero_Proceso, Despacho, Tipo_Proceso, Solicitante, Abogado, Fecha "
            f"FROM Helena WHERE Numero_Proceso = {ph}",
            f'SELECT "Numero_Proceso", "Despacho", "Tipo_Proceso", "Solicitante", "Abogado", "Fecha" '
            f'FROM "Helena" WHERE "Numero_Proceso" = {ph}',
        )
        rows_h = self._backend.execute(sql_h, (num_proceso,))
        data["Helena"] = rows_h[0] if rows_h else [""] * 6

        sql_d = self._q(
            f"SELECT Helena_Tema, Helena_Subtema, Secretaria_Generadora, Cuantia, "
            f"Link_Exp_Rama, Link_Litigio, Apoderado_Contraparte "
            f"FROM Data_Proceso WHERE Numero_Proceso = {ph}",
            f'SELECT "Helena_Tema", "Helena_Subtema", "Secretaria_Generadora", "Cuantia", '
            f'"Link_Exp_Rama", "Link_Litigio", "Apoderado_Contraparte" '
            f'FROM "Data_Proceso" WHERE "Numero_Proceso" = {ph}',
        )
        rows_d = self._backend.execute(sql_d, (num_proceso,))
        data["Data"] = rows_d[0] if rows_d else [""] * 7
        return data

    def fetch_actuaciones_completas(self, num_proceso: str) -> List:
        ph = self._placeholder()
        sql = self._q(
            f"SELECT NumeroProceso, Radicacion, Fecha_Actuacion, Actuacion, Anotacion, "
            f"Fecha_inicia_Termino, Fecha_finaliza_Termino, Fecha_Registro "
            f"FROM Actuaciones WHERE NumeroProceso = {ph} ORDER BY Fecha_Actuacion DESC",
            f'SELECT "NumeroProceso", "Radicacion", "Fecha_Actuacion", "Actuacion", "Anotacion", '
            f'"Fecha_inicia_Termino", "Fecha_finaliza_Termino", "Fecha_Registro" '
            f'FROM "Actuaciones" WHERE "NumeroProceso" = {ph} ORDER BY "Fecha_Actuacion" DESC',
        )
        return self._backend.execute(sql, (num_proceso,))

    def fetch_recent_actuaciones_global(self, limit_days: int = 20) -> List:
        cutoff = datetime.now() - timedelta(days=limit_days)
        ph = self._placeholder()
        
        sql = self._q(
            f"""
            SELECT 
                A.NumeroProceso, 
                A.Radicacion, 
                A.Fecha_Actuacion, 
                A.Actuacion, 
                A.Anotacion,
                H.Solicitante,
                I.Ponente
            FROM Actuaciones AS A
            LEFT JOIN Helena AS H ON A.NumeroProceso = H.Numero_Proceso
            LEFT JOIN Instancias AS I ON A.Radicacion = I.Radicacion
            WHERE A.Fecha_Actuacion >= {ph}
            ORDER BY A.Fecha_Actuacion DESC, A.NumeroProceso ASC
            """,
            f"""
            SELECT 
                a."NumeroProceso", 
                a."Radicacion", 
                a."Fecha_Actuacion", 
                a."Actuacion", 
                a."Anotacion",
                h."Solicitante",
                i."Ponente"
            FROM "Actuaciones" a
            LEFT JOIN "Helena" h ON a."NumeroProceso" = h."Numero_Proceso"
            LEFT JOIN "Instancias" i ON a."Radicacion" = i."Radicacion"
            WHERE a."Fecha_Actuacion" >= {ph}
            ORDER BY A.Fecha_Actuacion DESC, A.NumeroProceso ASC
            """
        )
        
        cutoff_param = cutoff.date().isoformat() if self._is_sqlite else cutoff
        data = []
        for row in self._backend.execute(sql, (cutoff_param,)):
            num_proc = row[0]
            instancia = determinar_instancia_por_radicado(row[1])
            
            if instancia == "1ra Instancia":
                instancia_str = "Primera Instancia"
            elif instancia == "2da Instancia":
                instancia_str = "Segunda Instancia"
            else:
                instancia_str = ""
                
            solicitante = str(row[5] or "").strip()
            ponente = str(row[6] or "").strip()
            
            data.append([
                num_proc, 
                instancia_str, 
                self._parse_date(row[2]),  # <-- Inyectamos el parseo aquí
                row[3] or "", 
                row[4] or "",
                solicitante,
                ponente
            ])
        return data

    # ------------------------------------------------------------------
    # SENTENCIAS
    # ------------------------------------------------------------------
    def fetch_sentencias(self, num_proceso: str) -> Dict:
        cache_key = f"sentencias_{num_proceso}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached
        ph = self._placeholder()
        sql = self._q(
            f"SELECT Instancia, Fecha_Actuacion FROM Vista_Sentencias_Clasificadas "
            f"WHERE NumeroProceso = {ph} ORDER BY Fecha_Actuacion DESC",
            f'SELECT instancia, fecha_actuacion FROM vista_sentencias_clasificadas '
            f'WHERE numero_proceso = {ph} ORDER BY fecha_actuacion DESC',
        )
        result = {
            "primera_instancia": False, "segunda_instancia": False,
            "fecha_primera": None, "fecha_segunda": None,
        }
        for row in self._backend.execute(sql, (num_proceso,)):
            inst = str(row[0] or "").strip()
            raw = row[1]
            if isinstance(raw, datetime):
                fecha = raw.date()
            elif isinstance(raw, str) and raw:
                try:
                    from datetime import date as _date
                    fecha = _date.fromisoformat(raw[:10])
                except ValueError:
                    fecha = None
            else:
                fecha = raw
            if inst == "1ra Instancia" and not result["primera_instancia"]:
                result["primera_instancia"] = True
                result["fecha_primera"] = fecha
            elif inst == "2da Instancia" and not result["segunda_instancia"]:
                result["segunda_instancia"] = True
                result["fecha_segunda"] = fecha
        self._cache.set(cache_key, result)
        return result

    def fetch_sentencias_detalle(self, num_proceso: str) -> List:
        """
        Devuelve las sentencias de un proceso con todos los campos de la tabla Sentencias
        más la instancia calculada desde Vista_Sentencias_Clasificadas.
        Replica la información que muestra la ventana 'Análisis de Sentencias y Fallos'.
        Columnas: NumeroProceso, Radicado_Instancia, Fecha_Actuacion, Instancia,
                  Actuacion, Resultado_Fallo, Obligacion, Obligado, Costas, Valor_Costas, Accion
        """
        ph = self._placeholder()
        sql = self._q(
            # Access / SQLite genérico (se sobreescribe abajo con sqlite_sql)
            f"""
            SELECT A.NumeroProceso, A.Radicacion, A.Fecha_Actuacion, A.Actuacion,
                COALESCE(S.Resultado_Fallo, '-'),
                COALESCE(S.Obligacion, '-'),
                COALESCE(S.Obligado, '-'),
                COALESCE(S.Costas, '-'),
                COALESCE(S.Valor_Costas, 0),
                COALESCE(S.Accion, '-')
            FROM Actuaciones AS A
            LEFT JOIN Sentencias AS S ON A.Radicacion = S.Radicado_Instancia
                AND A.NumeroProceso = S.Numero_Proceso
            WHERE A.NumeroProceso = {ph}
            AND UPPER(TRIM(A.Actuacion)) IN
                ('SENTENCIA','SENTENCIA ANTICIPADA','FALLO','SENTENCIA DE PRIMERA INSTANCIA')
            ORDER BY A.Fecha_Actuacion DESC
            """,
            # PostgreSQL
            f"""
            SELECT a."NumeroProceso", a."Radicacion", a."Fecha_Actuacion", a."Actuacion",
                COALESCE(s."Resultado_Fallo", '-'),
                COALESCE(s."Obligacion", '-'),
                COALESCE(s."Obligado", '-'),
                COALESCE(s."Costas", '-'),
                COALESCE(s."Valor_Costas", '0'),
                COALESCE(s."Accion", '-')
            FROM "Actuaciones" a
            LEFT JOIN "Sentencias" s ON a."Radicacion" = s."Radicado_Instancia"
                AND a."NumeroProceso" = s."Numero_Proceso"
            WHERE a."NumeroProceso" = {ph}
            AND UPPER(TRIM(a."Actuacion")) = ANY(ARRAY[
                'SENTENCIA','SENTENCIA ANTICIPADA','FALLO','SENTENCIA DE PRIMERA INSTANCIA'
            ])
            ORDER BY a."Fecha_Actuacion" DESC
            """,
            # SQLite
            f"""
            SELECT A.NumeroProceso, A.Radicacion, A.Fecha_Actuacion, A.Actuacion,
                COALESCE(S.Resultado_Fallo, '-'),
                COALESCE(S.Obligacion, '-'),
                COALESCE(S.Obligado, '-'),
                COALESCE(S.Costas, '-'),
                COALESCE(S.Valor_Costas, 0),
                COALESCE(S.Accion, '-')
            FROM Actuaciones AS A
            LEFT JOIN Sentencias AS S ON A.Radicacion = S.Radicado_Instancia
                AND A.NumeroProceso = S.Numero_Proceso
            WHERE A.NumeroProceso = {ph}
            AND UPPER(TRIM(A.Actuacion)) IN
                ('SENTENCIA','SENTENCIA ANTICIPADA','FALLO','SENTENCIA DE PRIMERA INSTANCIA')
            ORDER BY A.Fecha_Actuacion DESC
            """,
        )
        # Primero obtenemos el mapa instancia de la vista (igual que fetch_analisis_sentencias)
        sql_vsc = self._q(
            f"SELECT Instancia, Fecha_Actuacion FROM Vista_Sentencias_Clasificadas "
            f"WHERE NumeroProceso = {ph} ORDER BY Fecha_Actuacion DESC",
            f'SELECT instancia, fecha_actuacion FROM vista_sentencias_clasificadas '
            f'WHERE numero_proceso = {ph} ORDER BY fecha_actuacion DESC',
        )
        instancia_map: Dict = {}
        try:
            for r in self._backend.execute(sql_vsc, (num_proceso,)):
                fec = self._parse_date(r[1])
                if fec and fec not in instancia_map:
                    instancia_map[fec] = str(r[0] or "1ra Instancia").strip()
        except Exception as e:
            logger.warning("fetch_sentencias_detalle: vista no disponible: %s", e)

        result = []
        try:
            for row in self._backend.execute(sql, (num_proceso,)):
                fec = self._parse_date(row[2])
                instancia = instancia_map.get(fec, "1ra Instancia")
                # Orden columnas: NumeroProceso, Radicacion, Fecha, Instancia,
                #                 Actuacion, Resultado_Fallo, Obligacion, Obligado,
                #                 Costas, Valor_Costas, Accion
                result.append([
                    row[0], row[1], fec, instancia,
                    row[3], row[4], row[5], row[6], row[7], row[8], row[9]
                ])
        except Exception as e:
            logger.error("fetch_sentencias_detalle error: %s", e)
        return result

    def obtener_estado_sentencia(self, num_proceso: str) -> Dict:
        estado = {"primera": False, "segunda": False}
        ph = self._placeholder()
        sql = self._q(
            f"SELECT Instancia FROM Vista_Sentencias_Clasificadas WHERE NumeroProceso = {ph}",
            f'SELECT instancia FROM vista_sentencias_clasificadas WHERE numero_proceso = {ph}',
        )
        for row in self._backend.execute(sql, (num_proceso,)):
            inst = str(row[0] or "").strip()
            if inst == "1ra Instancia":
                estado["primera"] = True
            if inst == "2da Instancia":
                estado["segunda"] = True
        return estado

    def fetch_analisis_sentencias(self) -> List:
        ph = self._placeholder()
        # Paso 1: mapa instancia
        sql_vsc = self._q(
            "SELECT NumeroProceso, Fecha_Actuacion, Instancia FROM Vista_Sentencias_Clasificadas",
            "SELECT numero_proceso, fecha_actuacion, instancia FROM vista_sentencias_clasificadas",
        )
        instancia_map = {}
        for r in self._backend.execute(sql_vsc):
            np = str(r[0] or "").strip()
            fec = self._parse_date(r[1])
            instancia_map[(np, fec)] = str(r[2] or "1ra Instancia").strip()

        # Paso 2: query principal
        sql = self._q(
            """
            SELECT A.NumeroProceso, A.Radicacion, A.Fecha_Actuacion, A.Actuacion,
                COALESCE(S.Resultado_Fallo, '-'),
                COALESCE(S.Obligacion, '-'),
                COALESCE(S.Obligado, '-'),
                COALESCE(S.Costas, '-'),
                COALESCE(S.Valor_Costas, 0),
                COALESCE(S.Accion, '-')
            FROM Actuaciones AS A
            INNER JOIN Helena AS H ON A.NumeroProceso = H.Numero_Proceso
            LEFT JOIN Sentencias AS S ON A.Radicacion = S.Radicado_Instancia
                AND A.NumeroProceso = S.Numero_Proceso
            WHERE UPPER(TRIM(A.Actuacion)) IN
                ('SENTENCIA','SENTENCIA ANTICIPADA','FALLO','SENTENCIA DE PRIMERA INSTANCIA')
            """,
            """
            SELECT a."NumeroProceso", a."Radicacion", a."Fecha_Actuacion", a."Actuacion",
                COALESCE(s."Resultado_Fallo", '-'),
                COALESCE(s."Obligacion", '-'),
                COALESCE(s."Obligado", '-'),
                COALESCE(s."Costas", '-'),
                COALESCE(s."Valor_Costas", '0'),
                COALESCE(s."Accion", '-')
            FROM "Actuaciones" a
            INNER JOIN "Helena" h ON a."NumeroProceso" = h."Numero_Proceso"
            LEFT JOIN "Sentencias" s ON a."Radicacion" = s."Radicado_Instancia"
                AND a."NumeroProceso" = s."Numero_Proceso"
            WHERE UPPER(TRIM(a."Actuacion")) = ANY(ARRAY[
                'SENTENCIA','SENTENCIA ANTICIPADA','FALLO','SENTENCIA DE PRIMERA INSTANCIA'
            ])
            """,
            """
            SELECT A.NumeroProceso, A.Radicacion, A.Fecha_Actuacion, A.Actuacion,
                COALESCE(S.Resultado_Fallo, '-'),
                COALESCE(S.Obligacion, '-'),
                COALESCE(S.Obligado, '-'),
                COALESCE(S.Costas, '-'),
                COALESCE(S.Valor_Costas, 0),
                COALESCE(S.Accion, '-')
            FROM Actuaciones AS A
            INNER JOIN Helena AS H ON A.NumeroProceso = H.Numero_Proceso
            LEFT JOIN Sentencias AS S ON A.Radicacion = S.Radicado_Instancia
                AND A.NumeroProceso = S.Numero_Proceso
            WHERE UPPER(TRIM(A.Actuacion)) IN
                ('SENTENCIA','SENTENCIA ANTICIPADA','FALLO','SENTENCIA DE PRIMERA INSTANCIA')
            """,
        )
        result = []
        for row in self._backend.execute(sql):
            np = str(row[0] or "").strip()
            fec = self._parse_date(row[2])
            instancia = instancia_map.get((np, fec), "1ra Instancia")
            result.append([row[0], row[1], row[2], instancia,
                           row[3], row[4], row[5], row[6], row[7], row[8], row[9]])
        return result

    def fetch_lista_sentencias(self) -> List:
        sql = self._q(
            """
            SELECT v.NumeroProceso, v.Instancia, v.Fecha_Actuacion, v.Actuacion,
                Helena.Solicitante, Helena.Despacho
            FROM Vista_Sentencias_Clasificadas AS v
            INNER JOIN Helena ON v.NumeroProceso = Helena.Numero_Proceso
            ORDER BY v.Fecha_Actuacion DESC
            """,
            """
            SELECT v.numero_proceso, v.instancia, v.fecha_actuacion, v.actuacion,
                h."Solicitante", h."Despacho"
            FROM vista_sentencias_clasificadas v
            INNER JOIN "Helena" h ON v.numero_proceso = h."Numero_Proceso"
            ORDER BY v.fecha_actuacion DESC
            """,
        )
        data = []
        for row in self._backend.execute(sql):
            inst_raw = row[1]
            if inst_raw == "1ra Instancia":
                instancia = "Primera Instancia"
            elif inst_raw == "2da Instancia":
                instancia = "Segunda Instancia"
            else:
                instancia = "No definida"
            data.append([row[0], instancia, row[2], row[3], row[4], row[5]])
        return data

    def fetch_lista_archivados(self) -> List:
        sql = self._q(
            """
            SELECT v.NumeroProceso, v.Radicacion, v.Fecha_Actuacion, v.Actuacion,
                Helena.Solicitante, Helena.Despacho
            FROM Vista_Archivo AS v
            INNER JOIN Helena ON v.NumeroProceso = Helena.Numero_Proceso
            ORDER BY v.Fecha_Actuacion DESC
            """,
            """
            SELECT v.numero_proceso, v.radicacion, v.fecha_actuacion, v.actuacion,
                h."Solicitante", h."Despacho"
            FROM vista_archivo v
            INNER JOIN "Helena" h ON v.numero_proceso = h."Numero_Proceso"
            ORDER BY v.fecha_actuacion DESC
            """,
        )
        data = []
        for row in self._backend.execute(sql):
            radicacion = str(row[1] or "")
            if self._is_sqlite:
                inst_raw = "2da Instancia" if (len(radicacion) == 23 and radicacion[20] == "2") else "1ra Instancia"
            else:
                inst_raw = row[1]  # pg ya tiene instancia calculada
            if inst_raw == "1ra Instancia":
                instancia = "Primera Instancia"
            elif inst_raw == "2da Instancia":
                instancia = "Segunda Instancia"
            else:
                instancia = "No definida"
            data.append([row[0], instancia, row[2], row[3], row[4], row[5]])
        return data

    # ------------------------------------------------------------------
    # NOVEDADES / VENCIMIENTOS
    # ------------------------------------------------------------------
    def fetch_g_novedades(self, num_proceso: str) -> List:
        ph = self._placeholder()
        sql = self._q(
            f"SELECT id, Novedad, Fecha, Fecha_Notificacion, Dias_Habiles, Fecha_Limite, "
            f"Fecha_Enviado, Observaciones FROM G_Novedades "
            f"WHERE Numero_Proceso = {ph} ORDER BY Fecha DESC",
            f'SELECT "id", "Novedad", "Fecha", "Fecha_Notificacion", "Dias_Habiles", "Fecha_Limite", '
            f'"Fecha_Enviado", "Observaciones" FROM "G_Novedades" '
            f'WHERE "Numero_Proceso" = {ph} ORDER BY "Fecha" DESC',
            f"SELECT id, Novedad, Fecha, Fecha_Notificacion, Dias_Habiles, Fecha_Limite, "
            f"Fecha_Enviado, Observaciones FROM G_Novedades "
            f"WHERE Numero_Proceso = {ph} ORDER BY Fecha DESC",
        )
        return self._backend.execute(sql, (num_proceso,))

    def save_novedad(self, num_proceso, novedad, f_notifica, dias,
                     f_limite, f_enviado, obs) -> bool:
        ph = self._placeholder()
        sql = self._q(
            f"INSERT INTO G_Novedades (Numero_Proceso, Novedad, Fecha, Fecha_Notificacion, "
            f"Dias_Habiles, Fecha_Limite, Fecha_Enviado, Observaciones) "
            f"VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})",
            f'INSERT INTO "G_Novedades" ("Numero_Proceso", "Novedad", "Fecha", "Fecha_Notificacion", '
            f'"Dias_Habiles", "Fecha_Limite", "Fecha_Enviado", "Observaciones") '
            f'VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})',
            f"INSERT INTO G_Novedades (Numero_Proceso, Novedad, Fecha, Fecha_Notificacion, "
            f"Dias_Habiles, Fecha_Limite, Fecha_Enviado, Observaciones) "
            f"VALUES ({ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph}, {ph})",
        )
        now = datetime.now().date().isoformat() if self._is_sqlite else datetime.now()
        try:
            self._backend.execute_write(
                sql, (num_proceso, novedad, now,
                      self._to_db_date(f_notifica),
                      dias,
                      self._to_db_date(f_limite),
                      self._to_db_date(f_enviado),   # None si vacío
                      obs)
            )
            self._cache.invalidate("procesos_completos")
            return True
        except Exception as e:
            logger.error("save_novedad error: %s", e)
            return False

    def update_novedad(self, novedad_id, novedad, f_notifica,
                       dias, f_limite, f_enviado, obs) -> bool:
        ph = self._placeholder()
        sql = self._q(
            f"UPDATE G_Novedades SET Novedad={ph}, Fecha_Notificacion={ph}, "
            f"Dias_Habiles={ph}, Fecha_Limite={ph}, Fecha_Enviado={ph}, Observaciones={ph} "
            f"WHERE id={ph}",
            f'UPDATE "G_Novedades" SET "Novedad"={ph}, "Fecha_Notificacion"={ph}, '
            f'"Dias_Habiles"={ph}, "Fecha_Limite"={ph}, "Fecha_Enviado"={ph}, "Observaciones"={ph} '
            f'WHERE "id"={ph}',
            f"UPDATE G_Novedades SET Novedad={ph}, Fecha_Notificacion={ph}, "
            f"Dias_Habiles={ph}, Fecha_Limite={ph}, Fecha_Enviado={ph}, Observaciones={ph} "
            f"WHERE id={ph}",
        )
        try:
            self._backend.execute_write(
                sql, (novedad,
                      self._to_db_date(f_notifica),
                      dias,
                      self._to_db_date(f_limite),
                      self._to_db_date(f_enviado),
                      obs,
                      novedad_id)
            )
            return True
        except Exception as e:
            logger.error("update_novedad error: %s", e)
            return False

    def eliminar_novedad(self, novedad_id) -> bool:
        ph = self._placeholder()
        sql = self._q(
            f"DELETE FROM G_Novedades WHERE id={ph}",
            f'DELETE FROM "G_Novedades" WHERE "id"={ph}',
            f"DELETE FROM G_Novedades WHERE id={ph}",
        )
        try:
            self._backend.execute_write(sql, (novedad_id,))
            return True
        except Exception as e:
            logger.error("eliminar_novedad: %s", e)
            return False

    def fetch_vencimientos_report(self) -> List:
        sql = self._q(
            """
            SELECT G_Novedades.Numero_Proceso, G_Novedades.Novedad, G_Novedades.Fecha,
                G_Novedades.Fecha_Notificacion, G_Novedades.Dias_Habiles,
                G_Novedades.Fecha_Limite, G_Novedades.Fecha_Enviado,
                G_Novedades.Observaciones,
                DateDiff('d', Date(), G_Novedades.Fecha_Limite) AS DiasFaltantes,
                Helena_Consulta.Solicitante
            FROM Helena AS Helena_Consulta
            INNER JOIN G_Novedades ON Helena_Consulta.Numero_Proceso = G_Novedades.Numero_Proceso
            ORDER BY G_Novedades.Fecha_Limite ASC
            """,
            """
            SELECT n."Numero_Proceso", n."Novedad", n."Fecha",
                n."Fecha_Notificacion", n."Dias_Habiles",
                n."Fecha_Limite", n."Fecha_Enviado", n."Observaciones",
                (n."Fecha_Limite"::date - CURRENT_DATE) AS dias_faltantes,
                h."Solicitante"
            FROM "G_Novedades" n
            INNER JOIN "Helena" h ON h."Numero_Proceso" = n."Numero_Proceso"
            ORDER BY n."Fecha_Limite" ASC
            """,
            """
            SELECT n.Numero_Proceso, n.Novedad, n.Fecha,
                n.Fecha_Notificacion, n.Dias_Habiles,
                n.Fecha_Limite, n.Fecha_Enviado, n.Observaciones,
                CAST(julianday(n.Fecha_Limite) - julianday('now') AS INTEGER) AS DiasFaltantes,
                h.Solicitante
            FROM Helena AS h
            INNER JOIN G_Novedades AS n ON h.Numero_Proceso = n.Numero_Proceso
            ORDER BY n.Fecha_Limite ASC
            """,
        )
        from datetime import date as _date, datetime as _datetime
        rows = self._backend.execute(sql)
        # Normalizar fechas a date para todos los backends, ya que Access/pyodbc puede
        # devolver strings, datetime u otros tipos dependiendo del driver.
        result = []
        for row in rows:
            row = list(row)
            for idx in (2, 3, 5, 6):  # Fecha, Fecha_Notificacion, Fecha_Limite, Fecha_Enviado
                v = row[idx]
                if isinstance(v, _datetime):
                    row[idx] = v.date()
                elif isinstance(v, str) and v:
                    try:
                        row[idx] = _date.fromisoformat(v[:10])
                    except ValueError:
                        row[idx] = None  # Fecha con formato inválido → tratar como ausente
            result.append(row)
        return result

    # ------------------------------------------------------------------
    # USUARIOS
    # ------------------------------------------------------------------
    def get_current_user(self) -> Tuple:
        sql = self._q(
            "SELECT TOP 1 Id, nombres FROM current_user",
            "SELECT id, nombres FROM usuarios_sesion LIMIT 1",
        )
        try:
            rows = self._backend.execute(sql)
            return (rows[0][0], rows[0][1]) if rows else (None, "Sin usuario")
        except Exception:
            return (None, "Error bd")

    def sync_helena_actual(self) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """Dispara POST /api/v1/sabana/sync (RF-06/RF-08) para el abogado
        actualmente seleccionado en Desidia.

        `Abogados.Id_Abogado` coincide con la cédula del abogado (verificado
        contra las 5 cédulas reales de api_desidia_helena — Londoño, Rendón,
        García, Echeverry, Gómez Ayala; ver docs/diario.md 2026-07-07 del
        proyecto api_desidia_helena). Reemplaza el scraping vía
        Update_Helena_API.exe como fuente de refresco de datos.
        """
        id_abogado, nombre = self.get_current_user()
        if not id_abogado:
            return False, "No hay un abogado seleccionado como usuario actual.", None
        return self._api.sync_sabana(str(id_abogado))

    def buscar_abogados(self, texto: str) -> List:
        ph = self._placeholder()
        sql = self._q(
            f"SELECT Id_Abogado, Nombres, TP FROM Abogados WHERE Nombres LIKE {ph} ORDER BY Nombres",
            f'SELECT "Id_Abogado", "Nombres", "TP" FROM "Abogados" WHERE "Nombres" ILIKE {ph} ORDER BY "Nombres"',
        )
        return self._backend.execute(sql, (f"%{texto}%",))

    def set_current_user(self, id_abogado, nombre) -> bool:
        ph = self._placeholder()
        try:
            if self._is_sqlite:
                # SQLite: usar una sola conexión para toda la transacción
                conn = self._backend._get_connection()
                cursor = conn.cursor()
                cursor.execute("DELETE FROM current_user")
                cursor.execute(
                    "INSERT INTO current_user (Id, nombres) VALUES (?, ?)",
                    (id_abogado, nombre)
                )
                conn.commit()
                # Verificar que quedó guardado
                cursor.execute("SELECT Id, nombres FROM current_user LIMIT 1")
                row = cursor.fetchone()
                if not row:
                    raise RuntimeError("INSERT no persistió — fila no encontrada tras commit")
                logger.info("Usuario guardado: id=%s nombre=%s", row[0], row[1])
                return True
            else:
                # PostgreSQL: flujo original con execute_write
                self._backend.execute_write(
                    self._q("DELETE FROM current_user", "DELETE FROM usuarios_sesion")
                )
                self._backend.execute_write(
                    self._q(
                        f"INSERT INTO current_user (Id, nombres) VALUES ({ph}, {ph})",
                        f'INSERT INTO usuarios_sesion (id, nombres) VALUES ({ph}, {ph})',
                    ),
                    (id_abogado, nombre),
                )
                return True
        except Exception as e:
            logger.error("set_current_user error: %s", e, exc_info=True)
            return False

    # ------------------------------------------------------------------
    # CARPETAS / EXPEDIENTES
    # ------------------------------------------------------------------
    def fetch_folder_data(self, num_proceso: str) -> List:
        ph = self._placeholder()
        sql = self._q(
            f"SELECT Numero_Proceso, Ruta_Carpeta, Activa FROM Folder WHERE Numero_Proceso = {ph}",
            f'SELECT "Numero_Proceso", "Ruta_Carpeta", "Activa" FROM "Folder" WHERE "Numero_Proceso" = {ph}',
        )
        rows = self._backend.execute(sql, (num_proceso,))
        return rows if rows else [[num_proceso, "", False]]

    def upsert_folder_path(self, num_proceso: str, ruta: str) -> bool:
        """
        Guarda (INSERT o UPDATE) la ruta de carpeta de forma confiable en todos los backends.
        En SQLite usa INSERT OR REPLACE para evitar el problema de rowcount=-1 en UPDATE.
        """
        ph = self._placeholder()
        try:
            if self._is_sqlite:
                # INSERT OR REPLACE garantiza upsert sin depender de rowcount
                sql = (
                    "INSERT OR REPLACE INTO Folder (Numero_Proceso, Ruta_Carpeta, Activa) "
                    f"VALUES ({ph}, {ph}, 1)"
                )
                self._backend.execute_write(sql, (num_proceso, ruta))
            else:
                # Access / PostgreSQL: UPDATE primero, INSERT si no hay fila
                sql_upd = self._q(
                    f"UPDATE Folder SET Ruta_Carpeta={ph}, Activa={ph} WHERE Numero_Proceso={ph}",
                    f'UPDATE "Folder" SET "Ruta_Carpeta"={ph}, "Activa"={ph} WHERE "Numero_Proceso"={ph}',
                )
                sql_ins = self._q(
                    f"INSERT INTO Folder (Numero_Proceso, Ruta_Carpeta, Activa) VALUES ({ph}, {ph}, {ph})",
                    f'INSERT INTO "Folder" ("Numero_Proceso", "Ruta_Carpeta", "Activa") VALUES ({ph}, {ph}, {ph})',
                )
                rows_affected = self._backend.execute_write(sql_upd, (ruta, True, num_proceso))
                if rows_affected == 0:
                    self._backend.execute_write(sql_ins, (num_proceso, ruta, True))
            return True
        except Exception as e:
            logger.error("upsert_folder_path error: %s", e)
            return False

    def save_folder_path(self, num_proceso: str, ruta: str, activa: bool) -> bool:
        ph = self._placeholder()
        sql_upd = self._q(
            f"UPDATE Folder SET Ruta_Carpeta={ph}, Activa={ph} WHERE Numero_Proceso={ph}",
            f'UPDATE "Folder" SET "Ruta_Carpeta"={ph}, "Activa"={ph} WHERE "Numero_Proceso"={ph}',
        )
        sql_ins = self._q(
            f"INSERT INTO Folder (Numero_Proceso, Ruta_Carpeta, Activa) VALUES ({ph}, {ph}, {ph})",
            f'INSERT INTO "Folder" ("Numero_Proceso", "Ruta_Carpeta", "Activa") VALUES ({ph}, {ph}, {ph})',
        )
        try:
            rows_affected = self._backend.execute_write(sql_upd, (ruta, activa, num_proceso))
            if rows_affected == 0:
                self._backend.execute_write(sql_ins, (num_proceso, ruta, activa))
            return True
        except Exception:
            return False

    def delete_folder_record(self, num_proceso: str) -> bool:
        ph = self._placeholder()
        sql = self._q(
            f"DELETE FROM Folder WHERE Numero_Proceso = {ph}",
            f'DELETE FROM "Folder" WHERE "Numero_Proceso" = {ph}',
        )
        try:
            self._backend.execute_write(sql, (num_proceso,))
            return True
        except Exception:
            return False

    def check_custom_folder(self, num_proceso: str) -> Optional[str]:
        ph = self._placeholder()
        sql = self._q(
            f"SELECT Ruta_Carpeta FROM Folder WHERE Numero_Proceso = {ph}",
            f'SELECT "Ruta_Carpeta" FROM "Folder" WHERE "Numero_Proceso" = {ph}',
        )
        rows = self._backend.execute(sql, (num_proceso,))
        return rows[0][0] if rows and rows[0][0] else None

    # ------------------------------------------------------------------
    # APODERADOS / INSTANCIAS / EXPEDIENTE HELENA
    # ------------------------------------------------------------------
    def fetch_apoderados(self, num_proceso: str) -> List:
        ph = self._placeholder()
        sql = self._q(
            f"SELECT Identificacion, Nombre, Fecha_Asignacion, Estado "
            f"FROM Apoderados WHERE Numero_Proceso = {ph} ORDER BY Fecha_Asignacion DESC",
            f'SELECT "Identificacion", "Nombre", "Fecha_Asignacion", "Estado" '
            f'FROM "Apoderados" WHERE "Numero_Proceso" = {ph} ORDER BY "Fecha_Asignacion" DESC',
        )
        return self._backend.execute(sql, (num_proceso,))

    def fetch_instancias(self, num_proceso: str) -> List:
        ph = self._placeholder()
        sql = self._q(
            f"SELECT Radicacion, Fecha, Ponente, Proceso, Asunto, "
            f"Despachos_Autorizados, Corporacion FROM Instancias "
            f"WHERE Numero_Proceso = {ph} ORDER BY Fecha DESC",
            f'SELECT "Radicacion", "Fecha", "Ponente", "Proceso", "Asunto", '
            f'"Despachos_Autorizados", "Corporacion" FROM "Instancias" '
            f'WHERE "Numero_Proceso" = {ph} ORDER BY "Fecha" DESC',
        )
        return self._backend.execute(sql, (num_proceso,))

    def fetch_expediente_helena(self, num_proceso: str) -> List:
        """RF-01: documentos vía la API de integración, con el mismo fallback
        a SQL local que fetch_full_detail si la API no responde."""
        expediente = self._fetch_expediente_api(num_proceso)
        if expediente is not None:
            documentos = sorted(
                expediente.get("documentos") or [],
                key=lambda d: d.get("fecha_creacion") or "",
                reverse=True,
            )
            return [
                [
                    d.get("link") or "",
                    d.get("tipo") or "",
                    d.get("fecha_notificacion") or "",
                    d.get("fecha_creacion") or "",
                    d.get("nombre_archivo") or "",
                ]
                for d in documentos
            ]
        return self._fetch_expediente_helena_sql(num_proceso)

    def _fetch_expediente_helena_sql(self, num_proceso: str) -> List:
        """Fallback: consulta SQL local directa (comportamiento previo)."""
        ph = self._placeholder()
        sql = self._q(
            f"SELECT Link, Tipo, Fecha_notificacion, Fecha_Creacion, Nombre_Archivo "
            f"FROM Expediente_Helena WHERE Numero_Proceso = {ph} ORDER BY Fecha_Creacion DESC",
            f'SELECT "Link", "Tipo", "Fecha_notificacion", "Fecha_Creacion", "Nombre_Archivo" '
            f'FROM "Expediente_Helena" WHERE "Numero_Proceso" = {ph} ORDER BY "Fecha_Creacion" DESC',
        )
        return self._backend.execute(sql, (num_proceso,))

    # ------------------------------------------------------------------
    # DASHBOARD
    # ------------------------------------------------------------------
    def fetch_dashboard_data(self) -> List:
        sql = self._q(
            "SELECT Numero_Proceso, Helena_Tema, Helena_Subtema, "
            "Secretaria_Generadora, Cuantia FROM Data_Proceso",
            'SELECT "Numero_Proceso", "Helena_Tema", "Helena_Subtema", '
            '"Secretaria_Generadora", "Cuantia" FROM "Data_Proceso"',
        )
        data = []
        for row in self._backend.execute(sql):
            num_proc = str(row[0] or "").strip()
            tema = str(row[1] or "SIN TEMA").strip().upper()
            subtema = str(row[2] or "SIN SUBTEMA").strip().upper()
            secretaria = str(row[3] or "").strip().upper()
            cuantia_raw = str(row[4] or "0").replace("$", "").replace(",", "").replace(" ", "").strip()
            try:
                cuantia = float(cuantia_raw)
            except ValueError:
                cuantia = 0.0
            anio = num_proc[12:16] if len(num_proc) >= 16 and num_proc[12:16].isdigit() else "Desconocido"
            data.append({
                "numero": num_proc, "tema": tema, "subtema": subtema,
                "secretaria": secretaria, "cuantia": cuantia, "anio": anio,
            })
        return data

    # ------------------------------------------------------------------
    # REPORTES ESPECIALES
    # ------------------------------------------------------------------
    def fetch_procesos_sin_actuaciones(self) -> List:
        sql = self._q(
            "SELECT * FROM Q_Procesos_Sin_Actuaciones",
            'SELECT * FROM "Q_Procesos_Sin_Actuaciones"',
        )
        return self._backend.execute(sql)

    def fetch_asignaciones_recientes(self) -> List:
        sql = self._q(
            "SELECT * FROM Asignaciones_Recientes",
            'SELECT * FROM "Asignaciones_Recientes"',
        )
        return self._backend.execute(sql)

    # ------------------------------------------------------------------
    # CALENDARIO / DÍA HÁBIL
    # ------------------------------------------------------------------
    def limpiar_tabla_dia_habil(self) -> bool:
        sql = self._q("DELETE FROM TablaDiaHabil", 'DELETE FROM "TablaDiaHabil"')
        try:
            self._backend.execute_write(sql)
            return True
        except Exception:
            return False

    def insertar_tabla_dia_habil(self, records: List) -> bool:
        ph = self._placeholder()
        placeholders = ", ".join([ph] * 7)
        sql = self._q(
            f"INSERT INTO TablaDiaHabil (FechaCalendario, NumeroDiaSemana, EsFestivo, "
            f"DescripcionFestivo, DiaEsLaboral, DiaHabilAcumulado, EsFinDeSemana) "
            f"VALUES ({placeholders})",
            f'INSERT INTO "TablaDiaHabil" ("FechaCalendario", "NumeroDiaSemana", "EsFestivo", '
            f'"DescripcionFestivo", "DiaEsLaboral", "DiaHabilAcumulado", "EsFinDeSemana") '
            f'VALUES ({placeholders})',
        )
        try:
            self._backend.executemany_write(sql, records)
            return True
        except Exception:
            return False

    def fetch_tabla_dia_habil(self) -> List:
        sql = self._q(
            "SELECT FechaCalendario, NumeroDiaSemana, EsFestivo, DescripcionFestivo, "
            "DiaEsLaboral, DiaHabilAcumulado FROM TablaDiaHabil ORDER BY FechaCalendario ASC",
            'SELECT "FechaCalendario", "NumeroDiaSemana", "EsFestivo", "DescripcionFestivo", '
            '"DiaEsLaboral", "DiaHabilAcumulado" FROM "TablaDiaHabil" ORDER BY "FechaCalendario" ASC',
        )
        return self._backend.execute(sql)

    # ------------------------------------------------------------------
    # CICLO DE VIDA
    # ------------------------------------------------------------------
    def close(self) -> None:
        self._backend.close()
        logger.info("Conexión BD cerrada correctamente.")


# ---------------------------------------------------------------------------
# UTILIDADES & HELPERS (sin cambios funcionales, sólo refactorizadas)
# ---------------------------------------------------------------------------
def determinar_instancia_por_radicado(radicacion: str) -> str:
    rad = str(radicacion or "").strip()
    if not rad:
        return "Sin Sentencia"
    if rad.endswith("00"):
        return "1ra Instancia"
    if len(rad) >= 2 and rad[-2:].isdigit() and int(rad[-2:]) > 0:
        return "2da Instancia"
    return "Sin Sentencia"


def clasificar_tipo_proceso(numero_proceso: str, tipo_proceso: str) -> str:
    np = str(numero_proceso or "").strip().lower()
    tp = str(tipo_proceso or "").strip().lower()
    if "tutela" in tp:
        return "Tutela"
    if np.startswith("m") or "concilia" in tp:
        return "MASC"
    return "Demandas"


def aplicar_semaforo_fila(estado: dict) -> Optional[QBrush]:
    p = estado.get("primera", False)
    s = estado.get("segunda", False)
    if p and s:
        return QBrush(QColor("#bbf7d0"))
    elif s:
        return QBrush(QColor("#dcfce7"))
    elif p:
        return QBrush(QColor("#fef9c3"))
    return None


# ---------------------------------------------------------------------------
# HILO DE CARGA ASÍNCRONA — ahora usa fetch_procesos_con_sentencias()
# ---------------------------------------------------------------------------
class DataLoaderWorker(QObject):
    finished = Signal(list)
    error = Signal(str)

    def __init__(self, db_repo: DatabaseRepository):
        super().__init__()
        self._db = db_repo

    def run(self):
        try:
            # Una sola llamada en lugar de tres (en PostgreSQL = 1 query)
            data = self._db.fetch_procesos_con_sentencias()
            self.finished.emit(data)
        except Exception as exc:
            logger.error("Error DataLoaderWorker: %s", exc, exc_info=True)
            self.error.emit(str(exc))


# ---------------------------------------------------------------------------
# NOTA: Los modelos de tabla, estilos QSS, widgets UI y ventanas se mantienen
# igual que en el script original. Sólo la capa de datos fue reemplazada.
# Para integrar, sustituya la clase DatabaseRepository original por esta
# versión y reemplace db.fetch_procesos() por db.fetch_procesos_con_sentencias()
# en DataLoaderWorker. El resto de la UI no requiere cambios.
# ---------------------------------------------------------------------------

class DialogLoginHelena(QDialog):
    """Pantalla de login UME al abrir Desidia (ADR-0006, api_desidia_helena).

    Captura usuario/contraseña de red y los envía de inmediato a
    POST /api/v1/auth/login — no los guarda en ningún lado propio de Desidia,
    ni siquiera en memoria más tiempo del necesario para la llamada. La
    sesión vive en el caché de memoria de la API, no aquí.

    Importante: la API no valida estas credenciales contra Helena en el
    login (Helena no expone un endpoint liviano para eso) — solo confirma
    que la API local está arriba. Un usuario/contraseña incorrectos recién
    se detectan en el primer sync real (la API respondería 502
    HELENA_AUTH_ERROR); por eso este diálogo se puede volver a abrir desde
    el menú si hace falta reintentar.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Iniciar sesión — Helena")
        self.setModal(True)
        self.resize(380, 220)
        self.setStyleSheet(STYLESHEET)
        self._api = api_client.ApiClient()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        lbl_titulo = QLabel("Ingresa tu usuario y contraseña de red (UME)")
        lbl_titulo.setStyleSheet("font-size: 13px; color: #374151;")
        lbl_titulo.setWordWrap(True)
        layout.addWidget(lbl_titulo)

        form = QFormLayout()
        self.inp_usuario = QLineEdit()
        self.inp_usuario.setPlaceholderText("Usuario UME")
        form.addRow("Usuario:", self.inp_usuario)

        self.inp_password = QLineEdit()
        self.inp_password.setPlaceholderText("Contraseña")
        self.inp_password.setEchoMode(QLineEdit.Password)
        form.addRow("Contraseña:", self.inp_password)
        layout.addLayout(form)

        self.lbl_error = QLabel("")
        self.lbl_error.setStyleSheet("color: #dc2626; font-size: 12px;")
        self.lbl_error.setWordWrap(True)
        layout.addWidget(self.lbl_error)

        botones = QHBoxLayout()
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.clicked.connect(self.reject)
        btn_ingresar = QPushButton("Ingresar")
        btn_ingresar.setDefault(True)
        btn_ingresar.clicked.connect(self._intentar_login)
        botones.addWidget(btn_cancelar)
        botones.addWidget(btn_ingresar)
        layout.addLayout(botones)

        self.inp_password.returnPressed.connect(self._intentar_login)

    def _intentar_login(self):
        usuario = self.inp_usuario.text().strip()
        password = self.inp_password.text()
        if not usuario or not password:
            self.lbl_error.setText("Usuario y contraseña son obligatorios.")
            return

        self.setCursor(Qt.WaitCursor)
        exito, mensaje = self._api.login(usuario, password)
        self.setCursor(Qt.ArrowCursor)

        if exito:
            self.accept()
        else:
            self.lbl_error.setText(mensaje)


class DialogCambiarUsuario(QDialog):
    usuarioCambiado = Signal()
    def __init__(self, db_repo, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Cambiar Usuario"); self.resize(550, 450); self.setStyleSheet(STYLESHEET)
        self.db = db_repo; self.setup_ui(); self.buscar("")
    def setup_ui(self):
        layout = QVBoxLayout(self); layout.setContentsMargins(20, 20, 20, 20); layout.setSpacing(15)
        _, curr_name = self.db.get_current_user()
        self.lbl_current = QLabel(f"Usuario actual: <b>{curr_name}</b>"); self.lbl_current.setStyleSheet("font-size: 14px; color: #1f2937;")
        layout.addWidget(self.lbl_current)
        self.inp_search = QLineEdit(); self.inp_search.setObjectName("SearchBox"); self.inp_search.setPlaceholderText("🔍 Buscar abogado por nombre...")
        self.inp_search.textChanged.connect(self.buscar); layout.addWidget(self.inp_search)
        self.table = QTableView(); self.table.setSelectionBehavior(QAbstractItemView.SelectRows); self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setAlternatingRowColors(True); self.table.verticalHeader().setVisible(False); self.table.horizontalHeader().setStretchLastSection(True)
        self.table.doubleClicked.connect(self.seleccionar_usuario); layout.addWidget(self.table)
        lbl_info = QLabel("<i>Doble clic sobre el nombre para seleccionarlo.</i>"); lbl_info.setStyleSheet("color: #6b7280; font-size: 12px;"); layout.addWidget(lbl_info)
    def buscar(self, texto):
        self.model = TableModel(self.db.buscar_abogados(texto), ["Id_Abogado", "Nombres", "TP"])
        self.proxy = QSortFilterProxyModel(); self.proxy.setSourceModel(self.model)
        self.table.setModel(self.proxy); self.table.setColumnWidth(0, 100); self.table.setColumnWidth(1, 280)
    def seleccionar_usuario(self, index: QModelIndex):
        if not index.isValid(): return
        row_data = self.model.get_row_data(self.proxy.mapToSource(index).row())
        if self.db.set_current_user(row_data[0], row_data[1]): self.usuarioCambiado.emit(); self.accept()
        else: QMessageBox.critical(self, "Error", "No se pudo actualizar el usuario en la base de datos.")

class DialogAcercaDe(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Acerca de..."); self.resize(550, 650); self.setStyleSheet(STYLESHEET)
        layout = QVBoxLayout(self); layout.setContentsMargins(24, 24, 24, 24); layout.setSpacing(10)
        
        logo_path = r"C:\RPA\Inventario\logo.jpg"
        if os.path.exists(logo_path):
            lbl_logo = QLabel()
            pixmap = QPixmap(logo_path)
            if not pixmap.isNull():
                pixmap = pixmap.scaledToHeight(150, Qt.SmoothTransformation)
                lbl_logo.setPixmap(pixmap)
                lbl_logo.setAlignment(Qt.AlignCenter)
                layout.addWidget(lbl_logo)
        
        lbl_title = QLabel("Control Desidia"); lbl_title.setObjectName("HeaderProcess"); lbl_title.setAlignment(Qt.AlignCenter)
        
        lbl_subtitle = QLabel("Gestión eficiente de procesos y actuaciones judiciales")
        lbl_subtitle.setAlignment(Qt.AlignCenter)
        lbl_subtitle.setStyleSheet("font-size: 14px; font-weight: 500; color: #4b5563;")
        
        lbl_version = QLabel("Versión 3.3.0\nActualizado el 26 de febrero de 2026")
        lbl_version.setAlignment(Qt.AlignCenter); lbl_version.setStyleSheet("color: #6b7280; font-weight: bold;")
        
        desc_text = (
            "Control Desidia es una herramienta diseñada para optimizar la gestión de procesos jurídicos asignados en el Sistema Helena.\n\n"
            "Permite organizar, consultar y controlar en un solo entorno la información del inventario de procesos, "
            "así como el acceso y seguimiento a las actuaciones judiciales asociadas.\n\n"
            "La plataforma centraliza la información clave en una interfaz intuitiva, facilitando el control, la trazabilidad "
            "y la toma de decisiones en la gestión jurídica institucional."
        )
        lbl_desc = QLabel(desc_text); lbl_desc.setAlignment(Qt.AlignJustify); lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet("font-size: 13px; color: #374151; margin-top: 10px; margin-bottom: 10px;")
        
        dev_text = (
            "<b>Desarrollado por</b><br>"
            "José Milagros Echeverry Sepúlveda<br>"
            "Luis Alfredo Londoño Sánchez<br><br>"
            "Secretaría General<br>"
            "Subsecretaría de Defensa y Protección de lo Público<br>"
            "Unidad de Procesos Jurídicos"
        )
        lbl_dev = QLabel(dev_text); lbl_dev.setAlignment(Qt.AlignCenter)
        lbl_dev.setStyleSheet("font-size: 13px; color: #1f2937;")
        
        contact_text = (
            "<b>Contacto</b><br>"
            "jose.echeverry@medellin.gov.co<br>"
            "luis.londonos@medellin.gov.co"
        )
        lbl_contact = QLabel(contact_text); lbl_contact.setAlignment(Qt.AlignCenter)
        lbl_contact.setStyleSheet("font-size: 13px; color: #2563eb;")
        
        btn_ok = QPushButton("Aceptar"); btn_ok.setObjectName("BtnPrimary"); btn_ok.clicked.connect(self.accept)
        btn_ok.setFixedWidth(120)
        
        layout.addWidget(lbl_title)
        layout.addWidget(lbl_subtitle)
        layout.addWidget(lbl_version)
        layout.addWidget(lbl_desc)
        layout.addWidget(lbl_dev)
        layout.addWidget(lbl_contact)
        layout.addStretch()
        layout.addWidget(btn_ok, alignment=Qt.AlignCenter)

class PopupActuaciones(QDialog):
    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Seleccionar Actuación / Novedad"); self.resize(600, 400); self.selected_data = None
        layout = QVBoxLayout(self)
        self.txt_filter = QLineEdit(); self.txt_filter.setObjectName("SearchBox"); self.txt_filter.setPlaceholderText("Filtrar..."); layout.addWidget(self.txt_filter)
        self.table = QTableView(); self.table.setSelectionBehavior(QAbstractItemView.SelectRows); self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setAlternatingRowColors(False); self.table.verticalHeader().setVisible(False)
        self.model = TableModel(data, ["Actuación", "Días Min", "Días Max", "Descripción"])
        self.proxy = QSortFilterProxyModel(); self.proxy.setSourceModel(self.model); self.proxy.setFilterCaseSensitivity(Qt.CaseInsensitive); self.proxy.setFilterKeyColumn(0)
        self.table.setModel(self.proxy); self.table.setColumnWidth(0, 250)
        self.txt_filter.textChanged.connect(self.proxy.setFilterFixedString); self.table.doubleClicked.connect(self.confirm); layout.addWidget(self.table)
    def confirm(self):
        idx = self.table.currentIndex()
        if idx.isValid():
            src_idx = self.proxy.mapToSource(idx)
            self.selected_data = (self.model.get_row_data(src_idx.row())[0], self.model.get_row_data(src_idx.row())[1])
            self.accept()

class DialogSentencias(QDialog):
    procesoSeleccionado = Signal(str)
    def __init__(self, db_repo: DatabaseRepository, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Listado General de Sentencias"); self.resize(1150, 650); self.setStyleSheet(STYLESHEET); self.db = db_repo; self.setup_ui(); self.load_data()
    def setup_ui(self):
        layout = QVBoxLayout(self); layout.setContentsMargins(20, 20, 20, 20); layout.setSpacing(15)
        lbl_title = QLabel("Sentencias y Sentencias Anticipadas"); lbl_title.setObjectName("HeaderProcess"); layout.addWidget(lbl_title)
        lbl_info = QLabel("Haga doble clic en una fila para abrir directamente el expediente asociado."); lbl_info.setStyleSheet("color: #6b7280; font-size: 13px; font-style: italic;"); layout.addWidget(lbl_info)
        self.table = QTableView(); self.table.setSelectionBehavior(QAbstractItemView.SelectRows); self.table.setSelectionMode(QAbstractItemView.SingleSelection); self.table.setAlternatingRowColors(False); self.table.verticalHeader().setVisible(False); self.table.doubleClicked.connect(self.on_double_click); layout.addWidget(self.table)
        btn_close = QPushButton("Cerrar"); btn_close.setObjectName("BtnSecondary"); btn_close.clicked.connect(self.close); layout.addWidget(btn_close, alignment=Qt.AlignRight)
    def load_data(self):
        self.model = SentenciasListTableModel(self.db.fetch_lista_sentencias(), ["Numero Proceso", "Instancia", "Fecha Actuación", "Actuación", "Solicitante", "Despacho"])
        self.proxy = QSortFilterProxyModel(); self.proxy.setSourceModel(self.model); self.proxy.setSortRole(Qt.UserRole)
        self.table.setModel(self.proxy); self.table.setSortingEnabled(True); self.table.sortByColumn(2, Qt.DescendingOrder)
        h = self.table.horizontalHeader(); h.setSectionResizeMode(QHeaderView.Interactive); h.resizeSection(0, 180); h.resizeSection(1, 130); h.resizeSection(2, 120); h.resizeSection(3, 160); h.resizeSection(4, 250); h.setStretchLastSection(True)
    def on_double_click(self, index: QModelIndex):
        if not index.isValid(): return
        self.procesoSeleccionado.emit(self.model.get_row_data(self.proxy.mapToSource(index).row())[0]); self.accept()

# MODIFICACIÓN SOLICITADA Y ACTUALIZADA: DialogAnalisisSentencias
class AnalisisFilterProxyModel(QSortFilterProxyModel):
    """Proxy con filtros específicos para el formulario de Análisis de Sentencias."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self._text     = ""
        self._fav      = False   # mostrar solo Favorable
        self._desf     = False   # mostrar solo Desfavorable
        self._costas   = False   # mostrar solo Con Costas
        self._sin_anal = False   # mostrar solo Sin Análisis (Resultado Fallo == '-')
        self._obligado = ""      # valor del dropdown Obligado

    def set_text(self, text: str):
        self._text = text.strip().lower()
        self.invalidateFilter()

    def set_fav(self, active: bool):
        self._fav = active
        self.invalidateFilter()

    def set_desf(self, active: bool):
        self._desf = active
        self.invalidateFilter()

    def set_costas(self, active: bool):
        self._costas = active
        self.invalidateFilter()

    def set_sin_anal(self, active: bool):
        self._sin_anal = active
        self.invalidateFilter()

    def set_obligado(self, val: str):
        self._obligado = val if val != "(Todos)" else ""
        self.invalidateFilter()

    def filterAcceptsRow(self, source_row, source_parent):
        model = self.sourceModel()
        row   = [model.data(model.index(source_row, c), Qt.DisplayRole)
                 for c in range(model.columnCount())]

        # col 5 = Resultado_Fallo, col 7 = Obligado, col 8 = Costas
        res_fallo = str(row[5] or "").strip().upper() if len(row) > 5 else ""
        obligado  = str(row[7] or "").strip().upper() if len(row) > 7 else ""
        costas    = str(row[8] or "").strip().upper() if len(row) > 8 else ""

        # Filtro texto libre
        if self._text:
            combined = " ".join(str(c).lower() for c in row if c is not None)
            if self._text not in combined:
                return False

        # Filtros de resultado (son aditivos entre sí — muestra la unión)
        active_result_filters = self._fav or self._desf or self._costas or self._sin_anal
        if active_result_filters:
            match = False
            if self._fav      and res_fallo == "FAVORABLE":  match = True
            if self._desf     and res_fallo == "DESFAVORABLE": match = True
            if self._costas   and costas    == "SI":          match = True
            if self._sin_anal and res_fallo == "-":           match = True
            if not match:
                return False

        # Filtro dropdown Obligado
        if self._obligado and obligado != self._obligado.upper():
            return False

        return True


class DialogAnalisisSentencias(QDialog):
    procesoSeleccionado = Signal(str)
    
    def __init__(self, db_repo: DatabaseRepository, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Análisis Estratégico de Sentencias")
        self.resize(1350, 800)
        self.setStyleSheet(STYLESHEET)
        self.db = db_repo
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        lbl_title = QLabel("Análisis de Sentencias y Fallos")
        lbl_title.setObjectName("HeaderProcess")
        layout.addWidget(lbl_title)

        lbl_info = QLabel("Haga doble clic en una fila para abrir directamente el expediente asociado. "
                          "Colores: Verde (Favorable/Ninguno), Amarillo (Favorable/Costas), Rojo (Desfavorable).\n"
                          "Clic derecho para opciones adicionales de filtrado.")
        lbl_info.setStyleSheet("color: #6b7280; font-size: 13px; font-style: italic;")
        layout.addWidget(lbl_info)

        self.splitter = QSplitter(Qt.Vertical)

        # TOP PANEL
        top_widget = QWidget()
        top_layout = QVBoxLayout(top_widget)
        top_layout.setContentsMargins(0, 0, 0, 0)

        # ── BÚSQUEDA ──────────────────────────────────────────────────────────
        search_row = QHBoxLayout()
        self.inp_search = QLineEdit()
        self.inp_search.setObjectName("SearchBox")
        self.inp_search.setPlaceholderText("🔍 Buscar proceso, radicado, actuación...")

        self.btn_limpiar = QPushButton("✕ Quitar Filtros")
        self.btn_limpiar.setObjectName("BtnSecondary")
        self.btn_limpiar.setCursor(Qt.PointingHandCursor)
        self.btn_limpiar.clicked.connect(self.limpiar_filtros)

        search_row.addWidget(self.inp_search)
        search_row.addWidget(self.btn_limpiar)
        top_layout.addLayout(search_row)

        # ── FILTROS ───────────────────────────────────────────────────────────
        filter_row = QHBoxLayout()
        filter_row.setSpacing(8)

        lbl_filtros = QLabel("Filtros:")
        lbl_filtros.setStyleSheet("font-weight: bold; color: #374151;")
        filter_row.addWidget(lbl_filtros)

        def make_chip(label, color_on, color_off="#e5e7eb", text_on="white", text_off="#374151"):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(
                f"QPushButton {{ background: {color_off}; color: {text_off}; border: none; "
                f"border-radius: 14px; padding: 4px 14px; font-size: 13px; font-weight: 500; }}"
                f"QPushButton:checked {{ background: {color_on}; color: {text_on}; }}"
                f"QPushButton:hover {{ opacity: 0.9; }}"
            )
            return btn

        self.btn_fav   = make_chip("✅ Favorable",     "#16a34a")
        self.btn_desf  = make_chip("✖ Desfavorable",   "#dc2626")
        self.btn_costas= make_chip("🔥 Con Costas",     "#d97706")
        self.btn_sin_anal = make_chip("❓ Sin Análisis","#6b7280")

        filter_row.addWidget(self.btn_fav)
        filter_row.addWidget(self.btn_desf)
        filter_row.addWidget(self.btn_costas)
        filter_row.addWidget(self.btn_sin_anal)

        # Dropdown Obligado
        filter_row.addSpacing(16)
        lbl_obl = QLabel("Obligado:")
        lbl_obl.setStyleSheet("font-weight: bold; color: #374151;")
        filter_row.addWidget(lbl_obl)

        self.cmb_obligado = QComboBox()
        self.cmb_obligado.setMinimumWidth(160)
        self.cmb_obligado.setCursor(Qt.PointingHandCursor)
        self.cmb_obligado.addItem("(Todos)")
        filter_row.addWidget(self.cmb_obligado)

        filter_row.addStretch()
        top_layout.addLayout(filter_row)

        # ── TABLA ─────────────────────────────────────────────────────────────
        self.table = QTableView()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setAlternatingRowColors(False)
        self.table.verticalHeader().setVisible(False)
        self.table.doubleClicked.connect(self.on_double_click)

        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.show_context_menu)

        top_layout.addWidget(self.table)
        self.splitter.addWidget(top_widget)

        # BOTTOM PANEL
        self.bottom_widget = QFrame()
        self.bottom_widget.setObjectName("Card")
        bottom_layout = QVBoxLayout(self.bottom_widget)

        lbl_detalles = QLabel("Detalles de Instancias")
        lbl_detalles.setStyleSheet("font-weight: bold; font-size: 14px; color: #374151;")
        bottom_layout.addWidget(lbl_detalles)

        self.tbl_instancias_det = QTableView()
        self.tbl_instancias_det.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tbl_instancias_det.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tbl_instancias_det.setAlternatingRowColors(True)
        self.tbl_instancias_det.verticalHeader().setVisible(False)
        self.tbl_instancias_det.horizontalHeader().setStretchLastSection(True)
        bottom_layout.addWidget(self.tbl_instancias_det)

        btn_samai_layout = QHBoxLayout()
        self.btn_rama = QPushButton("🏛️ Expediente SAMAI (Rama)")
        self.btn_rama.setObjectName("BtnSecondary")
        self.btn_rama.setCursor(Qt.PointingHandCursor)
        self.btn_rama.clicked.connect(self.abrir_samai_rama)
        
        self.btn_gestion = QPushButton("⚖️ Acceder a SAMAI (Gestión)")
        self.btn_gestion.setObjectName("BtnPrimary")
        self.btn_gestion.setCursor(Qt.PointingHandCursor)
        self.btn_gestion.clicked.connect(self.abrir_samai_gestion)
        
        btn_samai_layout.addWidget(self.btn_rama)
        btn_samai_layout.addWidget(self.btn_gestion)
        btn_samai_layout.addStretch()
        
        bottom_layout.addLayout(btn_samai_layout)
        self.splitter.addWidget(self.bottom_widget)
        self.splitter.setSizes([500, 200])

        layout.addWidget(self.splitter)

        # GLOBAL BUTTONS
        btn_layout = QHBoxLayout()
        btn_exportar = QPushButton("📤 Exportar a Excel")
        btn_exportar.setObjectName("BtnDescargar")
        btn_exportar.setCursor(Qt.PointingHandCursor)
        btn_exportar.clicked.connect(self.exportar_csv)
        
        btn_close = QPushButton("Cerrar")
        btn_close.setObjectName("BtnSecondary")
        btn_close.setCursor(Qt.PointingHandCursor)
        btn_close.clicked.connect(self.close)
        
        btn_layout.addWidget(btn_exportar)
        btn_layout.addStretch()
        btn_layout.addWidget(btn_close)
        layout.addLayout(btn_layout)

    def load_data(self):
        data = self.db.fetch_analisis_sentencias()
        headers = ["Número Proceso", "Radicación", "Fecha Actuación", "Instancia", "Actuación",
                   "Resultado Fallo", "Obligación", "Obligado", "Costas", "Valor Costas", "Acción"]

        self._full_data = data
        self.model = AnalisisSentenciasTableModel(data, headers)
        self.proxy = AnalisisFilterProxyModel()
        self.proxy.setSourceModel(self.model)
        self.proxy.setSortCaseSensitivity(Qt.CaseInsensitive)

        # Poblar dropdown Obligado con valores únicos (col 7)
        self.cmb_obligado.blockSignals(True)
        self.cmb_obligado.clear()
        self.cmb_obligado.addItem("(Todos)")
        obligados = sorted({str(row[7] or "").strip().upper()
                            for row in data
                            if row[7] and str(row[7]).strip() not in ("-", "")})
        for val in obligados:
            self.cmb_obligado.addItem(val)
        self.cmb_obligado.blockSignals(False)

        # Conectar filtros
        self.inp_search.textChanged.connect(self.proxy.set_text)
        self.btn_fav.toggled.connect(self.proxy.set_fav)
        self.btn_desf.toggled.connect(self.proxy.set_desf)
        self.btn_costas.toggled.connect(self.proxy.set_costas)
        self.btn_sin_anal.toggled.connect(self.proxy.set_sin_anal)
        self.cmb_obligado.currentTextChanged.connect(self.proxy.set_obligado)

        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)

        h = self.table.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.Interactive)
        h.resizeSection(0, 150)
        h.resizeSection(1, 150)
        h.resizeSection(2, 100)
        h.resizeSection(3, 110)
        h.resizeSection(4, 110)
        h.resizeSection(5, 120)
        h.resizeSection(6, 120)
        h.setStretchLastSection(True)

        self.table.selectionModel().selectionChanged.connect(self.on_selection_changed)

    def limpiar_filtros(self):
        self.inp_search.clear()
        self.btn_fav.setChecked(False)
        self.btn_desf.setChecked(False)
        self.btn_costas.setChecked(False)
        self.btn_sin_anal.setChecked(False)
        self.cmb_obligado.setCurrentIndex(0)
        self.table.clearSelection()
        self.tbl_instancias_det.setModel(None)

    def show_context_menu(self, position):
        indexes = self.table.selectionModel().selectedRows()
        if not indexes: return
        
        menu = QMenu()
        action_ver = QAction("📂 Ver Expediente (Visor Externo)", self)
        action_filtrar = QAction("🔍 Filtrar este Proceso", self)
        
        menu.addAction(action_ver)
        menu.addAction(action_filtrar)
        
        action = menu.exec(self.table.viewport().mapToGlobal(position))
        if not action: return
        
        num_proc = str(self.model.get_row_data(self.proxy.mapToSource(indexes[0]).row())[0])
        
        if action == action_ver:
            script_path = r"C:\RPA\Inventario\Ver_Expediente_Sentencia.py"
            try:
                _launch_script(script_path, num_proc)
            except Exception as e:
                QMessageBox.critical(self, "Error", f"No se pudo ejecutar el script externo:\n{e}")
                
        elif action == action_filtrar:
            self.inp_search.setText(num_proc)

    def on_selection_changed(self, selected, deselected):
        indexes = self.table.selectionModel().selectedRows()
        if not indexes:
            self.tbl_instancias_det.setModel(None)
            return
        index = indexes[0]
        num_proc = self.model.get_row_data(self.proxy.mapToSource(index).row())[0]
        self.cargar_detalles_instancias(str(num_proc))

    def cargar_detalles_instancias(self, num_proc):
        raw_data = self.db.fetch_instancias(num_proc)
        headers = ["Radicación Instancia", "Fecha", "Ponente", "Proceso", "Asunto", "Despachos", "Corporación"]
        self.model_inst = TableModel(raw_data, headers)
        self.proxy_inst = QSortFilterProxyModel()
        self.proxy_inst.setSourceModel(self.model_inst)
        self.tbl_instancias_det.setModel(self.proxy_inst)
        self.tbl_instancias_det.horizontalHeader().resizeSection(0, 180)
        self.tbl_instancias_det.horizontalHeader().resizeSection(2, 200)

    def abrir_samai_rama(self):
        indexes = self.tbl_instancias_det.selectionModel().selectedRows()
        if not indexes:
            QMessageBox.warning(self, "Aviso", "Por favor, seleccione una instancia de la lista inferior")
            return
            
        src_idx = self.proxy_inst.mapToSource(indexes[0])
        row_data = self.model_inst.get_row_data(src_idx.row())
        radicacion = str(row_data[0] or "").strip()
        corporacion = str(row_data[6] or "").strip()
        
        if not radicacion or not corporacion:
            QMessageBox.warning(self, "Error de Datos", "La instancia seleccionada no contiene datos válidos en Radicación o Corporación.")
            return
            
        url = f"https://samai.consejodeestado.gov.co/PaginasTransversales/DocumentosExpediente.aspx?numproceso={radicacion}&corporacion={corporacion}"
        webbrowser.open(url)

    def abrir_samai_gestion(self):
        indexes = self.tbl_instancias_det.selectionModel().selectedRows()
        if not indexes:
            QMessageBox.warning(self, "Aviso", "Por favor, seleccione una instancia de la lista inferior")
            return
            
        src_idx = self.proxy_inst.mapToSource(indexes[0])
        row_data = self.model_inst.get_row_data(src_idx.row())
        radicacion = str(row_data[0] or "").strip()
        corporacion = str(row_data[6] or "").strip()
        
        if not radicacion or not corporacion:
            QMessageBox.warning(self, "Error de Datos", "La instancia seleccionada no contiene datos válidos en Radicación o Corporación.")
            return
            
        url = f"https://samai.consejodeestado.gov.co/Vistas/Casos/list_procesos.aspx?guid={radicacion}{corporacion}"
        webbrowser.open(url)

    def on_double_click(self, index: QModelIndex):
        if not index.isValid(): return
        num_proc = self.model.get_row_data(self.proxy.mapToSource(index).row())[0]
        self.procesoSeleccionado.emit(str(num_proc))
        self.accept()

    def exportar_csv(self):
        if not hasattr(self, 'model') or self.model.rowCount() == 0:
            QMessageBox.warning(self, "Aviso", "No hay datos para exportar.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Exportar Análisis", "Analisis_Sentencias.csv", "Archivos CSV (*.csv)")
        if path:
            try:
                with open(path, mode='w', newline='', encoding='utf-8-sig') as file:
                    writer = csv.writer(file, delimiter=';')
                    writer.writerow([self.model.headerData(i, Qt.Horizontal) for i in range(self.model.columnCount())])
                    for row in range(self.model.rowCount()):
                        row_data = []
                        for col in range(self.model.columnCount()):
                            val = self.model._data[row][col]
                            if isinstance(val, (datetime, date)): 
                                val = val.strftime("%d/%m/%Y")
                            row_data.append(str(val) if val is not None else "")
                        writer.writerow(row_data)
                QMessageBox.information(self, "Éxito", f"Archivo exportado correctamente a:\n{path}")
            except Exception as e:
                QMessageBox.critical(self, "Error al exportar", str(e))

class DialogArchivados(QDialog):
    procesoSeleccionado = Signal(str)
    def __init__(self, db_repo: DatabaseRepository, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Listado de Procesos Archivados"); self.resize(1150, 650); self.setStyleSheet(STYLESHEET); self.db = db_repo; self.setup_ui(); self.load_data()
    def setup_ui(self):
        layout = QVBoxLayout(self); layout.setContentsMargins(20, 20, 20, 20); layout.setSpacing(15)
        lbl_title = QLabel("Procesos Archivados"); lbl_title.setObjectName("HeaderProcess"); layout.addWidget(lbl_title)
        lbl_info = QLabel("Haga doble clic en una fila para abrir directamente el expediente asociado."); lbl_info.setStyleSheet("color: #6b7280; font-size: 13px; font-style: italic;"); layout.addWidget(lbl_info)
        self.table = QTableView(); self.table.setSelectionBehavior(QAbstractItemView.SelectRows); self.table.setSelectionMode(QAbstractItemView.SingleSelection); self.table.setAlternatingRowColors(False); self.table.verticalHeader().setVisible(False); self.table.doubleClicked.connect(self.on_double_click); layout.addWidget(self.table)
        btn_close = QPushButton("Cerrar"); btn_close.setObjectName("BtnSecondary"); btn_close.clicked.connect(self.close); layout.addWidget(btn_close, alignment=Qt.AlignRight)
    def load_data(self):
        self.model = SentenciasListTableModel(self.db.fetch_lista_archivados(), ["Numero Proceso", "Instancia", "Fecha Actuación", "Actuación", "Solicitante", "Despacho"])
        self.proxy = QSortFilterProxyModel(); self.proxy.setSourceModel(self.model); self.proxy.setSortRole(Qt.UserRole)
        self.table.setModel(self.proxy); self.table.setSortingEnabled(True); self.table.sortByColumn(2, Qt.DescendingOrder)
        h = self.table.horizontalHeader(); h.setSectionResizeMode(QHeaderView.Interactive); h.resizeSection(0, 180); h.resizeSection(1, 130); h.resizeSection(2, 120); h.resizeSection(3, 160); h.resizeSection(4, 250); h.setStretchLastSection(True)
    def on_double_click(self, index: QModelIndex):
        if not index.isValid(): return
        self.procesoSeleccionado.emit(self.model.get_row_data(self.proxy.mapToSource(index).row())[0]); self.accept()

class DialogProcesosSinActuaciones(QDialog):
    procesoSeleccionado = Signal(str)
    def __init__(self, db_repo: DatabaseRepository, data: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Procesos sin Actuaciones Registradas")
        self.resize(1000, 600)
        self.setStyleSheet(STYLESHEET)
        self.db = db_repo
        self.data = data
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(15)

        lbl_title = QLabel("Procesos sin Actuaciones")
        lbl_title.setObjectName("HeaderProcess")
        layout.addWidget(lbl_title)

        lbl_info = QLabel("Haga doble clic en una fila para abrir directamente el expediente asociado.")
        lbl_info.setStyleSheet("color: #6b7280; font-size: 13px; font-style: italic;")
        layout.addWidget(lbl_info)

        self.table = QTableView()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.doubleClicked.connect(self.on_double_click)
        layout.addWidget(self.table)

        btn_close = QPushButton("Cerrar")
        btn_close.setObjectName("BtnSecondary")
        btn_close.clicked.connect(self.close)
        layout.addWidget(btn_close, alignment=Qt.AlignRight)

    def load_data(self):
        headers = ["Número Proceso", "Tipo Proceso", "Solicitante", "Despacho", "Estado", "Abogado"]
        self.model = TableModel(self.data, headers)
        self.proxy = QSortFilterProxyModel()
        self.proxy.setSourceModel(self.model)
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)

        h = self.table.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.Interactive)
        h.resizeSection(0, 180)
        h.setStretchLastSection(True)

    def on_double_click(self, index: QModelIndex):
        if not index.isValid(): return
        num_proc = self.model.get_row_data(self.proxy.mapToSource(index).row())[0]
        self.procesoSeleccionado.emit(str(num_proc))
        self.accept()

class CalculadoraTerminosWindow(QMainWindow):
    def __init__(self, db_repo: DatabaseRepository, parent=None):
        super().__init__(parent)
        self.db = db_repo; self.setWindowTitle("Calculadora de Términos Judiciales"); self.resize(1000, 600); self.setStyleSheet(STYLESHEET)
        self.setup_ui(); self.cargar_tabla_actual()

    def setup_ui(self):
        central_widget = QWidget(); central_widget.setObjectName("MainBackground"); self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget); layout.setContentsMargins(20, 20, 20, 20); layout.setSpacing(15)

        # ── PANEL DE CONTROLES ───────────────────────────────────────────────
        control_frame = QFrame(); control_frame.setObjectName("Card")
        control_main = QVBoxLayout(control_frame); control_main.setContentsMargins(16, 16, 16, 16); control_main.setSpacing(14)

        # Título del panel
        lbl_panel_title = QLabel("⚖️  Calculadora de Términos Judiciales")
        lbl_panel_title.setStyleSheet("font-size: 15px; font-weight: bold; color: #1e40af; margin-bottom: 4px;")
        control_main.addWidget(lbl_panel_title)

        lbl_hint = QLabel("Seleccione una fecha de inicio, ingrese los días hábiles y presione <b>▶ Calcular Fecha Fin</b>. "
                          "O bien fije la fecha fin y presione <b>↔ Calcular Días Hábiles</b> para saber cuántos días hay entre ambas fechas.")
        lbl_hint.setWordWrap(True)
        lbl_hint.setStyleSheet("color: #6b7280; font-size: 12px;")
        control_main.addWidget(lbl_hint)

        sep = QFrame(); sep.setFrameShape(QFrame.HLine); sep.setStyleSheet("color: #e5e7eb;")
        control_main.addWidget(sep)

        # Fila A: Fecha inicio + días → calcular fecha fin
        row_a = QHBoxLayout(); row_a.setSpacing(12)

        lbl_inicio = QLabel("📅  <b>Fecha de Inicio:</b>")
        self.date_inicio = QDateEdit(); self.date_inicio.setCalendarPopup(True)
        self.date_inicio.setDate(QDate.currentDate())
        self.date_inicio.setMinimumWidth(130)
        self.date_inicio.setToolTip("Fecha desde la que se empiezan a contar los días hábiles")

        lbl_mas = QLabel("+")
        lbl_mas.setStyleSheet("font-size: 18px; font-weight: bold; color: #9ca3af;")

        lbl_dias = QLabel("<b>Días Hábiles:</b>")
        self.spin_dias = QSpinBox(); self.spin_dias.setRange(0, 5000); self.spin_dias.setValue(10)
        self.spin_dias.setMinimumWidth(80)
        self.spin_dias.setToolTip("Número de días hábiles a contar desde la fecha de inicio")

        self.btn_calc_fin = QPushButton("▶  Calcular Fecha Fin")
        self.btn_calc_fin.setObjectName("BtnPrimary")
        self.btn_calc_fin.setCursor(Qt.PointingHandCursor)
        self.btn_calc_fin.setToolTip("Calcula cuál será la fecha en que se cumplen los días hábiles indicados")
        self.btn_calc_fin.setMinimumHeight(36)
        self.btn_calc_fin.clicked.connect(lambda: self.calcular_terminos("dias"))

        row_a.addWidget(lbl_inicio); row_a.addWidget(self.date_inicio)
        row_a.addWidget(lbl_mas)
        row_a.addWidget(lbl_dias); row_a.addWidget(self.spin_dias)
        row_a.addSpacing(8); row_a.addWidget(self.btn_calc_fin)
        row_a.addStretch()
        control_main.addLayout(row_a)

        # Fila B: Fecha fin → calcular días
        row_b = QHBoxLayout(); row_b.setSpacing(12)

        lbl_resultado = QLabel("🏁  <b>Fecha Calculada / Fecha Fin:</b>")
        self.date_fin = QDateEdit(); self.date_fin.setCalendarPopup(True)
        self.date_fin.setDate(QDate.currentDate().addDays(14))
        self.date_fin.setMinimumWidth(130)
        self.date_fin.setToolTip("Resultado de 'Calcular Fecha Fin', o ingrese manualmente para contar días hábiles")

        self.btn_calc_habiles = QPushButton("↔  Calcular Días Hábiles")
        self.btn_calc_habiles.setObjectName("BtnSecondary")
        self.btn_calc_habiles.setCursor(Qt.PointingHandCursor)
        self.btn_calc_habiles.setToolTip("Cuenta cuántos días hábiles hay entre la Fecha de Inicio y la Fecha Fin")
        self.btn_calc_habiles.setMinimumHeight(36)
        self.btn_calc_habiles.clicked.connect(lambda: self.calcular_terminos("fechas"))

        btn_exportar = QPushButton("📤  Exportar a Excel")
        btn_exportar.setObjectName("BtnDescargar")
        btn_exportar.setCursor(Qt.PointingHandCursor)
        btn_exportar.clicked.connect(self.exportar_csv)

        row_b.addWidget(lbl_resultado); row_b.addWidget(self.date_fin)
        row_b.addSpacing(8); row_b.addWidget(self.btn_calc_habiles)
        row_b.addStretch(); row_b.addWidget(btn_exportar)
        control_main.addLayout(row_b)

        layout.addWidget(control_frame)

        # ── TABLA ────────────────────────────────────────────────────────────
        self.table = QTableView()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(False)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table)

    def calcular_terminos(self, modo: str):
        inicio = self.date_inicio.date().toPython()
        festivos_dict = self.db.fetch_festivos_dict()
        records = []
        curr_date = inicio
        acumulado = 0

        if modo == "dias":
            target_dias = self.spin_dias.value()

            # Caso especial: 0 días hábiles → la fecha fin ES la fecha de inicio
            if target_dias == 0:
                es_fin = curr_date.weekday() >= 5
                festivo_desc = festivos_dict.get(curr_date, "")
                es_festivo = bool(festivo_desc)
                laboral = not es_fin and not es_festivo
                records.append((curr_date, curr_date.weekday() + 1, es_festivo, festivo_desc, laboral, 0, es_fin))
                self.date_fin.setDate(QDate(curr_date.year, curr_date.month, curr_date.day))
            else:
                # Avanzamos día a día; el día inicio se incluye en la tabla pero NO cuenta como hábil
                while True:
                    es_fin = curr_date.weekday() >= 5
                    festivo_desc = festivos_dict.get(curr_date, "")
                    es_festivo = bool(festivo_desc)
                    laboral = not es_fin and not es_festivo

                    # Solo acumulamos a partir del día siguiente al inicio
                    if curr_date > inicio and laboral:
                        acumulado += 1

                    records.append((curr_date, curr_date.weekday() + 1, es_festivo, festivo_desc, laboral, acumulado, es_fin))

                    # Condición de fin: alcanzamos los días hábiles pedidos en un día laboral
                    if acumulado >= target_dias and laboral and curr_date > inicio:
                        break

                    # Seguridad: no iterar más de 10 años
                    if (curr_date - inicio).days > 3650:
                        break

                    curr_date += timedelta(days=1)

                self.date_fin.setDate(QDate(curr_date.year, curr_date.month, curr_date.day))

        elif modo == "fechas":
            fin = self.date_fin.date().toPython()
            if fin < inicio:
                QMessageBox.warning(self, "Aviso", "La fecha final debe ser mayor o igual a la inicial.")
                return
            while curr_date <= fin:
                es_fin = curr_date.weekday() >= 5
                festivo_desc = festivos_dict.get(curr_date, "")
                es_festivo = bool(festivo_desc)
                laboral = not es_fin and not es_festivo
                if curr_date > inicio and laboral:
                    acumulado += 1
                records.append((curr_date, curr_date.weekday() + 1, es_festivo, festivo_desc, laboral, acumulado, es_fin))
                curr_date += timedelta(days=1)
            self.spin_dias.setValue(acumulado)

        # ── Mostrar tabla directamente desde los records en memoria ──────────
        # (no depende del round-trip a BD, que puede fallar silenciosamente)
        if records:
            # Convertir bools a int para compatibilidad con SQLite al persistir
            records_bd = [
                (r[0], r[1], int(r[2]), r[3], int(r[4]), r[5], int(r[6]))
                for r in records
            ]
            try:
                self.db.limpiar_tabla_dia_habil()
                self.db.insertar_tabla_dia_habil(records_bd)
            except Exception as e:
                logger.warning(f"No se pudo persistir TablaDiaHabil en BD: {e}")

            # Construir los datos de visualización desde los records originales
            # Formato esperado por DiaHabilTableModel:
            # (FechaCalendario, NumeroDiaSemana, EsFestivo, DescripcionFestivo, DiaEsLaboral, DiaHabilAcumulado)
            datos_tabla = [
                (r[0], r[1], bool(r[2]), r[3], bool(r[4]), r[5])
                for r in records
            ]
            self.cargar_tabla_actual(datos_tabla)
        else:
            self.cargar_tabla_actual([])

    def cargar_tabla_actual(self, datos=None):
        """
        Carga la tabla del calendario. Si se pasan datos directamente los usa;
        si no, intenta cargarlos desde la BD (útil al abrir la ventana por primera vez).
        """
        headers = ["Fecha", "Día Semana", "¿Es Festivo?", "Descripción", "¿Es Laborable?", "Días Acumulados"]
        if datos is None:
            # Carga inicial desde BD
            try:
                datos = self.db.fetch_tabla_dia_habil()
            except Exception:
                datos = []

        self.model = DiaHabilTableModel(datos, headers)
        self.proxy = QSortFilterProxyModel()
        self.proxy.setSourceModel(self.model)
        self.table.setModel(self.proxy)
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.Interactive)
        h.resizeSection(0, 120)
        h.resizeSection(1, 100)
        h.resizeSection(2, 90)
        h.resizeSection(3, 200)
        h.resizeSection(4, 110)
        h.setStretchLastSection(True)
        # Scroll al final para mostrar el día de vencimiento
        if self.model.rowCount() > 0:
            self.table.scrollToBottom()

    def exportar_csv(self):
        if not hasattr(self, 'model') or self.model.rowCount() == 0: QMessageBox.warning(self, "Aviso", "No hay datos para exportar."); return
        path, _ = QFileDialog.getSaveFileName(self, "Exportar a Excel (CSV)", "Cálculo_Términos.csv", "Archivos CSV (*.csv)")
        if path:
            try:
                with open(path, mode='w', newline='', encoding='utf-8') as file:
                    writer = csv.writer(file, delimiter=';'); writer.writerow([self.model.headerData(i, Qt.Horizontal) for i in range(self.model.columnCount())])
                    for row in range(self.model.rowCount()):
                        row_data = []
                        for col in range(self.model.columnCount()):
                            val = self.model._data[row][col]
                            if isinstance(val, (datetime, date)): val = val.strftime("%d/%m/%Y")
                            elif isinstance(val, bool): val = "Sí" if val else "No"
                            elif col == 1: val = DiaHabilTableModel._DIAS.get(val, "")
                            row_data.append(str(val))
                        writer.writerow(row_data)
                QMessageBox.information(self, "Éxito", f"Cálculo exportado a:\n{path}")
            except Exception as e: QMessageBox.critical(self, "Error", f"No se pudo exportar:\n{e}")

class VentanaVencimientos(QDialog):
    procesoSeleccionado = Signal(str)
    def __init__(self, db_repo: DatabaseRepository, parent=None):
        super().__init__(parent)
        self.db = db_repo; self.dataset_original = []; self.setWindowTitle("Panel de Control de Vencimientos"); self.resize(1150, 700); self.setStyleSheet(STYLESHEET); self.setup_ui(); self.load_data()
    def setup_ui(self):
        layout = QVBoxLayout(self); filter_layout = QHBoxLayout(); self.btn_group = []
        filtros = [("Todos", "todos"), ("Atrasados", "atrasados"), ("Vence Hoy", "hoy"), ("Próximos 10 días", "proximos"), ("Cumplidos", "cumplidos")]
        for text, fid in filtros:
            btn = QPushButton(text); btn.setCheckable(True); btn.setObjectName("FilterChip"); btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda chk, f=fid: self.apply_filter(f)); filter_layout.addWidget(btn); self.btn_group.append(btn)
        self.lbl_info = QLabel("Registros: 0"); self.lbl_info.setStyleSheet("font-weight: bold; color: #4b5563; background: #f3f4f6; padding: 5px 15px; border-radius: 10px;")
        filter_layout.addStretch(); filter_layout.addWidget(self.lbl_info); layout.addLayout(filter_layout)
        self.table = QTableView(); self.table.setSelectionBehavior(QAbstractItemView.SelectRows); self.table.setAlternatingRowColors(False)
        self.table.doubleClicked.connect(self.on_double_click); layout.addWidget(self.table); self.btn_group[0].setChecked(True)
    def load_data(self):
        self.dataset_original = self.db.fetch_vencimientos_report(); self.apply_filter("todos")
    def apply_filter(self, tipo):
        for btn in self.btn_group: btn.setChecked(btn.text().lower() in tipo or (tipo == "todos" and btn.text() == "Todos"))
        hoy = date.today(); filtered_data = []
        for r in self.dataset_original:
            f_enviado = r[6]; f_limite = r[5]; diff = r[8] if r[8] is not None else 999; cumple = False
            if tipo == "todos": cumple = f_enviado is None
            elif tipo == "atrasados": cumple = f_enviado is None and diff < 0
            elif tipo == "hoy": cumple = f_enviado is None and (f_limite.date() if isinstance(f_limite, datetime) else f_limite) == hoy
            elif tipo == "proximos": cumple = f_enviado is None and 0 <= diff <= 10
            elif tipo == "cumplidos": cumple = f_enviado is not None
            if cumple: filtered_data.append(r)
        if tipo == "cumplidos":
            _max_date = date.max
            def _sort_key_cumplidos(x):
                v = x[6]
                if v is None:
                    return _max_date
                if hasattr(v, "date"):   # datetime -> date
                    return v.date()
                if isinstance(v, date):
                    return v
                try:
                    return date.fromisoformat(str(v)[:10])
                except (ValueError, TypeError):
                    return _max_date
            filtered_data.sort(key=_sort_key_cumplidos)
        else:
            _fallback = date.today().replace(year=9999)
            def _sort_key(x):
                v = x[5]
                if v is None:
                    return _fallback
                if hasattr(v, "date"):   # datetime -> date
                    return v.date()
                if isinstance(v, date):  # ya es date
                    return v
                try:                     # ultimo recurso: string ISO u otro tipo
                    return date.fromisoformat(str(v)[:10])
                except (ValueError, TypeError):
                    return _fallback
            filtered_data.sort(key=_sort_key)
        
        headers = ["Proceso", "Novedad", "Fecha Oculta", "Notificación", "Días", "Límite", "F. Enviado", "Obs_Oculta", "Faltantes", "Solicitante"]
        self.model = VencimientosModel(filtered_data, headers); self.proxy = QSortFilterProxyModel(); self.proxy.setSourceModel(self.model)
        self.table.setModel(self.proxy); self.table.setColumnHidden(2, True); self.table.setColumnHidden(6, tipo != "cumplidos"); self.table.setColumnHidden(7, True) 
        h = self.table.horizontalHeader(); h.moveSection(9, 1); h.resizeSection(0, 180); h.resizeSection(9, 220); h.resizeSection(1, 250); h.setStretchLastSection(True)
        self.lbl_info.setText(f"Registros: {len(filtered_data)}")
    def on_double_click(self, index):
        if not index.isValid(): return
        self.procesoSeleccionado.emit(self.model.get_row_data(self.proxy.mapToSource(index).row())[0])

class RecentActuacionesDialog(QDialog):
    def __init__(self, db_repo: DatabaseRepository, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Actuaciones más recientes (Últimos 20 días)")
        # Aumentamos el ancho de 1000 a 1250 para acomodar las nuevas columnas
        self.resize(1250, 650) 
        self.setStyleSheet(STYLESHEET)
        self.db = db_repo
        self.setup_ui()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        lbl_info = QLabel("Haga doble clic en una fila para abrir directamente el expediente asociado.")
        lbl_info.setStyleSheet("color: #6b7280; font-size: 13px; font-style: italic;")
        layout.addWidget(lbl_info)

        # ── BARRA DE FILTRO ────────────────────────────────────────────────
        filter_frame = QFrame()
        filter_frame.setObjectName("FilterGroupFrame")
        filter_layout = QHBoxLayout(filter_frame)
        filter_layout.setContentsMargins(12, 8, 12, 8)
        filter_layout.setSpacing(10)

        lbl_buscar = QLabel("🔍")
        lbl_buscar.setStyleSheet("font-size: 16px;")
        filter_layout.addWidget(lbl_buscar)

        self.search_box = QLineEdit()
        self.search_box.setObjectName("SearchBox")
        self.search_box.setPlaceholderText("Buscar por actuación, anotación, solicitante, ponente o número de proceso…")
        self.search_box.setClearButtonEnabled(True)
        self.search_box.textChanged.connect(self._aplicar_filtro)
        filter_layout.addWidget(self.search_box, 1)

        self.lbl_conteo = QLabel("")
        self.lbl_conteo.setObjectName("LblCount")
        self.lbl_conteo.setMinimumWidth(90)
        self.lbl_conteo.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        filter_layout.addWidget(self.lbl_conteo)

        btn_limpiar = QPushButton("Limpiar")
        btn_limpiar.setObjectName("BtnSecondary")
        btn_limpiar.setFixedWidth(80)
        btn_limpiar.clicked.connect(self.search_box.clear)
        filter_layout.addWidget(btn_limpiar)

        layout.addWidget(filter_frame)
        # ──────────────────────────────────────────────────────────────────

        splitter = QSplitter(Qt.Vertical)
        splitter.setHandleWidth(8)

        self.table = QTableView()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setAlternatingRowColors(False)
        self.table.verticalHeader().setVisible(False)

        # Agregamos Solicitante y Ponente a los headers
        headers = ["Proceso", "Instancia", "Fecha Actuación", "Actuación", "Anotación", "Solicitante", "Ponente"]
        self.model = ActuacionesTableModel(self.db.fetch_recent_actuaciones_global(limit_days=20), headers, date_col_idx=2)

        self.proxy = QSortFilterProxyModel()
        self.proxy.setSourceModel(self.model)
        self.proxy.setSortRole(Qt.UserRole)
        # Buscar en TODAS las columnas a la vez
        self.proxy.setFilterKeyColumn(-1)
        self.proxy.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(2, Qt.DescendingOrder)

        # Ajustamos los anchos de cada columna
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.Interactive)
        h.resizeSection(0, 180)  # Proceso
        h.resizeSection(1, 130)  # Instancia
        h.resizeSection(2, 120)  # Fecha Actuación
        h.resizeSection(3, 200)  # Actuación
        h.resizeSection(4, 150)  # Anotación (acortada porque hay un visor abajo)
        h.resizeSection(5, 250)  # Solicitante
        h.setStretchLastSection(True)  # Ponente tomará el espacio restante

        self.table.doubleClicked.connect(self.on_double_click)
        self.table.selectionModel().selectionChanged.connect(self.on_selection_changed)
        splitter.addWidget(self.table)

        viewer_group = QGroupBox("Detalle de la Anotación Seleccionada")
        vg_layout = QVBoxLayout(viewer_group)
        vg_layout.setContentsMargins(10, 20, 10, 10)

        self.txt_anotacion_viewer = QTextEdit()
        self.txt_anotacion_viewer.setReadOnly(True)
        self.txt_anotacion_viewer.setPlaceholderText("Seleccione una actuación...")
        self.txt_anotacion_viewer.setStyleSheet("font-size: 13px; color: #374151; background-color: #f9fafb; border: none;")

        vg_layout.addWidget(self.txt_anotacion_viewer)
        splitter.addWidget(viewer_group)
        splitter.setSizes([450, 150])
        layout.addWidget(splitter)

        btn_close = QPushButton("Cerrar")
        btn_close.setObjectName("BtnSecondary")
        btn_close.clicked.connect(self.close)
        layout.addWidget(btn_close, alignment=Qt.AlignRight)

        # Inicializar el conteo
        self._actualizar_conteo()

    def _aplicar_filtro(self, texto: str):
        self.proxy.setFilterFixedString(texto.strip())
        self._actualizar_conteo()

    def _actualizar_conteo(self):
        total    = self.model.rowCount()
        visibles = self.proxy.rowCount()
        if self.search_box.text().strip():
            self.lbl_conteo.setText(f"{visibles} de {total}")
        else:
            self.lbl_conteo.setText(f"{total} actuaciones")

    def on_selection_changed(self, selected, deselected):
        indexes = selected.indexes()
        # El índice 4 sigue siendo la Anotación, esto no cambia
        self.txt_anotacion_viewer.setPlainText(str(self.model.get_row_data(self.proxy.mapToSource(indexes[0]).row())[4]) if indexes else "")

    def on_double_click(self, index: QModelIndex):
        if not index.isValid(): return
        num_proc = self.model.get_row_data(self.proxy.mapToSource(index).row())[0]
        parent = self.parent()
        self.close()
        if parent and hasattr(parent, 'open_process_window'):
            QTimer.singleShot(150, lambda: parent.open_process_window(num_proc))

# ==========================================
# NUEVA FUNCIONALIDAD: ASIGNACIONES RECIENTES
# Insertar en el módulo: nivel raíz (después de RecentActuacionesDialog, antes de TablasWindow)
# Ubicación exacta: Debajo del método on_double_click de RecentActuacionesDialog (~línea 2086)
# ==========================================
class DialogAsignacionesRecientes(QDialog):
    procesoSeleccionado = Signal(str)

    def __init__(self, db_repo: DatabaseRepository, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Asignaciones Recientes")
        self.resize(1000, 600)
        self.setStyleSheet(STYLESHEET)
        self.db = db_repo
        self.setup_ui()
        self.load_data()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        lbl_title = QLabel("Asignaciones Recientes")
        lbl_title.setObjectName("HeaderProcess")
        layout.addWidget(lbl_title)

        lbl_info = QLabel("Haga doble clic en una fila para abrir directamente el expediente asociado.")
        lbl_info.setStyleSheet("color: #6b7280; font-size: 13px; font-style: italic;")
        layout.addWidget(lbl_info)

        self.table = QTableView()
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setAlternatingRowColors(False)
        self.table.verticalHeader().setVisible(False)
        self.table.doubleClicked.connect(self.on_double_click)
        layout.addWidget(self.table)

        btn_close = QPushButton("Cerrar")
        btn_close.setObjectName("BtnSecondary")
        btn_close.clicked.connect(self.close)
        layout.addWidget(btn_close, alignment=Qt.AlignRight)

    def load_data(self):
        headers = ["Número Proceso", "Identificación", "Abogado", "Fecha Asignación", "Estado", "Solicitante", "Tema", "Subtema"]
        self.model = TableModel(self.db.fetch_asignaciones_recientes(), headers)
        self.proxy = QSortFilterProxyModel()
        self.proxy.setSourceModel(self.model)
        self.proxy.setSortRole(Qt.UserRole)
        self.table.setModel(self.proxy)
        self.table.setSortingEnabled(True)
        self.table.sortByColumn(3, Qt.DescendingOrder)  # Fecha Asignación, más reciente primero
        self.table.setColumnHidden(1, True)             # Ocultar Identificación
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.Interactive)
        h.resizeSection(0, 190)   # Número Proceso
        h.resizeSection(2, 200)   # Abogado
        h.resizeSection(3, 120)   # Fecha Asignación
        h.resizeSection(4, 80)    # Estado
        h.resizeSection(5, 220)   # Solicitante
        h.resizeSection(6, 180)   # Tema
        h.setStretchLastSection(True)

    def on_double_click(self, index: QModelIndex):
        if not index.isValid():
            return
        num_proc = self.model.get_row_data(self.proxy.mapToSource(index).row())[0]
        self.procesoSeleccionado.emit(str(num_proc))
        self.accept()
# ==========================================
# FIN NUEVA FUNCIONALIDAD
# ==========================================

class TablasWindow(QMainWindow):
    def __init__(self, db_repo: DatabaseRepository, parent=None):
        super().__init__(parent)
        self.db = db_repo; self.setWindowTitle("Administrador de Tablas Auxiliares"); self.resize(1000, 600); self.setStyleSheet(STYLESHEET)
        self.current_table = ""; self.column_names = []; self.original_data = []; self.deleted_records = []; self.setup_ui(); self.cargar_catalogo_tablas()
    def setup_ui(self):
        central_widget = QWidget(); central_widget.setObjectName("MainBackground"); self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget); layout.setContentsMargins(20, 20, 20, 20); layout.setSpacing(15)
        header_layout = QHBoxLayout(); lbl_tabla = QLabel("Tabla a gestionar:"); lbl_tabla.setStyleSheet("font-weight: bold; font-size: 14px;")
        self.cmb_tablas = QComboBox(); self.cmb_tablas.setMinimumWidth(250); self.cmb_tablas.setObjectName("SearchBox") 
        self.btn_cargar = QPushButton("📥 Cargar"); self.btn_cargar.setObjectName("BtnPrimary"); self.btn_cargar.setCursor(Qt.PointingHandCursor); self.btn_cargar.clicked.connect(self.cargar_datos)
        header_layout.addWidget(lbl_tabla); header_layout.addWidget(self.cmb_tablas); header_layout.addWidget(self.btn_cargar); header_layout.addStretch(); layout.addLayout(header_layout)
        self.table_widget = QTableWidget(); self.table_widget.setSelectionBehavior(QAbstractItemView.SelectRows); self.table_widget.setAlternatingRowColors(True)
        self.table_widget.horizontalHeader().setStretchLastSection(True); self.table_widget.verticalHeader().setVisible(False); self.table_widget.setSortingEnabled(True); layout.addWidget(self.table_widget)
        action_layout = QHBoxLayout()
        self.btn_agregar = QPushButton("➕ Agregar Fila"); self.btn_agregar.setObjectName("BtnDescargarTodo"); self.btn_agregar.setCursor(Qt.PointingHandCursor); self.btn_agregar.clicked.connect(self.agregar_fila)
        self.btn_eliminar = QPushButton("🗑 Eliminar Fila"); self.btn_eliminar.setObjectName("BtnEliminar"); self.btn_eliminar.setCursor(Qt.PointingHandCursor); self.btn_eliminar.clicked.connect(self.eliminar_fila)
        self.btn_guardar = QPushButton("💾 Guardar Cambios"); self.btn_guardar.setObjectName("BtnGuardar"); self.btn_guardar.setCursor(Qt.PointingHandCursor); self.btn_guardar.clicked.connect(self.guardar_cambios)
        self.btn_exportar = QPushButton("📤 Exportar CSV"); self.btn_exportar.setObjectName("BtnDescargar"); self.btn_exportar.setCursor(Qt.PointingHandCursor); self.btn_exportar.clicked.connect(self.exportar_csv)
        action_layout.addWidget(self.btn_agregar); action_layout.addWidget(self.btn_eliminar); action_layout.addStretch(); action_layout.addWidget(self.btn_exportar); action_layout.addWidget(self.btn_guardar)
        layout.addLayout(action_layout)
    def cargar_catalogo_tablas(self):
        try:
            if isinstance(self.db._backend, SQLiteBackend):
                # SQLite: listar tablas del sistema de catálogo interno
                tablas = self.db._backend.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
                )
            else:
                tablas = self.db._backend.execute(
                    "SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY tablename"
                )
            self.cmb_tablas.clear()
            for table_info in tablas:
                nombre = table_info[0]
                if not nombre.startswith("MSys") and not nombre.startswith("~"): self.cmb_tablas.addItem(nombre)
        except Exception as e: QMessageBox.critical(self, "Error", f"No se pudo cargar el catálogo de tablas:\n{e}")
    def cargar_datos(self):
        tabla = self.cmb_tablas.currentText()
        if not tabla: return
        self.current_table = tabla
        self.table_widget.setSortingEnabled(False)
        self.table_widget.clear()
        self.original_data.clear()
        self.deleted_records.clear()
        ROWID_ROLE = Qt.UserRole + 1  # rol personalizado para guardar rowid en col 0
        try:
            with self.db._backend._connection() as conn:
                cursor = conn.cursor()
                if isinstance(self.db._backend, SQLiteBackend):
                    cursor.execute(f'SELECT rowid, * FROM [{tabla}]')
                    cols_desc = [desc[0] for desc in cursor.description]
                    self.column_names = cols_desc[1:]  # excluir rowid de la vista
                else:
                    cursor.execute(f'SELECT * FROM "{tabla}"')
                    self.column_names = [desc[0] for desc in cursor.description]
                self.table_widget.setColumnCount(len(self.column_names))
                self.table_widget.setHorizontalHeaderLabels(self.column_names)
                filas = cursor.fetchall()
                self.table_widget.setRowCount(len(filas))
                for row_idx, row_data in enumerate(filas):
                    if isinstance(self.db._backend, SQLiteBackend):
                        rowid   = row_data[0]
                        row_list = list(row_data[1:])
                    else:
                        rowid   = None
                        row_list = list(row_data)
                    self.original_data.append(row_list)
                    for col_idx, value in enumerate(row_list):
                        item = QTableWidgetItem("" if value is None else str(value))
                        if col_idx == 0:
                            # Guardar rowid en el item de col 0 — viaja con la fila al ordenar
                            item.setData(ROWID_ROLE, rowid)
                        self.table_widget.setItem(row_idx, col_idx, item)
            self.table_widget.resizeColumnsToContents()
            self.table_widget.setSortingEnabled(True)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Fallo al cargar la tabla:\n{e}")
    def agregar_fila(self):
        if not self.current_table: return
        self.table_widget.setSortingEnabled(False); row_count = self.table_widget.rowCount(); self.table_widget.insertRow(row_count)
        for col in range(self.table_widget.columnCount()): self.table_widget.setItem(row_count, col, QTableWidgetItem(""))
        self.table_widget.scrollToBottom(); self.table_widget.selectRow(row_count); self.table_widget.setSortingEnabled(True)
    def eliminar_fila(self):
        selected_rows = self.table_widget.selectionModel().selectedRows()
        if not selected_rows:
            QMessageBox.warning(self, "Aviso", "Seleccione una fila para eliminar.")
            return
        if QMessageBox.question(self, "Confirmar", "¿Está seguro de eliminar la fila seleccionada?", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            self.table_widget.setSortingEnabled(False)
            row = selected_rows[0].row()
            if row < len(self.original_data):
                ROWID_ROLE = Qt.UserRole + 1
                item0 = self.table_widget.item(row, 0)
                rowid = item0.data(ROWID_ROLE) if item0 else None
                record = list(self.original_data[row])
                # Guardar (rowid, datos) — guardar_cambios usa rowid para el DELETE
                self.deleted_records.append((rowid, record))
                self.original_data.pop(row)
            self.table_widget.removeRow(row)
            self.table_widget.setSortingEnabled(True)
    def guardar_cambios(self):
        if not self.current_table: return
        try:
            ph = "?" if isinstance(self.db._backend, SQLiteBackend) else "%s"
            is_sqlite = isinstance(self.db._backend, SQLiteBackend)
            ROWID_ROLE = Qt.UserRole + 1
            with self.db._backend._connection() as conn:
                cursor = conn.cursor()
                # --- ELIMINAR registros marcados (por rowid en SQLite) ---
                for rowid, record in self.deleted_records:
                    if is_sqlite and rowid is not None:
                        cursor.execute(
                            f'DELETE FROM [{self.current_table}] WHERE rowid = ?',
                            (rowid,)
                        )
                    else:
                        clausulas = []; params = []
                        for i, col in enumerate(self.column_names):
                            if record[i] is None:
                                clausulas.append(f'"{col}" IS NULL')
                            else:
                                clausulas.append(f'"{col}" = {ph}')
                                params.append(record[i])
                        cursor.execute(
                            f'DELETE FROM "{self.current_table}" WHERE {" AND ".join(clausulas)}',
                            tuple(params)
                        )
                # --- Leer estado actual de la UI (rowid viaja en col 0) ---
                current_ui_data = []
                for row in range(self.table_widget.rowCount()):
                    item0 = self.table_widget.item(row, 0)
                    rowid = item0.data(ROWID_ROLE) if item0 else None
                    row_data = []
                    for col in range(self.table_widget.columnCount()):
                        item = self.table_widget.item(row, col)
                        val  = item.text().strip() if item else ""
                        row_data.append(val if val != "" else None)
                    current_ui_data.append((rowid, row_data))
                # --- INSERT filas nuevas / UPDATE filas modificadas ---
                # original_data está en orden de carga original; lo indexamos por rowid
                orig_by_rowid = {}
                for orig_row in self.original_data:
                    # orig_row[0] corresponde a col 0, pero no tenemos rowid aquí directamente
                    pass
                # Estrategia: filas con rowid conocido → UPDATE por rowid
                #              filas sin rowid (nuevas) → INSERT
                for rowid, current_row in current_ui_data:
                    if rowid is None:
                        # Fila nueva → INSERT
                        cols = ", ".join([f'"{c}"' for c in self.column_names])
                        vals = ", ".join([ph] * len(self.column_names))
                        cursor.execute(
                            f'INSERT INTO "{self.current_table}" ({cols}) VALUES ({vals})',
                            tuple(current_row)
                        )
                    else:
                        # Fila existente → UPDATE por rowid (sin importar si cambió o no)
                        set_cols = ", ".join([f'"{c}" = {ph}' for c in self.column_names])
                        cursor.execute(
                            f'UPDATE [{self.current_table}] SET {set_cols} WHERE rowid = ?',
                            tuple(current_row) + (rowid,)
                        )
                conn.commit()
                QMessageBox.information(self, "Éxito", "Cambios guardados correctamente en la base de datos.")
                self.cargar_datos()
        except Exception as e:
            QMessageBox.critical(self, "Error de base de datos", f"No se pudieron aplicar los cambios:\n{e}")
    def exportar_csv(self):
        if self.table_widget.rowCount() == 0: QMessageBox.warning(self, "Aviso", "No hay datos para exportar."); return
        path, _ = QFileDialog.getSaveFileName(self, "Guardar CSV", f"{self.current_table}_export.csv", "Archivos CSV (*.csv)")
        if path:
            try:
                with open(path, mode='w', newline='', encoding='utf-8') as file:
                    writer = csv.writer(file, delimiter=';'); writer.writerow([self.table_widget.horizontalHeaderItem(i).text() for i in range(self.table_widget.columnCount())])
                    for row in range(self.table_widget.rowCount()):
                        row_data = []
                        for col in range(self.table_widget.columnCount()):
                            item = self.table_widget.item(row, col); row_data.append(item.text() if item else "")
                        writer.writerow(row_data)
                QMessageBox.information(self, "Éxito", f"Archivo exportado correctamente a:\n{path}")
            except Exception as e: QMessageBox.critical(self, "Error", f"No se pudo exportar el archivo:\n{e}")

class DashboardAnaliticoWindow(QDialog):
    def __init__(self, db_repo, parent=None):
        super().__init__(parent)
        self.db = db_repo; self.setWindowTitle("Dashboard Estratégico Analítico"); self.resize(1200, 800)
        self.raw_data = self.db.fetch_dashboard_data(); self.setup_ui(); self.populate_filters(); self.update_dashboard()
    def _apply_shadow(self, widget):
        shadow = QGraphicsDropShadowEffect(self); shadow.setBlurRadius(20); shadow.setColor(QColor(0, 0, 0, 15)); shadow.setOffset(0, 4); widget.setGraphicsEffect(shadow)
    def setup_ui(self):
        main_layout = QVBoxLayout(self); main_layout.setContentsMargins(24, 24, 24, 24); main_layout.setSpacing(20)
        filter_layout = QHBoxLayout(); filter_layout.addWidget(QLabel("<b>Filtros Analíticos:</b>", styleSheet="font-size: 14px;"))
        self.cmb_tema = QComboBox(); self.cmb_tema.setMinimumWidth(250); self.cmb_tema.currentTextChanged.connect(self.on_tema_changed)
        self.cmb_subtema = QComboBox(); self.cmb_subtema.setMinimumWidth(300); self.cmb_subtema.currentTextChanged.connect(self.update_dashboard)
        filter_layout.addWidget(QLabel("Tema:")); filter_layout.addWidget(self.cmb_tema); filter_layout.addWidget(QLabel("Subtema:")); filter_layout.addWidget(self.cmb_subtema); filter_layout.addStretch()
        btn_close = QPushButton("Cerrar Dashboard"); btn_close.setObjectName("BtnSecondary"); btn_close.clicked.connect(self.close); filter_layout.addWidget(btn_close)
        main_layout.addLayout(filter_layout)
        kpi_layout = QHBoxLayout(); kpi_layout.setSpacing(20)
        self.lbl_kpi_total = QLabel("0"); self.lbl_kpi_cuantia = QLabel("$0"); self.lbl_kpi_promedio = QLabel("$0")
        kpis = [("TOTAL DE PROCESOS", self.lbl_kpi_total),("CUANTÍA TOTAL EN RIESGO", self.lbl_kpi_cuantia),("PROMEDIO POR PROCESO", self.lbl_kpi_promedio)]
        for title, label_widget in kpis:
            card = QFrame(); card.setObjectName("KpiCard"); self._apply_shadow(card); c_lay = QVBoxLayout(card); c_lay.setContentsMargins(20, 20, 20, 20)
            lbl_title = QLabel(title); lbl_title.setObjectName("KpiLabel"); label_widget.setObjectName("KpiValue"); label_widget.setAlignment(Qt.AlignLeft)
            c_lay.addWidget(lbl_title); c_lay.addWidget(label_widget); kpi_layout.addWidget(card)
        main_layout.addLayout(kpi_layout)
        charts_layout = QGridLayout(); charts_layout.setSpacing(20)
        self.chart_view_bar = QChartView(); self.chart_view_bar.setRenderHint(QPainter.Antialiasing)
        self.chart_view_pie = QChartView(); self.chart_view_pie.setRenderHint(QPainter.Antialiasing)
        self.chart_view_line = QChartView(); self.chart_view_line.setRenderHint(QPainter.Antialiasing)
        for cv in [self.chart_view_bar, self.chart_view_pie, self.chart_view_line]:
            frame = QFrame(); frame.setObjectName("Card"); self._apply_shadow(frame); fl = QVBoxLayout(frame); fl.setContentsMargins(0, 0, 0, 0); fl.addWidget(cv)
            if cv == self.chart_view_bar: charts_layout.addWidget(frame, 0, 0)
            elif cv == self.chart_view_pie: charts_layout.addWidget(frame, 0, 1)
            elif cv == self.chart_view_line: charts_layout.addWidget(frame, 1, 0, 1, 2) 
        main_layout.addLayout(charts_layout)
    def populate_filters(self):
        temas = set(d["tema"] for d in self.raw_data if d["tema"])
        self.cmb_tema.blockSignals(True); self.cmb_tema.clear(); self.cmb_tema.addItem("Todos"); self.cmb_tema.addItems(sorted(list(temas))); self.cmb_tema.blockSignals(False); self.on_tema_changed()
    def on_tema_changed(self):
        tema_filter = self.cmb_tema.currentText(); subtemas = set()
        for d in self.raw_data:
            if tema_filter == "Todos" or d["tema"] == tema_filter:
                if d["subtema"]: subtemas.add(d["subtema"])
        self.cmb_subtema.blockSignals(True); self.cmb_subtema.clear(); self.cmb_subtema.addItem("Todos"); self.cmb_subtema.addItems(sorted(list(subtemas))); self.cmb_subtema.blockSignals(False); self.update_dashboard()
    def _configure_chart_style(self, chart: QChart, title: str):
        chart.setTitle(f"<b>{title}</b>"); chart.setTitleFont(QFont("Segoe UI", 12, QFont.Bold)); chart.setAnimationOptions(QChart.SeriesAnimations); chart.setBackgroundRoundness(12); chart.layout().setContentsMargins(10, 10, 10, 10); chart.legend().setAlignment(Qt.AlignBottom); chart.legend().setFont(QFont("Segoe UI", 9)); chart.setBackgroundPen(QColor(Qt.transparent))

    def _apply_chart_theme(self, chart: QChart, is_dark: bool):
        if is_dark:
            chart.setBackgroundBrush(QBrush(QColor("#273444")))
            chart.setTitleBrush(QBrush(QColor("#e5e7eb")))
            chart.legend().setLabelColor(QColor("#d1d5db"))
            for axis in chart.axes():
                axis.setLabelsBrush(QBrush(QColor("#9ca3af")))
                axis.setTitleBrush(QBrush(QColor("#9ca3af")))
                axis.setGridLinePen(QPen(QColor("#374151")))
                axis.setLinePen(QPen(QColor("#4b5563")))
        else:
            chart.setBackgroundBrush(QBrush(QColor("#ffffff")))
            chart.setTitleBrush(QBrush(QColor("#111827")))
            chart.legend().setLabelColor(QColor("#374151"))
            for axis in chart.axes():
                axis.setLabelsBrush(QBrush(QColor("#6b7280")))
                axis.setTitleBrush(QBrush(QColor("#6b7280")))
                axis.setGridLinePen(QPen(QColor("#e5e7eb")))
                axis.setLinePen(QPen(QColor("#d1d5db")))

    def update_theme_ui(self, is_dark: bool):
        for cv in [self.chart_view_bar, self.chart_view_pie, self.chart_view_line]:
            if cv.chart():
                self._apply_chart_theme(cv.chart(), is_dark)
                cv.update()
    def update_dashboard(self):
        tema_filter = self.cmb_tema.currentText(); subtema_filter = self.cmb_subtema.currentText(); filtered = []
        for d in self.raw_data:
            if tema_filter != "Todos" and d["tema"] != tema_filter: continue
            if subtema_filter != "Todos" and d["subtema"] != subtema_filter: continue
            filtered.append(d)
        count = len(filtered); total_cuantia = sum(d["cuantia"] for d in filtered); promedio = total_cuantia / count if count > 0 else 0
        self.lbl_kpi_total.setText(f"{count:,}"); self.lbl_kpi_cuantia.setText(f"${total_cuantia:,.0f}"); self.lbl_kpi_promedio.setText(f"${promedio:,.0f}")
        subtemas_vol = defaultdict(int); subtemas_cua = defaultdict(float); anios_vol = defaultdict(int)
        for d in filtered:
            sub = d["subtema"] if d["subtema"] else "OTROS"
            subtemas_vol[sub] += 1; subtemas_cua[sub] += d["cuantia"]
            if str(d["anio"]).isdigit(): anios_vol[int(d["anio"])] += 1
        chart_bar = QChart(); self._configure_chart_style(chart_bar, "Volumen de Procesos por Subtema")
        top_vol = sorted(subtemas_vol.items(), key=lambda x: x[1], reverse=True)[:7]
        if top_vol:
            series_bar = QBarSeries(); set0 = QBarSet("Procesos"); set0.setColor(QColor("#3b82f6")); categories = []; max_val_bar = 0
            for sub, val in top_vol:
                set0.append(val); categories.append(sub[:15] + "..." if len(sub) > 15 else sub)
                if val > max_val_bar: max_val_bar = val
            series_bar.append(set0); chart_bar.addSeries(series_bar)
            axisX_bar = QBarCategoryAxis(); axisX_bar.append(categories); axisX_bar.setLabelsFont(QFont("Segoe UI", 8)); chart_bar.addAxis(axisX_bar, Qt.AlignBottom); series_bar.attachAxis(axisX_bar)
            axisY_bar = QValueAxis(); axisY_bar.setLabelFormat("%d"); axisY_bar.setRange(0, max_val_bar * 1.1); chart_bar.addAxis(axisY_bar, Qt.AlignLeft); series_bar.attachAxis(axisY_bar)
        self.chart_view_bar.setChart(chart_bar)
        chart_pie = QChart(); self._configure_chart_style(chart_pie, "Exposición Financiera por Subtema")
        sorted_cua = sorted(subtemas_cua.items(), key=lambda x: x[1], reverse=True); top_5_cua = sorted_cua[:5]; otros_cua = sum(x[1] for x in sorted_cua[5:])
        if top_5_cua and sum(x[1] for x in sorted_cua) > 0:
            series_pie = QPieSeries(); series_pie.setHoleSize(0.4) 
            colors = ["#10b981", "#3b82f6", "#f59e0b", "#8b5cf6", "#ef4444", "#9ca3af"]; idx_color = 0
            for sub, val in top_5_cua:
                if val > 0: slice_ = series_pie.append(sub[:20], val); slice_.setBrush(QColor(colors[idx_color % len(colors)])); idx_color += 1
            if otros_cua > 0: slice_ = series_pie.append("OTROS", otros_cua); slice_.setBrush(QColor(colors[-1]))
            chart_pie.addSeries(series_pie)
        self.chart_view_pie.setChart(chart_pie)
        chart_line = QChart(); self._configure_chart_style(chart_line, "Tendencia de Volumen de Radicaciones por Año")
        sorted_anios = sorted(anios_vol.keys())
        if sorted_anios:
            series_line = QLineSeries(); series_line.setName("Radicaciones"); pen = series_line.pen(); pen.setWidth(3); pen.setColor(QColor("#8b5cf6")); series_line.setPen(pen); max_val_line = 0
            for anio in sorted_anios:
                val = anios_vol[anio]; series_line.append(float(anio), val)
                if val > max_val_line: max_val_line = val
            chart_line.addSeries(series_line)
            axisX_line = QValueAxis(); axisX_line.setLabelFormat("%.0f"); axisX_line.setTitleText("Año"); axisX_line.setTickCount(min(len(sorted_anios), 10))
            if len(sorted_anios) > 1: axisX_line.setRange(min(sorted_anios), max(sorted_anios))
            chart_line.addAxis(axisX_line, Qt.AlignBottom); series_line.attachAxis(axisX_line)
            axisY_line = QValueAxis(); axisY_line.setLabelFormat("%d"); axisY_line.setRange(0, max_val_line * 1.1); chart_line.addAxis(axisY_line, Qt.AlignLeft); series_line.attachAxis(axisY_line)
        self.chart_view_line.setChart(chart_line)

# ---------------------------------------------------------------------------
# VENTANA DETALLE DE PROCESO
# ---------------------------------------------------------------------------
class DetalleProcesoWindow(QWidget):
    def __init__(self, num_proceso: str, db_repo: DatabaseRepository):
        super().__init__()
        self.setObjectName("DetailWindow")
        self.setWindowTitle(f"Expediente: {num_proceso}")
        self.resize(1100, 750)
        self.db = db_repo
        self.num_proceso = str(num_proceso).strip()
        self.full_data = self.db.fetch_full_detail(self.num_proceso)
        self.sentencias_data = self.db.fetch_sentencias(self.num_proceso)
        self.calendar = BusinessCalendar(self.db.fetch_festivos())
        self.actuaciones_full_data = self.db.fetch_actuaciones_completas(self.num_proceso)
        
        self.current_novedad_id   = None
        self.model_nov = None 
        self.model_helena = None 
        self.model_folder = None
        
        self.main_layout = QVBoxLayout(self)
        self.setup_ui()
        
    @staticmethod
    def _formatear_numero_proceso_html(num: str) -> str:
        """
        Devuelve HTML con el número partido en bloques.
        Dígitos 13-16 (año) y 17-21 (consecutivo) en negrita.
        Ejemplo: 11001 31 03 001 <b>2023</b> <b>00001</b> 00
        """
        n = str(num).strip()
        if len(n) == 23:
            partes = [
                n[0:5],            # ciudad
                n[5:7],            # especialidad
                n[7:9],            # sub
                n[9:12],           # despacho
                f"<b>{n[12:16]}</b>",   # año  ← negrita
                f"<b>{n[16:21]}</b>",   # consecutivo ← negrita
                n[21:23],          # instancia
            ]
            return "&nbsp;".join(partes)
        return n

    def setup_ui(self):
        header_widget = QWidget()
        header_widget.setObjectName("Card")
        header_layout = QHBoxLayout(header_widget)
        header_layout.setContentsMargins(20, 10, 20, 10)   # menos margen vertical
        header_layout.setSpacing(20)

        num_proceso = str(self.full_data["Helena"][0])
        despacho    = str(self.full_data["Helena"][1])
        solicitante = str(self.full_data["Helena"][3]).upper()

        # ── Bloque izquierdo: número (con HTML) + despacho ────────────────
        left_layout = QVBoxLayout()
        left_layout.setSpacing(2)

        lbl_proc = QLabel()
        lbl_proc.setText(self._formatear_numero_proceso_html(num_proceso))
        lbl_proc.setTextFormat(Qt.RichText)
        lbl_proc.setObjectName("HeaderProcess")
        lbl_proc.setToolTip(f"Número original: {num_proceso}")

        lbl_despacho = QLabel(despacho.upper())
        lbl_despacho.setStyleSheet(
            "font-size: 11px; font-weight: 700; color: #6b7280; letter-spacing: 0.3px;"
        )
        lbl_despacho.setWordWrap(True)

        left_layout.addWidget(lbl_proc)
        left_layout.addWidget(lbl_despacho)

        # ── Bloque central: solicitante ───────────────────────────────────
        center_layout = QVBoxLayout()
        center_layout.setAlignment(Qt.AlignCenter)

        # Tamaño de fuente adaptable según la longitud del nombre
        font_size = 16 if len(solicitante) <= 40 else (13 if len(solicitante) <= 60 else 11)

        lbl_solic = QLabel(solicitante)
        lbl_solic.setAlignment(Qt.AlignCenter)
        lbl_solic.setWordWrap(True)
        lbl_solic.setStyleSheet(
            f"font-size: {font_size}px; font-weight: 800; color: #111827; font-family: 'Segoe UI';"
            "background-color: #f0f4ff; border-radius: 6px; padding: 6px 14px;"
        )
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(6); shadow.setOffset(0, 2)
        shadow.setColor(QColor(0, 0, 0, 25))
        lbl_solic.setGraphicsEffect(shadow)
        self._lbl_solicitante_header = lbl_solic

        center_layout.addWidget(lbl_solic)

        # ── Bloque derecho: badges en fila horizontal ─────────────────────
        right_layout = QHBoxLayout()
        right_layout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        right_layout.setSpacing(8)

        self._lbl_badge_warning = QLabel("⚠️ Sin Acceso SAMAI")
        self._lbl_badge_warning.setObjectName("BadgeWarning")
        right_layout.addWidget(self._lbl_badge_warning)

        if self.sentencias_data["segunda_instancia"]:
            lbl_sentencia = QLabel("⚖️ 2da Instancia")
            lbl_sentencia.setObjectName("BadgeSecondInstance")
            if self.sentencias_data["fecha_segunda"]:
                lbl_sentencia.setToolTip(f"Fecha: {self.sentencias_data['fecha_segunda'].strftime('%d/%m/%Y')}")
        elif self.sentencias_data["primera_instancia"]:
            lbl_sentencia = QLabel("⚖️ 1ra Instancia")
            lbl_sentencia.setObjectName("BadgeFirstInstance")
            if self.sentencias_data["fecha_primera"]:
                lbl_sentencia.setToolTip(f"Fecha: {self.sentencias_data['fecha_primera'].strftime('%d/%m/%Y')}")
        else:
            lbl_sentencia = QLabel("⚖️ Sin Sentencia")
            lbl_sentencia.setObjectName("BadgeNoSentence")
        self._lbl_sentencia_badge = lbl_sentencia
        right_layout.addWidget(lbl_sentencia)

        header_layout.addLayout(left_layout, 5)
        header_layout.addLayout(center_layout, 6)
        header_layout.addLayout(right_layout, 4)
        self.main_layout.addWidget(header_widget)

        self.tabs = QTabWidget(); self.main_layout.addWidget(self.tabs)
        
        self.tab_datos = QWidget(); self.setup_tab_datos(); self.tabs.addTab(self.tab_datos, "Datos Proceso")
        self.tab_ficha_procesal = QWidget(); self.setup_tab_ficha_procesal(); self.tabs.insertTab(1, self.tab_ficha_procesal, "Ficha Procesal ✨")
        self.tab_actuaciones = QWidget(); self.setup_tab_actuaciones(); self.tabs.addTab(self.tab_actuaciones, "Actuaciones")
        self.tab_novedades = QWidget(); self.setup_tab_novedades(); self.tabs.addTab(self.tab_novedades, "Novedades")
        self.tab_helena = QWidget(); self.setup_tab_helena(); self.tabs.addTab(self.tab_helena, "Helena")
        self.tab_data_adicional = QWidget(); self.setup_tab_data_adicional(); self.tabs.addTab(self.tab_data_adicional, "Data Adicional")
        self.tab_instancias = QWidget(); self.setup_tab_instancias(); self.tabs.addTab(self.tab_instancias, "Instancias")
        self.tab_carpeta = QWidget(); self.setup_tab_carpeta(); self.tabs.addTab(self.tab_carpeta, "Carpeta")
        self.tab_apoderado = QWidget(); self.setup_tab_apoderado(); self.tabs.addTab(self.tab_apoderado, "Apoderado")
        
        # Etapas: deshabilitada (placeholder)
        idx_etapas = self.tabs.addTab(QWidget(), "Etapas")
        self.tabs.setTabEnabled(idx_etapas, False)

        # Sentencias: pestaña activa con datos reales
        self.tab_sentencias = QWidget()
        self.setup_tab_sentencias()
        self.tabs.addTab(self.tab_sentencias, "Sentencias")

        if self.num_proceso.upper().startswith("M"):
            self.tabs.setTabEnabled(1, False)
            self.tabs.setTabToolTip(1, "Los procesos MASC no contienen actuaciones")

    def create_field_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setProperty("class", "FieldLabel")
        return lbl

    def create_readonly(self, text: str) -> QLineEdit:
        le = QLineEdit(str(text))
        le.setReadOnly(True)
        le.setCursorPosition(0)
        return le

    def create_btn(self, text: str, func) -> QPushButton:
        btn = QPushButton(text)
        btn.setCursor(Qt.PointingHandCursor)
        if func:
            btn.clicked.connect(func)
        return btn

    def create_link_widget(self, url):
        w = QWidget()
        l = QHBoxLayout(w)
        l.setContentsMargins(0, 0, 0, 0)
        inp = QLineEdit(str(url))
        inp.setReadOnly(True)
        btn = QPushButton("↗️")
        btn.setObjectName("BtnLink")
        btn.setFixedSize(30, 25)
        btn.setCursor(Qt.PointingHandCursor)
        if url:
            btn.clicked.connect(lambda: webbrowser.open(str(url)))
        else:
            btn.setEnabled(False)
        l.addWidget(inp)
        l.addWidget(btn)
        return w

    def setup_tab_ficha_procesal(self):
        layout = QHBoxLayout(self.tab_ficha_procesal)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(20)
        
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(15)
        
        etapa_calculada, proxima_inferida = LegalAnalyticsEngine.infer_stage(self.actuaciones_full_data)
        color_sem, text_sem = LegalAnalyticsEngine.calcular_semaforo(self.actuaciones_full_data)
        
        if self.sentencias_data["segunda_instancia"]: inst_txt = "Segunda Instancia"
        elif self.sentencias_data["primera_instancia"]: inst_txt = "Primera Instancia"
        else: inst_txt = "En Curso / Sin Sentencia"
        
        def create_analytic_card(title, value, color="#2563eb"):
            card = QFrame()
            card.setObjectName("AnalyticCard")
            clay = QVBoxLayout(card)
            lbl_t = QLabel(title)
            lbl_t.setObjectName("AnalyticTitle")
            lbl_v = QLabel(value)
            lbl_v.setObjectName("AnalyticValue")
            lbl_v.setStyleSheet(f"color: {color};")
            clay.addWidget(lbl_t)
            clay.addWidget(lbl_v)
            self._analytic_value_labels.append((lbl_v, color))
            return card

        if not hasattr(self, '_analytic_value_labels'):
            self._analytic_value_labels = []
        else:
            self._analytic_value_labels.clear()
            
        left_layout.addWidget(create_analytic_card("📌 Instancia Actual", inst_txt))
        left_layout.addWidget(create_analytic_card("🎯 Etapa Procesal", etapa_calculada, "#8b5cf6"))
        left_layout.addWidget(create_analytic_card("⏭️ Próxima Actuación", proxima_inferida, "#f59e0b"))
        left_layout.addWidget(create_analytic_card("⏳ Estado de Términos", text_sem, color_sem))
        
        gb_apod = QGroupBox("Apoderados Activos")
        lay_apod = QVBoxLayout(gb_apod)
        apoderados = self.db.fetch_apoderados(self.num_proceso)
        activos = [ap[1] for ap in apoderados if str(ap[3]).strip().lower() == 'activo']
        if activos:
            for a in activos: 
                lay_apod.addWidget(QLabel(f"👤 {a}"))
        else:
            lay_apod.addWidget(QLabel("Sin apoderados activos registrados."))
        left_layout.addWidget(gb_apod)
        left_layout.addStretch()
        
        right_panel = QGroupBox("Timeline Procesal Analítico")
        right_layout = QVBoxLayout(right_panel)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background-color: transparent; }")
        
        scroll_content = QWidget()
        scroll_content.setStyleSheet("background-color: transparent;")
        slay = QVBoxLayout(scroll_content)
        slay.setContentsMargins(10, 10, 10, 10)
        slay.setSpacing(0)
        
        total_acts = len(self.actuaciones_full_data)
        for i, act in enumerate(self.actuaciones_full_data):
            raw_fecha = act[2]
            if isinstance(raw_fecha, (date, datetime)):
                fecha = raw_fecha.strftime("%d/%m/%Y")
            elif isinstance(raw_fecha, str) and raw_fecha:
                try:
                    fecha = datetime.strptime(raw_fecha[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
                except ValueError:
                    fecha = str(raw_fecha)
            else:
                fecha = ""
            act_name = str(act[3] or "")
            act_note = str(act[4] or "")
            
            node_widget = QWidget()
            nlay = QHBoxLayout(node_widget)
            nlay.setContentsMargins(0, 0, 0, 0)
            
            indicator = TimelineIndicator(is_first=(i==0), is_last=(i==total_acts-1))
            
            card = QFrame()
            card.setObjectName("TimelineCard")
            clay = QVBoxLayout(card)
            
            lbl_date = QLabel(fecha)
            lbl_date.setObjectName("TimelineDate")
            
            lbl_act = QLabel(act_name)
            lbl_act.setObjectName("TimelineAct")
            lbl_act.setWordWrap(True)
            
            lbl_ano = QLabel(act_note)
            lbl_ano.setObjectName("TimelineAno")
            lbl_ano.setWordWrap(True)
            
            clay.addWidget(lbl_date)
            clay.addWidget(lbl_act)
            if act_note.strip(): 
                clay.addWidget(lbl_ano)
            
            nlay.addWidget(indicator)
            nlay.addWidget(card)
            
            slay.addWidget(node_widget)
            
        slay.addStretch()
        scroll.setWidget(scroll_content)
        right_layout.addWidget(scroll)
        
        splitter = QSplitter(Qt.Horizontal)
        left_widget_container = QWidget()
        left_widget_container.setLayout(left_layout)
        splitter.addWidget(left_widget_container)
        splitter.addWidget(right_panel)
        splitter.setSizes([350, 750])
        
        layout.addWidget(splitter)

    def _es_despacho_administrativo(self) -> bool:
        """True cuando el despacho corresponde a jurisdicción administrativa o Consejo de Estado."""
        d = str(self.full_data["Helena"][1]).lower()
        return "administrativo" in d or "consejo de estado" in d

    @staticmethod
    def _formatear_cuantia(valor) -> str:
        """Devuelve el valor con símbolo $ y separador de miles. Ej: $1,250,000,000"""
        try:
            num = int(str(valor).replace(",", "").replace(".", "").replace("$", "").strip())
            return f"${num:,}"
        except (ValueError, TypeError):
            return str(valor) if valor else ""

    def setup_tab_datos(self):
        layout = QHBoxLayout(self.tab_datos)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(32)
        left_col = QVBoxLayout()
        left_col.setSpacing(24)

        gb_gen = QGroupBox("Datos del Proceso")
        form = QFormLayout()
        form.setSpacing(12)
        form.setContentsMargins(20, 30, 20, 20)
        h = self.full_data["Helena"]

        # Solicitante: mayúsculas + negrita
        le_solic = self.create_readonly(str(h[3]).upper())
        le_solic.setStyleSheet(
            "font-weight: 700; color: #111827; background-color: #f0f4ff;"
            "border: 1px solid #c7d2fe; border-radius: 6px; padding: 8px;"
        )

        campos_gen = [
            ("Número de Proceso:", h[0]),
            ("Despacho:",          h[1]),
            ("Tipo de Proceso:",   h[2]),
        ]
        for lbl_text, valor in campos_gen:
            form.addRow(self.create_field_label(lbl_text), self.create_readonly(valor))
        form.addRow(self.create_field_label("Solicitante:"), le_solic)
        form.addRow(self.create_field_label("Abogado Asignado:"), self.create_readonly(h[4]))
        form.addRow(self.create_field_label("Fecha:"),            self.create_readonly(h[5]))
        gb_gen.setLayout(form)
        left_col.addWidget(gb_gen)

        gb_tema = QGroupBox("Tema del Proceso")
        grid = QGridLayout()
        grid.setSpacing(16)
        grid.setContentsMargins(20, 30, 20, 20)
        d = self.full_data["Data"]

        # Dependencia: mayúsculas + negrita
        le_dep = self.create_readonly(str(d[2]).upper())
        le_dep.setMinimumWidth(300)
        le_dep.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        le_dep.setStyleSheet("font-weight: 700; color: #111827;")

        # Cuantía formateada
        le_cuantia = self.create_readonly(self._formatear_cuantia(d[3]))
        le_cuantia.setStyleSheet("font-weight: 600; color: #1d4ed8;")

        grid.addWidget(self.create_field_label("Tema"),       0, 0); grid.addWidget(self.create_readonly(str(d[0]).upper()), 0, 1)
        grid.addWidget(self.create_field_label("Subtema"),    0, 2); grid.addWidget(self.create_readonly(str(d[1]).upper()), 0, 3)
        grid.addWidget(self.create_field_label("Dependencia"),1, 0); grid.addWidget(le_dep,      1, 1, 1, 3)
        grid.addWidget(self.create_field_label("Cuantía"),    2, 0); grid.addWidget(le_cuantia,  2, 1)
        gb_tema.setLayout(grid)
        left_col.addWidget(gb_tema)
        left_col.addStretch()

        # ── Columna derecha: botones ───────────────────────────────────────
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 15, 0, 0)
        right_col.setSpacing(12)

        btn_carpeta = self.create_btn("📂 Abrir Carpeta Digital", self.abrir_carpeta_digital)
        btn_carpeta.setObjectName("BtnSecondary")
        btn_notif   = self.create_btn("📧 Enviar Notificación", None)
        btn_notif.setObjectName("BtnSecondary")
        right_col.addWidget(btn_carpeta)
        right_col.addWidget(btn_notif)

        # Botones SAMAI: solo para jurisdicción administrativa
        if self._es_despacho_administrativo():
            btn_samai = self.create_btn("⚖️ Acceder a SAMAI", self.abrir_samai_lista)
            btn_samai.setObjectName("BtnPrimary")
            btn_rama  = self.create_btn("🏛️ Expediente SAMAI (Rama)", self.abrir_samai_expediente)
            btn_rama.setObjectName("BtnSecondary")
            right_col.addWidget(btn_samai)
            right_col.addWidget(btn_rama)

        right_col.addStretch()
        layout.addLayout(left_col, 75)
        layout.addLayout(right_col, 25)

    def setup_tab_actuaciones(self):
        layout = QVBoxLayout(self.tab_actuaciones)
        splitter = QSplitter(Qt.Vertical)
        splitter.setHandleWidth(3)

        top_widget = QWidget()
        top_lay = QVBoxLayout(top_widget)
        top_lay.setContentsMargins(0, 0, 0, 0)

        self.tbl_act_full = QTableView()
        self.tbl_act_full.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tbl_act_full.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tbl_act_full.setAlternatingRowColors(False)
        self.tbl_act_full.verticalHeader().setVisible(False)
        self.tbl_act_full.horizontalHeader().setStretchLastSection(True)

        headers = ["Num Proceso", "Radicado Instancia", "Fecha Actuación", "Actuación", "Anotación (Oculta)", "F. Inicio", "F. Fin", "F. Registro"]
        self.model_act = ActuacionesTableModel(self.actuaciones_full_data, headers, date_col_idx=2)

        # Delegate para mostrar la fecha siempre como DD/MM/YYYY
        class FechaDelegate(QStyledItemDelegate):
            def displayText(self, value, locale):
                if not value:
                    return ""
                # Si ya está en DD/MM/YYYY devolver tal cual
                s = str(value).strip()
                if len(s) == 10 and s[2] == "/" and s[5] == "/":
                    return s
                # Intentar parsear YYYY-MM-DD
                try:
                    return datetime.strptime(s[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
                except Exception:
                    return s

        self._fecha_delegate = FechaDelegate(self.tbl_act_full)
        self.tbl_act_full.setItemDelegateForColumn(2, self._fecha_delegate)

        self.proxy_act = QSortFilterProxyModel()
        self.proxy_act.setSourceModel(self.model_act)
        self.proxy_act.setSortRole(Qt.UserRole)

        self.tbl_act_full.setModel(self.proxy_act)
        self.tbl_act_full.setSortingEnabled(True)
        self.tbl_act_full.sortByColumn(2, Qt.DescendingOrder)

        h = self.tbl_act_full.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.Interactive)
        # Columnas 0 y 1: ajustar al contenido automáticamente
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)

        for i in [4, 5, 6, 7]:
            self.tbl_act_full.setColumnHidden(i, True)

        self.tbl_act_full.clicked.connect(self.on_actuacion_clicked)
        self.tbl_act_full.selectionModel().selectionChanged.connect(self.on_actuacion_selection)
        top_lay.addWidget(self.tbl_act_full)

        bot_widget = QWidget()
        bot_lay = QVBoxLayout(bot_widget)
        row1 = QHBoxLayout()
        self.inp_act_fecha   = self.create_readonly("")
        self.inp_act_nombre  = self.create_readonly("")
        row1.addWidget(self.create_field_label("Fecha:"))
        row1.addWidget(self.inp_act_fecha)
        row1.addWidget(self.create_field_label("Actuación:"))
        row1.addWidget(self.inp_act_nombre)
        self.txt_act_anotacion = QTextEdit()
        self.txt_act_anotacion.setReadOnly(True)
        bot_lay.addLayout(row1)
        bot_lay.addWidget(self.create_field_label("Anotación"))
        bot_lay.addWidget(self.txt_act_anotacion)

        splitter.addWidget(top_widget)
        splitter.addWidget(bot_widget)
        splitter.setStretchFactor(0, 6)
        splitter.setStretchFactor(1, 4)
        layout.addWidget(splitter)

    def setup_tab_novedades(self):
        layout = QVBoxLayout(self.tab_novedades)
        self.tbl_novedades = QTableView()
        self.tbl_novedades.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tbl_novedades.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tbl_novedades.setAlternatingRowColors(True); self.tbl_novedades.verticalHeader().setVisible(False)
        self.tbl_novedades.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.tbl_novedades, 60)

        gb_edit = QGroupBox("Detalle de Novedad / Cálculo"); grid = QGridLayout()
        self.inp_nov_novedad = DoubleClickableLineEdit(); self.inp_nov_novedad.setPlaceholderText("Doble clic para buscar...")
        self.inp_nov_novedad.doubleClicked.connect(self.abrir_popup_actuaciones)
        self.inp_nov_f_notifica = QDateEdit(); self.inp_nov_f_notifica.setCalendarPopup(True); self.inp_nov_f_notifica.setDate(QDate.currentDate())
        self.inp_nov_dias = QSpinBox(); self.inp_nov_dias.setRange(0, 365)
        
        self.inp_nov_f_limite = QLineEdit()
        self.inp_nov_f_limite.setPlaceholderText("DD/MM/YYYY")
        self.inp_nov_f_limite.setToolTip("La fecha se calcula automáticamente, pero puede modificarla manualmente si es necesario.")
        self.inp_nov_f_limite.setStyleSheet("color: red; font-weight: bold;")
        
        self.inp_nov_f_enviado = DateEditManual()
        
        self.btn_clear_env = QPushButton("✕")
        self.btn_clear_env.setFixedSize(24, 24)
        self.btn_clear_env.setToolTip("Borrar fecha (NULL)")
        self.btn_clear_env.clicked.connect(self.inp_nov_f_enviado.clear)

        lay_env = QHBoxLayout()
        lay_env.setContentsMargins(0, 0, 0, 0)
        lay_env.addWidget(self.inp_nov_f_enviado)
        lay_env.addWidget(self.btn_clear_env)
        
        self.txt_nov_obs = QTextEdit(); self.txt_nov_obs.setMaximumHeight(50)
        self.inp_nov_f_notifica.dateChanged.connect(self.recalcular); self.inp_nov_dias.valueChanged.connect(self.recalcular)

        grid.addWidget(self.create_field_label("Novedad:"), 0, 0); grid.addWidget(self.inp_nov_novedad, 0, 1, 1, 3)
        grid.addWidget(self.create_field_label("F. Notificación:"), 1, 0); grid.addWidget(self.inp_nov_f_notifica, 1, 1)
        grid.addWidget(self.create_field_label("Días Hábiles:"), 1, 2); grid.addWidget(self.inp_nov_dias, 1, 3)
        grid.addWidget(self.create_field_label("F. Límite:"), 2, 0); grid.addWidget(self.inp_nov_f_limite, 2, 1)
        grid.addWidget(self.create_field_label("F. Enviado:"), 3, 0); grid.addLayout(lay_env, 3, 1)
        grid.addWidget(self.create_field_label("Observaciones:"), 4, 0); grid.addWidget(self.txt_nov_obs, 4, 1, 1, 3)

        btn_box = QHBoxLayout(); btn_box.addStretch()
        
        self.btn_eliminar_nov = QPushButton("🗑 Eliminar")
        self.btn_eliminar_nov.setObjectName("BtnEliminar")
        self.btn_eliminar_nov.clicked.connect(self.eliminar_novedad_ui)
        self.btn_eliminar_nov.setEnabled(False)
        
        self.btn_limpiar = QPushButton("Limpiar"); self.btn_limpiar.setObjectName("BtnLimpiar"); self.btn_limpiar.clicked.connect(self.limpiar_form_novedad)
        self.btn_guardar = QPushButton("💾 Guardar"); self.btn_guardar.setObjectName("BtnGuardar"); self.btn_guardar.clicked.connect(self.guardar_novedad)
        
        btn_box.addWidget(self.btn_eliminar_nov)
        btn_box.addWidget(self.btn_limpiar)
        btn_box.addWidget(self.btn_guardar)
        
        grid.addLayout(btn_box, 5, 1, 1, 3)
        gb_edit.setLayout(grid); layout.addWidget(gb_edit, 40)
        
        self.refresh_novedades_table()
        self.tbl_novedades.clicked.connect(self.on_novedad_clicked)
        self.recalcular()

    def setup_tab_helena(self):
        layout = QVBoxLayout(self.tab_helena); splitter = QSplitter(Qt.Vertical)
        top_widget = QWidget(); top_lay = QVBoxLayout(top_widget)
        self.tbl_helena = QTableView()
        self.tbl_helena.setSelectionBehavior(QAbstractItemView.SelectRows); self.tbl_helena.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tbl_helena.setAlternatingRowColors(True); self.tbl_helena.verticalHeader().setVisible(False)
        self.tbl_helena.horizontalHeader().setStretchLastSection(True)

        raw_data = self.db.fetch_expediente_helena(self.num_proceso)
        headers = ["Link (Doble Clic)", "Tipo", "F. Notificación", "F. Creación", "Archivo"]
        self.model_helena = TableModel(raw_data, headers)
        self.proxy_helena = QSortFilterProxyModel(); self.proxy_helena.setSourceModel(self.model_helena)
        self.tbl_helena.setModel(self.proxy_helena); self.tbl_helena.setColumnWidth(0, 350)
        self.tbl_helena.doubleClicked.connect(self.open_helena_link)
        self.tbl_helena.clicked.connect(self.on_helena_clicked)
        top_lay.addWidget(self.tbl_helena)

        bot_widget = QWidget(); bot_widget.setObjectName("Card"); bot_lay = QHBoxLayout(bot_widget)
        self.lbl_helena_file = QLabel("Seleccione un archivo para descargar"); self.lbl_helena_file.setStyleSheet("color: #7f8c8d; font-style: italic;")
        self.btn_descargar = QPushButton("📥 Descargar Selección"); self.btn_descargar.setObjectName("BtnDescargar"); self.btn_descargar.setCursor(Qt.PointingHandCursor); self.btn_descargar.setEnabled(False)
        self.btn_descargar.clicked.connect(self.download_helena_file)
        self.btn_descargar_todo = QPushButton("📦 Descargar Todo"); self.btn_descargar_todo.setObjectName("BtnDescargarTodo"); self.btn_descargar_todo.setCursor(Qt.PointingHandCursor)
        self.btn_descargar_todo.clicked.connect(self.download_all_helena_files)
        
        bot_lay.addWidget(self.lbl_helena_file); bot_lay.addStretch(); bot_lay.addWidget(self.btn_descargar_todo); bot_lay.addWidget(self.btn_descargar)
        splitter.addWidget(top_widget); splitter.addWidget(bot_widget); layout.addWidget(splitter)

    def setup_tab_data_adicional(self):
        layout = QVBoxLayout(self.tab_data_adicional); gb = QGroupBox("Información Adicional del Proceso"); form = QFormLayout()
        d = self.full_data["Data"]
        form.addRow(self.create_field_label("Tema:"), self.create_readonly(d[0]))
        form.addRow(self.create_field_label("Subtema:"), self.create_readonly(d[1]))
        form.addRow(self.create_field_label("Apoderado Contraparte:"), self.create_readonly(d[6]))
        form.addRow(self.create_field_label("Secretaría Generadora:"), self.create_readonly(d[2]))
        form.addRow(self.create_field_label("Cuantía:"), self.create_readonly(d[3]))
        form.addRow(self.create_field_label("Link Exp. Rama:"), self.create_link_widget(d[4]))
        form.addRow(self.create_field_label("Link Litigio:"), self.create_link_widget(d[5]))
        gb.setLayout(form); layout.addWidget(gb); layout.addStretch()

    def setup_tab_instancias(self):
        layout = QVBoxLayout(self.tab_instancias)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        splitter = QSplitter(Qt.Vertical)
        splitter.setHandleWidth(6)

        # ── Panel superior: resumen compacto de sentencias ────────────────
        top_widget = QWidget()
        top_lay = QVBoxLayout(top_widget)
        top_lay.setContentsMargins(0, 0, 0, 0)
        top_lay.setSpacing(6)

        gb_resumen = QGroupBox("Resumen de Instancias y Sentencias")
        resumen_lay = QHBoxLayout(gb_resumen)
        resumen_lay.setContentsMargins(16, 14, 16, 10)
        resumen_lay.setSpacing(20)

        sd = self.sentencias_data
        for inst, flag, fecha_key, badge_obj in [
            ("1ra Instancia", "primera_instancia", "fecha_primera", "BadgeFirstInstance"),
            ("2da Instancia", "segunda_instancia", "fecha_segunda", "BadgeSecondInstance"),
        ]:
            if sd.get(flag):
                f = sd.get(fecha_key)
                txt = f"⚖️ {inst}  ·  {f.strftime('%d/%m/%Y') if f else 'sin fecha'}"
                lbl = QLabel(txt)
                lbl.setObjectName(badge_obj)
            else:
                lbl = QLabel(f"⬜ {inst}  ·  Sin sentencia")
                lbl.setStyleSheet(
                    "background:#f3f4f6; color:#6b7280; padding:6px 14px;"
                    "border-radius:8px; font-weight:600; font-size:12px;"
                )
            resumen_lay.addWidget(lbl)

        resumen_lay.addStretch()
        top_lay.addWidget(gb_resumen)

        # Tabla principal de instancias (cargada al iniciar con los datos del proceso)
        self.tbl_instancias = QTableView()
        self.tbl_instancias.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tbl_instancias.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tbl_instancias.setAlternatingRowColors(True)
        self.tbl_instancias.verticalHeader().setVisible(False)
        self.tbl_instancias.horizontalHeader().setStretchLastSection(True)

        raw_data = self.db.fetch_instancias(self.num_proceso)
        headers  = ["Radicación Instancia", "Fecha", "Ponente", "Proceso", "Asunto", "Despachos", "Corporación"]
        self.model_inst  = TableModel(raw_data, headers)
        self.proxy_inst  = QSortFilterProxyModel()
        self.proxy_inst.setSourceModel(self.model_inst)
        self.tbl_instancias.setModel(self.proxy_inst)
        self.tbl_instancias.horizontalHeader().resizeSection(0, 180)
        self.tbl_instancias.horizontalHeader().resizeSection(2, 200)
        top_lay.addWidget(self.tbl_instancias)
        splitter.addWidget(top_widget)

        # ── Panel inferior: botones SAMAI operando sobre la fila seleccionada ──
        bottom_widget = QFrame()
        bottom_widget.setObjectName("Card")
        bottom_lay = QVBoxLayout(bottom_widget)
        bottom_lay.setContentsMargins(16, 12, 16, 12)
        bottom_lay.setSpacing(8)

        lbl_hint = QLabel(
            "ℹ️ Seleccione una fila en la tabla para habilitar el acceso directo al expediente en SAMAI."
        )
        lbl_hint.setStyleSheet("color:#6b7280; font-size:12px; font-style:italic;")
        bottom_lay.addWidget(lbl_hint)

        btn_row = QHBoxLayout()
        self.btn_inst_gestion = QPushButton("⚖️ Acceder a SAMAI (Gestión)")
        self.btn_inst_gestion.setObjectName("BtnPrimary")
        self.btn_inst_gestion.setCursor(Qt.PointingHandCursor)
        self.btn_inst_gestion.clicked.connect(self._inst_abrir_samai_gestion)

        self.btn_inst_rama = QPushButton("🏛️ Expediente SAMAI (Rama)")
        self.btn_inst_rama.setObjectName("BtnSecondary")
        self.btn_inst_rama.setCursor(Qt.PointingHandCursor)
        self.btn_inst_rama.clicked.connect(self._inst_abrir_samai_rama)

        btn_row.addWidget(self.btn_inst_gestion)
        btn_row.addWidget(self.btn_inst_rama)
        btn_row.addStretch()
        bottom_lay.addLayout(btn_row)
        splitter.addWidget(bottom_widget)

        splitter.setSizes([420, 80])
        layout.addWidget(splitter)

    def _inst_get_selected_row(self):
        """Devuelve (radicacion, corporacion) de la fila seleccionada en tbl_instancias,
        o None si no hay selección o los campos están vacíos."""
        indexes = self.tbl_instancias.selectionModel().selectedRows()
        if not indexes:
            QMessageBox.warning(
                self, "Aviso",
                "Por favor, seleccione una instancia de la lista."
            )
            return None
        src_idx  = self.proxy_inst.mapToSource(indexes[0])
        row_data = self.model_inst.get_row_data(src_idx.row())
        radicacion  = str(row_data[0] or "").strip()
        corporacion = str(row_data[6] or "").strip()
        if not radicacion or not corporacion:
            QMessageBox.warning(
                self, "Error de Datos",
                "La instancia seleccionada no contiene datos válidos "
                "en Radicación o Corporación."
            )
            return None
        return radicacion, corporacion

    def _inst_abrir_samai_rama(self):
        result = self._inst_get_selected_row()
        if result is None:
            return
        radicacion, corporacion = result
        url = (
            "https://samai.consejodeestado.gov.co/PaginasTransversales/"
            f"DocumentosExpediente.aspx?numproceso={radicacion}&corporacion={corporacion}"
        )
        webbrowser.open(url)

    def _inst_abrir_samai_gestion(self):
        result = self._inst_get_selected_row()
        if result is None:
            return
        radicacion, corporacion = result
        url = (
            "https://samai.consejodeestado.gov.co/Vistas/Casos/"
            f"list_procesos.aspx?guid={radicacion}{corporacion}"
        )
        webbrowser.open(url)

    def setup_tab_carpeta(self):
        layout = QVBoxLayout(self.tab_carpeta)
        self.tbl_carpeta = QTableView()
        self.tbl_carpeta.setSelectionBehavior(QAbstractItemView.SelectRows); self.tbl_carpeta.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tbl_carpeta.setAlternatingRowColors(True); self.tbl_carpeta.verticalHeader().setVisible(False)
        self.tbl_carpeta.horizontalHeader().setStretchLastSection(True)
        self.tbl_carpeta.doubleClicked.connect(self.on_carpeta_double_click)
        self.refresh_folder_table()
        layout.addWidget(self.tbl_carpeta)

        # ── Formulario para ingresar / actualizar ruta personalizada ──────
        gb_ruta = QGroupBox("Establecer Ruta Personalizada")
        ruta_lay = QVBoxLayout(gb_ruta)
        ruta_lay.setContentsMargins(12, 14, 12, 12)
        ruta_lay.setSpacing(8)

        lbl_hint_ruta = QLabel(
            "Ingrese o pegue una ruta de carpeta válida, o use el botón para explorar. "
            "Si la ruta no existe en disco, se mostrará 'Error al guardar'."
        )
        lbl_hint_ruta.setStyleSheet("color: #6b7280; font-size: 12px; font-style: italic;")
        lbl_hint_ruta.setWordWrap(True)
        ruta_lay.addWidget(lbl_hint_ruta)

        inp_row = QHBoxLayout()
        inp_row.setSpacing(8)
        self.inp_ruta_carpeta = QLineEdit()
        self.inp_ruta_carpeta.setPlaceholderText(
            f"Ruta predeterminada: {os.path.join(DEFAULT_PROCESS_PATH, self.num_proceso)}"
        )
        ruta_guardada = self.db.check_custom_folder(self.num_proceso)
        if ruta_guardada:
            self.inp_ruta_carpeta.setText(ruta_guardada)
        inp_row.addWidget(self.inp_ruta_carpeta, 1)

        btn_explorar = QPushButton("📂 Explorar")
        btn_explorar.setObjectName("BtnSecondary")
        btn_explorar.setCursor(Qt.PointingHandCursor)
        btn_explorar.clicked.connect(self._explorar_ruta_carpeta)
        inp_row.addWidget(btn_explorar)

        btn_guardar_ruta = QPushButton("💾 Guardar Ruta")
        btn_guardar_ruta.setObjectName("BtnGuardar")
        btn_guardar_ruta.setCursor(Qt.PointingHandCursor)
        btn_guardar_ruta.clicked.connect(self._guardar_ruta_carpeta)
        inp_row.addWidget(btn_guardar_ruta)

        ruta_lay.addLayout(inp_row)
        layout.addWidget(gb_ruta)

        action_layout = QHBoxLayout()
        lbl_info = QLabel("ℹ️ Doble clic en 'Ruta_Carpeta' también permite editar con el explorador.")
        lbl_info.setStyleSheet("color: #7f8c8d; font-style: italic;")
        self.btn_eliminar_carpeta = QPushButton("🗑️ Eliminar Ruta Personalizada (Restaurar Defecto)")
        self.btn_eliminar_carpeta.setObjectName("BtnEliminar"); self.btn_eliminar_carpeta.setCursor(Qt.PointingHandCursor)
        self.btn_eliminar_carpeta.clicked.connect(self.borrar_carpeta_custom)
        action_layout.addWidget(lbl_info); action_layout.addStretch(); action_layout.addWidget(self.btn_eliminar_carpeta)
        layout.addLayout(action_layout); layout.addStretch()

    def _explorar_ruta_carpeta(self):
        """Abre el explorador y carga la selección en el campo de texto."""
        ruta_actual = self.inp_ruta_carpeta.text().strip()
        inicio = ruta_actual if ruta_actual and os.path.exists(ruta_actual) else "C:\\"
        folder = QFileDialog.getExistingDirectory(self, "Seleccione carpeta", inicio)
        if folder:
            self.inp_ruta_carpeta.setText(folder.replace("/", "\\"))

    def _guardar_ruta_carpeta(self):
        """Valida y guarda la ruta del campo de texto en la BD."""
        ruta = self.inp_ruta_carpeta.text().strip().replace("/", "\\")
        if not ruta or not os.path.exists(ruta):
            QMessageBox.critical(
                self, "Error al guardar",
                "La ruta ingresada no es válida o no existe en el sistema de archivos.\n"
                "Verifique la ruta e intente nuevamente."
            )
            return
        if self.db.upsert_folder_path(self.num_proceso, ruta):
            QMessageBox.information(self, "Éxito", "Ruta guardada correctamente.")
            self.refresh_folder_table()
        else:
            QMessageBox.critical(
                self, "Error al guardar",
                "No fue posible guardar la ruta en la base de datos."
            )

    def setup_tab_sentencias(self):
        """Carga y muestra las sentencias de la tabla Sentencias con el mismo formato
        visual que la ventana 'Análisis de Sentencias y Fallos'."""
        layout = QVBoxLayout(self.tab_sentencias)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        # ── Resumen de instancias (badges) ────────────────────────────────
        gb_resumen = QGroupBox("Estado de Sentencias")
        resumen_lay = QHBoxLayout(gb_resumen)
        resumen_lay.setContentsMargins(16, 14, 16, 10)
        resumen_lay.setSpacing(20)
        sd = self.sentencias_data
        for inst, flag, fecha_key, badge_obj in [
            ("1ra Instancia", "primera_instancia", "fecha_primera", "BadgeFirstInstance"),
            ("2da Instancia", "segunda_instancia", "fecha_segunda", "BadgeSecondInstance"),
        ]:
            if sd.get(flag):
                f = sd.get(fecha_key)
                txt = f"⚖️ {inst}  ·  {f.strftime('%d/%m/%Y') if f else 'sin fecha'}"
                lbl = QLabel(txt)
                lbl.setObjectName(badge_obj)
            else:
                lbl = QLabel(f"⬜ {inst}  ·  Sin sentencia")
                lbl.setStyleSheet(
                    "background:#f3f4f6; color:#6b7280; padding:6px 14px;"
                    "border-radius:8px; font-weight:600; font-size:12px;"
                )
            resumen_lay.addWidget(lbl)

        # Leyenda de colores
        leyenda_lay = QHBoxLayout()
        for color, texto in [
            ("#dcfce7", "✅ Favorable sin costas"),
            ("#fef9c3", "⚠️ Favorable con costas"),
            ("#fee2e2", "❌ Desfavorable"),
        ]:
            lbl_ley = QLabel(texto)
            lbl_ley.setStyleSheet(
                f"background-color:{color}; color:#374151; padding:4px 10px;"
                "border-radius:6px; font-size:11px; font-weight:600;"
            )
            leyenda_lay.addWidget(lbl_ley)
        leyenda_lay.addStretch()
        resumen_lay.addLayout(leyenda_lay)
        resumen_lay.addStretch()
        layout.addWidget(gb_resumen)

        # ── Tabla principal ───────────────────────────────────────────────
        self.tbl_sentencias = QTableView()
        self.tbl_sentencias.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tbl_sentencias.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tbl_sentencias.setAlternatingRowColors(False)
        self.tbl_sentencias.verticalHeader().setVisible(False)
        self.tbl_sentencias.horizontalHeader().setStretchLastSection(True)

        raw_sent = self.db.fetch_sentencias_detalle(self.num_proceso)
        headers_sent = [
            "Número Proceso", "Radicado Instancia", "Fecha", "Instancia",
            "Actuación", "Resultado Fallo", "Obligación", "Obligado",
            "Costas", "Valor Costas", "Acción"
        ]
        self.model_sentencias = SentenciasDetalleTableModel(raw_sent, headers_sent)
        self.proxy_sentencias = QSortFilterProxyModel()
        self.proxy_sentencias.setSourceModel(self.model_sentencias)
        self.tbl_sentencias.setModel(self.proxy_sentencias)

        h = self.tbl_sentencias.horizontalHeader()
        h.setSectionResizeMode(QHeaderView.Interactive)
        h.resizeSection(0, 160)   # Número Proceso
        h.resizeSection(1, 165)   # Radicado Instancia
        h.resizeSection(2, 95)    # Fecha
        h.resizeSection(3, 130)   # Instancia
        h.resizeSection(4, 160)   # Actuación
        h.resizeSection(5, 130)   # Resultado Fallo
        h.resizeSection(8, 80)    # Costas
        h.resizeSection(9, 110)   # Valor Costas

        layout.addWidget(self.tbl_sentencias)

        if not raw_sent:
            lbl_vacio = QLabel("ℹ️ No hay sentencias registradas en la tabla Sentencias para este proceso.")
            lbl_vacio.setStyleSheet("color: #6b7280; font-size: 12px; font-style: italic;")
            layout.addWidget(lbl_vacio)

    def setup_tab_apoderado(self):
        layout = QVBoxLayout(self.tab_apoderado)
        self.tbl_apoderados = QTableView()
        self.tbl_apoderados.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tbl_apoderados.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tbl_apoderados.setAlternatingRowColors(False)
        self.tbl_apoderados.verticalHeader().setVisible(False)
        self.tbl_apoderados.horizontalHeader().setStretchLastSection(True)
        raw_data = self.db.fetch_apoderados(self.num_proceso)
        headers = ["Identificación", "Nombre", "Fecha Asignación", "Estado"]
        self.model_apoderados = ApoderadoTableModel(raw_data, headers)
        self.proxy_apoderados = QSortFilterProxyModel(); self.proxy_apoderados.setSourceModel(self.model_apoderados)
        self.tbl_apoderados.setModel(self.proxy_apoderados)
        layout.addWidget(self.tbl_apoderados)

    def update_theme_ui(self, is_dark: bool):
        if hasattr(self, '_lbl_badge_warning'):
            self._lbl_badge_warning.style().unpolish(self._lbl_badge_warning)
            self._lbl_badge_warning.style().polish(self._lbl_badge_warning)

        if hasattr(self, '_lbl_sentencia_badge'):
            self._lbl_sentencia_badge.style().unpolish(self._lbl_sentencia_badge)
            self._lbl_sentencia_badge.style().polish(self._lbl_sentencia_badge)

        if hasattr(self, '_analytic_value_labels'):
            for lbl_v, light_color in self._analytic_value_labels:
                color = light_color  
                lbl_v.setStyleSheet(f"color: {color};")

        if hasattr(self, 'inp_nov_f_limite'):
            if is_dark:
                self.inp_nov_f_limite.setStyleSheet(
                    "color: #fca5a5; font-weight: bold; background-color: #273444; border: 1px solid #4b5563; border-radius: 6px; padding: 8px;"
                )
            else:
                self.inp_nov_f_limite.setStyleSheet("color: red; font-weight: bold;")

        if hasattr(self, 'lbl_helena_file'):
            if is_dark:
                self.lbl_helena_file.setStyleSheet("color: #9ca3af; font-style: italic;")
            else:
                self.lbl_helena_file.setStyleSheet("color: #7f8c8d; font-style: italic;")

        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def refresh_folder_table(self):
        data = self.db.fetch_folder_data(self.num_proceso)
        self.model_folder = TableModel(data, ["Numero_Proceso", "Ruta_Carpeta", "Activa"])
        self.tbl_carpeta.setModel(self.model_folder); self.tbl_carpeta.setColumnWidth(1, 600)

    def on_carpeta_double_click(self, index: QModelIndex):
        if not index.isValid(): return
        col = index.column(); row = index.row()
        current_data = self.model_folder.get_row_data(row)
        ruta_actual = current_data[1]; activa_actual = current_data[2]
        if col == 1:
            folder = QFileDialog.getExistingDirectory(self, "Seleccione carpeta", ruta_actual if ruta_actual and os.path.exists(ruta_actual) else "C:\\")
            if folder:
                if self.db.save_folder_path(self.num_proceso, folder.replace("/", "\\"), True):
                    QMessageBox.information(self, "Éxito", "Ruta actualizada."); self.refresh_folder_table()
                else: QMessageBox.critical(self, "Error", "Error al guardar.")
        elif col == 2:
            if self.db.save_folder_path(self.num_proceso, ruta_actual, not bool(activa_actual)): self.refresh_folder_table()

    def borrar_carpeta_custom(self):
        if not self.model_folder._data or not self.model_folder.get_row_data(0)[1]:
            QMessageBox.information(self, "Info", "No hay ruta para eliminar."); return
        if QMessageBox.question(self, "Confirmar", "¿Borrar ruta y usar defecto?", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            if self.db.delete_folder_record(self.num_proceso):
                QMessageBox.information(self, "Éxito", "Restaurado."); self.refresh_folder_table()
            else: QMessageBox.critical(self, "Error", "Fallo BD.")

    def abrir_carpeta_digital(self):
        path = self.db.check_custom_folder(self.num_proceso)
        if not path: path = os.path.join(DEFAULT_PROCESS_PATH, self.num_proceso)
        if not os.path.exists(path):
            try: os.makedirs(path); QMessageBox.information(self, "Info", f"Carpeta creada:\n{path}")
            except OSError as exc: QMessageBox.critical(self, "Error", f"No se pudo crear la carpeta:\n{exc}"); return
        try: os.startfile(path)
        except OSError as exc: logger.error("os.startfile: %s", exc)

    def abrir_samai_lista(self): webbrowser.open(f"https://samai.consejodeestado.gov.co/Vistas/Casos/list_procesos.aspx?guid={self.num_proceso}{self.num_proceso[:7]}")
    def abrir_samai_expediente(self): webbrowser.open(f"https://samai.consejodeestado.gov.co/PaginasTransversales/DocumentosExpediente.aspx?numproceso={self.num_proceso}&corporacion={self.num_proceso[:7]}")

    def open_helena_link(self, index: QModelIndex):
        if not index.isValid(): return
        link = self.model_helena.get_row_data(self.proxy_helena.mapToSource(index).row())[0]
        if link: webbrowser.open(str(link))

    def on_helena_clicked(self, index: QModelIndex):
        if not index.isValid(): return
        row_data = self.model_helena.get_row_data(self.proxy_helena.mapToSource(index).row())
        fname = row_data[4]
        if fname:
            self.lbl_helena_file.setText(f"Archivo: {fname}")
            self.btn_descargar.setEnabled(True); self.btn_descargar.setProperty("current_url", row_data[0]); self.btn_descargar.setProperty("current_name", fname)
        else: self.lbl_helena_file.setText("Sin nombre de archivo"); self.btn_descargar.setEnabled(False)

    def _get_or_create_download_path(self) -> str | None:
        path = self.db.check_custom_folder(self.num_proceso)
        if not path: path = os.path.join(DEFAULT_PROCESS_PATH, self.num_proceso)
        if not os.path.exists(path):
            try: os.makedirs(path)
            except OSError as exc: QMessageBox.critical(self, "Error", f"No se pudo crear la carpeta:\n{exc}"); return None
        return path

    def download_helena_file(self):
        url = self.btn_descargar.property("current_url"); fname = self.btn_descargar.property("current_name") or "descarga_helena.pdf"
        if not url: return
        path = self._get_or_create_download_path()
        if not path: return
        full_path = os.path.join(path, fname)
        try:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            r = requests.get(url, stream=True, timeout=30)
            if r.status_code == 200:
                with open(full_path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=8192): f.write(chunk)
                QApplication.restoreOverrideCursor()
                if QMessageBox.question(self, "Descarga completada", f"Guardado en:\n{full_path}\n¿Abrir carpeta?", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes: os.startfile(path)
            else: QApplication.restoreOverrideCursor(); QMessageBox.warning(self, "Error HTTP", f"Estado: {r.status_code}")
        except requests.RequestException as exc: QApplication.restoreOverrideCursor(); QMessageBox.critical(self, "Error de red", str(exc))

    def download_all_helena_files(self):
        rows = self.model_helena.rowCount()
        if rows == 0: QMessageBox.information(self, "Info", "No hay archivos."); return
        path = self._get_or_create_download_path()
        if not path: return
        if QMessageBox.question(self, "Confirmar", f"¿Descargar {rows} archivos?", QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes: return
        progress = QProgressDialog("Descargando...", "Cancelar", 0, rows, self); progress.setWindowModality(Qt.WindowModal); progress.show()
        ok = 0
        for row in range(rows):
            if progress.wasCanceled(): break
            row_data = self.model_helena.get_row_data(row); url = row_data[0]; fname = row_data[4]
            if not url: progress.setValue(row + 1); continue
            if not fname: fname = f"archivo_{row}.pdf"
            fname = "".join(c for c in fname if c.isalnum() or c in (" ", ".", "_", "-")).strip()
            try:
                r = requests.get(url, timeout=10)
                if r.status_code == 200:
                    with open(os.path.join(path, fname), "wb") as f: f.write(r.content); ok += 1
            except requests.RequestException: pass
            progress.setValue(row + 1)
        progress.close()
        if QMessageBox.information(self, "Descarga completada", f"Descargados: {ok} de {rows}\n¿Abrir carpeta?", QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes: os.startfile(path)

    def refresh_novedades_table(self):
        data_nov = self.db.fetch_g_novedades(self.num_proceso)
        self.model_nov = NovedadesTableModel(data_nov, ["id", "Novedad", "Fecha Reg.", "F. Notificación", "Días", "F. Límite", "F. Enviado", "Observaciones"])
        self.tbl_novedades.setModel(self.model_nov)
        try: self.tbl_novedades.selectionModel().selectionChanged.disconnect()
        except RuntimeError: pass
        if self.tbl_novedades.selectionModel(): self.tbl_novedades.selectionModel().selectionChanged.connect(self.on_novedad_selected)

    def on_novedad_selected(self, selected, deselected):
        indexes = selected.indexes()
        if indexes: self.on_novedad_clicked(indexes[0])

    def on_novedad_clicked(self, index: QModelIndex):
        if not index.isValid(): return
        raw_data = self.model_nov.get_row_data(index.row())
        # raw_data: [id, Novedad, Fecha, F_Notifica, Dias, F_Limite, F_Enviado, Obs]
        self.current_novedad_id   = raw_data[0]   # id PK — único e inmutable
        self.inp_nov_novedad.setText(str(raw_data[1] or ""))

        self.inp_nov_f_notifica.blockSignals(True)
        self.inp_nov_dias.blockSignals(True)

        # F. Notificación (pos 3)
        f_notif = raw_data[3]
        if isinstance(f_notif, str) and f_notif.strip():
            try:
                d = datetime.strptime(f_notif[:10], "%Y-%m-%d")
                self.inp_nov_f_notifica.setDate(QDate(d.year, d.month, d.day))
            except ValueError:
                pass
        elif isinstance(f_notif, (datetime, date)):
            d = f_notif if isinstance(f_notif, date) else f_notif.date()
            self.inp_nov_f_notifica.setDate(QDate(d.year, d.month, d.day))

        # Días (pos 4)
        self.inp_nov_dias.setValue(int(raw_data[4]) if raw_data[4] else 0)

        # F. Límite (pos 5)
        f_limite = raw_data[5]
        if isinstance(f_limite, str) and f_limite.strip():
            try:
                self.inp_nov_f_limite.setText(datetime.strptime(f_limite[:10], "%Y-%m-%d").strftime("%d/%m/%Y"))
            except ValueError:
                self.inp_nov_f_limite.setText(str(f_limite))
        elif isinstance(f_limite, (datetime, date)):
            d = f_limite if isinstance(f_limite, date) else f_limite.date()
            self.inp_nov_f_limite.setText(d.strftime("%d/%m/%Y"))
        else:
            self.inp_nov_f_limite.setText("")

        # F. Enviado (pos 6) — sin activar focusInEvent
        f_enviado = raw_data[6]
        self.inp_nov_f_enviado.blockSignals(True)
        if isinstance(f_enviado, str) and f_enviado.strip():
            try:
                dt_env = datetime.strptime(f_enviado[:10], "%Y-%m-%d")
                self.inp_nov_f_enviado.setDate(QDate(dt_env.year, dt_env.month, dt_env.day))
            except ValueError:
                self.inp_nov_f_enviado.setDate(QDate(1900, 1, 1))
        elif isinstance(f_enviado, (datetime, date)):
            d = f_enviado if isinstance(f_enviado, date) else f_enviado.date()
            self.inp_nov_f_enviado.setDate(QDate(d.year, d.month, d.day))
        else:
            self.inp_nov_f_enviado.setDate(QDate(1900, 1, 1))
        self.inp_nov_f_enviado.blockSignals(False)

        # Observaciones (pos 7)
        self.txt_nov_obs.setText(str(raw_data[7] or ""))

        self.inp_nov_f_notifica.blockSignals(False)
        self.inp_nov_dias.blockSignals(False)

        self.btn_guardar.setText("💾 Modificar")
        self.btn_eliminar_nov.setEnabled(True)

    def abrir_popup_actuaciones(self):
        dlg = PopupActuaciones(self.db.fetch_catalogo_actuaciones(), self)
        if dlg.exec() == QDialog.Accepted:
            act, dias = dlg.selected_data
            self.inp_nov_novedad.setText(act)
            if dias: self.inp_nov_dias.setValue(int(dias))

    def recalcular(self):
        try:
            qdate = self.inp_nov_f_notifica.date(); start = datetime(qdate.year(), qdate.month(), qdate.day())
            end = self.calendar.add_business_days(start, self.inp_nov_dias.value())
            if end: self.inp_nov_f_limite.setText(end.strftime("%d/%m/%Y"))
        except Exception: self.inp_nov_f_limite.setText("")

    def guardar_novedad(self):
        novedad = self.inp_nov_novedad.text().strip()
        if not novedad:
            QMessageBox.warning(self, "Alerta", "El campo 'Novedad' es obligatorio.")
            return

        # F. Notificación — siempre date
        qdate = self.inp_nov_f_notifica.date()
        f_notifica = date(qdate.year(), qdate.month(), qdate.day())

        # F. Límite — puede estar vacío
        try:
            f_limite = datetime.strptime(self.inp_nov_f_limite.text().strip(), "%d/%m/%Y").date()
        except ValueError:
            f_limite = None

        # F. Enviado — None si el usuario lo dejó en blanco (sentinel 1900-01-01)
        qd_env = self.inp_nov_f_enviado.date()
        f_enviado_val = None if qd_env == QDate(1900, 1, 1)                         else date(qd_env.year(), qd_env.month(), qd_env.day())

        obs = self.txt_nov_obs.toPlainText()

        if getattr(self, "current_novedad_id", None) is not None:
            ok = self.db.update_novedad(
                self.current_novedad_id,
                novedad, f_notifica, self.inp_nov_dias.value(),
                f_limite, f_enviado_val, obs
            )
        else:
            ok = self.db.save_novedad(
                self.num_proceso, novedad, f_notifica,
                self.inp_nov_dias.value(), f_limite, f_enviado_val, obs
            )

        if ok:
            QMessageBox.information(self, "Éxito", "Guardado correctamente.")
            self.refresh_novedades_table()
            self.limpiar_form_novedad()
        else:
            QMessageBox.critical(self, "Error", "Fallo al guardar en la base de datos.")

    def eliminar_novedad_ui(self):
        if getattr(self, "current_novedad_id", None) is None: return
        respuesta = QMessageBox.question(self, "Confirmar", "¿Está seguro de eliminar esta novedad?", QMessageBox.Yes | QMessageBox.No)
        if respuesta == QMessageBox.Yes:
            if self.db.eliminar_novedad(self.current_novedad_id):
                QMessageBox.information(self, "Éxito", "Novedad eliminada correctamente.")
                self.refresh_novedades_table()
                self.limpiar_form_novedad()
            else:
                QMessageBox.critical(self, "Error", "No se pudo eliminar la novedad.")

    def limpiar_form_novedad(self):
        self.current_novedad_id = None; self.btn_guardar.setText("💾 Guardar")
        self.btn_eliminar_nov.setEnabled(False)
        self.tbl_novedades.clearSelection(); self.inp_nov_novedad.clear()
        self.inp_nov_dias.setValue(0); self.inp_nov_f_notifica.setDate(QDate.currentDate())
        self.inp_nov_f_enviado.clear()
        self.txt_nov_obs.clear(); self.recalcular()

    def on_actuacion_selection(self, selected, deselected):
        indexes = selected.indexes()
        if indexes: self.on_actuacion_clicked(indexes[0])

    def on_actuacion_clicked(self, index: QModelIndex):
        if not index.isValid(): return
        src_idx = self.proxy_act.mapToSource(index)
        data_row = self.model_act.get_row_data(src_idx.row())
        self.inp_act_fecha.setText(str(data_row[2]))
        self.inp_act_nombre.setText(str(data_row[3]))
        self.txt_act_anotacion.setText(str(data_row[4]) if data_row[4] else "")

# ---------------------------------------------------------------------------
# VENTANA PRINCIPAL SAAS DASHBOARD
# ---------------------------------------------------------------------------

def _launch_script(script_path: str, *args) -> subprocess.Popen:
    """Lanza un script satélite de forma correcta en cualquier contexto.

    Reglas:
    - Como .exe (frozen): busca el .exe equivalente junto al ejecutable principal.
      Si config.ini apunta a un .py, lo convierte a .exe automáticamente.
    - Como .py (desarrollo): usa sys.executable como intérprete Python.
    """
    if getattr(sys, "frozen", False):
        # Convertir ruta .py → .exe y redirigir a la carpeta del ejecutable
        p = Path(script_path)
        exe_name = p.stem + ".exe"          # Update_Helena_API.exe
        exe_path = _BASE_DIR / exe_name     # C:\RPA\Inventario\Update_Helena_API.exe
        if not exe_path.exists():
            raise FileNotFoundError(
                f"No se encontró el ejecutable satélite:\n{exe_path}\n\n"
                f"Asegúrate de compilar {exe_name} y copiarlo a {_BASE_DIR}"
            )
        cmd = [str(exe_path)] + list(args)
    else:
        cmd = [sys.executable, script_path] + list(args)
    return subprocess.Popen(cmd)

class DialogNormalizadorRadicado(QDialog):
    """
    Diálogo flotante que elimina guiones, espacios y cualquier caracter no numérico
    de un radicado pegado, valida que tenga exactamente 23 dígitos y lo envía
    al campo de búsqueda principal de Helena con un solo clic.
    """
    radicadoNormalizado = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("🔢 Normalizador de Radicado — 23 Dígitos")
        self.setFixedSize(460, 250)
        self.setModal(True)
        if parent:
            self.setStyleSheet(parent.styleSheet())
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)

        # Instrucción
        lbl = QLabel(
            "Pegue el número de radicado con guiones, espacios o cualquier formato.\n"
            "El sistema extraerá automáticamente solo los 23 dígitos."
        )
        lbl.setWordWrap(True)
        lbl.setStyleSheet("color: #374151; font-size: 13px;")
        layout.addWidget(lbl)

        # Campo de entrada
        self.inp_radicado = QLineEdit()
        self.inp_radicado.setObjectName("SearchBox")
        self.inp_radicado.setPlaceholderText("Ej: 05-001-23-00-000-2024-00123-00")
        self.inp_radicado.setMinimumHeight(40)
        self.inp_radicado.setClearButtonEnabled(True)
        self.inp_radicado.textChanged.connect(self._on_text_changed)
        layout.addWidget(self.inp_radicado)

        # Etiqueta de estado dinámica
        self.lbl_estado = QLabel("Ingrese un número de 23 dígitos.")
        self.lbl_estado.setAlignment(Qt.AlignCenter)
        self.lbl_estado.setMinimumHeight(34)
        self.lbl_estado.setStyleSheet(
            "font-size: 13px; font-weight: 600; padding: 6px 10px; "
            "border-radius: 6px; background: #f3f4f6; color: #374151; border: 1px solid #d1d5db;"
        )
        layout.addWidget(self.lbl_estado)

        # Botones
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)

        self.btn_buscar = QPushButton("🔍  Buscar en Helena")
        self.btn_buscar.setObjectName("BtnPrimary")
        self.btn_buscar.setEnabled(False)
        self.btn_buscar.setCursor(Qt.PointingHandCursor)
        self.btn_buscar.setMinimumHeight(38)
        self.btn_buscar.setToolTip("Envía el radicado normalizado al filtro principal y cierra este diálogo")
        self.btn_buscar.clicked.connect(self._enviar)

        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setObjectName("BtnSecondary")
        btn_cancelar.setCursor(Qt.PointingHandCursor)
        btn_cancelar.setMinimumHeight(38)
        btn_cancelar.clicked.connect(self.reject)

        btn_row.addWidget(self.btn_buscar, 2)
        btn_row.addWidget(btn_cancelar, 1)
        layout.addLayout(btn_row)

    # ------------------------------------------------------------------
    # Lógica
    # ------------------------------------------------------------------
    @staticmethod
    def _solo_numeros(texto: str) -> str:
        return "".join(c for c in texto if c.isdigit())

    def _on_text_changed(self, texto: str):
        solo = self._solo_numeros(texto)
        n = len(solo)

        # Reemplazar el texto con solo dígitos (sin re-disparar la señal)
        if texto != solo:
            self.inp_radicado.blockSignals(True)
            self.inp_radicado.setText(solo)
            self.inp_radicado.setCursorPosition(n)
            self.inp_radicado.blockSignals(False)

        if n == 0:
            self._set_estado(
                "Ingrese un número de 23 dígitos.",
                color_txt="#374151", bg="#f3f4f6", borde="#d1d5db", valido=False
            )
        elif n < 23:
            self._set_estado(
                f"Faltan {23 - n} dígito(s)  —  lleva {n}",
                color_txt="#b91c1c", bg="#fef2f2", borde="#fca5a5", valido=False
            )
        elif n > 23:
            self._set_estado(
                f"Excede 23 dígitos  —  tiene {n}  (borre {n - 23})",
                color_txt="#b91c1c", bg="#fef2f2", borde="#fca5a5", valido=False
            )
        else:
            self._set_estado(
                "✅  Número válido — 23 dígitos",
                color_txt="#15803d", bg="#f0fdf4", borde="#86efac", valido=True
            )

    def _set_estado(self, texto: str, color_txt: str, bg: str, borde: str, valido: bool):
        self.lbl_estado.setText(texto)
        self.lbl_estado.setStyleSheet(
            f"font-size: 13px; font-weight: 600; padding: 6px 10px; border-radius: 6px; "
            f"background: {bg}; color: {color_txt}; border: 1px solid {borde};"
        )
        self.inp_radicado.setStyleSheet(
            f"QLineEdit {{ border: 2px solid {borde}; border-radius: 8px; "
            f"padding: 8px 12px; font-size: 14px; letter-spacing: 1px; }}"
        )
        self.btn_buscar.setEnabled(valido)

    def _enviar(self):
        solo = self._solo_numeros(self.inp_radicado.text())
        if len(solo) == 23:
            self.radicadoNormalizado.emit(solo)
            self.accept()


class MainWindow(QMainWindow):
    FILTRO_ESTADOS = ["Activos", "Finalizados"]
    FILTRO_TIPOS = ["Demandas", "MASC", "Tutela"]
    FILTRO_SENTENCIAS = ["1ra Instancia", "2da Instancia", "Sin Sentencia"]

    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.resize(1300, 850)
        self.setStyleSheet(STYLESHEET)
        self.db = DatabaseRepository()
        self.detail_windows: list[DetalleProcesoWindow] = []
        self.search_timer = QTimer()
        self.search_timer.setSingleShot(True)
        self.search_timer.setInterval(300)
        self.search_timer.timeout.connect(self._update_filters)
        self._click_timer = QTimer()
        self._click_timer.setSingleShot(True)
        self._click_timer.setInterval(180)
        self._click_timer.timeout.connect(self._do_load_panel_detail)
        self._pending_row_data = None
        self._is_loading = False
        self._loader_thread = None
        self._loader_worker = None
        self.chips = [] 
        self.setup_ui()
        self.setup_menu()
        self.load_data_async()

    def toggle_dark_mode(self, enabled: bool):
        if enabled:
            self.setStyleSheet(STYLESHEET + "\nQMainWindow, QWidget#MainBackground { background-color: #1e293b; }")
            self._theme_label.setText("🌙 Oscuro")
        else:
            self.setStyleSheet(STYLESHEET)
            self._theme_label.setText("☀ Claro")

    def _on_theme_toggled(self, is_dark: bool):
        apply_theme(is_dark)
        self._theme_label.setText("🌙 Oscuro" if is_dark else "☀ Claro")
        if is_dark:
            self._theme_label.setStyleSheet("font-size: 11px; color: #9ca3af; font-weight: 600;")
            self.lbl_current_user.setStyleSheet("font-weight: 600; color: #60a5fa; font-size: 13px; padding-right: 15px;")
        else:
            self._theme_label.setStyleSheet("font-size: 11px; color: #6b7280; font-weight: 600;")
            self.lbl_current_user.setStyleSheet("font-weight: 600; color: #2563eb; font-size: 13px; padding-right: 15px;")
        for win in self.detail_windows:
            if hasattr(win, 'update_theme_ui'):
                win.update_theme_ui(is_dark)
        if hasattr(self, 'dash_window') and self.dash_window is not None:
            try:
                if self.dash_window.isVisible() and hasattr(self.dash_window, 'update_theme_ui'):
                    self.dash_window.update_theme_ui(is_dark)
            except RuntimeError:
                self.dash_window = None

    def _apply_shadow(self, widget):
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(20); shadow.setColor(QColor(0, 0, 0, 15)); shadow.setOffset(0, 4)
        widget.setGraphicsEffect(shadow)

    def create_filter_chip(self, text, filter_id):
        btn = QPushButton(text)
        btn.setObjectName("FilterChip")
        btn.setProperty("filter_id", filter_id)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setCheckable(True) 
        btn.clicked.connect(lambda: self.apply_chip_filter(filter_id, btn))
        return btn

    def create_filter_group(self, title, items):
        frame = QFrame()
        frame.setObjectName("FilterGroupFrame")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(12, 8, 12, 12)
        lay.setSpacing(8)
        lbl = QLabel(title)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setObjectName("FilterGroupTitle")
        lay.addWidget(lbl)
        btn_lay = QHBoxLayout()
        btn_lay.setSpacing(8)
        for text, filter_id in items:
            btn = self.create_filter_chip(text, filter_id)
            self.chips.append(btn)
            btn_lay.addWidget(btn)
        lay.addLayout(btn_lay)
        return frame

    def setup_ui(self):
        central = QWidget(); central.setObjectName("MainBackground")
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(20, 16, 20, 20); layout.setSpacing(16)

        header_layout = QHBoxLayout(); header_layout.setContentsMargins(0, 0, 0, 0)
        titulos = QVBoxLayout(); titulos.setSpacing(0)
        
        titulos.addWidget(QLabel("Control Desidia", objectName="HeaderTitle"))
        
        titulos.addWidget(QLabel("Alcaldía de Medellín • Secretaría General • Unidad de Procesos Jurídicos", objectName="HeaderSubtitle"))
        self.btn_refrescar = QPushButton("🔄 Refrescar Datos")
        self.btn_refrescar.setObjectName("BtnPrimary")
        self.btn_refrescar.setCursor(Qt.PointingHandCursor)
        self.btn_refrescar.clicked.connect(self.load_data_async)

        user_layout = QVBoxLayout()
        user_layout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.lbl_current_user = QLabel("👤 Usuario: Cargando...")
        self.lbl_current_user.setStyleSheet("font-weight: 600; color: #2563eb; font-size: 13px; padding-right: 15px;")
        self.refresh_current_user_label()
        user_layout.addWidget(self.lbl_current_user)
        self._inline_styled_widgets = []  

        theme_layout = QVBoxLayout()
        theme_layout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        theme_label = QLabel("🌙 Oscuro")
        theme_label.setStyleSheet("font-size: 11px; color: #6b7280; font-weight: 600;")
        theme_label.setAlignment(Qt.AlignCenter)
        self._theme_label = theme_label
        self._toggle = ThemeToggle()
        _settings = QSettings("AlcaldiaMedellin", "GestionJuridica")
        _saved_dark = _settings.value("dark_mode", False, type=bool)
        theme_layout.addWidget(theme_label, alignment=Qt.AlignHCenter)
        theme_layout.addWidget(self._toggle, alignment=Qt.AlignHCenter)
        
        self._toggle.toggled.connect(self.toggle_dark_mode)
        
        if _saved_dark:
            self._toggle.set_dark(True, emit=False)
            self.toggle_dark_mode(True)
            self._theme_label.setStyleSheet("font-size: 11px; color: #9ca3af; font-weight: 600;")
            self.lbl_current_user.setStyleSheet("font-weight: 600; color: #60a5fa; font-size: 13px; padding-right: 15px;")
            
        self._is_dark_mode = _saved_dark  

        header_layout.addLayout(titulos)
        header_layout.addStretch()
        header_layout.addLayout(user_layout)
        header_layout.addLayout(theme_layout)
        header_layout.addWidget(self.btn_refrescar)
        layout.addLayout(header_layout)

        splitter = QSplitter(Qt.Vertical); splitter.setHandleWidth(12) 
        top_card = QFrame(); top_card.setObjectName("Card"); self._apply_shadow(top_card)
        t_lay = QVBoxLayout(top_card); t_lay.setContentsMargins(16, 16, 16, 16); t_lay.setSpacing(12)
        
        search_row = QHBoxLayout()
        self.inp_search = QLineEdit(); self.inp_search.setObjectName("SearchBox")
        self.inp_search.setPlaceholderText("🔍 Buscar expediente, solicitante, abogado, estado...")
        self.inp_search.textChanged.connect(lambda: self.search_timer.start())

        # ── Botón normalizador de radicado ───────────────────────────────────
        self.btn_normalizar_rad = QPushButton("🔢 Normalizar Radicado")
        self.btn_normalizar_rad.setObjectName("BtnSecondary")
        self.btn_normalizar_rad.setCursor(Qt.PointingHandCursor)
        self.btn_normalizar_rad.setToolTip(
            "Extrae solo los dígitos del texto ingresado y verifica que sean exactamente 23.\n"
            "Si es válido, aplica el filtro automáticamente."
        )
        self.btn_normalizar_rad.clicked.connect(self.normalizar_radicado)

        # Etiqueta de estado del radicado (oculta por defecto)
        self.lbl_rad_status = QLabel("")
        self.lbl_rad_status.setFixedWidth(220)
        self.lbl_rad_status.setStyleSheet("font-size: 12px; padding-left: 4px;")

        btn_limpiar = QPushButton("✕ Limpiar Filtros")
        btn_limpiar.setObjectName("BtnSecondary")
        btn_limpiar.setCursor(Qt.PointingHandCursor)
        btn_limpiar.clicked.connect(self.clear_filters)
        self.lbl_count = QLabel("Cargando..."); self.lbl_count.setObjectName("LblCount")
        
        search_row.addWidget(self.inp_search, 1)
        search_row.addWidget(self.btn_normalizar_rad)
        search_row.addWidget(self.lbl_rad_status)
        search_row.addWidget(btn_limpiar)
        search_row.addWidget(self.lbl_count)

        filters_row = QHBoxLayout()
        filters_row.setSpacing(16)
        self.chips.clear()
        grp_tipo = self.create_filter_group("Tipo de Proceso", [(f, f) for f in self.FILTRO_TIPOS])
        grp_estado = self.create_filter_group("Estado", [(f, f) for f in self.FILTRO_ESTADOS])
        grp_sentencia = self.create_filter_group("Sentencia", [(f, f) for f in self.FILTRO_SENTENCIAS])
        filters_row.addWidget(grp_tipo)
        filters_row.addWidget(grp_estado)
        filters_row.addWidget(grp_sentencia)
        filters_row.addStretch()
        
        self.tbl_main = QTableView()
        self.tbl_main.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tbl_main.setAlternatingRowColors(False); self.tbl_main.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tbl_main.verticalHeader().setVisible(False); self.tbl_main.horizontalHeader().setStretchLastSection(True)
        self.tbl_main.doubleClicked.connect(self.on_table_double_click)
        
        t_lay.addLayout(search_row)
        t_lay.addLayout(filters_row)
        t_lay.addWidget(self.tbl_main)

        bot_card = QFrame(); bot_card.setObjectName("Card"); self._apply_shadow(bot_card)
        b_lay = QVBoxLayout(bot_card); b_lay.setContentsMargins(16, 16, 16, 16); b_lay.setSpacing(12)
        context_header = QHBoxLayout()
        self.lbl_context_title = QLabel("📂 Seleccione un expediente para ver detalles"); self.lbl_context_title.setObjectName("ContextTitle")
        self.lbl_tema = QLabel("-"); self.lbl_tema.setObjectName("ContextMeta")
        self.lbl_sub = QLabel("-"); self.lbl_sub.setObjectName("ContextMeta")
        self.lbl_dep = QLabel("-"); self.lbl_dep.setObjectName("ContextMeta")
        meta_lay = QHBoxLayout(); meta_lay.setSpacing(8)
        meta_lay.addWidget(self.lbl_tema); meta_lay.addWidget(self.lbl_sub); meta_lay.addWidget(self.lbl_dep); meta_lay.addStretch()
        context_header.addWidget(self.lbl_context_title); context_header.addStretch(); context_header.addLayout(meta_lay)
        
        self.tbl_acts = QTableView()
        self.tbl_acts.verticalHeader().setVisible(False); self.tbl_acts.horizontalHeader().setStretchLastSection(True)
        self.tbl_acts.setAlternatingRowColors(False)
        
        b_lay.addLayout(context_header)
        self.lbl_acts_title = QLabel("ACTUACIONES RECIENTES"); self.lbl_acts_title.setObjectName("LblActsTitle")
        b_lay.addWidget(self.lbl_acts_title)
        b_lay.addWidget(self.tbl_acts)

        splitter.addWidget(top_card); splitter.addWidget(bot_card); splitter.setSizes([600, 250]) 
        layout.addWidget(splitter)

    def setup_menu(self):
        menu_bar = self.menuBar()
        style = self.style()
        
        # --- Archivo ---
        menu_archivo = menu_bar.addMenu("Archivo")
        action_salir = QAction("❌ Salir", self)
        action_salir.setToolTip("Cerrar la aplicación completamente")
        action_salir.triggered.connect(QApplication.instance().quit)
        menu_archivo.addAction(action_salir)

        # --- Tablas ---
        menu_tablas = menu_bar.addMenu("Tablas")
        self.action_tablas = QAction("🗄️ Tablas Generales", self)
        self.action_tablas.setToolTip("Configurar y depurar tablas internas del sistema")
        self.action_tablas.triggered.connect(self.abrir_tablas)
        menu_tablas.addAction(self.action_tablas)
        
        self.action_festivos = QAction("📅 Festivos", self)
        self.action_festivos.setToolTip("Administrar festivos nacionales y vacancia judicial")
        self.action_festivos.triggered.connect(self._abrir_festivos)
        menu_tablas.addAction(self.action_festivos)

        # --- Reportes ---
        menu_reportes = menu_bar.addMenu("Reportes")
        action_sentencias = QAction("⚖️ Listado de sentencias", self)
        action_sentencias.setToolTip("Abrir tabla de sentencias clásicas sin formato condicional")
        action_sentencias.triggered.connect(self.mostrar_sentencias)
        menu_reportes.addAction(action_sentencias)
        
        action_ver_recientes = QAction("🕒 Ver Actuaciones recientes", self)
        action_ver_recientes.setToolTip("Monitoreo global de las actuaciones de los últimos 20 días")
        action_ver_recientes.triggered.connect(self.mostrar_actuaciones_recientes)
        menu_reportes.addAction(action_ver_recientes)
        
        action_sin_actuaciones = QAction("👉 Procesos sin Actuaciones", self)
        action_sin_actuaciones.setToolTip("Auditar expedientes sin movimiento registrado")
        action_sin_actuaciones.triggered.connect(self.mostrar_procesos_sin_actuaciones)
        menu_reportes.addAction(action_sin_actuaciones)
        
        action_archivados = QAction("📁 Procesos Archivados", self)
        action_archivados.setToolTip("Ver expedientes marcados como finalizados")
        action_archivados.triggered.connect(self.mostrar_procesos_archivados)
        menu_reportes.addAction(action_archivados)

# ==========================================
# NUEVA FUNCIONALIDAD: ASIGNACIONES RECIENTES
# Insertar en el método: setup_menu (clase MainWindow)
# Ubicación exacta: Después de menu_reportes.addAction(action_archivados) (~línea 3293)
# ==========================================
        action_asignaciones_recientes = QAction("📋 Asignaciones Recientes", self)
        action_asignaciones_recientes.setToolTip("Ver las asignaciones recientes de procesos por abogado")
        action_asignaciones_recientes.triggered.connect(self.mostrar_asignaciones_recientes)
        menu_reportes.addAction(action_asignaciones_recientes)
# ==========================================
# FIN NUEVA FUNCIONALIDAD
# ==========================================

        # --- Análisis ---
        menu_analisis = menu_bar.addMenu("Análisis")
        action_analisis_sentencias = QAction("📊 Análisis de Sentencias", self)
        action_analisis_sentencias.setToolTip("Visualizar el cruce de sentencias con fallos y costas (Semaforizado)")
        action_analisis_sentencias.triggered.connect(self.mostrar_analisis_sentencias)
        menu_analisis.addAction(action_analisis_sentencias)
        
        action_vencimientos = QAction("📅 Vencimientos", self)
        action_vencimientos.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_FileDialogDetailedView))
        action_vencimientos.setToolTip("Supervisar plazos legales vigentes y vencidos")
        action_vencimientos.triggered.connect(self.mostrar_vencimientos)
        menu_analisis.addAction(action_vencimientos)
        
        action_dashboard = QAction("📈 Dashboard Analítico", self)
        action_dashboard.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_ComputerIcon))
        action_dashboard.setToolTip("Métricas financieras y volumen por tipo de proceso")
        action_dashboard.triggered.connect(self.abrir_dashboard)
        menu_analisis.addAction(action_dashboard)

        # --- Actualización ---
        menu_actualizacion = menu_bar.addMenu("Actualización")
        action_actualizar = QAction("🔄 Sincronizar Helena", self)
        action_actualizar.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_BrowserReload))
        action_actualizar.setToolTip("Importar datos frescos del portal Helena")
        action_actualizar.triggered.connect(self.lanzar_actualizador)
        menu_actualizacion.addAction(action_actualizar)
        
        action_sinc_actuaciones = QAction("⚡ Sincronizar Actuaciones", self)
        action_sinc_actuaciones.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_BrowserReload))
        action_sinc_actuaciones.setToolTip("Importar actuaciones de la Rama Judicial")
        action_sinc_actuaciones.triggered.connect(self.lanzar_sincronizador_actuaciones)
        menu_actualizacion.addAction(action_sinc_actuaciones)

        # --- Usuario ---
        menu_usuario = menu_bar.addMenu("Usuario")
        action_cambiar_usuario = QAction("👤 Cambiar Usuario", self)
        action_cambiar_usuario.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_DirIcon))
        action_cambiar_usuario.setToolTip("Asignar otro usuario en la base de datos")
        action_cambiar_usuario.triggered.connect(self.abrir_dialogo_cambiar_usuario)
        menu_usuario.addAction(action_cambiar_usuario)
        
        action_contrasena = QAction("🔑 Contraseña", self)
        menu_usuario.addAction(action_contrasena)

        # --- Herramientas ---
        menu_herramientas = menu_bar.addMenu("Herramientas")
        action_mercurio = QAction("👉 Mercurio", self)
        action_mercurio.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_FileIcon))
        action_mercurio.setToolTip("Abrir plataforma Mercurio")
        action_mercurio.triggered.connect(self.open_mercurio)
        menu_herramientas.addAction(action_mercurio)
        
        self.action_calculadora_terminos = QAction("📅 Calculadora de Términos", self)
        self.action_calculadora_terminos.setToolTip("Estimar fechas descontando festivos")
        self.action_calculadora_terminos.triggered.connect(self.abrir_calculadora_terminos)
        menu_herramientas.addAction(self.action_calculadora_terminos)

        # --- Ayuda ---
        menu_ayuda = menu_bar.addMenu("Ayuda")
        action_acerca = QAction("ℹ️ Acerca de", self)
        action_acerca.setToolTip("Detalles técnicos e información del autor")
        action_acerca.triggered.connect(self.mostrar_acerca_de)
        menu_ayuda.addAction(action_acerca)
        
        action_manual = QAction("📖 Manual", self)
        menu_ayuda.addAction(action_manual)

    def open_mercurio(self):
        path = _CFG.get("paths", "mercurio_html", fallback=r"C:\RPA\Inventario\Mercurio.html")
        if os.path.exists(path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))
            logger.info("Abriendo Mercurio en ruta local: %s", path)
        else:
            logger.warning("Intento de abrir Mercurio fallido. Ruta no encontrada: %s", path)
            QMessageBox.warning(self, "⚠️ Archivo no encontrado", f"No se pudo encontrar el archivo de Mercurio en la ruta configurada:\n\n{path}\n\nPor favor, verifique el archivo config.ini o la existencia del documento HTML.")

    def abrir_calculadora_terminos(self):
        self.calculadora_window = CalculadoraTerminosWindow(self.db, self)
        self.calculadora_window.show()

    def _abrir_festivos(self):
        dlg = DialogFestivos(self.db, self)
        dlg.exec()

    def abrir_tablas(self):
        self.tablas_window = TablasWindow(self.db, self)
        self.tablas_window.show()

    def mostrar_sentencias(self):
        dialog = DialogSentencias(self.db, self)
        dialog.procesoSeleccionado.connect(self.open_process_window)
        dialog.exec()
        
    def mostrar_analisis_sentencias(self):
        dialog = DialogAnalisisSentencias(self.db, self)
        dialog.procesoSeleccionado.connect(self.open_process_window)
        dialog.exec()
        
    def mostrar_procesos_archivados(self):
        dialog = DialogArchivados(self.db, self)
        dialog.procesoSeleccionado.connect(self.open_process_window)
        dialog.exec()
        
    def mostrar_procesos_sin_actuaciones(self):
        data = self.db.fetch_procesos_sin_actuaciones()
        if not data:
            QMessageBox.information(self, "Revisión", "Todos los procesos tienen actuaciones registradas.")
            return

        dialog = DialogProcesosSinActuaciones(self.db, data, self)
        dialog.procesoSeleccionado.connect(self.open_process_window)
        dialog.exec()

    def refresh_current_user_label(self):
        _, curr_name = self.db.get_current_user()
        self.lbl_current_user.setText(f"👤 Usuario: {curr_name}")

    def abrir_dialogo_cambiar_usuario(self):
        dlg = DialogCambiarUsuario(self.db, self)
        dlg.usuarioCambiado.connect(self.refresh_current_user_label)
        dlg.exec()

    def mostrar_vencimientos(self):
        self.win_venc = VentanaVencimientos(self.db, self)
        self.win_venc.procesoSeleccionado.connect(self.open_process_window)
        self.win_venc.show()

    def mostrar_acerca_de(self):
        dialog = DialogAcercaDe(self)
        dialog.exec()
        
# ==========================================
# NUEVA FUNCIONALIDAD: ASIGNACIONES RECIENTES
# Insertar en la clase: MainWindow
# Ubicación exacta: Debajo del método mostrar_actuaciones_recientes (~línea 3424)
# ==========================================
    def mostrar_asignaciones_recientes(self):
        dialog = DialogAsignacionesRecientes(self.db, self)
        dialog.procesoSeleccionado.connect(self.open_process_window)
        dialog.exec()
# ==========================================
# FIN NUEVA FUNCIONALIDAD
# ==========================================

    def mostrar_actuaciones_recientes(self):
        dialog = RecentActuacionesDialog(self.db, self)
        dialog.exec()

    def lanzar_actualizador(self):
        """Sincroniza contra Helena vía la API real (POST /sabana/sync).

        Reemplaza el scraping Playwright (Update_Helena_API.exe) como fuente
        principal de refresco — ver CLAUDE.md raíz §1/§3 de api_desidia_helena.
        Si la API local no responde, cae de vuelta al RPA viejo para no dejar
        al usuario sin forma de actualizar.
        """
        self.setCursor(Qt.WaitCursor)
        try:
            exito, mensaje, resumen = self.db.sync_helena_actual()
        finally:
            self.setCursor(Qt.ArrowCursor)

        if exito:
            QMessageBox.information(
                self, "Sincronización completada",
                f"Procesos recibidos: {resumen['procesos_recibidos']}\n"
                f"Nuevos: {resumen['procesos_nuevos']}\n"
                f"Actualizados: {resumen['procesos_actualizados']}\n\n"
                "Use el botón 'Refrescar Datos' para ver los cambios."
                + ("\n\nAvisos:\n- " + "\n- ".join(resumen["warnings"]) if resumen.get("warnings") else "")
            )
            return

        logger.warning("Sync real falló (%s), ofreciendo fallback a RPA legado.", mensaje)
        respuesta = QMessageBox.question(
            self, "No se pudo sincronizar vía API",
            f"{mensaje}\n\n¿Deseas usar el actualizador antiguo (más lento) en su lugar?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if respuesta != QMessageBox.Yes:
            return
        try:
            _launch_script(SCRIPT_HELENA)
            QMessageBox.information(self, "Actualizador Iniciado",
                "El módulo se abrió en otra ventana.\n\nUse el botón 'Refrescar Datos' al terminar.")
        except FileNotFoundError as e:
            QMessageBox.critical(self, "Archivo no encontrado", str(e))
        except Exception as e:
            logger.error("Error lanzar actualizador: %s", e)
            QMessageBox.critical(self, "Error", f"Fallo al iniciar:\n{e}")

    def lanzar_sincronizador_actuaciones(self):
        try:
            _launch_script(SCRIPT_RAMA)
            QMessageBox.information(self, "Actualizador Iniciado",
                "La sincronización de la Rama se abrió en otra ventana.\n\nUse el botón 'Refrescar Datos' al terminar.")
        except FileNotFoundError as e:
            QMessageBox.critical(self, "Archivo no encontrado", str(e))
        except Exception as e:
            logger.error("Error lanzar sincronizador actuaciones: %s", e)
            QMessageBox.critical(self, "Error", f"Fallo al iniciar:\n{e}")

    def _update_filters(self):
        text = self.inp_search.text()
        active_estado = ""
        active_tipo = ""
        active_sentencia = ""
        for c in self.chips:
            if c.isChecked():
                if c.property("filter_id") in self.FILTRO_ESTADOS: active_estado = c.property("filter_id")
                if c.property("filter_id") in self.FILTRO_TIPOS: active_tipo = c.property("filter_id")
                if c.property("filter_id") in self.FILTRO_SENTENCIAS: active_sentencia = c.property("filter_id")
                
        self.proxy.set_filters(text, active_estado, active_tipo, active_sentencia)
        self.lbl_count.setText(f"Registros: {self.proxy.rowCount()}")

    def apply_chip_filter(self, filter_id, btn_clicked):
        if filter_id in self.FILTRO_ESTADOS:
            for c in self.chips:
                if c.property("filter_id") in self.FILTRO_ESTADOS and c != btn_clicked:
                    c.setChecked(False)
        elif filter_id in self.FILTRO_TIPOS:
            for c in self.chips:
                if c.property("filter_id") in self.FILTRO_TIPOS and c != btn_clicked:
                    c.setChecked(False)
        elif filter_id in self.FILTRO_SENTENCIAS:
            for c in self.chips:
                if c.property("filter_id") in self.FILTRO_SENTENCIAS and c != btn_clicked:
                    c.setChecked(False)
        self._update_filters()

    def clear_filters(self):
        self.inp_search.clear()
        for chip in self.chips: chip.setChecked(False)
        self.lbl_rad_status.setText("")
        self._update_filters()

    def _aplicar_radicado_normalizado(self, radicado: str):
        """Recibe los 23 dígitos limpios, los pone en el buscador y aplica el filtro."""
        self.inp_search.setText(radicado)
        self.inp_search.setFocus()
        self._update_filters()
        self.lbl_rad_status.setText("✅ Radicado normalizado — filtro aplicado.")
        self.lbl_rad_status.setStyleSheet(
            "font-size: 12px; color: #16a34a; font-weight: bold; padding-left: 4px;"
        )
        QTimer.singleShot(4000, lambda: self.lbl_rad_status.setText(""))

    def normalizar_radicado(self):
        """Abre el diálogo flotante de normalización de radicado de 23 dígitos."""
        dlg = DialogNormalizadorRadicado(self)
        texto_actual = self.inp_search.text().strip()
        if texto_actual:
            dlg.inp_radicado.setText(texto_actual)
        dlg.radicadoNormalizado.connect(self._aplicar_radicado_normalizado)
        dlg.exec()

    def load_data_async(self):
        if getattr(self, '_is_loading', False): return
        self._is_loading = True
        self.db._cache.clear()  # Invalidar cache para forzar recarga desde BD
        self.lbl_count.setText("Cargando datos...")
        self.btn_refrescar.setEnabled(False)
        self._loader_thread = QThread()
        self._loader_worker = DataLoaderWorker(self.db)
        self._loader_worker.moveToThread(self._loader_thread)
        self._loader_thread.started.connect(self._loader_worker.run)
        self._loader_worker.finished.connect(self._on_data_loaded)
        self._loader_worker.error.connect(self._on_data_error)
        self._loader_thread.start()

    def _clean_thread(self):
        if getattr(self, '_loader_thread', None) is not None:
            self._loader_thread.quit()
            self._loader_thread.wait()
            self._loader_thread.deleteLater()
            self._loader_thread = None
        if getattr(self, '_loader_worker', None) is not None:
            self._loader_worker.deleteLater()
            self._loader_worker = None
        self._is_loading = False

    def _on_data_loaded(self, data: list):
        self._clean_thread()
        self.btn_refrescar.setEnabled(True)
        self.model_src = MainProcessTableModel(data, [
            "Radicado", "Tipo", "Solicitante", "Despacho", "Estado", 
            "Abogado", "Fecha", "Sentencia_Oculta", "Tipo_Clasificado_Oculto", 
            "Estado_Dict_Oculto", "Sentencia"
        ])
        
        self.proxy = ProcessFilterProxyModel()
        self.proxy.setSourceModel(self.model_src)
        self.proxy.setSortRole(Qt.UserRole) 
        self.tbl_main.setModel(self.proxy)
        self.tbl_main.setSortingEnabled(True)
        self.tbl_main.setColumnHidden(7, True) 
        self.tbl_main.setColumnHidden(8, True) 
        self.tbl_main.setColumnHidden(9, True) 
        
        self.badge_delegate = BadgeSentenciaDelegate(self.tbl_main)
        self.tbl_main.setItemDelegateForColumn(10, self.badge_delegate)
        
        header = self.tbl_main.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive) 
        header.resizeSection(0, 180); header.resizeSection(2, 250); header.resizeSection(10, 130)
        header.setStretchLastSection(True)
        
        self._update_filters()
        try: self.tbl_main.selectionModel().selectionChanged.disconnect()
        except RuntimeError: pass
        self.tbl_main.selectionModel().selectionChanged.connect(self.on_single_click)

    def _on_data_error(self, msg: str):
        self._clean_thread()
        self.btn_refrescar.setEnabled(True)
        self.lbl_count.setText("Error al cargar")
        QMessageBox.critical(self, "Error BD", f"No se pudieron cargar los procesos:\n{msg}")

    def on_single_click(self, selected, deselected):
        indexes = selected.indexes()
        if not indexes: return
        src_idx = self.proxy.mapToSource(indexes[0])
        self._pending_row_data = self.model_src.get_row_data(src_idx.row())
        self._click_timer.start()

    def _do_load_panel_detail(self):
        row_data = self._pending_row_data
        if row_data is None: return
        num_proc = row_data[0]; tipo_proc = row_data[1]
        det, acts = self.db.fetch_detalles_y_actuaciones(num_proc)
        self.lbl_context_title.setText(f"Expediente: {num_proc} ({tipo_proc})")
        self.lbl_tema.setText(f"Tema: {str(det['Tema']).title()}")
        self.lbl_sub.setText(f"Subtema: {str(det['Subtema']).title()}")
        self.lbl_dep.setText(f"Dep: {det['Dependencia']}")
        
        if num_proc.upper().startswith("M"):
            self.lbl_acts_title.setText("ACTUACIONES (No aplica para MASC)")
            self.tbl_acts.setModel(TableModel([], ["Fecha", "Actuación", "Anotación"]))
        else:
            self.lbl_acts_title.setText("ACTUACIONES RECIENTES (últimas 20)")
            acts_model = ActuacionesTableModel(acts, ["Fecha", "Actuación", "Anotación"], date_col_idx=0)
            acts_proxy = QSortFilterProxyModel(); acts_proxy.setSourceModel(acts_model); acts_proxy.setSortRole(Qt.UserRole)
            self.tbl_acts.setModel(acts_proxy); self.tbl_acts.setSortingEnabled(True); self.tbl_acts.sortByColumn(0, Qt.DescendingOrder)
            h = self.tbl_acts.horizontalHeader(); h.setSectionResizeMode(QHeaderView.Interactive); h.resizeSection(0, 150); h.resizeSection(1, 250)

    def on_table_double_click(self, index: QModelIndex):
        if not index.isValid(): return
        src_idx = self.proxy.mapToSource(index)
        num_proc = self.model_src.get_row_data(src_idx.row())[0]
        self.open_process_window(num_proc)

    def open_process_window(self, num_proc: str):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            win = DetalleProcesoWindow(num_proc, self.db)
            self.detail_windows.append(win)
            win.destroyed.connect(lambda obj=win: self._remove_detail_window(obj))
            if hasattr(self, '_toggle') and self._toggle.is_dark():
                win.update_theme_ui(True)
            win.showNormal(); win.raise_(); win.activateWindow()
        finally:
            QApplication.restoreOverrideCursor()

    def abrir_dashboard(self):
        self.dash_window = DashboardAnaliticoWindow(self.db, self)
        if hasattr(self, '_toggle') and self._toggle.is_dark():
            self.dash_window.update_theme_ui(True)
        self.dash_window.show()

    def _remove_detail_window(self, win):
        try: self.detail_windows.remove(win)
        except ValueError: pass



class DialogFestivos(QDialog):
    """Administración de festivos y generador de vacancia judicial."""

    def __init__(self, db_repo, parent=None):
        super().__init__(parent)
        self.db = db_repo
        self.setWindowTitle("📅 Festivos y Vacancia Judicial")
        self.resize(820, 640)
        self.setStyleSheet(STYLESHEET)
        self._fecha_editando = None   # None = modo inserción
        self._setup_ui()
        self._cargar_tabla()

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(14)

        lbl = QLabel("Gestión de Festivos Nacionales")
        lbl.setObjectName("HeaderProcess")
        root.addWidget(lbl)

        bar = QHBoxLayout()
        bar.addWidget(QLabel("Filtrar año:"))
        self.cmb_anio = QComboBox()
        self.cmb_anio.setFixedWidth(100)
        self.cmb_anio.addItem("Todos")
        anio_actual = date.today().year
        for a in range(anio_actual - 5, anio_actual + 6):
            self.cmb_anio.addItem(str(a))
        self.cmb_anio.setCurrentText(str(anio_actual))
        self.cmb_anio.currentTextChanged.connect(self._cargar_tabla)
        bar.addWidget(self.cmb_anio)
        bar.addStretch()
        btn_importar = QPushButton("🌎 Importar festivos Colombia")
        btn_importar.setObjectName("BtnSecondary")
        btn_importar.clicked.connect(self._importar_colombia)
        bar.addWidget(btn_importar)
        root.addLayout(bar)

        self.tabla = QTableWidget(0, 2)
        self.tabla.setHorizontalHeaderLabels(["Fecha", "Descripción"])
        self.tabla.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.tabla.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabla.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.itemSelectionChanged.connect(self._on_seleccion)
        root.addWidget(self.tabla)

        grp_form = QGroupBox("Agregar / Editar festivo")
        form_lay = QHBoxLayout(grp_form)
        self.dte_fecha = QDateEdit()
        self.dte_fecha.setCalendarPopup(True)
        self.dte_fecha.setDate(QDate.currentDate())
        self.dte_fecha.setDisplayFormat("dd/MM/yyyy")
        self.dte_fecha.setFixedWidth(130)
        self.inp_desc = QLineEdit()
        self.inp_desc.setPlaceholderText("Descripción del festivo")
        self.btn_guardar_fest = QPushButton("💾 Guardar")
        self.btn_guardar_fest.setObjectName("BtnGuardar")
        self.btn_guardar_fest.clicked.connect(self._guardar_festivo)
        self.btn_cancelar_edit = QPushButton("✕ Cancelar")
        self.btn_cancelar_edit.setObjectName("BtnSecondary")
        self.btn_cancelar_edit.setVisible(False)
        self.btn_cancelar_edit.clicked.connect(self._cancelar_edicion)
        btn_eliminar = QPushButton("🗑 Eliminar seleccionado")
        btn_eliminar.setObjectName("BtnEliminar")
        btn_eliminar.clicked.connect(self._eliminar_festivo)
        form_lay.addWidget(QLabel("Fecha:"))
        form_lay.addWidget(self.dte_fecha)
        form_lay.addWidget(QLabel("Descripción:"))
        form_lay.addWidget(self.inp_desc, 1)
        form_lay.addWidget(self.btn_guardar_fest)
        form_lay.addWidget(self.btn_cancelar_edit)
        form_lay.addWidget(btn_eliminar)
        root.addWidget(grp_form)

        grp_vac = QGroupBox("Generar vacancia judicial")
        vac_lay = QHBoxLayout(grp_vac)
        self.dte_vac_inicio = QDateEdit()
        self.dte_vac_inicio.setCalendarPopup(True)
        self.dte_vac_inicio.setDisplayFormat("dd/MM/yyyy")
        self.dte_vac_inicio.setDate(QDate.currentDate())
        self.dte_vac_inicio.setFixedWidth(130)
        self.dte_vac_fin = QDateEdit()
        self.dte_vac_fin.setCalendarPopup(True)
        self.dte_vac_fin.setDisplayFormat("dd/MM/yyyy")
        self.dte_vac_fin.setDate(QDate.currentDate())
        self.dte_vac_fin.setFixedWidth(130)
        btn_generar = QPushButton("⚡ Generar vacancia")
        btn_generar.setObjectName("BtnPrimary")
        btn_generar.clicked.connect(self._generar_vacancia)
        vac_lay.addWidget(QLabel("Inicio:"))
        vac_lay.addWidget(self.dte_vac_inicio)
        vac_lay.addWidget(QLabel("Fin:"))
        vac_lay.addWidget(self.dte_vac_fin)
        vac_lay.addWidget(btn_generar)
        vac_lay.addStretch()
        root.addWidget(grp_vac)

        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.setObjectName("BtnSecondary")
        btn_cerrar.clicked.connect(self.accept)
        root.addWidget(btn_cerrar, alignment=Qt.AlignRight)

    def _cargar_tabla(self):
        anio_txt = self.cmb_anio.currentText()
        todos = anio_txt == "Todos"
        anio  = None if todos else int(anio_txt)
        filas = self.db.festivos_listar()
        if not todos:
            filas = [(f, d) for f, d in filas if f and f.year == anio]
        self.tabla.setRowCount(0)
        for fecha, desc in filas:
            r = self.tabla.rowCount()
            self.tabla.insertRow(r)
            item_f = QTableWidgetItem(fecha.strftime("%d/%m/%Y") if fecha else "")
            item_f.setData(Qt.UserRole, fecha)
            self.tabla.setItem(r, 0, item_f)
            self.tabla.setItem(r, 1, QTableWidgetItem(desc))

    def _on_seleccion(self):
        row = self.tabla.currentRow()
        if row < 0:
            return
        fecha = self.tabla.item(row, 0).data(Qt.UserRole)
        desc  = self.tabla.item(row, 1).text()
        if fecha:
            self._fecha_editando = fecha
            self.dte_fecha.setDate(QDate(fecha.year, fecha.month, fecha.day))
            self.inp_desc.setText(desc)
            self.btn_cancelar_edit.setVisible(True)
            self.btn_guardar_fest.setText("✏️ Actualizar")

    def _cancelar_edicion(self):
        self._fecha_editando = None
        self.dte_fecha.setDate(QDate.currentDate())
        self.inp_desc.clear()
        self.btn_cancelar_edit.setVisible(False)
        self.btn_guardar_fest.setText("💾 Guardar")
        self.tabla.clearSelection()

    def _guardar_festivo(self):
        qd = self.dte_fecha.date()
        fecha_nueva = date(qd.year(), qd.month(), qd.day())
        desc = self.inp_desc.text().strip()
        if not desc:
            QMessageBox.warning(self, "Aviso", "Ingrese una descripción para el festivo.")
            return
        if self._fecha_editando is None:
            if not self.db.festivo_insertar(fecha_nueva, desc):
                QMessageBox.warning(self, "Duplicado",
                    "El festivo ya se encuentra registrado en la base de datos")
                return
        else:
            if fecha_nueva != self._fecha_editando and self.db.festivo_existe(fecha_nueva):
                QMessageBox.warning(self, "Duplicado",
                    "El festivo ya se encuentra registrado en la base de datos")
                return
            self.db.festivo_actualizar(self._fecha_editando, fecha_nueva, desc)
        self._cancelar_edicion()
        self._cargar_tabla()

    def _eliminar_festivo(self):
        row = self.tabla.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Aviso", "Seleccione un festivo para eliminar.")
            return
        fecha = self.tabla.item(row, 0).data(Qt.UserRole)
        if not fecha:
            return
        if QMessageBox.question(self, "Confirmar",
                f"¿Eliminar el festivo del {fecha.strftime('%d/%m/%Y')}?",
                QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            self.db.festivo_eliminar(fecha)
            self._cancelar_edicion()
            self._cargar_tabla()

    def _generar_vacancia(self):
        qi = self.dte_vac_inicio.date()
        qf = self.dte_vac_fin.date()
        inicio = date(qi.year(), qi.month(), qi.day())
        fin    = date(qf.year(), qf.month(), qf.day())
        if fin < inicio:
            QMessageBox.warning(self, "Aviso", "La fecha de fin debe ser posterior a la de inicio.")
            return
        existentes = {f for f, _ in self.db.festivos_listar()}
        candidatos = []
        cur = inicio
        while cur <= fin:
            if cur.weekday() < 5 and cur not in existentes:
                candidatos.append((cur, "Vacancia judicial"))
            cur += timedelta(days=1)
        if not candidatos:
            QMessageBox.information(self, "Sin cambios",
                "Todas las fechas del rango ya están registradas o son fin de semana.")
            return
        if QMessageBox.question(self, "Confirmar",
                f"Se agregarán {len(candidatos)} día(s) hábiles como 'Vacancia judicial'.\n¿Continuar?",
                QMessageBox.Yes | QMessageBox.No) == QMessageBox.Yes:
            ins, om = self.db.festivos_insertar_lote(candidatos)
            QMessageBox.information(self, "Listo",
                f"Vacancia generada.\nInsertados: {ins}  |  Omitidos (ya existían): {om}")
            self._cargar_tabla()

    def _importar_colombia(self):
        anio_txt = self.cmb_anio.currentText()
        if anio_txt == "Todos":
            QMessageBox.warning(self, "Aviso", "Seleccione un año específico para importar.")
            return
        anio = int(anio_txt)
        try:
            import holidays as _holidays
            co = _holidays.Colombia(years=anio)
        except ImportError:
            QMessageBox.critical(self, "Error",
                "La librería 'holidays' no está instalada.\nEjecute:  pip install holidays")
            return
        pares = sorted(co.items())
        if not pares:
            QMessageBox.information(self, "Sin datos", f"No se encontraron festivos para {anio}.")
            return
        if QMessageBox.question(self, "Confirmar",
                f"Se importarán hasta {len(pares)} festivos de Colombia para {anio}.\n"
                "Los que ya existan serán omitidos. ¿Continuar?",
                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        ins, om = self.db.festivos_insertar_lote(pares)
        QMessageBox.information(self, "Importación completada",
            f"Año {anio}\nInsertados: {ins}  |  Ya existían: {om}")
        self._cargar_tabla()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))

    login_dialog = DialogLoginHelena()
    if login_dialog.exec() != QDialog.Accepted:
        sys.exit(0)

    window = MainWindow()
    window.show()
    sys.exit(app.exec())