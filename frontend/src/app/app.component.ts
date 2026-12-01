import {
  Component,
  ElementRef,
  HostListener,
  OnDestroy,
  OnInit,
  ViewChild,
  computed,
  inject,
  signal,
} from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { DragDropModule } from '@angular/cdk/drag-drop';
import { ApiService } from './core/api.service';
import { I18nService } from './core/i18n.service';
import { Category, ProcessingJob, Sticker, StickerPack } from './core/models';
import { DuplicatesViewComponent } from './features/duplicates/duplicates-view.component';
import { PacksViewComponent } from './features/packs/packs-view.component';
import { SettingsViewComponent } from './features/settings/settings-view.component';
import { StickerEditorModalComponent } from './features/editor/sticker-editor-modal.component';

type NavSection =
  | 'all'
  | 'favorites'
  | 'recent'
  | 'unclassified'
  | 'pending_review'
  | 'animated'
  | 'trash'
  | 'duplicates'
  | 'packs'
  | 'settings';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    DragDropModule,
    DuplicatesViewComponent,
    PacksViewComponent,
    SettingsViewComponent,
    StickerEditorModalComponent,
  ],
  templateUrl: './app.component.html',
})
export class AppComponent implements OnInit, OnDestroy {
  private api = inject(ApiService);
  i18n = inject(I18nService);

  @ViewChild('searchInput') searchInput?: ElementRef<HTMLInputElement>;

  // Navigation & Theme
  activeSection = signal<NavSection>('all');
  activeCategoryId = signal<string | null>(null);
  activePackId = signal<string | null>(null);
  isDark = signal(true);
  showRightPanel = signal(true);
  rightPanelWidth = signal(320);

  // Grid & Filters
  stickers = signal<Sticker[]>([]);
  totalStickers = signal(0);
  page = signal(1);
  pageSize = signal(60);
  gridSize = signal<'sm' | 'md' | 'lg'>('md');
  sortBy = signal('imported_at');
  sortDir = signal<'asc' | 'desc'>('desc');
  searchQuery = signal('');
  searchHistory = signal<string[]>([]);
  formatFilter = signal('');
  loading = signal(false);

  // Sidebar data
  categories = signal<Category[]>([]);
  packs = signal<StickerPack[]>([]);

  // Selection
  selectedIds = signal<Set<string>>(new Set());
  lastClickedIndex = signal<number | null>(null);
  inspectedSticker = computed(() => {
    const ids = this.selectedIds();
    if (ids.size === 0) return null;
    const firstId = Array.from(ids)[ids.size - 1];
    return this.stickers().find((s) => s.id === firstId) ?? null;
  });

  // Modals & Drag/Drop
  showImportModal = signal(false);
  showNewCategoryModal = signal(false);
  editingSticker = signal<Sticker | null>(null);
  localFolderPath = '';
  newCatName = '';
  newCatGroup = 'Temáticas';
  newCatIcon = '🏷️';
  importStatusMsg = signal('');
  dragOverZone = signal(false);
  activeJob = signal<ProcessingJob | null>(null);
  bulkPackId = '';
  bulkRemovePackId = '';
  bulkCategoryId = '';
  editOcrText = '';
  editCustomName = '';
  newTagInput = '';
  addPackTargetId = '';

  private ws?: WebSocket;

  ngOnInit() {
    this.loadCategories();
    this.loadPacks();
    this.loadStickers();
    this.connectJobsWs();
  }

  ngOnDestroy() {
    this.ws?.close();
  }

  connectJobsWs() {
    const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
    try {
      this.ws = new WebSocket(`${proto}//${location.host}/ws/jobs`);
      this.ws.onmessage = (ev) => {
        const msg = JSON.parse(ev.data);
        if (msg.type === 'job_update') {
          this.activeJob.set(msg);
          if (msg.status === 'completed') {
            this.loadStickers();
            this.loadCategories();
            setTimeout(() => this.activeJob.set(null), 4000);
          }
        }
      };
    } catch {
      // ignore ws errors in offline/test
    }
  }

  @HostListener('window:keydown', ['$event'])
  onKeyDown(ev: KeyboardEvent) {
    const target = ev.target as HTMLElement;
    const isInput = target?.tagName === 'INPUT' || target?.tagName === 'TEXTAREA' || target?.tagName === 'SELECT';

    if (ev.ctrlKey && ev.key.toLowerCase() === 'f') {
      ev.preventDefault();
      this.searchInput?.nativeElement.focus();
    } else if (ev.ctrlKey && ev.key.toLowerCase() === 'i') {
      ev.preventDefault();
      this.showImportModal.set(true);
    } else if (ev.ctrlKey && ev.key.toLowerCase() === 'a' && !isInput) {
      ev.preventDefault();
      this.selectAllVisible();
    } else if (ev.key === 'Escape') {
      this.selectedIds.set(new Set());
      this.showImportModal.set(false);
      this.editingSticker.set(null);
    } else if (ev.key === 'Delete' && !isInput && this.selectedIds().size > 0) {
      this.bulkTrash();
    }
  }

  toggleTheme() {
    const next = !this.isDark();
    this.isDark.set(next);
    document.documentElement.classList.toggle('dark', next);
  }

  selectSection(sec: NavSection) {
    this.activeSection.set(sec);
    this.activeCategoryId.set(null);
    this.activePackId.set(null);
    this.page.set(1);
    this.selectedIds.set(new Set());
    if (sec !== 'duplicates' && sec !== 'packs' && sec !== 'settings') {
      this.loadStickers();
    }
  }

  selectCategory(catId: string) {
    this.activeSection.set('all');
    this.activeCategoryId.set(catId);
    this.activePackId.set(null);
    this.page.set(1);
    this.loadStickers();
  }

  selectPackFilter(packId: string) {
    this.activeSection.set('all');
    this.activeCategoryId.set(null);
    this.activePackId.set(packId);
    this.page.set(1);
    this.loadStickers();
  }

  loadCategories() {
    this.api.listCategories().subscribe((res) => this.categories.set(res));
  }

  loadPacks() {
    this.api.listPacks().subscribe((res) => this.packs.set(res));
  }

  loadStickers() {
    this.loading.set(true);
    const q = this.searchQuery().trim();
    if (q) {
      if (!this.searchHistory().includes(q)) {
        this.searchHistory.update((h) => [q, ...h].slice(0, 8));
      }
      this.api
        .searchStickers({
          query: q,
          category_id: this.activeCategoryId(),
          pack_id: this.activePackId(),
          format: this.formatFilter() || null,
          is_animated: this.activeSection() === 'animated' ? true : null,
          is_favorite: this.activeSection() === 'favorites' ? true : null,
          review_status: this.activeSection() === 'pending_review' ? 'pending' : null,
          include_deleted: this.activeSection() === 'trash',
          sort_by: this.sortBy(),
          sort_dir: this.sortDir(),
          page: this.page(),
          page_size: this.pageSize(),
        })
        .subscribe({
          next: (res) => {
            this.stickers.set(res.items);
            this.totalStickers.set(res.total);
            this.loading.set(false);
          },
          error: () => this.loading.set(false),
        });
      return;
    }

    const sec = this.activeSection();
    this.api
      .listStickers({
        page: this.page(),
        page_size: this.pageSize(),
        category_id: this.activeCategoryId() ?? undefined,
        pack_id: this.activePackId() ?? undefined,
        format: this.formatFilter() || undefined,
        is_favorite: sec === 'favorites' ? true : undefined,
        is_animated: sec === 'animated' ? true : undefined,
        unclassified: sec === 'unclassified' ? true : undefined,
        review_status: sec === 'pending_review' ? 'pending' : undefined,
        only_deleted: sec === 'trash' ? true : undefined,
        sort_by: this.sortBy(),
        sort_dir: this.sortDir(),
      })
      .subscribe({
        next: (res) => {
          this.stickers.set(res.items);
          this.totalStickers.set(res.total);
          this.loading.set(false);
        },
        error: () => this.loading.set(false),
      });
  }

  onStickerClick(sticker: Sticker, index: number, ev: MouseEvent) {
    const next = new Set(this.selectedIds());
    if (ev.shiftKey && this.lastClickedIndex() !== null) {
      const start = Math.min(this.lastClickedIndex()!, index);
      const end = Math.max(this.lastClickedIndex()!, index);
      const list = this.stickers();
      for (let i = start; i <= end; i++) {
        next.add(list[i].id);
      }
    } else if (ev.ctrlKey || ev.metaKey) {
      if (next.has(sticker.id)) next.delete(sticker.id);
      else next.add(sticker.id);
    } else {
      next.clear();
      next.add(sticker.id);
    }
    this.selectedIds.set(next);
    this.lastClickedIndex.set(index);
    this.syncInspectorInputs();
  }

  toggleCheck(stickerId: string, ev: Event) {
    ev.stopPropagation();
    const next = new Set(this.selectedIds());
    if (next.has(stickerId)) next.delete(stickerId);
    else next.add(stickerId);
    this.selectedIds.set(next);
    this.syncInspectorInputs();
  }

  selectAllVisible() {
    this.selectedIds.set(new Set(this.stickers().map((s) => s.id)));
  }

  clearSelection() {
    this.selectedIds.set(new Set());
  }

  private syncInspectorInputs() {
    const st = this.inspectedSticker();
    if (st) {
      this.editOcrText = st.ocr_text ?? '';
      this.editCustomName = st.custom_name ?? st.original_name;
    }
  }

  toggleFavorite(st: Sticker, ev?: Event) {
    ev?.stopPropagation();
    this.api.updateSticker(st.id, { is_favorite: !st.is_favorite }).subscribe((updated) => {
      this.stickers.update((list) => list.map((x) => (x.id === updated.id ? updated : x)));
    });
  }

  saveInspectorDetails() {
    const st = this.inspectedSticker();
    if (!st) return;
    this.api
      .updateSticker(st.id, {
        custom_name: this.editCustomName,
        ocr_text: this.editOcrText,
        review_status: 'reviewed',
      })
      .subscribe((updated) => {
        this.stickers.update((list) => list.map((x) => (x.id === updated.id ? updated : x)));
      });
  }

  addTagToInspected() {
    const st = this.inspectedSticker();
    const t = this.newTagInput.trim();
    if (!st || !t) return;
    const names = [...st.tags.map((x) => x.name), t];
    this.api.updateSticker(st.id, { tag_names: names }).subscribe((updated) => {
      this.newTagInput = '';
      this.stickers.update((list) => list.map((x) => (x.id === updated.id ? updated : x)));
    });
  }

  addSelectedToPack(packId: string) {
    if (!packId || this.selectedIds().size === 0) return;
    const pack = this.packs().find((p) => p.id === packId);
    if (!pack) return;
    const existing = pack.items.map((i) => i.sticker_id);
    const merged = Array.from(new Set([...existing, ...Array.from(this.selectedIds())]));
    this.api.updatePack(packId, { sticker_ids: merged }).subscribe(() => {
      this.loadPacks();
      this.loadStickers();
      this.bulkPackId = '';
      this.addPackTargetId = '';
    });
  }

  removeStickerFromPack(packId: string, stickerId: string) {
    this.api.removeStickerFromPack(packId, stickerId).subscribe(() => {
      this.loadPacks();
      this.loadStickers();
    });
  }

  removeSelectedFromPack(packId: string) {
    const ids = Array.from(this.selectedIds());
    if (!packId || ids.length === 0) return;
    this.api.removeStickersFromPack(packId, ids).subscribe(() => {
      this.bulkRemovePackId = '';
      this.selectedIds.set(new Set());
      this.loadPacks();
      this.loadStickers();
    });
  }

  bulkAssignCategory(catId: string) {
    if (!catId || this.selectedIds().size === 0) return;
    this.api
      .bulkUpdate({ sticker_ids: Array.from(this.selectedIds()), add_category_ids: [catId] })
      .subscribe(() => {
        this.bulkCategoryId = '';
        this.loadStickers();
        this.loadCategories();
      });
  }

  bulkTrash() {
    const ids = Array.from(this.selectedIds());
    if (ids.length === 0) return;
    const perm = this.activeSection() === 'trash';
    this.api.bulkDelete(ids, perm).subscribe(() => {
      this.selectedIds.set(new Set());
      this.loadStickers();
      this.loadCategories();
    });
  }

  restoreInspected(st: Sticker) {
    this.api.restoreSticker(st.id).subscribe(() => this.loadStickers());
  }

  onFilesSelected(ev: Event) {
    const input = ev.target as HTMLInputElement;
    if (!input.files || input.files.length === 0) return;
    this.uploadFiles(Array.from(input.files));
  }

  onDropFiles(ev: DragEvent) {
    ev.preventDefault();
    this.dragOverZone.set(false);
    const files = ev.dataTransfer?.files;
    if (files && files.length > 0) {
      this.uploadFiles(Array.from(files));
    }
  }

  uploadFiles(files: File[]) {
    const MAX_FILES = 10000;
    const BATCH_SIZE = 200;
    const list = files.slice(0, MAX_FILES);
    if (files.length > MAX_FILES) {
      this.importStatusMsg.set(`Se limitó la importación a ${MAX_FILES} archivos (de ${files.length}).`);
    }

    const totalBatches = Math.ceil(list.length / BATCH_SIZE);
    let imported = 0;
    let duplicates = 0;
    let errors = 0;

    const sendBatch = (batchIndex: number) => {
      if (batchIndex >= totalBatches) {
        this.importStatusMsg.set(
          `Completado (${list.length} archivos): ${imported} importados · ${duplicates} duplicados exactos · ${errors} errores`
        );
        this.loadStickers();
        this.loadCategories();
        return;
      }
      const chunk = list.slice(batchIndex * BATCH_SIZE, (batchIndex + 1) * BATCH_SIZE);
      this.importStatusMsg.set(
        `Importando lote ${batchIndex + 1}/${totalBatches} (${Math.min((batchIndex + 1) * BATCH_SIZE, list.length)}/${list.length} archivos)...`
      );
      this.api.importFiles(chunk).subscribe({
        next: (res) => {
          imported += res.imported_count ?? 0;
          duplicates += res.duplicate_count ?? 0;
          errors += res.error_count ?? 0;
          sendBatch(batchIndex + 1);
        },
        error: (err) => {
          this.importStatusMsg.set(`Error en lote ${batchIndex + 1}: ${err?.error?.detail ?? 'Fallo al importar'}`);
        },
      });
    };

    sendBatch(0);
  }

  importLocalFolder() {
    if (!this.localFolderPath.trim()) return;
    this.importStatusMsg.set('Escaneando carpeta local...');
    this.api.importFolder(this.localFolderPath.trim(), true).subscribe({
      next: (res) => {
        this.importStatusMsg.set(
          `Carpeta importada: ${res.imported_count} nuevos · ${res.duplicate_count} duplicados · ${res.error_count} errores`
        );
        this.loadStickers();
        this.loadCategories();
      },
      error: (err) => {
        this.importStatusMsg.set(`Error: ${err?.error?.detail ?? 'Carpeta no encontrada'}`);
      },
    });
  }

  createCategory() {
    if (!this.newCatName.trim()) return;
    this.api
      .createCategory({ name: this.newCatName.trim(), group_name: this.newCatGroup, icon: this.newCatIcon })
      .subscribe(() => {
        this.newCatName = '';
        this.showNewCategoryModal.set(false);
        this.loadCategories();
      });
  }

  onDropOnCategory(ev: DragEvent, catId: string) {
    ev.preventDefault();
    const sid = ev.dataTransfer?.getData('text/sticker-id');
    const ids = sid ? Array.from(new Set([sid, ...Array.from(this.selectedIds())])) : Array.from(this.selectedIds());
    if (ids.length === 0) return;
    this.api.bulkUpdate({ sticker_ids: ids, add_category_ids: [catId] }).subscribe(() => {
      this.loadStickers();
      this.loadCategories();
    });
  }

  onStickerDragStart(ev: DragEvent, sticker: Sticker) {
    ev.dataTransfer?.setData('text/sticker-id', sticker.id);
  }

  gridColsClass(): string {
    switch (this.gridSize()) {
      case 'sm':
        return 'grid-cols-3 sm:grid-cols-5 md:grid-cols-7 lg:grid-cols-8';
      case 'lg':
        return 'grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5';
      default:
        return 'grid-cols-2 sm:grid-cols-4 md:grid-cols-5 lg:grid-cols-6';
    }
  }

  nextPage() {
    if (this.page() * this.pageSize() < this.totalStickers()) {
      this.page.update((p) => p + 1);
      this.loadStickers();
    }
  }

  prevPage() {
    if (this.page() > 1) {
      this.page.update((p) => p - 1);
      this.loadStickers();
    }
  }
}
