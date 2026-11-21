// Promociones, nivel 4: the owner starts a promotion from the phone; the register and the online
// store price it by themselves. The walk starts it on the lab site; «pausar-o-terminar» ends it.
import { FIDELIDAD, NUEVA, HOJA, UNA_CATEGORIA, BUSCAR_CATEGORIA, CATEGORIA, ELEGIDA, VALOR, HASTA, SOLA, FRASE, INICIAR, LISTA, BUSY, TECNICO, AYUDA } from './_comun.mjs'

export default {
  question: '¿Cómo pongo una promoción?',
  titulo: 'Poner una promoción',
  quien: ['dueño', 'encargado'],
  place: 'fidelidad',
  donde: 'Ventas › Fidelidad',
  manual: 'promociones',
  nivel: 4,
  format: 'phone',
  fixture: 'promocion-demo',
  order: 10,
  busy: BUSY,
  resumen: [
    'La promoción se pone una vez, en Ventas › Fidelidad: a qué, cuánto y hasta cuándo.',
    'La caja y la tienda en línea la cobran solas en unos minutos; nadie escribe el descuento.',
    'Si una categoría ya tiene promoción, termínala antes de poner otra.',
  ],
  steps: [
    {
      text: 'En **Ventas › Fidelidad**, toca **Nueva promoción** [[1]].',
      caption: 'En Fidelidad, toca «Nueva promoción»',
      route: FIDELIDAD,
      ready: NUEVA,
      marks: [{ ring: NUEVA, n: 1, shape: 'box', pad: 4, nAt: 'b' }],
      async after(w) {
        await w.tap(NUEVA)
        await w.wait(HOJA)
      },
    },
    {
      caption: 'Elige «Una categoría» y busca la tuya',
      text: (data) => `¿En qué? Toca **Una categoría** [[2]] y busca la tuya [[3]]: por ejemplo «${data.categoria}». Tócala en la lista.`,
      async action(w, data) {
        await w.tap(UNA_CATEGORIA)
        await w.type(BUSCAR_CATEGORIA, data.buscar)
        await w.wait(CATEGORIA(data))
      },
      ready: (data) => CATEGORIA(data),
      marks: (data) => [
        { ring: UNA_CATEGORIA, n: 2, shape: 'box', pad: 3, nAt: 'b' },
        { ring: CATEGORIA(data), n: 3, shape: 'box', pad: 3, nAt: 'l' },
      ],
      async after(w, data) {
        await w.tap(CATEGORIA(data))
        await w.wait(ELEGIDA)
      },
    },
    {
      text: (data) => `¿Cuánto? Toca **${data.valor} %** [[4]] (o escribe otro en «Otro»). ¿Hasta cuándo? Toca **Fin de mes** [[5]].`,
      caption: 'Elige cuánto y hasta cuándo',
      async action(w, data) {
        await w.tap(VALOR(data))
        await w.tap(HASTA)
        await w.reveal([VALOR(data), HASTA])
      },
      ready: HASTA,
      marks: (data) => [
        { ring: VALOR(data), n: 4, shape: 'box', pad: 3, nAt: 't' },
        { ring: HASTA, n: 5, shape: 'box', pad: 3, nAt: 'b' },
      ],
    },
    {
      text: 'Deja **Sola** [[6]]: toda venta que califica la recibe, sin código. Lee la frase [[7]]: es lo que va a pasar. Toca **Iniciar promoción** [[8]].',
      caption: 'Deja «Sola», lee la frase y toca «Iniciar promoción»',
      async action(w) {
        await w.tap(SOLA)
        await w.wait(FRASE)
        await w.reveal([SOLA, FRASE, INICIAR])
      },
      ready: FRASE,
      marks: [
        { ring: SOLA, n: 6, shape: 'box', pad: 3, nAt: 't' },
        { ring: FRASE, n: 7, shape: 'box', pad: 3, nAt: 't' },
        { ring: INICIAR, n: 8, shape: 'box', pad: 3, nAt: 't' },
      ],
      async after(w) {
        await w.tap(INICIAR)
        await w.wait(LISTA)
        // The notice opens under the finger, and a hovered notice stays: the pointer leaves it.
        await w.page.mouse.move(5, 5)
        await w.gone(['Promoción iniciada'], 20000)
      },
    },
    {
      text: (data) => `Listo: queda en la lista [[9]] con su descuento. En unos minutos la caja cobra ${data.valor} % menos en «${data.categoria}» sola, y la tienda en línea también.`,
      caption: 'Listo: la caja y la tienda la cobran solas',
      busy: ['Promoción iniciada'],
      ready: (data) => `${LISTA} li:has-text("${data.categoria}")`,
      async action(w, data) {
        await w.reveal([`${LISTA} li:has-text("${data.categoria}")`])
      },
      marks: (data) => [{ ring: `${LISTA} li:has-text("${data.categoria}")`, n: 9, shape: 'box', pad: 3, nAt: 't' }],
    },
  ],
  ysi: [
    ['¿Y si me dice que ya hay una promoción en eso?', 'Esa categoría (o ese producto) ya tiene una promoción en curso. Ábrela en la lista y toca «Terminar hoy»; luego pon la nueva. Dos promociones en lo mismo no se pueden cobrar.'],
    ['¿Y si quiero que solo la reciba quien trae un código?', 'En «¿Cómo llega al ticket?» elige «Con cupón». Luego regala cupones desde la promoción o comparte su código.'],
    ['¿Y si la caja todavía cobra el precio normal?', 'La caja toma las promociones nuevas en unos minutos. Si ya pasaron más de 10, revisa que la promoción diga «En curso» y que el producto sea de esa categoría.'],
    ['¿Y los precios de técnicos o de mayoreo?', 'La promoción baja el precio al público. Las listas de técnicos o mayoreo se quedan con su precio.'],
  ],
  asistente: '¿Cómo pongo una promoción en una categoría?',
  soporte: [
    'Una promoción «Sola» en un producto o una categoría es una regla de precios de venta para todos, en la lista de precios del público (Configuración de ventas). Con cupón o en todo el ticket es una oferta de la caja.',
    'Fidelidad no deja poner una segunda promoción donde ya llega una en curso: ERPNext no cobra un producto que alcanzan dos reglas iguales.',
    'Una caja abierta vuelve a leer sus promociones cada 5 minutos.',
  ],
  tecnico: TECNICO,
  playbook: 'promotions',
  help: AYUDA,
}
