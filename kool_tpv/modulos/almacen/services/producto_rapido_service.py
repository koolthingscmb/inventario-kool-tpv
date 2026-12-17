"""Alta rápida de productos.

Único punto que define cómo se crea un producto "mínimo" en caliente
(por ejemplo, al escanear un EAN desconocido en un albarán):
- SKU = el EAN si lo hay; si no, se genera con generate_sku.
- Stock 0: el stock lo suma después el albarán (con su movimiento).
"""
import logging

from kool_tpv.modulos.almacen.producto_repository import ProductoRepository
from kool_tpv.utils.sku_generator import generate_sku

logger = logging.getLogger(__name__)


class ProductoRapidoService:
    def __init__(self, db):
        self.db = db

    def crear(self, *, nombre, ean='', coste=0.0, tipo_iva=21, pvp=0.0,
              categoria_id=None, tipo_id=None, proveedor_id=None,
              categoria_nombre='', tipo_nombre='') -> int:
        """Crear producto mínimo. Devuelve el id del producto creado.

        Lanza excepción si falla (la UI decide cómo avisar).
        """
        ean = (ean or '').strip()
        if ean:
            sku_final = ean
        else:
            sku_final = generate_sku(self.db, categoria_nombre, tipo_nombre, nombre)

        repo = ProductoRepository(self.db)
        producto_id = repo.guardar_producto_completo(
            nombre=nombre,
            nombre_boton=nombre[:20],
            sku=sku_final,
            categoria_id=categoria_id,
            tipo_id=tipo_id,
            proveedor_id=proveedor_id,
            iva=tipo_iva,
            stock_actual=0,
            stock_min=0,
            activo=1,
            pvp=pvp or 0,
            coste=coste or 0,
            codigos_barras=[ean] if ean else None,
            force_insert=True,
        )
        logger.info(f'Producto rápido creado: "{nombre}" (EAN {ean or "sin EAN"}) -> ID {producto_id}')
        return producto_id
