import { Component, OnInit, inject, input, output, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { CdkDragDrop, DragDropModule, moveItemInArray } from '@angular/cdk/drag-drop';
import { ApiService } from '../../core/api.service';
import { Category, StickerPack, TransferCreateResponse } from '../../core/models';

@Component({
  selector: 'app-packs-view',
  standalone: true,
  imports: [CommonModule, FormsModule, DragDropModule],
  template: `
    <div class="p-5 space-y-5">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 class="text-lg font-semibold">Paquetes de WhatsApp</h2>
          <p class="text-xs text-[var(--sm-text-muted)]">
            Reglas oficiales: 3 a 30 stickers por paquete, 512×512 WEBP, estáticos &lt;100 KB, animados &lt;500 KB.
          </p>
        </div>

        <div class="flex flex-wrap items-center gap-2">
          <select [(ngModel)]="splitCategoryId" class="px-3 py-2 rounded-lg border border-[var(--sm-border)] bg-[var(--sm-surface)] text-xs">
            <option value="">Auto-dividir desde categoría...</option>
            @for (cat of categories(); track cat.id) {
              @if (cat.sticker_count > 0) {
                <option [value]="cat.id">{{ cat.icon }} {{ cat.name }} ({{ cat.sticker_count }})</option>
              }
            }
          </select>
          <button
            [disabled]="!splitCategoryId"
            (click)="autoSplit()"
            class="px-3 py-2 rounded-lg border border-[#168C69] text-[#168C69] text-xs font-medium hover:bg-[#168C69]/10 disabled:opacity-40"
          >
            Generar paquetes
          </button>
          <button (click)="showNewModal.set(true)" class="px-4 py-2 rounded-lg bg-[#168C69] hover:bg-[#075E54] text-white text-xs font-medium">
            + Nuevo paquete
          </button>
        </div>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
        @for (pack of packs(); track pack.id) {
          <div class="rounded-xl border border-[var(--sm-border)] bg-[var(--sm-surface)] p-4 space-y-3">
            <div class="flex items-start justify-between gap-2">
              <div class="flex items-center gap-3">
                @if (pack.tray_icon_url) {
                  <img [src]="pack.tray_icon_url" alt="Tray icon" class="w-11 h-11 rounded-lg border border-[var(--sm-border)] sticker-checkerboard object-contain" />
                } @else {
                  <div class="w-11 h-11 rounded-lg border border-[var(--sm-border)] bg-[var(--sm-surface-alt)] flex items-center justify-center text-lg">📦</div>
                }
                <div>
                  <h3 class="font-semibold text-sm">{{ pack.name }}</h3>
                  <div class="text-xs text-[var(--sm-text-muted)]">
                    {{ pack.author }} · {{ pack.item_count }}/30 stickers · {{ pack.is_animated ? 'Animado' : 'Estático' }}
                  </div>
                </div>
              </div>
              <span
                class="px-2 py-0.5 rounded-full text-[11px] font-medium"
                [class]="pack.validation_status === 'valid' ? 'bg-[#168C69]/20 text-[#168C69]' : 'bg-[#DC4848]/20 text-[#DC4848]'"
              >
                {{ pack.validation_status === 'valid' ? 'Válido WhatsApp' : 'Incompleto' }}
              </span>
            </div>

            @if (pack.validation_errors.length > 0) {
              <ul class="text-xs text-[#DC4848] space-y-0.5 bg-[#DC4848]/10 rounded-lg p-2.5">
                @for (err of pack.validation_errors; track err) {
                  <li>• {{ err }}</li>
                }
              </ul>
            }

            <div
              cdkDropList
              cdkDropListOrientation="horizontal"
              (cdkDropListDropped)="reorder(pack, $event)"
              class="flex flex-wrap gap-2 min-h-[56px] p-2 rounded-lg bg-[var(--sm-surface-alt)]"
            >
              @for (item of pack.items; track item.sticker_id) {
                <div cdkDrag class="relative group w-12 h-12 rounded border border-[var(--sm-border)] sticker-checkerboard cursor-grab">
                  <img [src]="item.thumbnail_url" alt="Sticker" class="w-full h-full object-contain p-0.5" />
                  <button
                    (click)="removeFromPack(pack, item.sticker_id)"
                    title="Quitar del paquete"
                    class="hidden group-hover:flex absolute -top-1.5 -right-1.5 w-4 h-4 rounded-full bg-[#DC4848] text-white text-[10px] items-center justify-center"
                  >✕</button>
                </div>
              }
            </div>

            <div class="flex flex-wrap items-center justify-between gap-2 pt-1">
              <div class="flex gap-2">
                <a
                  *ngIf="pack.validation_status === 'valid'"
                  [href]="exportUrl(pack.id)"
                  (click)="$event.preventDefault(); downloadZip(pack.id)"
                  class="px-3 py-1.5 rounded-lg bg-[#168C69] hover:bg-[#075E54] text-white text-xs font-medium cursor-pointer"
                >
                  Exportar ZIP
                </a>
                <button
                  [disabled]="pack.validation_status !== 'valid'"
                  (click)="sendQr(pack.id)"
                  class="px-3 py-1.5 rounded-lg border border-[var(--sm-border)] text-xs hover:bg-[var(--sm-surface-alt)] disabled:opacity-40"
                >
                  Enviar por QR a Android
                </button>
              </div>
              <button (click)="deletePack(pack.id)" class="text-xs text-[#DC4848] hover:underline">Eliminar paquete</button>
            </div>
          </div>
        }
      </div>
    </div>

    @if (showNewModal()) {
      <div class="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4">
        <div class="w-full max-w-md rounded-2xl border border-[var(--sm-border)] bg-[var(--sm-surface)] p-5 space-y-4">
          <h3 class="font-semibold">Nuevo paquete de WhatsApp</h3>
          <input [(ngModel)]="newName" placeholder="Nombre del paquete" class="w-full px-3 py-2 rounded-lg border border-[var(--sm-border)] bg-[var(--sm-bg)] text-sm" />
          <input [(ngModel)]="newAuthor" placeholder="Autor" class="w-full px-3 py-2 rounded-lg border border-[var(--sm-border)] bg-[var(--sm-bg)] text-sm" />
          <label class="flex items-center gap-2 text-sm">
            <input type="checkbox" [(ngModel)]="newAnimated" class="accent-[#168C69]" />
            Paquete de stickers animados
          </label>
          <div class="flex justify-end gap-2">
            <button (click)="showNewModal.set(false)" class="px-3 py-1.5 rounded-lg border border-[var(--sm-border)] text-sm">Cancelar</button>
            <button (click)="createPack()" class="px-4 py-1.5 rounded-lg bg-[#168C69] text-white text-sm font-medium">Crear</button>
          </div>
        </div>
      </div>
    }

    @if (qrTransfer()) {
      <div class="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
        <div class="w-full max-w-sm rounded-2xl border border-[var(--sm-border)] bg-[var(--sm-surface)] p-5 text-center space-y-3">
          <h3 class="font-semibold">Transferencia local por QR</h3>
          <img [src]="qrTransfer()!.qr_image_base64" alt="QR Code" class="mx-auto w-56 h-56 rounded-xl bg-white p-2" />
          <p class="text-xs text-[var(--sm-text-muted)] break-all">{{ qrTransfer()!.download_url }}</p>
          @if (qrTransfer()!.warning) {
            <p class="text-xs text-[#F4A261] bg-[#F4A261]/10 p-2 rounded-lg">{{ qrTransfer()!.warning }}</p>
          }
          <p class="text-[11px] text-[var(--sm-text-muted)]">Token de un solo uso · SHA-256: {{ qrTransfer()!.sha256.slice(0, 12) }}...</p>
          <button (click)="qrTransfer.set(null)" class="w-full py-2 rounded-lg bg-[#168C69] text-white text-sm font-medium">Cerrar</button>
        </div>
      </div>
    }
  `,
})
export class PacksViewComponent implements OnInit {
  private api = inject(ApiService);
  categories = input<Category[]>([]);
  packsChanged = output<void>();

  packs = signal<StickerPack[]>([]);
  splitCategoryId = '';
  showNewModal = signal(false);
  newName = '';
  newAuthor = 'Sticker Manager';
  newAnimated = false;
  qrTransfer = signal<TransferCreateResponse | null>(null);

  ngOnInit() {
    this.load();
  }

  load() {
    this.api.listPacks().subscribe((res) => this.packs.set(res));
  }

  createPack() {
    if (!this.newName.trim()) return;
    this.api.createPack({ name: this.newName.trim(), author: this.newAuthor, is_animated: this.newAnimated }).subscribe(() => {
      this.showNewModal.set(false);
      this.newName = '';
      this.load();
      this.packsChanged.emit();
    });
  }

  autoSplit() {
    if (!this.splitCategoryId) return;
    this.api.autoSplitPack(this.splitCategoryId).subscribe(() => {
      this.splitCategoryId = '';
      this.load();
      this.packsChanged.emit();
    });
  }

  reorder(pack: StickerPack, event: CdkDragDrop<any[]>) {
    const items = [...pack.items];
    moveItemInArray(items, event.previousIndex, event.currentIndex);
    this.api.updatePack(pack.id, { sticker_ids: items.map((i) => i.sticker_id) }).subscribe(() => this.load());
  }

  removeFromPack(pack: StickerPack, stickerId: string) {
    const ids = pack.items.filter((i) => i.sticker_id !== stickerId).map((i) => i.sticker_id);
    this.api.updatePack(pack.id, { sticker_ids: ids }).subscribe(() => this.load());
  }

  deletePack(packId: string) {
    this.api.deletePack(packId).subscribe(() => {
      this.load();
      this.packsChanged.emit();
    });
  }

  exportUrl(id: string) {
    return this.api.exportPackZipUrl(id);
  }

  downloadZip(id: string) {
    const form = document.createElement('form');
    form.method = 'POST';
    form.action = `/api/packs/${id}/export`;
    document.body.appendChild(form);
    form.submit();
    form.remove();
  }

  sendQr(packId: string) {
    this.api.createTransferQr(packId).subscribe((res) => this.qrTransfer.set(res));
  }
}
