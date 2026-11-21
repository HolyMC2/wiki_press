// Shared by the «Promociones» guides: Ventas › Fidelidad on the owner's phone, and the register.
export const FIDELIDAD = '/crm/ventas/fidelidad'
export const NUEVA = '[data-testid="fidelidad-rapida-promo"]'
export const HOJA = '[data-testid="fidelidad-promo-sheet"]'
export const UNA_CATEGORIA = '[data-testid="promo-target-item_group"]'
export const BUSCAR_CATEGORIA = '[data-testid="promo-categoria"]'
export const CATEGORIA = (data) => `[data-testid="promo-categoria-results"] :text-is("${data.categoria}")`
export const ELEGIDA = '[data-testid="promo-categoria-picked"]'
export const VALOR = (data) => `[data-testid="promo-valor-${data.valor}"]`
export const HASTA = '[data-testid^="promo-hasta-"]:has-text("Fin de mes")'
export const SOLA = `${HOJA} button:has-text("Sola")`
export const FRASE = '[data-testid="promo-preview"]'
export const INICIAR = '[data-testid="promo-iniciar"]'
export const LISTA = '[data-testid="fidelidad-promos"]'
export const FILA = (data) => `${LISTA} li:has-text("${data.titulo}")`
export const OFERTA = '[data-testid="fidelidad-oferta-sheet"]'
export const PAUSAR = '[data-testid="oferta-pausar"]'
export const TERMINAR = '[data-testid="oferta-terminar"]'
export const EXTENDER = `${OFERTA} :text("Extender")`
export const BUSY = ['Cargando', 'Guardando', 'Buscando', 'Iniciando']
export const TECNICO = 'doco/doco/fidelidad/reglas.py'
export const AYUDA = [
  { context_type: 'SPA Route', context_key: '/crm/ventas/fidelidad' },
  { context_type: 'DocType', context_key: 'Pricing Rule' },
  { context_type: 'DocType', context_key: 'POS Offer' },
]
// Caja
export const CAJA = '/posapp/pos'
export const BUSCAR_CAJA = '[data-pos-keyboard-target="item-search"] input'
export const CATALOGO_CERRAR = '[data-testid="catalog-drawer-close"]'
export const AYUDA_CAJA = [{ context_type: 'SPA Route', context_key: '/posapp/pos' }]
