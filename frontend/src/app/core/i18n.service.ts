import { Injectable, signal, computed } from '@angular/core';

export type Lang = 'es' | 'en';

const DICT: Record<Lang, Record<string, string>> = {
  es: {
    appSubtitle: 'Tu colección, organizada.',
    searchPlaceholder: 'Buscar stickers por texto o significado... (Ctrl+F)',
    importBtn: '+ Importar',
    library: 'BIBLIOTECA',
    allStickers: 'Todos los stickers',
    favorites: 'Favoritos',
    recent: 'Recientes',
    unclassified: 'Sin clasificar',
    pendingReview: 'Pendientes de revisión',
    duplicates: 'Duplicados',
    animated: 'Animados',
    trash: 'Papelera',
    categories: 'CATEGORÍAS',
    smartCollections: 'COLECCIONES INTELIGENTES',
    packs: 'PAQUETES',
    newPack: '+ Nuevo paquete',
    newCategory: '+ Nueva',
    preview: 'VISTA PREVIA',
    detectedText: 'Texto detectado (OCR)',
    tags: 'Etiquetas',
    aiClassification: 'Clasificación IA',
    format: 'Formato',
    addToPack: 'Añadir a paquete',
    editSticker: 'Editar sticker',
    settings: 'Configuración',
    elements: 'elementos',
    selected: 'seleccionados',
    noStickers: 'No hay stickers aquí todavía. Haz clic en "+ Importar" o arrastra archivos.',
    restore: 'Restaurar',
    deleteTrash: 'Mover a papelera',
    deletePerm: 'Eliminar definitivamente',
    scanDuplicates: 'Escanear duplicados',
    createPack: 'Crear paquete',
    exportZip: 'Exportar ZIP',
    sendQr: 'Enviar por QR',
    autoSplit: 'Auto-dividir categoría',
    save: 'Guardar',
    cancel: 'Cancelar',
  },
  en: {
    appSubtitle: 'Your collection, organized.',
    searchPlaceholder: 'Search stickers by text or meaning... (Ctrl+F)',
    importBtn: '+ Import',
    library: 'LIBRARY',
    allStickers: 'All stickers',
    favorites: 'Favorites',
    recent: 'Recent',
    unclassified: 'Unclassified',
    pendingReview: 'Pending review',
    duplicates: 'Duplicates',
    animated: 'Animated',
    trash: 'Trash',
    categories: 'CATEGORIES',
    smartCollections: 'SMART COLLECTIONS',
    packs: 'PACKS',
    newPack: '+ New pack',
    newCategory: '+ New',
    preview: 'PREVIEW',
    detectedText: 'Detected text (OCR)',
    tags: 'Tags',
    aiClassification: 'AI Classification',
    format: 'Format',
    addToPack: 'Add to pack',
    editSticker: 'Edit sticker',
    settings: 'Settings',
    elements: 'items',
    selected: 'selected',
    noStickers: 'No stickers here yet. Click "+ Import" or drag & drop files.',
    restore: 'Restore',
    deleteTrash: 'Move to trash',
    deletePerm: 'Delete permanently',
    scanDuplicates: 'Scan duplicates',
    createPack: 'Create pack',
    exportZip: 'Export ZIP',
    sendQr: 'Send via QR',
    autoSplit: 'Auto-split category',
    save: 'Save',
    cancel: 'Cancel',
  },
};

@Injectable({ providedIn: 'root' })
export class I18nService {
  readonly lang = signal<Lang>('es');
  readonly t = computed(() => DICT[this.lang()]);

  toggle() {
    this.lang.update((l) => (l === 'es' ? 'en' : 'es'));
  }

  setLang(l: Lang) {
    this.lang.set(l);
  }
}
