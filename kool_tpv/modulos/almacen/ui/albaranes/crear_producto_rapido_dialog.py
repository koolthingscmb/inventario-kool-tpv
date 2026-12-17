"""Diálogo de alta rápida de producto (desde Entrada Manual de albaranes).

Cuando se escanea un EAN que no existe, permite dar de alta el producto
mínimo sin salir de la pantalla. La creación la hace ProductoRapidoService.
"""
import logging
import customtkinter as ctk

from kool_tpv.utils.dialogs.base_dialog import BaseDialog
from kool_tpv.utils.widgets.searchable_combo import SearchableCombo
from kool_tpv.modulos.almacen.services.producto_rapido_service import ProductoRapidoService

logger = logging.getLogger(__name__)


class CrearProductoRapidoDialog(BaseDialog):
    """Modal 'CREAR PRODUCTO NUEVO'. Devuelve en self.result el dict del
    producto creado (id, nombre, ean, coste, tipo_iva, pvp) o None."""

    def __init__(self, parent, db, ean='', coste=0.0, proveedor_id=None,
                 module_name='almacen', callback=None):
        self.db = db
        self.module_name = module_name
        self._ean = ean
        self._coste = coste
        self._proveedor_id = proveedor_id
        self._error_var = None

        super().__init__(parent, tipo='success', titulo='CREAR PRODUCTO NUEVO', callback=callback)

        # Más alto que el input estándar: tiene varios campos
        try:
            self.geometry(f"{self._dialog_width}x560")
            self._center_window(parent, self._dialog_width, 560)
        except Exception:
            pass

        self._cargar_combos()
        # Paleta del módulo para que los campos no choquen con el fondo del diálogo
        try:
            from kool_tpv.utils.config_loader import load_colors
            from kool_tpv.utils.utils import COLOR_BG_TERMINAL, COLOR_MATRIX
            self._mcolors = load_colors(module_name)
        except Exception:
            self._mcolors = {'background': '#000000', 'text': '#FFFFFF', 'border': '#3498db'}
        self._entry_kw = {
            'fg_color': self._mcolors.get('background'),
            'text_color': self._mcolors.get('text'),
            'border_color': self._mcolors.get('border', self._mcolors.get('primary')),
        }
        self._crear_contenido()

        try:
            self.bind('<Escape>', lambda e: self._on_cancel())
            self.after(100, lambda: self.entry_nombre.focus_force())
        except Exception:
            pass

    # ---------------- datos ----------------

    def _cargar_combos(self):
        """Categorías, tipos e IVAs válidos desde la BD."""
        self._categorias = []
        self._tipos = []
        self._ivas = []
        try:
            from kool_tpv.modulos.almacen.categoria_repository import CategoriaRepository
            from kool_tpv.modulos.almacen.tipo_repository import TipoRepository
            from kool_tpv.modulos.almacen.producto_repository import ProductoRepository

            cats = CategoriaRepository(self.db).get_all()
            self._categorias = [(c['id'], c['nombre']) for c in cats or []]
            tipos = TipoRepository(self.db).get_all()
            self._tipos = [(t['id'], t['nombre']) for t in tipos or []]

            ivas = ProductoRepository(self.db).get_tipos_iva()
            self._ivas = sorted({int(v) for v in (ivas or [])} | {0, 4, 10, 21})
        except Exception:
            logger.exception('Error cargando combos en alta rápida de producto')

    # ---------------- UI ----------------

    def _crear_contenido(self):
        message_font = self._get_font('message')
        input_font = self._get_font('input')
        tipo_config = self.dialogs_colors.get(self.tipo, {})
        label_color = tipo_config.get('message_text', self.fallbacks['colors']['message_text'])

        main_frame = ctk.CTkFrame(self, fg_color='transparent')
        main_frame.pack(fill='both', expand=True)
        content_frame = self._crear_barra_titulo(main_frame, 'CREAR PRODUCTO NUEVO')

        wrapper = ctk.CTkFrame(content_frame, fg_color='transparent')
        wrapper.pack(fill='both', expand=True, padx=20, pady=12)

        def fila(texto):
            row = ctk.CTkFrame(wrapper, fg_color='transparent')
            row.pack(fill='x', pady=4)
            ctk.CTkLabel(row, text=texto, font=message_font,
                         text_color=label_color, width=110, anchor='e').pack(side='left')
            return row

        # EAN (solo lectura)
        row = fila('EAN:')
        self.entry_ean = ctk.CTkEntry(row, font=input_font, width=220, **self._entry_kw)
        self.entry_ean.pack(side='left', padx=6)
        if self._ean:
            self.entry_ean.insert(0, self._ean)
            self.entry_ean.configure(state='readonly')

        # Nombre
        row = fila('NOMBRE:')
        self.entry_nombre = ctk.CTkEntry(row, font=input_font, width=380,
                                       placeholder_text='Nombre del producto', **self._entry_kw)
        self.entry_nombre.pack(side='left', padx=6)

        # Coste + PVP
        row = fila('COSTE / PVP:')
        self.entry_coste = ctk.CTkEntry(row, font=input_font, width=90,
                                      placeholder_text='Coste', **self._entry_kw)
        self.entry_coste.pack(side='left', padx=6)
        self.entry_coste.insert(0, f'{self._coste:.2f}' if self._coste else '0.00')
        self.entry_pvp = ctk.CTkEntry(row, font=input_font, width=90,
                                    placeholder_text='PVP', **self._entry_kw)
        self.entry_pvp.pack(side='left', padx=6)
        ctk.CTkLabel(row, text='€', font=message_font, text_color=label_color).pack(side='left')

        # IVA
        row = fila('% IVA:')
        self.combo_iva = SearchableCombo(
            row, options=[(v, str(v)) for v in self._ivas],
            placeholder='IVA', width=110, module_name=self.module_name,
            fg_color='transparent')
        self.combo_iva.pack(side='left', padx=6)

        # Categoría
        row = fila('CATEGORÍA:')
        self.combo_categoria = SearchableCombo(
            row, options=self._categorias,
            placeholder='Buscar categoría', width=260, module_name=self.module_name,
            fg_color='transparent')
        self.combo_categoria.pack(side='left', padx=6)

        # Tipo
        row = fila('TIPO:')
        self.combo_tipo = SearchableCombo(
            row, options=self._tipos,
            placeholder='Buscar tipo', width=260, module_name=self.module_name,
            fg_color='transparent')
        self.combo_tipo.pack(side='left', padx=6)

        # Error inline
        self.lbl_error = ctk.CTkLabel(wrapper, text='', font=message_font,
                                    text_color=tipo_config.get('border', '#C0392B'))
        self.lbl_error.pack(pady=(4, 0))

        self.btn = self._crear_botones(content_frame, btn_text='CREAR', confirm=True)

    def _mostrar_error(self, texto):
        try:
            self.lbl_error.configure(text=texto)
        except Exception:
            pass

    # ---------------- acciones ----------------

    def _on_accept(self):
        nombre = self.entry_nombre.get().strip()
        if not nombre:
            self._mostrar_error('EL NOMBRE ES OBLIGATORIO')
            return

        categoria_id = self.combo_categoria.get_id()
        tipo_id = self.combo_tipo.get_id()
        if not categoria_id or not tipo_id:
            self._mostrar_error('CATEGORÍA Y TIPO SON OBLIGATORIOS')
            return

        try:
            coste = float(self.entry_coste.get().replace(',', '.') or 0)
            pvp = float(self.entry_pvp.get().replace(',', '.') or 0)
        except ValueError:
            self._mostrar_error('COSTE O PVP NO VÁLIDOS')
            return

        tipo_iva = self.combo_iva.get_id()
        if tipo_iva is None:
            tipo_iva = 21

        cat_nombre = self.combo_categoria.get().strip()
        tipo_nombre = self.combo_tipo.get().strip()

        try:
            producto_id = ProductoRapidoService(self.db).crear(
                nombre=nombre,
                ean=self.entry_ean.get().strip(),
                coste=coste,
                tipo_iva=tipo_iva,
                pvp=pvp,
                categoria_id=categoria_id,
                tipo_id=tipo_id,
                proveedor_id=self._proveedor_id,
                categoria_nombre=cat_nombre,
                tipo_nombre=tipo_nombre,
            )
        except Exception as e:
            logger.exception('Error creando producto rápido')
            self._mostrar_error(f'ERROR AL CREAR: {e}')
            return

        self.result = {
            'id': producto_id,
            'nombre': nombre,
            'ean': self.entry_ean.get().strip(),
            'coste': coste,
            'tipo_iva': tipo_iva,
            'pvp': pvp,
            'sku': self.entry_ean.get().strip(),
        }
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()

    def _on_cancel(self):
        self.result = None
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()
