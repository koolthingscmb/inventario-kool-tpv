from customtkinter import CTkFrame, CTkLabel, CTkButton
import logging
from datetime import datetime
from kool_tpv.utils.widgets.notificaciones import ToastWidget

logger = logging.getLogger(__name__)


class TicketsSubView(CTkFrame):

    def __init__(self, parent, db, view=None, pending_only: bool = False):
        super().__init__(parent)

        self.db = db
        self.view = view

        # In-memory cache for generated tickets (ticket_id -> content)
        self._ticket_cache = {}

        # Header (top, spans both columns)
        self.header_frame = CTkFrame(self)
        self.header_frame.grid(row=0, column=0, columnspan=2, sticky='ew', padx=20, pady=10)

        from kool_tpv.utils.factories.button_factory import ButtonFactory

        self.btn_imprimir = ButtonFactory.create_button(
            parent=self.header_frame,
            text="IMPRIMIR",
            style_key="mini_outline_clientes",
            command=self._on_imprimir
        )

        from customtkinter import CTkEntry

        # Date pickers for filtering range (desde / hasta)
        try:
            from kool_tpv.utils.widgets.date_picker_entry import DatePickerEntry
            self.date_from = DatePickerEntry(self.header_frame, module_name='tickets', width=90, allow_future=False, default_mode='first_day_of_month', command=lambda d=None: self._on_date_change())
            self.date_from.pack(side="left", padx=(0, 4))
            # small separator label
            try:
                from customtkinter import CTkLabel
                self._date_range_label = CTkLabel(self.header_frame, text='a')
                self._date_range_label.pack(side='left')
            except Exception:
                self._date_range_label = None
            self.date_to = DatePickerEntry(self.header_frame, module_name='tickets', width=90, allow_future=False, default_mode='today', command=lambda d=None: self._on_date_change())
            self.date_to.pack(side="left", padx=(4, 6))
            # Botón 'CIERRE Z' (antes botón X)
            try:
                from kool_tpv.utils.factories.button_factory import ButtonFactory
                self.btn_x = ButtonFactory.create_button(
                    parent=self.header_frame,
                    text="CIERRE Z",
                    command=lambda: self._on_x_clicked(),
                    width=100,
                    style_key="mini_action"
                )
                self.btn_x.pack(side='left', padx=6)
            except Exception:
                try:
                    from customtkinter import CTkButton
                    self.btn_x = CTkButton(self.header_frame, text='CIERRE Z', command=lambda: self._on_x_clicked(), width=100)
                    self.btn_x.pack(side='left', padx=6)
                except Exception:
                    self.btn_x = None
        except Exception:
            self.date_from = None
            self.date_to = None

        self.search_entry = CTkEntry(
            self.header_frame,
            placeholder_text="Introduce cliente o producto para filtrar tickets",
            width=350,
        )
        self.search_entry.pack(side="left", padx=10)

        self.btn_imprimir.pack(side="right", padx=10)

        

        # --- Barra de navegación por cierre ---
        self._cierre_actual_id = None  # None = pendientes (sin cierre)
        self._lista_cierres = []      # cache de cierres ordenados DESC

        self.nav_frame = CTkFrame(self)
        self.nav_frame.grid(row=1, column=0, columnspan=2, sticky='ew', padx=20, pady=(0, 4))

        from kool_tpv.utils.factories.button_factory import ButtonFactory

        self.btn_fecha_prev = ButtonFactory.create_button(
            parent=self.nav_frame,
            text="\u2190",
            command=self._on_cierre_anterior,
            width=40,
            style_key="mini_action"
        )
        self.btn_fecha_prev.pack(side='left', padx=(0, 2))

        self.btn_fecha_next = ButtonFactory.create_button(
            parent=self.nav_frame,
            text="\u2192",
            command=self._on_cierre_siguiente,
            width=40,
            style_key="mini_action"
        )
        self.btn_fecha_next.pack(side='left', padx=(2, 10))

        self.lbl_fecha = CTkLabel(self.nav_frame, text="")
        self.lbl_fecha.pack(side='left', padx=4, fill='x', expand=True)

        # Botón de ticket regalo: reimprime la venta sin precios, con
        # código de barras y fecha límite de cambio. Va en la barra de
        # navegación porque la cabecera de filtros se queda sin espacio
        # en ventanas estrechas (el botón quedaba con ancho cero).
        self._icono_regalo = None
        try:
            from customtkinter import CTkImage
            from PIL import Image
            from kool_tpv.paths import ASSETS_DIR
            icon_path = ASSETS_DIR / 'iconos' / 'icono_regalo.png'
            if icon_path.exists():
                pil_icon = Image.open(icon_path)
                self._icono_regalo = CTkImage(
                    light_image=pil_icon, dark_image=pil_icon, size=(18, 18))
        except Exception:
            self._icono_regalo = None

        self.btn_regalo = ButtonFactory.create_button(
            parent=self.nav_frame,
            text="REGALO",
            style_key="mini_outline_clientes",
            command=self._on_ticket_regalo,
            image=self._icono_regalo
        )
        self.btn_regalo.pack(side='right', padx=6)

        # Content area: left = list, right = ticket display
        self.list_frame = CTkFrame(self)
        self.list_frame.grid(row=2, column=0, sticky='nsew', padx=(20, 6), pady=(4, 10))

        # We don't instantiate a local TicketDisplay here; the controller
        # provides a global overlayvisor so the NavList can use the full width.
        try:
            self.grid_columnconfigure(0, weight=1)
            self.grid_rowconfigure(2, weight=1)
        except Exception:
            pass

        # Repo
        try:
            from kool_tpv.modulos.ticket.ticket_repository import TicketRepository
            self.repo = TicketRepository(self.db)
        except Exception:
            self.repo = None

        # CierreService para obtener último cierre
        try:
            from kool_tpv.base_datos.cierre_service import CierreService
            self.cierre_service = CierreService(self.db)
        except Exception:
            self.cierre_service = None

        # Mode: if pending_only, list only tickets with cierre_id IS NULL
        self.pending_only = bool(pending_only)

        # Keyboard manager
        root = self.winfo_toplevel()
        from kool_tpv.utils.keyboard_manager import KeyboardManager

        if not hasattr(root, "keyboard_manager") or root.keyboard_manager is None:
            root.keyboard_manager = KeyboardManager(root)

        self.keyboard_manager = root.keyboard_manager

        # NOTE: Power handler registration removed from __init__
        # TpvView already handles power button for subviews via pop_subview()
        # No need for individual subviews to register their own handlers

        columns = [
            ("id", 80, "ID"),
            ("created_at", 180, "Día / Hora"),
            ("total", 120, "Total"),
            ("cierre_id", 80, "Cierre ID"),
            ("cajero", 140, "Cajero"),
            ("cliente", 180, "Cliente"),
            ("forma_pago", 120, "Forma Pago"),
        ]

        from kool_tpv.utils.widgets.searchable_paginated_navlist import SearchablePaginatedNavList
        # layout config (optional) - allows overriding columns via config key 'tickets_columns'
        try:
            from kool_tpv.utils.config_loader import load_layout_config
            layout_config = load_layout_config()
        except Exception:
            layout_config = None

        # If a layout config provides tickets_columns, use it (format: list of (field, width, label))
        try:
            if layout_config and isinstance(layout_config, dict):
                cfg = layout_config.get('tickets_columns')
                if cfg and isinstance(cfg, (list, tuple)):
                    columns = cfg
        except Exception:
            pass

        self.search_list = SearchablePaginatedNavList(
            parent=self.list_frame,
            columns=columns,
            search_function=self._buscar_tickets,
            map_function=self._map_ticket,
            module_name="tpv",
            page_limit=50,
            on_double_click=None,
            keyboard_manager=self.keyboard_manager,
            layout_config=layout_config,
        )

        try:
            if getattr(self, 'keyboard_manager', None) and getattr(self.search_list, 'nav_list', None):
                self.keyboard_manager.set_active_list(self.search_list.nav_list)
        except Exception:
            pass

        self.search_list.pack(fill="both", expand=True)

        # Connect NavList selection to visor handler
        try:
            nav = getattr(self.search_list, 'nav_list', None)
            if nav is not None:
                nav.on_select_callback = self._on_nav_select
        except Exception:
            logger.exception('Error conectando on_select del nav_list')

        # Bind search entry to widget (on Enter only)
        self.search_entry.bind(
            "<Return>",
            lambda e: self.search_list.search(self.search_entry.get())
        )
        self.search_entry.bind(
            "<KP_Enter>",
            lambda e: self.search_list.search(self.search_entry.get())
        )

        # Carga inicial: tickets pendientes o último cierre si no hay
        self._cargar_vista_actual()

    def _cargar_lista_cierres(self):
        """Cargar/refresh la cache de cierres ordenados cronológicamente DESC."""
        try:
            if self.cierre_service:
                self._lista_cierres = self.cierre_service.listar_cierres(limit=1000)
            else:
                self._lista_cierres = []
        except Exception:
            logger.exception('Error cargando lista de cierres')
            self._lista_cierres = []

    def _cargar_vista_actual(self):
        """Cargar tickets según _cierre_actual_id en la nav_list.

        Si _cierre_actual_id es None: tickets pendientes (cierre_id IS NULL).
        Si tiene valor: tickets de ese cierre.
        """
        try:
            rows = []
            if self._cierre_actual_id is None:
                if self.repo:
                    rows = self.repo.listar_tickets_pendientes('')
            else:
                if self.repo:
                    rows = self.repo.listar_tickets_por_cierre(self._cierre_actual_id)

            # Mapear y cargar en nav_list
            mapped = []
            for itm in (rows or []):
                try:
                    mapped.append(self._map_ticket(itm))
                except Exception:
                    logger.exception('Error mapeando ticket en _cargar_vista_actual')

            try:
                self.search_list.nav_list.set_items(mapped)
            except Exception:
                logger.exception('Error seteando items en nav_list')

            self._actualizar_label()
        except Exception:
            logger.exception('Error en _cargar_vista_actual')

    def _actualizar_label(self):
        """Actualizar el label de la barra de navegación."""
        try:
            if self._cierre_actual_id is None:
                self.lbl_fecha.configure(text="Tickets pendientes (sin cierre)")
            else:
                # Buscar datos del cierre actual en la cache
                cierre_data = None
                for c in self._lista_cierres:
                    if c.get('id') == self._cierre_actual_id:
                        cierre_data = c
                        break
                if cierre_data:
                    fecha_hora = cierre_data.get('fecha_hora', '')
                    self.lbl_fecha.configure(text=f"Tickets del cierre #{self._cierre_actual_id}  ({fecha_hora})")
                else:
                    self.lbl_fecha.configure(text=f"Tickets del cierre #{self._cierre_actual_id}")
        except Exception:
            logger.exception('Error actualizando label')

    def _on_cierre_anterior(self):
        """Navegar al cierre anterior cronológicamente.

        Si estamos en pendientes (None) → ir al último cierre.
        Si estamos en un cierre → ir al cierre anterior.
        """
        try:
            if not self._lista_cierres:
                self._cargar_lista_cierres()

            if not self._lista_cierres:
                return

            if self._cierre_actual_id is None:
                # Estamos en pendientes → ir al último cierre (índice 0, DESC)
                self._cierre_actual_id = self._lista_cierres[0].get('id')
            else:
                # Buscar índice actual y ir al siguiente en orden DESC
                idx = None
                for i, c in enumerate(self._lista_cierres):
                    if c.get('id') == self._cierre_actual_id:
                        idx = i
                        break
                if idx is not None and idx + 1 < len(self._lista_cierres):
                    self._cierre_actual_id = self._lista_cierres[idx + 1].get('id')
                else:
                    # No hay más cierres anteriores
                    return

            self._cargar_vista_actual()
        except Exception:
            logger.exception('Error en _on_cierre_anterior')

    def _on_cierre_siguiente(self):
        """Navegar al cierre siguiente cronológicamente.

        Si estamos en un cierre → ir al siguiente (más reciente).
        Si es el último cierre → ir a pendientes (None).
        """
        try:
            if not self._lista_cierres:
                self._cargar_lista_cierres()

            if not self._lista_cierres:
                return

            if self._cierre_actual_id is None:
                # Ya estamos en pendientes, no hay más adelante
                return

            # Buscar índice actual y ir al anterior en orden DESC (más reciente)
            idx = None
            for i, c in enumerate(self._lista_cierres):
                if c.get('id') == self._cierre_actual_id:
                    idx = i
                    break

            if idx is not None and idx > 0:
                self._cierre_actual_id = self._lista_cierres[idx - 1].get('id')
            elif idx == 0:
                # Es el cierre más reciente → ir a pendientes
                self._cierre_actual_id = None
            else:
                return

            self._cargar_vista_actual()
        except Exception:
            logger.exception('Error en _on_cierre_siguiente')

    def _filtrar_por_fechas(self, rows):
        """Filtrar rows por rango de fechas de los DatePickerEntry.

        Cada row puede ser dict (con 'created_at') o tupla (índice 2).
        Devuelve las rows que caen dentro del rango [date_from, date_to].
        """
        date_from = None
        date_to = None
        try:
            if getattr(self, 'date_from', None):
                date_from = self.date_from.get() or None
        except Exception:
            date_from = None
        try:
            if getattr(self, 'date_to', None):
                date_to = self.date_to.get() or None
        except Exception:
            date_to = None

        if not (date_from or date_to) or not rows:
            return rows

        filtered = []
        for r in rows:
            try:
                created = r.get('created_at') if isinstance(r, dict) else (r[2] if len(r) > 2 else None)
                if not created:
                    continue
                created_date = str(created).split(' ')[0]
                if date_from and created_date < date_from:
                    continue
                if date_to and created_date > date_to:
                    continue
                filtered.append(r)
            except Exception:
                filtered.append(r)
        return filtered

    def _buscar_tickets(self, texto):
        try:
            if not self.repo:
                return []
            # obtener lista base desde repo
            if self.pending_only:
                rows = self.repo.listar_tickets_pendientes(texto or '')
            else:
                rows = self.repo.listar_tickets(texto or '')

            return self._filtrar_por_fechas(rows)
        except Exception:
            logger.exception('Error buscando tickets')
            return []

    def _on_date_change(self):
        try:
            # trigger navlist refresh
            try:
                self.search_list._on_search()
            except Exception:
                # fallback: set search text to re-trigger
                try:
                    self.search_list.search(self.search_entry.get())
                except Exception:
                    pass
        except Exception:
            logger.exception('Error en _on_date_change')

    def _map_ticket(self, detalle):
        try:
            # Formatear fecha
            created = detalle.get('created_at')
            created_str = created
            try:
                from kool_tpv.utils.time_utils import utc_str_to_local_str
                if created:
                    created_str = utc_str_to_local_str(created, out_fmt='%d/%m/%Y %H:%M')
            except Exception:
                try:
                    if isinstance(created, datetime):
                        created_str = created.strftime('%d/%m/%Y %H:%M')
                except Exception:
                    created_str = str(created)

            total = detalle.get('total')
            try:
                # total is a Decimal (read_from_db). Format to 2 decimals
                total_str = f"{total:.2f}"
            except Exception:
                total_str = str(total)

            return {
                'ticket_id': detalle.get('id'),
                'id': detalle.get('id'),
                'num_ticket': detalle.get('num_ticket'),
                'created_at': created_str,
                'total': total_str,
                'cajero': detalle.get('cajero') or '',
                'cierre_id': detalle.get('cierre_id') if detalle.get('cierre_id') is not None else '',
                'cliente': detalle.get('cliente') or '',
                'forma_pago': detalle.get('forma_pago') or '',
            }
        except Exception:
            logger.exception('Error mapeando ticket')
            return {}

    def _on_nav_select(self, data):
        try:
            ticket_id = None
            if isinstance(data, dict):
                ticket_id = data.get('ticket_id') or data.get('id')
            if not ticket_id:
                return
            # Delegate to central controller's ticket display (uses cache there)
            try:
                if getattr(self, 'view', None) and getattr(self.view, 'controller', None):
                    try:
                        self.view.controller.show_ticket(ticket_id)
                    except Exception:
                        logger.exception('Error pidiendo visor global al controller')
                    return
            except Exception:
                logger.exception('Error delegando show_ticket al controller')

        except Exception:
            logger.exception('Error en _on_nav_select')

    # NOTE: _handle_power removed - TpvView handles power button via pop_subview()
    # Individual subviews don't need their own power handlers

    def _on_imprimir(self):
        """Handler del botón IMPRIMIR en la subvista Tickets.

        Pide confirmación, genera el texto del ticket mediante ImpresoraService
        y envía a la rutina de impresión (simulada o real según configuración).
        """
        try:
            # Obtener selección actual
            nav = getattr(self.search_list, 'nav_list', None)
            if nav is None:
                return

            sel = None
            try:
                sel = nav.get_selected_data()
            except Exception:
                sel = None

            if not sel:
                try:
                    from kool_tpv.utils.widgets.notificaciones import show_warning
                    root = self.winfo_toplevel()
                    show_warning(root, 'Selecciona un ticket para imprimir')
                except Exception:
                    logger.info('No hay selección para imprimir')
                return

            ticket_id = sel.get('ticket_id') or sel.get('id')
            try:
                ticket_id = int(ticket_id)
            except Exception:
                return

            # Modal info: OK para imprimir
            from kool_tpv.utils.dialogs import show_info
            root = self.winfo_toplevel()
            show_info(
                root,
                'Imprimir ticket',
                f'Se imprimirá el ticket {ticket_id}. Pulsa OK para continuar.',
                callback=lambda: self._ejecutar_impresion_ticket(ticket_id)
            )

        except Exception:
            logger.exception('Error en _on_imprimir')

    def _ejecutar_impresion_ticket(self, ticket_id: int):
        """Ejecutar impresión del ticket y mostrar toast success."""
        try:
            from kool_tpv.modulos.impresion.impresora_service import ImpresoraService
            
            # Configuración por defecto
            modo_impresion = 'texto'
            printer_name = None
            codepage = 'cp858'
            
            # Intentar leer configuración de la BD
            try:
                if self.db is not None:
                    row = self.db.fetch_one("SELECT valor FROM configuracion WHERE clave = 'modo_impresion'")
                    if row and row[0]:
                        modo_impresion = row[0]
                    row = self.db.fetch_one("SELECT valor FROM configuracion WHERE clave = 'printer_name'")
                    if row and row[0]:
                        printer_name = row[0]
                    row = self.db.fetch_one("SELECT valor FROM configuracion WHERE clave = 'printer_codepage'")
                    if row and row[0]:
                        codepage = row[0]
            except Exception:
                logger.exception('Error leyendo configuración de impresión desde BD')

            imp = ImpresoraService(
                db=self.db, 
                imprimir_en_consola=True,
                modo_impresion=modo_impresion,
                codepage=codepage
            )
            texto = None
            try:
                texto = imp.generar_ticket_desde_id(ticket_id)
            except Exception:
                logger.exception('Error generando ticket desde ImpresoraService')

            if not texto:
                try:
                    row = self.db.fetch_one('SELECT ticket_text FROM tickets WHERE id = ?', (ticket_id,)) if getattr(self, 'db', None) is not None else None
                    texto = row[0] if row and row[0] else None
                except Exception:
                    logger.exception('Error leyendo ticket_text fallback para imprimir')

            if texto:
                # Intentar obtener el badge del cliente para la reimpresión
                badge_path = None
                try:
                    badge_path = imp.get_badge_path_for_ticket(ticket_id)
                except Exception:
                    logger.debug(f"No se pudo obtener badge para ticket {ticket_id}")

                try:
                    if modo_impresion == 'escpos':
                        logger.info(" ENVIANDO A IMPRESORA: %s ", printer_name or 'NO CONFIGURADA')
                    imp._imprimir_texto_generico(texto, {'num_ticket': ticket_id}, printer_name, badge_path=badge_path)
                except Exception:
                    try:
                        print('\n' + '='*50)
                        print(' SIMULACIÓN IMPRESIÓN TICKET ')
                        print('='*50 + '\n')
                        print(texto)
                        print('\n' + '='*50 + '\n')
                    except Exception:
                        logger.exception('Error simulando impresión en consola')
                # Toast success autocierre
                try:
                    root = self.winfo_toplevel()
                    ToastWidget.show(root, f'Ticket {ticket_id} impreso', tipo='success')
                except Exception:
                    pass
            else:
                logger.info('No se encontró texto para imprimir del ticket id=%s', ticket_id)
        except Exception:
            logger.exception('Error en proceso de impresión (TicketsSubView)')

    # ------------------------------------------------------------------
    def _on_ticket_regalo(self):
        """Handler del botón REGALO: emite o reimprime el ticket regalo.

        - Sin selección: aviso.
        - Si la venta ya tiene un ticket regalo activo, se reimprime con
          el MISMO código y la MISMA caducidad (reimprimir no reinicia el plazo).
        - Si la venta superó el plazo configurado, se informa y no se emite.
        - El modal previo siempre dice cuántos días quedan.
        """
        try:
            root = self.winfo_toplevel()

            nav = getattr(self.search_list, 'nav_list', None)
            sel = nav.get_selected_data() if nav else None
            if not sel:
                from kool_tpv.utils.widgets.notificaciones import show_warning
                show_warning(root, 'SELECCIONA UN TICKET PRIMERO')
                return

            ticket_id = sel.get('ticket_id') or sel.get('id')
            try:
                ticket_id = int(ticket_id)
            except Exception:
                return

            from kool_tpv.modulos.ticket.ticket_regalo_service import TicketRegaloService
            service = TicketRegaloService(self.db)

            # Reutilizar el regalo activo si existe
            regalo = None
            for r in service.listar_por_ticket(ticket_id):
                if r.get('estado_real') == 'activo':
                    regalo = r
                    break

            if regalo is None:
                restantes = service.dias_restantes_para(ticket_id)
                if restantes is None:
                    ToastWidget.show(root, 'TICKET NO ENCONTRADO', tipo='error')
                    return
                if restantes < 0:
                    from kool_tpv.utils.dialogs import show_warning
                    show_warning(
                        root,
                        'Ticket regalo no disponible',
                        f'La venta tiene más de {service.dias_validez()} días: '
                        'el plazo de cambio ya pasó.'
                    )
                    return

                # Cajero que emite, para auditoría
                cajero_nombre, usuario_id = '', None
                try:
                    carrito_service = getattr(self.view, 'carrito_service', None)
                    cajero = carrito_service.get_cajero() if carrito_service else {}
                    cajero_nombre = cajero.get('nombre') or ''
                    usuario_id = cajero.get('id')
                except Exception:
                    pass

                try:
                    regalo = service.emitir(
                        ticket_id, cajero=cajero_nombre, usuario_id=usuario_id)
                    regalo = service.obtener_por_codigo(regalo['codigo'])
                except Exception:
                    logger.exception('Error emitiendo ticket regalo')
                    ToastWidget.show(root, 'ERROR EMITIENDO EL TICKET REGALO', tipo='error')
                    return

            # Modal informativo con el tiempo que le queda
            dias = regalo.get('dias_restantes', 0)
            caducidad = str(regalo.get('fecha_caducidad') or '')[:10]
            try:
                caducidad = datetime.strptime(caducidad, '%Y-%m-%d').strftime('%d/%m/%Y')
            except Exception:
                pass
            if dias == 0:
                texto_dias = 'caduca HOY'
            elif dias == 1:
                texto_dias = 'queda 1 día'
            else:
                texto_dias = f'quedan {dias} días'

            num_ticket = sel.get('num_ticket') or ticket_id
            from kool_tpv.utils.dialogs import show_info
            show_info(
                root,
                'Ticket regalo',
                f'Se imprimirá el ticket regalo del ticket {num_ticket}.\n'
                f'Válido hasta {caducidad} ({texto_dias}).\n'
                'Pulsa OK para continuar.',
                callback=lambda: self._ejecutar_impresion_regalo(ticket_id, regalo)
            )

        except Exception:
            logger.exception('Error en _on_ticket_regalo')

    def _ejecutar_impresion_regalo(self, ticket_id: int, regalo: dict):
        """Genera el texto del ticket regalo y lo envía a impresión."""
        try:
            from kool_tpv.modulos.impresion.impresora_service import ImpresoraService

            modo_impresion = 'texto'
            printer_name = None
            codepage = 'cp858'
            try:
                if self.db is not None:
                    row = self.db.fetch_one("SELECT valor FROM configuracion WHERE clave = 'modo_impresion'")
                    if row and row[0]:
                        modo_impresion = row[0]
                    row = self.db.fetch_one("SELECT valor FROM configuracion WHERE clave = 'printer_name'")
                    if row and row[0]:
                        printer_name = row[0]
                    row = self.db.fetch_one("SELECT valor FROM configuracion WHERE clave = 'printer_codepage'")
                    if row and row[0]:
                        codepage = row[0]
            except Exception:
                logger.exception('Error leyendo configuración de impresión desde BD')

            imp = ImpresoraService(
                db=self.db,
                imprimir_en_consola=True,
                modo_impresion=modo_impresion,
                codepage=codepage
            )
            texto = imp.generar_ticket_regalo_desde_id(ticket_id, regalo)

            if texto:
                try:
                    imp._imprimir_texto_generico(texto, {'num_ticket': ticket_id}, printer_name)
                except Exception:
                    logger.exception('Error enviando ticket regalo a impresión')
                    ToastWidget.show(self.winfo_toplevel(), 'ERROR AL IMPRIMIR EL TICKET REGALO', tipo='error')
                    return
                ToastWidget.show(self.winfo_toplevel(), 'TICKET REGALO IMPRESO', tipo='success')
            else:
                ToastWidget.show(self.winfo_toplevel(), 'NO SE PUDO GENERAR EL TICKET REGALO', tipo='error')

        except Exception:
            logger.exception('Error en _ejecutar_impresion_regalo')

    def _cierre_z_check_permisos(self):
        """Verificar permiso de cierre y obtener datos del cajero.
        
        Returns:
            dict: {parent, carrito_service, usuario_id, cajero_nombre} o None si no autorizado
        """
        try:
            parent = None
            try:
                parent = self.winfo_toplevel()
            except Exception:
                parent = None

            # --- Comprobar permiso del cajero logueado ---
            from kool_tpv.modulos.tpv.actions.permisos import check_permiso
            carrito_service = getattr(self.view, 'carrito_service', None) if self.view else None
            if not check_permiso(carrito_service, 'permiso_cierre', parent):
                return None

            # --- AUTORIZADO: obtener datos del cajero logueado ---
            cajero = carrito_service.get_cajero() if carrito_service else {}
            usuario_id = cajero.get('id') if cajero else None
            cajero_nombre = cajero.get('nombre') if cajero else None

            logger.info("Cierre Z autorizado para cajero: %s", cajero_nombre or 'desconocido')
            
            return {
                'parent': parent,
                'carrito_service': carrito_service,
                'usuario_id': usuario_id,
                'cajero_nombre': cajero_nombre
            }
        except Exception:
            logger.exception('Error en _cierre_z_check_permisos')
            return None

    def _cierre_z_obtener_tickets(self):
        """Obtener tickets pendientes filtrados por fechas.
        
        Returns:
            list: IDs de tickets pendientes (int) o None si no hay tickets
        """
        try:
            rows_preview = []
            try:
                if getattr(self, 'repo', None) is not None:
                    rows_preview = self.repo.listar_tickets_pendientes('') or []
            except Exception:
                rows_preview = []

            rows_preview = self._filtrar_por_fechas(rows_preview)

            ticket_ids_preview = []
            for r in (rows_preview or []):
                try:
                    if isinstance(r, dict):
                        tid = r.get('id')
                    else:
                        tid = r[0] if len(r) > 0 else None
                    if tid is None:
                        continue
                    ticket_ids_preview.append(int(tid))
                except Exception:
                    continue

            # Si no hay tickets pendientes: warning y salir
            if not ticket_ids_preview:
                try:
                    parent = self.winfo_toplevel()
                    from kool_tpv.utils.widgets.notificaciones import show_warning
                    show_warning(parent, 'No hay tickets para cerrar')
                except Exception:
                    logger.info('No hay tickets para cerrar')
                return None

            return ticket_ids_preview
        except Exception:
            logger.exception('Error en _cierre_z_obtener_tickets')
            return None

    def _cierre_z_procesar(self, ticket_ids, usuario_id, cajero_nombre, print_options):
        """Procesar el cierre con CierreCajaProcessor y generar texto.
        
        Returns:
            dict: {resultado, texto} o None si error
        """
        try:
            # --- OBTENER tickets pendientes (revalidación) ---
            rows_now = []
            try:
                if getattr(self, 'repo', None) is not None:
                    rows_now = self.repo.listar_tickets_pendientes('') or []
            except Exception:
                rows_now = []

            rows_now = self._filtrar_por_fechas(rows_now)

            now_set = set()
            for r in (rows_now or []):
                try:
                    if isinstance(r, dict):
                        tid = r.get('id')
                    else:
                        tid = r[0] if len(r) > 0 else None
                    if tid is None:
                        continue
                    now_set.add(int(tid))
                except Exception:
                    continue

            # Intersección con los ids mostrados en el preview
            try:
                ticket_ids = [tid for tid in ticket_ids if int(tid) in now_set]
            except Exception:
                ticket_ids = list(now_set)

            logger.info(f"Ticket_ids revalidados: {ticket_ids}")

            if not ticket_ids:
                try:
                    parent = self.winfo_toplevel()
                    from kool_tpv.utils.widgets.notificaciones import show_warning
                    show_warning(parent, 'No hay tickets pendientes para cerrar tras revalidación')
                except Exception:
                    logger.info('No hay tickets a cerrar tras revalidación')
                return None

            # --- PROCESAR CIERRE ---
            from kool_tpv.modulos.ticket.cierre_caja_processor import CierreCajaProcessor

            processor = CierreCajaProcessor(self.db)
            resultado = processor.process(
                ticket_ids=ticket_ids, 
                usuario_id=usuario_id, 
                cajero=cajero_nombre,
                print_options=print_options
            )

            logger.info(f"Resultado proceso cierre: success={resultado.get('success')}, cierre_id={resultado.get('cierre_id')}")

            if not resultado or not resultado.get('success'):
                try:
                    parent = self.winfo_toplevel()
                    from kool_tpv.utils.widgets.notificaciones import show_warning
                    show_warning(parent, f"No se pudo generar el cierre: {resultado.get('error') if resultado else 'unknown'}")
                except Exception:
                    logger.error('Fallo generando cierre: %s', resultado)
                return None

            # --- GENERAR TEXTO del cierre para el visor ---
            try:
                from kool_tpv.modulos.impresion.impresora_service import ImpresoraService
                imp = ImpresoraService(db=self.db)
                config = getattr(imp, 'config', {}) or {}
                cierre_data = resultado.get('cierre', {}) or {}
                tickets = resultado.get('tickets', []) or []
                totals = resultado.get('totals', {}) or {}
                
                # Pasar las mismas opciones elegidas al generador del visor
                texto = imp.cierre_ticket_generator.generate(
                    config, cierre_data, tickets, totals=totals, print_options=print_options
                )
            except Exception:
                logger.exception('Error generando texto de cierre')
                try:
                    parent = self.winfo_toplevel()
                    from kool_tpv.utils.widgets.notificaciones import show_warning
                    show_warning(parent, 'Fallo generando preview del cierre')
                except Exception:
                    pass
                return None

            return {'resultado': resultado, 'texto': texto}
        except Exception:
            logger.exception('Error en _cierre_z_procesar')
            return None

    def _cierre_z_mostrar_resultado(self, resultado, texto, parent):
        """Mostrar resultado del cierre en visor global y mostrar toast.
        
        Args:
            resultado: dict con resultado del processor
            texto: string con texto del cierre
            parent: widget parent para diálogos
        """
        try:
            # --- MOSTRAR EN VISOR GLOBAL ---
            ctrl = getattr(self.view, 'controller', None)
            if not ctrl:
                logger.error('Controller no disponible para mostrar preview')
                return

            # Asegurar que exista el visor
            try:
                if not getattr(ctrl, '_ticket_display', None):
                    ctrl.setup_ticket_display()
            except Exception:
                pass

            cache_key = 'cierre_preview'
            try:
                ctrl._ticket_display_cache[cache_key] = texto
            except Exception:
                try:
                    ctrl._ticket_display_cache = {cache_key: texto}
                except Exception:
                    pass

            # Set content and place overlay
            td = getattr(ctrl, '_ticket_display', None)
            if td is None:
                logger.error('No hay _ticket_display en controller')
                return
            try:
                td.set_content(texto)
            except Exception:
                logger.exception('Error seteando contenido en ticket_display')
            try:
                td.place(relx=0, rely=0, relwidth=1, relheight=1)
            except Exception:
                try:
                    td.pack(fill='both', expand=True)
                except Exception:
                    pass
            try:
                td.lift()
            except Exception:
                pass

            # --- TOAST INFO: Cierre generado, revisa el visor ---
            cierre_id = resultado.get('cierre_id') if resultado else None

            def _cerrar_y_continuar(confirmed=None):
                """Callback al pulsar OK: oculta visor y muestra success."""
                # Hide visor and cleanup cache
                try:
                    ctrl.hide_ticket()
                except Exception:
                    pass
                try:
                    ctrl._ticket_display_cache.pop('cierre_preview', None)
                except Exception:
                    pass

                # Show success feedback
                try:
                    root = self.winfo_toplevel()
                    if cierre_id:
                        ToastWidget.show(root, f'Cierre #{cierre_id} impreso', tipo='success')
                    else:
                        ToastWidget.show(root, 'Cierre impreso', tipo='success')
                except Exception:
                    logger.exception('Error mostrando Toast de cierre')

                # Refresh ticket list in UI
                try:
                    self.search_list._on_search()
                except Exception:
                    try:
                        self.search_list.search(self.search_entry.get())
                    except Exception:
                        pass

                logger.info(f'Cierre completado: cierre_id={cierre_id}')
                _cerrar_y_continuar()
        except Exception:
            logger.exception('Error en _cierre_z_mostrar_resultado')

    def _on_x_clicked(self):
        """Orquestador del proceso de Cierre Z."""
        try:
            # 1. Verificar permisos y obtener cajero
            permisos = self._cierre_z_check_permisos()
            if not permisos:
                return
            parent = permisos['parent']
            usuario_id = permisos['usuario_id']
            cajero_nombre = permisos['cajero_nombre']

            # 2. Obtener tickets pendientes (preview)
            ticket_ids_preview = self._cierre_z_obtener_tickets()
            if not ticket_ids_preview:
                return

            # 3. Preguntar opciones de impresión
            print_options = None
            try:
                from kool_tpv.utils.dialogs.cierre_options_dialog import show_cierre_options_dialog
                print_options = show_cierre_options_dialog(parent)
                if print_options is None:
                    logger.info("Cierre cancelado en el diálogo de opciones")
                    return
            except Exception:
                logger.exception("Error mostrando diálogo de opciones de cierre, usando por defecto")
                print_options = None

            # 4. Procesar cierre y generar texto
            proceso = self._cierre_z_procesar(ticket_ids_preview, usuario_id, cajero_nombre, print_options)
            if not proceso:
                return
            resultado = proceso['resultado']
            texto = proceso['texto']

            # 5. Mostrar resultado en visor
            self._cierre_z_mostrar_resultado(resultado, texto, parent)

        except Exception:
            logger.exception('Error en _on_x_clicked')

    def destroy(self):
        # NOTE: No need to unregister - we don't register in __init__ anymore
        # TpvView manages power handling for all subviews

        # Ensure global ticket display is hidden when this subview is destroyed
        try:
            if getattr(self, 'view', None) and getattr(self.view, 'controller', None):
                try:
                    self.view.controller.hide_ticket()
                except Exception:
                    pass
        except Exception:
            pass
        super().destroy()
