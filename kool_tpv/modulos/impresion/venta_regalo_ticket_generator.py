"""Generador del ticket regalo.

Mismo documento que el ticket de venta pero SIN precios ni totales:
lista los artículos, muestra la fecha límite de cambio y un código de
barras interno escaneable. Hereda de `BaseTicketGenerator`.
"""
import logging
from datetime import datetime

from kool_tpv.modulos.impresion.base_ticket_generator import BaseTicketGenerator

logger = logging.getLogger(__name__)


class VentaRegaloTicketGenerator(BaseTicketGenerator):
    """Ticket regalo de una venta: artículos sin precios + barras + caducidad."""

    def generate(self, config, ticket_data, items, regalo_data):
        """Genera el texto del ticket regalo.

        Args:
            config (dict): configuración del comercio (nombre_negocio,
                direccion, nif, opcionales ticket_header_regalo /
                ticket_footer_regalo / ticket_regalo_texto)
            ticket_data (dict): fecha, hora, cajero, num_ticket
            items (list): líneas de la venta (se ignoran sus precios)
            regalo_data (dict): codigo, fecha_caducidad ('YYYY-MM-DD')

        Returns:
            str: contenido del ticket formateado
        """
        lines = []

        fecha = ticket_data.get('fecha', '')
        hora = ticket_data.get('hora', '')
        cajero = '' if ticket_data.get('cajero') is None else str(ticket_data.get('cajero'))
        num_ticket = '' if ticket_data.get('num_ticket') is None else str(ticket_data.get('num_ticket'))

        codigo = regalo_data.get('codigo', '')
        caducidad = self._format_fecha(regalo_data.get('fecha_caducidad', ''))

        context = {
            'fecha': fecha,
            'hora': hora,
            'cajero': cajero,
            'num_ticket': num_ticket,
            'fecha_caducidad': caducidad,
            'codigo': codigo,
        }

        # 1. Cabecera: plantilla específica con fallback a la genérica
        header_val = config.get('ticket_header_regalo')
        if header_val:
            lines.extend(self._render_template(header_val, context))
        else:
            lines.extend(self._format_header(config))

        lines.append(self.DIVIDER)
        lines.append('{{BOLD_ON}}' + 'TICKET REGALO'.center(self.WIDTH) + '{{BOLD_OFF}}')
        lines.append(self.DIVIDER)

        # 2. Datos de la venta (fecha/hora + ticket + cajero), sin importes
        left1 = f"{fecha} {hora}".strip()
        right1 = f"TICKET {num_ticket}".strip()
        space1 = self.WIDTH - len(left1) - len(right1)
        if space1 < 1:
            space1 = 1
        lines.append((left1 + (' ' * space1) + right1)[: self.WIDTH])
        if cajero:
            lines.append(f"CAJERO: {cajero}"[: self.WIDTH])
        lines.append(self.DIVIDER)

        # 3. Artículos: cantidad + nombre, sin precio alguno
        for it in items or []:
            if it.get('line_tipo') == 'descuento':
                continue
            try:
                cant_int = int(it.get('cantidad', 1))
            except Exception:
                cant_int = 1
            nombre_item = it.get('nombre') or it.get('descripcion') or ''
            lines.extend(self._render_item_sin_precio(cant_int, nombre_item))

        # 4. Bloque de cambio: la caducidad es lo protagonista
        lines.append(self.DOUBLE_DIVIDER)
        lines.append('{{BOLD_ON}}' + 'CAMBIOS VÁLIDOS HASTA:'.center(self.WIDTH) + '{{BOLD_OFF}}')
        lines.append('{{BOLD_ON}}' + caducidad.center(self.WIDTH) + '{{BOLD_OFF}}')
        lines.append(self.DOUBLE_DIVIDER)

        # 5. Texto explicativo configurable con fallback
        texto = config.get('ticket_regalo_texto')
        if texto:
            lines.extend(self._render_template(texto, context))
        else:
            lines.append('Presenta este ticket para cambios.'.center(self.WIDTH))
            lines.append('Sin él no se admiten cambios.'.center(self.WIDTH))

        # 6. Código de barras escaneable
        if codigo:
            lines.append('')
            lines.append(f'{{{{BARCODE:{codigo}}}}}')
            lines.append('')

        # 7. Pie: plantilla específica con fallback al pie genérico
        footer_val = config.get('ticket_footer_regalo')
        if footer_val:
            footer_lines = self._render_template(footer_val, context)
            if footer_lines:
                lines.append('{{BOLD_ON}}' + footer_lines[0] + '{{BOLD_OFF}}')
                lines.extend(footer_lines[1:])
            else:
                lines.extend(footer_lines)
        else:
            lines.extend(self._format_footer(config))

        return "\n".join(lines)

    # ------------------------------------------------------------------
    def _format_fecha(self, raw: str) -> str:
        """'YYYY-MM-DD' -> 'DD/MM/YYYY' para el papel; si falla, tal cual."""
        try:
            return datetime.strptime(str(raw)[:10], '%Y-%m-%d').strftime('%d/%m/%Y')
        except (TypeError, ValueError):
            return str(raw or '')

    def _render_item_sin_precio(self, cant_int: int, nombre: str) -> list:
        """Línea(s) de un artículo: '2x Nombre' con ajuste de palabras."""
        prefix = f"{cant_int}x "
        name_width = self.WIDTH - len(prefix)
        if name_width < 10:
            name_width = 10

        words = [w for w in str(nombre).split() if w]
        if not words:
            return [prefix[: self.WIDTH]]

        name_lines = []
        current = ''
        for w in words:
            candidate = w if not current else current + ' ' + w
            if len(candidate) <= name_width:
                current = candidate
            else:
                if current:
                    name_lines.append(current)
                    current = w
                else:
                    name_lines.append(w)
                    current = ''
        if current:
            name_lines.append(current)

        indent = ' ' * len(prefix)
        rendered = [(prefix + name_lines[0])[: self.WIDTH]]
        for extra in name_lines[1:]:
            rendered.append((indent + extra)[: self.WIDTH])
        return rendered
