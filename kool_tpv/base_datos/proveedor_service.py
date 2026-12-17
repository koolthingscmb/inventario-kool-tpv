"""Servicio de proveedores - CRUD completo."""
import logging
import re
import unicodedata
from difflib import SequenceMatcher


class ProveedorService:
    def __init__(self, db):
        self.db = db

    # Columnas leídas en los listados/fichas — se piden y se mapean por nombre,
    # nunca por posición, para que el orden de la tabla no rompa nada.
    _COLUMNAS = (
        'id', 'nombre', 'que_vende', 'nif_cif', 'iva_intracom', 'dir_fiscal',
        'dir_envio', 'email', 'telefono', 'forma_pago', 'persona_comercial',
        'telefono_comercial', 'email_comercial', 'web', 'notas', 'mapeo_csv',
        'mapeo_colores', 'mapeo_tallas', 'mapeo_variantes', 'es_produccion'
    )

    @classmethod
    def _row_a_proveedor(cls, row):
        """Convertir una fila (en el orden de _COLUMNAS) a dict de proveedor."""
        p = dict(zip(cls._COLUMNAS, row))
        for k, v in p.items():
            if v is None:
                p[k] = '' if k != 'mapeo_csv' else None
        p['es_produccion'] = p['es_produccion'] or 0
        return p

    def get_all_proveedores(self):
        """Obtener todos los proveedores."""
        try:
            query = f"SELECT {', '.join(self._COLUMNAS)} FROM proveedores ORDER BY nombre ASC"
            rows = self.db.fetch_all(query)
            return [self._row_a_proveedor(r) for r in rows or []]
        except Exception:
            logging.exception('Error obteniendo proveedores')
            return []

    def get_proveedores_con_mapeos(self):
        """Obtener proveedores marcados como de producción."""
        try:
            query = (f"SELECT {', '.join(self._COLUMNAS)} FROM proveedores "
                     "WHERE es_produccion = 1 ORDER BY nombre ASC")
            rows = self.db.fetch_all(query)
            return [self._row_a_proveedor(r) for r in rows or []]
        except Exception:
            logging.exception('Error obteniendo proveedores de producción')
            return []

    def get_proveedor(self, proveedor_id):
        """Obtener un proveedor por ID.

        Args:
            proveedor_id: ID del proveedor

        Returns:
            dict con datos del proveedor o None si no existe
        """
        try:
            query = f"SELECT {', '.join(self._COLUMNAS)} FROM proveedores WHERE id = ?"
            row = self.db.fetch_one(query, (proveedor_id,))
            return self._row_a_proveedor(row) if row else None
        except Exception:
            logging.exception(f'Error obteniendo proveedor {proveedor_id}')
            return None

    def crear_proveedor(self, nombre, que_vende='', nif_cif='', iva_intracom='',
                        dir_fiscal='', dir_envio='', email='', telefono='',
                        forma_pago='', persona_comercial='', telefono_comercial='',
                        email_comercial='', web='', notas='', es_produccion=0):
        """Crear nuevo proveedor. Devuelve el ID creado o None si falla."""
        try:
            query = """INSERT INTO proveedores
                       (nombre, que_vende, nif_cif, iva_intracom, dir_fiscal, dir_envio,
                        email, telefono, forma_pago, persona_comercial, telefono_comercial,
                        email_comercial, web, notas, es_produccion)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"""
            cur = self.db.execute_query(query, (nombre, que_vende, nif_cif, iva_intracom,
                                         dir_fiscal, dir_envio, email, telefono,
                                         forma_pago, persona_comercial, telefono_comercial,
                                         email_comercial, web, notas, es_produccion))
            return cur.lastrowid
        except Exception:
            logging.exception('Error guardando proveedor')
            return None

    def save_proveedor(self, nombre, que_vende='', nif_cif='', iva_intracom='',
                       dir_fiscal='', dir_envio='', email='', telefono='',
                       forma_pago='', persona_comercial='', telefono_comercial='',
                       email_comercial='', web='', notas='', es_produccion=0):
        """Crear nuevo proveedor. Devuelve True/False (compatibilidad)."""
        return self.crear_proveedor(
            nombre, que_vende, nif_cif, iva_intracom,
            dir_fiscal, dir_envio, email, telefono,
            forma_pago, persona_comercial, telefono_comercial,
            email_comercial, web, notas, es_produccion
        ) is not None

    def update_proveedor(self, prov_id, nombre, que_vende='', nif_cif='', iva_intracom='', 
                        dir_fiscal='', dir_envio='', email='', telefono='', 
                        forma_pago='', persona_comercial='', telefono_comercial='', 
                        email_comercial='', web='', notas='', es_produccion=0):
        """Actualizar proveedor existente."""
        try:
            query = """UPDATE proveedores SET 
                       nombre=?, que_vende=?, nif_cif=?, iva_intracom=?, 
                       dir_fiscal=?, dir_envio=?, email=?, telefono=?, 
                       forma_pago=?, persona_comercial=?, telefono_comercial=?, 
                       email_comercial=?, web=?, notas=?, es_produccion=? 
                       WHERE id=?"""
            self.db.execute_query(query, (nombre, que_vende, nif_cif, iva_intracom, 
                                         dir_fiscal, dir_envio, email, telefono, 
                                         forma_pago, persona_comercial, telefono_comercial, 
                                         email_comercial, web, notas, es_produccion, prov_id))
            return True
        except Exception:
            logging.exception('Error actualizando proveedor')
            return False

    def contar_asociaciones(self, prov_id):
        """Número de productos y albaranes que dependen del proveedor.

        Returns:
            dict {'productos': int, 'albaranes': int}
        """
        try:
            row_p = self.db.fetch_one(
                "SELECT COUNT(*) FROM productos WHERE proveedor_id = ?", (prov_id,))
            row_a = self.db.fetch_one(
                "SELECT COUNT(*) FROM albaranes WHERE proveedor_id = ?", (prov_id,))
            return {
                'productos': row_p[0] if row_p else 0,
                'albaranes': row_a[0] if row_a else 0,
            }
        except Exception:
            logging.exception(f'Error contando asociaciones del proveedor {prov_id}')
            return {'productos': 0, 'albaranes': 0}

    def delete_proveedor(self, prov_id):
        """Eliminar proveedor."""
        try:
            query = "DELETE FROM proveedores WHERE id = ?"
            self.db.execute_query(query, (prov_id,))
            return True
        except Exception:
            logging.exception('Error eliminando proveedor')
            return False

    @staticmethod
    def _normalizar_nombre(nombre):
        """Mayúsculas, sin tildes, sin signos y sin espacios dobles."""
        t = unicodedata.normalize('NFKD', nombre or '')
        t = ''.join(ch for ch in t if not unicodedata.combining(ch))
        t = re.sub(r'[^A-Z0-9 ]', ' ', t.upper())
        return ' '.join(t.split())

    def buscar_similares(self, nombre, excluir_id=None):
        """Proveedores con nombre igual o parecido al dado.

        Devuelve lista de dicts {id, nombre, nivel} donde nivel es
        'igual' (mismo nombre normalizado) o 'parecido' (muy similar o
        uno contenido en el otro). Ordenada: iguales primero.
        """
        try:
            objetivo = self._normalizar_nombre(nombre)
            if not objetivo:
                return []

            similares = []
            for p in self.get_all_proveedores():
                if excluir_id is not None and p.get('id') == excluir_id:
                    continue
                norm = self._normalizar_nombre(p.get('nombre'))
                if not norm:
                    continue
                if norm == objetivo:
                    nivel = 'igual'
                elif (len(norm) >= 4 and norm in objetivo) or \
                     (len(objetivo) >= 4 and objetivo in norm) or \
                     SequenceMatcher(None, objetivo, norm).ratio() >= 0.80:
                    nivel = 'parecido'
                else:
                    continue
                similares.append({'id': p.get('id'), 'nombre': p.get('nombre'), 'nivel': nivel})

            similares.sort(key=lambda s: 0 if s['nivel'] == 'igual' else 1)
            return similares
        except Exception:
            logging.exception('Error buscando proveedores similares')
            return []

    def get_mapeo_csv(self, proveedor_id):
        """Obtener configuración de mapeo CSV del proveedor.

        Args:
            proveedor_id: ID del proveedor

        Returns:
            str: JSON string con mapeo o None si no existe
        """
        try:
            query = "SELECT mapeo_csv FROM proveedores WHERE id = ?"
            row = self.db.fetch_one(query, (proveedor_id,))
            if row and row[0]:
                return row[0]
            return None
        except Exception:
            logging.exception(f'Error obteniendo mapeo_csv proveedor {proveedor_id}')
            return None

    def save_mapeo_csv(self, proveedor_id, mapeo_json):
        """Guardar configuración de mapeo CSV del proveedor.

        Args:
            proveedor_id: ID del proveedor
            mapeo_json: String JSON con configuración de mapeo

        Returns:
            bool: True si OK, False si error
        """
        try:
            query = "UPDATE proveedores SET mapeo_csv = ? WHERE id = ?"
            self.db.execute_query(query, (mapeo_json, proveedor_id))
            logging.info(f'Mapeo CSV actualizado para proveedor {proveedor_id}')
            return True
        except Exception:
            logging.exception(f'Error guardando mapeo_csv proveedor {proveedor_id}')
            return False

    def get_mapeo_colores(self, proveedor_id):
        """Obtener configuración de mapeo de colores del proveedor."""
        try:
            query = "SELECT mapeo_colores FROM proveedores WHERE id = ?"
            row = self.db.fetch_one(query, (proveedor_id,))
            if row and row[0]:
                return row[0]
            return None
        except Exception:
            logging.exception(f'Error obteniendo mapeo_colores proveedor {proveedor_id}')
            return None

    def save_mapeo_colores(self, proveedor_id, mapeo_json):
        """Guardar configuración de mapeo de colores del proveedor."""
        try:
            query = "UPDATE proveedores SET mapeo_colores = ? WHERE id = ?"
            self.db.execute_query(query, (mapeo_json, proveedor_id))
            logging.info(f'Mapeo colores actualizado para proveedor {proveedor_id}')
            return True
        except Exception:
            logging.exception(f'Error guardando mapeo_colores proveedor {proveedor_id}')
            return False

    def get_mapeo_variantes(self, proveedor_id):
        """Obtener configuración de mapeo de variantes del proveedor."""
        try:
            query = "SELECT mapeo_variantes FROM proveedores WHERE id = ?"
            row = self.db.fetch_one(query, (proveedor_id,))
            if row and row[0]:
                return row[0]
            return None
        except Exception:
            logging.exception(f'Error obteniendo mapeo_variantes proveedor {proveedor_id}')
            return None

    def save_mapeo_variantes(self, proveedor_id, mapeo_json):
        """Guardar configuración de mapeo de variantes del proveedor."""
        try:
            query = "UPDATE proveedores SET mapeo_variantes = ? WHERE id = ?"
            self.db.execute_query(query, (mapeo_json, proveedor_id))
            logging.info(f'Mapeo variantes actualizado para proveedor {proveedor_id}')
            return True
        except Exception:
            logging.exception(f'Error guardando mapeo_variantes proveedor {proveedor_id}')
            return False

    def get_mapeo_tallas(self, proveedor_id):
        """Obtener configuración de mapeo de tallas del proveedor."""
        try:
            query = "SELECT mapeo_tallas FROM proveedores WHERE id = ?"
            row = self.db.fetch_one(query, (proveedor_id,))
            if row and row[0]:
                return row[0]
            return None
        except Exception:
            logging.exception(f'Error obteniendo mapeo_tallas proveedor {proveedor_id}')
            return None

    def save_mapeo_tallas(self, proveedor_id, mapeo_json):
        """Guardar configuración de mapeo de tallas del proveedor."""
        try:
            query = "UPDATE proveedores SET mapeo_tallas = ? WHERE id = ?"
            self.db.execute_query(query, (mapeo_json, proveedor_id))
            logging.info(f'Mapeo tallas actualizado para proveedor {proveedor_id}')
            return True
        except Exception:
            logging.exception(f'Error guardando mapeo_tallas proveedor {proveedor_id}')
            return False
