"""Servicio de tickets regalo.

Un ticket regalo es un documento volátil ligado a una venta: lleva un
código de barras interno (EAN-13, prefijo 97), no muestra precios y sirve
para cambios durante un número de días configurable (clave
``ticket_regalo_dias`` de la tabla configuracion). La caducidad se cuenta
SIEMPRE desde la fecha de la venta: reimprimirlo no reinicia el plazo.
"""
import logging
from datetime import datetime, timedelta
from typing import Optional

from kool_tpv.base_datos.db_wrapper import Database
from kool_tpv.modulos.ticket.ticket_regalo_repository import TicketRegaloRepository
from kool_tpv.utils.barcode_gen_utils import generate_internal_number

logger = logging.getLogger(__name__)

PREFIJO_CODIGO = '97'
DIAS_DEFECTO = 30


class TicketRegaloService:
    def __init__(self, db: Database):
        self.db = db
        self.repo = TicketRegaloRepository(db)

    # ------------------------------------------------------------------
    def dias_validez(self) -> int:
        """Días de validez configurados (configuracion.ticket_regalo_dias)."""
        row = self.db.fetch_one(
            "SELECT valor FROM configuracion WHERE clave = 'ticket_regalo_dias'")
        try:
            dias = int(row[0]) if row else DIAS_DEFECTO
        except (TypeError, ValueError):
            logger.warning(
                f"ticket_regalo_dias con valor no válido: {row!r}; usando {DIAS_DEFECTO}")
            dias = DIAS_DEFECTO
        return max(dias, 1)

    # ------------------------------------------------------------------
    def _fecha_venta(self, ticket_id: int) -> Optional[datetime]:
        row = self.db.fetch_one(
            'SELECT created_at FROM tickets WHERE id = ?', (int(ticket_id),))
        if not row or not row[0]:
            return None
        raw = str(row[0])
        for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S', '%Y-%m-%d'):
            try:
                return datetime.strptime(raw[:19], fmt)
            except ValueError:
                continue
        try:
            return datetime.fromisoformat(raw)
        except ValueError:
            return None

    # ------------------------------------------------------------------
    def _generar_codigo(self) -> str:
        """EAN-13 interno único, verificado también contra tickets_regalo."""
        for _ in range(20):
            codigo = generate_internal_number(self.db, prefix=PREFIJO_CODIGO)
            if not self.repo.existe_codigo(codigo):
                return codigo
        raise RuntimeError('No se pudo generar un código de ticket regalo único')

    # ------------------------------------------------------------------
    def dias_restantes_para(self, ticket_id: int) -> Optional[int]:
        """Días de validez que le quedarían a un ticket regalo de esa venta.

        Negativo si la venta ya superó el plazo (emitirlo no serviría).
        None si el ticket no existe.
        """
        fecha_venta = self._fecha_venta(ticket_id)
        if fecha_venta is None:
            return None
        cad = fecha_venta + timedelta(days=self.dias_validez())
        return (cad.date() - datetime.now().date()).days

    # ------------------------------------------------------------------
    def emitir(self, ticket_id: int, cajero: str = '',
               usuario_id: Optional[int] = None) -> dict:
        """Emite un ticket regalo para una venta y devuelve su registro.

        La caducidad se calcula desde la fecha de la venta, no desde hoy:
        una reemisión posterior no amplía el plazo.
        """
        fecha_venta = self._fecha_venta(ticket_id)
        if fecha_venta is None:
            raise ValueError(f'No existe el ticket {ticket_id} o no tiene fecha')

        codigo = self._generar_codigo()
        caducidad = fecha_venta + timedelta(days=self.dias_validez())
        self.repo.crear(
            codigo=codigo,
            ticket_id=ticket_id,
            fecha_caducidad=caducidad.strftime('%Y-%m-%d'),
            usuario_id=usuario_id,
            cajero=cajero,
        )
        regalo = self.repo.obtener_por_codigo(codigo)
        logger.info(
            f'Ticket regalo {codigo} emitido para ticket {ticket_id} '
            f'(válido hasta {regalo["fecha_caducidad"]})')
        return regalo

    # ------------------------------------------------------------------
    def obtener_por_codigo(self, codigo: str) -> Optional[dict]:
        """Ticket regalo con su estado resuelto ('activo'/'canjeado'/'anulado'/'caducado')
        y los días que le quedan. None si el código no existe."""
        regalo = self.repo.obtener_por_codigo(codigo)
        if regalo is None:
            return None
        return self._resolver_estado(regalo)

    def listar_por_ticket(self, ticket_id: int) -> list[dict]:
        """Tickets regalo de una venta con estado resuelto."""
        return [self._resolver_estado(r) for r in self.repo.listar_por_ticket(ticket_id)]

    # ------------------------------------------------------------------
    def _resolver_estado(self, regalo: dict) -> dict:
        """Añade 'estado_real' y 'dias_restantes' al registro.

        Si está 'activo' pero la fecha de caducidad ya pasó, se informa como
        'caducado' sin tocar la fila (el histórico se conserva).
        """
        estado = regalo.get('estado') or 'activo'
        dias_restantes = 0
        try:
            cad = datetime.strptime(str(regalo['fecha_caducidad'])[:10], '%Y-%m-%d').date()
            dias_restantes = (cad - datetime.now().date()).days
        except (KeyError, TypeError, ValueError):
            logger.warning(f"Fecha de caducidad ilegible en ticket regalo {regalo.get('codigo')}")

        regalo['dias_restantes'] = dias_restantes
        if estado == 'activo' and dias_restantes < 0:
            regalo['estado_real'] = 'caducado'
        else:
            regalo['estado_real'] = estado
        return regalo

    def es_canjeable(self, codigo: str) -> tuple[bool, Optional[dict], str]:
        """Comprueba si un código sirve para cambio.

        Devuelve (ok, regalo|None, motivo) con el motivo en mayúsculas
        listo para mostrar en un aviso.
        """
        regalo = self.obtener_por_codigo(codigo)
        if regalo is None:
            return False, None, 'CÓDIGO NO RECONOCIDO'
        estado = regalo['estado_real']
        if estado == 'canjeado':
            return False, regalo, 'ESTE TICKET REGALO YA FUE CANJEADO'
        if estado == 'anulado':
            return False, regalo, 'ESTE TICKET REGALO ESTÁ ANULADO'
        if estado == 'caducado':
            return False, regalo, 'TICKET REGALO CADUCADO'
        return True, regalo, ''

    # ------------------------------------------------------------------
    def marcar_canjeado(self, codigo: str, num_ticket_uso: str) -> bool:
        """Marca el ticket regalo como canjeado en la operación indicada."""
        return self.repo.marcar_canjeado(
            codigo, num_ticket_uso, datetime.now().isoformat())
