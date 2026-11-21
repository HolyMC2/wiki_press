/**
 * A product a running promotion lowers by itself at the register, read from the site:
 * a live price promotion on a category (Fidelidad shows it as `rule:<name>`, a percent off, no
 * coupon), and a product of that category with a price on the public list, a tidy name and a
 * search that finds only clean rows (as `catalogo-con-precio`). Reads only.
 */
import { shopNames } from '../lib/fixtures.mjs'
import { tidyName } from './catalogo-con-precio.mjs'

const BOARD = 'doco.fidelidad.api.get_board'
const MAX_MATCHES = 4

/** Running automatic percent promotions on a category, biggest discount first (pure: tested). */
export function promocionesEnCaja(offers) {
  return (offers || [])
    .filter(o => o.state === 'live' && String(o.name).startsWith('rule:') && !o.coupon_based)
    .filter(o => o.target?.kind === 'item_group' && o.discount?.kind === 'percent' && o.discount.value > 0)
    .sort((a, b) => b.discount.value - a.discount.value)
}

export default {
  name: 'promocion-en-caja',
  describe: 'Un producto que una promoción en curso baja sola en la caja, con una búsqueda limpia (solo lectura).',
  async resolve({ get }) {
    const board = await get(BOARD, {})
    const settings = await get('frappe.client.get_value', { doctype: 'Selling Settings', fieldname: 'selling_price_list', filters: 'Selling Settings' })
    const priceList = settings?.selling_price_list
    for (const promo of promocionesEnCaja(board?.offers)) {
      const items = await get('frappe.client.get_list', {
        doctype: 'Item',
        fields: ['item_code', 'item_name'],
        filters: [['item_group', '=', promo.target.name], ['disabled', '=', 0], ['is_sales_item', '=', 1]],
        order_by: 'item_name asc',
        limit_page_length: 60,
      })
      for (const pick of items) {
        if (!tidyName(pick.item_name)) continue
        const priced = [['item_code', '=', pick.item_code], ['selling', '=', 1], ['price_list_rate', '>', 0]]
        if (priceList) priced.push(['price_list', '=', priceList])
        const [price] = await get('frappe.client.get_list', {
          doctype: 'Item Price', fields: ['price_list_rate'], filters: priced, limit_page_length: 1,
        })
        if (!price) continue
        const words = pick.item_name.trim().split(/\s+/)
        for (let n = Math.min(2, words.length); n <= words.length; n += 1) {
          const query = words.slice(0, n).join(' ')
          const matches = await get('frappe.client.get_list', {
            doctype: 'Item', fields: ['item_name'], filters: [['disabled', '=', 0], ['item_name', 'like', `%${query}%`]], limit_page_length: MAX_MATCHES + 1,
          })
          if (!matches.length || matches.length > MAX_MATCHES || !matches.every(row => tidyName(row.item_name))) continue
          const pct = promo.discount.value
          return {
            data: {
              item_code: pick.item_code,
              item_name: pick.item_name,
              query,
              price: price.price_list_rate,
              promo_price: Math.round(price.price_list_rate * (100 - pct)) / 100,
              promo: promo.title,
              pct,
            },
            rename: await shopNames(get),
          }
        }
      }
    }
    throw new Error('no hay una promoción en curso por categoría con un producto de nombre limpio y con precio')
  },
}
