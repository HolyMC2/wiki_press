// Promociones, nivel 1: the cashier sells a product on promotion; the register lowers the price by
// itself and names the promotion on the line. The walk stops before «Pagar» and cancels the sale,
// so a reshoot finds an empty ticket.
import { CAJA, BUSCAR_CAJA, CATALOGO_CERRAR, AYUDA_CAJA, TECNICO } from './_comun.mjs'

// The register's payment buttons carry the shop's own method names, shortened by design.
const METODOS = ['Transferencia Mercado Pago']

const LINEA = (data) => `tr:has(.v-chip:has-text("${data.promo}")):has-text("${data.item_name}")`
const FILA_CATALOGO = (data) => `.posa-catalog-row:has(.posa-catalog-cell--item_code:text-is("${data.item_code}"))`
const PROMO = (data) => `tr:has-text("${data.item_name}") .v-chip:has-text("${data.promo}")`
const DESCUENTO = ':text-is("Descuento")'
const money = (value) => `$${Number(value).toLocaleString('es-MX', { maximumFractionDigits: 2 })}`

export default {
  question: '¿Cómo vendo algo que está en promoción?',
  titulo: 'Vender con promoción',
  quien: ['cajero', 'vendedor'],
  place: 'caja',
  donde: 'Caja › Venta',
  manual: 'promociones',
  nivel: 1,
  format: 'desktop-wide',
  fixture: 'promocion-en-caja',
  order: 10,
  busy: ['Cargando', 'Buscando', 'Abriendo caja'],
  resumen: [
    'Escanea o busca el producto como siempre: si tiene promoción, la caja baja el precio sola.',
    'La línea dice el nombre de la promoción. Tú no escribes ningún descuento.',
    'Si el cliente dice que hay promoción y la caja no la pone, avísale al encargado.',
  ],
  steps: [
    {
      text: 'En **Caja**, escanea el producto o escribe su nombre o código [[1]]. Tócalo en la lista [[2]].',
      caption: 'Escanea o busca el producto y tócalo',
      route: CAJA,
      // The search filters the anchored catalogue to the product: only its row shows.
      async action(w, data) {
        await w.wait(BUSCAR_CAJA)
        await w.type(BUSCAR_CAJA, data.item_code)
        await w.wait(FILA_CATALOGO(data))
      },
      ready: (data) => FILA_CATALOGO(data),
      settle: 1200,
      allowCut: METODOS,
      marks: (data) => [
        { ring: BUSCAR_CAJA, n: 1, shape: 'box', pad: 3, nAt: 'b' },
        { ring: FILA_CATALOGO(data), n: 2, shape: 'box', pad: 2, nAt: 'b' },
      ],
      async after(w, data) {
        await w.tap(FILA_CATALOGO(data))
        await w.wait(PROMO(data), 30000)
        // The anchored catalogue squeezes the ticket: closed, the line reads whole.
        if (await w.showing(CATALOGO_CERRAR)) {
          await w.tap(CATALOGO_CERRAR)
          await w.gone(['Catálogo'], 5000).catch(() => {})
        }
      },
    },
    {
      text: (data) => `El precio baja solo [[2]]: de ${money(data.price)} a ${money(data.promo_price)}. La línea dice la promoción [[3]]. No escribas descuento: la caja ya lo puso.`,
      caption: 'El precio baja solo y la línea dice la promoción',
      allowCut: METODOS,
      ready: (data) => PROMO(data),
      marks: (data) => [
        { ring: LINEA(data), n: 2, shape: 'box', pad: 2, nAt: 'b' },
        { ring: PROMO(data), n: 3, shape: 'box', pad: 3, nAt: 't' },
      ],
    },
    {
      text: 'Abajo, **Descuento** [[4]] dice cuánto se ahorra el cliente. Cobra como siempre.',
      caption: '«Descuento» dice cuánto se ahorra; cobra como siempre',
      allowCut: METODOS,
      ready: DESCUENTO,
      async action(w) {
        await w.reveal([DESCUENTO])
      },
      marks: [{ ring: DESCUENTO, n: 4, shape: 'box', pad: 4, nAt: 't' }],
      async after(w) {
        // The walk does not sell: the ticket is emptied for the next shoot.
        if (await w.showing(':text("Cancelar venta")')) {
          await w.tap(':text("Cancelar venta")')
          if (await w.showing('button:has-text("Sí")')) await w.tap('button:has-text("Sí")')
        }
      },
    },
  ],
  ysi: [
    ['¿Y si el cliente dice que hay promoción y la caja no la pone?', 'Revisa que sea el producto de la promoción (la categoría o el modelo). Si sí es, avísale al encargado: él ve en Ventas › Fidelidad si está en curso.'],
    ['¿Y si la promoción empezó hace un momento?', 'La caja toma las promociones nuevas en unos minutos. Vuelve a escanear el producto en un rato.'],
    ['¿Y si el cliente pide más descuento?', 'Lo que pase de tu límite lo autoriza el encargado, en la caja o desde su teléfono. La promoción ya cuenta como precio, no como tu descuento.'],
    ['¿Y si trae un cupón?', 'Escribe el código del cupón en la venta: la caja aplica su promoción.'],
  ],
  asistente: '¿Por qué la caja no puso la promoción?',
  soporte: [
    'La caja aplica sola las promociones de precio (reglas de precios de venta) y las ofertas automáticas; vuelve a leerlas cada 5 minutos.',
    'La línea con promoción lleva una etiqueta con el nombre de la promoción; el límite de descuento del cajero no la detiene.',
  ],
  tecnico: TECNICO,
  playbook: 'promotions',
  help: AYUDA_CAJA,
}
