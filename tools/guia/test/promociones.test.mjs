// The «Promociones» fixtures' pure picks: which categories a running promotion holds, the walk's own
// promotion, and the promotions the register lowers a price with by itself.
import test from 'node:test'
import assert from 'node:assert/strict'
import { categoriasOcupadas, promocionDelPaseo, VALOR } from '../fixtures/promocion-demo.mjs'
import { promocionesEnCaja } from '../fixtures/promocion-en-caja.mjs'

const promo = (over = {}) => ({
  name: 'rule:PRLE-1',
  title: 'Cargadores al 20 %',
  state: 'live',
  coupon_based: false,
  target: { kind: 'item_group', name: 'Cargadores y Cables' },
  discount: { kind: 'percent', value: VALOR },
  ...over,
})

test('a running or scheduled category promotion holds its category; ended, paused and product ones do not', () => {
  const held = categoriasOcupadas([
    promo(),
    promo({ state: 'scheduled', target: { kind: 'item_group', name: 'Audio' } }),
    promo({ state: 'ended', target: { kind: 'item_group', name: 'Memorias y Almacenamiento' } }),
    promo({ state: 'paused', target: { kind: 'item_group', name: 'Soportes y Vehículo' } }),
    promo({ target: { kind: 'item', name: 'IPN000001' } }),
  ])
  assert.deepEqual([...held].sort(), ['Audio', 'Cargadores y Cables'])
})

test('the walk ends only its own promotion, never a shop promotion on another category or with a coupon', () => {
  assert.equal(promocionDelPaseo([promo()])?.name, 'rule:PRLE-1')
  assert.equal(promocionDelPaseo([promo({ target: { kind: 'item_group', name: 'Fundas y Carcasas' } })]), null)
  assert.equal(promocionDelPaseo([promo({ coupon_based: true })]), null)
  assert.equal(promocionDelPaseo([promo({ discount: { kind: 'percent', value: 50 } })]), null)
  assert.equal(promocionDelPaseo([promo({ state: 'ended' })]), null)
})

test('the register guide uses a running automatic price promotion on a category, the biggest first', () => {
  const picked = promocionesEnCaja([
    promo({ name: 'POS Offer 1' }),
    promo({ name: 'rule:PRLE-2', coupon_based: true }),
    promo({ name: 'rule:PRLE-3', discount: { kind: 'amount', value: 30 } }),
    promo({ name: 'rule:PRLE-4', discount: { kind: 'percent', value: 50 } }),
    promo({ name: 'rule:PRLE-5', state: 'paused' }),
    promo(),
  ])
  assert.deepEqual(picked.map(p => p.name), ['rule:PRLE-4', 'rule:PRLE-1'])
})
