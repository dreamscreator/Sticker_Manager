import { Component, OnInit, inject, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ApiService } from '../../core/api.service';
import { DuplicateGroup } from '../../core/models';

@Component({
  selector: 'app-duplicates-view',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="p-5 space-y-5">
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 class="text-lg font-semibold">Detección de duplicados y variantes</h2>
          <p class="text-xs text-[var(--sm-text-muted)]">
            Comparación lado a lado. Nunca se eliminan duplicados visuales sin tu confirmación.
          </p>
        </div>
        <button
          (click)="scan()"
          [disabled]="scanning()"
          class="px-4 py-2 rounded-lg bg-[#168C69] hover:bg-[#075E54] text-white text-sm font-medium disabled:opacity-50"
        >
          {{ scanning() ? 'Escaneando...' : 'Escanear colección' }}
        </button>
      </div>

      @if (groups().length === 0) {
        <div class="rounded-xl border border-[var(--sm-border)] bg-[var(--sm-surface)] p-8 text-center text-sm text-[var(--sm-text-muted)]">
          No hay grupos de duplicados pendientes de revisión. Pulsa «Escanear colección» para buscar similitudes visuales.
        </div>
      }

      @for (grp of groups(); track grp.id) {
        <div class="rounded-xl border border-[var(--sm-border)] bg-[var(--sm-surface)] p-4 space-y-3">
          <div class="flex items-center justify-between">
            <div class="flex items-center gap-2">
              <span class="px-2.5 py-0.5 rounded-full text-xs font-medium"
                [class]="grp.match_type === 'variant' ? 'bg-[#F4A261]/20 text-[#F4A261]' : 'bg-[#168C69]/20 text-[#168C69]'">
                {{ grp.match_type === 'variant' ? 'Variante con texto diferente' : 'Similitud visual' }}
              </span>
              <span class="text-xs font-medium">Similitud: {{ (grp.similarity_score * 100).toFixed(1) }}%</span>
            </div>
            <div class="flex gap-2">
              <button (click)="keepBest(grp)" class="px-3 py-1.5 rounded-lg bg-[#168C69] text-white text-xs font-medium hover:bg-[#075E54]">
                Conservar mejor y fusionar
              </button>
              <button (click)="ignore(grp.id)" class="px-3 py-1.5 rounded-lg border border-[var(--sm-border)] text-xs hover:bg-[var(--sm-surface-alt)]">
                Conservar todos
              </button>
            </div>
          </div>

          <div class="grid grid-cols-2 md:grid-cols-4 gap-3">
            @for (item of grp.items; track item.sticker.id) {
              <div class="rounded-lg border p-3 space-y-2"
                [class]="item.is_primary ? 'border-[#168C69] bg-[#168C69]/5' : 'border-[var(--sm-border)]'">
                <div class="aspect-square rounded sticker-checkerboard flex items-center justify-center p-2">
                  <img [src]="item.sticker.thumbnail_url" [alt]="item.sticker.original_name" class="max-h-28 max-w-28 object-contain" />
                </div>
                <div class="text-xs space-y-0.5">
                  <div class="font-medium truncate">{{ item.sticker.custom_name || item.sticker.original_name }}</div>
                  <div class="text-[var(--sm-text-muted)]">
                    {{ item.sticker.format.toUpperCase() }} · {{ item.sticker.width }}×{{ item.sticker.height }} · {{ (item.sticker.file_size / 1024).toFixed(1) }} KB
                  </div>
                  @if (item.sticker.ocr_text) {
                    <div class="text-[11px] text-[#F4A261] truncate">OCR: {{ item.sticker.ocr_text }}</div>
                  }
                  @if (item.is_primary) {
                    <span class="inline-block text-[10px] px-1.5 py-0.5 rounded bg-[#168C69] text-white">Mejor calidad</span>
                  }
                </div>
              </div>
            }
          </div>
        </div>
      }
    </div>
  `,
})
export class DuplicatesViewComponent implements OnInit {
  private api = inject(ApiService);
  groups = signal<DuplicateGroup[]>([]);
  scanning = signal(false);

  ngOnInit() {
    this.load();
  }

  load() {
    this.api.listDuplicates().subscribe((res) => this.groups.set(res));
  }

  scan() {
    this.scanning.set(true);
    this.api.scanDuplicates().subscribe({
      next: () => {
        this.scanning.set(false);
        this.load();
      },
      error: () => this.scanning.set(false),
    });
  }

  keepBest(grp: DuplicateGroup) {
    const primary = grp.items.find((i) => i.is_primary) ?? grp.items[0];
    const toDelete = grp.items.filter((i) => i.sticker.id !== primary.sticker.id).map((i) => i.sticker.id);
    this.api.mergeDuplicates(grp.id, primary.sticker.id, toDelete).subscribe(() => this.load());
  }

  ignore(groupId: string) {
    this.api.ignoreDuplicate(groupId).subscribe(() => this.load());
  }
}
