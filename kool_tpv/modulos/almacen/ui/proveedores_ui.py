"""UI de Proveedores - estética Matrix, grid 8 columnas."""
from typing import Optional
import logging
import webbrowser
import tkinter as tk
import customtkinter as ctk

from kool_tpv.base_datos.proveedor_service import ProveedorService
from kool_tpv.utils.utils import COLOR_BG_TERMINAL, COLOR_MATRIX
from kool_tpv.utils.font_loader import get_font
from kool_tpv.utils.config_loader import create_action_button
from kool_tpv.utils.factories.button_factory import ButtonFactory


class ProveedoresUI:
    def __init__(self, parent, db=None, owner=None, module_name: str = 'almacen'):
        self.parent = parent
        self.db = db
        self.owner = owner
        self.module_name = module_name
        from kool_tpv.utils.config_loader import load_colors
        try:
            self.colors = load_colors(module_name)
        except Exception:
            self.colors = {'text': COLOR_MATRIX, 'primary': COLOR_MATRIX, 'secondary': COLOR_MATRIX}
        self.service = ProveedorService(db)
        self.container = ctk.CTkFrame(self.parent, fg_color=self.colors.get('background', COLOR_BG_TERMINAL))

        # defaults for entries/textboxes and buttons palette
        default_entry_kw = {
            'fg_color': self.colors.get('background', COLOR_BG_TERMINAL),
            'text_color': self.colors.get('text', COLOR_MATRIX),
            'border_color': self.colors.get('border', self.colors.get('primary')),
            'height': 32
        }
        self._buttons_cfg = self.colors.get('buttons', {})
        self._primary_btn = self._buttons_cfg.get('primary', {})
        self._secondary_btn = self._buttons_cfg.get('secondary', {})

        # Grid area
        self.grid_frame = ctk.CTkFrame(self.container, fg_color='transparent')
        self.grid_frame.pack(fill='both', expand=True, padx=12, pady=6)

        for c in range(8):
            self.grid_frame.grid_columnconfigure(c, weight=1)

        lbl_font = get_font('label', module=self.module_name)
        entry_kw = default_entry_kw.copy()
        entry_kw.update({'border_width': 2})

        # Fila 0: ID | NOMBRE
        ctk.CTkLabel(self.grid_frame, text='ID:', text_color=self.colors['text'], font=lbl_font).grid(row=0, column=0, sticky='w', padx=6, pady=6)
        e_id_kwargs = default_entry_kw.copy()
        e_id_kwargs.update({'state': 'disabled', 'text_color': self.colors.get('light', '#666666')})
        self.e_id = ctk.CTkEntry(self.grid_frame, placeholder_text='ID', **e_id_kwargs)
        self.e_id.grid(row=0, column=1, sticky='ew', padx=6, pady=6)

        ctk.CTkLabel(self.grid_frame, text='NOMBRE:', text_color=self.colors['text'], font=lbl_font).grid(row=0, column=2, sticky='w', padx=6, pady=6)
        self.e_nombre = ctk.CTkEntry(self.grid_frame, placeholder_text='Nombre del proveedor', **entry_kw)
        self.e_nombre.grid(row=0, column=3, columnspan=5, sticky='ew', padx=6, pady=6)

        # Fila 1: QUE_VENDE (campo entry simple)
        ctk.CTkLabel(self.grid_frame, text='QUÉ VENDE:', text_color=self.colors['text'], font=lbl_font).grid(row=1, column=0, sticky='w', padx=6, pady=6)
        self.e_que_vende = ctk.CTkEntry(self.grid_frame, placeholder_text='Descripción de productos/servicios', **entry_kw)
        self.e_que_vende.grid(row=1, column=1, columnspan=7, sticky='ew', padx=6, pady=6)

        # Fila 2: NIF_CIF | IVA_INTRACOM | FORMA_PAGO
        ctk.CTkLabel(self.grid_frame, text='NIF/CIF:', text_color=self.colors['text'], font=lbl_font).grid(row=2, column=0, sticky='w', padx=6, pady=6)
        self.e_nif = ctk.CTkEntry(self.grid_frame, placeholder_text='NIF/CIF', **entry_kw)
        self.e_nif.grid(row=2, column=1, columnspan=2, sticky='ew', padx=6, pady=6)

        ctk.CTkLabel(self.grid_frame, text='IVA INTRA:', text_color=self.colors['text'], font=lbl_font).grid(row=2, column=3, sticky='w', padx=6, pady=6)
        self.e_iva_intra = ctk.CTkEntry(self.grid_frame, placeholder_text='IVA Intracom', **entry_kw)
        self.e_iva_intra.grid(row=2, column=4, columnspan=1, sticky='ew', padx=6, pady=6)

        ctk.CTkLabel(self.grid_frame, text='FORMA PAGO:', text_color=self.colors['text'], font=lbl_font).grid(row=2, column=5, sticky='w', padx=6, pady=6)
        self.e_forma_pago = ctk.CTkEntry(self.grid_frame, placeholder_text='30 días...', **entry_kw)
        self.e_forma_pago.grid(row=2, column=6, columnspan=2, sticky='ew', padx=6, pady=6)

        # Fila 3: DIR_FISCAL (label)
        ctk.CTkLabel(self.grid_frame, text='DIR. FISCAL:', text_color=self.colors['text'], font=lbl_font).grid(row=3, column=0, sticky='nw', padx=6, pady=6)
        # Fila 3: DIR_ENVIO (label)
        ctk.CTkLabel(self.grid_frame, text='DIR. ENVÍO:', text_color=self.colors['text'], font=lbl_font).grid(row=3, column=4, sticky='nw', padx=6, pady=6)
        # Fila 4: Textboxes de DIR_FISCAL y DIR_ENVIO en misma fila
        # CTkTextbox does not accept duplicate 'height' if present in entry_kw
        txt_kwargs = entry_kw.copy()
        txt_kwargs.pop('height', None)
        self.txt_dir_fiscal = ctk.CTkTextbox(self.grid_frame, height=60, **txt_kwargs)
        self.txt_dir_fiscal.grid(row=4, column=0, columnspan=4, sticky='ew', padx=6, pady=6)

        txt_kwargs2 = entry_kw.copy()
        txt_kwargs2.pop('height', None)
        self.txt_dir_envio = ctk.CTkTextbox(self.grid_frame, height=60, **txt_kwargs2)
        self.txt_dir_envio.grid(row=4, column=4, columnspan=4, sticky='ew', padx=6, pady=6)

        # Fila 5: EMAIL | TELEFONO
        ctk.CTkLabel(self.grid_frame, text='EMAIL:', text_color=self.colors['text'], font=lbl_font).grid(row=5, column=0, sticky='w', padx=6, pady=6)
        self.e_email = ctk.CTkEntry(self.grid_frame, placeholder_text='email@ejemplo.com', **entry_kw)
        self.e_email.grid(row=5, column=1, columnspan=3, sticky='ew', padx=6, pady=6)

        ctk.CTkLabel(self.grid_frame, text='TELÉFONO:', text_color=self.colors['text'], font=lbl_font).grid(row=5, column=4, sticky='w', padx=6, pady=6)
        self.e_telefono = ctk.CTkEntry(self.grid_frame, placeholder_text='Teléfono', **entry_kw)
        self.e_telefono.grid(row=5, column=5, columnspan=3, sticky='ew', padx=6, pady=6)

        # Fila 6: COMERCIAL | TLF_COMERCIAL | EMAIL_COMERCIAL
        ctk.CTkLabel(self.grid_frame, text='COMERCIAL:', text_color=self.colors['text'], font=lbl_font).grid(row=6, column=0, sticky='w', padx=6, pady=6)
        self.e_comercial = ctk.CTkEntry(self.grid_frame, placeholder_text='Nombre', **entry_kw)
        self.e_comercial.grid(row=6, column=1, columnspan=2, sticky='ew', padx=6, pady=6)

        ctk.CTkLabel(self.grid_frame, text='TLF:', text_color=self.colors['text'], font=lbl_font).grid(row=6, column=3, sticky='w', padx=6, pady=6)
        self.e_tlf_comercial = ctk.CTkEntry(self.grid_frame, placeholder_text='Teléfono', **entry_kw)
        self.e_tlf_comercial.grid(row=6, column=4, columnspan=1, sticky='ew', padx=6, pady=6)

        ctk.CTkLabel(self.grid_frame, text='EMAIL:', text_color=self.colors['text'], font=lbl_font).grid(row=6, column=5, sticky='w', padx=6, pady=6)
        self.e_email_comercial = ctk.CTkEntry(self.grid_frame, placeholder_text='email comercial', **entry_kw)
        self.e_email_comercial.grid(row=6, column=6, columnspan=2, sticky='ew', padx=6, pady=6)

        # Fila 7: WEB | BTN_IR
        ctk.CTkLabel(self.grid_frame, text='WEB:', text_color=self.colors['text'], font=lbl_font).grid(row=7, column=0, sticky='w', padx=6, pady=6)
        self.e_web = ctk.CTkEntry(self.grid_frame, placeholder_text='https://...', **entry_kw)
        self.e_web.grid(row=7, column=1, columnspan=6, sticky='ew', padx=6, pady=6)

        self.btn_ir_web = ButtonFactory.create_button(
            parent=self.grid_frame,
            text='IR',
            command=self._abrir_web,
            style_key="mini_action",
            module='almacen',
            palette_key='secondary'
        )
        self.btn_ir_web.grid(row=7, column=7, sticky='ew', padx=6, pady=6)

        # Fila 8: NOTAS | PRODUCCIÓN
        ctk.CTkLabel(self.grid_frame, text='NOTAS:', text_color=self.colors['text'], font=lbl_font).grid(row=8, column=0, sticky='w', padx=6, pady=6)
        self.e_notas = ctk.CTkEntry(self.grid_frame, placeholder_text='Observaciones internas', **entry_kw)
        self.e_notas.grid(row=8, column=1, columnspan=5, sticky='ew', padx=6, pady=6)
        self.chk_produccion = ctk.CTkCheckBox(self.grid_frame, text='PRODUCCIÓN', text_color=self.colors['text'], font=lbl_font)
        self.chk_produccion.grid(row=8, column=6, columnspan=2, sticky='w', padx=6, pady=6)

        # Fila 9: línea separadora entre datos y búsqueda/chips
        separador = ctk.CTkFrame(
            self.grid_frame,
            height=2,
            fg_color=self.colors.get('border', self.colors.get('primary'))
        )
        separador.grid(row=9, column=0, columnspan=8, sticky='ew', padx=6, pady=(4, 8))

        # Fila 10: buscador de proveedores
        ctk.CTkLabel(self.grid_frame, text='BUSCAR:', text_color=self.colors.get('accent', self.colors['text']), font=lbl_font).grid(row=10, column=0, sticky='w', padx=6, pady=6)
        from kool_tpv.utils.widgets.searchable_combo import SearchableCombo
        self.cb_buscar = SearchableCombo(self.grid_frame, placeholder='Buscar proveedor', width=260)
        self.cb_buscar.grid(row=10, column=1, columnspan=7, sticky='w', padx=6, pady=6)
        self.cb_buscar.entry.bind('<<SearchableComboSelected>>', self._on_buscar_seleccion)

        # Fila 11: Chips area
        self.grid_frame.grid_rowconfigure(11, weight=1)
        self.chips_frame = ctk.CTkScrollableFrame(self.grid_frame, fg_color=self.colors.get('background', COLOR_BG_TERMINAL))
        self.chips_frame.grid(row=11, column=0, columnspan=8, sticky='nsew', padx=6, pady=6)

        # Footer buttons (desde config)
        self.footer = ctk.CTkFrame(self.container, fg_color='transparent')
        self.footer.pack(side='bottom', fill='x', padx=12, pady=12)

        self.btn_nuevo = create_action_button(self.footer, 'nuevo_limpiar', self.clear, module='almacen', palette_key='secondary')
        self.btn_nuevo.pack(side='left', padx=8)

        self.btn_guardar = create_action_button(self.footer, 'guardar', self.save, module='almacen', palette_key='primary')
        self.btn_guardar.pack(side='left', padx=8)

        self.btn_eliminar = create_action_button(self.footer, 'eliminar', self.delete, module='almacen', palette_key='accent')
        self.btn_eliminar.pack(side='left', padx=8)

        self.btn_albaranes = create_action_button(self.footer, 'consultar_albaranes', self._mostrar_albaranes, module='almacen', palette_key='secondary')
        self.btn_albaranes.pack(side='left', padx=8)

        self.btn_mapeo = create_action_button(self.footer, 'configurar_mapeos', self._editar_mapeo_csv, module='almacen', palette_key='primary')
        self.btn_mapeo.pack(side='left', padx=8)

        # Load proveedores
        self.selected_chip = None
        self._load_proveedores()

    def get_widget(self):
        return self.container

    def cargar_proveedor(self, proveedor_id):
        """Cargar proveedor por ID en el formulario.

        Args:
            proveedor_id: ID del proveedor a cargar

        Returns:
            bool: True si se cargó correctamente, False si no existe
        """
        try:
            # Obtener proveedor desde BD
            prov = self.service.get_proveedor(proveedor_id)

            if not prov:
                logging.warning(f'Proveedor {proveedor_id} no encontrado')
                return False

            # Cargar en formulario
            self._load_proveedor_into_form(prov)

            # Seleccionar chip correspondiente
            try:
                for child in list(self.chips_frame.winfo_children()):
                    if hasattr(child, '_prov_data') and child._prov_data.get('id') == proveedor_id:
                        self._select_chip(child)
                        break
            except Exception:
                logging.exception('Error seleccionando chip en cargar_proveedor')

            logging.info(f'Proveedor {proveedor_id} cargado correctamente')
            return True

        except Exception:
            logging.exception(f'Error cargando proveedor {proveedor_id}')
            return False

    def _load_proveedores(self):
        try:
            logging.debug('ProveedoresUI: limpiando chips existentes')
            for w in list(self.chips_frame.winfo_children()):
                try:
                    w.destroy()
                except Exception:
                    pass
            provs = self.service.get_all_proveedores()
            logging.info(f'ProveedoresUI: obtenidos {len(provs or [])} proveedores')

            # Opciones del buscador
            try:
                self.cb_buscar.set_options([(p.get('id'), p.get('nombre') or '') for p in provs or []])
            except Exception:
                pass

            if not provs:
                # show helpful placeholder so user sees empty state
                try:
                    ctk.CTkLabel(self.chips_frame, text='No hay proveedores', text_color=self.colors.get('text'), fg_color='transparent').grid(row=0, column=0, padx=6, pady=6)
                except Exception:
                    pass
                return

            for c in range(8):
                self.chips_frame.grid_columnconfigure(c, weight=1)
            for i, p in enumerate(provs):
                row = i // 8
                col = i % 8
                name = p.get('nombre') or ''
                btn = ButtonFactory.create_button(
                    parent=self.chips_frame,
                    text=name,
                    command=None,
                    style_key="chip_default"
                )
                btn.grid(row=row, column=col, padx=5, pady=5, sticky='nsew')
                btn.bind('<Button-1>', lambda e, btn=btn, prov=p: self._on_chip_click(btn, prov))
                setattr(btn, '_prov_data', p)
        except Exception:
            logging.exception('Error cargando chips de proveedores')

    def _select_chip(self, btn):
        try:
            # Comprobar si el chip anterior todavía existe antes de aplicarle estilo
            if self.selected_chip is not None and self.selected_chip.winfo_exists():
                ButtonFactory.apply_style(self.selected_chip, "chip_default")

            # Comprobar si el nuevo botón existe
            if btn is not None and btn.winfo_exists():
                self.selected_chip = btn
                ButtonFactory.apply_style(btn, "chip_selected")
            else:
                self.selected_chip = None

        except Exception:
            logging.exception("Error aplicando estilos de selección de chip")

    def _on_chip_click(self, btn, prov):
        """Un clic en un chip: seleccionarlo y cargar el proveedor."""
        try:
            self._select_chip(btn)
            self._load_proveedor_into_form(prov)
        except Exception:
            logging.exception('Error en clic de chip proveedor')

    def _on_buscar_seleccion(self, event=None):
        """Al elegir un proveedor en el buscador: cargarlo y seleccionar su chip."""
        try:
            prov_id = self.cb_buscar.get_id()
            if prov_id:
                self.cargar_proveedor(prov_id)
        except Exception:
            logging.exception('Error seleccionando proveedor en buscador')

    def _load_proveedor_into_form(self, prov: dict):
        try:
            self.e_id.configure(state='normal')
            self.e_id.delete(0, 'end')
            self.e_id.insert(0, str(prov.get('id') or ''))
            self.e_id.configure(state='disabled')

            self.e_nombre.delete(0, 'end')
            self.e_nombre.insert(0, prov.get('nombre') or '')

            self.e_que_vende.delete(0, 'end')
            self.e_que_vende.insert(0, prov.get('que_vende') or '')

            self.e_nif.delete(0, 'end')
            self.e_nif.insert(0, prov.get('nif_cif') or '')

            self.e_iva_intra.delete(0, 'end')
            self.e_iva_intra.insert(0, prov.get('iva_intracom') or '')

            self.e_forma_pago.delete(0, 'end')
            self.e_forma_pago.insert(0, prov.get('forma_pago') or '')

            self.txt_dir_fiscal.delete('1.0', 'end')
            self.txt_dir_fiscal.insert('1.0', prov.get('dir_fiscal') or '')

            self.txt_dir_envio.delete('1.0', 'end')
            self.txt_dir_envio.insert('1.0', prov.get('dir_envio') or '')

            self.e_email.delete(0, 'end')
            self.e_email.insert(0, prov.get('email') or '')

            self.e_telefono.delete(0, 'end')
            self.e_telefono.insert(0, prov.get('telefono') or '')

            self.e_comercial.delete(0, 'end')
            self.e_comercial.insert(0, prov.get('persona_comercial') or '')

            self.e_tlf_comercial.delete(0, 'end')
            self.e_tlf_comercial.insert(0, prov.get('telefono_comercial') or '')

            self.e_email_comercial.delete(0, 'end')
            self.e_email_comercial.insert(0, prov.get('email_comercial') or '')

            self.e_web.delete(0, 'end')
            self.e_web.insert(0, prov.get('web') or '')

            self.e_notas.delete(0, 'end')
            self.e_notas.insert(0, prov.get('notas') or '')

            self.chk_produccion.select() if prov.get('es_produccion') else self.chk_produccion.deselect()

            self.btn_guardar.configure(text='ACTUALIZAR')
        except Exception:
            logging.exception('Error cargando proveedor en formulario')

    def clear(self):
        try:
            self.e_id.configure(state='normal')
            self.e_id.delete(0, 'end')
            self.e_id.configure(state='disabled')

            self.e_nombre.delete(0, 'end')
            self.e_que_vende.delete(0, 'end')
            self.e_nif.delete(0, 'end')
            self.e_iva_intra.delete(0, 'end')
            self.e_forma_pago.delete(0, 'end')
            self.txt_dir_fiscal.delete('1.0', 'end')
            self.txt_dir_envio.delete('1.0', 'end')
            self.e_email.delete(0, 'end')
            self.e_telefono.delete(0, 'end')
            self.e_comercial.delete(0, 'end')
            self.e_tlf_comercial.delete(0, 'end')
            self.e_email_comercial.delete(0, 'end')
            self.e_web.delete(0, 'end')
            self.e_notas.delete(0, 'end')
            self.chk_produccion.deselect()

            self.btn_guardar.configure(text='GUARDAR')
        except Exception:
            logging.exception('Error limpiando formulario proveedores')

    def save(self):
        from kool_tpv.utils.widgets.notificaciones import show_success, show_warning, show_error
        try:
            nombre = self.e_nombre.get().strip()
            if not nombre:
                show_warning(self.container, 'EL NOMBRE ES OBLIGATORIO')
                return

            id_text0 = self.e_id.get().strip()
            try:
                excluir_id = int(id_text0) if id_text0 else None
            except ValueError:
                excluir_id = None

            similares = self.service.buscar_similares(nombre, excluir_id=excluir_id)
            if similares and similares[0]['nivel'] == 'igual':
                show_error(self.container, 'YA EXISTE UN PROVEEDOR CON ESE NOMBRE')
                return
            if similares:
                from kool_tpv.utils.dialogs.helpers import show_warning as dlg_warning
                nombres = ', '.join(s['nombre'] for s in similares[:3])
                confirmado = dlg_warning(
                    self.container,
                    'PROVEEDOR PARECIDO',
                    f'Ya existen proveedores parecidos: {nombres}.\n¿Guardar de todos modos?',
                    confirm=True
                )
                if not confirmado:
                    return

            data = {
                'nombre': nombre,
                'que_vende': self.e_que_vende.get().strip(),
                'nif_cif': self.e_nif.get().strip(),
                'iva_intracom': self.e_iva_intra.get().strip(),
                'dir_fiscal': self.txt_dir_fiscal.get('1.0', 'end-1c').strip(),
                'dir_envio': self.txt_dir_envio.get('1.0', 'end-1c').strip(),
                'email': self.e_email.get().strip(),
                'telefono': self.e_telefono.get().strip(),
                'forma_pago': self.e_forma_pago.get().strip(),
                'persona_comercial': self.e_comercial.get().strip(),
                'telefono_comercial': self.e_tlf_comercial.get().strip(),
                'email_comercial': self.e_email_comercial.get().strip(),
                'web': self.e_web.get().strip(),
                'notas': self.e_notas.get().strip(),
                'es_produccion': 1 if self.chk_produccion.get() else 0
            }

            id_val = None
            try:
                id_text = self.e_id.get()
                id_val = int(id_text) if id_text else None
            except Exception:
                id_val = None

            if id_val:
                ok = self.service.update_proveedor(id_val, **data)
                proveedor_id = id_val if ok else None
            else:
                proveedor_id = self.service.crear_proveedor(**data)
                ok = proveedor_id is not None

            if ok:
                if id_val:
                    show_success(self.container, 'PROVEEDOR ACTUALIZADO')
                else:
                    show_success(self.container, 'PROVEEDOR GUARDADO')
                self._load_proveedores()
                # Dejar el proveedor guardado cargado y seleccionado
                self.cargar_proveedor(proveedor_id)
            else:
                show_error(self.container, 'ERROR AL GUARDAR EL PROVEEDOR')
        except Exception:
            logging.exception('Error guardando proveedor')
            show_error(self.container, 'ERROR AL GUARDAR EL PROVEEDOR')

    def delete(self):
        from kool_tpv.utils.widgets.notificaciones import show_success, show_warning, show_error
        from kool_tpv.utils.dialogs.helpers import show_warning as dlg_warning
        try:
            id_text = self.e_id.get()
            id_val = int(id_text) if id_text else None
            if not id_val:
                show_warning(self.container, 'SELECCIONA UN PROVEEDOR PARA ELIMINAR')
                return

            nombre = self.e_nombre.get().strip() or 'este proveedor'

            # No permitir borrar si tiene productos o albaranes asociados
            asoc = self.service.contar_asociaciones(id_val)
            partes = []
            if asoc['productos']:
                partes.append(f"{asoc['productos']} productos")
            if asoc['albaranes']:
                partes.append(f"{asoc['albaranes']} albaranes")
            if partes:
                dlg_warning(
                    self.container,
                    'NO SE PUEDE ELIMINAR',
                    f'El proveedor "{nombre}" tiene {" y ".join(partes)} asociados.\n'
                    'Elimínalo solo si no tiene nada vinculado.'
                )
                return

            confirmado = dlg_warning(
                self.container,
                'ELIMINAR PROVEEDOR',
                f'¿Eliminar el proveedor "{nombre}"?\nEsta acción no se puede deshacer.',
                confirm=True
            )
            if not confirmado:
                return

            ok = self.service.delete_proveedor(id_val)
            if ok:
                show_success(self.container, 'PROVEEDOR ELIMINADO')
                self.clear()
                self._load_proveedores()
            else:
                show_error(self.container, 'ERROR AL ELIMINAR EL PROVEEDOR')
        except Exception:
            logging.exception('Error eliminando proveedor')
            show_error(self.container, 'ERROR AL ELIMINAR EL PROVEEDOR')

    def _abrir_web(self):
        try:
            url = self.e_web.get().strip()
            if url:
                if not url.startswith('http'):
                    url = 'https://' + url
                webbrowser.open(url)
        except Exception:
            logging.exception('Error abriendo web proveedor')

    def _mostrar_albaranes(self):
        """Abrir consulta de albaranes filtrada por el proveedor cargado."""
        from kool_tpv.utils.widgets.notificaciones import show_warning, show_error
        try:
            id_text = self.e_id.get().strip()
            if not id_text:
                show_warning(self.container, 'SELECCIONA UN PROVEEDOR PRIMERO')
                return

            try:
                prov_id = int(id_text)
            except ValueError:
                logging.error('ID proveedor no válido en _mostrar_albaranes')
                return

            nombre_prov = self.e_nombre.get().strip() or ''

            if getattr(self, 'owner', None) and hasattr(self.owner, 'show_consultar'):
                try:
                    self.owner.show_consultar(proveedor_id=prov_id, proveedor_nombre=nombre_prov)
                except Exception:
                    logging.exception(f'Error llamando owner.show_consultar para {prov_id}')
                    show_error(self.container, 'NO SE PUEDE ABRIR LA CONSULTA DE ALBARANES')
            else:
                logging.warning('ProveedoresUI: owner no disponible para show_consultar')
                show_error(self.container, 'NO SE PUEDE ABRIR LA CONSULTA DE ALBARANES')
        except Exception:
            logging.exception('Error en _mostrar_albaranes')

    def _editar_mapeo_csv(self):
        """Abrir editor de mapeo CSV delegando al owner."""
        try:
            # Obtener ID del proveedor actual
            id_text = self.e_id.get().strip()
            if not id_text:
                from kool_tpv.utils.widgets.notificaciones import show_warning
                show_warning(self.container, 'Selecciona un proveedor antes de configurar el mapeo CSV')
                return

            try:
                prov_id = int(id_text)
            except ValueError:
                logging.error('ID proveedor no válido en _editar_mapeo_csv')
                return

            # Obtener nombre del proveedor
            nombre_prov = self.e_nombre.get().strip() or 'Proveedor'

            # Delegar a owner (AlmacenView)
            if getattr(self, 'owner', None) and hasattr(self.owner, 'show_configurar_mapeos'):
                try:
                    self.owner.show_configurar_mapeos(prov_id, nombre_prov)
                except Exception:
                    logging.exception(f'Error llamando owner.show_configurar_mapeos para {prov_id}')
                    from kool_tpv.utils.widgets.notificaciones import ToastWidget
                    ToastWidget.show(self.container, 'NO SE PUEDE ABRIR CONFIGURADOR DE MAPEOS', tipo='error')
            else:
                logging.warning('ProveedoresUI: owner no disponible para show_configurar_mapeos')
                from kool_tpv.utils.widgets.notificaciones import ToastWidget
                ToastWidget.show(self.container, 'NO SE PUEDE ABRIR CONFIGURADOR DE MAPEOS', tipo='error')

        except Exception:
            logging.exception('Error en _editar_mapeo_csv')

    
