/** A category for «Nueva promoción», read from the site (never written here): */
import { shopNames } from '../lib/fixtures.mjs'

export const VALOR = 20
// Categories every phone shop understands, tried first.
const PREFERIDAS = ['Cargadores y Cables', 'Audio', 'Memorias y Almacenamiento', 'Soportes y Vehículo']
const BOARD = 'doco.fidelidad.api.get_board'
const MIN_PRODUCTOS = 3

/** The running promotions' categories (pure: tested). */
export function categoriasOcupadas(offers) {
  return new Set(
    (offers || [])
      .filter(o => o.state === 'live' || o.state === 'scheduled')
      .filter(o => o.target?.kind === 'item_group')
      .map(o => o.target.name),
  )
}

/** The walk's promotion among the board's (pure: tested). */
export function promocionDelPaseo(offers, valor = VALOR) {
  return (offers || []).find(
    o => o.state === 'live' && o.target?.kind === 'item_group' && !o.coupon_based
      && o.discount?.kind === 'percent' && Number(o.discount.value) === valor
      && PREFERIDAS.includes(o.target.name),
  ) || null
}

export default {
  name: 'promocion-demo',
  describe: 'Una categoría sin promoción para «Nueva promoción», o la promoción que dejó el paseo (solo lectura).',
  async resolve({ get, args }) {
    const board = await get(BOARD, {})
    const offers = board?.offers || []
    if (args.necesita === 'en_curso') {
      const promo = promocionDelPaseo(offers)
      if (!promo) throw new Error('no hay una promoción del paseo en curso: graba antes «promociones/poner-promocion»')
      return {
        data: { titulo: promo.title, categoria: promo.target.name, valor: VALOR },
        rename: await shopNames(get),
      }
    }
    const ocupadas = categoriasOcupadas(offers)
    const hojas = await get('frappe.client.get_list', {
      doctype: 'Item Group', fields: ['name'], filters: [['is_group', '=', 0]], limit_page_length: 500,
    })
    const nombres = new Set(hojas.map(row => row.name))
    for (const categoria of PREFERIDAS.filter(name => nombres.has(name))) {
      if (ocupadas.has(categoria)) continue
      const productos = await get('frappe.client.get_list', {
        doctype: 'Item',
        fields: ['name'],
        filters: [['item_group', '=', categoria], ['disabled', '=', 0], ['is_sales_item', '=', 1]],
        limit_page_length: MIN_PRODUCTOS,
      })
      if (productos.length < MIN_PRODUCTOS) continue
      return {
        data: { categoria, buscar: categoria.split(/\s+/)[0], valor: VALOR },
        rename: await shopNames(get),
      }
    }
    throw new Error(`ninguna de ${PREFERIDAS.join(', ')} está libre de promociones con ${MIN_PRODUCTOS} productos o más`)
  },
}
