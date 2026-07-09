"""
Cliente HTTP hacia la API de integración Desidia <-> Helena (127.0.0.1:8000).

Reemplaza gradualmente las consultas SQL directas a las tablas legadas
(Helena, Data_Proceso, Expediente_Helena) por llamadas a la API nueva.
Ver ADR-0006 (login/sesión) y CLAUDE.md raíz del proyecto api_desidia_helena.

Diseño defensivo: cualquier fallo de red o de la API (no está corriendo,
timeout, 5xx) se traduce en None/False en vez de excepción — quien llama
decide si cae de vuelta a la consulta SQL vieja (fetch_full_detail,
fetch_expediente_helena en main2.py).
"""

import configparser
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

logger = logging.getLogger(__name__)


def _get_base_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).parent


def _leer_config_api() -> Tuple[str, str, float]:
    """Lee la sección [api] de config.ini. Crea la sección con defaults si falta."""
    cfg_path = _get_base_dir() / "config.ini"
    cfg = configparser.ConfigParser()
    dirty = False

    if cfg_path.exists():
        cfg.read(cfg_path, encoding="utf-8")

    if "api" not in cfg:
        cfg["api"] = {}
        dirty = True

    defaults = {
        "base_url": "http://127.0.0.1:8000",
        "client_header": "control-desidia",
        "timeout_seconds": "15",
    }
    for key, value in defaults.items():
        if key not in cfg["api"]:
            cfg["api"][key] = value
            dirty = True

    if dirty:
        with open(cfg_path, "w", encoding="utf-8") as f:
            cfg.write(f)
        logger.info("Sección [api] agregada a config.ini con valores por defecto")

    base_url = cfg.get("api", "base_url", fallback="http://127.0.0.1:8000").rstrip("/")
    client_header = cfg.get("api", "client_header", fallback="control-desidia")
    timeout = cfg.getfloat("api", "timeout_seconds", fallback=15.0)
    return base_url, client_header, timeout


class ApiClient:
    """Cliente delgado hacia la API local. Una instancia por proceso de Desidia."""

    def __init__(self) -> None:
        self.base_url, client_header, self.timeout = _leer_config_api()
        self._headers = {"X-Desidia-Client": client_header}

    def login(self, usuario: str, password: str) -> Tuple[bool, str]:
        """POST /api/v1/auth/login — valida las credenciales contra Helena
        real antes de guardar la sesión (ver login_helena.py en la API).
        Retorna (exito, mensaje_error) con un mensaje legible según el
        código de error que devuelva la API."""
        try:
            r = requests.post(
                f"{self.base_url}/api/v1/auth/login",
                json={"usuario": usuario, "password": password},
                headers=self._headers,
                timeout=self.timeout,
            )
            if r.status_code == 200:
                return True, ""

            codigo = ""
            try:
                codigo = r.json().get("error", {}).get("codigo", "")
            except ValueError:
                pass

            if codigo == "HELENA_AUTH_ERROR":
                return False, "Usuario o contraseña incorrectos."
            if codigo in ("HELENA_UNAVAILABLE", "HELENA_TIMEOUT"):
                return False, "Helena no está disponible en este momento. Intenta de nuevo más tarde."
            return False, f"La API respondió {r.status_code}: {r.text[:200]}"
        except requests.RequestException as exc:
            return False, (
                f"No se pudo conectar con la API local ({self.base_url}). "
                f"¿Está corriendo? Detalle: {exc}"
            )

    def get_expediente(self, numero_proceso: str) -> Optional[Dict[str, Any]]:
        """GET /api/v1/expediente/{numero_proceso}.

        Retorna None ante cualquier fallo (404, red, timeout, 5xx) — el
        llamador debe caer de vuelta a la consulta SQL local en ese caso.
        """
        try:
            r = requests.get(
                f"{self.base_url}/api/v1/expediente/{numero_proceso}",
                headers=self._headers,
                timeout=self.timeout,
            )
            if r.status_code == 200:
                return r.json()
            logger.warning(
                "get_expediente(%s) -> %s, usando fallback SQL", numero_proceso, r.status_code
            )
            return None
        except requests.RequestException as exc:
            logger.warning("get_expediente(%s) sin conexión (%s), usando fallback SQL",
                            numero_proceso, exc)
            return None

    def sync_sabana(self, cedula_abogado: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
        """POST /api/v1/sabana/sync — dispara la sincronización real contra
        Helena para la cédula dada (reemplaza el RPA Update_Helena_API.exe).

        Retorna (exito, mensaje_error, resumen). `resumen` trae
        procesos_recibidos/nuevos/actualizados y warnings cuando exito=True.
        No hace reintentos ni polling — el sync es síncrono del lado de la API.
        """
        try:
            r = requests.post(
                f"{self.base_url}/api/v1/sabana/sync",
                json={"cedula_abogado": cedula_abogado},
                headers=self._headers,
                timeout=max(self.timeout, 120.0),
            )
            if r.status_code == 200:
                return True, "", r.json()

            codigo = ""
            try:
                codigo = r.json().get("error", {}).get("codigo", "")
            except ValueError:
                pass

            if codigo == "SESION_NO_INICIADA":
                return False, "Debes iniciar sesión con tu usuario de Helena antes de sincronizar.", None
            if codigo == "SYNC_YA_EN_CURSO":
                return False, "Ya hay una sincronización en curso para este abogado. Espera a que termine.", None
            if codigo == "HELENA_AUTH_ERROR":
                return False, "Las credenciales de Helena ya no son válidas. Vuelve a iniciar sesión.", None
            if codigo in ("HELENA_UNAVAILABLE", "HELENA_TIMEOUT"):
                return False, "Helena no está disponible en este momento. Intenta de nuevo más tarde.", None
            return False, f"La API respondió {r.status_code}: {r.text[:200]}", None
        except requests.RequestException as exc:
            return False, (
                f"No se pudo conectar con la API local ({self.base_url}). "
                f"¿Está corriendo? Detalle: {exc}"
            ), None

    def get_sabana(self) -> Optional[List[Dict[str, Any]]]:
        """GET /api/v1/sabana — sábana plana completa (RF-05).

        Retorna None ante cualquier fallo — el llamador debe caer de vuelta
        al listado SQL local. Cada fila trae `id_helena`: si no es None, el
        proceso pasó por un sync real y su `estado` usa el vocabulario
        crudo de Helena; si es None, solo viene de la migración legacy y su
        `estado` fue normalizado por ese script (no confundir con el
        vocabulario real de Helena — ver hallazgo 2026-07-07).
        """
        try:
            r = requests.get(
                f"{self.base_url}/api/v1/sabana",
                headers=self._headers,
                timeout=max(self.timeout, 30.0),
            )
            if r.status_code == 200:
                return r.json()
            logger.warning("get_sabana() -> %s, usando fallback SQL", r.status_code)
            return None
        except requests.RequestException as exc:
            logger.warning("get_sabana() sin conexión (%s), usando fallback SQL", exc)
            return None
