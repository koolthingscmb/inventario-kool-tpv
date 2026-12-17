"""Repository de tickets regalo — operaciones SQL sobre tickets_regalo.

Esta capa no realiza cálculos de negocio: ni caducidades ni estados.
Recibe los datos ya resueltos por el servicio.
"""
import logging
from typing import Optional

from kool_tpv.base_datos.db_wrapper import Database

logger = logging.getLogger(__name__)

_COLS = (
    'id, codigo, ticket_id, fecha_emision, fecha_caducidad, estado, '
    'usuario_id, cajero, fecha_uso, num_ticket_uso'
)


def _row_a_dict(row) -> dict:
    keys = _COLS.split(', ')
    return dict(zip(keys, row))


class TicketRegaloRepository:
    def __init__(self, db: Database):
        self.db = db

    # ------------------------------------------------------------------
    def crear(self, *, codigo: str, ticket_id: int, fecha_caducidad: str,
              usuario_id: Optional[int] = None, cajero: Optional[str] = None) -> int:
        """Inserta un ticket regalo activo y devuelve su id."""
        cur = self.db.connection.cursor()
        cur.execute(
            'INSERT INTO tickets_regalo (codigo, ticket_id, fecha_caducidad, '
            'estado, usuario_id, cajero) VALUES (?, ?, ?, ?, ?, ?)',
            (codigo, int(ticket_id), fecha_caducidad, 'activo',
             usuario_id, cajero or ''),
        )
        self.db.connection.commit()
        logger.info(f'Ticket regalo creado: {codigo} (ticket {ticket_id})')
        return int(cur.lastrowid)

    # ------------------------------------------------------------------
    def obtener_por_codigo(self, codigo: str) -> Optional[dict]:
        """Devuelve el ticket regalo como dict o None si no existe."""
        row = self.db.connection.cursor().execute(
            f'SELECT {_COLS} FROM tickets_regalo WHERE codigo = ?',
            (codigo,)).fetchone()
        return _row_a_dict(row) if row else None

    def existe_codigo(self, codigo: str) -> bool:
        row = self.db.connection.cursor().execute(
            'SELECT 1 FROM tickets_regalo WHERE codigo = ? LIMIT 1',
            (codigo,)).fetchone()
        return row is not None

    # ------------------------------------------------------------------
    def listar_por_ticket(self, ticket_id: int) -> list[dict]:
        """Todos los tickets regalo emitidos para una venta, del más nuevo al más viejo."""
        rows = self.db.connection.cursor().execute(
            f'SELECT {_COLS} FROM tickets_regalo WHERE ticket_id = ? '
            'ORDER BY fecha_emision DESC, id DESC',
            (int(ticket_id),)).fetchall()
        return [_row_a_dict(r) for r in rows]

    # ------------------------------------------------------------------
    def marcar_canjeado(self, codigo: str, num_ticket_uso: str,
                        fecha_uso: str) -> bool:
        """Marca el ticket regalo como canjeado. False si no existía."""
        cur = self.db.connection.cursor()
        cur.execute(
            "UPDATE tickets_regalo SET estado = 'canjeado', fecha_uso = ?, "
            'num_ticket_uso = ? WHERE codigo = ?',
            (fecha_uso, str(num_ticket_uso), codigo))
        self.db.connection.commit()
        ok = cur.rowcount > 0
        if ok:
            logger.info(f'Ticket regalo canjeado: {codigo}')
        return ok

    def anular(self, codigo: str) -> bool:
        """Anula un ticket regalo (p. ej. el cliente perdió el papel). False si no existía."""
        cur = self.db.connection.cursor()
        cur.execute(
            "UPDATE tickets_regalo SET estado = 'anulado' WHERE codigo = ?",
            (codigo,))
        self.db.connection.commit()
        ok = cur.rowcount > 0
        if ok:
            logger.info(f'Ticket regalo anulado: {codigo}')
        return ok
