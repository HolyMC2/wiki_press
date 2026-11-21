// Promociones, nivel 4: pause, extend or end a running promotion from the phone. The walk ends the
// promotion «poner-promocion» started, so the two guides reshoot in that order.
import { FIDELIDAD, LISTA, FILA, OFERTA, PAUSAR, TERMINAR, EXTENDER, BUSY, TECNICO, AYUDA } from './_comun.mjs'

export default {
  question: '¿Cómo pauso, alargo o termino una promoción?',
  titulo: 'Pausar o terminar una promoción',
  quien: ['dueño', 'encargado'],
  place: 'fidelidad',
  donde: 'Ventas › Fidelidad',
  manual: 'promociones',
  nivel: 4,
  format: 'phone',
  fixture: 'promocion-demo',
  fixtureArgs: { necesita: 'en_curso' },
  order: 20,
  busy: BUSY,
  resumen: [
    'Toca la promoción en Ventas › Fidelidad.',
    '«Pausar» la detiene un rato, «Extender» le da más días y «Terminar hoy» la acaba.',
    'La caja y la tienda en línea toman el cambio en unos minutos.',
  ],
  steps: [
    {
      text: 'En **Ventas › Fidelidad**, toca la promoción [[1]].',
      caption: 'Toca la promoción',
      route: FIDELIDAD,
      ready: (data) => FILA(data),
      marks: (data) => [{ ring: FILA(data), n: 1, shape: 'box', pad: 3, nAt: 'b' }],
      async after(w, data) {
        await w.tap(`${FILA(data)} button`)
        await w.wait(OFERTA)
        await w.wait(TERMINAR)
      },
    },
    {
      text: '**Pausar** [[2]] la detiene hasta que toques «Reanudar». **Extender** [[3]] le da más días. **Terminar hoy** [[4]] la acaba: tócalo.',
      caption: 'Pausar, extender o terminar',
      ready: TERMINAR,
      async action(w) {
        await w.reveal([PAUSAR, EXTENDER, TERMINAR])
      },
      marks: [
        { ring: PAUSAR, n: 2, shape: 'box', pad: 3, nAt: 't' },
        { ring: EXTENDER, n: 3, shape: 'box', pad: 3, nAt: 'b' },
        { ring: TERMINAR, n: 4, shape: 'box', pad: 3, nAt: 't' },
      ],
      async after(w) {
        await w.tap(TERMINAR)
        await w.wait(`${TERMINAR}:has-text("Sí, terminarla")`)
      },
    },
    {
      text: 'Te pregunta otra vez para que no la acabes por error. Toca **Sí, terminarla** [[5]].',
      caption: 'Toca «Sí, terminarla»',
      ready: `${TERMINAR}:has-text("Sí, terminarla")`,
      marks: [{ ring: TERMINAR, n: 5, shape: 'box', pad: 3, nAt: 't' }],
      async after(w) {
        await w.tap(TERMINAR)
        await w.wait(`${OFERTA} :text("Terminó")`, 30000)
        // The notice opens under the finger, and a hovered notice stays: the pointer leaves it.
        await w.page.mouse.move(5, 5)
        await w.gone(['Terminada:'], 20000)
      },
    },
    {
      text: 'Listo: dice **Terminó** [[6]]. Desde hoy la caja y la tienda cobran el precio normal; si la quieres otra vez, elige una fecha en **Volver a activarla hasta**.',
      caption: 'Listo: terminó',
      busy: ['Terminada:'],
      ready: `${OFERTA} :text("Terminó")`,
      marks: [{ ring: `${OFERTA} :text("Terminó")`, n: 6, shape: 'box', pad: 3, nAt: 'b' }],
    },
  ],
  ysi: [
    ['¿Y si no veo los botones?', 'Pausar, extender y terminar los usa un gerente de ventas o el dueño. Los demás ven la promoción, pero no la cambian.'],
    ['¿Y si la terminé por error?', 'Ábrela y elige una fecha en «Volver a activarla hasta»: vuelve a estar en curso hasta ese día.'],
    ['¿Y si la promoción no la puse desde aquí?', 'Las promociones de precio de la tienda salen aquí aunque se hayan hecho en otro lado, y se pausan o terminan igual.'],
  ],
  asistente: '¿Cómo termino una promoción?',
  soporte: [
    'Terminar pone la fecha de fin en ayer; la caja deja de aplicarla aunque haya empezado hoy.',
    'Las reglas de precios de venta para todos (descuento en porcentaje o monto, en productos, categorías o marcas) salen en Fidelidad como promociones y se cambian igual que las ofertas de la caja.',
  ],
  tecnico: TECNICO,
  playbook: 'promotions',
  help: AYUDA,
}
