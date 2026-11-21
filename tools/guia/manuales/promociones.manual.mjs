// Promociones: how a promotion is put on, sold and taken off, by level.
export default {
  manual: 'promociones',
  titulo: 'Promociones',
  subtitulo: 'Poner una promoción y venderla sin escribir descuentos',
  para_que: 'La promoción se pone una vez desde el teléfono, y la caja y la tienda en línea la cobran solas: nadie escribe el descuento a mano.',
  niveles: {
    1: { aprendes: 'Vender algo en promoción: la caja baja el precio sola y dice qué promoción es.', guias: ['promociones/vender-con-promocion'] },
    2: { aprendes: 'Qué hacer cuando el cliente dice que hay promoción y la caja no la pone.', guias: [] },
    3: { aprendes: 'Cuando una promoción se cruza con otra o no llega a la caja.', guias: [] },
    4: { aprendes: 'Poner una promoción en una categoría o un producto, y pausarla, alargarla o terminarla.', guias: ['promociones/poner-promocion', 'promociones/pausar-o-terminar'] },
  },
}
